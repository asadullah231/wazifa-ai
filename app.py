"""Wazifa AI: free scholarship advisor for Pakistani students.
Flow: CV -> profile (AI) -> eligibility check on verified list (rules) -> gaps -> plan + statement (AI).
Design: passport + boarding pass. Har match ek boarding pass hai, stub pe visa stamp.
"""
import html
import io
import time
from pathlib import Path

import streamlit as st
from pypdf import PdfReader

import engine
import llm

st.set_page_config(page_title="Wazifa AI · Free opportunity advisor", page_icon="🎓", layout="wide")
st.markdown(f"<style>{(Path(__file__).parent / 'style.css').read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

E = html.escape

# country -> 3 letter code (boarding pass route)
CODES = {"UK": "GBR", "USA": "USA", "Germany": "DEU", "EU (multiple)": "EUR", "Japan": "JPN", "Turkey": "TUR",
         "Hungary": "HUN", "South Korea": "KOR", "China": "CHN", "Australia": "AUS", "Saudi Arabia": "SAU",
         "Netherlands": "NLD", "France": "FRA", "Pakistan": "PAK", "Switzerland": "CHE", "Canada": "CAN",
         "Philippines": "PHL", "Online": "WEB"}


def code(country: str) -> str:
    return CODES.get(country, "INT")


def window_text(s: dict) -> str:
    d = s.get("next_deadline")
    if d:
        try:
            from datetime import date
            return "Closes " + date.fromisoformat(d).strftime("%d %b %Y")
        except ValueError:
            return d
    w = (s.get("usual_window") or "See website").split(";")[0]
    return w[:70]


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
    if pick != "Try a sample":
        st.session_state.cv_text = SAMPLE_CV if pick.startswith("Graduate") else SAMPLE_STUDENT


if "profile" not in st.session_state:
    st.session_state.profile = None

scholarships = engine.load_scholarships()

# ---------- Sidebar ----------
with st.sidebar:
    st.markdown("<div class='side-brand'>Wazifa<span>.</span>AI</div>", unsafe_allow_html=True)
    st.caption("A free opportunity advisor for every Pakistani student.")
    lang = st.radio("Advice language", ["English", "Roman Urdu"], horizontal=True)
    _, model, provider = llm.get_client()
    st.caption(f"AI: {provider or 'not connected'} · {model or 'add GROQ_API_KEY'}")
    st.markdown("<div class='section-lbl' style='margin-top:18px'>How it works</div>"
                "<ol class='side-steps'><li>Reads your CV</li><li>Checks each opportunity's official rules</li>"
                "<li>Shows what you are missing</li><li>Plans your next 12 months</li></ol>", unsafe_allow_html=True)
    st.caption("Rules come from official websites, checked 19 Dec 2026. Always confirm dates on the official link before applying.")

# ---------- Hero: passport cover + departures board ----------
dests = []
for s in scholarships:
    c = code(s.get("country", ""))
    if c not in dests and c != "PAK":
        dests.append(c)
tiles = "".join(f"<span class='tile'>{c}</span>" for c in dests)
from collections import Counter
by_type = Counter(s.get("type", "Scholarship") for s in scholarships)
type_line = " &nbsp;·&nbsp; ".join(f"<b>{n}</b> {t.lower()}{'s' if n > 1 else ''}" for t, n in by_type.most_common())
st.markdown(
    "<div class='hero'>"
    "<div class='hero-eyebrow'>Scholarships · Fellowships · Exchanges · Internships · Summer schools · Competitions</div>"
    "<div class='hero-title'>Which opportunities will <em>actually</em> take you?</div>"
    f"<p class='hero-sub'>Upload your CV. Wazifa checks it against the official rules of {len(scholarships)} opportunities, "
    "shows exactly what you are missing, and plans your next 12 months. No consultant, no fee.</p>"
    "<div class='board'><span class='board-lbl'>DEPARTURES</span><span class='tile home'>PAK</span>"
    f"<span class='board-arrow'>&rarr;</span>{tiles}</div>"
    f"<div class='facts'>{type_line} &nbsp;·&nbsp; all checked on official sites &nbsp;·&nbsp; <b>Rs 0</b> to use</div>"
    "</div>", unsafe_allow_html=True)
st.write("")

tab1, tab2, tab3 = st.tabs(["1 · Your profile", "2 · Your matches", "3 · Roadmap and applications"])

# ---------- Tab 1: Profile ----------
with tab1:
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.markdown("<div class='section-lbl'>Tell us about yourself</div>", unsafe_allow_html=True)
        up = st.file_uploader("Upload your CV (PDF)", type=["pdf"])
        text = st.text_area("Or write it here", height=190, key="cv_text",
                            placeholder="Degree, CGPA, English test, work experience, projects, what you want to study...")
        b1, b2 = st.columns([1, 2])
        b1.selectbox("Try a sample", ["Try a sample", "Graduate (Ali)", "Student (Sara)"], key="sample_pick",
                     label_visibility="collapsed", on_change=load_sample)
        if "(sample profile" in text:
            st.caption("Sample profile loaded. Not a real person.")
        go = b2.button("Analyse my profile", type="primary", use_container_width=True)

    if go:
        raw = text or ""
        if up:
            reader = PdfReader(io.BytesIO(up.read()))
            raw = "\n".join((p.extract_text() or "") for p in reader.pages) + "\n" + raw
        if not raw.strip():
            left.warning("Upload a CV or write a few lines about yourself.")
        else:
            with left.status("Wazifa agent at work...", expanded=True) as status:
                st.write("Reading your CV")
                try:
                    prof = llm.extract_profile(raw)
                except Exception as e:
                    status.update(label="Could not reach the AI", state="error")
                    st.error(str(e))
                    st.stop()
                st.write(f"Checking {len(scholarships)} scholarships against their official rules")
                time.sleep(0.4)
                st.write("Finding gaps you can fix")
                st.session_state.profile = prof
                status.update(label="Done. Open 'Your matches'.", state="complete")

    with right:
        p = st.session_state.profile
        if not p:
            st.markdown(
                "<div class='datapage'><div class='datapage-head'>Your profile page</div>"
                "<div class='datapage-body'><div class='dp-f wide'><div class='v' style='font-weight:500;color:#5E6E66'>"
                "Your details will appear here after the analysis, so you can check and correct them.</div></div></div>"
                "<div class='mrz'>P&lt;PAK&lt;&lt;STUDENT&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;</div></div>",
                unsafe_allow_html=True)
        else:
            page = st.container()  # data page baad me bharte hain taake edits foran dikhen
            with st.expander("Correct the details", expanded=False):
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
            p["want_types"] = st.multiselect("What are you looking for?", engine.TYPES, default=p.get("want_types") or engine.TYPES)
            p["full_funding_only"] = st.checkbox("Scholarships: fully funded only", value=True)
            name = p.get("name") or "Student"
            chips = "".join(f"<span class='chip'>{E(a)}</span>" for a in (p.get("achievements") or [])[:5])
            mrz = "P&lt;PAK&lt;&lt;" + E(name.upper()[:24]).replace(" ", "&lt;") + "&lt;" * 14
            yrs = float(p.get("work_experience_years") or 0)
            fields = [("Name", name), ("Field", p.get("field") or "-"), ("Next degree", p.get("target_level") or "-"),
                      ("CGPA", p.get("cgpa") or "-"), ("English test", p.get("english_test") or "None yet"),
                      ("Experience", f"{yrs:g} year" + ("" if yrs == 1 else "s")), ("Age", p.get("age") or "-"),
                      ("Now", engine.stage_of(p) or "-")]
            body = "".join(f"<div class='dp-f'><div class='k'>{k}</div><div class='v'>{E(str(v))}</div></div>" for k, v in fields)
            if chips:
                body += f"<div class='dp-f wide'><div class='k'>Strengths found</div><div class='v'>{chips}</div></div>"
            page.markdown(f"<div class='datapage'><div class='datapage-head'>What we understood</div>"
                          f"<div class='datapage-body'>{body}</div><div class='mrz'>{mrz}</div></div>",
                          unsafe_allow_html=True)


def boarding_pass(r: dict) -> str:
    ev = r["_eval"]
    cls, stamp, sub = {"Ready to apply": ("ready", "Ready", "to apply"),
                       "Almost there": ("almost", "Almost", "fixable gaps")}.get(ev["status"], ("no", "Not a fit", "this cycle"))
    items = "".join(f"<li class='ok'>{E(m)}</li>" for m in ev["met"])
    items += "".join(f"<li class='fix'><span class='tag'>To fix</span>{E(g)}</li>" for g in ev["gaps"])
    items += "".join(f"<li class='chk'><span class='tag'>Check</span>{E(x)}</li>" for x in ev.get("checks", []))
    items += "".join(f"<li class='no'><span class='tag'>Blocks you</span>{E(x)}</li>" for x in ev["blockers"])
    meta = f"<span>{E(r.get('funding', ''))}</span>" + "".join(f"<span>{E(l)}</span>" for l in r.get("levels", []))
    reqs = (r.get("other_requirements") or [])[:2]
    also = f"<div class='bp-also'><span class='tag'>Also needs</span>{E(' · '.join(reqs))}</div>" if reqs else ""
    dur = f"<div class='k'>Duration</div><div class='w'>{E(r['duration'])}</div>" if r.get("duration") else ""
    ctry = r.get("country", "")
    return (f"<div class='bp bp-{cls}'><div class='bp-main'>"
            f"<div class='bp-route'><span class='code'>PAK</span><span class='path'></span>"
            f"<span class='code'>{code(ctry)}</span><span class='ctry'>{E(ctry)}</span>"
            f"<span class='kind'>{E(r.get('type', 'Scholarship'))}</span></div>"
            f"<div class='bp-name'>{E(r['name'])}</div><div class='bp-meta'>{meta}</div>"
            f"<div class='bp-covers'>{E(r.get('covers', ''))}</div><ul class='bp-checks'>{items}</ul>{also}"
            f"<a class='bp-link' href='{E(r.get('official_url', '#'))}' target='_blank' rel='noopener'>Official website &#8599;</a></div>"
            f"<div class='bp-stub'><div class='k'>Match</div><div class='v'>{ev['score']}%</div>"
            f"<div class='k'>Window</div><div class='w'>{E(window_text(r))}</div>{dur}"
            f"<div class='stamp'>{stamp}<small>{sub}</small></div></div></div>")


def deadline_radar(rows) -> str:
    """Agle 120 din me band hone wale (sirf jo official date wale hain)."""
    from datetime import date
    today, soon = date.today(), []
    for r in rows:
        if r["_eval"]["status"] == "Not eligible" or not r.get("next_deadline"):
            continue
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
        f"<div class='rd'><div class='rd-d'>{d.strftime('%d %b')}</div><div class='rd-n'>{E(r['name'])}</div>"
        f"<div class='rd-t'>{E(r.get('type', 'Scholarship'))} · {(d - today).days} days left</div></div>" for d, r in soon[:8])
    return f"<div class='radar'><div class='section-lbl'>Closing soon for you</div><div class='rd-row'>{items}</div></div>"


