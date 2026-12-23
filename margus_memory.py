"""MARGUS MEMORY - SQLite facts + session summaries + FTS search.

Design: browser Claude ke C5 mashware par (2026-10-27), apne system
ke hisaab se dhal kar. Stdlib only. DB app folder me rehti hai
(margus-memory.db) - per-user data, product-ready.

Tools (live_mode se jure ge):
  remember(key, value, category) - lasting fact mehfooz karo
  recall(query)                  - purani baat search karke lao
  forget(key)                    - fact mita do
  end_session(summary)           - baithak ka khulasa mehfooz karo
Context: build_context() session start par system prompt me jata hai
(_prev_context ki jagah is ka curated version).

V2 (2026-10-31, Marhala 1 - apni seekh, apna code):
  turns table      - har baat pehle kachi turn me save hoti hai
  digest           - end_session par turns 'digested' mark hote
                     hain; 'yaad rakho' wale turns flag hote hain
                     (auto-fact NAHI banta - faisla dimagh ka hai)
  trust + evidence - har fact ke sath trust tier (1=owner ne khud
                     kaha, 2=andaza, 3=bahar ki baat) aur saboot
                     (asal jumla) mehfooz rehta hai
  tombstones       - mitayi fact ka nishan rehta hai taake wo
                     khamoshi se dobara na bane
  fold/skel recall - Roman Urdu ki ghalat spelling par bhi asal
                     yaad mil jati hai (fold=diacritics saaf,
                     skel=consonant skeleton)
Purani saari APIs aur rawaiya (self-heal, recall tartib,
build_context format) bilkul waisa hi hai - v2 sirf jorta hai.
"""
import hashlib
import json
import os
import re
import sqlite3
import threading
import time
import unicodedata
import urllib.request
from pathlib import Path

try:
    _BASE = Path(__file__).resolve().parent
except Exception:
    _BASE = Path.cwd()
# FIX 2026-12-05: frozen app me asal yaad HAMESHA _internal wali DB me
# (live session wahi likhta hai). App folder wali margus_memory.py file
# se load hone par pehle root ki purani khaali DB khul jati thi - do
# alag yaadein ban jati thin.
try:
    import sys as _sys
    if getattr(_sys, "frozen", False) and getattr(_sys, "_MEIPASS", None):
        _BASE = Path(_sys._MEIPASS)
except Exception:
    pass
DB_PATH = os.environ.get(
    "MARGUS_MEMORY_DB", os.environ.get(
        "MARVO_MEMORY_DB", str(_BASE / "margus-memory.db")))
# Migration (rename build): purani marvo-memory.db ho to naye naam
# par copy kar lo - yaadein zaya na hon.
try:
    if not os.path.exists(DB_PATH):
        _old_db = _BASE / "marvo-memory.db"
        if _old_db.exists():
            import shutil as _shutil
            _shutil.copy2(_old_db, DB_PATH)
except Exception:
    pass

_lock = threading.Lock()
_conn = None
_fts = True


# ---------------- COGNEE (gehri yaad) ----------------
# Margus ki dusri, graph wali yaad ek alag local service
# (127.0.0.1:8793) me rehti hai. SQLite hamesha asal source
# hai - service band ho to rawaiya bilkul purana rehta hai.
# Band karna ho to db ke sath 'cognee-off.txt' bana do.
_COGNEE = "http://127.0.0.1:8793"


def _cognee_off():
    try:
        return (Path(DB_PATH).parent / "cognee-off.txt").exists()
    except Exception:
        return False


def _cognee_post(path, payload, timeout):
    try:
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            _COGNEE + path, data=body,
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return None


def _cognee_push(key, value):
    if _cognee_off():
        return

    def _run():
        _cognee_post("/remember",
                     {"text": f"{key}: {value}",
                      "dataset": "margus_memory"}, 300)
    try:
        threading.Thread(target=_run, daemon=True).start()
    except Exception:
        pass


def _cognee_recall(query):
    if _cognee_off():
        return []
    r = _cognee_post("/recall", {"query": query}, 20)
    if not r or not r.get("ok"):
        return []
    out = []
    for t in r.get("results") or []:
        t = (t or "").strip()[:400]
        if t:
            out.append(t)
    return out


