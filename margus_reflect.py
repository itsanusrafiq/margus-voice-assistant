"""MARGUS RAAT KA KHULASA + PROJECTS (Batch 2, 2026-12-05).

Teen darje ki yaad (margus_memory ke upar):
  1. Kachi baatein (turns)           - margus_memory pehle se rakhta hai
  2. Din ka khulasa (days)           - har din ki baaton se 3-5 line, adhoore
                                       kaam (open loops) ke sath
  3. Pakki yaad (facts + projects)   - khulase se nikle naye facts (trust=2,
                                       'andaza') aur chalu projects ka haal
Reflection raat ko nahi chal saki (laptop band) to agli dafa khulte hi
pichhle 7 din me jo din reh gaye un ka khulasa ban jata hai (catch-up).
Model: Gemini text (REST). Koi ghalti raise nahi hoti.
"""
import json
import time
import urllib.request
from datetime import date, datetime, timedelta

MODEL = "gemini-3.5-flash-lite"
_BASE = [None]          # app BASE (margus_mind ke liye) - catch_up set karta hai
_SCHEMA = """
CREATE TABLE IF NOT EXISTS days(
  day TEXT PRIMARY KEY, summary TEXT, open_loops TEXT, turns INTEGER, ts REAL);
CREATE TABLE IF NOT EXISTS projects(
  name TEXT PRIMARY KEY, status TEXT, next TEXT, updated REAL,
  done INTEGER DEFAULT 0);
"""


def _mm():
    """Asal yaad wali DB: frozen app me _internal\\margus-memory.db (wahi jo
    live session likhta/parhta hai). File se load hone par kabhi root wali
    purani margus_memory.py (khaali DB) mil jati thi - zabardasti sahi DB."""
    import os
    import sys
    import margus_memory as mm
    if getattr(sys, "frozen", False):
        tgt = os.path.join(getattr(sys, "_MEIPASS", ""), "margus-memory.db")
        if os.path.exists(tgt) and os.path.abspath(mm.DB_PATH) != os.path.abspath(tgt):
            with mm._lock:
                try:
                    if mm._conn is not None:
                        mm._conn.close()
                except Exception:
                    pass
                mm._conn = None
                mm.DB_PATH = tgt
    return mm


def _db():
    mm = _mm()
    c = mm._db()
    c.executescript(_SCHEMA)
    return mm, c


def _bounds(d):
    t0 = datetime(d.year, d.month, d.day).timestamp()
    return t0, t0 + 86400


def day_turns(d):
    mm, c = _db()
    t0, t1 = _bounds(d)
    with mm._lock:
        rows = c.execute("SELECT ts,speaker,text FROM turns WHERE ts>=? AND ts<? ORDER BY ts",
                         (t0, t1)).fetchall()
    return rows


def _gemini(key, prompt, timeout=60):
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}}
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        j = json.loads(r.read().decode("utf-8"))
    txt = "".join(p.get("text", "") for p in j["candidates"][0]["content"]["parts"])
    return json.loads(txt)


_PROMPT = """You are the memory of Margus, a personal voice assistant for User (Pakistan).
Below are the conversation turns of ONE day ({day}) between User ("user") and Margus ("assistant").
Write the day's memory. Use ROMAN URDU (Latin letters, never Devanagari/Arabic script).
Return JSON exactly:
{{"summary": "3-5 short lines: what User did/asked, decisions, results",
  "open_loops": ["kaam jo adhoora raha ya User ne baad me karne ko kaha"],
  "facts": [{{"key": "short_snake_key", "value": "lasting fact about User (preference, person, plan)", "quote": "User's EXACT words from the transcript that prove it (copy, do not paraphrase)"}}],
  "projects": [{{"name": "project name", "status": "kahan tak pohncha", "next": "agla qadam"}}]}}
Rules: facts ONLY if User clearly said it about HIMSELF or his own life/people/work and it
stays true for weeks (no moods, no one-off commands, no guesses, no facts about what a guest
likes, max 5). Keys must follow the existing style: "person:<name>", "user:<topic>",
"kaam:<topic>". ALREADY KNOWN FACTS are listed below - NEVER repeat them in other words; only
output a fact if it is NEW, or if it CHANGES a known one (then reuse that exact key).
projects = ongoing multi-day work only (e.g. a YouTube channel, an app build), max 5; reuse a
known project's exact name. Ignore noise like "<noise>". Empty lists are fine.
Also extract "procedures": HOW User/Margus got something done on the laptop that worked (app/site,
task, short numbered steps incl. which buttons/boxes) - from the TOOL LOG below, only successful
(verified/ok) sequences worth reusing, max 4. JSON key "procedures":[{{"app":"","task":"","steps":""}}]
Known projects so far: {known}
ALREADY KNOWN FACTS:
{facts}

TOOL LOG (Margus ke tools us din):
{tools}

TURNS:
{turns}"""


