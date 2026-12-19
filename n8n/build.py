"""Wazifa AI agent: n8n workflows banata/update karta hai (Emerge n8n, 19 Dec 2026).
Run: python -X utf8 build.py   -> ids n8n/workflows.json me save hote hain.
"""
import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import engine  # noqa: E402
from api import n8n  # noqa: E402

HERE = Path(__file__).parent
T = json.loads((HERE / "tables.json").read_text())
STU, FEED, APPKEY = T["wazifa_students"], T["wazifa_feed"], T["cred"]
OPENROUTER = {"openRouterApi": {"id": "uJevwR9Msdb83I7u", "name": "OpenRouter account"}}
SERPER = {"httpHeaderAuth": {"id": "bQZtf4JnXfhOBKO9", "name": "Serper API"}}
WEBAUTH = {"httpHeaderAuth": {"id": APPKEY, "name": "Wazifa app key (header)"}}
MODEL = "z-ai/glm-5.3-flash:floor"
SETTINGS = {"executionOrder": "v1", "timezone": "Asia/Karachi", "saveDataSuccessExecution": "all",
            "saveDataErrorExecution": "all", "saveManualExecutions": True}
KNOWN = "; ".join(sorted(s["name"] for s in engine.load_scholarships()))
IDS_FILE = HERE / "workflows.json"
IDS = json.loads(IDS_FILE.read_text()) if IDS_FILE.exists() else {}


def node(name, type_, ver, params, pos, **extra):
    n = {"id": str(uuid.uuid5(uuid.NAMESPACE_DNS, "wazifa-" + name)), "name": name, "type": type_,
         "typeVersion": ver, "position": pos, "parameters": params}
    n.update(extra)
    return n


def table(id_):
    return {"__rl": True, "mode": "id", "value": id_}


def cols(values, types):
    return {"mappingMode": "defineBelow", "value": values,
            "schema": [{"id": k, "displayName": k, "required": False, "defaultMatch": False, "display": True,
                        "type": types.get(k, "string"), "canBeUsedToMatch": True} for k in values]}


def by_email(expr="={{ $json.email }}"):
    return {"conditions": [{"keyName": "email", "keyValue": expr}]}


def status_node(name, text, pos, email="={{ $('Start').first().json.email }}", once=True):
    return node(name, "n8n-nodes-base.dataTable", 1.1, {
        "operation": "update", "dataTableId": table(STU), "matchType": "allConditions",
        "filters": by_email(email),
        "columns": cols({"status": text, "last_run": "={{ $now.toISO() }}"}, {"last_run": "dateTime"}),
        "options": {}}, pos, executeOnce=once)


def link(conns, a, b, out=0, kind="main", inp=0):
    conns.setdefault(a, {}).setdefault(kind, [])
    while len(conns[a][kind]) <= out:
        conns[a][kind].append([])
    conns[a][kind][out].append({"node": b, "type": kind, "index": inp})


def webhook(name, path, pos):
    return node(name, "n8n-nodes-base.webhook", 2.1, {
        "httpMethod": "POST", "path": path, "authentication": "headerAuth",
        "responseMode": "responseNode", "options": {}}, pos, webhookId=str(uuid.uuid5(uuid.NAMESPACE_DNS, path)),
        credentials=WEBAUTH)


def respond(name, body, pos):
    return node(name, "n8n-nodes-base.respondToWebhook", 1.4, {
        "respondWith": "json", "responseBody": body, "options": {"responseCode": 200}}, pos)


APP_URL = "https://wazifa-ai-jbe5pwyozuzc46npgzkfby.streamlit.app/"
GMAIL_ID = T.get("gmail")  # Asad apni asadbahi5033 Gmail n8n me connect kare, phir id tables.json me
GMAIL_NODE_EXTRA = ({"credentials": {"gmailOAuth2": {"id": GMAIL_ID, "name": "Wazifa Gmail (asadbahi5033)"}}}
                    if GMAIL_ID else {"disabled": True})