def _db():
    global _conn, _fts
    if _conn is None:
        os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
        _conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        # Wave 4: dusra process ek sath likhe to "database
        # is locked" tool call me na phate - intezar karo.
        _conn.execute("PRAGMA busy_timeout=3000")
        _conn.executescript("""
            CREATE TABLE IF NOT EXISTS facts(
              id INTEGER PRIMARY KEY, key TEXT UNIQUE, value TEXT,
              category TEXT, ts REAL, uses INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS sessions(
              id INTEGER PRIMARY KEY, ts REAL, character TEXT,
              summary TEXT);
            CREATE TABLE IF NOT EXISTS turns(
              id INTEGER PRIMARY KEY, ts REAL, session_no INTEGER,
              speaker TEXT, character TEXT, text TEXT,
              digested INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS tombstones(
              id INTEGER PRIMARY KEY, key TEXT UNIQUE,
              key_hash TEXT, ts REAL);
        """)
        _v2_migrate(_conn)
        try:
            _conn.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS facts_fts "
                "USING fts5(key, value, content='facts', "
                "content_rowid='id')")
        except sqlite3.OperationalError:
            _fts = False
        _self_heal(_conn)
        _conn.commit()
    return _conn


def _v2_migrate(c):
    """facts table me v2 columns joro (idempotent).

    Purani DB (11 seeded facts wali) bilkul mehfooz rehti hai -
    sirf naye columns bante hain, purani rows ko trust=1 aur
    source='legacy' milta hai (wo facts owner ke diye hue thay).
    """
    try:
        cols = {r[1] for r in c.execute("PRAGMA table_info(facts)")}
        add = [
            ("trust", "INTEGER DEFAULT 1"),
            ("evidence", "TEXT DEFAULT ''"),
            ("source", "TEXT DEFAULT ''"),
            ("status", "TEXT DEFAULT 'active'"),
            ("superseded_by", "INTEGER"),
            ("valid_from", "REAL"),
            ("valid_to", "REAL"),
        ]
        for name, decl in add:
            if name not in cols:
                c.execute(
                    f"ALTER TABLE facts ADD COLUMN {name} {decl}")
        c.execute(
            "UPDATE facts SET source='legacy' "
            "WHERE source IS NULL OR source=''")
        c.execute(
            "UPDATE facts SET valid_from=ts "
            "WHERE valid_from IS NULL AND ts IS NOT NULL")
    except Exception:
        pass


def _fts_rebuild(c):
    if _fts:
        try:
            c.execute("INSERT INTO facts_fts(facts_fts) "
                      "VALUES('rebuild')")
        except sqlite3.OperationalError:
            pass


def _self_heal(c):
    """Khali live DB ko bundled snapshot se bharo.

    Sabak 2026-10-29 (Build B): installer ne live DB khali
    wali se badal di thi - 11 seeded facts sirf _internal
    snapshot me bache thay, live DB 0 facts par tha. Save /
    recall machinery bilkul theek thi (live test se sabit),
    phir bhi Margus ko 'kuch yaad nahi' ata tha kyunke
    parhne ko kuch tha hi nahi. Ye sirf tab chalta hai jab
    live DB me 0 facts hon - maujooda yaadein kabhi
    overwrite nahi hoti, aur donor file ko sirf parha
    jata hai (mode=ro), badla nahi jata."""
    try:
        n = c.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
        if n:
            return
        donors = [_BASE / "_internal" / "margus-memory.db",
                  _BASE / "marvo-memory.db"]
        for donor in donors:
            try:
                if not donor.exists():
                    continue
                if os.path.abspath(str(donor)) == os.path.abspath(DB_PATH):
                    continue
                d = sqlite3.connect(
                    "file:" + donor.as_posix() + "?mode=ro", uri=True)
                rows = d.execute(
                    "SELECT key,value,category,ts,uses "
                    "FROM facts").fetchall()
                try:
                    sess = d.execute(
                        "SELECT ts,character,summary "
                        "FROM sessions").fetchall()
                except sqlite3.OperationalError:
                    sess = []
                d.close()
            except Exception:
                continue
            if not rows:
                continue
            c.executemany(
                "INSERT OR IGNORE INTO facts"
                "(key,value,category,ts,uses) VALUES(?,?,?,?,?)", rows)
            if sess and not c.execute(
                    "SELECT COUNT(*) FROM sessions").fetchone()[0]:
                c.executemany(
                    "INSERT INTO sessions(ts,character,summary) "
                    "VALUES(?,?,?)", sess)
            break
    except Exception:
        pass


