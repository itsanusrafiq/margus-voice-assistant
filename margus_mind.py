"""MARGUS KA DIMAGH (2026-12-05) - insaani/agent memory + khud ki parakh.

Khayal open-source agent memory se (apne SQLite par, koi naya server nahi):
  * Mem0      - har nayi baat par faisla: ADD / UPDATE / DELETE / NONE
                (purani milti julti yaadon se mila kar - duplicate ya
                purani ghalat baat jama nahi hoti)
  * Generative Agents - yaad nikalte waqt score = matlab (similarity) +
                taazgi (recency) + ahmiyat (importance 1-10)
  * Letta/MemGPT - yaad ke darje: kachi baatein (turns) -> din ka khulasa
                (days) -> pakki yaad (facts) + KAAM KI YAAD (procedures,
                app ki samajh)
Matlab se dhoondna: Gemini embedding (gemini-embedding-001, 256-d) - lafz
alag hon tab bhi baat mil jati hai ('Shani' -> 'Zeeshan Ahmad').
Khud ki parakh (self_review): tool journal + logs se bug, nakami, dheemapan,
User ki shikayatein -> Gemini se tashkhees -> report (Claude Code ke liye).
Koi function raise nahi karta (sab try ke andar), taake voice loop na ruke.
"""
import json
import math
import os
import re
import threading
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

# 2026-12-09: embedding-001 free key par 429 -> har yaad 5-15s; embedding-2 = 0.7s
EMB_MODEL = "gemini-embedding-2"
OLD_EMB_MODELS = ("gemini-embedding-001",)
TXT_MODEL = "gemini-3.5-flash-lite"
DIM = 256
_SCHEMA = """
CREATE TABLE IF NOT EXISTS vecs(kind TEXT, ref TEXT, text TEXT, vec BLOB, ts REAL,
                                PRIMARY KEY(kind, ref));
CREATE TABLE IF NOT EXISTS procs(id INTEGER PRIMARY KEY, app TEXT, task TEXT, steps TEXT,
                                 source TEXT, ok INTEGER DEFAULT 0, ts REAL);
CREATE TABLE IF NOT EXISTS app_maps(app TEXT PRIMARY KEY, title TEXT, elements TEXT,
                                    purpose TEXT, seen INTEGER DEFAULT 0, ts REAL);
"""
_sync_lock = threading.Lock()


# ---------------- DB ----------------

def _mm():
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
    with mm._lock:
        c = mm._db()
        c.executescript(_SCHEMA)
        cols = {r[1] for r in c.execute("PRAGMA table_info(facts)")}
        if "importance" not in cols:
            c.execute("ALTER TABLE facts ADD COLUMN importance INTEGER DEFAULT 5")
        c.commit()
    return mm, c


# ---------------- Gemini ----------------

def _key(base):
    try:
        return __import__("margus_keys").read(base, "gemini") or (Path(base) / "gemini-key.txt").read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def _post(key, model, verb, body, timeout=40):
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:{verb}",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key}, method="POST")
    # 2026-12-08: Google ka waqti 429/500/503 (self-review "tashkhees nahi ho saki") - 2 dafa dobara
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 503) and attempt < 2:
                time.sleep(4 * (attempt + 1))
                continue
            raise


def embed(key, texts, task="RETRIEVAL_DOCUMENT"):
    """List of unit vectors (list[float]). 100 ek dafa me."""
    out = []
    for i in range(0, len(texts), 20):
        part = texts[i:i + 20]
        if i:
            time.sleep(3)                     # free quota: ~20 per 3s
        j = _post(key, EMB_MODEL, "batchEmbedContents", {"requests": [
            {"model": f"models/{EMB_MODEL}", "content": {"parts": [{"text": t[:2000]}]},
             "taskType": task, "outputDimensionality": DIM} for t in part]})
        for e in j.get("embeddings", []):
            v = e.get("values") or []
            n = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / n for x in v])
    return out


