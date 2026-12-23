"""Jarvis ki SQLite yaad (facts) - sqlite-memory-design.md par amal.

Usool:
- Har fact ke sath saboot: source + created_at.
- Expiry sirf waqti facts par (mood 24 ghante, waqti 7 din);
  pakki baatein (naam, rishta, pasand, rehaish) kabhi expire nahi.
- Bhulana = status 'forgotten', delete kabhi nahi.
- Dedup: normalized text match ho to sirf last_seen_at barhta hai.
- Ye module kabhi exception nahi phenkta - har function fail
  par mehfooz default deta hai, taaki app ki yaad khamosh
  khali na ho (caller json fallback rakhta hai).
"""
import json
import re
import sqlite3
import time
from pathlib import Path

_DB_PATH = None

_TTL_DEFAULTS = {"mood": 24 * 3600, "waqti": 7 * 24 * 3600}


def init_db(path):
    """DB ka rasta tay karo aur table banao. True/False wapas."""
    global _DB_PATH
    try:
        _DB_PATH = Path(path)
        con = _connect()
        if con is None:
            return False
        con.execute(
            "CREATE TABLE IF NOT EXISTS facts ("
            " id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " fact TEXT NOT NULL,"
            " norm TEXT NOT NULL,"
            " category TEXT DEFAULT 'general',"
            " source TEXT DEFAULT 'voice',"
            " created_at REAL NOT NULL,"
            " last_seen_at REAL NOT NULL,"
            " expires_at REAL,"
            " status TEXT DEFAULT 'active')")
        con.execute(
            "CREATE INDEX IF NOT EXISTS idx_facts_norm "
            "ON facts(norm, status)")
        con.commit()
        con.close()
        return True
    except Exception:
        return False


def _connect():
    if _DB_PATH is None:
        return None
    try:
        con = sqlite3.connect(str(_DB_PATH), timeout=5)
        con.execute("PRAGMA journal_mode=WAL")
        return con
    except Exception:
        return None


def _norm(text):
    t = (text or "").lower()
    t = re.sub(r"\s+", " ", t).strip(" .,!?:;-")
    return t


def add_fact(fact, category="general", source="voice", ttl_seconds=None):
    """Fact joro. Pehle se active ho to last_seen_at barhao
    (dedup). (id, naya_hai) ya (None, False) wapas."""
    fact = (fact or "").strip()
    if not fact:
        return None, False
    con = _connect()
    if con is None:
        return None, False
    try:
        now = time.time()
        norm = _norm(fact)
        row = con.execute(
            "SELECT id FROM facts WHERE norm=? AND status='active'",
            (norm,)).fetchone()
        if row:
            exp = None
            if ttl_seconds:
                exp = now + ttl_seconds
            if exp:
                con.execute(
                    "UPDATE facts SET last_seen_at=?, expires_at=? "
                    "WHERE id=?", (now, exp, row[0]))
            else:
                con.execute(
                    "UPDATE facts SET last_seen_at=? WHERE id=?",
                    (now, row[0]))
            con.commit()
            return row[0], False
        if ttl_seconds is None:
            ttl_seconds = _TTL_DEFAULTS.get(category)
        exp = now + ttl_seconds if ttl_seconds else None
        cur = con.execute(
            "INSERT INTO facts (fact, norm, category, source,"
            " created_at, last_seen_at, expires_at, status)"
            " VALUES (?,?,?,?,?,?,?,'active')",
            (fact, norm, category or "general", source or "voice",
             now, now, exp))
        con.commit()
        return cur.lastrowid, True
    except Exception:
        return None, False
    finally:
        try:
            con.close()
        except Exception:
            pass


def get_facts(limit=12):
    """Active + non-expired facts, sab se haal ki aakhri 12,
    purani se nayi ki tartib me (json wali list jaisi)."""
    con = _connect()
    if con is None:
        return []
    try:
        now = time.time()
        rows = con.execute(
            "SELECT fact FROM facts WHERE status='active'"
            " AND (expires_at IS NULL OR expires_at > ?)"
            " ORDER BY last_seen_at DESC LIMIT ?",
            (now, int(limit))).fetchall()
        return [r[0] for r in reversed(rows)]
    except Exception:
        return []
    finally:
        try:
            con.close()
        except Exception:
            pass


