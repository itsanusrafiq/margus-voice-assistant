"""MARGUS BRIEFING v2 - subah ka chhota khulasa.

Local data se briefing banata hai (koi internet/API nahi):
  - aaj ke + reh gaye reminders (shared/reminders.json, at/done
    ki asal parakh ke sath — v1 saare reminders utha leta tha)
  - user ke apne mahana yaad-dahani (monthly_notes.json) — sirf jab mauqa ho
  - battery (host deta hai — sirf jab dhyaan dene wali baat ho)
  - kal ki diary (shared/diary-<YYYY-MM-DD>.json)
  - mausam (host deta hai - assistant_app ka _WX)
Host call: build_briefing(BASE, weather={...}, battery={...})
  -> {"spoken": boli ja sakne wali, "card": card wali shakl}
"""
import json
import time
from pathlib import Path


def _load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return None


def _reminders(base):
    data = _load_json(Path(base) / "shared" / "reminders.json")
    out = []
    if isinstance(data, list):
        src = data
    elif isinstance(data, dict):
        src = data.get("items", []) or []
    else:
        src = []
    for r in src:
        if isinstance(r, dict) and r.get("text"):
            out.append(r)
        elif isinstance(r, str):
            out.append({"text": r, "at": 0})
    return out


def _monthly_line(base, now):
    """User ke apne mahana yaad-dahani (monthly_notes.json, ho to):
    [{"from": 25, "to": 27, "until": 28, "text": "... {left} din reh gaye"}]"""
    d = time.localtime(now).tm_mday
    for r in _load_json(Path(base) / "monthly_notes.json") or []:
        try:
            if int(r["from"]) <= d <= int(r["to"]):
                return str(r["text"]).replace("{left}", str(int(r.get("until", d)) - d))
        except Exception:
            continue
    return None


def _yesterday_diary(base, now):
    yday = time.strftime(
        "%Y-%m-%d", time.localtime(now - 86400))
    data = _load_json(
        Path(base) / "shared" / f"diary-{yday}.json")
    out = []
    if isinstance(data, list):
        for it in data:
            if isinstance(it, dict) and it.get("text"):
                out.append(str(it["text"]))
    return out[-3:]


def build_briefing(base, weather=None, now=None, battery=None):
    now = now or time.time()
    lt = time.localtime(now)
    day_start = now - (lt.tm_hour * 3600 + lt.tm_min * 60
                       + lt.tm_sec)
    date_line = time.strftime("%A, %d %B", lt)
    rems = _reminders(base)
    today = [str(r["text"]) for r in rems
             if not r.get("done")
             and day_start <= float(r.get("at", 0))
             < day_start + 86400][:4]
    missed = [str(r["text"]) for r in rems
              if not r.get("done")
              and 0 < float(r.get("at", 0)) < day_start][:3]
    diary = _yesterday_diary(base, now)
    cd = _monthly_line(base, now)

    spoken = [f"Subah bakhair. Aaj {date_line} hai."]
    card = [f"Aaj: {date_line}"]
    if weather and weather.get("temp") is not None:
        w = (f"Mausam {weather.get('temp')} degree hai, "
             f"{weather.get('desc', '')} - "
             f"{weather.get('place', '')}.")
        spoken.append(w)
        card.append(w)
    if cd:
        spoken.append(cd)
        card.append(cd)
    if today:
        spoken.append(
            f"Aaj ke {len(today)} reminders hain: "
            + "; ".join(today) + ".")
        card.append("Reminders: " + "; ".join(today))
    else:
        spoken.append("Aaj koi reminder nahi hai.")
    if missed:
        spoken.append(
            "Reh gaye reminders: " + "; ".join(missed) + ".")
        card.append("Reh gaye: " + "; ".join(missed))
    if battery:
        pct = battery.get("pct")
        hp = battery.get("health_pct")
        if pct is not None and pct < 40:
            bl = f"Battery sirf {pct}% hai - charger laga lena."
            spoken.append(bl)
            card.append(bl)
        if hp is not None and hp < 75:
            hl = f"Battery health {hp}% hai."
            spoken.append(hl)
            card.append(hl)
    if diary:
        spoken.append(
            "Kal ki ahem baatein: " + "; ".join(diary) + ".")
        card.append("Kal: " + "; ".join(diary))
    spoken.append("Bataiye, pehle kya karna hai?")
    return {"spoken": " ".join(spoken),
            "card": "\n".join(card)}
