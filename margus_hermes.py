"""MARGUS <-> HERMES DIMAGH KA JOR (2026-12-06).

Hermes ek alag agent hai (apni app/dashboard). User use jo sikhaye ya jo
baat kare, wo Margus ko bhi pata ho - aur Margus User ke baare me jo jaanta
hai wo Hermes ko bhi. Ye module dono taraf yaadein bhejta hai:

  Hermes -> Margus
    * memories/MEMORY.md + USER.md ki Hermes wali entries -> Margus facts
      (Mem0 consolidate - duplicate nahi banate)
    * User ki Hermes se seedhi chats (state.db) -> khulasa Margus ki
      'sessions' me (character=Hermes) + naye facts/tareeqe
    * Hermes ki apni banayi skills -> Margus ke 'procs' (app=hermes)

  Margus -> Hermes
    * User ka mukhtasar profile (Margus ke pakke facts se) -> USER.md me
      "[Margus]" wali entries. Hermes ki apni entries kabhi nahi chhedte.

sync(base, mind) sab karta hai; status_line() batata hai kab hua.
"""
import hashlib
import json
import os
import re
import sqlite3
import time
from pathlib import Path

HOME = Path(os.environ.get("LOCALAPPDATA", "")) / "margus-hermes"
MEM_DIR = HOME / "memories"
DELIM = "\n§\n"
TAG = "[Margus] "
USER_LIMIT = 3000          # config.yaml memory.user_char_limit (2026-12-06 se 3000)
MARGUS_BUDGET = 1600       # USER.md me Margus ka hissa - baqi Hermes ki apni jagah
STATE_NAME = "hermes-sync.json"


# ---------------- chhote helpers ----------------

def _state_path(base):
    return Path(base) / "shared" / STATE_NAME


