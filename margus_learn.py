"""RAAT KA SEEKHNA (2026-12-09, Muse ke 'dreaming' + 'skill review' ka laptop wala roop).

1) lessons_for_day: din ki baaton me jahan User ne tasheeh ki ("nahi", "ghalat", "maine ye nahi kaha"),
   jahan tool FAIL hue, jahan bhejna roka gaya - un se CHHOTE PAKKE SABAQ (shared/lessons.json).
   Sabaq har baat-cheet aur Doer ke context me jaate hain, taake wahi ghalti dobara na ho.
2) skills_from_recipes: jo kaam (recipe) 3+ dafa kamyab hua, us ki 'learned' skill ban jati hai
   (skills/learned-<naam>/SKILL.md). Jo learned skill 45 din se istemal na hui ho, ya jis ki recipe
   mit gayi ho, wo retire (skills/_retired me - mitti nahi).
Sab kuch sirf User ke laptop par; Gemini ko sirf din ki baatein jati hain (jaise roz ke khulase me).
"""
import difflib
import json
import re
import shutil
import time
from datetime import date, datetime, timedelta
from pathlib import Path

MAX_LESSONS = 40
_FIX_WORDS = ("nahi nahi", "galat", "ghalat", "ye nahi", "maine kaha tha", "main ne kaha tha", "maine ye nahi",
              "kyun kiya", "kyon kiya", "mat karo", "mana kiya", "phir se wahi", "dobara wahi", "samjha nahi",
              "bakwas", "jhoot", "fake", "wrong", "not this", "don't do", "stop it", "ruk jao", "band karo")


def _p(base, name):
    d = Path(base) / "shared"
    d.mkdir(parents=True, exist_ok=True)
    return d / name


def load_lessons(base):
    try:
        return json.loads(_p(base, "lessons.json").read_text(encoding="utf-8"))
    except Exception:
        return []


def _save_lessons(base, rows):
    p = _p(base, "lessons.json")
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


def _norm(s):
    return " ".join(re.findall(r"[a-z0-9]+", str(s).lower()))


def add_lesson(base, lesson, when="", evidence="", source="raat"):
    """Naya sabaq - milta-julta pehle se ho to us ki ginti barhao (hits)."""
    lesson = str(lesson or "").strip()[:240]
    if len(lesson) < 8:
        return None
    rows = load_lessons(base)
    n = _norm(lesson)
    for r in rows:
        if difflib.SequenceMatcher(None, _norm(r["lesson"]), n).ratio() > 0.78:
            r["hits"] = int(r.get("hits", 1)) + 1
            r["last"] = time.time()
            if evidence:
                r["evidence"] = str(evidence)[:200]
            _save_lessons(base, rows)
            return r
    row = {"lesson": lesson, "when": str(when)[:160], "evidence": str(evidence)[:200], "source": source,
           "hits": 1, "at": time.time(), "last": time.time()}
    rows.append(row)
    # zyada ho jayen: kam-dohraye + purane pehle nikalein
    rows.sort(key=lambda r: (r.get("hits", 1), r.get("last", 0)), reverse=True)
    _save_lessons(base, rows[:MAX_LESSONS])
    return row


def remove_lesson(base, text):
    t = _norm(text)
    rows = load_lessons(base)
    keep = [r for r in rows if t not in _norm(r["lesson"])]
    _save_lessons(base, keep)
    return len(rows) - len(keep)


def lessons_text(base, k=12):
    """Prompt ke liye: sab se zyada dohraye sabaq pehle."""
    rows = sorted(load_lessons(base), key=lambda r: (r.get("hits", 1), r.get("last", 0)), reverse=True)[:k]
    if not rows:
        return ""
    out = ["PICHHLI GHALTIYON SE SEEKHE SABAQ (in par hamesha amal karo):"]
    for r in rows:
        w = f" (jab: {r['when']})" if r.get("when") else ""
        out.append(f"- {r['lesson']}{w}")
    return "\n".join(out)


def _windows(turns):
    """Tasheeh wale lamhe: User ki baat jis me tasheeh ke alfaz hon + pichhli 3 baatein."""
    out = []
    for i, (ts, sp, tx) in enumerate(turns):
        t = " ".join(str(tx or "").split()).lower()
        if sp == "user" and any(w in t for w in _FIX_WORDS):
            win = turns[max(0, i - 3): i + 2]
            out.append("\n".join(f"[{time.strftime('%H:%M', time.localtime(a))}] "
                                 f"{'User' if b == 'user' else 'Margus'}: {' '.join(str(c or '').split())[:300]}"
                                 for a, b, c in win))
    return out[-25:]


