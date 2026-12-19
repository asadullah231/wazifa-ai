# Wazifa AI: Product Requirements Document

Pak Angels GenAI & Agentic AI Cohort 12 · Mid Hackathon · 18 to 20 Dec 2026
Team: [ADD all member names, roles, registered emails]
Live app: https://wazifa-ai-jbe5pwyozuzc46npgzkfby.streamlit.app/ · Code: https://github.com/asadullah231/wazifa-ai · Video: [ADD link]

---

## Bottom line

Wazifa AI is a free opportunity advisor for Pakistani students: scholarships, fellowships, leadership programs, research grants, internships, summer schools and competitions. A student uploads a CV. In about two minutes the agent checks it against a verified list of 51 real opportunities, shows which ones they can apply to now, which are one fixable step away (for example "take IELTS"), flags deadlines closing in the next 120 days, builds a 12-month roadmap across their best matches, and writes a week-by-week plan and a first personal statement draft from the student's own story. Then an AI agent keeps working for them: it searches the web for new opportunities that fit their goals, reads each official page and drafts a complete application pack, on demand or every morning. The student reviews and submits. It replaces the paid consultant for the first, hardest step: knowing where to apply, what is missing and what to write.

---

## 1. Press release (written first, customer view)

**Wazifa AI: every Pakistani student now has a free scholarship advisor**

*For final-year and fresh graduates in Pakistan who want a fully funded degree abroad but do not know where to start.*

Lahore, 20 Dec 2026. Wazifa AI reads your CV, checks it against the real rules of fully funded scholarships, and tells you in plain words where you can apply, what you are missing, and what to do each week until the deadline.

**The problem.** Scholarship information is spread over dozens of official websites, each with its own rules for CGPA, English tests, work experience, age and deadlines. Students in smaller cities often have no counsellor at all. Many pay consultants up to Rs 100,000 just to be told which scholarships fit them, and some lose millions to fake agents (sources in section 2). Generic chatbots answer confidently but invent requirements and dates, which is risky when one missed rule means a rejected application.

**The solution.** Wazifa AI keeps a verified list of scholarships, each checked against its official website with a date. The eligibility check is done by rules, not guesses, so every "yes" or "no" comes with a reason. AI is used only where it helps: reading the CV, explaining the plan, and drafting a personal statement that uses only the student's real facts and marks gaps as [ADD ...] instead of inventing them. Advice is available in English or Roman Urdu. After sign-up the student tells Wazifa why they are here (Masters funding, internship, fellowship and so on) and sees only those. An AI agent then keeps searching for new opportunities, reads each official page and prepares the application, so the student only has to review and submit.

**Leader quote.** "Talent in Pakistan is everywhere, guidance is not. A student in Rahim Yar Khan should get the same advice as a student in Lahore, for free."

**Customer quote (illustrative persona, not a real person).** "I thought I needed a consultant. Wazifa showed me 6 scholarships I could apply to, told me IELTS was my only gap, and gave me a plan. My first statement draft took 2 minutes instead of 2 weeks." Ali, chemical engineering graduate.

**Get started.** Open the link, create an account (or continue with a demo account), pick your goal and upload your CV or try a sample profile.

---

## 2. Problem

| Who | Pain | Today's workaround | Why it fails |
|---|---|---|---|
| Final-year and fresh graduates, especially outside big cities | Do not know which scholarships fit their profile | Facebook groups, seniors, consultants | Scattered, outdated, or paid |
| Students who do apply | Miss one rule (IELTS, work experience, age) and get rejected | Read each website manually | Takes days per scholarship |
| Students writing statements | Blank page, copy templates | ChatGPT | Invents facts, sounds generic |

Supporting facts (each checked on 19 Dec 2026, full notes in `data/problem_facts.md`):