def llm_json(key, prompt, timeout=60):
    j = _post(key, TXT_MODEL, "generateContent", {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}},
        timeout=timeout)
    txt = "".join(p.get("text", "") for p in j["candidates"][0]["content"]["parts"])
    return json.loads(txt)


def _tsf(x):
    """ts kabhi float, kabhi '2026-11-01 05:06:01' text - dono ko seconds."""
    if x is None or x == "":
        return 0.0
    try:
        return float(x)
    except Exception:
        try:
            return datetime.fromisoformat(str(x)[:19]).timestamp()
        except Exception:
            return 0.0


def _pack(v):
    import array
    return array.array("f", v).tobytes()


def _unpack(b):
    import array
    a = array.array("f")
    a.frombytes(b)
    return a


# ---------------- vector store ----------------

def _sources(c):
    """(kind, ref, text, ts) - har cheez jo matlab se dhoondi ja sake."""
    rows = []
    for k, v, ts in c.execute("SELECT key, value, ts FROM facts WHERE COALESCE(status,'active')='active'"):
        rows.append(("fact", k, f"{k}: {v}", _tsf(ts)))
    try:
        for d, s, lp in c.execute("SELECT day, summary, open_loops FROM days WHERE summary<>''"):
            rows.append(("day", d, f"{d}: {s} {lp or ''}", datetime.fromisoformat(d).timestamp()))
    except Exception:
        pass
    for i, ts, s in c.execute("SELECT id, ts, summary FROM sessions"):
        rows.append(("sess", str(i), s, _tsf(ts)))
    for i, a, t, st in c.execute("SELECT id, app, task, steps FROM procs"):
        rows.append(("proc", str(i), f"{a} - {t}: {st}", 0))
    cut = time.time() - 60 * 86400
    for i, ts, sp, tx in c.execute(
            "SELECT id, ts, speaker, text FROM turns WHERE ts>? AND length(text)>30 ORDER BY id DESC LIMIT 3000",
            (cut,)):
        tx = " ".join((tx or "").split())
        if "<noise>" in tx:
            continue
        rows.append(("turn", str(i), ("User: " if sp == "user" else "Margus: ") + tx[:500], _tsf(ts)))
    return rows


def sync(base, max_new=600):
    """Jin cheezon ka vector nahi bana - bana do (badli hui fact ka dobara)."""
    key = _key(base)
    if not key or not _sync_lock.acquire(blocking=False):
        return 0
    try:
        mm, c = _db()
        with mm._lock:
            have = {(k, r): t for k, r, t in c.execute("SELECT kind, ref, text FROM vecs")}
            src = _sources(c)
            live = {(k, r) for k, r, _t, _ts in src}
            gone = [kr for kr in have if kr not in live]
            for k, r in gone:
                c.execute("DELETE FROM vecs WHERE kind=? AND ref=?", (k, r))
            c.commit()
        # pehle zaroori (facts, khulase, tareeqe), phir nayi baatein
        order = {"fact": 0, "proc": 1, "day": 2, "sess": 3, "turn": 4}
        todo = sorted([s for s in src if have.get((s[0], s[1])) != s[2]],
                      key=lambda s: (order.get(s[0], 9), -float(s[3] or 0)))[:max_new]
        done = 0
        for i in range(0, len(todo), 20):
            part = todo[i:i + 20]
            try:
                vs = embed(key, [t for _k, _r, t, _ts in part])
            except Exception as e:
                if "429" in str(e):
                    break                          # quota - agle chakkar me
                raise
            time.sleep(3)
            with mm._lock:
                for (k, r, t, ts), v in zip(part, vs):
                    c.execute("INSERT OR REPLACE INTO vecs VALUES(?,?,?,?,?)", (k, r, t, _pack(v), ts))
                c.commit()
            done += len(part)
        return done
    except Exception as e:
        print("MIND sync:", e)
        return 0
    finally:
        _sync_lock.release()


_QCACHE = {}
_MIG = {"state": None}        # None / "running" / "done"


