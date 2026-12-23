# margus_notify.py — ntfy alerts (Fix Wave ke sath, Stage 0-B)
# Spec: ntfy-build-spec-20261029.md. Sirf stdlib.
# Usool: notify() KABHI exception nahi phenkta; module disabled ho
# to bhi Margus pura chalta hai. Content = sirf ishara (naam, title,
# raqam, matan kabhi nahi). Topic = password hai: sirf DPAPI-sealed
# file me rehta hai, log/chat me kabhi nahi.
import base64
import ctypes
import hashlib
import json
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

PKT = timezone(timedelta(hours=5))  # Asia/Karachi, DST nahi hota

CLASSES = {
    "revocation":     (5, ["rotating_light"]),
    "help_needed":    (4, ["question"]),
    "backup_fail":    (4, ["warning"]),
    "margus_crash":   (4, ["warning"]),
    "reminder_due":   (3, ["bell"]),
    "queue_fail":     (3, ["warning"]),
    "task_done":      (2, ["white_check_mark"]),
    "morning_report": (2, ["sunrise"]),
    "test_canary":    (1, ["bird"]),
}

_BASE = None
_LOG_FN = None
_CFG = None
_TOPIC = None
_ENABLED = False


def _log(event, **kw):
    line = {"t": datetime.now(PKT).strftime("%Y-%m-%d %H:%M:%S"),
            "event": event}
    line.update(kw)
    try:
        if _LOG_FN is not None:
            _LOG_FN("ntfy " + json.dumps(line, ensure_ascii=False))
            return
    except Exception:
        pass
    try:
        if _BASE is not None:
            p = _BASE / "shared" / "ntfy-log.jsonl"
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(line, ensure_ascii=False) + "\n")
    except Exception:
        pass


class _BLOB(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint32),
                ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi_decrypt(b64):
    raw = base64.b64decode(b64.encode("ascii"))
    buf = ctypes.create_string_buffer(raw, len(raw))
    bin_ = _BLOB(len(raw), ctypes.cast(buf, ctypes.POINTER(
        ctypes.c_char)))
    out = _BLOB()
    # Wave 4.1: CryptUnprotectData ke 7 parameters hain -
    # pehle ek None kam tha (6 args), jis se out-pointer
    # dwFlags ki jagah ja raha tha aur libffi fail-fast
    # crash se POORI APP band ho jati thi (2026-10-29
    # Build G waqia). margus_google wali sahi shakl ye hai.
    if not ctypes.windll.crypt32.CryptUnprotectData(
            ctypes.byref(bin_), None, None, None, None, 0,
            ctypes.byref(out)):
        raise ValueError("DPAPI khul nahi saka")
    try:
        return ctypes.string_at(
            out.pbData, out.cbData).decode("utf-8")
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


def init(base_dir, log_fn=None):
    """Ek dafa, app start par. Topic/config na khule to module
    DISABLED rahe ga — Margus ka start kabhi nahi rukega."""
    global _BASE, _LOG_FN, _CFG, _TOPIC, _ENABLED
    _BASE = Path(base_dir)
    _LOG_FN = log_fn
    _ENABLED = False
    try:
        cfg_p = _BASE / "ntfy-config.json"
        _CFG = json.loads(cfg_p.read_text(encoding="utf-8"))
        sealed = (_BASE / "ntfy-topic.dpapi").read_text(
            encoding="utf-8").strip()
        _TOPIC = _dpapi_decrypt(sealed)
        if not _TOPIC:
            raise ValueError("topic khaali")
        _ENABLED = True
    except Exception as e:
        _log("ntfy_disabled", error=str(e)[:120])


def is_quiet(now=None):
    if not _CFG:
        return False
    now = now or datetime.now(PKT)
    qs = int(_CFG.get("quiet_start", 0))
    qe = int(_CFG.get("quiet_end", 8))
    h = now.hour
    if qs <= qe:
        return qs <= h < qe
    return h >= qs or h < qe


# ---------------- state + outbox ----------------