def remember(key, value, category="general", trust=1,
             evidence="", source=""):
    key = (key or "").strip().lower()[:80]
    value = _raaz((value or "").strip()[:400])
    if not key or not value:
        return "Fact khaali tha - yaad nahi rakha."
    try:
        trust = int(trust)
    except Exception:
        trust = 1
    if trust not in (1, 2, 3):
        trust = 1
    evidence = _raaz((evidence or "").strip()[:300])
    source = (source or "").strip()[:40]
    now = time.time()
    with _lock:
        c = _db()
        c.execute(
            "INSERT INTO facts(key,value,category,ts,trust,"
            "evidence,source,status,valid_from) "
            "VALUES(?,?,?,?,?,?,?,'active',?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, "
            "category=excluded.category, ts=excluded.ts, "
            "trust=excluded.trust, "
            "evidence=CASE WHEN excluded.evidence='' "
            "THEN facts.evidence ELSE excluded.evidence END, "
            "source=CASE WHEN excluded.source='' "
            "THEN facts.source ELSE excluded.source END, "
            "status='active', valid_to=NULL",
            (key, value, category, now, trust, evidence, source,
             now))
        # Saaf hukm par dobara yaad karna tombstone ko hara
        # deta hai - owner ki marzi sab se upar hai.
        c.execute("DELETE FROM tombstones WHERE key=?", (key,))
        c.commit()
    _cognee_push(key, value)
    return f"Yaad rakh liya: {key}."


def forget(key):
    key = (key or "").strip().lower()
    with _lock:
        c = _db()
        n = c.execute("DELETE FROM facts WHERE key=?",
                      (key,)).rowcount
        if n:
            # Tombstone: mitayi fact ka nishan - digest ya koi
            # purana turn use khamoshi se wapas na le aye.
            c.execute(
                "INSERT INTO tombstones(key,key_hash,ts) "
                "VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET "
                "ts=excluded.ts",
                (key, hashlib.sha1(
                    key.encode("utf-8")).hexdigest(),
                 time.time()))
        c.commit()
    return "Bhool gaya." if n else "Aisi koi yaad nahi mili."


def is_tombstoned(key):
    key = (key or "").strip().lower()
    with _lock:
        c = _db()
        return c.execute(
            "SELECT 1 FROM tombstones WHERE key=?",
            (key,)).fetchone() is not None


def _raaz(text):
    """2026-12-10 Margus raaz-chowkidar: disk par likhne se pehle password/OTP/PIN/card/CNIC chhupao."""
    try:
        import margus_secrets
        return margus_secrets.clean(text)
    except Exception:
        return text


def log_turn(speaker, text, character="", session_no=0):
    """Har boli/suni baat kachi turn me save karo.

    Facts seedha nahi bante - pehle turn, phir digest. Ye
    Is nizam ki reedh hai: asal baat mehfooz ho to
    saboot aur parakh dono mumkin rehte hain."""
    text = _raaz((text or "").strip()[:1000])
    if not text:
        return ""
    with _lock:
        c = _db()
        c.execute(
            "INSERT INTO turns(ts,session_no,speaker,character,"
            "text,digested) VALUES(?,?,?,?,?,0)",
            (time.time(), int(session_no or 0),
             (speaker or "")[:20], (character or "")[:20], text))
        c.commit()
    return "Turn mehfooz."


_DIGEST_FLAGS = ("yaad rakho", "yaad rakhna", "remember this",
                 "note kar lo", "note karlo")


def _digest_locked(c):
    """Pending turns ko digest karo (lock pehle se held hai).

    Digest ka kaam: turns ko 'parha hua' mark karna aur un
    turns ko alag flag karna jin me owner ne saaf 'yaad
    rakho' kaha ho (digested=2). Fact banana dimagh (model)
    ka kaam hai - yahan koi auto-fact NAHI banta, taake
    ghalat yaad khud na ghus jaye."""
    rows = c.execute(
        "SELECT id,text FROM turns WHERE digested=0").fetchall()
    flagged = 0
    for tid, text in rows:
        low = (text or "").lower()
        if any(f in low for f in _DIGEST_FLAGS):
            c.execute(
                "UPDATE turns SET digested=2 WHERE id=?", (tid,))
            flagged += 1
        else:
            c.execute(
                "UPDATE turns SET digested=1 WHERE id=?", (tid,))
    c.commit()
    return {"digested": len(rows), "flagged": flagged}