# Email: har nayi opportunity + Yes / Not for me buttons (app khulti hai, answer wahan save hota hai)
EMAIL_HTML = ("{{ (() => { const rows = $('Save To Feed').all().map(i => i.json); "
              "const name = (() => { try { return (JSON.parse($('Get Student').first().json.profile || '{}').name || '').split(' (')[0].split(' ')[0]; } catch (e) { return ''; } })(); "
              "const esc = s => String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); "
              "const link = (r, a) => '" + APP_URL + "?answer=' + a + '&id=' + r.id + '&t=' + r.token; "
              "const btn = (href, label, bg, fg) => '<a href=\"' + href + '\" style=\"display:inline-block;padding:10px 16px;border-radius:10px;background:' + bg + ';color:' + fg + ';text-decoration:none;font-weight:600;margin-right:8px\">' + label + '</a>'; "
              "const cards = rows.map(r => '<div style=\"border:1px solid #E6E8EC;border-radius:14px;padding:16px 18px;margin:14px 0\">' "
              "+ '<div style=\"font-size:17px;font-weight:700;color:#0B1220\">' + esc(r.title) + '</div>' "
              "+ '<div style=\"color:#5B6474;font-size:14px;margin:2px 0 8px\">' + esc(r.org) + ' &middot; ' + esc(r.deadline) + '</div>' "
              "+ '<div style=\"color:#065F46;background:#ECF8F2;border-radius:10px;padding:10px 12px;font-size:14px;margin-bottom:12px\">' + esc(r.why) + '</div>' "
              "+ btn(link(r, 'yes'), 'Yes, prepare my application', '#0F9D6B', '#fff') + btn(link(r, 'no'), 'Not for me', '#F1F3F5', '#0B1220') "
              "+ '<div style=\"margin-top:10px;font-size:13px\"><a href=\"' + esc(r.url) + '\" style=\"color:#065F46\">Official page</a></div></div>').join(''); "
              "return '<div style=\"font-family:Arial,sans-serif;max-width:560px;margin:auto;color:#0B1220\">' "
              "+ '<div style=\"font-size:20px;font-weight:800\">Wazifa AI</div>' "
              "+ '<p>Hi' + (name ? ' ' + esc(name) : '') + ', your agent checked the web this morning and found ' + rows.length + ' new ' + (rows.length === 1 ? 'opportunity' : 'opportunities') + ' that match your CV and goals. Your application pack is already drafted for each one.</p>' "
              "+ '<p>Do you want to apply?</p>' + cards "
              "+ '<p style=\"color:#5B6474;font-size:13px\">You always submit yourself on the official portal. Turn off daily checks any time in Wazifa AI, Your agent tab.</p></div>'; })() }}")

# ---------------- 1. Agent core ----------------
SCOUT_SYS = f"""You are the scout agent of Wazifa AI, a free opportunity advisor for Pakistani students.
Today is {{{{ $now.toFormat('d LLLL yyyy') }}}}.
Your job: find NEW opportunities this student can apply to in the next 12 months, using the web_search tool.

How to work:
1. Read the student's goals, stage, field, regions and CV facts.
2. Run 3 to 5 focused searches, never more than 5, then stop searching and give your answer (for example: "<field> fully funded masters scholarship 2027 international students",
   "<field> summer research internship 2027 international undergraduates"). Prefer official program pages.
3. Keep only opportunities that are: open to Pakistani citizens (the page names Pakistan, or says all nationalities or developing countries that include Pakistan; drop anything limited to one region such as Africa, Latin America, ASEAN or EU citizens, and drop it if you are not sure), match one of the student's goals,
   accept the student's current stage, and have a deadline or window after today.
4. Skip these, the student already sees them, including the same program under another name or a sub-fund of it: {KNOWN}.
5. Never invent a deadline, amount or rule. If the page does not say it, write "Check the official page".
6. The url must be the program's official page, not a blog, news site or aggregator.

Write in plain English with no em-dashes. Return at most 5 opportunities. If nothing new and real fits, return an empty list."""

SCOUT_SCHEMA = json.dumps({
    "type": "object",
    "properties": {"opportunities": {"type": "array", "items": {"type": "object", "properties": {
        "title": {"type": "string"}, "org": {"type": "string"},
        "url": {"type": "string", "description": "official program page"},
        "type": {"type": "string", "enum": engine.TYPES},
        "deadline": {"type": "string", "description": "e.g. 15 Mar 2027, or Check the official page"},
        "why": {"type": "string", "description": "one or two sentences: why it fits this student, and any gap"}},
        "required": ["title", "org", "url", "type", "deadline", "why"]}}},
    "required": ["opportunities"]}, indent=1)

