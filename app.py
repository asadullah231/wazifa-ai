"""Wazifa AI: free opportunity advisor for Pakistani students.
Flow: CV -> profile (AI) -> eligibility check on verified list (rules) -> gaps -> roadmap, plan, statement (AI).
Design: modern SaaS. Streamlit ka sidebar/header chhupa ke apna navbar, cards grid, segmented tabs.
"""
import html
import io
import time
import uuid
from collections import Counter
from datetime import date
from pathlib import Path

import streamlit as st
from pypdf import PdfReader

import agent
import auth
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


STATUS = {"Ready to apply": ("ready", "Ready to apply"), "Almost there": ("almost", "Almost there")}


TYPE_SLUG = {t: t.lower().replace(" ", "-") for t in engine.TYPES}


def card(r: dict) -> str:
    """Ticket: match ring + naam + deadline countdown. Detail 'Why this result' me."""
    ev = r["_eval"]
    cls, label = STATUS.get(ev["status"], ("no", "Not a fit"))
    typ = r.get("type", "Scholarship")
    sub = [r.get("country", ""), r.get("funding", "")] + (r.get("levels") or [])[:2]
    lead = ""
    if ev["gaps"]:
        lead = f"<div class='mc-lead fix'>To fix: {E(ev['gaps'][0])}</div>"
    elif ev["blockers"]:
        lead = f"<div class='mc-lead no'>Blocked: {E(ev['blockers'][0])}</div>"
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
    chip = ""
    try:
        d = date.fromisoformat(r.get("next_deadline") or "")
        left = (d - date.today()).days
        if left >= 0:
            chip = (f"<span class='mc-days{' hot' if left <= 60 else ''}'><b>{left} days left</b>"
                    f"<small>Closes {d.strftime('%d %b')}</small></span>")
    except ValueError:
        pass
    lft = f"<span class='mc-when'>{E(window_text(r))}</span>"
    if chip:
        lft = chip
    return (f"<article class='mc mc-{cls}' id='{viz.anchor(r)}'>"
            f"<div class='mc-top'><span>{E(typ)}</span><span class='mc-st'><i></i>{label}</span></div>"
            f"<h3 class='mc-name'>{E(r['name'])}</h3>"
            f"<div class='mc-sub'>{E(' · '.join(x for x in sub if x))}</div>{lead}"
            f"<div class='mc-foot'><div class='mc-pct'><b>{ev['score']}%</b><span>match</span></div>{lft}</div>"
            f"<div class='mc-act'><details><summary>Why this result</summary>{dots}<ul class='checks'>{items}</ul>"
            f"<div class='covers'><b>Covers:</b> {E(r.get('covers', ''))}</div>{also}</details>"
            f"<a href='{E(r.get('official_url', '#'))}' target='_blank' rel='noopener'>Official site &#8599;</a></div>"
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
        f"<a class='cs' href='#{viz.anchor(r)}' title='See details'><div class='cs-d'><b>{d.strftime('%d')}</b>{d.strftime('%b')}</div><div>"
        f"<div class='cs-n'>{E(r['name'])}</div><div class='cs-t'>{E(r.get('type', 'Scholarship'))} · {(d - today).days} days left</div>"
        f"</div></a>" for d, r in soon[:6])
    return f"<div class='sec'>Closing soon for you</div><div class='cs-row'>{items}</div>"



ops = engine.load_scholarships()

# ---------- Goals: why the student is here ----------
GOALS = {
    "Fully funded Masters or PhD abroad": ["Scholarship"],
    "Internship or research experience": ["Internship"],
    "Fellowship or leadership program": ["Fellowship", "Leadership program"],
    "Research funding (PhD or postdoc)": ["Research grant"],
    "Competitions and prizes": ["Competition"],
    "Summer school or exchange": ["Summer school", "Exchange program"],
}
REGIONS = {
    "UK": ["UK"], "USA and Canada": ["USA", "Canada"],
    "Europe": ["Germany", "EU (multiple)", "Hungary", "Netherlands", "France", "Switzerland", "Turkey"],
    "East Asia": ["Japan", "South Korea", "China", "Philippines"], "Middle East": ["Saudi Arabia"],
    "Australia": ["Australia"], "Online": ["Online"], "Pakistan": ["Pakistan"],
}
ANYWHERE = ("Multiple", "Multiple (outside Pakistan)", "Pakistan (study abroad)")  # har region me chalte hain