def _emb_mark(base):
    return Path(base) / "shared" / "emb-model.txt"


def _migrate_vectors(base):
    """Purane model ke vectors naye model se dobara (ek dafa, peeche, free quota ke andar:
    20 yaadein har ~13s; 429 par 1 minute ruk kar wahi batch). Beech me ruk jaye to
    shared/emb-model.txt me 'migrating:<rowid>' se wahin se aage. Tab tak vector search band."""
    key = _key(base)
    mark = _emb_mark(base)
    last = 0
    try:
        cur = mark.read_text(encoding="utf-8").strip()
        if cur.startswith("migrating:"):
            last = int(cur.split(":", 1)[1] or 0)
    except Exception:
        pass
    try:
        mm, c = _db()
        with mm._lock:
            rows = c.execute("SELECT rowid, text FROM vecs WHERE rowid > ? ORDER BY rowid", (last,)).fetchall()
        i = 0
        while i < len(rows):
            part = rows[i:i + 20]
            vs = None
            for _try in range(6):
                try:
                    vs = embed(key, [t or "" for _r, t in part])
                    break
                except Exception:
                    time.sleep(60)
            if vs is None:
                _MIG["state"] = None
                return
            with mm._lock:
                for (rid, _t), v in zip(part, vs):
                    c.execute("UPDATE vecs SET vec=? WHERE rowid=?", (_pack(v), rid))
                c.commit()
            mark.parent.mkdir(parents=True, exist_ok=True)
            mark.write_text(f"migrating:{part[-1][0]}", encoding="utf-8")
            i += 20
            time.sleep(13)
        mark.write_text(EMB_MODEL, encoding="utf-8")
        _MIG["state"] = "done"
    except Exception:
        _MIG["state"] = None          # agli dafa phir koshish


def _vectors_ready(base):
    if _MIG["state"] == "done":
        return True
    try:
        cur = _emb_mark(base).read_text(encoding="utf-8").strip()
    except Exception:
        cur = ""
    if cur == EMB_MODEL:
        _MIG["state"] = "done"
        return True
    if _MIG["state"] != "running":
        _MIG["state"] = "running"
        import threading
        threading.Thread(target=_migrate_vectors, args=(base,), daemon=True, name="emb-migrate").start()
    return False


def search(base, query, kinds=None, k=8):
    """Matlab se milti yaadein: [(score, kind, ref, text, ts)]."""
    key = _key(base)
    if not key or not (query or "").strip():
        return []
    if not _vectors_ready(base):
        return []                     # naye model par muntaqil ho raha - abhi sirf lafzon wali yaad
    qk = query.strip().lower()[:300]
    qv = _QCACHE.get(qk)
    if qv is None:
        try:
            qv = embed(key, [query], task="RETRIEVAL_QUERY")[0]
        except Exception:
            return []
        if len(_QCACHE) > 300:
            _QCACHE.clear()
        _QCACHE[qk] = qv
    mm, c = _db()
    with mm._lock:
        q = "SELECT kind, ref, text, vec, ts FROM vecs"
        rows = c.execute(q + (" WHERE kind IN (%s)" % ",".join("?" * len(kinds)) if kinds else ""),
                         tuple(kinds or ())).fetchall()
        imp = {k: (i or 5) for k, i in c.execute("SELECT key, importance FROM facts")}
    try:
        import numpy as np
        if not rows:
            return []
        M = np.frombuffer(b"".join(r[3] for r in rows), dtype=np.float32).reshape(len(rows), -1)
        sims = M @ np.asarray(qv, dtype=np.float32)
    except Exception:
        sims = [sum(a * b for a, b in zip(_unpack(r[3]), qv)) for r in rows]
    now = time.time()
    out = []
    for (kind, ref, text, _v, ts), s in zip(rows, sims):
        s = float(s)
        if s < 0.5:
            continue
        tsv = _tsf(ts)
        age_d = max(0.0, (now - tsv) / 86400) if tsv else 30
        recency = 0.5 ** (age_d / 30)                     # 30 din me aadha
        importance = (imp.get(ref, 5) if kind == "fact" else (7 if kind in ("day", "proc") else 4)) / 10
        out.append((0.7 * s + 0.15 * recency + 0.15 * importance, kind, ref, text, ts))
    out.sort(reverse=True)
    return out[:k]