def _load_state(base):
    try:
        return json.loads(_state_path(base).read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_state(base, st):
    p = _state_path(base)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def _h(s):
    return hashlib.sha1(s.strip().encode("utf-8")).hexdigest()[:16]


def _read_entries(path):
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    return [e.strip() for e in raw.split(DELIM) if e.strip()]


class _Lock:
    """Hermes wala hi .lock file (msvcrt) - Hermes likh raha ho to intezar."""

    def __init__(self, path):
        self.lp = path.with_suffix(path.suffix + ".lock")
        self.fd = None

    def __enter__(self):
        import msvcrt
        self.lp.parent.mkdir(parents=True, exist_ok=True)
        self.fd = open(self.lp, "a+b")
        end = time.time() + 10
        while True:
            try:
                self.fd.seek(0)
                msvcrt.locking(self.fd.fileno(), msvcrt.LK_NBLCK, 1)
                return self
            except OSError:
                if time.time() > end:
                    raise TimeoutError("Hermes memory lock")
                time.sleep(0.2)

    def __exit__(self, *a):
        import msvcrt
        try:
            self.fd.seek(0)
            msvcrt.locking(self.fd.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        self.fd.close()


def _write_entries(path, entries):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".margus-tmp")
    tmp.write_text(DELIM.join(entries), encoding="utf-8", newline="")   # Hermes "\n§\n" se todta hai, \r\n nahi
    os.replace(tmp, path)


# ---------------- Margus -> Hermes ----------------

def _margus_profile(base, mind):
    """Margus ke sab se pakke/ahem facts -> chhoti entries (Hermes ki zaban: English+Roman)."""
    mm, c = mind._db()
    with mm._lock:
        rows = c.execute(
            "SELECT key, value FROM facts WHERE COALESCE(status,'active')='active' "
            "AND key NOT LIKE 'hermes:%' AND key NOT LIKE 'marvo:%' AND key NOT LIKE 'margus:%' "
            "ORDER BY COALESCE(trust,0) DESC, COALESCE(importance,5) DESC, ts DESC LIMIT 40").fetchall()
    return [(k, v) for k, v in rows if v]


def push_profile(base, mind, force=False):
    facts = _margus_profile(base, mind)
    if not facts:
        return "Margus ke paas bhejne ko facts nahi."
    sig = _h(json.dumps(facts, ensure_ascii=False))
    st = _load_state(base)
    path = MEM_DIR / "USER.md"
    cur = _read_entries(path)
    have_ours = any(e.startswith(TAG) for e in cur)
    if not force and st.get("profile_sig") == sig and have_ours:
        return "Hermes ka profile pehle se taaza hai."
    key = mind._key(base)
    entries = []
    if key:
        lines = "\n".join(f"- {k}: {v[:400]}" for k, v in facts)
        prompt = (
            "You maintain the USER PROFILE that another AI agent (Hermes) reads at the start of every "
            "session. The user is User. Below are facts his voice assistant Margus knows (Roman Urdu). "
            f"Write at most 9 short entries, total under {MARGUS_BUDGET - 120} characters, in simple "
            "English (keep names, channel names, file paths exactly). Most useful first: who he is, "
            "his business/channels, how he likes replies, key people, current projects. Write ABOUT User "
            "in third person - never 'You are ...' (the reader is Hermes, not Margus). No secrets, no "
            "API keys, no phone numbers. Return JSON {\"entries\": [\"...\"]}.\n\nFACTS:\n" + lines)
        try:
            out = mind.llm_json(key, prompt, timeout=60)
            entries = [str(e).strip().replace("§", "")[:400] for e in (out.get("entries") or []) if str(e).strip()]
        except Exception as e:
            print("HERMES SYNC profile llm:", e)
    if not entries:                                      # model na chala - seedha chhota karke
        entries = [f"{k.split(':')[-1]}: {v[:150]}" for k, v in facts[:8]]
    entries.insert(0, "Margus is User's voice assistant on this laptop; it sends you (Hermes) big tasks and "
                      "shares this profile. What User teaches you here, Margus also learns. Paths written as "
                      f"shared/... are inside {Path(base) / 'shared'}.")
    ours, used = [], 0
    for e in entries:
        e = TAG + e
        if used + len(e) + len(DELIM) > MARGUS_BUDGET:
            break
        ours.append(e)
        used += len(e) + len(DELIM)
    with _Lock(path):
        cur = _read_entries(path)                        # lock ke andar dobara parho
        theirs = [e for e in cur if not e.startswith(TAG)]
        room = USER_LIMIT - sum(len(e) + len(DELIM) for e in theirs)
        while ours and sum(len(e) + len(DELIM) for e in ours) > room:
            ours.pop()                                   # Hermes ki apni yaadein pehle
        _write_entries(path, ours + theirs)
    st["profile_sig"] = sig
    st["profile_ts"] = time.time()
    _save_state(base, st)
    return f"Hermes ko User ka profile diya ({len(ours)} baatein)."


# ---------------- Hermes -> Margus ----------------

def pull_memory(base, mind):
    """Hermes ne jo khud yaad kiya (MEMORY.md/USER.md, [Margus] wali nahi) -> Margus facts."""
    st = _load_state(base)
    seen = set(st.get("mem_seen") or [])
    new = []
    for fname, kind in (("USER.md", "user"), ("MEMORY.md", "note")):
        for e in _read_entries(MEM_DIR / fname):
            if e.startswith(TAG):
                continue
            hh = _h(e)
            if hh not in seen:
                new.append((kind, e, hh))
    if not new:
        return 0
    cands = []
    for kind, e, hh in new[:8]:
        slug = re.sub(r"[^a-z0-9]+", "-", e.lower())[:30].strip("-") or hh
        cands.append({"key": f"hermes:{kind}:{slug}", "value": e[:600]})
    ops = mind.consolidate(base, cands, evidence="Hermes ki memory se (User ne Hermes ko sikhaya/bataya)")
    for _, _, hh in new[:8]:
        seen.add(hh)
    st = _load_state(base)
    st["mem_seen"] = sorted(seen)[-500:]
    _save_state(base, st)
    return len(ops or [])


def _hermes_db():
    return sqlite3.connect(f"file:{HOME / 'state.db'}?mode=ro", uri=True, timeout=5)


def _new_chats(since, limit=6):
    """User ki Hermes se seedhi baatein (desktop/cli/dashboard/telegram...). Margus ke
    bheje kaam (api_server) bhi lete hain - un ka natija bhi yaad rehna chahiye."""
    out = []
    try:
        c = _hermes_db()
    except Exception:
        return out
    try:
        rows = c.execute(
            "SELECT id, source, COALESCE(title,''), started_at, COALESCE(last_activity_at, ended_at, started_at) "
            "FROM sessions WHERE COALESCE(last_activity_at, ended_at, started_at) > ? "
            "AND COALESCE(hidden,0)=0 ORDER BY 5 LIMIT ?", (since, limit)).fetchall()
        for sid, src, title, t0, t1 in rows:
            msgs = c.execute(
                "SELECT role, content FROM messages WHERE session_id=? AND role IN ('user','assistant') "
                "AND content IS NOT NULL AND content!='' ORDER BY id", (sid,)).fetchall()
            if not any(r == "user" for r, _ in msgs):
                continue
            # shuru ki 6 aur aakhri 6 baatein - beech ki lambi tool-chain nahi
            pick = msgs if len(msgs) <= 12 else msgs[:6] + msgs[-6:]
            text = "\n".join(f"{'USER' if r == 'user' else 'HERMES'}: {str(m)[:700]}" for r, m in pick)
            out.append({"id": sid, "source": src, "title": title, "t0": t0 or 0, "t1": t1 or 0,
                        "text": text[:6000]})
    finally:
        c.close()
    return out


def pull_chats(base, mind):
    st = _load_state(base)
    since = float(st.get("chats_since") or (time.time() - 14 * 86400))
    chats = _new_chats(since)
    if not chats:
        return 0
    key = mind._key(base)
    if not key:
        return 0
    done = 0
    for ch in chats:
        via = "Margus ka bheja kaam" if ch["source"] == "api_server" else f"User ki seedhi baat ({ch['source']})"
        prompt = (
            "Ye User aur uske doosre AI agent HERMES ki ek guftagu hai. Margus (User ka voice assistant) "
            "ko ye yaad rakhna hai. Roman Urdu me JSON do: {\"summary\": \"2-3 jumle - kya baat/kaam hua, "
            "natija kya nikla\", \"facts\": [{\"key\": \"category:naam\", \"value\": \"User ke baare me "
            "pakki nayi baat\"}], \"procedures\": [{\"app\": \"...\", \"task\": \"...\", \"steps\": "
            "\"1) ... 2) ...\"}]}. Facts sirf wo jo User ne khud bataye/sikhaye (pasand, log, kaam, "
            "faisle). Procedures sirf jab koi kaam kamyabi se hua aur tareeqa saaf ho. Khali list theek hai. "
            "Agar ye sirf test/bekaar baat thi (tareekh poochna, 'ok' bhejna, aam sawal) to {\"skip\": true} do.\n"
            f"({via}; title: {ch['title'] or '-'})\n\n{ch['text']}")
        try:
            out = mind.llm_json(key, prompt, timeout=60)
        except Exception as e:
            print("HERMES SYNC chat llm:", e)
            break                                        # 429 - agli baar
        if not isinstance(out, dict):
            out = {}
        if out.get("skip") or ch["id"] in set(_load_state(base).get("chats_done") or []):
            out = {}
        summ = str(out.get("summary") or "").strip()[:900]
        mm, c = mind._db()
        if summ:
            with mm._lock:
                c.execute("INSERT INTO sessions(ts,character,summary) VALUES(?,?,?)",
                          (ch["t1"] or time.time(), "Hermes", f"[Hermes - {via}] {summ}"))
                c.commit()
        cands = [f for f in (out.get("facts") or []) if isinstance(f, dict) and f.get("value")]
        if cands:
            try:
                mind.consolidate(base, cands[:6], evidence=f"Hermes chat se ({via})")
            except Exception as e:
                print("HERMES SYNC consolidate:", e)
        for p in (out.get("procedures") or [])[:3]:
            if isinstance(p, dict) and p.get("app") and p.get("steps"):
                mind.learn(p["app"], p.get("task", ""), p["steps"], source="hermes")
        since = max(since, ch["t1"])
        done += 1
        st = _load_state(base)
        st["chats_since"] = since
        st["chats_done"] = (list(st.get("chats_done") or []) + [ch["id"]])[-300:]
        _save_state(base, st)
    return done


def _bundled():
    try:
        return {ln.split(":")[0].strip() for ln in
                (HOME / "skills" / ".bundled_manifest").read_text(encoding="utf-8").splitlines() if ln.strip()}
    except Exception:
        return set()


def pull_skills(base, mind):
    """Hermes ki apni banayi/install ki skills (bundled wali nahi) -> Margus ko pata ho."""
    bundled = _bundled()
    st = _load_state(base)
    first = "skills_seen" not in st          # pehli dafa: jo pehle se hain wo Hermes ke saath aayi thi
    seen = dict(st.get("skills_seen") or {})
    n = 0
    for sk in (HOME / "skills").rglob("SKILL.md"):
        name = sk.parent.name
        if name in bundled:
            continue
        try:
            raw = sk.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        hh = _h(raw)
        if seen.get(name) == hh:
            continue
        if first:
            seen[name] = hh
            continue
        m = re.search(r"^description:\s*(.+)$", raw, re.M)
        desc = (m.group(1).strip().strip("\"'") if m else raw[:300]).strip()
        mind.learn("hermes", f"skill: {name}"[:160],
                   f"Hermes ke paas '{name}' skill hai: {desc[:600]}. Ye kaam ho to hermes_task se Hermes ko do "
                   f"aur kaho '{name}' skill use kare.", source="hermes")
        seen[name] = hh
        n += 1
    if n or first:
        st = _load_state(base)
        st["skills_seen"] = seen
        _save_state(base, st)
    return n


# ---------------- sab ek sath ----------------

def sync(base, mind, force_profile=False):
    if not HOME.exists():
        return "Hermes install nahi mila."
    rep = []
    for label, fn in (("profile", lambda: push_profile(base, mind, force_profile)),
                      ("yaadein", lambda: pull_memory(base, mind)),
                      ("chats", lambda: pull_chats(base, mind)),
                      ("skills", lambda: pull_skills(base, mind))):
        try:
            rep.append(f"{label}: {fn()}")
        except Exception as e:
            rep.append(f"{label}: ghalti {e}")
    st = _load_state(base)
    st["last_sync"] = time.time()
    st["last_report"] = " | ".join(rep)
    _save_state(base, st)
    return st["last_report"]


def status_line(base):
    st = _load_state(base)
    if not st.get("last_sync"):
        return "Hermes ke sath abhi sync nahi hua."
    mins = int((time.time() - st["last_sync"]) / 60)
    return f"Hermes sync {mins} min pehle: {st.get('last_report', '')}"
