"""RECIPES (2026-12-09, roadmap 3): jo kaam ek dafa KAMYAB hua (Doer done + alag jaanch ne
maana), us ke kaam wale qadam yaad. Agli dafa milta-julta goal aaye to Doer ko pehle se
raasta: soch kam, ghalti kam, raftaar zyada.
File: shared/recipes.json  [{goal, words, steps:[{tool,args}], ok, ts}]"""
import json
import re
import time
from pathlib import Path

_STOP = {"ko", "me", "mein", "ka", "ki", "ke", "se", "do", "de", "kar", "karo", "kardo", "aur", "the", "and",
         "par", "pe", "hai", "hain", "ye", "wo", "is", "us", "ek", "naam", "please", "jani", "zara", "bhi",
         "to", "na", "mujhe", "meri", "mera", "apne", "apni", "fir", "phir", "abhi", "wala", "wali"}
_OBSERVE = {"screen_elements", "list_folder", "find_file", "find_files", "recall_memory", "app_know",
            "read_text_file", "look_zoom", "mouse", "list_windows", "wait", "get_clipboard", "google_answer",
            "read_webpage", "web_agent"}


def _path(base):
    return Path(base) / "shared" / "recipes.json"


def _words(text):
    try:
        import margus_roman
        text = margus_roman.to_roman(str(text or ""))
    except Exception:
        text = str(text or "")
    return sorted({w for w in re.findall(r"[a-z0-9][a-z0-9.\-]+", text.lower()) if w not in _STOP and len(w) > 2})


def _load(base):
    try:
        return json.loads(_path(base).read_text(encoding="utf-8"))
    except Exception:
        return []


def save(base, goal, steps):
    """steps: Doer ke steps [{tool,args,res}] -> sirf kamyab KAAM wale qadam."""
    keep = []
    for s in steps or []:
        t = s.get("tool")
        r = str(s.get("res") or "")
        if t in _OBSERVE or not r.startswith(("[[OK]]", "[[VERIFIED]]")):
            continue
        keep.append({"tool": t, "args": s.get("args") or {}})
    if not keep:
        return False
    data = _load(base)
    w = _words(goal)
    for r in data:                           # wahi goal dobara - purani jagah naya
        if r.get("words") == w:
            r.update(steps=keep[:15], ok=int(r.get("ok", 1)) + 1, ts=time.time(), goal=goal[:300])
            break
    else:
        data.append({"goal": goal[:300], "words": w, "steps": keep[:15], "ok": 1, "ts": time.time()})
    data = sorted(data, key=lambda r: r.get("ts", 0))[-300:]
    p = _path(base)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return True


def find(base, goal, min_score=0.45):
    """Sab se milti kamyab recipe -> Doer ke liye text (ya '')."""
    q = set(_words(goal))
    if not q:
        return ""
    best, bs = None, 0.0
    for r in _load(base):
        w = set(r.get("words") or [])
        if not w:
            continue
        sc = len(q & w) / len(q | w)
        if sc > bs:
            best, bs = r, sc
    if not best or bs < min_score:
        return ""
    lines = [f"PICHHLI KAMYAB DAFA ({best.get('ok', 1)}x kamyab, milaan {bs:.0%}) - goal tha: \"{best['goal'][:160]}\"",
             "Ye qadam chale the (naam/raaste naye goal ke mutabiq badlo; pehle yahi raasta aazmao):"]
    for i, s in enumerate(best["steps"], 1):
        lines.append(f"  {i}. {s['tool']} {json.dumps(s['args'], ensure_ascii=False)[:180]}")
    return "\n".join(lines)