def deep_recall(base, query, k=7):
    """recall_memory ka dimagh: matlab + lafz dono. Natija bolne layaq text."""
    hits = search(base, query, k=k + 4)
    lines, seen_day = [], set()
    for sc, kind, ref, text, ts in hits:
        when = ""
        if _tsf(ts):
            when = datetime.fromtimestamp(_tsf(ts)).strftime("%d %b %Y")
        if kind == "turn":
            d = when
            if d in seen_day:
                continue
            seen_day.add(d)
        label = {"fact": "pakki yaad", "day": "din ka khulasa", "sess": "baithak", "proc": "kaam ka tareeqa",
                 "turn": "purani baat"}[kind]
        lines.append(f"[{label}{(' ' + when) if when and kind != 'fact' else ''}] {text[:300]}")
        if len(lines) >= k:
            break
    return lines


# ---------------- Mem0-style faisla ----------------

_DECIDE = """You manage the long-term memory of Margus, User's personal assistant (Pakistan).
For each NEW candidate memory, compare with the EXISTING memories shown (the same person/thing may
have a different key or spelling - e.g. 'Shani' = 'Zeeshan Ahmad') and decide:
 ADD    - genuinely new lasting info
 UPDATE - same subject as an existing memory but the info changed/expanded (give that existing key
          and the full merged new value)
 DELETE - an existing memory is now false because of the new info (give its key)
 NONE   - already known / not worth keeping / not about User's life
Also give importance 1-10 (10 = core identity, family, business deals; 5 = useful preference;
1 = trivia). Keys style: person:<name>, user:<topic>, kaam:<topic>. Values in Roman Urdu, short.
Return JSON: {{"ops":[{{"op":"ADD|UPDATE|DELETE|NONE","key":"...","value":"...","importance":5,
"why":"short"}}]}} - one op per candidate, same order.

{items}"""


def consolidate(base, candidates, evidence=""):
    """candidates: [{"key","value"}]. Wapas: [op strings]. User ki khud
    kahi (trust 1) baat ko andaza kabhi delete nahi karta."""
    key = _key(base)
    cands = [c for c in candidates if isinstance(c, dict) and c.get("value")][:8]
    if not key or not cands:
        return []
    mm, c = _db()
    with mm._lock:
        allf = c.execute("SELECT key, value FROM facts WHERE COALESCE(status,'active')='active'").fetchall()
    blocks = []
    if len(allf) <= 150:
        # yaadein abhi kam hain - model SAB dekhe (vector na bane hon tab bhi sahi faisla)
        blocks.append("ALL EXISTING MEMORIES:\n" + "\n".join(f"   {k}: {v[:200]}" for k, v in allf))
        for i, cd in enumerate(cands):
            blocks.append(f"CANDIDATE {i + 1}: {cd.get('key', '')}: {cd['value']}")
    else:
        for i, cd in enumerate(cands):
            sim = search(base, f"{cd.get('key', '')}: {cd['value']}", kinds=["fact"], k=4)
            ex = "\n".join(f"   existing {r}: {t[len(r) + 2:][:200]}" for _s, _k, r, t, _ts in sim) or "   (none)"
            blocks.append(f"CANDIDATE {i + 1}: {cd.get('key', '')}: {cd['value']}\n{ex}")
    try:
        ops = llm_json(key, _DECIDE.format(items="\n\n".join(blocks))).get("ops", [])
    except Exception as e:
        return [f"faisla nahi ho saka: {type(e).__name__}"]
    done = []
    with mm._lock:
        trust = {k: t for k, t in c.execute("SELECT key, trust FROM facts")}
    for op in ops:
        if not isinstance(op, dict):
            continue
        kind = str(op.get("op", "")).upper()
        k = str(op.get("key") or "").strip().lower()[:80]
        v = str(op.get("value") or "").strip()
        imp = int(op.get("importance") or 5) if str(op.get("importance") or "5").isdigit() else 5
        if not k or kind == "NONE":
            continue
        if mm.is_tombstoned(k):
            continue
        if kind == "DELETE":
            if trust.get(k, 2) == 1:
                continue                                    # User ki baat - andaza nahi mitata
            with mm._lock:
                c.execute("UPDATE facts SET status='superseded', valid_to=? WHERE key=?", (time.time(), k))
                c.commit()
            done.append(f"hataya {k}")
        elif kind in ("ADD", "UPDATE") and v:
            if kind == "UPDATE" and trust.get(k) == 1:
                # User ki apni baat - purani value saboot me rakh kar naya haal
                with mm._lock:
                    old = c.execute("SELECT value FROM facts WHERE key=?", (k,)).fetchone()
                ev = f"{evidence}; pehle: {old[0][:150]}" if old else evidence
                mm.remember(k, v, category="reflection", trust=1, evidence=ev, source="reflection-update")
            else:
                mm.remember(k, v, category="reflection", trust=2, evidence=evidence, source="reflection")
            with mm._lock:
                c.execute("UPDATE facts SET importance=? WHERE key=?", (max(1, min(10, imp)), k))
                c.commit()
            done.append(f"{'naya' if kind == 'ADD' else 'badla'} {k}")
    return done