for k, v in {"user": None, "goals": None, "profile": None, "step": 1}.items():
    st.session_state.setdefault(k, v)


def persist():
    u = st.session_state.user
    if not u:
        return
    g, p = st.session_state.goals or {}, st.session_state.profile
    if not u.get("demo"):
        auth.save_state(u["email"], {"goals": g, "profile": p})
    salt, h = ("", "") if u.get("demo") else auth.secret(u["email"])
    agent.sync(u["email"], u["name"], g, p, g.get("agent_on", False), salt, h)  # agent ka store (n8n)


def sign_out():
    for k in list(st.session_state.keys()):
        del st.session_state[k]


def relevant(p, g):
    """Sirf wo jo student ke goal, stage aur region se mile."""
    types = {t for goal in g["goals"] for t in GOALS.get(goal, [])}
    allowed = {c for reg in g.get("regions") or [] for c in REGIONS.get(reg, [])}
    rows = []
    for r in engine.match_all(p, ops):
        if r.get("type", "Scholarship") not in types:
            continue
        c = r.get("country", "")
        if allowed and c not in allowed and c not in ANYWHERE:
            continue
        rows.append(r)
    return rows


def apply_goals(p, g):
    p["current_stage"] = g["stage"]
    if g.get("degree"):
        p["target_level"] = g["degree"]
    p["want_types"] = sorted({t for goal in g["goals"] for t in GOALS.get(goal, [])})
    p.setdefault("full_funding_only", True)
    return p


def topbar(show_user=True):
    u = st.session_state.user
    with st.container(key="topbar"):
        if not (show_user and u):
            # landing: brand left, chip bilkul right edge pe
            st.markdown(f"<div class='tb'><div class='brand'><span class='logo'>W</span>Wazifa AI</div>"
                        f"<span class='chip-soft'><i class='dot'></i>{len(ops)} verified opportunities</span></div>",
                        unsafe_allow_html=True)
            return
        c1, c2, c3 = st.columns([6, 3, 1.3], vertical_alignment="center")
        c1.markdown("<div class='brand'><span class='logo'>W</span>Wazifa AI</div>", unsafe_allow_html=True)
        if show_user and u:
            c2.markdown(f"<div class='me'><span class='avatar sm'>{E(u['name'][:1].upper())}</span>{E(u['name'])}"
                        f"{' · demo' if u.get('demo') else ''}</div>", unsafe_allow_html=True)
            c3.button("Sign out", on_click=sign_out)
        else:
            c2.markdown(f"<div class='me'><span class='chip-soft'><i class='dot'></i>{len(ops)} verified opportunities</span></div>",
                        unsafe_allow_html=True)


def stepper(n):
    names = ["Your goal", "About you", "Your CV"]
    st.markdown("<div class='stepper'>" + "".join(
        f"<div class='stp{' on' if i + 1 == n else ''}{' done' if i + 1 < n else ''}'><b>{'&#10003;' if i + 1 < n else i + 1}</b>{t}</div>"
        for i, t in enumerate(names)) + "</div>", unsafe_allow_html=True)


# ================= 0. Email ka Yes / Not for me link =================
qp = st.query_params
if qp.get("answer") in ("yes", "no") and qp.get("id") and qp.get("t") and not st.session_state.get("answered"):
    res = agent.answer(qp.get("id"), qp.get("t"), qp.get("answer"))
    st.session_state.answered = True
    if res and qp.get("answer") == "yes":
        st.toast(f"Great. {res.get('title') or 'This opportunity'} is marked as applying. Sign in to open your application pack.")
    elif res:
        st.toast("Got it. We removed it from your list and will keep looking.")
    else:
        st.toast("This link has expired. Sign in to see your list.")
    st.query_params.clear()