def _state_path():
    return _BASE / "shared" / "ntfy-state.json"


def _state():
    try:
        return json.loads(_state_path().read_text(encoding="utf-8"))
    except Exception:
        return {"sent": {}, "day": "", "day_count": 0, "canary": ""}


def _state_save(st):
    try:
        p = _state_path()
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(st), encoding="utf-8")
        tmp.replace(p)
    except Exception:
        pass


def _outbox_path():
    return _BASE / "shared" / "ntfy_outbox.jsonl"


def _outbox_load():
    try:
        out = []
        for ln in _outbox_path().read_text(
                encoding="utf-8").splitlines():
            if ln.strip():
                out.append(json.loads(ln))
        return out
    except Exception:
        return []


def _outbox_save(items):
    try:
        p = _outbox_path()
        tmp = p.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            for it in items:
                fh.write(json.dumps(it, ensure_ascii=False) + "\n")
        tmp.replace(p)
    except Exception:
        pass


def _queue(msg, dedupe_key, release_at=None, next_try=None):
    items = _outbox_load()
    items.append({
        "queued_at": time.time(), "msg": msg,
        "dedupe_key": dedupe_key, "attempts": 0,
        "next_try": next_try if next_try is not None
        else time.time() + 60,
        "release_at": release_at})
    _outbox_save(items)


_BACKOFF = [60, 300, 900, 3600]


