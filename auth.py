"""Simple accounts for Wazifa AI: email + password (PBKDF2 hash), per-user saved goals and profile.
SQLite file data/users.db (gitignored). Streamlit Cloud pe restart hone pe ye file reset ho sakti hai.
"""
import hashlib
import hmac
import json
import os
import re
import sqlite3
from pathlib import Path

DB = Path(__file__).parent / "data" / "users.db"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _db():
    con = sqlite3.connect(DB)
    con.execute("create table if not exists users (email text primary key, name text, salt blob, hash blob, state text)")
    return con


def _hash(pw: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 200_000)


def sign_up(name: str, email: str, pw: str):
    """Returns (user dict, None) or (None, error message)."""
    email = (email or "").strip().lower()
    if not (name or "").strip():
        return None, "Add your name."
    if not EMAIL_RE.match(email):
        return None, "Enter a valid email address."
    if len(pw or "") < 6:
        return None, "Use a password with at least 6 characters."
    with _db() as con:
        if con.execute("select 1 from users where email=?", (email,)).fetchone():
            return None, "An account with this email already exists. Sign in instead."
        salt = os.urandom(16)
        con.execute("insert into users values (?,?,?,?,?)", (email, name.strip(), salt, _hash(pw, salt), "{}"))
    return {"email": email, "name": name.strip()}, None


def sign_in(email: str, pw: str):
    email = (email or "").strip().lower()
    with _db() as con:
        row = con.execute("select name, salt, hash from users where email=?", (email,)).fetchone()
    if not row or not hmac.compare_digest(_hash(pw or "", row[1]), row[2]):
        return None, "Email or password is not correct."
    return {"email": email, "name": row[0]}, None


def load_state(email: str) -> dict:
    with _db() as con:
        row = con.execute("select state from users where email=?", (email,)).fetchone()
    return json.loads(row[0]) if row and row[0] else {}


def save_state(email: str, state: dict):
    with _db() as con:
        con.execute("update users set state=? where email=?", (json.dumps(state, ensure_ascii=False), email))


def secret(email: str):
    """(salt hex, hash hex) for backup in the agent store."""
    with _db() as con:
        row = con.execute("select salt, hash from users where email=?", (email,)).fetchone()
    return (row[0].hex(), row[1].hex()) if row else ("", "")


def sign_in_remote(email: str, pw: str, remote: dict):
    """Local db reset ho gaya ho (Streamlit restart) to agent store wale hash se login + local copy wapas."""
    email = (email or "").strip().lower()
    try:
        salt, h = bytes.fromhex(remote.get("pw_salt") or ""), bytes.fromhex(remote.get("pw_hash") or "")
    except ValueError:
        return None, "Email or password is not correct."
    if not salt or not hmac.compare_digest(_hash(pw or "", salt), h):
        return None, "Email or password is not correct."
    state = {}
    for k in ("goals", "profile"):
        try:
            state[k] = json.loads(remote.get(k) or "null")
        except ValueError:
            state[k] = None
    with _db() as con:
        con.execute("insert or replace into users values (?,?,?,?,?)",
                    (email, remote.get("name") or "Student", salt, h, json.dumps(state)))
    return {"email": email, "name": remote.get("name") or "Student"}, None
