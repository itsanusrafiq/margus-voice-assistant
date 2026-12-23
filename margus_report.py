"""MARGUS "REPORT A PROBLEM" (2026-12-23).

Report me sirf technical maloomat jati hai: version, Windows, RAM, aur logs ki ERROR lines.
Kabhi nahi: keys, contacts, chat ki baatein (USER/JARVIS/TOOLCALL lines), phone numbers, emails,
Windows ka username. User bhejne se pehle poori report dekhta hai.
"""
import os
import platform
import re
import urllib.parse
from pathlib import Path

ISSUES_URL = "https://github.com/itsanusrafiq/margus-voice-assistant/issues/new"
MAX_URL_BODY = 5500

_SECRET_RE = re.compile(
    r"AIza[0-9A-Za-z_\-]{20,}|sk-ant-[0-9A-Za-z_\-]{10,}|\bsk-[0-9A-Za-z]{16,}|gh[pousr]_[0-9A-Za-z]{20,}"
    r"|github_pat_\w{20,}|\b[0-9A-Fa-f]{32,}\b|\b[A-Za-z0-9_\-]{40,}\b")
_EMAIL_RE = re.compile(r"[\w.+\-]+@[\w\-]+\.[\w.\-]+")
_PHONE_RE = re.compile(r"(?<![\w.])\+?\d[\d \-]{7,}\d(?![\w.])")
# Ye lines ki kisi bhi shakl me report me nahi jati (in me User ki baat ya kaam ka matn ho sakta hai)
# Log ke apne bare-harfi tags (case-sensitive - warna "C:\Users\..." jaise raste bhi kat jate)
_PRIVATE_TAG = re.compile(
    r"\b(USER|JARVIS|TOOLCALL|TOOLRESULT|INJECT|BAAT|REMEMBER|DOER|PLAN|GRANT|IJAZAT|KHUD BOLA|SOCH|"
    r"HERMES TASK|NOTE|SEND (ROKA|LAGAYA|MANZOOR)|PRE-CLAIM|FABRICATION)\b|args=|text=")
_PRIVATE_WORD = re.compile(r"whatsapp|contact|\bmessage\b|\bmatn\b|diary|\bmuse\b|\bfact", re.I)
_ERROR_LINE = re.compile(
    r"Traceback|Error|Exception|Warning|FAIL|failed|masla|nahi chala|nahi mila|crash|CLOSE code|"
    r"CONNECTION BAND|RECONNECT|SETUP MASLA|MIC FAIL|MIC KHUL NAHI|KEY MISSING|quota|\b429\b|"
    r"RESOURCE_EXHAUSTED|BOOT \+|^\s+File \"", re.I)


def scrub(text, home=None):
    """Raaz aur zaati cheezein hatao. Har report bhejne/dikhane se pehle yahin se guzarti hai."""
    t = str(text or "")
    home = str(home or Path.home())
    user = Path(home).name
    if home:
        t = t.replace(home, r"C:\Users\<user>").replace(home.replace("\\", "/"), "C:/Users/<user>")
    if user and len(user) > 2:
        t = re.sub(r"(?i)(Users[\\/])" + re.escape(user), r"\1<user>", t)
    t = _SECRET_RE.sub("[hidden]", t)
    t = _EMAIL_RE.sub("[email]", t)
    t = _PHONE_RE.sub("[number]", t)
    return t


def _error_lines(path, keep=25):
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()[-6000:]
    except Exception:
        return []
    out, seen = [], set()
    for ln in lines:
        s = ln.rstrip()
        if not s or not _ERROR_LINE.search(s) or _PRIVATE_TAG.search(s) or _PRIVATE_WORD.search(s):
            continue
        key = re.sub(r"[\d.]+", "N", s)[:160]
        if key in seen:
            continue
        seen.add(key)
        out.append(s[:240])
    return out[-keep:]