# ================= 1. Landing + sign in =================
if not st.session_state.user:
    topbar(show_user=False)
    providers = ["Chevening", "Fulbright", "Erasmus Mundus", "DAAD", "CERN", "KAUST", "MEXT", "Gates Cambridge",
                 "Humboldt", "Google Summer of Code", "World Bank", "Hult Prize"]
    st.markdown(
        "<section class='hero'>"
        "<div class='hero-pill'>Built for Pakistani students · checked on official websites</div>"
        "<h1 class='hero-h'>Find every <span class='rot'><span>scholarship</span><span>fellowship</span>"
        "<span>internship</span><span>scholarship</span></span><br>you can actually win.</h1>"
        f"<p class='hero-p'>Tell us your goal and upload your CV. Wazifa checks you against the real rules of {len(ops)} "
        "opportunities and shows only the ones that fit you. No consultant, no fee.</p>"
        "<div class='trust'><span>Includes</span>" + "".join(f"<em>{p}</em>" for p in providers) + "</div>"
        "</section>", unsafe_allow_html=True)
    _, mid, _ = st.columns([1, 1.25, 1])
    with mid:
        with st.container(key="card_auth"):
            t_in, t_up = st.tabs(["Sign in", "Create account"])
            with t_in:
                with st.form("signin", border=False):
                    em = st.text_input("Email", autocomplete="email")
                    pw = st.text_input("Password", type="password", autocomplete="current-password")
                    if st.form_submit_button("Sign in", type="primary", use_container_width=True):
                        user, err = auth.sign_in(em, pw)
                        if err and agent.connected():  # Streamlit restart ke baad local db khali ho sakta hai
                            remote, _ = agent.feed((em or "").strip().lower())
                            if remote:
                                user, err = auth.sign_in_remote(em, pw, remote)
                        if err:
                            st.error(err)
                        else:
                            saved = auth.load_state(user["email"])
                            st.session_state.update(user=user, goals=saved.get("goals"), profile=saved.get("profile"))
                            st.rerun()
            with t_up:
                with st.form("signup", border=False):
                    nm = st.text_input("Your name", autocomplete="name")
                    em2 = st.text_input("Email ", autocomplete="email")
                    pw2 = st.text_input("Password (at least 6 characters)", type="password", autocomplete="new-password")
                    if st.form_submit_button("Create my account", type="primary", use_container_width=True):
                        user, err = auth.sign_up(nm, em2, pw2)
                        if err:
                            st.error(err)
                        else:
                            st.session_state.update(user=user)
                            persist()
                            st.rerun()
        if st.button("Just looking? Continue with a demo account", use_container_width=True):
            st.session_state.user = {"email": f"demo-{uuid.uuid4().hex[:8]}@wazifa.app", "name": "Demo student", "demo": True}  # har judge ka apna feed
            st.rerun()
        st.caption("Your CV and answers are only used to find your matches.")
    st.stop()

