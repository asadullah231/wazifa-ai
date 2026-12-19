"""Visuals for Wazifa AI: plain HTML/CSS charts (no extra library).
Parhne ki jagah dekhna: type-wise status bars, gap impact bars, 12-month timeline.
"""
import html
import re
from collections import Counter, defaultdict
from datetime import date

E = html.escape
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
_MRE = re.compile(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\b")


def _legend():
    return ("<div class='lg'><span><i class='sw sw-ready'></i>Ready to apply</span>"
            "<span><i class='sw sw-almost'></i>Almost there</span><span><i class='sw sw-no'></i>Not a fit</span></div>")


def by_type(rows) -> str:
    """Har type ka ek stacked bar: ready / almost / not a fit."""
    counts = defaultdict(Counter)
    for r in rows:
        counts[r.get("type", "Scholarship")][r["_eval"]["status"]] += 1
    order = sorted(counts, key=lambda t: (-(counts[t]["Ready to apply"] + counts[t]["Almost there"]), t))
    top = max(sum(c.values()) for c in counts.values())
    out = []
    for i, t in enumerate(order):
        c = counts[t]
        segs = ""
        for key, cls in (("Ready to apply", "ready"), ("Almost there", "almost"), ("Not eligible", "no")):
            n = c[key]
            if n:
                lbl = "Not a fit" if key == "Not eligible" else key
                segs += f"<i class='seg seg-{cls}' style='flex:{n}' data-tip='{E(t)}: {n} {lbl.lower()}'></i>"
        total = sum(c.values())
        open_n = c["Ready to apply"] + c["Almost there"]
        out.append(f"<div class='hb'><div class='hb-l'>{E(t)}</div>"
                   f"<div class='hb-track'><div class='hb-bar' style='width:{100 * total / top:.1f}%;animation-delay:{i * 70}ms'>{segs}</div></div>"
                   f"<div class='hb-v'><b>{open_n}</b>/{total}</div></div>")
    return (f"<div class='viz'><div class='viz-h'>Your matches by type</div>"
            f"<div class='viz-s'>Open to you out of all checked</div>{_legend()}{''.join(out)}</div>")


def _gap_key(g: str) -> str:
    gl = g.lower()
    if gl.startswith("take an english test"):
        return "Take an English test"
    if "work experience" in gl:
        return "Get more work experience"
    if gl.startswith("finish your current degree"):
        return "Finish your current degree"
    if gl.startswith("add your cgpa"):
        return "Add your CGPA"
    return g.split("(")[0].strip()


def gap_impact(rows) -> str:
    """Kaunsa ek gap theek karne se kitni opportunities 'Ready' ho jati hain."""
    unlock, appears = Counter(), Counter()
    for r in rows:
        ev = r["_eval"]
        if ev["status"] != "Almost there":
            continue
        keys = {_gap_key(g) for g in ev["gaps"]}
        for k in keys:
            appears[k] += 1
        if len(keys) == 1:
            unlock[next(iter(keys))] += 1
    if not appears:
        return ("<div class='viz'><div class='viz-h'>What unlocks the most</div>"
                "<div class='viz-empty'>No fixable gaps. Everything open to you is ready now.</div></div>")
    top = max(appears.values())
    out = []
    for i, (k, n) in enumerate(appears.most_common(5)):
        u = unlock[k]
        out.append(f"<div class='gb'><div class='gb-l'>{E(k)}</div>"
                   f"<div class='hb-track'><div class='hb-bar' style='width:{100 * n / top:.1f}%;animation-delay:{i * 90}ms'>"
                   f"<i class='seg seg-almost' style='flex:1' data-tip='{E(k)}: in {n} matches, alone blocks {u}'></i></div></div>"
                   f"<div class='hb-v'><b>+{u}</b> ready</div></div>")
    return ("<div class='viz'><div class='viz-h'>What unlocks the most</div>"
            "<div class='viz-s'>Bar = matches with this gap. Number = how many become ready if you fix just this.</div>"
            f"{''.join(out)}</div>")


def _window_months(r) -> tuple[set, int | None]:
    """Application window ke mahine (1-12) aur deadline ka mahina."""
    w = (r.get("usual_window") or "")
    wl = w.lower()
    dl = None
    if r.get("next_deadline"):
        try:
            dl = date.fromisoformat(r["next_deadline"]).month
        except ValueError:
            pass
    if "year-round" in wl or "rolling" in wl or "all year" in wl or "through the year" in wl:
        return set(range(1, 13)), dl
    first = w.split(";")[0]
    found = [MONTHS.index(m) + 1 for m in _MRE.findall(first)]
    if not found and dl:
        return {dl}, dl
    if not found:
        return set(), dl
    start = found[0]
    end = dl or found[-1]
    if "close" in first.lower():
        m = re.search(r"clos\w*[^;]{0,25}?\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)", first)
        if m:
            end = dl or MONTHS.index(m.group(1)) + 1
    months, m = set(), start
    for _ in range(12):
        months.add(m)
        if m == end:
            break
        m = m % 12 + 1
    return months, dl


def anchor(r) -> str:
    """Card ka html id, taake timeline/closing-soon se click karke wahan pohanch sakein."""
    return "oc-" + re.sub(r"[^a-z0-9]+", "-", str(r.get("id") or r.get("name", "")).lower()).strip("-")


def timeline(rows, limit: int = 10) -> str:
    """12 mahine ka gantt: har open match ki window + deadline dot."""
    today = date.today()
    cols = [((today.month - 1 + i) % 12) + 1 for i in range(12)]
    years = [today.year + (today.month - 1 + i) // 12 for i in range(12)]
    picks = []
    for r in rows:
        if r["_eval"]["status"] == "Not eligible":
            continue
        if any(g.startswith("Finish your current degree") for g in r["_eval"]["gaps"]):
            continue  # is cycle me nahi
        months, dl = _window_months(r)
        if months:
            picks.append((r, months, dl))
        if len(picks) >= limit:
            break
    if not picks:
        return ""
    head = "".join(f"<div class='tl-m{' tl-now' if i == 0 else ''}'>{MONTHS[m - 1]}"
                   f"{'<small>' + str(y) + '</small>' if i == 0 or m == 1 else ''}</div>" for i, (m, y) in enumerate(zip(cols, years)))
    body = []
    for j, (r, months, dl) in enumerate(picks):
        cls = "ready" if r["_eval"]["status"] == "Ready to apply" else "almost"
        cells = ""
        for i, m in enumerate(cols):
            on = m in months
            left = on and (cols[i - 1] not in months if i else True)
            right = on and (cols[i + 1] not in months if i < 11 else True)
            mark = "<b class='dl' title='Deadline'></b>" if dl == m and on else ""
            bar = ""
            if on:
                tip = E(r.get("usual_window") or "")
                bar = (f"<i class='tl-on tl-{cls}' style='animation-delay:{j * 60 + i * 20}ms' data-tip='{tip}' "
                       f"data-l='{int(left)}' data-r='{int(right)}'></i>")
            cells += f"<div class='tl-c'>{bar}{mark}</div>"
        body.append(f"<a class='tl-row tl-link' href='#{anchor(r)}' title='See details: {E(r['name'])}'>"
                    f"<div class='tl-n'>{E(r['name'])}"
                    f"<small>{E(r.get('type', 'Scholarship'))} · details &darr;</small></div>{cells}</a>")
    return (f"<div class='viz tl'><div class='viz-h'>Your year at a glance</div>"
            f"<div class='viz-s'>When each of your open matches takes applications. Dot = official deadline. Click a row for details.</div>"
            f"<div class='lg'><span><i class='sw sw-ready'></i>Ready to apply</span><span><i class='sw sw-almost'></i>Almost there</span>"
            f"<span><b class='dl dl-lg'></b>Deadline</span></div>"
            f"<div class='tl-grid'><div class='tl-row tl-head'><div class='tl-n'></div>{head}</div>{''.join(body)}</div></div>")


def waffle(rows) -> str:
    """Har square ek opportunity. Ready -> Almost -> Not a fit, hover/focus pe naam."""
    order = {"Ready to apply": 0, "Almost there": 1, "Not eligible": 2}
    cls = {"Ready to apply": "ready", "Almost there": "almost", "Not eligible": "no"}
    rs = sorted(rows, key=lambda r: order[r["_eval"]["status"]])
    n = Counter(r["_eval"]["status"] for r in rs)
    cells = "".join(
        f"<i class='wf wf-{cls[r['_eval']['status']]}' style='animation-delay:{i * 18}ms' "
        f"data-tip='{E(r['name'])} · {E(r['_eval']['status'] if r['_eval']['status'] != 'Not eligible' else 'Not a fit')}'></i>"
        for i, r in enumerate(rs))
    pct = round(100 * (n["Ready to apply"] + n["Almost there"]) / max(1, len(rs)))
    return (
        "<div class='viz snap'><div><div class='viz-h'>Your snapshot</div>"
        f"<div class='viz-s'>Each square is one of the {len(rs)} opportunities we checked for you. Hover to see which.</div>"
        f"<div class='wf-grid' role='img' aria-label='{n['Ready to apply']} ready, {n['Almost there']} almost there, "
        f"{n['Not eligible']} not a fit'>{cells}</div></div>"
        "<div class='snap-side'>"
        f"<div class='big'><b>{pct}%</b><span>of opportunities are open to you now or after a fix</span></div>"
        f"<div class='kpi'><i class='sw sw-ready'></i><b>{n['Ready to apply']}</b><span>Ready to apply</span></div>"
        f"<div class='kpi'><i class='sw sw-almost'></i><b>{n['Almost there']}</b><span>Almost there</span></div>"
        f"<div class='kpi'><i class='sw sw-no'></i><b>{n['Not eligible']}</b><span>Not a fit this cycle</span></div>"
        "</div></div>")
