"""MARGUS SHURUAT (2026-12-10) - Margus khule to awaaz kab chalu ho, aur kya laptop ke sath khule.

  voice         "auto"   = Margus khulte hi Anadia sunna/bolna shuru (purana rawaiya, default)
                "button" = Margus khulta hai, magar awaaz tab tak band jab tak User "Start" na dabaye
  with_windows  True     = laptop on (login) hote hi Margus khud khule AUR khud chalu ho
                           (Windows ki HKCU Run me "Margus" = "<exe>" --autostart)
Windows ki Run entry SIRF tab badalti hai jab User khud Settings me ye option on/off kare.
"""
import json
import sys
import winreg
from pathlib import Path

_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
_NAME = "Margus"
AUTOSTART_FLAG = "--autostart"


def _f(base):
    d = Path(base) / "shared"
    d.mkdir(parents=True, exist_ok=True)
    return d / "startup.json"


def get(base):
    try:
        c = json.loads(_f(base).read_text(encoding="utf-8"))
    except Exception:
        c = {}
    v = c.get("voice") if c.get("voice") in ("auto", "button") else "auto"
    return {"voice": v, "with_windows": with_windows()}


def _exe():
    return str(Path(sys.executable).resolve())


def with_windows():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN) as k:
            v = winreg.QueryValueEx(k, _NAME)[0]
            return "margus" in v.lower()
    except OSError:
        return False


def set_with_windows(on):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, _NAME, 0, winreg.REG_SZ, f'"{_exe()}" {AUTOSTART_FLAG}')
        else:
            try:
                winreg.DeleteValue(k, _NAME)
            except OSError:
                pass
    return with_windows()


def save(base, voice=None, with_win=None):
    c = get(base)
    if voice in ("auto", "button"):
        c["voice"] = voice
    _f(base).write_text(json.dumps({"voice": c["voice"]}), encoding="utf-8")
    if with_win is not None and bool(with_win) != c["with_windows"]:
        c["with_windows"] = set_with_windows(bool(with_win))
    return get(base)


def launched_by_windows():
    return AUTOSTART_FLAG in sys.argv


def should_autostart_voice(base):
    """Laptop ke sath khula = hamesha chalu; warna User ki pasand."""
    return launched_by_windows() or get(base)["voice"] == "auto"
