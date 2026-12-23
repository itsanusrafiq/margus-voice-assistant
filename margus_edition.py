"""ROZ KI EDITION (2026-12-09, Muse ke 'editions' ka laptop wala roop).

Subah (9:00 ke baad, 21:30 se pehle) ek dafa: briefing ke saath 'aaj ke kaam' ke items.
Har item BHEJNE SE PEHLE dobara taaza jaancha jata hai (purana snapshot ghalat ho sakta hai), phir
faisla record hota hai: bhejo (wajah: time-sensitive / requested / new / ready-for-decision) ya
chhoro (wajah: moot / already-handled / already-told / muted). Faisle shared/edition-<din>.json me.
User ki pasand: shared/proactive-prefs.json {"mute": ["lessons", ...]} - ek dafa 'ye mat batao' hamesha
ka opt-out NAHI; sirf jab User saaf kahe 'ye kabhi mat batana' tab mute.
"""
import json
import time
from datetime import date, datetime, timedelta
from pathlib import Path


def _p(base, n):
    d = Path(base) / "shared"
    d.mkdir(parents=True, exist_ok=True)
    return d / n


def _j(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def prefs(base):
    return _j(_p(base, "proactive-prefs.json"), {"mute": []})


def set_mute(base, kind, on=True):
    pr = prefs(base)
    m = set(pr.get("mute", []))
    (m.add if on else m.discard)(kind)
    pr["mute"] = sorted(m)
    _p(base, "proactive-prefs.json").write_text(json.dumps(pr, ensure_ascii=False), encoding="utf-8")
    return pr


def _told_yesterday(base):
    y = (date.today() - timedelta(days=1)).isoformat()
    ed = _j(_p(base, f"edition-{y}.json"), {})
    return {i["text"] for i in ed.get("items", []) if i.get("decision") == "send"}


# --------- candidates: (kind, text, why, recheck) ; recheck() -> (ok, reason) ---------

def _cand_schedules(base):
    out = []
    try:
        import margus_schedule as S
    except Exception:
        return out
    end = datetime.now().replace(hour=23, minute=59).timestamp()
    for j in S.load(base):
        if j.get("enabled", True) and j.get("next_run") and j["next_run"] <= end:
            jid = j["id"]

            def chk(jid=jid):
                for x in S.load(base):
                    if x["id"] == jid:
                        return (x.get("enabled", True), "already-handled" if not x.get("enabled", True) else "time-sensitive")
                return (False, "moot")
            t = datetime.fromtimestamp(j["next_run"]).strftime("%I:%M %p")
            out.append(("schedule", f"Aaj {t}: {j['what'][:100]}", "time-sensitive", chk))
    return out


def _cand_loops(base, loops):
    """Kal ke adhoore kaam. Jaanch: aaj/kal ki diary me us ka 'ho gaya' to nahi."""
    out = []
    diary = []
    for d in (date.today(), date.today() - timedelta(days=1)):
        for it in _j(_p(base, f"diary-{d.isoformat()}.json"), []) or []:
            if isinstance(it, dict):
                diary.append(str(it.get("text", "")).lower())
    for L in (loops or [])[:6]:
        L = str(L).strip()
        if not L:
            continue
        keys = [w for w in L.lower().split() if len(w) > 4][:4]

        def chk(keys=keys):
            for line in diary:
                if keys and sum(1 for k in keys if k in line) >= max(1, len(keys) - 1) and any(
                        w in line for w in ("ho gaya", "kar diya", "done", "mukammal", "bhej diya", "verified")):
                    return (False, "already-handled")
            return (True, "ready-for-decision")
        out.append(("loop", "Kal ka adhoora: " + L[:140], "ready-for-decision", chk))
    return out


def _cand_lessons(base):
    out = []
    try:
        import margus_learn as Lm
        rows = Lm.load_lessons(base)
    except Exception:
        return out
    new = [r for r in rows if time.time() - r.get("at", 0) < 30 * 3600 and r.get("hits", 1) == 1]
    if new:
        out.append(("lessons", "Raat ko seekha: " + "; ".join(r["lesson"] for r in new[:3]), "new",
                    lambda: (True, "new")))
    return out


def _cand_skills(base, skills_dir):
    out = []
    try:
        nw = [d.name for d in Path(skills_dir).glob("learned-*")
              if time.time() - (d / "SKILL.md").stat().st_mtime < 30 * 3600]
    except Exception:
        nw = []
    if nw:
        out.append(("skills", "Nayi seekhi skill: " + ", ".join(nw[:3]), "new", lambda: (True, "new")))
    return out


def build(base, skills_dir="", loops=None, extra=None):
    """Wapas {"lines": [bhejne wale], "items": [sab faislon ke sath]}; file me bhi likhta hai.
    extra: [(kind, text, why, recheck)] host ki taraf se (mas. self-test ki kharabiyan)."""
    mute = set(prefs(base).get("mute", []))
    told = _told_yesterday(base)
    cands = (_cand_schedules(base) + _cand_loops(base, loops)
             + _cand_lessons(base) + _cand_skills(base, skills_dir) + list(extra or []))
    items, lines = [], []
    for kind, text, why, chk in cands:
        try:
            ok, reason = chk()                     # TAAZA jaanch - bhejne se theek pehle
        except Exception:
            ok, reason = False, "unconfirmed"
        dec = "send" if ok else "skip"
        if ok and kind in mute:
            dec, reason = "skip", "muted"
        elif ok and text in told and reason != "time-sensitive":
            dec, reason = "skip", "already-told"
        items.append({"kind": kind, "text": text, "decision": dec, "reason": reason})
        if dec == "send":
            lines.append(text)
    out = {"day": date.today().isoformat(), "at": time.time(), "items": items, "lines": lines}
    _p(base, f"edition-{out['day']}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                                      encoding="utf-8")
    return out