def _post(msg):
    """ntfy.sh ko JSON POST. Kamyabi par server id, warna None."""
    try:
        body = dict(msg)
        body["topic"] = _TOPIC
        req = urllib.request.Request(
            _CFG.get("server", "https://ntfy.sh"),
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST")
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("id")
    except Exception:
        return None


# ---------------- notify ----------------

def notify(event_class, short_text, title=None, force=False,
           dedupe_key=None):
    """Ek alert bhejo. Wapas True/False; kabhi exception nahi."""
    try:
        return _notify(event_class, short_text, title, force,
                       dedupe_key)
    except Exception:
        return False


def _notify(event_class, short_text, title, force, dedupe_key):
    if not _ENABLED:
        _log("ntfy_disabled", cls=event_class)
        return False
    if event_class not in CLASSES:
        _log("ntfy_bad_class", cls=event_class)
        return False
    prio, tags = CLASSES[event_class]
    msg = {"title": title or "Margus", "message": short_text,
           "priority": prio, "tags": tags}
    if dedupe_key is None:
        dedupe_key = event_class + ":" + hashlib.sha1(
            short_text.encode("utf-8")).hexdigest()[:10]
    st = _state()
    now = time.time()
    # dedupe
    last = st.get("sent", {}).get(dedupe_key, 0)
    if last and now - last < int(_CFG.get("dedupe_hours", 6)) * 3600:
        _log("ntfy_dedup_skip", cls=event_class)
        return True
    # daily cap
    today = datetime.now(PKT).strftime("%Y-%m-%d")
    if st.get("day") != today:
        st["day"] = today
        st["day_count"] = 0
    if st.get("day_count", 0) >= int(_CFG.get("daily_cap", 30)):
        _queue(msg, dedupe_key)
        _state_save(st)
        _log("ntfy_queued_quiet", cls=event_class, why="cap")
        return True
    # quiet hours (sirf revocation tore gi)
    if not force and event_class != "revocation" and is_quiet():
        qe = int(_CFG.get("quiet_end", 8))
        rel = datetime.now(PKT).replace(
            hour=qe, minute=0, second=0, microsecond=0)
        if rel <= datetime.now(PKT):
            rel += timedelta(days=1)
        _queue(msg, dedupe_key, release_at=rel.timestamp())
        _log("ntfy_queued_quiet", cls=event_class)
        return True
    sid = _post(msg)
    if sid:
        st.setdefault("sent", {})[dedupe_key] = now
        st["day_count"] = st.get("day_count", 0) + 1
        _state_save(st)
        _log("ntfy_sent", cls=event_class, server_id=sid)
        return True
    _queue(msg, dedupe_key)
    _log("ntfy_failed_queued", cls=event_class)
    return False


# ---------------- pump ----------------

def _send_from_queue(it):
    sid = _post(it["msg"])
    if sid:
        st = _state()
        st.setdefault("sent", {})[it["dedupe_key"]] = time.time()
        st["day_count"] = st.get("day_count", 0) + 1
        _state_save(st)
        _log("ntfy_sent", cls="queued", server_id=sid)
        return True
    it["attempts"] = it.get("attempts", 0) + 1
    step = _BACKOFF[min(it["attempts"] - 1, len(_BACKOFF) - 1)]
    it["next_try"] = time.time() + step
    _log("ntfy_failed_queued", cls="queued",
         attempts=it["attempts"])
    return False


def pump():
    """Har ~5 min: outbox drain + digest + backup parakh + canary."""
    try:
        if not _ENABLED:
            return
        now = time.time()
        items = _outbox_load()
        digest, keep = [], []
        for it in items:
            age = now - it.get("queued_at", now)
            prio = (it.get("msg") or {}).get("priority", 3)
            if it.get("release_at"):
                if now >= it["release_at"] and not is_quiet():
                    digest.append(it)
                elif age > 36 * 3600:
                    digest.append(it)  # bohat purana, ab bhej hi do
                else:
                    keep.append(it)
                continue
            if age > 24 * 3600 and prio <= 2:
                _log("ntfy_dropped_stale", cls="queued")
                continue
            if now >= it.get("next_try", 0):
                if not _send_from_queue(it):
                    keep.append(it)
            else:
                keep.append(it)
        if digest:
            lines = []
            for it in digest:
                m = it["msg"]
                lines.append("- " + str(m.get("message", "")))
            # help_needed hamesha pehle
            lines.sort(key=lambda x: 0 if "zaroorat" in x else 1)
            body = ("%d cheezein:\n" % len(digest)) + "\n".join(lines)
            dm = {"title": "Margus - Raat bhar", "message": body,
                  "priority": 3, "tags": ["sunrise"]}
            sid = _post(dm)
            if sid:
                _log("ntfy_digest_sent", count=len(digest),
                     server_id=sid)
            else:
                keep.extend(digest)
                _log("ntfy_failed_queued", cls="digest")
        _outbox_save(keep)
        _check_backup()
        _canary()
    except Exception:
        pass


def _check_backup():
    """CORE backup status ki parakh (spec 2.4)."""
    try:
        if not _CFG.get("backup_check"):
            return
        p = _BASE / "shared" / "backup-status.json"
        if not p.exists():
            return  # file ghayab + check on: khamoshi (setup halat)
        st = json.loads(p.read_text(encoding="utf-8"))
        core_last = st.get("core_last") or ""
        if st.get("verify_ok") is False:
            notify("backup_fail", "Raat ka backup nahi hua",
                   dedupe_key="backup:" + core_last)
            return
        # kamyabi ghayab: core_last 26 ghante se purana
        try:
            last_dt = datetime.strptime(
                core_last, "%Y-%m-%d %H:%M").replace(tzinfo=PKT)
            age_h = (datetime.now(PKT) - last_dt).total_seconds() / 3600
        except Exception:
            age_h = 999
        if age_h > 26:
            notify("backup_fail",
                   "Backup ka status purana hai - raat wala "
                   "run nahi hua",
                   dedupe_key="backup-missing:" + datetime.now(
                       PKT).strftime("%Y-%m-%d"))
    except Exception:
        pass


def _canary():
    """Itwaar ko ek khamosh test — channel zinda hai ya nahi."""
    try:
        now = datetime.now(PKT)
        if now.weekday() != 6:  # Sunday
            return
        wk = now.strftime("%Y-W%W")
        st = _state()
        if st.get("canary") == wk:
            return
        if notify("test_canary", "Hafta-war parakh: channel zinda hai",
                  dedupe_key="canary:" + wk):
            st["canary"] = wk
            _state_save(st)
    except Exception:
        pass