PACK_SYS = """You are the application agent of Wazifa AI. You prepare an application pack so a Pakistani student can apply in one sitting.
Use ONLY facts from the student's CV and from the official page text. Never invent grades, jobs, awards, dates or rules.
If the page text is empty or unclear, say which details to confirm on the official page.
Write plain, warm, specific English. No em-dashes. Markdown with exactly these sections:
#### Fit check
(2-4 bullets: what the student meets, what is missing)
#### Documents to prepare
(checklist from the page: transcripts, CV, test scores, references, passport, etc.)
#### Answers drafted from your CV
(for each question or essay prompt on the page, or the 2-3 usual ones if none are listed: the question in bold, then a 120-200 word draft answer built from the CV)
#### Your timeline
(dated steps working back from the deadline)
#### Before you submit
(one line: the student submits it themselves on the official portal, and what to double check)"""

core_nodes = [
    node("Start", "n8n-nodes-base.executeWorkflowTrigger", 1.1, {"inputSource": "passthrough"}, [0, 300]),
    node("Get Student", "n8n-nodes-base.dataTable", 1.1, {
        "operation": "get", "dataTableId": table(STU), "matchType": "allConditions",
        "filters": by_email(), "limit": 1}, [220, 300]),
    status_node("Status: Searching", "working: searching the web for new opportunities", [440, 300]),
    node("Scout Agent", "@n8n/n8n-nodes-langchain.agent", 3.1, {
        "promptType": "define",
        "text": "={{ 'STUDENT GOALS: ' + $('Get Student').first().json.goals + '\\nSTUDENT PROFILE (from CV): ' + $('Get Student').first().json.profile }}",
        "hasOutputParser": True,
        "options": {"systemMessage": "=" + SCOUT_SYS, "maxIterations": 20}}, [660, 300], executeOnce=True,
        onError="continueErrorOutput"),
    node("Scout Model", "@n8n/n8n-nodes-langchain.lmChatOpenRouter", 1, {
        "model": MODEL, "options": {"maxTokens": 8000, "temperature": 0.1, "reasoningEffort": "low"}},
        [560, 520], credentials=OPENROUTER),
    node("web_search", "n8n-nodes-base.httpRequestTool", 4.2, {
        "toolDescription": "Google search. Give one search query; returns titles, links and snippets.",
        "method": "POST", "url": "https://google.serper.dev/search",
        "authentication": "genericCredentialType", "genericAuthType": "httpHeaderAuth",
        "sendBody": True, "bodyParameters": {"parameters": [
            {"name": "q", "value": "={{ $fromAI('query', 'the Google search query', 'string') }}"},
            {"name": "num", "value": "10"}]},
        "options": {}}, [700, 520], credentials=SERPER),
    node("Scout Output", "@n8n/n8n-nodes-langchain.outputParserStructured", 1.3, {
        "schemaType": "manual", "inputSchema": SCOUT_SCHEMA, "autoFix": False}, [840, 520]),
    node("Split Opportunities", "n8n-nodes-base.splitOut", 1, {"fieldToSplitOut": "output.opportunities", "options": {}},
         [880, 300]),
    node("Only New", "n8n-nodes-base.dataTable", 1.1, {
        "operation": "rowNotExists", "dataTableId": table(FEED), "matchType": "allConditions",
        "filters": {"conditions": [
            {"keyName": "email", "keyValue": "={{ $('Start').first().json.email }}"},
            {"keyName": "url", "keyValue": "={{ $json.url }}"}]}}, [1100, 300], alwaysOutputData=True),
    node("Any New?", "n8n-nodes-base.if", 2.2, {
        "conditions": {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose", "version": 2},
                       "conditions": [{"id": "has-url", "leftValue": "={{ $json.url }}", "rightValue": "",
                                       "operator": {"type": "string", "operation": "notEmpty", "singleValue": True}}],
                       "combinator": "and"}, "options": {}}, [1320, 300]),
    status_node("Status: Agent Failed", "done: the agent could not finish this time, please run it again", [880, 520]),
    status_node("Status: Nothing New", "done: no new opportunities since your last run", [1540, 500]),
    node("Top Three", "n8n-nodes-base.limit", 1, {"maxItems": 3}, [1540, 200]),
    status_node("Status: Writing", "working: reading official pages and writing your application packs", [1760, 40]),
    node("Read Official Page", "n8n-nodes-base.httpRequest", 4.2, {
        "url": "={{ 'https://r.jina.ai/' + $json.url }}",
        "options": {"timeout": 30000, "response": {"response": {"responseFormat": "text", "outputPropertyName": "page"}}}},
        [1760, 220], onError="continueRegularOutput"),
    node("Join Page", "n8n-nodes-base.merge", 3.2, {"mode": "combine", "combineBy": "combineByPosition", "options": {}},
         [1980, 200]),
    node("Pack Writer", "@n8n/n8n-nodes-langchain.chainLlm", 1.7, {
        "promptType": "define",
        "text": "={{ 'OPPORTUNITY: ' + $json.title + ' (' + $json.org + ')\\nDeadline: ' + $json.deadline + '\\nOfficial page: ' + $json.url + '\\n\\nSTUDENT CV FACTS: ' + $('Get Student').first().json.profile + '\\n\\nOFFICIAL PAGE TEXT:\\n' + String($json.page || '').slice(0, 14000) }}",
        "messages": {"messageValues": [{"message": PACK_SYS}]}}, [2200, 200]),
    node("Pack Model", "@n8n/n8n-nodes-langchain.lmChatOpenRouter", 1, {
        "model": MODEL, "options": {"maxTokens": 6000, "temperature": 0.3, "reasoningEffort": "low"}},
        [2200, 420], credentials=OPENROUTER),
    node("Join Pack", "n8n-nodes-base.merge", 3.2, {"mode": "combine", "combineBy": "combineByPosition", "options": {}},
         [2420, 200]),
    node("Save To Feed", "n8n-nodes-base.dataTable", 1.1, {
        "dataTableId": table(FEED),
        "columns": cols({"email": "={{ $('Start').first().json.email }}",
                         "run_id": "={{ $('Start').first().json.run_id || $now.toISO() }}",
                         "kind": "new_match", "title": "={{ $json.title }}", "org": "={{ $json.org }}",
                         "url": "={{ $json.url }}", "deadline": "={{ $json.deadline }}",
                         "why": "={{ $json.why }}", "pack": "={{ $json.text }}", "seen": False,
                         "token": "={{ Math.random().toString(36).slice(2) + Math.random().toString(36).slice(2) }}",
                         "answer": ""},
                        {"seen": "boolean"}), "options": {}}, [2640, 200]),
    node("Should Email?", "n8n-nodes-base.if", 2.2, {
        "conditions": {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose", "version": 2},
                       "conditions": [
                           {"id": "daily", "leftValue": "={{ String($('Start').first().json.run_id || '') }}", "rightValue": "daily-",
                            "operator": {"type": "string", "operation": "startsWith"}},
                           {"id": "real", "leftValue": "={{ /^demo-|\\.test$/.test($('Start').first().json.email) }}", "rightValue": "",
                            "operator": {"type": "boolean", "operation": "false", "singleValue": True}}],
                       "combinator": "and"}, "options": {}}, [3080, 200], executeOnce=True),
    node("Write Email", "n8n-nodes-base.set", 3.4, {"assignments": {"assignments": [
        {"id": "to", "name": "to", "value": "={{ $('Start').first().json.email }}", "type": "string"},
        {"id": "sub", "name": "subject", "value": "={{ (() => { const n = $('Save To Feed').all().length; return n + ' new ' + (n === 1 ? 'opportunity matches' : 'opportunities match') + ' your CV'; })() }}", "type": "string"},
        {"id": "html", "name": "html", "value": "=" + EMAIL_HTML, "type": "string"}]}, "options": {}}, [3300, 200]),
    node("Send Email", "n8n-nodes-base.gmail", 2.1, {
        "sendTo": "={{ $json.to }}", "subject": "={{ $json.subject }}", "emailType": "html",
        "message": "={{ $json.html }}", "options": {"appendAttribution": False, "senderName": "Wazifa AI"}},
         [3520, 200], **GMAIL_NODE_EXTRA),
    status_node("Status: Done", "={{ 'done: ' + $('Save To Feed').all().length + ' new opportunities with application packs' }}",
                [2860, 200]),
]
c = {}
link(c, "Status: Done", "Should Email?")
link(c, "Should Email?", "Write Email", out=0)
link(c, "Write Email", "Send Email")
for a, b in [("Start", "Get Student"), ("Get Student", "Status: Searching"), ("Status: Searching", "Scout Agent"),
             ("Scout Agent", "Split Opportunities"), ("Split Opportunities", "Only New"), ("Only New", "Any New?"),
             ("Top Three", "Read Official Page"), ("Read Official Page", "Join Page"),
             ("Pack Writer", "Join Pack"), ("Save To Feed", "Status: Done")]:
    link(c, a, b)