# ================= 2. Onboarding =================
g = st.session_state.goals
if not g or not g.get("done") or not st.session_state.profile:
    topbar()
    g = st.session_state.goals = g or {"goals": [], "stage": None, "degree": None, "regions": [], "done": False}
    step = 3 if g.get("done") else st.session_state.step
    _, mid, _ = st.columns([1, 2.4, 1])
    with mid:
        stepper(step)
        with st.container(key="card_onb"):
            if step == 1:
                st.markdown("<div class='q'>What brings you to Wazifa?</div>"
                            "<div class='card-sub'>Pick everything you want. We will only show you these.</div>", unsafe_allow_html=True)
                pick = st.pills("Goals", list(GOALS), selection_mode="multi", default=g["goals"] or None,
                                label_visibility="collapsed", key="pick_goals")
                with st.container(key="nav1"):
                    nxt = st.button("Continue", type="primary", disabled=not pick)
                if nxt:
                    g["goals"] = list(pick)
                    st.session_state.step = 2
                    st.rerun()
            elif step == 2:
                st.markdown("<div class='q'>Where are you right now?</div>", unsafe_allow_html=True)
                stage = st.pills("Stage", engine.STAGES, default=g["stage"], label_visibility="collapsed", key="pick_stage")
                degree = None
                if "Fully funded Masters or PhD abroad" in g["goals"] or "Research funding (PhD or postdoc)" in g["goals"]:
                    st.markdown("<div class='q sm'>Which degree do you want next?</div>", unsafe_allow_html=True)
                    degree = st.pills("Degree", ["Masters", "PhD", "Postdoc"], default=g.get("degree"),
                                      label_visibility="collapsed", key="pick_degree")
                st.markdown("<div class='q sm'>Where would you like to go?</div>"
                            "<div class='card-sub'>Leave empty for anywhere.</div>", unsafe_allow_html=True)
                regions = st.pills("Regions", list(REGIONS), selection_mode="multi", default=g["regions"] or None,
                                   label_visibility="collapsed", key="pick_regions")
                with st.container(key="nav2"):
                    b1, b2 = st.columns(2)
                    back = b1.button("Back")
                    nxt = b2.button("Continue", type="primary", disabled=not stage)
                if back:
                    st.session_state.step = 1
                    st.rerun()
                if nxt:
                    g.update(stage=stage, degree=degree, regions=list(regions or []))
                    st.session_state.step = 3
                    if st.session_state.profile:  # CV pehle se hai: seedha matches
                        g["done"] = True
                        st.session_state.profile = apply_goals(st.session_state.profile, g)
                        persist()
                    st.rerun()
            else:
                st.markdown("<div class='q'>Now your CV</div>"
                            "<div class='card-sub'>Upload a PDF or write a few lines. We read your CGPA, tests, experience and achievements.</div>",
                            unsafe_allow_html=True)
                up = st.file_uploader("CV (PDF)", type=["pdf"])
                text = st.text_area("Or write it here", height=150, key="cv_text",
                                    placeholder="Degree, CGPA, English test, work experience, projects...")
                with st.container(key="nav3"):
                    b0, b1, b2 = st.columns([1, 1.6, 2])
                    back = b0.button("Back")
                    b1.selectbox("Sample", ["Try a sample profile", "Graduate (Ali)", "Student (Sara)"], key="sample_pick",
                                 label_visibility="collapsed", on_change=load_sample)
                    go = b2.button("Show my matches", type="primary", use_container_width=True)
                if back:
                    g["done"] = False
                    st.session_state.step = 2
                    st.rerun()
                if "(sample profile" in (text or ""):
                    st.caption("Sample profile loaded. Not a real person.")
                if go:
                    raw = text or ""
                    if up:
                        reader = PdfReader(io.BytesIO(up.read()))
                        raw = "\n".join((pg.extract_text() or "") for pg in reader.pages) + "\n" + raw
                    if not raw.strip():
                        st.warning("Upload a CV or write a few lines about yourself.")
                    else:
                        with st.status("Reading your CV...", expanded=True) as status:
                            try:
                                prof = llm.extract_profile(raw)
                            except Exception as e:
                                status.update(label="Could not reach the AI", state="error")
                                st.error(str(e))
                                st.stop()
                            st.write(f"Checking {len(ops)} opportunities against their official rules")
                            time.sleep(0.3)
                            st.write("Keeping only what fits your goals")
                            g["done"] = True
                            st.session_state.profile = apply_goals(prof, g)
                            persist()
                        st.rerun()
    st.stop()

# ================= 3. The app: only what fits =================
topbar()
p = st.session_state.profile = llm._clean_profile(st.session_state.profile)  # purane/ajeeb AI jawab bhi theek type me
rows = relevant(p, g)
name = str(p.get("name") or st.session_state.user["name"]).split(" (")[0]
goal_chips = "".join(f"<span class='gchip'>{E(x)}</span>" for x in g["goals"])
where = ", ".join(g.get("regions") or []) or "Anywhere"
h1, h2 = st.columns([5, 1.4], vertical_alignment="bottom")
h1.markdown(f"<div class='hello'>Hi {E(name.split()[0])}, here is what fits you</div>"
            f"<div class='gline'>{goal_chips}<span class='gwhere'>{E(g['stage'])} · {E(where)}</span></div>",
            unsafe_allow_html=True)
