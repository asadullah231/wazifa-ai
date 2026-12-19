"""Wazifa AI: free opportunity advisor for Pakistani students.
Flow: CV -> profile (AI) -> eligibility check on verified list (rules) -> gaps -> roadmap, plan, statement (AI).
Design: modern SaaS. Streamlit ka sidebar/header chhupa ke apna navbar, cards grid, segmented tabs.
"""
import html
import io
import time
from collections import Counter
from datetime import date
from pathlib import Path

import streamlit as st
from pypdf import PdfReader

import engine
import llm
import viz

st.set_page_config(page_title="Wazifa AI · Free opportunity advisor", page_icon="🎓", layout="wide",
                   initial_sidebar_state="collapsed")
st.markdown(f"<style>{(Path(__file__).parent / 'style.css').read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

E = html.escape

SAMPLE_CV = """Ali Raza (sample profile, not a real person)
Age 23. BS Chemical Engineering, University of Engineering and Technology Lahore, CGPA 3.45/4.0, graduated 2025.
IELTS: not taken yet.
Work: Process Engineer Trainee, Fauji Fertilizer, 1 year (2025-2026).
Projects: final year project on producing propylene glycol from waste glycerol.
Leadership: General Secretary, student chemical engineering society (organised a 300-person tech fest).
Volunteering: taught science to 40 kids at a free evening school in his village for 2 years.
Goal: Masters in Renewable Energy or Chemical Engineering abroad, fully funded, then work on clean fertilizer production in Pakistan."""

SAMPLE_STUDENT = """Sara Khan (sample profile, not a real person)
Age 20. BS Computer Science, 3rd year (6th semester), COMSATS University Islamabad, CGPA 3.6/4.0, expected graduation 2028.
IELTS: not taken yet.
Projects: built an Urdu speech-to-text app for a semester project; contributed 3 merged pull requests to an open source Python library.
Leadership: lead organiser of the university Google Developer Student Club, ran 6 workshops for 250 students.
Competitions: 2nd place in a national university hackathon (2026).
Goal: a summer research internship or open source program abroad now, then a fully funded Masters in AI."""


def load_sample():
    pick = st.session_state.sample_pick
    if pick != "Try a sample profile":
        st.session_state.cv_text = SAMPLE_CV if pick.startswith("Graduate") else SAMPLE_STUDENT


def window_text(s: dict) -> str:
    d = s.get("next_deadline")
    if d:
        try:
            return "Closes " + date.fromisoformat(d).strftime("%d %b %Y")
        except ValueError:
            return d
    return (s.get("usual_window") or "See official website").split(";")[0][:80]


if "profile" not in st.session_state:
    st.session_state.profile = None

ops = engine.load_scholarships()
by_type = Counter(s.get("type", "Scholarship") for s in ops)

# ---------- Navbar ----------
st.markdown(
    "<nav class='nav'><div class='brand'><span class='logo'>W</span>Wazifa AI</div>"
    f"<div class='nav-r'><span class='chip-soft'><i class='dot'></i>{len(ops)} verified opportunities</span>"
    "<span class='chip-plain'>Free for every student</span></div></nav>", unsafe_allow_html=True)

# ---------- Hero ----------
providers = ["Chevening", "Fulbright", "Erasmus Mundus", "DAAD", "CERN", "KAUST", "MEXT", "Gates Cambridge",
             "Humboldt", "Google Summer of Code", "World Bank", "Hult Prize"]
st.markdown(
    "<section class='hero'>"
    "<div class='hero-pill'>Built for Pakistani students · checked on official websites</div>"
    "<h1 class='hero-h'>Find every <span class='rot'><span>scholarship</span><span>fellowship</span>"
    "<span>internship</span><span>scholarship</span></span><br>you can actually win.</h1>"
    f"<p class='hero-p'>Upload your CV. Wazifa checks it against the real rules of {len(ops)} opportunities, "
    "shows exactly what you are missing, and plans your next 12 months. No consultant, no fee.</p>"
    "<div class='hero-stats'>"
    + "".join(f"<div><b>{n}</b><span>{t.lower()}{'s' if n > 1 else ''}</span></div>" for t, n in by_type.most_common(5))
    + "</div>"
    "<div class='trust'><span>Includes</span>" + "".join(f"<em>{p}</em>" for p in providers) + "</div>"
    "</section>", unsafe_allow_html=True)

tab1, tab2, tab3 = st.tabs(["Your profile", "Your matches", "Roadmap"])

# ---------- Tab 1: Profile ----------
with tab1:
    left, right = st.columns([7, 5], gap="large")
    with left:
        with st.container(key="card_cv"):
            st.markdown("<div class='card-h'>Tell us about yourself</div>"
                        "<div class='card-sub'>Upload a CV or write a few lines. We only use what you give us.</div>",
                        unsafe_allow_html=True)
            up = st.file_uploader("CV (PDF)", type=["pdf"])
            text = st.text_area("Or write it here", height=170, key="cv_text",
                                placeholder="Degree, CGPA, English test, work experience, projects, what you want to study...")
            b1, b2 = st.columns([1, 1])
            b1.selectbox("Sample", ["Try a sample profile", "Graduate (Ali)", "Student (Sara)"], key="sample_pick",
                         label_visibility="collapsed", on_change=load_sample)
            go = b2.button("Analyse my profile", type="primary", use_container_width=True)
            if "(sample profile" in text:
                st.caption("Sample profile loaded. Not a real person.")

        if go:
            raw = text or ""
            if up:
                reader = PdfReader(io.BytesIO(up.read()))
                raw = "\n".join((p.extract_text() or "") for p in reader.pages) + "\n" + raw
            if not raw.strip():
                st.warning("Upload a CV or write a few lines about yourself.")
            else:
                with st.status("Reading your profile...", expanded=True) as status:
                    st.write("Reading your CV")
                    try:
                        prof = llm.extract_profile(raw)
                    except Exception as e:
                        status.update(label="Could not reach the AI", state="error")
                        st.error(str(e))
                        st.stop()
                    st.write(f"Checking {len(ops)} opportunities against their official rules")
                    time.sleep(0.4)
                    st.write("Finding gaps you can fix")
                    st.session_state.profile = prof
                    status.update(label="Done. Open 'Your matches'.", state="complete")

    with right:
        p = st.session_state.profile
        with st.container(key="card_profile"):
            if not p:
                st.markdown(
                    "<div class='card-h'>Your profile</div>"
                    "<div class='empty'><div class='empty-ic'>1</div><div><b>Add your details on the left</b>"
                    "<p>We read your degree, CGPA, tests, experience and achievements, then you can correct anything.</p></div></div>"
                    "<div class='empty'><div class='empty-ic'>2</div><div><b>See your matches</b>"
                    "<p>Every result shows what you meet and what you still need.</p></div></div>"
                    "<div class='empty'><div class='empty-ic'>3</div><div><b>Get your 12-month roadmap</b>"
                    "<p>Month by month, with real application windows.</p></div></div>", unsafe_allow_html=True)
            else:
                page = st.container()  # summary baad me bharte hain taake edits foran dikhen
                with st.expander("Correct the details"):
                    p["target_level"] = st.selectbox("Next degree", engine.LEVELS,
                                                     index=engine.LEVELS.index(p["target_level"]) if p.get("target_level") in engine.LEVELS else 1)
                    p["cgpa"] = st.text_input("CGPA or %", value=str(p.get("cgpa") or ""))
                    p["english_test"] = st.text_input("English test (leave empty if none)", value=p.get("english_test") or "")
                    p["work_experience_years"] = st.number_input("Work experience (years)", 0.0, 40.0,
                                                                 float(p.get("work_experience_years") or 0), 0.5)
                    p["age"] = st.number_input("Age", 15, 60, int(p.get("age") or 23))
                    cur = engine.stage_of(p)
                    p["current_stage"] = st.selectbox("Where you are now", engine.STAGES,
                                                      index=engine.STAGES.index(cur) if cur in engine.STAGES else 2)
                p["want_types"] = st.pills("Looking for", engine.TYPES, selection_mode="multi",
                                           default=p.get("want_types") or engine.TYPES) or engine.TYPES
                p["full_funding_only"] = st.toggle("Scholarships: fully funded only", value=True)
                yrs = float(p.get("work_experience_years") or 0)
                fields = [("Field", p.get("field") or "-"), ("Next degree", p.get("target_level") or "-"),
                          ("CGPA", p.get("cgpa") or "-"), ("English test", p.get("english_test") or "None yet"),
                          ("Experience", f"{yrs:g} year" + ("" if yrs == 1 else "s")), ("Stage", engine.stage_of(p) or "-")]
                kv = "".join(f"<div class='kv'><span>{k}</span><b>{E(str(v))}</b></div>" for k, v in fields)
                chips = "".join(f"<span class='tag'>{E(a)}</span>" for a in (p.get("achievements") or [])[:5])
                name = p.get("name") or "Student"
                page.markdown(
                    f"<div class='who'><div class='avatar'>{E(name[:1].upper())}</div><div><div class='card-h' style='margin:0'>{E(name)}</div>"
                    f"<div class='card-sub' style='margin:0'>Age {E(str(p.get('age') or '-'))}</div></div></div>"
                    f"<div class='kvs'>{kv}</div>"
                    + (f"<div class='lbl'>Strengths we found</div><div class='tags'>{chips}</div>" if chips else ""),
                    unsafe_allow_html=True)

STATUS = {"Ready to apply": ("ready", "Ready to apply"), "Almost there": ("almost", "Almost there")}


def card(r: dict) -> str:
    ev = r["_eval"]
    cls, label = STATUS.get(ev["status"], ("no", "Not a fit"))
    sub = [r.get("country", ""), r.get("funding", "")] + (r.get("levels") or [])[:2]
    if r.get("duration"):
        sub.append(r["duration"])
    lead = ""
    if ev["gaps"]:
        lead = f"<div class='lead fix'><b>To fix:</b> {E(ev['gaps'][0])}</div>"
    elif ev["blockers"]:
        lead = f"<div class='lead no'><b>Blocked:</b> {E(ev['blockers'][0])}</div>"
    items = "".join(f"<li class='ok'>{E(m)}</li>" for m in ev["met"])
    items += "".join(f"<li class='fix'>{E(g)}</li>" for g in ev["gaps"])
    items += "".join(f"<li class='chk'>{E(x)}</li>" for x in ev.get("checks", []))
    items += "".join(f"<li class='no'>{E(x)}</li>" for x in ev["blockers"])
    marks = ([("ok", m) for m in ev["met"]] + [("fix", g) for g in ev["gaps"]]
             + [("chk", x) for x in ev.get("checks", [])] + [("no", x) for x in ev["blockers"]])
    dots = ("<div class='dots'>" + "".join(f"<i class='d-{k}' title='{E(t)}'></i>" for k, t in marks)
            + f"<span>{len(ev['met'])} of {len(marks)} rules met</span></div>") if marks else ""
    reqs = (r.get("other_requirements") or [])[:3]
    also = f"<div class='also'><b>Also needs:</b> {E(' · '.join(reqs))}</div>" if reqs else ""
    return (f"<article class='oc oc-{cls}'>"
            f"<div class='oc-top'><span class='type'>{E(r.get('type', 'Scholarship'))}</span>"
            f"<span class='st st-{cls}'><i></i>{label}</span></div>"
            f"<h3 class='oc-name'>{E(r['name'])}</h3>"
            f"<div class='oc-sub'>{E(' · '.join(x for x in sub if x))}</div>"
            f"<div class='meter'><div class='bar'><i style='width:{ev['score']}%'></i></div><span>{ev['score']}% match</span></div>"
            f"{dots}<div class='oc-when'><span>When</span>{E(window_text(r))}</div>{lead}"
            f"<details><summary>Why this result</summary><ul class='checks'>{items}</ul>"
            f"<div class='covers'><b>Covers:</b> {E(r.get('covers', ''))}</div>{also}</details>"
            f"<a class='oc-link' href='{E(r.get('official_url', '#'))}' target='_blank' rel='noopener'>Official website &rarr;</a>"
            f"</article>")


def closing_soon(rows) -> str:
    today, soon = date.today(), []
    for r in rows:
        if r["_eval"]["status"] == "Not eligible" or not r.get("next_deadline"):
            continue
        if any(g.startswith("Finish your current degree") for g in r["_eval"]["gaps"]):
            continue  # is cycle me apply nahi kar sakta
        try:
            d = date.fromisoformat(r["next_deadline"])
        except ValueError:
            continue
        if 0 <= (d - today).days <= 120:
            soon.append((d, r))
    if not soon:
        return ""
    soon.sort(key=lambda x: x[0])
    items = "".join(
        f"<div class='cs'><div class='cs-d'><b>{d.strftime('%d')}</b>{d.strftime('%b')}</div><div>"
        f"<div class='cs-n'>{E(r['name'])}</div><div class='cs-t'>{E(r.get('type', 'Scholarship'))} · {(d - today).days} days left</div>"
        f"</div></div>" for d, r in soon[:6])
    return f"<div class='sec'>Closing soon for you</div><div class='cs-row'>{items}</div>"


# ---------- Tab 2: Matches ----------
with tab2:
    p = st.session_state.profile
    if not p:
        st.markdown("<div class='blank'><b>No matches yet</b><p>Add your CV in 'Your profile' or try a sample profile.</p></div>",
                    unsafe_allow_html=True)
    else:
        want = p.get("want_types") or engine.TYPES
        rows = [r for r in engine.match_all(p, ops) if r.get("type", "Scholarship") in want]
        ready = [r for r in rows if r["_eval"]["status"] == "Ready to apply"]
        almost = [r for r in rows if r["_eval"]["status"] == "Almost there"]
        st.markdown(viz.waffle(rows), unsafe_allow_html=True)
        st.markdown("<div class='sec'>At a glance</div>", unsafe_allow_html=True)
        v1, v2 = st.columns(2, gap="medium")
        v1.markdown(viz.by_type(rows), unsafe_allow_html=True)
        v2.markdown(viz.gap_impact(rows), unsafe_allow_html=True)
        st.markdown(viz.timeline(rows) + closing_soon(rows), unsafe_allow_html=True)
        st.markdown("<div class='sec'>Your matches</div>", unsafe_allow_html=True)
        kinds = st.pills("Type", sorted({r.get("type", "Scholarship") for r in rows}), selection_mode="multi",
                         label_visibility="collapsed")
        f2, f3 = st.columns([3, 2])
        pick = f2.multiselect("Country", sorted({r.get("country", "") for r in rows}), placeholder="All countries",
                              label_visibility="collapsed")
        show_no = f3.toggle("Show not a fit", value=False)
        shown = [r for r in rows if (not kinds or r.get("type", "Scholarship") in kinds)
                 and (not pick or r.get("country") in pick)
                 and (show_no or r["_eval"]["status"] != "Not eligible")]
        if not shown:
            st.markdown("<div class='blank'><b>Nothing matches these filters</b><p>Clear a filter or turn on 'Show not a fit'.</p></div>",
                        unsafe_allow_html=True)
        cols = st.columns(2, gap="medium")
        for i, r in enumerate(shown):
            cols[i % 2].markdown(card(r), unsafe_allow_html=True)

# ---------- Tab 3: Roadmap ----------
with tab3:
    p = st.session_state.profile
    lang = st.session_state.get("lang") or "English"
    if not p:
        st.markdown("<div class='blank'><b>Your roadmap starts with your profile</b><p>Add your CV in 'Your profile' first.</p></div>",
                    unsafe_allow_html=True)
    else:
        want = p.get("want_types") or engine.TYPES
        rows = [r for r in engine.match_all(p, ops)
                if r["_eval"]["status"] != "Not eligible" and r.get("type", "Scholarship") in want]
        h1, h2 = st.columns([3, 1.3])
        h1.markdown("<div class='sec' style='margin-top:6px'>Your next 12 months</div>", unsafe_allow_html=True)
        lang = h2.segmented_control("Language", ["English", "Roman Urdu"], default="English", key="lang",
                                    label_visibility="collapsed") or "English"
        if not rows:
            st.warning("No open matches yet. Try another degree level or turn off 'fully funded only'.")
        else:
            with st.container(key="card_road"):
                if not st.session_state.get("roadmap"):
                    st.markdown("<div class='card-h'>A month-by-month plan across your best matches</div>"
                                "<div class='card-sub'>Gap fixes first, then each application inside its real window.</div>",
                                unsafe_allow_html=True)
                if st.button("Build my 12-month roadmap", type="primary"):
                    with st.spinner("Lining up your best opportunities month by month..."):
                        st.session_state.roadmap = llm.roadmap(p, rows, lang)
                if st.session_state.get("roadmap"):
                    st.markdown(st.session_state.roadmap)
                    st.download_button("Download roadmap", st.session_state.roadmap, file_name="wazifa-roadmap.md")

            st.markdown("<div class='sec'>Apply to one opportunity</div>", unsafe_allow_html=True)
            with st.container(key="card_apply"):
                names = [f"{r['name']} · {r['_eval']['status']} · {r['_eval']['score']}%" for r in rows]
                i = st.selectbox("Choose an opportunity", range(len(rows)), format_func=lambda k: names[k])
                s = rows[i]
                ev = s.pop("_eval")
                colA, colB = st.columns(2)
                if colA.button("Build my action plan", type="primary", use_container_width=True):
                    with st.spinner("Planning your application..."):
                        st.session_state.plan = llm.action_plan(p, s, ev, lang)
                if colB.button("Draft my personal statement", use_container_width=True):
                    with st.spinner("Writing from your real story..."):
                        st.session_state.statement = llm.draft_statement(p, s)
                if st.session_state.get("plan"):
                    st.markdown(st.session_state.plan)
                    st.download_button("Download plan", st.session_state.plan, file_name="wazifa-plan.md")
                if st.session_state.get("statement"):
                    st.text_area("Personal statement draft (edit freely)", st.session_state.statement, height=360)
                    st.download_button("Download statement", st.session_state.statement, file_name="statement-draft.txt")

            q = st.chat_input("Ask anything about this opportunity, e.g. Can I apply in my final semester?")
            if q:
                with st.chat_message("user"):
                    st.write(q)
                with st.chat_message("assistant"):
                    st.write(llm.ask(q, p, s, lang))

_, model, provider = llm.get_client()
st.markdown(f"<footer class='foot'><span>Wazifa AI · Pak Angels GenAI Cohort 12 Mid Hackathon</span>"
            f"<span>Rules checked on official websites, 19 Dec 2026. Always confirm before applying.</span>"
            f"<span>AI: {E(provider or 'not connected')} · {E(model or '-')}</span></footer>", unsafe_allow_html=True)