link(c, "Scout Agent", "Status: Agent Failed", out=1)
link(c, "Any New?", "Top Three", out=0)
link(c, "Any New?", "Status: Nothing New", out=1)
link(c, "Top Three", "Status: Writing")
link(c, "Top Three", "Join Page", inp=0)
c["Read Official Page"]["main"][0][0]["index"] = 1
link(c, "Join Page", "Pack Writer")
link(c, "Join Page", "Join Pack", inp=0)
c["Pack Writer"]["main"][0][0]["index"] = 1
link(c, "Join Pack", "Save To Feed")
link(c, "Scout Model", "Scout Agent", kind="ai_languageModel")
link(c, "web_search", "Scout Agent", kind="ai_tool")
link(c, "Scout Output", "Scout Agent", kind="ai_outputParser")
link(c, "Pack Model", "Pack Writer", kind="ai_languageModel")
CORE = {"name": "Wazifa — Agent (core)", "nodes": core_nodes, "connections": c, "settings": SETTINGS}


def upsert(key, wf, active=True):
    if key in IDS:
        n8n(f"/workflows/{IDS[key]}", "PUT", wf)
        wid = IDS[key]
    else:
        wid = n8n("/workflows", "POST", wf)["id"]
        IDS[key] = wid
    if active:
        try:
            n8n(f"/workflows/{wid}/activate", "POST")
        except RuntimeError as e:
            print("activate", key, e)
    IDS_FILE.write_text(json.dumps(IDS, indent=1))
    return wid