with h2.container(key="chg"):
    chg = st.button("Change my goals")
if chg:
    g["done"] = False
    st.session_state.step = 1
    st.rerun()

tab1, tab_ag, tab2, tab3 = st.tabs(["Matches", "Agent", "Roadmap", "Profile"])

with tab1:
    if not rows:
        st.markdown("<div class='blank'><b>Nothing in our list fits these goals yet</b>"
                    "<p>Try adding a goal or another region with 'Change my goals'.</p></div>", unsafe_allow_html=True)
    else:
        st.markdown(viz.waffle(rows) + closing_soon(rows), unsafe_allow_html=True)
        st.markdown("<div class='sec'>Your matches</div>", unsafe_allow_html=True)
        f1, f3 = st.columns([3, 1.2], vertical_alignment="center")
        kinds = f1.pills("Type", sorted({r.get("type", "Scholarship") for r in rows}), selection_mode="multi",
                         label_visibility="collapsed")
        with f3.container(key="showno"):
            show_no = st.toggle("Show not a fit", value=False)
        shown = [r for r in rows if (not kinds or r.get("type", "Scholarship") in kinds)
                 and (show_no or r["_eval"]["status"] != "Not eligible")]
        if not shown:
            st.markdown("<div class='blank'><b>Nothing open right now</b><p>Turn on 'Show not a fit' to see what blocks you.</p></div>",
                        unsafe_allow_html=True)
        else:
            # ek hi grid: phone pe 1 column, laptop 2-3, badi screen 4
            st.markdown("<div class='mc-grid'>" + "".join(card(r) for r in shown) + "</div>", unsafe_allow_html=True)
        st.markdown("<div class='sec'>The full picture</div>", unsafe_allow_html=True)
        v1, v2 = st.columns(2, gap="medium")
        v1.markdown(viz.by_type(rows), unsafe_allow_html=True)
        v2.markdown(viz.gap_impact(rows), unsafe_allow_html=True)
        st.markdown(viz.timeline(rows), unsafe_allow_html=True)

STEPS = [("searching", "Searching the web for new opportunities that fit your goals"),
         ("reading", "Reading each official page and drafting your application packs")]


def agent_feed_html(f):
    f = {k: (v.replace(" — ", ", ").replace("—", ", ") if isinstance(v, str) else v) for k, v in f.items()}
    badge = ("<span class='st st-ready'><i></i>You're applying</span>" if f.get("answer") == "yes"
             else "<span class='st st-almost'><i></i>New · pack ready</span>")
    return (f"<article class='oc oc-ready'><div class='oc-top'><span class='type'>Found by your agent</span>"
            f"{badge}</div>"
            f"<h3 class='oc-name'>{E(f.get('title', ''))}</h3><div class='oc-sub'>{E(f.get('org', ''))}</div>"
            f"<div class='oc-when'><span>When</span>{E(f.get('deadline') or 'Check the official page')}</div>"
            f"<div class='lead fix' style='background:var(--accent-soft);color:var(--accent-ink)'>{E(f.get('why', ''))}</div>"
            f"<a class='oc-link' href='{E(f.get('url', '#'))}' target='_blank' rel='noopener'>Official website &rarr;</a></article>")


