# Wazifa AI

A free opportunity advisor for Pakistani students. Tell it why you are here, upload a CV, and it checks you against 51 verified scholarships, fellowships, internships, research grants, summer schools and competitions, showing only what fits your goal. Then an AI agent keeps working for you: it searches the web for new opportunities, reads each official page and drafts your application. You review and submit.

**Live app:** https://wazifa-ai-jbe5pwyozuzc46npgzkfby.streamlit.app/ (press "Continue with a demo account" to try it without signing up)

Built for the Pak Angels GenAI & Agentic AI Cohort 12 Mid Hackathon (Dec 2026). Full PRD: [docs/PRD.md](docs/PRD.md).

## How it works

1. **Sign up and set your goal:** Masters or PhD funding, internship, fellowship, research funding, competitions or summer school, plus your stage and regions.
2. **Read:** AI turns the CV into a structured profile.
3. **Check:** a rule engine (`engine.py`) tests the profile against every opportunity in `data/` (verified against official websites). Every result has a reason, and you only see your goal's types.
4. **Plan:** gap impact, a 12-month timeline, a roadmap, an action plan and a statement draft that uses only real facts.
5. **Agent (n8n, `n8n/`):** a scout agent with a Google search tool finds new opportunities, skips ones you already have, reads each official page and writes an application pack (fit check, documents, drafted answers, timeline). It runs on demand from the "Agent" tab and every morning at 8 AM if you turn on "Check for me every morning". It never submits for you.

## Run locally

```bash
pip install -r requirements.txt
# .streamlit/secrets.toml
# GROQ_API_KEY = "your key"            (or OPENROUTER_API_KEY)
# WAZIFA_AGENT_URL = "https://<your n8n>/webhook"
# WAZIFA_AGENT_KEY = "<header key set in the n8n credential>"
streamlit run app.py
```

The agent workflows are exported in `n8n/wazifa-*.json`; `n8n/build.py` creates them through the n8n API.

## Deploy

Streamlit Community Cloud → New app → this repo → `app.py` → add the secrets above.

Always confirm dates and rules on the official website before applying.
