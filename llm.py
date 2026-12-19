"""LLM layer. Groq pehle (course stack), OpenRouter fallback. Dono OpenAI-compatible hain."""
import json
from datetime import date
import os
import re

from openai import OpenAI

PROVIDERS = {
    "groq": ("https://api.groq.com/openai/v1", "llama-3.3-70b-versatile", "GROQ_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1", "meta-llama/llama-3.3-70b-instruct", "OPENROUTER_API_KEY"),
}


def _secret(name):
    try:
        import streamlit as st
        if name in st.secrets:
            return st.secrets[name]
    except Exception:
        pass
    return os.environ.get(name)


def get_client():
    for name, (url, model, env) in PROVIDERS.items():
        key = _secret(env)
        if key:
            return OpenAI(base_url=url, api_key=key), model, name
    return None, None, None


def chat(messages, temperature=0.3, max_tokens=1500, json_mode=False):
    client, model, _ = get_client()
    if not client:
        raise RuntimeError("No API key. Add GROQ_API_KEY in Streamlit secrets.")
    extra = {"response_format": {"type": "json_object"}} if json_mode else {}
    r = client.chat.completions.create(model=model, messages=messages,
                                       temperature=temperature, max_tokens=max_tokens, **extra)
    return r.choices[0].message.content.strip()


def _json_from(text):
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M)
    m = re.search(r"\{.*\}", text, re.S)
    raw = m.group() if m else text
    raw = re.sub(r",\s*([}\]])", r"\1", raw)  # trailing comma wala LLM JSON
    return json.loads(raw)


PROFILE_SYS = """You read a student's CV or self description and return ONLY a JSON object with these keys:
name (string), current_level (one of: Intermediate, Undergraduate, Masters, PhD),
current_stage (one of: High school, Undergraduate student, Fresh graduate, Masters student, PhD student, Early-career professional, Mid-career professional; a graduate with 1-4 years of work is Early-career professional, 5+ years is Mid-career professional),
target_level (one of: Undergraduate, Masters, PhD, Postdoc; the next degree they want, guess from context),
field (string, their subject), cgpa (number as written, e.g. 3.4 or 78 for percent, null if absent),
english_test (e.g. "IELTS 7.0", null if none), work_experience_years (number, 0 if none),
age (number or null), achievements (list of specific short phrases taken from the text, each naming the actual role, project, award or volunteering with its number if any, e.g. "General Secretary of student society, ran a 300-person fest"; never generic words like "leadership"),
preferred_countries (list, empty if unknown).
Use only facts in the text. Never invent. Unknown = null."""


def _clean_profile(d):
    """Model kabhi string ki jagah list/number bhej deta hai: sab ko sahi type me lao taake app crash na ho."""
    if not isinstance(d, dict):
        raise ValueError("profile is not an object")
    for k in ("name", "field", "english_test", "current_stage", "target_degree", "stage", "degree"):
        v = d.get(k)
        if isinstance(v, list):
            v = next((str(x) for x in v if x), None)
        if v is not None and not isinstance(v, str):
            v = str(v)
        if k in d or v is not None:
            d[k] = v.strip() if isinstance(v, str) else v
    for k in ("achievements", "preferred_countries"):
        v = d.get(k)
        if v is None:
            d[k] = []
        elif isinstance(v, str):
            d[k] = [v] if v.strip() else []
        elif isinstance(v, list):
            d[k] = [str(x) for x in v if x]
    for k in ("cgpa", "work_experience_years", "age"):
        v = d.get(k)
        if isinstance(v, list):
            v = v[0] if v else None
        if isinstance(v, str):
            m = re.search(r"\d+(?:\.\d+)?", v)
            v = float(m.group()) if m else None
        d[k] = v
    if d.get("work_experience_years") is None:
        d["work_experience_years"] = 0
    return d


def extract_profile(text):
    msgs = [{"role": "system", "content": PROFILE_SYS}, {"role": "user", "content": text[:12000]}]
    for attempt in range(3):  # kabhi kabhi model toota JSON deta hai: dobara poochho
        try:
            return _clean_profile(_json_from(chat(msgs, temperature=0, json_mode=attempt < 2)))
        except (ValueError, json.JSONDecodeError):
            if attempt == 2:
                raise RuntimeError("The AI returned an unreadable answer. Press the button again.")
        except Exception:
            if attempt == 2:
                raise