core_id = upsert("core", CORE)

# ---------------- 2. Run (webhook) ----------------
run_nodes = [
    webhook("Run Request", "wazifa-run", [0, 300]),
    node("Run Info", "n8n-nodes-base.set", 3.4, {"assignments": {"assignments": [
        {"id": "e", "name": "email", "value": "={{ String($json.body.email || '').toLowerCase().trim() }}", "type": "string"},
        {"id": "r", "name": "run_id", "value": "={{ $json.body.as_daily === true ? 'daily-' + $now.toFormat('yyyy-LL-dd') : $now.toISO() }}", "type": "string"}]}, "options": {}}, [220, 300]),
    status_node("Status: Started", "working: agent started", [440, 300], email="={{ $json.email }}"),
    node("Start Agent", "n8n-nodes-base.executeWorkflow", 1.2, {
        "workflowId": {"__rl": True, "mode": "id", "value": core_id},
        "workflowInputs": {"mappingMode": "defineBelow", "value": {}},
        "options": {"waitForSubWorkflow": False}}, [660, 300]),
    respond("Reply Started", "={{ JSON.stringify({ ok: true, run_id: $('Run Info').first().json.run_id }) }}", [880, 300]),
]
# Start Agent ko Run Info ka data chahiye (email, run_id), status node ka output nahi
c = {}
link(c, "Run Request", "Run Info")
link(c, "Run Info", "Status: Started")
link(c, "Run Info", "Start Agent")
link(c, "Start Agent", "Reply Started")
upsert("run", {"name": "Wazifa — Run (webhook)", "nodes": run_nodes, "connections": c, "settings": SETTINGS})

# ---------------- 3. Feed (webhook): student + feed ----------------
feed_nodes = [
    webhook("Feed Request", "wazifa-feed", [0, 300]),
    node("Get Student", "n8n-nodes-base.dataTable", 1.1, {
        "operation": "get", "dataTableId": table(STU), "matchType": "allConditions",
        "filters": by_email("={{ String($json.body.email || '').toLowerCase().trim() }}"), "limit": 1},
         [220, 300], alwaysOutputData=True),
    node("Get Feed", "n8n-nodes-base.dataTable", 1.1, {
        "operation": "get", "dataTableId": table(FEED), "matchType": "allConditions",
        "filters": by_email("={{ String($('Feed Request').first().json.body.email || '').toLowerCase().trim() }}"),
        "returnAll": True}, [440, 300], alwaysOutputData=True, executeOnce=True),
    node("Collect Feed", "n8n-nodes-base.aggregate", 1, {"aggregate": "aggregateAllItemData",
                                                         "destinationFieldName": "feed", "options": {}}, [660, 300]),
    respond("Reply Feed", "={{ JSON.stringify({ ok: true, student: $('Get Student').first().json, feed: $json.feed.filter(f => f.url) }) }}",
            [880, 300]),
]
c = {}
for a, b in [("Feed Request", "Get Student"), ("Get Student", "Get Feed"), ("Get Feed", "Collect Feed"),
             ("Collect Feed", "Reply Feed")]:
    link(c, a, b)