# ---------------- kaam ki yaad (procedures + apps) ----------------

def _app_name(title):
    t = (title or "").strip()
    for sep in (" - ", " \u2014 ", " | "):
        if sep in t:
            t = t.split(sep)[-1]
    return t.strip().lower()[:60] or "unknown"


def note_app(title, items):
    """screen_elements chalne par: is app/site me kaun se buttons/box hain."""
    try:
        mm, c = _db()
        app = _app_name(title)
        names = [f"{it.get('type')}:{it.get('name')}" for it in items if it.get("name")][:60]
        with mm._lock:
            row = c.execute("SELECT elements, seen FROM app_maps WHERE app=?", (app,)).fetchone()
            old = json.loads(row[0]) if row else []
            merged = list(dict.fromkeys(names + old))[:120]
            c.execute("INSERT OR REPLACE INTO app_maps(app,title,elements,purpose,seen,ts) VALUES(?,?,?,"
                      "COALESCE((SELECT purpose FROM app_maps WHERE app=?),''),?,?)",
                      (app, title[:120], json.dumps(merged, ensure_ascii=False), app,
                       (row[1] if row else 0) + 1, time.time()))
            c.commit()
    except Exception as e:
        print("MIND note_app:", e)


def learn(app, task, steps, source="margus"):
    mm, c = _db()
    app = (app or "").strip().lower()[:60]
    task = (task or "").strip()[:160]
    steps = (steps or "").strip()[:1500]
    if not (app and task and steps):
        return "app, task aur steps teeno chahiye."
    with mm._lock:
        row = c.execute("SELECT id FROM procs WHERE app=? AND lower(task)=lower(?)", (app, task)).fetchone()
        if row:
            c.execute("UPDATE procs SET steps=?, source=?, ts=? WHERE id=?", (steps, source, time.time(), row[0]))
        else:
            c.execute("INSERT INTO procs(app,task,steps,source,ts) VALUES(?,?,?,?,?)",
                      (app, task, steps, source, time.time()))
        c.commit()
    return f"Yaad kar liya: {app} me '{task}' kaise karte hain."