def _lang_line(lang):
    return ("Write in simple Roman Urdu (Urdu in English letters), keep English technical words."
            if lang == "Roman Urdu" else "Write in simple, clear English.")


def action_plan(profile, s, ev, lang):
    sys = ("You are an opportunity advisor (scholarships, fellowships, exchanges, internships, competitions) for Pakistani students. Be concrete and honest. "
           "Use only the opportunity facts given. Do not invent deadlines. " + _lang_line(lang))
    user = f"""Student profile: {json.dumps(profile, ensure_ascii=False)}
Opportunity facts: {json.dumps(s, ensure_ascii=False)}
Eligibility check: met={ev['met']}, gaps={ev['gaps']}, blockers={ev['blockers']}

Write:
1. Verdict in 2 lines (can they apply, and their strongest angle).
2. Gap fixes: for each gap, the exact step and a realistic time (e.g. IELTS: book test in Islamabad/Lahore/Karachi, 4-6 weeks prep).
3. Week-by-week plan to submit before the usual window "{s.get('usual_window')}" (6-8 short lines).
4. Documents checklist (from the scholarship facts) with one tip each.
5. One honest risk.
Format as markdown: each part as a '#### ' heading followed by '- ' bullet lines. Short bullets. No em dashes."""
    return chat([{"role": "system", "content": sys}, {"role": "user", "content": user}], temperature=0.3)


def draft_statement(profile, s, lang_note="English"):
    sys = ("You write personal statements for scholarship, fellowship and program applications. Use ONLY facts from the profile. "
           "Where a fact is missing, write a placeholder like [ADD: a time you led a team]. "
           "No cliches, no em dashes, no words like passionate, delve, leverage. Human and specific.")
    user = f"""Profile: {json.dumps(profile, ensure_ascii=False)}
Opportunity: {s.get('name')}, a {s.get('type', 'Scholarship')} ({s.get('country')}). What it values: {s.get('other_requirements')}.
Write a 350-450 word personal statement draft in English: hook from their real story, why this field,
why this opportunity and country, plan to give back to Pakistan. Then add 3 lines titled 'To make it stronger:'."""
    return chat([{"role": "system", "content": sys}, {"role": "user", "content": user}],
                temperature=0.6, max_tokens=1200)


def ask(question, profile, s, lang):
    sys = ("You answer questions about one opportunity (scholarship, fellowship, program) for a Pakistani student. Use only the facts given; "
           "if not in the facts, say so and point to the official link. " + _lang_line(lang))
    user = f"Opportunity facts: {json.dumps(s, ensure_ascii=False)}\nProfile: {json.dumps(profile, ensure_ascii=False)}\nQuestion: {question}"
    return chat([{"role": "system", "content": sys}, {"role": "user", "content": user}], temperature=0.2, max_tokens=600)


def roadmap(profile, rows, lang):
    """12 mahine ka plan: top matches ki windows ko ek calendar me jorna."""
    today = date.today().strftime("%d %b %Y")
    picks = [{k: r.get(k) for k in ("name", "type", "country", "usual_window", "next_deadline", "duration")}
             | {"status": r["_eval"]["status"], "gaps": r["_eval"]["gaps"]} for r in rows[:12]]
    sys = ("You are an opportunity advisor for Pakistani students. Plan honestly using only the windows and deadlines given. "
           "Never invent dates; if a window is vague say 'check the official page'. No em dashes. If a match has the gap 'Finish your current degree first', the student cannot apply to it in this cycle: never schedule that application in the 12 months, only mention it as a later goal after graduation. Prioritise matches with status 'Ready to apply'. " + _lang_line(lang))
    user = f"""Today is {today}. Student profile: {json.dumps(profile, ensure_ascii=False)}
Their best matches with application windows: {json.dumps(picks, ensure_ascii=False)}

Write a 12-month roadmap starting this month:
#### The big picture
- 2-3 bullets: the strongest path (which 3-4 opportunities to prioritise and why, mixing types like a scholarship plus a fellowship or exchange as a backup).
#### Month by month
- One bullet per month for the next 12 months, format 'Mon YYYY: action'. Put gap fixes (tests, experience, documents) early, applications inside their windows.
#### Fix these first
- The gaps that unlock the most opportunities, with how many matches each unlocks.
Short bullets only."""
    return chat([{"role": "system", "content": sys}, {"role": "user", "content": user}], temperature=0.3, max_tokens=1400)
