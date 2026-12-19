"""Wazifa agent client: app se n8n webhooks (sync, run, feed). URL + key Streamlit secrets se aate hain."""
import json
import os
import urllib.request

import streamlit as st


def _cfg():
    try:
        url, key = st.secrets.get("WAZIFA_AGENT_URL"), st.secrets.get("WAZIFA_AGENT_KEY")
    except Exception:
        url, key = None, None
    url = url or os.getenv("WAZIFA_AGENT_URL")
    key = key or os.getenv("WAZIFA_AGENT_KEY")
    return (url.rstrip("/"), key) if url and key else (None, None)


def connected() -> bool:
    return _cfg()[0] is not None


def _post(path: str, body: dict, timeout=25):
    url, key = _cfg()
    if not url:
        return None
    req = urllib.request.Request(f"{url}/{path}", data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "X-Wazifa-Key": key})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode() or "{}")
    except Exception:
        return None


def sync(email, name, goals, profile, agent_on=False, salt="", pw_hash=""):
    return _post("wazifa-sync", {"email": email, "name": name, "goals": json.dumps(goals or {}),
                                 "profile": json.dumps(profile or {}), "agent_on": bool(agent_on),
                                 "pw_salt": salt, "pw_hash": pw_hash})


def run(email):
    return _post("wazifa-run", {"email": email})


def feed(email):
    """Returns (student dict, feed list) or (None, [])."""
    r = _post("wazifa-feed", {"email": email})
    if not r or not r.get("ok"):
        return None, []
    s = r.get("student") or {}
    return (s if s.get("email") else None), sorted(r.get("feed") or [], key=lambda f: f.get("id", 0), reverse=True)


def answer(feed_id, token, ans):
    """Email ya app se: 'yes' (apply karna hai) ya 'no' (not for me)."""
    r = _post("wazifa-answer", {"id": feed_id, "token": token, "answer": ans})
    return r if r and r.get("ok") else None