def digest_pending():
    with _lock:
        return _digest_locked(_db())


def recent_turns(limit=20):
    with _lock:
        c = _db()
        rows = c.execute(
            "SELECT ts,speaker,character,text,digested FROM "
            "turns ORDER BY id DESC LIMIT ?",
            (int(limit),)).fetchall()
    return [
        {"ts": ts, "speaker": sp, "character": ch, "text": tx,
         "digested": dg}
        for ts, sp, ch, tx, dg in rows]


_STOP = {
    "ka", "ki", "ke", "hai", "hain", "kya", "ye", "yeh", "wo",
    "woh", "me", "mein", "se", "ko", "kaun", "kab", "kyun",
    "mera", "meri", "mere", "tum", "tumhe", "aap", "ne", "par",
    "bhi", "tha", "thi", "ho", "hoga", "wala", "wali", "wale",
    "bare", "batao", "bata", "diya", "the", "a", "an", "is",
    "of", "to", "in", "on", "what", "who", "when", "do",
    "does", "did",
}


def _fold(s):
    """Diacritics saaf + chhota - 'café' aur 'cafe' ek ho jayein."""
    s = unicodedata.normalize("NFKD", (s or "").lower())
    return "".join(ch for ch in s if not unicodedata.combining(ch))


def _skel(s):
    """Consonant skeleton - Roman Urdu ki ghalat spelling ka ilaaj.

    'biryani' aur 'bryani' dono ka skeleton 'bryn' banta hai;
    vowels aur dohre haroof hata kar lafz ki haddi reh jati hai."""
    s = re.sub(r"[^a-z0-9 ]", " ", _fold(s))
    out = []
    for w in s.split():
        w = re.sub(r"[aeiou]", "", w)
        w = re.sub(r"(.)\1+", r"\1", w)
        if len(w) >= 2:
            out.append(w)
    return out


def _qwords(q):
    """Sawal ke ahem alfaaz - aam lafz (ka, hai, kya...) hata
    kar, warna har fact match ho jata hai aur asal yaad dab
    jati hai (parakh 2026-10-28: 'ahmed ka kaam kya hai' par
    ghalat fact sab se pehle aya tha)."""
    out = []
    for w in (q or "").replace('"', " ").replace("'", " ").split():
        w = w.strip(".,?!:;()").lower()
        if len(w) >= 3 and w not in _STOP and w not in out:
            out.append(w)
    return out