def seed(base):
    """App/website ki buniyadi samajh (pehli dafa) - mind_seed.json se."""
    p = Path(base) / "mind_seed.json"
    if not p.exists():
        return 0
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return 0
    mm, c = _db()
    n = 0
    with mm._lock:
        for a in data.get("apps", []):
            app = a["app"].lower()
            c.execute("INSERT INTO app_maps(app,title,elements,purpose,seen,ts) VALUES(?,?,?,?,0,?) "
                      "ON CONFLICT(app) DO UPDATE SET purpose=excluded.purpose",
                      (app, a.get("title", ""), "[]", a.get("purpose", ""), time.time()))
            for t in a.get("how", []):
                if not c.execute("SELECT 1 FROM procs WHERE app=? AND lower(task)=lower(?)",
                                 (app, t["task"])).fetchone():
                    c.execute("INSERT INTO procs(app,task,steps,source,ts) VALUES(?,?,?,?,?)",
                              (app, t["task"], t["steps"], "seed", time.time()))
                    n += 1
        c.commit()
    return n


def app_know(base, app, task=""):
    mm, c = _db()
    a = (app or "").strip().lower()
    with mm._lock:
        maps = c.execute("SELECT app, title, elements, purpose FROM app_maps WHERE app LIKE ? OR title LIKE ?",
                         (f"%{a}%", f"%{a}%")).fetchall()
        procs = c.execute("SELECT app, task, steps, source FROM procs WHERE app LIKE ?", (f"%{a}%",)).fetchall()
    if task and procs:
        tl = set(re.findall(r"\w{3,}", task.lower()))
        procs.sort(key=lambda p: -len(tl & set(re.findall(r"\w{3,}", (p[1] + ' ' + p[2]).lower()))))
    if not maps and not procs:
        hits = search(base, f"{app} {task}", kinds=["proc"], k=3)
        if hits:
            return "Is naam se app nahi mili, lekin milte julte tareeqe: " + " | ".join(h[3][:300] for h in hits)
        return ""
    out = []
    for ap, title, els, purpose in maps[:2]:
        if purpose:
            out.append(f"{ap}: {purpose}")
        e = json.loads(els or "[]")
        if e:
            out.append(f"{ap} me pehle dekhe hue hisse: " + ", ".join(x.split(':', 1)[-1] for x in e[:30]))
    for ap, t, st, src in procs[:5]:
        out.append(f"TAREEQA ({ap}) '{t}': {st}")
    return "\n".join(out)


# ---------------- tool journal (kaam ka record) ----------------