# ---------- Tab 2: Matches ----------
with tab2:
    p = st.session_state.profile
    if not p:
        st.info("Start in 'Your profile'. Upload a CV or try the sample profile.")
    else:
        want = p.get("want_types") or engine.TYPES
        rows = [r for r in engine.match_all(p, scholarships) if r.get("type", "Scholarship") in want]
        ready = [r for r in rows if r["_eval"]["status"] == "Ready to apply"]
        almost = [r for r in rows if r["_eval"]["status"] == "Almost there"]
        st.markdown(
            "<div class='sumboard'>"
            f"<div class='sum ok'><div class='n'>{len(ready)}</div><div class='t'>Ready to apply</div></div>"
            f"<div class='sum fix'><div class='n'>{len(almost)}</div><div class='t'>Almost there, gaps you can fix</div></div>"
            f"<div class='sum off'><div class='n'>{len(rows) - len(ready) - len(almost)}</div><div class='t'>Not a fit this cycle</div></div>"
            "</div>", unsafe_allow_html=True)
        radar = deadline_radar(rows)
        if radar:
            st.markdown(radar, unsafe_allow_html=True)
        f1, f2 = st.columns([3, 2])
        countries = sorted({r.get("country", "") for r in rows})
        kinds = f1.multiselect("Type", sorted({r.get("type", "Scholarship") for r in rows}))
        pick = f1.multiselect("Country", countries)
        f2.write("")
        show_no = f2.toggle("Show ones you are not eligible for", value=False)
        for r in rows:
            if kinds and r.get("type", "Scholarship") not in kinds:
                continue
            if pick and r.get("country") not in pick:
                continue
            if r["_eval"]["status"] == "Not eligible" and not show_no:
                continue
            st.markdown(boarding_pass(r), unsafe_allow_html=True)