def reflect_day(key, d, force=False):
    """Ek din ka khulasa. Wapas: chhota natija text."""
    mm, c = _db()
    ds = d.isoformat()
    if not force:
        with mm._lock:
            if c.execute("SELECT 1 FROM days WHERE day=?", (ds,)).fetchone():
                return f"{ds}: pehle se bana hua"
    rows = day_turns(d)
    lines = []
    for ts, sp, tx in rows:
        tx = " ".join((tx or "").split())
        if not tx or tx.strip("<>").lower() in ("noise",):
            continue
        lines.append(f"[{time.strftime('%H:%M', time.localtime(ts))}] {sp}: {tx[:400]}")
    if len(lines) < 4:
        with mm._lock:
            c.execute("INSERT OR REPLACE INTO days VALUES(?,?,?,?,?)",
                      (ds, "", "[]", len(lines), time.time()))
            c.commit()
        return f"{ds}: baatein bohat kam - khulasa nahi"
    convo = "\n".join(lines)
    if len(convo) > 60000:                 # bohat lamba din - aakhir zyada ahem
        convo = convo[:15000] + "\n...\n" + convo[-45000:]
    known = ", ".join(p["name"] for p in projects()) or "none"
    with mm._lock:
        kf = c.execute("SELECT key, value, trust FROM facts WHERE "
                       "COALESCE(status,'active')='active'").fetchall()
    facts_txt = "\n".join(f"- {k}: {v[:140]}" for k, v, _t in kf) or "(none)"
    try:
        import margus_mind as _mind
        _tools = _mind.day_procedures(_BASE[0], d) if _BASE[0] else ""
    except Exception:
        _mind, _tools = None, ""
    _pr = _PROMPT.format(day=ds, known=known, turns=convo, facts=facts_txt, tools=_tools or "(none)")
    try:
        out = _gemini(key, _pr)
    except Exception:
        time.sleep(8)                      # 429/503 - ek dafa dobara
        out = _gemini(key, _pr)
    if not isinstance(out, dict):
        out = {}
    # 2026-12-10 MARGUS YAAD-RAKHWALA: har fact ke sath User ka asal jumla - wo jumla User ki kisi
    # baat me na mile to fact RADD (gharhi hui yaad ka raasta band).
    try:
        import margus_yaad
        _user = [tx for _ts, sp, tx in rows if sp == "user" and tx]
        _ok, _bad = margus_yaad.gate_facts(out.get("facts") or [], _user)
        out["facts"] = _ok
        for _b in _bad[:5]:
            print(f"YAAD RADD (saboot nahi, milaan {_b.get('_milaan')}): {_b.get('key')} = {str(_b.get('value'))[:80]}")
    except Exception as _ge:
        print("YAAD gate:", _ge)
    summ = str(out.get("summary") or "").strip()[:1200]
    loops = [str(x)[:200] for x in (out.get("open_loops") or []) if x][:8]
    with mm._lock:
        c.execute("INSERT OR REPLACE INTO days VALUES(?,?,?,?,?)",
                  (ds, summ, json.dumps(loops, ensure_ascii=False), len(lines), time.time()))
        c.commit()
    nf = 0
    # MEM0 andaaz: har naye fact par ADD/UPDATE/DELETE/NONE ka faisla
    if _mind is not None and _BASE[0]:
        try:
            cands = [f for f in (out.get("facts") or []) if isinstance(f, dict)]
            ops = _mind.consolidate(_BASE[0], cands, evidence=f"{ds} ki baaton se")
            nf = len(ops)
            out["facts"] = []                              # faisla ho chuka
            for p in (out.get("procedures") or [])[:4]:
                if isinstance(p, dict) and p.get("app") and p.get("steps"):
                    _mind.learn(p["app"], p.get("task", ""), p["steps"], source="reflection")
        except Exception as e:
            print("REFLECT mind:", e)
    for f in (out.get("facts") or [])[:5]:
        if not isinstance(f, dict):
            continue
        k, v = str(f.get("key") or "").strip().lower(), str(f.get("value") or "").strip()
        if not k or not v or _dupe(k, v, kf) or mm.is_tombstoned(k):
            continue
        if k:
            try:
                mm.remember(k, v, category="reflection", trust=2,
                            evidence=f"{ds} ki baaton se", source="reflection")
                nf += 1
            except Exception:
                pass
    np_ = 0
    for p in (out.get("projects") or [])[:5]:
        if isinstance(p, dict) and p.get("name"):
            project_set(p["name"], p.get("status", ""), p.get("next", ""))
            np_ += 1
    return f"{ds}: khulasa bana ({len(lines)} baatein, {nf} facts, {np_} projects)"


def _norm(s):
    import re
    return set(w for w in re.findall(r"[a-z0-9]+", (s or "").lower().replace("_", " "))
               if len(w) > 2 and w not in {"user", "the", "hai", "aur", "who", "and", "his",
                                           "person", "kaam", "friend", "dost", "jise", "bhi"})


