"""Matching engine: profile + scholarship -> eligibility, score, gaps.
Rule-based on purpose (deterministic, explainable). AI sirf CV parhne aur likhne ke liye hai.
"""
import json
import re
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"

LEVELS = ["Undergraduate", "Masters", "PhD", "Postdoc", "Short course"]
STAGES = ["High school", "Undergraduate student", "Fresh graduate", "Masters student", "PhD student",
          "Early-career professional", "Mid-career professional"]
TYPES = ["Scholarship", "Fellowship", "Leadership program", "Research grant", "Exchange program",
         "Internship", "Summer school", "Competition"]


def load_scholarships():
    """Sab opportunities: scholarships.json + research_*.json (fellowships, exchanges, internships...)."""
    rows, seen = [], set()
    files = [DATA_DIR / "scholarships.json"] + sorted(DATA_DIR.glob("research_*.json"))
    for fp in files:
        try:
            with open(fp, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            continue
        for s in data:
            if s.get("id") in seen:
                continue
            seen.add(s.get("id"))
            s.setdefault("type", "Scholarship")
            s.setdefault("stages", [])
            rows.append(s)
    return rows


def stage_of(profile):
    """Student abhi kis stage pe hai. LLM deta hai, warna level + experience se andaza."""
    st = profile.get("current_stage")
    if st in STAGES:
        return st
    lvl = (profile.get("current_level") or "").lower()
    try:
        wx = float(profile.get("work_experience_years") or 0)
    except (TypeError, ValueError):
        wx = 0
    if "phd" in lvl:
        return "PhD student"
    if "master" in lvl:
        return "Masters student"
    if "intermediate" in lvl:
        return "High school"
    if wx >= 5:
        return "Mid-career professional"
    if wx >= 1:
        return "Early-career professional"
    return "Fresh graduate" if lvl else None


def to_cgpa4(value):
    """CGPA ya percentage ko 4.0 scale par le aao. None agar samajh na aaye."""
    if value is None or value == "":
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        m = re.search(r"\d+(\.\d+)?", str(value))
        if not m:
            return None
        v = float(m.group())
    if v <= 4.0:
        return v
    if v <= 5.0:  # 5-point scale
        return round(v * 4 / 5, 2)
    if v <= 100:  # percentage (HEC rough rule)
        return round(v / 25, 2)
    return None


def _level_ok(profile, s):
    target = profile.get("target_level")
    levels = s.get("levels") or []
    if not target or not levels:
        return True
    return any(target.lower() in l.lower() or l.lower() in target.lower() for l in levels)


VAGUE = ("any", "varies", "priority", "thematic", "list", "related", "program", "selected", "set by")


def _english_rule(s):
    """'none' | 'check' (rule varies / after selection) | 'required'."""
    t = (s.get("english_test") or "").lower()
    if not t or "not required" in t:
        return "none"
    if "varies" in t or "after selection" in t:
        return "check"
    return "required"


def _field_rule(profile, s):
    """'ok' | 'check' (list is descriptive, confirm on site) | 'no'."""
    fields = [f.lower() for f in (s.get("fields") or [])]
    if not fields or any(f.strip() in ("any", "all fields", "all") for f in fields):
        return "ok"
    mine = (profile.get("field") or "").lower()
    if not mine:
        return "check"
    words = {w for w in mine.split() if len(w) > 3}
    if any(f in mine or mine in f or words & set(f.split()) for f in fields):
        return "ok"
    if any(v in f for f in fields for v in VAGUE):
        return "check"
    return "no"


def evaluate(profile, s):
    """Return dict: status, score (0-100), met, gaps (fixable), checks (confirm on site), blockers."""
    met, gaps, checks, blockers = [], [], [], []

    if s.get("type", "Scholarship") == "Scholarship":
        if _level_ok(profile, s):
            met.append(f"Offers {profile.get('target_level') or 'your level'}")
            if stage_of(profile) in ("High school", "Undergraduate student", "Masters student") and \
                    (profile.get("target_level") or "") in ("Masters", "PhD", "Postdoc"):
                gaps.append("Finish your current degree first (most need it done before the course starts)")
        else:
            blockers.append(f"Only for {', '.join(s.get('levels', []))}")
    else:
        stage, stages = stage_of(profile), s.get("stages") or []
        if not stages or not stage:
            checks.append("Confirm who can apply on the official page")
        elif s.get("levels") and set(s["levels"]) <= {"Postdoc"} and "phd" not in (profile.get("current_level") or "").lower():
            blockers.append("Needs a completed PhD")
        elif stage in stages:
            met.append(f"Open to {stage.lower()}s")
        else:
            blockers.append(f"Only for {', '.join(x.lower() for x in stages)}")

    fr = _field_rule(profile, s)
    if fr == "ok":
        met.append("Your field is accepted")
    elif fr == "check":
        checks.append(f"Confirm your field: {', '.join(s.get('fields', [])[:3])}")
    else:
        blockers.append(f"Fields limited to: {', '.join(s.get('fields', [])[:4])}")

    need = s.get("min_cgpa_4")
    mine = to_cgpa4(profile.get("cgpa"))
    if need:
        if mine is None:
            gaps.append(f"Add your CGPA (needs about {need}/4.0)")
        elif mine >= need:
            met.append(f"CGPA {mine} meets {need}")
        else:
            blockers.append(f"CGPA {mine} is below {need}")

    rule = _english_rule(s)
    has_test = bool(profile.get("english_test")) and str(profile.get("english_test")).lower() not in ("none", "no", "")
    if rule == "required":
        if has_test:
            met.append(f"English test: {profile.get('english_test')}")
        else:
            gaps.append(f"Take an English test ({s.get('english_test')})")
    elif rule == "check" and not has_test:
        checks.append(f"English proof rule: {s.get('english_test')}, check the official page")

    wx = s.get("work_experience_years")
    if wx:
        try:
            mine_wx = float(profile.get("work_experience_years") or 0)
        except (TypeError, ValueError):
            mine_wx = 0
        if mine_wx >= wx:
            met.append(f"{mine_wx:g} yrs work experience meets {wx}")
        else:
            gaps.append(f"Needs {wx} yrs work experience (you have {mine_wx:g})")

    age_limit = s.get("age_limit")
    if age_limit and profile.get("age"):
        try:
            if int(profile["age"]) > age_limit:
                blockers.append(f"Age limit {age_limit}")
            else:
                met.append(f"Within age limit {age_limit}")
        except (TypeError, ValueError):
            pass

    prefs = [c.lower() for c in profile.get("preferred_countries") or []]
    country_bonus = 5 if prefs and any(p in (s.get("country") or "").lower() for p in prefs) else 0

    total = len(met) + len(gaps) + len(blockers) + 0.5 * len(checks)
    score = round(100 * len(met) / total) if total else 50
    score = min(100, score + country_bonus)
    if profile.get("full_funding_only") and s.get("type", "Scholarship") == "Scholarship" and s.get("funding") != "Fully funded":
        blockers.append("Not fully funded")

    if blockers:
        status = "Not eligible"
        score = min(score, 35)
    elif gaps:
        status = "Almost there"
    else:
        status = "Ready to apply"
    return {"status": status, "score": score, "met": met, "gaps": gaps, "checks": checks, "blockers": blockers}


def match_all(profile, scholarships):
    rows = []
    for s in scholarships:
        r = evaluate(profile, s)
        rows.append({**s, **{"_eval": r}})
    order = {"Ready to apply": 0, "Almost there": 1, "Not eligible": 2}
    rows.sort(key=lambda x: (order[x["_eval"]["status"]], -x["_eval"]["score"]))
    return rows
