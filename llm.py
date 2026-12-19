"""LLM layer. Groq pehle (course stack), OpenRouter fallback. Dono OpenAI-compatible hain."""
import json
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


def chat(messages, temperature=0.3, max_tokens=1500):
    client, model, _ = get_client()
    if not client:
        raise RuntimeError("No API key. Add GROQ_API_KEY in Streamlit secrets.")
    r = client.chat.completions.create(model=model, messages=messages,
                                       temperature=temperature, max_tokens=max_tokens)
    return r.choices[0].message.content.strip()


def _json_from(text):
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group() if m else text)


PROFILE_SYS = """You read a student's CV or self description and return ONLY a JSON object with these keys:
name (string), current_level (one of: Intermediate, Undergraduate, Masters, PhD),
target_level (one of: Undergraduate, Masters, PhD, Postdoc; the next degree they want, guess from context),
field (string, their subject), cgpa (number as written, e.g. 3.4 or 78 for percent, null if absent),
english_test (e.g. "IELTS 7.0", null if none), work_experience_years (number, 0 if none),
age (number or null), achievements (list of specific short phrases taken from the text, each naming the actual role, project, award or volunteering with its number if any, e.g. "General Secretary of student society, ran a 300-person fest"; never generic words like "leadership"),
preferred_countries (list, empty if unknown).
Use only facts in the text. Never invent. Unknown = null."""


def extract_profile(text):
    out = chat([{"role": "system", "content": PROFILE_SYS},
                {"role": "user", "content": text[:12000]}], temperature=0)
    return _json_from(out)


def _lang_line(lang):
    return ("Write in simple Roman Urdu (Urdu in English letters), keep English technical words."
            if lang == "Roman Urdu" else "Write in simple, clear English.")


def action_plan(profile, s, ev, lang):
    sys = ("You are a scholarship advisor for Pakistani students. Be concrete and honest. "
           "Use only the scholarship facts given. Do not invent deadlines. " + _lang_line(lang))
    user = f"""Student profile: {json.dumps(profile, ensure_ascii=False)}
Scholarship facts: {json.dumps(s, ensure_ascii=False)}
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
    sys = ("You write scholarship personal statements. Use ONLY facts from the profile. "
           "Where a fact is missing, write a placeholder like [ADD: a time you led a team]. "
           "No cliches, no em dashes, no words like passionate, delve, leverage. Human and specific.")
    user = f"""Profile: {json.dumps(profile, ensure_ascii=False)}
Scholarship: {s.get('name')} ({s.get('country')}). What it values: {s.get('other_requirements')}.
Write a 350-450 word personal statement draft in English: hook from their real story, why this field,
why this scholarship and country, plan to give back to Pakistan. Then add 3 lines titled 'To make it stronger:'."""
    return chat([{"role": "system", "content": sys}, {"role": "user", "content": user}],
                temperature=0.6, max_tokens=1200)


def ask(question, profile, s, lang):
    sys = ("You answer questions about one scholarship for a Pakistani student. Use only the facts given; "
           "if not in the facts, say so and point to the official link. " + _lang_line(lang))
    user = f"Scholarship facts: {json.dumps(s, ensure_ascii=False)}\nProfile: {json.dumps(profile, ensure_ascii=False)}\nQuestion: {question}"
    return chat([{"role": "system", "content": sys}, {"role": "user", "content": user}], temperature=0.2, max_tokens=600)