# ---------- Tab 3: Plan ----------
with tab3:
    p = st.session_state.profile
    if not p:
        st.info("Start in 'Your profile'. Upload a CV or try the sample profile.")
    else:
        want = p.get("want_types") or engine.TYPES
        rows = [r for r in engine.match_all(p, scholarships)
                if r["_eval"]["status"] != "Not eligible" and r.get("type", "Scholarship") in want]
        if rows:
            st.markdown("<div class='section-lbl'>Your next 12 months</div>", unsafe_allow_html=True)
            if st.button("Build my 12-month roadmap", type="primary"):
                with st.spinner("Lining up your best opportunities month by month..."):
                    st.session_state.roadmap = llm.roadmap(p, rows, lang)
            if st.session_state.get("roadmap"):
                with st.container(key="road_panel"):
                    st.markdown(st.session_state.roadmap)
                    st.download_button("Download roadmap", st.session_state.roadmap, file_name="wazifa-roadmap.md")
            st.markdown("<div class='section-lbl' style='margin-top:26px'>Apply to one opportunity</div>", unsafe_allow_html=True)
        if not rows:
            st.warning("No open matches yet. Try another degree level or untick 'Fully funded only'.")
        else:
            names = [f"{r['name']} ({r['_eval']['status']}, {r['_eval']['score']}%)" for r in rows]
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
                with st.container(key="plan_panel"):
                    st.markdown("### Action plan")
                    st.markdown(st.session_state.plan)
                    st.download_button("Download plan", st.session_state.plan, file_name="wazifa-plan.md")
            if st.session_state.get("statement"):
                st.markdown("### Personal statement draft")
                st.text_area("Edit freely", st.session_state.statement, height=380)
                st.download_button("Download statement", st.session_state.statement, file_name="statement-draft.txt")

            st.markdown("### Ask about this opportunity")
            q = st.chat_input("e.g. Can I apply in my final semester?")
            if q:
                with st.chat_message("user"):
                    st.write(q)
                with st.chat_message("assistant"):
                    st.write(llm.ask(q, p, s, lang))

st.markdown("<div class='foot'>Wazifa AI · Built for Pak Angels GenAI Cohort 12 Mid Hackathon · "
            "Always confirm dates and rules on the official website before applying.</div>", unsafe_allow_html=True)