def prune_expired():
    """Waqt guzre facts ko 'expired' nishan do (delete nahi).
    Kitne hue, wo tadaad wapas."""
    con = _connect()
    if con is None:
        return 0
    try:
        cur = con.execute(
            "UPDATE facts SET status='expired' WHERE status='active'"
            " AND expires_at IS NOT NULL AND expires_at <= ?",
            (time.time(),))
        con.commit()
        return cur.rowcount or 0
    except Exception:
        return 0
    finally:
        try:
            con.close()
        except Exception:
            pass


def forget_fact(fact):
    """Fact bhulao (status 'forgotten') - wapas aa sakta hai,
    is liye delete nahi hota. True agar mila."""
    con = _connect()
    if con is None:
        return False
    try:
        cur = con.execute(
            "UPDATE facts SET status='forgotten' WHERE norm=?"
            " AND status='active'", (_norm(fact),))
        con.commit()
        return (cur.rowcount or 0) > 0
    except Exception:
        return False
    finally:
        try:
            con.close()
        except Exception:
            pass


def migrate_from_json(json_path):
    """laptop-memory.json ke user_facts ek dafa SQLite me lao.
    Category andaze se NAHI - sab 'general', source 'manual',
    expires_at NULL (design ka usool). Dedup ki wajah se
    dobara chalana mehfooz hai. Kitne naye aye, wo wapas."""
    try:
        data = json.loads(Path(json_path).read_text(encoding="utf-8"))
    except Exception:
        return 0
    n = 0
    for f in data.get("user_facts") or []:
        _id, created = add_fact(str(f), category="general",
                                source="manual")
        if created:
            n += 1
    return n


def _selftest():
    """Offline self-test: temp DB par add/dedup/expiry/prune/
    forget/migrate/limit ki jaanch. `python margus_reminders.py`
    chalane se ye khud chal jata hai - asal DB ko haath nahi
    lagta."""
    import tempfile
    d = Path(tempfile.mkdtemp())
    assert init_db(d / "test.db") is True

    i1, new1 = add_fact("naam: user", category="naam", source="voice")
    i2, new2 = add_fact("naam: user", category="naam", source="voice")
    assert new1 is True and new2 is False and i1 == i2, "dedup fail"
    add_fact("pasand: chai", category="pasand", source="chat")
    assert get_facts() == ["naam: user", "pasand: chai"], get_facts()

    # expiry: chhoti ttl wali mood baat gayab ho jani chahiye
    add_fact("mood: aaj thaka hun", category="mood",
             source="voice", ttl_seconds=0.2)
    assert "mood: aaj thaka hun" in get_facts()
    time.sleep(0.3)
    assert "mood: aaj thaka hun" not in get_facts(), "expired leak"
    assert prune_expired() == 1
    assert get_facts() == ["naam: user", "pasand: chai"]

    # mood ka default ttl 24 ghante - abhi maujood rahe
    add_fact("mood: kal se behtar", category="mood", source="voice")
    assert "mood: kal se behtar" in get_facts()

    # bhulana = status, delete nahi
    assert forget_fact("Pasand:  CHAI") is True
    assert "pasand: chai" not in get_facts()
    assert forget_fact("pasand: chai") is False

    # migration: dedup ki wajah se dobara = 0 naye
    jf = d / "laptop-memory.json"
    jf.write_text(json.dumps(
        {"user_facts": ["naam: user", "pasand: adrak chai"],
         "app_first": ["whatsapp"]}), encoding="utf-8")
    assert migrate_from_json(jf) == 1
    assert migrate_from_json(jf) == 0
    facts = get_facts()
    assert "pasand: adrak chai" in facts, facts

    # limit: sab se haal ki 12 hi aani chahiye
    for k in range(15):
        add_fact(f"kaam: kaam number {k}", category="kaam",
                 source="manual")
    assert len(get_facts(limit=12)) == 12
    print("JARVIS_MEMORY SELF-TEST: ALL PASS")
    return True


if __name__ == "__main__":
    _selftest()