def recall(query, limit=6):
    q = (query or "").strip()
    words = _qwords(q)
    _asked = list(words)
    try:                                   # 2026-12-10 lughat: tankhwa poochho to salary bhi mile
        import margus_yaad
        words = margus_yaad.expand(words)
    except Exception:
        margus_yaad = None
    rows = []
    seen = set()

    def _add(found):
        for r in found:
            if r[0] not in seen and len(rows) < limit:
                seen.add(r[0])
                rows.append(r)

    with _lock:
        c = _db()
        if words:
            # 1) Key match sab se pehle - 'person:ahmed' jaisi
            # keys naam se hi mil jati hain.
            cond = " OR ".join("key LIKE ?" for _ in words)
            params = [f"%{w}%" for w in words]
            _add(c.execute(
                f"SELECT id, key, value FROM facts WHERE {cond} "
                "LIMIT ?", (*params, limit)).fetchall())
        if len(rows) < limit and _fts and words:
            # 2) FTS full-text search (ahem alfaaz par).
            try:
                # Wave 4: har lafz QUOTED - "near/and/not"
                # jaisay alfaaz FTS operator na banein,
                # hyphen wala lafz syntax error na de.
                fq = " OR ".join(
                    '"' + w.replace('"', " ") + '"'
                    for w in words)
                _add(c.execute(
                    "SELECT f.id, f.key, f.value FROM facts_fts "
                    "JOIN facts f ON f.id=facts_fts.rowid "
                    "WHERE facts_fts MATCH ? LIMIT ?",
                    (fq, limit)).fetchall())
            except sqlite3.OperationalError:
                pass
        if len(rows) < limit and words:
            # 3) Lafz-ba-lafz LIKE - FTS miss ho jaye to bhi.
            cond = " OR ".join(
                "key LIKE ? OR value LIKE ?" for _ in words)
            params = []
            for w in words:
                params += [f"%{w}%", f"%{w}%"]
            _add(c.execute(
                f"SELECT id, key, value FROM facts WHERE {cond} "
                "LIMIT ?", (*params, limit)).fetchall())
        if len(rows) < limit and words:
            # 4) Fold/skel scan - ghalat spelling wale sawal par
            # bhi asal yaad: query ke lafzon ke skeleton facts ke
            # lafzon ke skeletons se milao. DB chhota hai, ye
            # scan sasta hai (cap 500 facts).
            try:
                qskels = set()
                for w in words:
                    qskels.update(_skel(w))
                if qskels:
                    cand = c.execute(
                        "SELECT id, key, value FROM facts "
                        "LIMIT 500").fetchall()
                    scored = []
                    for rid, k, v in cand:
                        if rid in seen:
                            continue
                        fskels = set(_skel(k)) | set(_skel(v))
                        hit = len(qskels & fskels)
                        if hit:
                            scored.append((-hit, rid, k, v))
                    scored.sort()
                    _add([(rid, k, v)
                          for _h, rid, k, v in scored])
            except Exception:
                pass
        if not rows and q:
            like = f"%{q}%"
            _add(c.execute(
                "SELECT id, key, value FROM facts WHERE key LIKE ? "
                "OR value LIKE ? LIMIT ?",
                (like, like, limit)).fetchall())
        for rid, _k, _v in rows:
            c.execute("UPDATE facts SET uses=uses+1 WHERE id=?",
                      (rid,))
        if rows:
            c.commit()
    # 2026-12-05: sirf facts nahi - din ke khulase, baithakon ke khulase
    # aur purani asal baatein bhi ('pichhli dafa X ke baare me kya baat
    # hui thi').
    episodes = []
    try:
        episodes = _episodes(words, 3)
    except Exception:
        episodes = []
    extra = []
    if q and len(rows) < limit:
        _seen_vals = {v for _i, _k, v in rows}
        for _t in _cognee_recall(q):
            if _t not in _seen_vals and len(rows) + len(extra) < limit:
                extra.append(_t)
    if not rows and not extra and not episodes:
        return "Is bare me koi yaad nahi mili."
    _parts = [f"{k}: {v}" for _i, k, v in rows]
    _parts += [f"gehri yaad: {_t}" for _t in extra]
    out = ("Yaad aya: " + "; ".join(_parts)) if _parts else "Pakki yaad (facts) me nahi."
    try:                                   # 2026-12-10 yaqeen ki halat - gharne ke bajaye "shayad"
        _how = margus_yaad.certainty(_asked, _parts + list(episodes)) if margus_yaad else ""
        if _how == "shayad":
            out = ("YAQEEN: SHAYAD - sawal ke sab hisse yaad me nahi mile. User ko 'shayad' keh kar batao, "
                   "jo nahi mila wo gharho mat. " + out)
        elif _how == "pakka":
            out = "YAQEEN: PAKKA. " + out
    except Exception:
        pass
    if episodes:
        out += " || PURANI BAATEIN: " + " | ".join(episodes)
    return out


def _episodes(words, limit=3):
    """Din/baithak ke khulase + kachi baatein jin me sawal ke alfaaz hon.
    Har nateeja tareekh ke sath; jitne zyada alfaaz milen utna upar,
    barabar ho to khulasa pehle, phir nayi baat pehle. Ek din se ek."""
    words = [w for w in words if len(w) > 2][:6]
    if not words:
        return []
    with _lock:
        c = _db()
        cands = []
        try:
            for d, s in c.execute("SELECT day, summary FROM days WHERE summary<>''"):
                cands.append((d, "din ka khulasa", 0, s))
        except sqlite3.OperationalError:
            pass
        for ts, s in c.execute("SELECT ts, summary FROM sessions"):
            cands.append((time.strftime("%Y-%m-%d", time.localtime(ts)), "baithak", 0, s))
        cond = " OR ".join("lower(text) LIKE ?" for _ in words)
        for ts, sp, tx in c.execute(
                f"SELECT ts, speaker, text FROM turns WHERE ({cond}) "
                "ORDER BY ts DESC LIMIT 200", [f"%{w}%" for w in words]):
            cands.append((time.strftime("%Y-%m-%d %H:%M", time.localtime(ts)),
                          "User ne kaha" if sp == "user" else "Margus ne kaha", 1, tx))
    scored = []
    for when, kind, raw, txt in cands:
        low = (txt or "").lower()
        hit = sum(1 for w in words if w in low)
        # kachi baat me kam az kam 2 alfaaz (ya sab, agar sawal hi chhota ho)
        if hit and (not raw or hit >= min(2, len(words))):
            scored.append((hit, raw, when, kind, txt))
    scored.sort(key=lambda x: x[2], reverse=True)        # nayi pehle
    scored.sort(key=lambda x: (-x[0], x[1]))              # phir alfaaz, khulasa
    out, seen_days = [], set()
    for _h, _r, when, kind, txt in scored:
        if when[:10] in seen_days:
            continue
        seen_days.add(when[:10])
        out.append(f"{when} ({kind}): {' '.join((txt or '').split())[:260]}")
        if len(out) >= limit:
            break
    return out