def _dupe(k, v, known):
    """Naya fact purane ka doosra roop to nahi? User ki apni batayi (trust 1)
    baat ko andaza kabhi nahi badalta."""
    nk, nv = _norm(k), _norm(v)
    for ok, ov, tr in known:
        if ok == k:
            return tr == 1                    # User ki baat - mat chhero
        ov_n, ok_n = _norm(ov), _norm(ok)
        vo = len(nv & ov_n) / max(1, min(len(nv), len(ov_n))) if nv and ov_n else 0
        if nk and len(nk & ok_n) >= max(1, len(nk) // 2) and vo >= 0.3:
            return True                       # wahi shakhs/cheez, doosra naam
        if vo >= 0.6:
            return True
    return False


def catch_up(key, days_back=7, today=None, base=None):
    if base:
        _BASE[0] = base
    """Pichhle din jin ka khulasa nahi bana - bana do. Aaj ka din raat 11
    ke baad hi."""
    today = today or date.today()
    res = []
    start = today if datetime.now().hour >= 23 else today - timedelta(days=1)
    for i in range(days_back):
        d = start - timedelta(days=i)
        try:
            r = reflect_day(key, d, force=(d == today))
            if "pehle se" not in r:
                res.append(r)
        except Exception as e:
            res.append(f"{d}: ghalti {type(e).__name__}")
    return res


# ---------------- projects ----------------

def projects(include_done=False):
    mm, c = _db()
    with mm._lock:
        rows = c.execute("SELECT name,status,next,updated,done FROM projects "
                         + ("" if include_done else "WHERE done=0 ") + "ORDER BY updated DESC").fetchall()
    return [{"name": n, "status": s or "", "next": x or "", "updated": u, "done": bool(dn)}
            for n, s, x, u, dn in rows]


def _find(c, name):
    n = (name or "").strip()
    row = c.execute("SELECT name FROM projects WHERE lower(name)=lower(?)", (n,)).fetchone()
    if row:
        return row[0]
    row = c.execute("SELECT name FROM projects WHERE lower(name) LIKE ? ORDER BY updated DESC",
                    (f"%{n.lower()}%",)).fetchone()
    return row[0] if row else None


def project_set(name, status="", next_step=""):
    mm, c = _db()
    with mm._lock:
        nm = _find(c, name) or name.strip()[:80]
        old = c.execute("SELECT status,next FROM projects WHERE name=?", (nm,)).fetchone()
        st = (status or (old[0] if old else "")).strip()[:300]
        nx = (next_step or (old[1] if old else "")).strip()[:300]
        c.execute("INSERT OR REPLACE INTO projects VALUES(?,?,?,?,0)", (nm, st, nx, time.time()))
        c.commit()
    return nm


def project_done(name):
    mm, c = _db()
    with mm._lock:
        nm = _find(c, name)
        if not nm:
            return None
        c.execute("UPDATE projects SET done=1, updated=? WHERE name=?", (time.time(), nm))
        c.commit()
    return nm


# ---------------- parhna ----------------

def parse_day(s, today=None):
    today = today or date.today()
    s = (s or "kal").strip().lower()
    if s in ("aaj", "today", "aj"):
        return today
    if s in ("kal", "yesterday", "guzra kal"):
        return today - timedelta(days=1)
    if s in ("parson", "day before yesterday"):
        return today - timedelta(days=2)
    try:
        return date.fromisoformat(s[:10])
    except Exception:
        return today - timedelta(days=1)


def day_line(d):
    mm, c = _db()
    with mm._lock:
        r = c.execute("SELECT summary,open_loops,turns FROM days WHERE day=?", (d.isoformat(),)).fetchone()
    if not r or not r[0]:
        return None
    loops = json.loads(r[1] or "[]")
    return r[0] + (("\nAdhoore kaam: " + "; ".join(loops)) if loops else "")


def context_block(max_chars=1800):
    """Session ke shuru me prompt me jane wala hissa."""
    try:
        mm, c = _db()
        with mm._lock:
            days = c.execute("SELECT day,summary,open_loops FROM days WHERE summary<>'' "
                             "ORDER BY day DESC LIMIT 3").fetchall()
        out = []
        pr = projects()[:6]
        if pr:
            out.append("USER KE CHALU PROJECTS:")
            out += [f"- {p['name']}: {p['status']}" + (f" | agla qadam: {p['next']}" if p['next'] else "")
                    for p in pr]
        if days:
            out.append("PICHHLE DINO KA KHULASA (naya pehle; mauqa ho to adhoore kaam yaad dilao):")
            for d, s, lp in days:
                loops = json.loads(lp or "[]")
                out.append(f"- {d}: {' '.join(s.split())}" + (f" [adhoore: {'; '.join(loops[:3])}]" if loops else ""))
        return "\n".join(out)[:max_chars]
    except Exception:
        return ""
