"""Helper: n8n + NocoDB API calls with keys from master.env (keys kabhi print nahi hoti)."""
import json, re, urllib.request

ENV = {}
for l in open("D:/Projects/.secrets/master.env", encoding="utf-8"):
    m = re.match(r"^([A-Z0-9_]+)=(.*)$", l.strip())
    if m:
        ENV[m[1]] = m[2].strip().strip('"')


def _req(url, method="GET", body=None, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    h = {"Content-Type": "application/json", "User-Agent": "wazifa-cli"}
    h.update(headers or {})
    r = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(r, timeout=180) as resp:
            t = resp.read().decode()
            return json.loads(t) if t.strip().startswith(("{", "[")) else t
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{e.code} {e.read().decode()[:400]}")


def n8n(path, method="GET", body=None):
    return _req(ENV["N8N_BASE_URL"].rstrip("/") + "/api/v1" + path, method, body, {"X-N8N-API-KEY": ENV["N8N_API_KEY"]})


def noco(path, method="GET", body=None):
    return _req(ENV["NOCODB_BASE_URL"].rstrip("/") + path, method, body, {"xc-token": ENV["NOCODB_TOKEN"]})