def end_session(summary, character=""):
    s = (summary or "").strip()[:800]
    if not s:
        return "Khulasa khaali tha."
    with _lock:
        c = _db()
        c.execute(
            "INSERT INTO sessions(ts,character,summary) "
            "VALUES(?,?,?)", (time.time(), character, s))
        c.execute(
            "DELETE FROM sessions WHERE id NOT IN "
            "(SELECT id FROM sessions ORDER BY id DESC LIMIT 60)")
        # Audit fix 2026-11-07: turns hamesha ke liye jama
        # hoti rehti theen - digested purani turns saaf karo
        # aur kul hadd 8000 rakho. FTS rebuild bhi ab sirf
        # yahin (har remember/forget par poora rebuild
        # bohat mehnga tha).
        try:
            c.execute(
                "DELETE FROM turns WHERE digested=1 "
                "AND ts < ?", (time.time() - 30 * 86400,))
            c.execute(
                "DELETE FROM turns WHERE id NOT IN "
                "(SELECT id FROM turns ORDER BY id DESC "
                "LIMIT 8000)")
        except Exception:
            pass
        c.commit()
        try:
            _fts_rebuild(c)
            c.commit()
        except Exception:
            pass
        # Baithak band hone par kachi turns digest ho jati
        # hain - koi turn hamesha ke liye pending nahi rehta.
        try:
            _digest_locked(c)
        except Exception:
            pass
    return "Baithak ka khulasa mehfooz kar liya."


def build_context(max_chars=6000):
    """Session start par system prompt ke liye curated yaad.

    SAB characters (Jarvis/Margus/Anadia) ki EK shared yaad
    hai - is liye yahan koi character filter NAHI. Tartib
    ts DESC (nayi baat sab se pehle): purani tartib (uses
    DESC) + 1600 chars ki cap par nayi save ki hui baat
    purani facts ke neeche dab kar context se ghayab ho
    jati thi - yahi User ki shikayat thi (2026-10-28,
    parakh se sabit)."""
    with _lock:
        c = _db()
        # Build S: packet ki tartib - pehle trust tier-1
        # (User ki apni kahi baat), phir tier-2/3; har tier
        # ke andar nayi baat pehle. Status active hi aye.
        facts = c.execute(
            "SELECT key,value,ts FROM facts WHERE "
            "COALESCE(status,'active')='active' "
            "ORDER BY trust ASC, ts DESC "
            "LIMIT 40").fetchall()
        last = c.execute(
            "SELECT ts,summary FROM sessions ORDER BY id DESC "
            "LIMIT 2").fetchall()
    if not facts and not last:
        return ""
    out = ["WHAT YOU KNOW ABOUT THE USER (this is the ONE "
           "shared memory of all your characters - Jarvis, "
           "Margus, Anadia; use naturally, never recite "
           "as a list):"]
    _now = time.time()
    for _k, _v, _ts in facts:
        try:
            _age = (_now - float(_ts)) / 86400.0
        except Exception:
            _age = 0
        if _age >= 30:
            out.append(f"- {_k}: {_v} "
                       f"(ye baat {int(_age)} din purani hai)")
        else:
            out.append(f"- {_k}: {_v}")
    text = "\n".join(out)
    if last and len(text) < max_chars - 200:
        sess = ["RECENT SESSIONS (newest first):"]
        sess += [
            f"- {time.strftime('%d %b', time.localtime(ts))}: {s}"
            for ts, s in last]
        text += "\n" + "\n".join(sess)
    return text[:max_chars]
