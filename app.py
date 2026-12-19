"""Wazifa AI: free scholarship advisor for Pakistani students.
Flow: CV -> profile (AI) -> eligibility check on verified list (rules) -> gaps -> plan + statement (AI).
"""
import io
import time

import streamlit as st
from pypdf import PdfReader

import engine
import llm

st.set_page_config(page_title="Wazifa AI", page_icon="🎓", layout="wide")

st.markdown("""
<style>
.block-container {padding-top: 1.5rem;}
.card {border:1px solid #e5e7eb;border-radius:12px;padding:14px 16px;margin-bottom:10px;background:#fff;color:#111827;}
.card a {color:#047857;font-weight:600}
.ready {border-left:6px solid #16a34a;} .almost {border-left:6px solid #f59e0b;} .no {border-left:6px solid #d1d5db;opacity:.75}
.pill {display:inline-block;padding:2px 10px;border-radius:999px;font-size:12px;margin-right:6px;background:#ecfdf5;color:#065f46}
.big {font-size:34px;font-weight:700;margin:0}
</style>""", unsafe_allow_html=True)

SAMPLE_CV = """Ali Raza (sample profile, not a real person)
Age 23. BS Chemical Engineering, University of Engineering and Technology Lahore, CGPA 3.45/4.0, graduated 2025.
IELTS: not taken yet.
Work: Process Engineer Trainee, Fauji Fertilizer, 1 year (2025-2026).
Projects: final year project on producing propylene glycol from waste glycerol.
Leadership: General Secretary, student chemical engineering society (organised a 300-person tech fest).
Volunteering: taught science to 40 kids at a free evening school in his village for 2 years.
Goal: Masters in Renewable Energy or Chemical Engineering abroad, fully funded, then work on clean fertilizer production in Pakistan."""

if "profile" not in st.session_state:
    st.session_state.profile = None

# ---------- Sidebar ----------
with st.sidebar:
    st.markdown("## 🎓 Wazifa AI")
    st.caption("A free scholarship advisor for every Pakistani student.")
    lang = st.radio("Advice language", ["English", "Roman Urdu"], horizontal=True)
    _, model, provider = llm.get_client()
    st.caption(f"AI: {provider or 'not connected'} · {model or 'add GROQ_API_KEY'}")
    st.divider()
    st.markdown("**How it works**\n1. Read your CV\n2. Check every scholarship's real rules\n3. Show what you are missing\n4. Write your plan and statement")
    st.caption("Scholarship rules come from official websites. Always confirm dates on the official link before applying.")

scholarships = engine.load_scholarships()

st.markdown("# Find the scholarships you can actually win")
c1, c2, c3 = st.columns(3)
c1.markdown(f"<p class='big'>{len(scholarships)}</p>Verified scholarships", unsafe_allow_html=True)
c2.markdown("<p class='big'>Rs 0</p>Cost to the student", unsafe_allow_html=True)
c3.markdown("<p class='big'>2 min</p>From CV to plan", unsafe_allow_html=True)
st.divider()

tab1, tab2, tab3 = st.tabs(["1 · Your profile", "2 · Your matches", "3 · Plan and statement"])

# ---------- Tab 1: Profile ----------
with tab1:
    left, right = st.columns([3, 2])
    with left:
        up = st.file_uploader("Upload your CV (PDF)", type=["pdf"])
        text = st.text_area("Or tell us about yourself", height=200,
                            placeholder="Degree, CGPA, English test, work experience, projects, what you want to study...")
        if st.button("Use a sample profile"):
            st.session_state.sample = SAMPLE_CV
            st.rerun()
        if st.session_state.get("sample") and not text:
            text = st.session_state.sample
            st.info("Sample profile loaded: Ali Raza, BS Chemical Engineering, CGPA 3.45, no IELTS.")
        go = st.button("Analyse my profile", type="primary", use_container_width=True)

    if go:
        raw = text or ""
        if up:
            reader = PdfReader(io.BytesIO(up.read()))
            raw = "\n".join((p.extract_text() or "") for p in reader.pages) + "\n" + raw
        if not raw.strip():
            st.warning("Upload a CV or write a few lines about yourself.")
        else:
            with st.status("Wazifa agent at work...", expanded=True) as status:
                st.write("📄 Reading your CV")
                try:
                    prof = llm.extract_profile(raw)
                except Exception as e:
                    status.update(label="Could not reach the AI", state="error")
                    st.error(str(e))
                    st.stop()
                st.write(f"🔎 Checking {len(scholarships)} scholarships against their official rules")
                time.sleep(0.4)
                st.write("🧩 Finding gaps you can fix")
                st.session_state.profile = prof
                status.update(label="Done. Open 'Your matches'.", state="complete")

    with right:
        p = st.session_state.profile
        if p:
            st.markdown("#### What we understood")
            st.markdown(f"**{p.get('name') or 'Student'}** · {p.get('field') or ''}")
            p["target_level"] = st.selectbox("Next degree", engine.LEVELS,
                                             index=engine.LEVELS.index(p["target_level"]) if p.get("target_level") in engine.LEVELS else 1)
            p["cgpa"] = st.text_input("CGPA or %", value=str(p.get("cgpa") or ""))
            p["english_test"] = st.text_input("English test (leave empty if none)", value=p.get("english_test") or "")
            p["work_experience_years"] = st.number_input("Work experience (years)", 0.0, 40.0,
                                                         float(p.get("work_experience_years") or 0), 0.5)
            p["age"] = st.number_input("Age", 15, 60, int(p.get("age") or 23))
            p["full_funding_only"] = st.checkbox("Fully funded only", value=True)
            if p.get("achievements"):
                st.caption("Strengths found: " + " · ".join(p["achievements"][:5]))