def _ram_gb():
    try:
        import ctypes

        class _MS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("a", ctypes.c_ulonglong), ("b", ctypes.c_ulonglong), ("c", ctypes.c_ulonglong),
                        ("d", ctypes.c_ulonglong), ("e", ctypes.c_ulonglong)]
        m = _MS()
        m.dwLength = ctypes.sizeof(_MS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return round(m.ullTotalPhys / 1024 ** 3, 1)
    except Exception:
        return "?"


def build(base, what="", details=True, version="?", extra=None):
    """Poori report (Markdown). extra: {naam: qeemat} host ki taraf se (sirf technical)."""
    base = Path(base)
    parts = ["**What happened**", "", (str(what or "").strip() or "(not written yet)"), ""]
    if details:
        rows = [("Margus", version), ("Windows", platform.platform()), ("Memory", f"{_ram_gb()} GB"),
                ("CPU cores", os.cpu_count() or "?")]
        for k, v in (extra or {}).items():
            rows.append((k, v))
        parts += ["**Technical details**", ""] + [f"- {k}: {v}" for k, v in rows] + [""]
        errs = _error_lines(base / "shared" / "console.log", 25)
        live = _error_lines(base / "shared" / "live-mode-log.txt", 15)
        if errs or live:
            parts += ["**Recent errors (no chats, keys or contacts)**", "", "```"] + errs
            if live:
                parts += ["--- voice ---"] + live
            parts += ["```", ""]
    parts.append("_Made with Margus > Settings > Help > Report a problem._")
    return scrub("\n".join(parts))


def github_url(report, title=""):
    """GitHub ka 'new issue' form, pehle se bhara hua (lamba ho to chhota karke)."""
    body = scrub(report)
    if len(body) > MAX_URL_BODY:
        body = body[:MAX_URL_BODY] + "\n\n(Report shortened. Press 'Copy report' in Margus and paste the rest here.)"
    first = (str(title or "").strip() or next((ln for ln in str(report).splitlines()[2:4] if ln.strip()), "Problem"))
    t = "Problem: " + scrub(first)[:70]
    return ISSUES_URL + "?" + urllib.parse.urlencode({"title": t, "body": body})


def save(report, folder=None):
    """Desktop par report file. Wapas: rasta."""
    import time
    d = Path(folder) if folder else Path.home() / "Desktop"
    if not d.is_dir():
        d = Path.home()
    p = d / time.strftime("Margus-report-%Y%m%d-%H%M.txt")
    p.write_text(scrub(report), encoding="utf-8")
    return p


if __name__ == "__main__":
    import sys
    import tempfile
    sys.stdout.reconfigure(encoding="utf-8")
    d = Path(tempfile.mkdtemp())
    (d / "shared").mkdir()
    home = str(Path.home())
    (d / "shared" / "console.log").write_text("\n".join([
        "TOOLPOOL active=1 claim=get_time id=1",
        f"Traceback (most recent call last):\n  File \"{home}\\AppData\\Local\\Programs\\Margus\\x.py\", line 5",
        "TypeError: bad thing for user@example.com key AIzaSyA1234567890abcdefghijklmnopqrstu",
        "USER (sunna): mera number 03001234567 hai aur email ali@gmail.com",
        "DOER 3: whatsapp_message {\"name\": \"Ali\", \"message\": \"secret plan\"} -> FAIL",
        "BOOT +4.2s window opening",
    ]), encoding="utf-8")
    r = build(d, "It froze after I said hello. Call me on +92 300 1234567", True, "3.3.2", {"Light mode": "off"})
    print(r)
    bad = [x for x in ("AIzaSy", "03001234567", "1234567", "ali@gmail", "user@example", "secret plan",
                       "USER (sunna)", "Users\\" + Path.home().name + "\\") if x in r]
    u = github_url(r)
    print("\nURL length:", len(u), "| leaks:", bad)
    assert not bad, bad
    assert "BOOT +4.2s" in r and "TypeError" in r and u.startswith(ISSUES_URL)
    print("report OK")