1. Over 114,000 Pakistani students studied abroad in 2023 (UNESCO data, cited by the US International Trade Administration). [trade.gov](https://www.trade.gov/market-intelligence/pakistan-higher-education-opportunities-0)
2. A Lahore consultancy CEO says advance consultant fees should not exceed Rs 100,000; his own firm charges Rs 50,000 upfront plus Rs 50,000 at offer letter. He says 8 out of 10 students who reach him were already defrauded. [ProPakistani](https://propakistani.pk/perspective/the-dark-side-of-pakistans-study-abroad-consultancy-industry/)
3. Reported scams include Rs 3 million paid for a Harvard admission that never existed. [Asia News Network, 16 Oct 2026](https://asianews.network/no-one-can-guarantee-harvard-how-to-spot-a-study-abroad-scam-in-pakistan/)
4. IELTS or TOEFL costs PKR 40,000 to 50,000; many students, especially at state universities and in smaller cities, have no counsellor or mentor. [Express Tribune, Sep 2024](https://tribune.com.pk/story/2497850/the-scholarship-hustle-more-than-a-golden-ticket-out)
5. Programs change and close: HEC lists the USAID Merit and Needs-Based scheme as closed for new intake after the 2025 funding cut. [HEC](https://hec.gov.pk/english/scholarshipsgrants/USAID-NeedsBased/)

We found no official figure for how many students miss deadlines, so we do not claim one.

---

## 3. Requirements (what the app must do)

**R1. Profile from CV.** Accept a PDF CV or free text. Extract degree, field, CGPA (CGPA or %), English test, work experience, age, achievements. Student can correct every field.

**R2. Verified scholarship data.** Each scholarship stores level, funding, coverage, fields, minimum CGPA, English test, work experience, age limit, documents, usual window, official link and the date it was checked. No field is filled without an official source; unknown stays empty.

**R3. Explainable eligibility check (agent core).** Rule engine labels each scholarship as Ready to apply, Almost there (fixable gaps) or Not eligible, with a score and the exact reasons. Same input always gives the same result.

**R4. Gap fixing plan.** For a chosen scholarship, AI writes a verdict, steps to close each gap, a week-by-week plan to the usual window, a document checklist with tips, and one honest risk. English or Roman Urdu.

**R5. Personal statement draft.** 350 to 450 words using only facts from the profile; missing facts become [ADD ...] placeholders. Editable and downloadable.

**R6. Ask a question.** Chat about one scholarship, answered only from its stored facts, otherwise pointing to the official link.

**R7. Safety and trust.** API keys in Streamlit secrets and n8n credentials only, never in code. Every card links to the official site. Clear note to confirm dates before applying. Passwords are stored only as salted PBKDF2 hashes. The app talks to the agent through webhooks protected by a secret header.

**R8. Accounts and goal-first onboarding.** Sign up or use a demo account. Three steps: why you are here (6 goals), where you are now (stage, next degree, regions), your CV. Results show only the opportunity types, stage and regions the student chose. Goals and profile are saved to the account.

**R9. Scout agent.** An AI agent (LLM with a Google search tool) runs 3 to 5 searches built from the student's goals and CV, keeps only official program pages open to Pakistani citizens with a future window, skips opportunities already in the verified list and ones already found, and never invents a deadline (it writes "Check the official page" instead). Runs when the student presses "Run my agent now", and every morning at 8 AM for students who turn on "Check for me every morning".

**R10. Application pack, human submits.** For each new find, the agent reads the official page and writes a pack: fit check, documents to prepare, answers drafted from the CV for the page's questions, a dated timeline and a reminder to submit on the official portal. The agent never submits for the student: programs require the applicant's own login, declarations and referees.

**R11. Morning email with a yes or no.** After a daily run that finds something new, the student gets one email: each new opportunity with its deadline, why it fits, and two buttons, "Yes, prepare my application" and "Not for me". Yes marks it as applying in the app, with the pack ready; no removes it from the list. Each button carries a one-time token, so a forwarded link cannot change another student's list. Demo and test accounts never get email.

---

## 4. Tools and technologies

| Layer | Choice | Why |
|---|---|---|
| UI and hosting | Streamlit, Streamlit Community Cloud | Taught in the course, free, deploys from GitHub |
| LLM | Groq API, Llama 3.3 70B (OpenRouter fallback) | Fast and free tier; OpenAI-compatible client |
| CV reading | pypdf | Simple text extraction |
| Eligibility | Python rule engine (engine.py) | Deterministic and explainable, no hallucinated "yes" |
| Data | data/scholarships.json + data/research_A.json (fellowships, grants) + data/research_B.json (internships, competitions), verified against official sites | Easy to update, reviewable on GitHub |
| Agent orchestration | n8n (self-hosted), 5 workflows: agent core, run, feed, sync, daily watch | Visual, debuggable agent pipeline with schedules and webhooks |
| Agent LLM | GLM-5.3 Flash via OpenRouter, n8n AI Agent node | Tool calling for web search, low cost |
| Web search tool | Serper (Google search API) | Real, current search results for the agent |
| Page reading | Jina Reader (r.jina.ai) | Turns an official page into clean text for the pack writer |
| Agent storage | n8n Data Tables (students, feed) | Accounts and finds survive app restarts |
| Code | GitHub | Required submission link |

Architecture: sign up → goals → CV → AI extracts profile → rule engine checks the verified list → only matches for the student's goals → roadmap, plan and statement. In parallel: app → n8n webhook → scout agent (search tool) → new opportunities → read official page → application pack → feed in the app (on demand or daily at 8 AM).

---

## 5. Financial details

**Running cost for the demo: close to Rs 0.** Streamlit Community Cloud (free), GitHub (free), n8n on a server we already run. Each agent run uses a few Google searches (Serper) and 4 to 5 calls to a low-cost model; the exact cost per run is to be measured from provider billing.

**Cost at scale (estimate, to verify with current Groq pricing).** One full student session is about 3 LLM calls, roughly 6,000 tokens. Even on paid tiers this is a small fraction of a rupee per student, far below any consultant fee.

**How it can sustain itself (students always free):**
1. University career offices and ORICs: a dashboard of their students' matches and gaps (annual license).
2. NGOs and CSR programs sponsoring access for public-sector universities.
3. Optional paid human review of the final statement by past scholarship winners (revenue share).
4. Partnerships with IELTS/Duolingo test prep (referral), since English test is the most common gap.

---

## 6. Scope

**In scope (hackathon build):** R1 to R11, accounts, the scout and application agent with a daily watch, 51 verified opportunities (26 scholarships, 10 internships, 4 fellowships, 4 leadership programs, 4 research grants, 2 competitions, 1 summer school), matching by the student's current stage (student, fresh graduate, early or mid-career), a deadline radar, a 12-month roadmap, English and Roman Urdu advice, deployed app, demo video.

**Out of scope (later):** WhatsApp alerts, Urdu script UI, automatic re-check of the 51 verified entries, university admission matching, a production database. **Never in scope:** submitting applications for the student.

**Limiting step:** verifying scholarship data against official sites. It was started first, in parallel with coding.

---

## 7. FAQ

**External**
- *Is it free?* Yes, for students.
- *Is the deadline shown exact?* It shows the usual yearly window from the official site. Always confirm the exact date on the official link.
- *Will it apply for me?* It prepares everything: it finds the opportunity, reads the official page and drafts your answers, documents list and timeline. You review and submit yourself, because programs require your own login, declarations and referees.
- *Is my CV saved?* If you create an account, your goals and the details read from your CV are saved so the agent can keep working for you. The demo account is not kept.
- *Which opportunities?* Fully funded international and major Pakistani scholarships, plus fellowships, internships, exchanges and competitions whose official pages confirm Pakistani applicants can apply. Programs we could not confirm (for example Global UGRAD after 2025, Obama Leaders Asia-Pacific) were left out.

**Internal (hard questions)**
- *Why not just use ChatGPT?* ChatGPT can invent rules and dates. Wazifa checks verified data with rules and gives the reason for every answer.
- *What if a scholarship changes its rules?* Each entry has a "verified on" date; the list must be re-checked each cycle. Automating this is a planned feature.
- *Risk of wrong advice?* The rule engine never guesses; unknown requirements stay empty and are shown as "check website".
- *Dependency risk?* LLM provider is swappable (Groq or OpenRouter) through one setting.
- *Can the agent invent an opportunity?* It is told to use only official pages, to skip anything it cannot confirm and never to invent a date; every find links to its official page so the student can check it in one click. Some pages block reading; then the pack says which details to confirm.

---

## 8. Team contributions

| Member | Role | Contribution |
|---|---|---|
| [ADD] | Lead | Idea, rule engine, AI agent (n8n), deployment |
| [ADD] | Data | Scholarship verification |
| [ADD] | Design | Slides, UI review |
| [ADD] | Presenter | Video, demo script |