with tab_ag:
    me = st.session_state.user["email"]
    if not agent.connected():
        st.markdown("<div class='blank'><b>The agent is not connected on this server</b>"
                    "<p>Add WAZIFA_AGENT_URL and WAZIFA_AGENT_KEY to the app secrets.</p></div>", unsafe_allow_html=True)
    else:
        with st.container(key="card_agent"):
            st.markdown("<div class='ag-h'><span class='ag-dot'></span>Your AI agent</div>"
                        "<div class='card-sub'>Upload your CV once and leave the rest to it. It searches the web for new "
                        "opportunities that fit your goals, reads each official page and drafts your application. "
                        "You review and submit.</div>"
                        "<div class='ag-flow'><span>1 · Search the web</span><span>2 · Check the rules</span>"
                        "<span>3 · Draft your application</span><span>4 · You submit</span></div>", unsafe_allow_html=True)
            a1, a2 = st.columns([3, 2], vertical_alignment="center")
            on = a1.toggle("Check for me every morning (8 AM)", value=bool(g.get("agent_on")))
            if on != bool(g.get("agent_on")):
                g["agent_on"] = on
                persist()
                st.toast("Your agent will check every morning." if on else "Daily checks turned off.")
            go = a2.button("Run my agent now", type="primary")
        if go:
            persist()  # agent ko latest goals + CV mile
            if not agent.run(me):
                st.error("Could not start the agent. Try again in a minute.")
            else:
                with st.status("Your agent is working...", expanded=True) as box:
                    shown, last = set(), ""
                    for _ in range(45):
                        time.sleep(4)
                        stu, _f = agent.feed(me)
                        last = (stu or {}).get("status") or ""
                        for key, label in STEPS:
                            if key in last and key not in shown:
                                shown.add(key)
                                box.write(label)
                        if last.startswith("done"):
                            break
                    if last.startswith("done"):
                        box.update(label=last.replace("done: ", "Done: ").capitalize(), state="complete")
                    else:
                        box.update(label="Still working. Check back in a minute.", state="running")
        stu, items = agent.feed(me)
        items = [f for f in items if f.get("answer") != "no"]  # "Not for me" wale chhupa do
        if stu and stu.get("last_run"):
            try:  # n8n UTC deta hai, Pakistan time me dikhao
                from datetime import datetime, timedelta, timezone
                when = datetime.fromisoformat(str(stu["last_run"]).replace("Z", "+00:00")).astimezone(
                    timezone(timedelta(hours=5))).strftime("%d %b, %I:%M %p")
            except ValueError:
                when = str(stu["last_run"])[:16]
            st.caption(f"Last run {when} PKT · {(stu.get('status') or '').split(': ', 1)[-1]}")
        if not items:
            st.markdown("<div class='blank'><b>Nothing found yet</b><p>Press 'Run my agent now'. It takes about a minute.</p></div>",
                        unsafe_allow_html=True)
        else:
            st.markdown(f"<div class='sec'>{len(items)} found for you, each with an application pack</div>", unsafe_allow_html=True)
            for i, f in enumerate(items):
                st.markdown(agent_feed_html(f), unsafe_allow_html=True)
                if not f.get("answer"):
                    y, n_, _sp = st.columns([2, 1.2, 3])
                    if y.button("Yes, I want to apply", key=f"y{i}", type="primary", use_container_width=True):
                        agent.answer(f.get("id"), f.get("token"), "yes")
                        st.rerun()
                    if n_.button("Not for me", key=f"n{i}", use_container_width=True):
                        agent.answer(f.get("id"), f.get("token"), "no")
                        st.rerun()
                with st.expander("Open the application pack"):
                    st.markdown((f.get("pack") or "").replace(" — ", ", ").replace("—", ", "))
                    st.download_button("Download pack", f.get("pack") or "", key=f"dl{i}",
                                       file_name=f"wazifa-pack-{i + 1}.md")

