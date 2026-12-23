"""MARGUS SOCH (2026-12-10) - Anadia ki din bhar ki diary: aap kis cheez par the, kab door the,
kab woh chup rahi, kab khud boli. Sirf is laptop par (shared/soch/), 14 din, raaz-chowkidar se saaf.

  note(base, presence)  - har ~20 s presence ka haal; ek hi app lagataar ho to ek hi tukda lamba hota hai
  event(base, kind, text) - "quiet" (chup rahi) | "spoke" (khud boli) | "held" (hadd/khamoshi me roka) | "note"
  day(base, d=None)     - us din ki tasveer (UI ke liye)
  spoke_today(base)     - aaj kitni dafa khud boli (roz ki hadd ke liye)
"""
import json
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path

KEEP_DAYS = 14   # din jitne purane mit jate hain
GAP = 90          # itne second ka faasla ho to naya tukda
AWAY = 300        # itni der keyboard/mouse na chale to "door"
_LOCK = threading.Lock()
_MEM = {}         # day -> data (cache)


def _dir(base):
    d = Path(base) / "shared" / "soch"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _f(base, d):
    return _dir(base) / f"day-{d}.json"


def _load(base, d):
    key = (str(base), d)
    if key in _MEM:
        return _MEM[key]
    try:
        v = json.loads(_f(base, d).read_text(encoding="utf-8"))
    except Exception:
        v = {"spans": [], "events": []}
    _MEM.clear() if len(_MEM) > 3 else None
    _MEM[key] = v
    return v


def _save(base, d, v):
    p = _f(base, d)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(v, ensure_ascii=False), encoding="utf-8")
    tmp.replace(p)


def _clean(t):
    t = str(t or "")[:90]
    try:
        import margus_secrets
        t = margus_secrets.clean(t)
    except Exception:
        pass
    return t


def _app_label(app):
    a = (app or "").lower().replace(".exe", "")
    names = {"code": "VS Code", "chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox", "explorer": "File Explorer",
             "whatsapp": "WhatsApp", "winword": "Word", "excel": "Excel", "powerpnt": "PowerPoint", "vlc": "VLC",
             "windowsterminal": "Terminal", "powershell": "PowerShell", "cmd": "Command Prompt", "teams": "Teams",
             "zoom": "Zoom", "notepad": "Notepad", "spotify": "Spotify", "obs64": "OBS", "telegram": "Telegram"}
    return names.get(a, (app or "").replace(".exe", "").replace(".EXE", "")[:30] or "Desktop")


def note(base, pv, now=None):
    """Presence ka ek naap darj karo."""
    now = now or time.time()
    d = date.fromtimestamp(now).isoformat()
    if (pv or {}).get("idle_s", 0) >= AWAY:
        app, title, kind = "Away", "", "away"
    else:
        app = _app_label((pv or {}).get("app"))
        title = _clean((pv or {}).get("title"))
        kind = "call" if (pv or {}).get("call") else ("video" if (pv or {}).get("video") else "work")
        if app.lower() in ("margus", "python", "pythonw"):
            app, title = "Margus", ""
    if app == "Desktop" and not title:
        return
    with _LOCK:
        v = _load(base, d)
        sp = v["spans"]
        last = sp[-1] if sp else None
        if last and last["app"] == app and last["kind"] == kind and now - last["e"] <= GAP:
            last["e"] = now
            if title and title not in last["titles"] and len(last["titles"]) < 6:
                last["titles"].append(title)
        else:
            sp.append({"s": now, "e": now, "app": app, "kind": kind, "titles": [title] if title else []})
        _save(base, d, v)


def event(base, kind, text, now=None):
    now = now or time.time()
    d = date.fromtimestamp(now).isoformat()
    with _LOCK:
        v = _load(base, d)
        v["events"].append({"t": now, "kind": kind, "text": _clean(text)[:160]})
        v["events"] = v["events"][-400:]
        _save(base, d, v)