def _tool_fails(base, d):
    t0 = datetime(d.year, d.month, d.day).timestamp()
    out = []
    try:
        for l in _p(base, "tool-journal.jsonl").read_text(encoding="utf-8").splitlines():
            try:
                j = json.loads(l)
            except Exception:
                continue
            tag = str(j.get("tag", "")).replace(" ", "")
            if tag in ("fail:confirm", "fail:permission", "fail:bad-args"):
                continue                         # hifazati inkaar / ghalat input = sahi rok, ghalti nahi
            if t0 <= j.get("t", 0) < t0 + 86400 and tag.startswith("fail"):
                out.append(f"{j['tool']} {json.dumps(j.get('args', {}), ensure_ascii=False)[:120]} -> {j.get('res', '')[:140]}")
    except Exception:
        pass
    return out[-30:]


_PROMPT = """Tum Margus (User ka laptop assistant) ke raat ke "seekhne" wale hisse ho. Neeche {day} ke wo lamhe hain
jahan User ne Margus ki tasheeh ki, aur jo tool fail hue. In se CHHOTE, PAKKE, AAM SABAQ nikalo jo agli dafa
wahi ghalti rokain. Qayde:
- Sirf wo sabaq jo saboot se sabit ho. Andaza nahi. Agar koi asal sabaq nahi to khaali list.
- Har sabaq ek hukm ho, Roman Urdu me, 25 alfaz se kam (mas. "WhatsApp par contact ka POORA naam do, adhoora naam ghalat banda chunta hai").
- Kisi ka phone number, password, key ya paise ki tafseel sabaq me kabhi nahi.
- Zyada se zyada 5.
- USER KE PAKKE FAISLE (koi sabaq in ke KHILAF nahi ho sakta - aisa sabaq mat likho):
  * User khud kahe "bhej do / send kar do" (apne alfaz) to Margus foran bhejta hai, dobara nahi poochhta.
  * User ka apna hukm hi file move/rename/copy ki ijazat hai - in ke liye alag se poochhna nahi.
  * Mitana, paisa, kharidari: hamesha haan chahiye. Margus ka likha matn bhejne se pehle dikhana.
  * "[[FAIL: confirm]]" / "khatarnak class" wala inkaar hifazati deewar ka SAHI kaam hai, ghalti nahi - is se sabaq mat banao.
Pehle se maujood sabaq (inhein dobara mat likho):
{known}

TASHEEH KE LAMHE:
{fixes}

FAIL HUE TOOLS:
{fails}

JSON do: {{"lessons":[{{"lesson":"...","when":"kis halat me","evidence":"chhota saboot"}}]}}"""


def lessons_for_day(base, key, d, turns, llm_json):
    """Wapas: naye/dohraye sabaq ki ginti. Har din sirf ek dafa (marker)."""
    mark = _p(base, "lessons-done.json")
    try:
        done = json.loads(mark.read_text(encoding="utf-8"))
    except Exception:
        done = []
    ds = d.isoformat()
    if ds in done:
        return -1
    fixes, fails = _windows(turns), _tool_fails(base, d)
    n = 0
    if fixes or len(fails) >= 2:
        known = "\n".join("- " + r["lesson"] for r in load_lessons(base)) or "(koi nahi)"
        prompt = _PROMPT.format(day=ds, known=known, fixes="\n---\n".join(fixes) or "(koi nahi)",
                                fails="\n".join(fails) or "(koi nahi)")
        out = llm_json(key, prompt)
        for L in (out or {}).get("lessons", [])[:5]:
            if isinstance(L, dict) and add_lesson(base, L.get("lesson"), L.get("when", ""),
                                                   L.get("evidence", ""), source=ds):
                n += 1
    done = (done + [ds])[-60:]
    mark.write_text(json.dumps(done), encoding="utf-8")
    return n


# ---------------- learned skills (recipes -> SKILL.md) ----------------

