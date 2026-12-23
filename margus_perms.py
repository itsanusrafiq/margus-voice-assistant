"""IJAZAT KA MARKAZ (2026-12-09, Muse ke 'Allow once / lasting allow / History' ka laptop wala roop).

* Pakki ijazat (grant) sirf BHEJNE ke liye, aur sirf EK khaas shakhs ke liye: "Ali ko hamesha bhej sakte ho".
  Matlab: User ke APNE bole alfaz Ali ko jayen to "bhej do" kehna zaroori nahi. Margus/Hermes ka likha matn
  phir bhi pehle dikhaya jata hai (ye grant us qaide ko nahi badalta).
* Mitana / paisa / kharidari / password: PAKKI IJAZAT KABHI NAHI - har dafa nayi haan.
* Har ijazat ka istemal ya inkaar history me (shared/approvals-history.jsonl) - User dekh sakta hai.
* Grant sirf User ki apni zabaani baat se banta/hat-ta hai (tool -> live arm), kisi web page/email se nahi.
File: shared/permissions.json
"""
import json
import re
import time
import uuid
from pathlib import Path

NEVER = {"delete", "pay", "buy", "purchase", "password", "danger"}
ALLOWED = {"send"}


def _p(base, n):
    d = Path(base) / "shared"
    d.mkdir(parents=True, exist_ok=True)
    return d / n


def _norm(s):
    return " ".join(re.findall(r"[a-z0-9]+", str(s or "").lower()))


def grants(base):
    try:
        return json.loads(_p(base, "permissions.json").read_text(encoding="utf-8"))
    except Exception:
        return []


def _save(base, rows):
    p = _p(base, "permissions.json")
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


def log(base, event, cls="", tool="", target="", detail=""):
    try:
        with open(_p(base, "approvals-history.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": time.time(), "event": event, "cls": cls, "tool": tool,
                                "target": str(target)[:80], "detail": str(detail)[:160]}, ensure_ascii=False) + "\n")
    except Exception:
        pass


def grant(base, cls, target, app="whatsapp"):
    cls = str(cls or "").lower().strip()
    t = _norm(target)
    if cls in NEVER or cls not in ALLOWED:
        raise ValueError(f"'{cls}' ki pakki ijazat nahi di ja sakti - har dafa nayi haan chahiye")
    if len(t) < 2 or t in ("sab", "all", "everyone", "har kisi", "sab ko"):
        raise ValueError("pakki ijazat sirf EK khaas shakhs ke liye hoti hai, sab ke liye nahi")
    rows = grants(base)
    for g in rows:
        if g["cls"] == cls and g["target"] == t and g.get("app") == app:
            return g
    g = {"id": uuid.uuid4().hex[:6], "cls": cls, "target": t, "label": str(target).strip()[:60], "app": app,
         "created": time.time(), "uses": 0, "last_used": None}
    rows.append(g)
    _save(base, rows)
    log(base, "grant-banayi", cls, "", g["label"], app)
    return g


def revoke(base, key):
    k = _norm(key)
    rows = grants(base)
    keep = [g for g in rows if not (g["id"] == str(key).strip() or (k and (k == g["target"] or k in g["target"])))]
    _save(base, keep)
    for g in rows:
        if g not in keep:
            log(base, "grant-hatayi", g["cls"], "", g["label"], g.get("app", ""))
    return len(rows) - len(keep)


def allows(base, cls, target, app="whatsapp", use=True):
    """Kya is shakhs ke liye pakki ijazat hai? Naam poora milna chahiye (Ali != Ali Zong)."""
    t = _norm(target)
    if not t or cls not in ALLOWED:
        return None
    rows = grants(base)
    for g in rows:
        if g["cls"] == cls and g.get("app", "whatsapp") == app and g["target"] == t:
            if use:
                g["uses"] = int(g.get("uses", 0)) + 1
                g["last_used"] = time.time()
                _save(base, rows)
                log(base, "grant-istemal", cls, app, g["label"])
            return g
    return None


def history(base, n=15):
    out = []
    try:
        lines = _p(base, "approvals-history.jsonl").read_text(encoding="utf-8").splitlines()[-n:]
        for l in reversed(lines):
            j = json.loads(l)
            out.append(f"{time.strftime('%d %b %I:%M %p', time.localtime(j['t']))} - {j['event']}"
                       + (f" [{j['cls']}]" if j.get("cls") else "") + (f" {j['tool']}" if j.get("tool") else "")
                       + (f" -> {j['target']}" if j.get("target") else "")
                       + (f" ({j['detail']})" if j.get("detail") else ""))
    except Exception:
        pass
    return out


def describe(base):
    gs = grants(base)
    lines = ["PAKKI IJAZATEIN:" if gs else "Koi pakki ijazat nahi (har bhejne par 'bhej do' chahiye)."]
    for g in gs:
        lu = time.strftime('%d %b', time.localtime(g["last_used"])) if g.get("last_used") else "abhi tak nahi"
        lines.append(f"- [{g['id']}] {g['app']} par '{g['label']}' ko User ke apne alfaz bina 'bhej do' ke "
                     f"(istemal {g.get('uses', 0)}x, aakhri: {lu})")
    lines.append("Mitana, paisa, kharidari: kabhi pakki ijazat nahi - har dafa nayi haan.")
    return "\n".join(lines)