def journal(base, name, args, result, secs):
    try:
        tag = "ok"
        r = result if isinstance(result, str) else str(result)
        if r.startswith("[[FAIL"):
            tag = "fail:" + r[7:r.find("]]")] if "]]" in r else "fail"
        elif r.startswith("[[VERIFIED"):
            tag = "verified"
        a = {k: (str(v)[:80]) for k, v in (args or {}).items() if k not in ("text", "body", "message", "code")}
        line = json.dumps({"t": time.time(), "tool": name, "args": a, "tag": tag, "s": round(secs, 2),
                           "res": r[:160]}, ensure_ascii=False)
        p = Path(base) / "shared" / "tool-journal.jsonl"
        with open(p, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        if p.stat().st_size > 6_000_000:                      # purana aadha phenk do
            ls = p.read_text(encoding="utf-8").splitlines()
            p.write_text("\n".join(ls[len(ls) // 2:]) + "\n", encoding="utf-8")
    except Exception:
        pass


def _journal_rows(base, since):
    p = Path(base) / "shared" / "tool-journal.jsonl"
    out = []
    try:
        for l in p.read_text(encoding="utf-8").splitlines():
            try:
                j = json.loads(l)
                if j.get("t", 0) >= since:
                    out.append(j)
            except Exception:
                pass
    except Exception:
        pass
    return out


def day_procedures(base, d):
    """Din ke kamyab tool silsile -> reflection ke liye chhota text."""
    t0 = datetime(d.year, d.month, d.day).timestamp()
    rows = [r for r in _journal_rows(base, t0) if r["t"] < t0 + 86400]
    seq = [f"{datetime.fromtimestamp(r['t']).strftime('%H:%M')} {r['tool']}({json.dumps(r['args'], ensure_ascii=False)[:90]}) -> {r['tag']}"
           for r in rows]
    return "\n".join(seq[-150:])


# ---------------- KHUD KI PARAKH ----------------

_COMPLAIN = ("nahi hua", "nahi ho raha", "ghalat", "galat", "kyun nahi", "phir se", "dobara", "kaam nahi",
             "bakwas", "late", "slow", "nahi khula", "nahi chal", "jhoot", "\u0928\u0939\u0940\u0902 \u0939\u0941\u0906",
             "\u0917\u0932\u0924", "\u0928\u0939\u0940\u0902 \u0939\u094b \u0930\u0939\u093e")


def _latency(log_lines):
    last_user, tool, gaps = None, False, []
    for l in log_lines:
        t = re.match(r"\[\s*([\d.]+)s\]", l)
        if not t:
            continue
        ts = float(t.group(1))
        if "USER (sunna)" in l:
            last_user, tool = ts, False
        elif "TOOLCALL" in l:
            tool = True
        elif "MODEL AWAAZ SHURU" in l and last_user is not None:
            g = ts - last_user
            if 0 < g < 30 and not tool:
                gaps.append(g)
            last_user = None
    gaps.sort()
    if not gaps:
        return None
    return {"n": len(gaps), "median": round(gaps[len(gaps) // 2], 2), "p80": round(gaps[int(len(gaps) * .8)], 2)}


def self_review(base, days=3, dev_dir=r"C:\Margus"):
    """Margus apne aap ko jaanche: kya toota, kya dheema, User kahan naraz hua.
    Report shared/self-review-<date>.md (+ C:\\Margus\\margus-bug-report.md)."""
    base = Path(base)
    since = time.time() - days * 86400
    rows = _journal_rows(base, since)
    stats = {}
    for r in rows:
        s = stats.setdefault(r["tool"], {"n": 0, "fail": 0, "slow": 0, "secs": 0.0, "fails": []})
        s["n"] += 1
        s["secs"] += r.get("s", 0)
        if r["tag"].startswith("fail"):
            s["fail"] += 1
            if len(s["fails"]) < 3:
                s["fails"].append(r.get("res", "")[:140])
        if r.get("s", 0) > 15:
            s["slow"] += 1
    bad_tools = sorted([(k, v) for k, v in stats.items() if v["fail"] >= 2 or v["slow"] >= 2],
                       key=lambda kv: -(kv[1]["fail"] * 3 + kv[1]["slow"]))[:12]
    # live log: disconnects, ghaltiyan, latency
    log_p = base / "shared" / "live-mode-log.txt"
    try:
        ll = log_p.read_text(encoding="utf-8", errors="replace").splitlines()[-25000:]
    except Exception:
        ll = []
    closes = {}
    errs = {}
    for l in ll:
        m = re.search(r"CLOSE code=(\d+) reason=([^|]+)", l)
        if m:
            k = f"{m.group(1)} {m.group(2).strip()[:60]}"
            closes[k] = closes.get(k, 0) + 1
        if ("GHALTI" in l or "masla" in l.lower()) and "(bola)" not in l and "(sunna)" not in l                 and "(roka)" not in l:
            k = re.sub(r"^\[\s*[\d.]+s\]\s*", "", l)[:110]
            k = re.sub(r"\d+", "#", k)
            errs[k] = errs.get(k, 0) + 1
    lat = _latency(ll)
    # console tracebacks
    tbs = {}
    try:
        cl = (base / "shared" / "console.log").read_text(encoding="utf-8", errors="replace").splitlines()[-6000:]
        for i, l in enumerate(cl):
            if l.startswith("Traceback"):
                j = i + 1
                where = ""
                while j < len(cl) and (cl[j].startswith("  ") or cl[j].startswith("    ")):
                    if "File" in cl[j]:
                        where = cl[j].strip()[:110]
                    j += 1
                last = cl[j] if j < len(cl) else ""
                k = f"{last[:120]} @ {where}"
                tbs[k] = tbs.get(k, 0) + 1
    except Exception:
        pass
    # User ki shikayatein
    complaints = []
    try:
        mm, c = _db()
        with mm._lock:
            for ts, tx in c.execute("SELECT ts, text FROM turns WHERE speaker='user' AND ts>? ORDER BY ts",
                                    (since,)):
                low = (tx or "").lower()
                if any(w in low for w in _COMPLAIN):
                    complaints.append(f"{datetime.fromtimestamp(ts).strftime('%d %b %H:%M')}: {' '.join(tx.split())[:160]}")
    except Exception:
        pass
    facts = {
        "tools": [{"tool": k, "calls": v["n"], "fail": v["fail"], "slow>15s": v["slow"],
                   "avg_s": round(v["secs"] / max(1, v["n"]), 1), "examples": v["fails"]} for k, v in bad_tools],
        "disconnects": sorted(closes.items(), key=lambda kv: -kv[1])[:6],
        "log_errors": sorted(errs.items(), key=lambda kv: -kv[1])[:10],
        "tracebacks": sorted(tbs.items(), key=lambda kv: -kv[1])[:8],
        "latency_reply_s": lat,
        "complaints": complaints[-15:],
    }
    diag = None
    key = _key(base)
    if key:
        try:
            diag = llm_json(key, (
                "You are Margus (a Windows voice assistant built in Python: assistant_app.py tools, "
                "live_mode.py Gemini Live voice session, ui_host.py window). Below is your own health data "
                f"from the last {days} days. Diagnose YOUR bugs like a senior engineer: group symptoms into "
                "distinct problems, likely root cause, which file/area, severity (high/medium/low) and a "
                "concrete fix suggestion. Use Roman Urdu for text. Return JSON {\"summary\":\"2-3 lines\","
                "\"problems\":[{\"title\":\"\",\"severity\":\"\",\"evidence\":\"\",\"cause\":\"\","
                "\"area\":\"\",\"fix\":\"\"}]}\n\nDATA:\n" + json.dumps(facts, ensure_ascii=False)[:30000]))
        except Exception as e:
            diag = {"summary": f"Gemini tashkhees nahi ho saki ({type(e).__name__}).", "problems": []}
    stamp = date.today().isoformat()
    md = [f"# Margus ki apni parakh - {stamp}", "",
          f"Pichhle {days} din ka data: {len(rows)} tool calls.", ""]
    if diag:
        md += ["## Khulasa", diag.get("summary", ""), "", "## Masle (Margus ki apni tashkhees)"]
        for i, p in enumerate(diag.get("problems", []), 1):
            md += [f"### {i}. {p.get('title', '')} [{p.get('severity', '')}]",
                   f"- Saboot: {p.get('evidence', '')}", f"- Wajah: {p.get('cause', '')}",
                   f"- Jagah: {p.get('area', '')}", f"- Hal: {p.get('fix', '')}", ""]
    md += ["## Kacha data", "```json", json.dumps(facts, ensure_ascii=False, indent=1)[:20000], "```"]
    text = "\n".join(md)
    out = base / "shared" / f"self-review-{stamp}.md"
    try:
        out.write_text(text, encoding="utf-8")
    except Exception:
        pass
    dev = ""
    try:
        if Path(dev_dir).exists():
            (Path(dev_dir) / "margus-bug-report.md").write_text(text, encoding="utf-8")
            dev = str(Path(dev_dir) / "margus-bug-report.md")
    except Exception:
        pass
    n = len((diag or {}).get("problems", []))
    head = (diag or {}).get("summary", "") or f"{len(bad_tools)} tools me masla, {len(tbs)} crash."
    top = "; ".join(f"{p.get('title')} ({p.get('severity')})" for p in (diag or {}).get("problems", [])[:4])
    return {"summary": head, "count": n, "top": top, "file": dev or str(out)}