# ---------- Tab 2: Matches ----------
with tab2:
    p = st.session_state.profile
    if not p:
        st.info("Start in 'Your profile'.")
    else:
        rows = engine.match_all(p, scholarships)
        ready = [r for r in rows if r["_eval"]["status"] == "Ready to apply"]
        almost = [r for r in rows if r["_eval"]["status"] == "Almost there"]
        a, b, c = st.columns(3)
        a.metric("Ready to apply", len(ready))
        b.metric("Almost there (fixable gaps)", len(almost))
        c.metric("Not a fit", len(rows) - len(ready) - len(almost))

        countries = sorted({r.get("country", "") for r in rows})
        pick = st.multiselect("Filter by country", countries)
        show_no = st.toggle("Show scholarships you are not eligible for", value=False)
        for r in rows:
            ev = r["_eval"]
            if pick and r.get("country") not in pick:
                continue
            if ev["status"] == "Not eligible" and not show_no:
                continue
            cls = {"Ready to apply": "ready", "Almost there": "almost"}.get(ev["status"], "no")
            met = "".join(f"<div>✅ {m}</div>" for m in ev["met"])
            gaps = "".join(f"<div>🟠 {g}</div>" for g in ev["gaps"])
            blk = "".join(f"<div>⛔ {x}</div>" for x in ev["blockers"])
            gaps += "".join(f"<div>ℹ️ {x}</div>" for x in ev.get("checks", []))
            st.markdown(f"""<div class='card {cls}'>
<b>{r['name']}</b> · {r.get('country','')} <span style='float:right'><b>{ev['score']}%</b> · {ev['status']}</span><br>
<span class='pill'>{r.get('funding','')}</span><span class='pill'>{', '.join(r.get('levels', []))}</span>
<span class='pill'>🗓 {r.get('usual_window') or 'see website'}</span><br><small>{r.get('covers','')}</small>
<div style='margin-top:6px'>{met}{gaps}{blk}</div>
<small><a href='{r.get('official_url','#')}' target='_blank'>Official website</a></small></div>""",
                        unsafe_allow_html=True)

# ---------- Tab 3: Plan ----------
with tab3:
    p = st.session_state.profile
    if not p:
        st.info("Start in 'Your profile'.")
    else:
        rows = [r for r in engine.match_all(p, scholarships) if r["_eval"]["status"] != "Not eligible"]
        if not rows:
            st.warning("No open matches yet. Try another degree level or untick 'Fully funded only'.")
        else:
            names = [f"{r['name']} ({r['_eval']['status']}, {r['_eval']['score']}%)" for r in rows]
            i = st.selectbox("Choose a scholarship", range(len(rows)), format_func=lambda k: names[k])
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
                st.markdown("### Action plan")
                st.markdown(st.session_state.plan)
                st.download_button("Download plan", st.session_state.plan, file_name="wazifa-plan.md")
            if st.session_state.get("statement"):
                st.markdown("### Personal statement draft")
                st.text_area("Edit freely", st.session_state.statement, height=380)
                st.download_button("Download statement", st.session_state.statement, file_name="statement-draft.txt")

            st.markdown("### Ask about this scholarship")
            q = st.chat_input("e.g. Can I apply in my final semester?")
            if q:
                with st.chat_message("user"):
                    st.write(q)
                with st.chat_message("assistant"):
                    st.write(llm.ask(q, p, s, lang))

st.caption("Wazifa AI · Built for Pak Angels GenAI Cohort 12 Mid Hackathon · Always confirm on the official website.")