with tab2:
    open_rows = [r for r in rows if r["_eval"]["status"] != "Not eligible"]
    hh1, hh2 = st.columns([3, 1.3], vertical_alignment="center")
    hh1.markdown("<div class='sec sec0'>Your next 12 months</div>", unsafe_allow_html=True)
    with hh2.container(key="langbar"):
        lang = st.segmented_control("Language", ["English", "Roman Urdu"], default="English", key="lang",
                                    label_visibility="collapsed") or "English"
    if not open_rows:
        st.warning("No open matches yet. Try 'Change my goals' or correct your details in 'Profile'.")
    else:
        with st.container(key="card_road"):
            if not st.session_state.get("roadmap"):
                st.markdown("<div class='card-h'>A month-by-month plan across your best matches</div>"
                            "<div class='card-sub'>Gap fixes first, then each application inside its real window.</div>",
                            unsafe_allow_html=True)
            if st.button("Build my 12-month roadmap", type="primary"):
                with st.spinner("Lining up your best opportunities month by month..."):
                    st.session_state.roadmap = llm.roadmap(p, open_rows, lang)
            if st.session_state.get("roadmap"):
                st.markdown(st.session_state.roadmap)
                st.download_button("Download roadmap", st.session_state.roadmap, file_name="wazifa-roadmap.md")

        st.markdown("<div class='sec'>Apply to one opportunity</div>", unsafe_allow_html=True)
        with st.container(key="card_apply"):
            names = [f"{r['name']} · {r['_eval']['status']} · {r['_eval']['score']}%" for r in open_rows]
            i = st.selectbox("Choose an opportunity", range(len(open_rows)), format_func=lambda k: names[k])
            s = dict(open_rows[i])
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

with tab3:
    left, right = st.columns([7, 5], gap="large")
    with left:
        with st.container(key="card_profile"):
            page = st.container()
            with st.expander("Correct the details"):
                p["target_level"] = st.selectbox("Next degree", engine.LEVELS,
                                                 index=engine.LEVELS.index(p["target_level"]) if p.get("target_level") in engine.LEVELS else 1)
                p["cgpa"] = st.text_input("CGPA or %", value=str(p.get("cgpa") or ""))
                p["english_test"] = st.text_input("English test (leave empty if none)", value=p.get("english_test") or "")
                p["work_experience_years"] = st.number_input("Work experience (years)", 0.0, 40.0,
                                                             float(p.get("work_experience_years") or 0), 0.5)
                p["age"] = st.number_input("Age", 15, 60, int(p.get("age") or 23))
                if st.button("Save changes", type="primary"):
                    persist()
                    st.toast("Saved. Your matches are updated.")
            p["full_funding_only"] = st.toggle("Scholarships: fully funded only", value=p.get("full_funding_only", True))
            yrs = float(p.get("work_experience_years") or 0)
            fields = [("Field", p.get("field") or "-"), ("Next degree", p.get("target_level") or "-"),
                      ("CGPA", p.get("cgpa") or "-"), ("English test", p.get("english_test") or "None yet"),
                      ("Experience", f"{yrs:g} year" + ("" if yrs == 1 else "s")), ("Stage", engine.stage_of(p) or "-")]
            kv = "".join(f"<div class='kv'><span>{k}</span><b>{E(str(v))}</b></div>" for k, v in fields)
            chips = "".join(f"<li>{E(a[:1].upper() + a[1:])}</li>" for a in (p.get("achievements") or [])[:5] if a)
            page.markdown(
                f"<div class='who'><div class='avatar'>{E(name[:1].upper())}</div><div><div class='card-h' style='margin:0'>{E(name)}</div>"
                f"<div class='card-sub' style='margin:0'>Age {E(str(p.get('age') or '-'))}</div></div></div>"
                f"<div class='kvs'>{kv}</div>"
                + (f"<div class='lbl'>Strengths we found</div><ul class='strengths'>{chips}</ul>" if chips else ""),
                unsafe_allow_html=True)
    with right:
        with st.container(key="card_cv"):
            st.markdown("<div class='card-h'>Upload a newer CV</div>"
                        "<div class='card-sub'>Got a new test score or job? Start again with your latest CV. Your goals stay.</div>",
                        unsafe_allow_html=True)
            if st.button("Replace my CV"):
                st.session_state.profile = None
                persist()
                st.rerun()

_, model, provider = llm.get_client()
st.markdown(f"<footer class='foot'><span>Wazifa AI · Pak Angels GenAI Cohort 12 Mid Hackathon</span>"
            f"<span>Rules checked on official websites, 19 Dec 2026. Always confirm before applying.</span>"
            f"<span>AI: {E(provider or 'not connected')} · {E(model or '-')}</span></footer>", unsafe_allow_html=True)