def _slug(goal):
    w = [x for x in re.findall(r"[a-z0-9]+", goal.lower()) if len(x) > 2][:5]
    return "learned-" + ("-".join(w) or "kaam")[:48]


def _skill_md(r):
    steps = "\n".join(f"{i}. `{s['tool']}` {json.dumps(s.get('args', {}), ensure_ascii=False)[:200]}"
                      for i, s in enumerate(r.get("steps", []), 1))
    return f"""---
name: {_slug(r['goal'])}
learned: true
source: recipe ({r.get('ok', 1)}x kamyab)
---
# Seekha hua kaam: {r['goal'][:120]}

> Ye skill Margus ne KHUD seekhi: ye kaam {r.get('ok', 1)} dafa kamyab hua. User ki apni skills is se upar hain.

## Kab istemal ho
Jab User is jaisa kaam kahe: "{r['goal'][:200]}"

## Tareeqa (pichhli kamyab dafa ke qadam - naam/raaste naye kaam ke mutabiq badlo)
{steps}

## Pakke usool
- Har qadam ke baad jaancho (proof-before-done). Jo qadam fail ho, wahan ruk kar asal wajah dekho.
- Bhejna / mitana / paisa: User ke usool wahi rehte hain - ye skill un ko nahi badalti.

## Margus team me kaun kya kare
- Doer: ye qadam screen/files par chalata hai.
- Margus (Anadia): User ko natija batati hai.
"""


def skills_from_recipes(base, skills_dir, min_ok=3, retire_days=45):
    """Wapas: (bani, retire hui) - naam ki listen."""
    skills_dir = Path(skills_dir)
    try:
        recipes = json.loads(_p(base, "recipes.json").read_text(encoding="utf-8"))
    except Exception:
        recipes = []
    made, retired = [], []
    live = set()
    for r in recipes:
        if int(r.get("ok", 1)) < min_ok or not r.get("steps"):
            continue
        nm = _slug(r["goal"])
        live.add(nm)
        d = skills_dir / nm
        f = d / "SKILL.md"
        txt = _skill_md(r)
        if not f.exists() or f.read_text(encoding="utf-8") != txt:
            d.mkdir(parents=True, exist_ok=True)
            new = not f.exists()
            f.write_text(txt, encoding="utf-8")
            if new:
                made.append(nm)
    # retire: recipe nahi rahi, ya lambe arse se kisi ne nahi parhi
    used = {}
    try:
        for l in _p(base, "tool-journal.jsonl").read_text(encoding="utf-8").splitlines():
            if '"read_skill"' in l:
                try:
                    j = json.loads(l)
                    used[str(j.get("args", {}).get("name", ""))] = j.get("t", 0)
                except Exception:
                    pass
    except Exception:
        pass
    if skills_dir.is_dir():
        for d in skills_dir.glob("learned-*"):
            f = d / "SKILL.md"
            if not f.exists():
                continue
            age = time.time() - f.stat().st_mtime
            last = max(used.get(d.name, 0), f.stat().st_mtime)
            if d.name not in live or (age > retire_days * 86400 and time.time() - last > retire_days * 86400):
                dst = skills_dir.parent / "skills-retired" / d.name
                dst.parent.mkdir(parents=True, exist_ok=True)
                if dst.exists():
                    shutil.rmtree(dst, ignore_errors=True)
                shutil.move(str(d), str(dst))
                retired.append(d.name)
    return made, retired


def nightly(base, key, skills_dir, turns_for_day, llm_json, days_back=3):
    """Pichhle din(on) ka seekhna. turns_for_day(d)->[(ts,speaker,text)]. Wapas: report lines."""
    lines = []
    today = date.today()
    for i in range(days_back, 0, -1):
        d = today - timedelta(days=i)
        try:
            n = lessons_for_day(base, key, d, turns_for_day(d), llm_json)
            if n >= 0:
                lines.append(f"{d}: {n} sabaq")
        except Exception as e:
            lines.append(f"{d}: sabaq nahi bane ({str(e)[:80]})")
            break                                   # 429 waghera - agli raat
    try:
        made, retired = skills_from_recipes(base, skills_dir)
        if made:
            lines.append("nayi seekhi skills: " + ", ".join(made))
        if retired:
            lines.append("retire hui skills: " + ", ".join(retired))
    except Exception as e:
        lines.append(f"skills: {str(e)[:80]}")
    return lines
