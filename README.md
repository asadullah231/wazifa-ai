# Wazifa AI

A free scholarship advisor for Pakistani students. Upload a CV, see which fully funded scholarships you can apply to now, which are one fixable step away, and get a week-by-week plan plus a personal statement draft written from your own story.

Built for the Pak Angels GenAI & Agentic AI Cohort 12 Mid Hackathon (Dec 2026).

## How it works

1. **Read:** AI (Groq, Llama 3.3 70B) turns the CV into a structured profile.
2. **Check:** a rule engine (`engine.py`) tests the profile against every scholarship in `data/scholarships.json` (verified against official websites). Every result has a reason.
3. **Fix:** gaps such as "take IELTS" or "needs 2 years work experience" are listed.
4. **Write:** AI builds an action plan and a statement draft that uses only real facts and marks missing ones as `[ADD ...]`.

## Run locally

```bash
pip install -r requirements.txt
# .streamlit/secrets.toml
# GROQ_API_KEY = "your key"
streamlit run app.py
```

## Deploy

Streamlit Community Cloud → New app → this repo → `app.py` → add `GROQ_API_KEY` in Secrets.

Always confirm dates and rules on the official scholarship website before applying.