def spoke_today(base):
    v = _load(base, date.today().isoformat())
    return sum(1 for e in v["events"] if e.get("kind") == "spoke")


def _hm(ts):
    return datetime.fromtimestamp(ts).strftime("%I:%M %p").lstrip("0")


def day(base, d=None):
    d = d or date.today().isoformat()
    with _LOCK:
        v = _load(base, d)
        spans = [dict(x) for x in v["spans"]]
        events = list(v["events"])
    # chhote (<60 s) tukde pichhle me milao - tasveer saaf rahe
    out = []
    for s in spans:
        dur = s["e"] - s["s"]
        if out and dur < 60 and s["s"] - out[-1]["e"] <= GAP:
            out[-1]["e"] = s["e"]
            continue
        if out and out[-1]["app"] == s["app"] and out[-1]["kind"] == s["kind"] and s["s"] - out[-1]["e"] <= GAP * 2:
            out[-1]["e"] = s["e"]
            out[-1]["titles"] = (out[-1]["titles"] + [t for t in s["titles"] if t not in out[-1]["titles"]])[:6]
            continue
        out.append(s)
    totals = {}
    for s in out:
        if s["kind"] != "away":
            totals[s["app"]] = totals.get(s["app"], 0) + (s["e"] - s["s"])
    top = sorted(totals.items(), key=lambda x: -x[1])[:6]
    days = sorted((p.stem[4:] for p in _dir(base).glob("day-*.json")), reverse=True)
    return {
        "day": d, "days": days[:KEEP_DAYS],
        "spans": [{"from": _hm(s["s"]), "to": _hm(s["e"]), "mins": max(1, round((s["e"] - s["s"]) / 60)), "app": s["app"],
                   "kind": s["kind"], "titles": s["titles"][:3], "s": s["s"]} for s in out if s["e"] - s["s"] >= 60 or s["kind"] != "work"],
        "events": [{"at": _hm(e["t"]), "kind": e["kind"], "text": e["text"], "t": e["t"]} for e in events],
        "top": [{"app": a, "mins": round(sec / 60)} for a, sec in top],
        "spoke": sum(1 for e in events if e["kind"] == "spoke"),
        "quiet": sum(1 for e in events if e["kind"] == "quiet"),
        "held": sum(1 for e in events if e["kind"] == "held"),
    }


def clear(base, d):
    with _LOCK:
        _MEM.clear()
        try:
            _f(base, d).unlink()
        except FileNotFoundError:
            pass


def prune(base):
    cut = (date.today() - timedelta(days=KEEP_DAYS)).isoformat()
    for p in _dir(base).glob("day-*.json"):
        if p.stem[4:] < cut:
            try:
                p.unlink()
            except Exception:
                pass


if __name__ == "__main__":
    import tempfile
    b = tempfile.mkdtemp()
    t0 = time.time() - 3600
    for i in range(20):
        note(b, {"app": "Code.exe", "title": "main.py - Margus", "idle_s": 0}, t0 + i * 20)
    for i in range(10):
        note(b, {"app": "chrome.exe", "title": "otp 482913 bank", "idle_s": 0, "video": True}, t0 + 420 + i * 20)
    note(b, {"app": "chrome.exe", "title": "", "idle_s": 900}, t0 + 700)
    note(b, {"app": "chrome.exe", "title": "", "idle_s": 900}, t0 + 780)
    event(b, "quiet", "call par the")
    event(b, "spoke", "battery 15%")
    r = day(b)
    assert r["spans"][0]["app"] == "VS Code" and r["spans"][1]["kind"] == "video", r["spans"]
    assert "482913" not in json.dumps(r), "raaz leak"
    assert r["spoke"] == 1 and r["quiet"] == 1 and spoke_today(b) == 1
    print("soch OK", [(s["app"], s["kind"], s["mins"]) for s in r["spans"]], r["top"])
