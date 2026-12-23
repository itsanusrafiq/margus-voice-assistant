"""SCHEDULES + TRIGGERS (2026-12-09). User: "har roz / har hafte X karo", "Downloads me nayi file
aaye to Y karo". Laptop par chalta hai - is liye:
  * laptop band/soya tha aur waqt guzar gaya -> jaagte hi EK dafa 'chhoota hua' chalao (catch-up)
  * file trigger = halki polling (har ~30s), naya milta hai to ek dafa
Kaam ka asal chalana app karta hai (router se Doer/Hermes, ya sirf yaad-dihani).
File: shared/schedules.json
Job: {id, what, kind: once|daily|weekly|interval|file_new, time "HH:MM", days ["mon",..], date "YYYY-MM-DD",
      every_min, folder, pattern, remind_only, enabled, created, last_run, next_run, runs, seen}
"""
import fnmatch
import json
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
_ALIAS = {"monday": "mon", "tuesday": "tue", "wednesday": "wed", "thursday": "thu", "friday": "fri",
          "saturday": "sat", "sunday": "sun", "peer": "mon", "somwar": "mon", "mangal": "tue", "budh": "wed",
          "jumerat": "thu", "jummah": "fri", "juma": "fri", "hafta": "sat", "itwar": "sun", "ithwar": "sun"}


def _path(base):
    return Path(base) / "shared" / "schedules.json"


def load(base):
    try:
        return json.loads(_path(base).read_text(encoding="utf-8"))
    except Exception:
        return []


def save(base, jobs):
    p = _path(base)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(jobs, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


def _hm(t):
    t = str(t or "09:00").strip().lower().replace(".", ":")
    pm = "pm" in t
    t = t.replace("am", "").replace("pm", "").strip()
    h, _, m = t.partition(":")
    h, m = int(h or 9), int(m or 0)
    if pm and h < 12:
        h += 12
    if not (0 <= h < 24 and 0 <= m < 60):
        raise ValueError("waqt ghalat")
    return h, m


def _days(v):
    if not v:
        return []
    parts = v if isinstance(v, list) else str(v).replace("/", ",").replace(" ", ",").split(",")
    out = []
    for x in parts:
        x = x.strip().lower()
        if not x:
            continue
        d = _ALIAS.get(x, x[:3])
        if d in DAYS and d not in out:
            out.append(d)
    return out


def next_run(job, after=None):
    """Agla waqt (epoch) ya None."""
    now = datetime.fromtimestamp(after or time.time())
    k = job.get("kind")
    if k == "file_new":
        return None
    if k == "interval":
        last = job.get("last_run") or job.get("created") or time.time()
        return max(float(last) + 60 * max(5, int(job.get("every_min") or 60)), time.time() if after is None else after)
    h, m = _hm(job.get("time"))
    if k == "once":
        d = datetime.strptime(job.get("date") or now.strftime("%Y-%m-%d"), "%Y-%m-%d").replace(hour=h, minute=m)
        return d.timestamp() if not job.get("last_run") else None
    days = job.get("days") or (DAYS if k == "daily" else [])
    for i in range(0, 8):
        d = (now + timedelta(days=i)).replace(hour=h, minute=m, second=0, microsecond=0)
        if d <= now:
            continue
        if DAYS[d.weekday()] in days:
            return d.timestamp()
    return None


def add(base, what, kind, time_="", days=None, date="", every_min=0, folder="", pattern="*",
        remind_only=False):
    what = str(what or "").strip()
    if not what:
        raise ValueError("kya karna hai - khaali")
    kind = str(kind or "").lower().strip()
    if kind not in ("once", "daily", "weekly", "interval", "file_new"):
        raise ValueError("kind: once / daily / weekly / interval / file_new")
    job = {"id": uuid.uuid4().hex[:6], "what": what[:600], "kind": kind, "time": time_ or "09:00",
           "days": _days(days), "date": date, "every_min": int(every_min or 0), "folder": folder,
           "pattern": pattern or "*", "remind_only": bool(remind_only), "enabled": True,
           "created": time.time(), "last_run": None, "runs": 0, "seen": []}
    if kind == "weekly" and not job["days"]:
        raise ValueError("weekly ke liye din chahiye (mon, tue...)")
    if kind == "file_new":
        f = Path(folder)
        if not f.is_dir():
            raise ValueError(f"folder nahi mila: {folder}")
        job["seen"] = sorted(p.name for p in f.iterdir())[-500:]   # pehle se padi files gini nahi jayengi
    else:
        _hm(job["time"])
        job["next_run"] = next_run(job)
        if job["next_run"] is None:
            raise ValueError("ye waqt guzar chuka / ghalat hai")
    jobs = load(base)
    jobs.append(job)
    save(base, jobs)
    return job


def remove(base, key):
    key = str(key or "").strip().lower()
    jobs = load(base)
    keep = [j for j in jobs if not (j["id"] == key or (key and key in j["what"].lower()))]
    save(base, keep)
    return len(jobs) - len(keep)


def describe(j):
    k = j["kind"]
    if k == "daily":
        w = f"roz {j['time']}"
    elif k == "weekly":
        w = f"har {'/'.join(j['days'])} {j['time']}"
    elif k == "once":
        w = f"{j['date']} {j['time']}"
    elif k == "interval":
        w = f"har {j['every_min']} minute"
    else:
        w = f"jab '{j['folder']}' me nayi '{j['pattern']}' file aaye"
    nr = j.get("next_run")
    nxt = f" | agla: {datetime.fromtimestamp(nr).strftime('%a %d %b %I:%M %p')}" if nr else ""
    return f"[{j['id']}] {w}: {j['what'][:120]}{nxt}" + ("" if j.get("enabled", True) else " (band)")


def due(base, now=None):
    """Chalne wale kaam: [(job, reason)]; state yahin update hoti hai."""
    now = now or time.time()
    jobs = load(base)
    out, changed = [], False
    for j in jobs:
        if not j.get("enabled", True):
            continue
        if j["kind"] == "file_new":
            try:
                f = Path(j["folder"])
                names = sorted(p.name for p in f.iterdir() if p.is_file())
                new = [n for n in names if n not in j.get("seen", []) and fnmatch.fnmatch(n.lower(), j["pattern"].lower())
                       and not n.lower().endswith((".crdownload", ".part", ".tmp"))]
                if new:
                    j["seen"] = (j.get("seen", []) + new)[-500:]
                    j["last_run"], j["runs"] = now, j.get("runs", 0) + 1
                    out.append((dict(j, new_files=new), "nayi file"))
                    changed = True
            except Exception:
                pass
            continue
        nr = j.get("next_run")
        if nr and nr <= now:
            late = now - nr > 15 * 60
            j["last_run"], j["runs"] = now, j.get("runs", 0) + 1
            j["next_run"] = next_run(j, after=now)
            if j["kind"] == "once":
                j["enabled"] = False
            out.append((j, "chhoota hua (laptop band/soya tha)" if late else "waqt hua"))
            changed = True
    if changed:
        save(base, jobs)
    return out


def today(base):
    """Aaj ke baqi kaam (edition ke liye)."""
    end = datetime.now().replace(hour=23, minute=59).timestamp()
    return [j for j in load(base) if j.get("enabled", True) and j.get("next_run") and j["next_run"] <= end]
