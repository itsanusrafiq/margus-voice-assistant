"""MARGUS KE APNE BROWSER (2026-12-06) - Rust agent-browser + Chromium.

Do alag browser, har ek ka apna profile (login yaad) aur apni LIVE screen
(WebSocket stream) jo Margus ke interface ke tabs me dikhti hai:

    margus -> research / websites (Browser tab)      stream port 9231
    muse   -> muse.ai, User ke login ke sath (Muse tab) stream port 9232

Har command HAMESHA same flags (--session/--profile) ke sath jati hai -
flags badlen to daemon naya browser khol deta hai aur page kho jata hai.
"""
import json
import os
import subprocess
import threading
import time
from pathlib import Path

SESSIONS = {
    "margus": {"port": 9231, "home": "https://www.google.com/"},
    # "muse" session 2026-12-14 hataya (Muse band; profile backup me)
}
_LOCKS = {k: threading.Lock() for k in SESSIONS}
_BASE = [None]


def init(base):
    _BASE[0] = Path(base)


def _tools():
    return Path(os.environ.get("LOCALAPPDATA", "")) / "margus-hermes" / "tools"


def _exe():
    return next(iter(sorted(_tools().glob("agent-browser-*/bin/agent-browser-win32-x64.exe"))), None)


def _chrome():
    return next(iter(sorted(_tools().glob("chromium-*/chrome-win64/chrome.exe"))), None)


def profile_dir(session):
    base = _BASE[0] or Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Margus"
    p = Path(base) / "shared" / "browser-profiles" / session
    p.mkdir(parents=True, exist_ok=True)
    return p


def ab(session, argv, timeout=60):
    """agent-browser chalao. Wapas (ok, text)."""
    if session not in SESSIONS:
        return False, f"'{session}' naam ka browser nahi."
    exe = _exe()
    if exe is None:
        return False, "agent-browser nahi mila (Hermes tools me)."
    env = dict(os.environ)
    ch = _chrome()
    if ch is not None:
        env["AGENT_BROWSER_EXECUTABLE_PATH"] = str(ch)
    env["AGENT_BROWSER_STREAM_PORT"] = str(SESSIONS[session]["port"])
    base = _BASE[0] or profile_dir(session).parents[2]
    outp = Path(base) / "shared" / f"ab-{session}-out.txt"
    cmd = [str(exe), "--session", session, "--profile", str(profile_dir(session))] + [str(a) for a in argv]
    with _LOCKS[session]:
        try:
            with open(outp, "w", encoding="utf-8") as fh:
                # file me output (pipe nahi) - daemon pipe khula rakhta hai
                r = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, env=env,
                                   timeout=timeout, creationflags=0x08000000)
            txt = outp.read_text(encoding="utf-8", errors="replace").strip()
        except subprocess.TimeoutExpired:
            return False, "Browser ne waqt par jawab nahi diya."
        except Exception as e:
            return False, f"Browser me masla: {e}"
    lines = [ln for ln in txt.splitlines() if "ignored: daemon already running" not in ln]
    txt = "\n".join(lines).replace("✓", "OK").replace("✗", "X").strip()
    return r.returncode == 0, txt


def evaljs(session, js, timeout=40):
    """JS chalao, JSON natija wapas (ya None)."""
    ok, out = ab(session, ["eval", js], timeout=timeout)
    if not ok:
        return None
    # natija kai lines ka (pretty) JSON hota hai - poora parho
    for cand in (out, out[out.find("{"):] if "{" in out else "", out.splitlines()[-1] if out else ""):
        try:
            return json.loads(cand)
        except Exception:
            continue
    return out


def alive(session):
    """Daemon chal raha hai? (stream port khula) - browser khole baghair check."""
    import socket
    try:
        with socket.create_connection(("127.0.0.1", SESSIONS[session]["port"]), timeout=0.5):
            return True
    except OSError:
        return False


def url(session):
    if not alive(session):
        return ""
    ok, out = ab(session, ["get", "url"], timeout=20)
    return out.splitlines()[-1].strip() if ok and out else ""


def running(session):
    """Browser khula hai aur koi asli page par hai?"""
    u = url(session)
    return bool(u) and not u.startswith("about:")


def ensure(session, want_url=None):
    """Browser chalu karo; khali ho to us ka ghar (ya want_url) kholo."""
    u = url(session)
    if want_url and not u.startswith(want_url.split("?")[0].rstrip("/")):
        return ab(session, ["open", want_url], timeout=90)
    if not u or u.startswith("about:"):
        return ab(session, ["open", want_url or SESSIONS[session]["home"]], timeout=90)
    return True, u


def act(session, action, value=""):
    """Interface ke buttons: open/back/forward/reload/type/enter/home."""
    value = (value or "").strip()
    if action == "open":
        if not value:
            return False, "Kya kholun?"
        if "://" not in value:
            value = ("https://" + value) if "." in value and " " not in value \
                else "https://www.google.com/search?q=" + value.replace(" ", "+")
        return ab(session, ["open", value], timeout=90)
    if action in ("back", "forward", "reload"):
        return ab(session, [action], timeout=40)
    if action == "home":
        return ab(session, ["open", SESSIONS[session]["home"]], timeout=90)
    if action == "type":            # Urdu/lamba text - seedha focus wali jagah me
        return ab(session, ["keyboard", "inserttext", value], timeout=30)
    if action == "enter":
        return ab(session, ["press", "Enter"], timeout=20)
    if action == "start":
        return ensure(session)
    if action == "close":
        return ab(session, ["close"], timeout=30)
    return False, f"'{action}' samajh nahi aaya."


def info():
    """Interface ke liye: har browser ka port aur page."""
    out = {}
    for s, cfg in SESSIONS.items():
        out[s] = {"port": cfg["port"], "alive": alive(s), "url": url(s)}
    return out