upsert("feed", {"name": "Wazifa — Feed (webhook)", "nodes": feed_nodes, "connections": c, "settings": SETTINGS})

# ---------------- 4. Sync (webhook): save student ----------------
SYNC_FIELDS = ["name", "goals", "profile", "pw_salt", "pw_hash"]
sync_vals = {"email": "={{ String($json.body.email || '').toLowerCase().trim() }}",
             "agent_on": "={{ $json.body.agent_on === true }}"}
sync_vals.update({f: "={{ $json.body." + f + " || '' }}" for f in SYNC_FIELDS})
sync_nodes = [
    webhook("Sync Request", "wazifa-sync", [0, 300]),
    node("Save Student", "n8n-nodes-base.dataTable", 1.1, {
        "operation": "upsert", "dataTableId": table(STU), "matchType": "allConditions",
        "filters": by_email("={{ String($json.body.email || '').toLowerCase().trim() }}"),
        "columns": cols(sync_vals, {"agent_on": "boolean"}), "options": {}}, [220, 300]),
    respond("Reply Saved", "={{ JSON.stringify({ ok: true }) }}", [440, 300]),
]
c = {}
link(c, "Sync Request", "Save Student")
link(c, "Save Student", "Reply Saved")
upsert("sync", {"name": "Wazifa — Sync (webhook)", "nodes": sync_nodes, "connections": c, "settings": SETTINGS})

# ---------------- 4b. Answer (webhook): yes / no from email or app ----------------
ans_nodes = [
    webhook("Answer Request", "wazifa-answer", [0, 300]),
    node("Save Answer", "n8n-nodes-base.dataTable", 1.1, {
        "operation": "update", "dataTableId": table(FEED), "matchType": "allConditions",
        "filters": {"conditions": [
            {"keyName": "id", "keyValue": "={{ Number($json.body.id) }}"},
            {"keyName": "token", "keyValue": "={{ String($json.body.token || 'none') }}"}]},
        "columns": cols({"answer": "={{ $json.body.answer === 'yes' ? 'yes' : 'no' }}", "seen": True},
                        {"seen": "boolean"}), "options": {}}, [220, 300], alwaysOutputData=True),
    respond("Reply Answer", "={{ JSON.stringify({ ok: !!$json.id, title: $json.title || '', email: $json.email || '' }) }}", [440, 300]),
]
c = {}
link(c, "Answer Request", "Save Answer")
link(c, "Save Answer", "Reply Answer")
upsert("answer", {"name": "Wazifa — Answer (webhook)", "nodes": ans_nodes, "connections": c, "settings": SETTINGS})

# ---------------- 5. Daily watch ----------------
daily_nodes = [
    node("Every Morning", "n8n-nodes-base.scheduleTrigger", 1.2, {"rule": {"interval": [{"triggerAtHour": 8}]}}, [0, 300]),
    node("Watching Students", "n8n-nodes-base.dataTable", 1.1, {
        "operation": "get", "dataTableId": table(STU), "matchType": "allConditions",
        "filters": {"conditions": [{"keyName": "agent_on", "keyValue": "={{ true }}"}]}, "returnAll": True}, [220, 300]),
    node("Run Info", "n8n-nodes-base.set", 3.4, {"assignments": {"assignments": [
        {"id": "e", "name": "email", "value": "={{ $json.email }}", "type": "string"},
        {"id": "r", "name": "run_id", "value": "={{ 'daily-' + $now.toFormat('yyyy-LL-dd') }}", "type": "string"}]},
        "options": {}}, [440, 300]),
    node("Run Agent", "n8n-nodes-base.executeWorkflow", 1.2, {
        "workflowId": {"__rl": True, "mode": "id", "value": core_id},
        "workflowInputs": {"mappingMode": "defineBelow", "value": {}}, "mode": "each",
        "options": {"waitForSubWorkflow": True}}, [660, 300], onError="continueRegularOutput"),
]
c = {}
for a, b in [("Every Morning", "Watching Students"), ("Watching Students", "Run Info"), ("Run Info", "Run Agent")]:
    link(c, a, b)
upsert("daily", {"name": "Wazifa — Daily Watch", "nodes": daily_nodes, "connections": c, "settings": SETTINGS})

print(json.dumps(IDS, indent=1))
