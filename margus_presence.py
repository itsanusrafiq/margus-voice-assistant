"""MARGUS EHSAAS (2026-12-10) - is lamhe laptop par kya ho raha hai. Sab Windows se, muft, laptop par.

  video   : koi app screen ko jagaye hue hai (video, presentation, call) -> SetThreadExecutionState ka
            DISPLAY_REQUIRED. Speaker ki awaaz naapne (Margus ka purana _MEDIA_AT) se zyada pakka ishara;
            dono milakar faisla hota hai.
  call    : Margus ke ilawa kaunsi app ABHI mic istemal kar rahi hai (Windows ka mic-consent record:
            LastUsedTimeStop = 0). WhatsApp / Zoom / Teams / Meet (browser) = User call par hai.
  app     : saamne wali window (process + title). Incognito / private / InPrivate ho to title chhupa.
  idle_s  : aakhri keyboard/mouse se kitne second.

Kabhi crash nahi: har hissa try me; kuch na mile to khali. Koi camera, koi network nahi.
"""
import ctypes
import os
import time
import winreg
from ctypes import wintypes

_u = ctypes.WinDLL("user32", use_last_error=True)
_k = ctypes.WinDLL("kernel32", use_last_error=True)
_p = ctypes.WinDLL("powrprof")
_u.GetForegroundWindow.restype = wintypes.HWND
_k.OpenProcess.restype = wintypes.HANDLE
_p.CallNtPowerInformation.argtypes = [ctypes.c_int, ctypes.c_void_p, wintypes.ULONG, ctypes.c_void_p, wintypes.ULONG]
_p.CallNtPowerInformation.restype = wintypes.LONG

CALL_APPS = ("whatsapp", "zoom", "teams", "skype", "discord", "telegram", "slack", "webex", "signal", "viber",
             "chrome", "msedge", "firefox", "brave", "opera", "meet")
_PRIVATE = ("incognito", "inprivate", "private browsing", "private window")
_MIC_KEY = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"


class _LII(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


def idle_seconds():
    try:
        li = _LII()
        li.cbSize = ctypes.sizeof(li)
        if _u.GetLastInputInfo(ctypes.byref(li)):
            return max(0, (_k.GetTickCount() - li.dwTime) // 1000)
    except Exception:
        pass
    return 0


def screen_kept_awake():
    """Koi app 'screen band mat karna' keh rahi hai (video/presentation/call)."""
    try:
        state = wintypes.ULONG(0)
        if _p.CallNtPowerInformation(16, None, 0, ctypes.byref(state), ctypes.sizeof(state)) == 0:
            return bool(state.value & 0x2)
    except Exception:
        pass
    return False


def _exe_of(pid):
    try:
        h = _k.OpenProcess(0x1000, False, pid)
        if not h:
            return ""
        try:
            n = wintypes.DWORD(1024)
            buf = ctypes.create_unicode_buffer(1024)
            if _k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
                return buf.value
        finally:
            _k.CloseHandle(h)
    except Exception:
        pass
    return ""


def foreground():
    """(app, title) - private window ka title kabhi nahi."""
    try:
        w = _u.GetForegroundWindow()
        if not w:
            return "", ""
        pid = wintypes.DWORD(0)
        _u.GetWindowThreadProcessId(w, ctypes.byref(pid))
        ln = _u.GetWindowTextLengthW(w)
        buf = ctypes.create_unicode_buffer(ln + 1)
        _u.GetWindowTextW(w, buf, ln + 1)
        app = os.path.splitext(os.path.basename(_exe_of(pid.value)))[0]
        title = " ".join(buf.value.split())[:70]
        if any(p in title.lower() for p in _PRIVATE):
            title = "(private window)"
        return app, title
    except Exception:
        return "", ""


def _mic_users():
    found = []

    def scan(root, packaged):
        i = 0
        while True:
            try:
                name = winreg.EnumKey(root, i)
            except OSError:
                return
            i += 1
            if name == "NonPackaged":
                continue
            try:
                with winreg.OpenKey(root, name) as k:
                    stop = winreg.QueryValueEx(k, "LastUsedTimeStop")[0]
                    start = winreg.QueryValueEx(k, "LastUsedTimeStart")[0]
            except OSError:
                continue
            if stop == 0 and start:
                app = (name.split("_", 1)[0].rsplit(".", 1)[-1] if packaged
                       else os.path.splitext(name.rsplit("#", 1)[-1])[0])
                if app and "margus" not in app.lower() and "python" not in app.lower():
                    found.append(app)

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _MIC_KEY) as root:
            scan(root, True)
            try:
                with winreg.OpenKey(root, "NonPackaged") as np_:
                    scan(np_, False)
            except OSError:
                pass
    except OSError:
        pass
    out = []
    for a in found:
        if a.lower() not in (x.lower() for x in out):
            out.append(a)
    return out[:4]


_CACHE = {"at": 0.0, "v": None}


def read(max_age=1.5):
    """Is lamhe ki halat (dict). Chhota cache - har jumle par sasta."""
    if _CACHE["v"] is not None and time.time() - _CACHE["at"] < max_age:
        return _CACHE["v"]
    app, title = foreground()
    mic = _mic_users()
    call = [m for m in mic if any(c in m.lower() for c in CALL_APPS)]
    v = {"video": screen_kept_awake(), "call": call, "mic_apps": mic, "app": app, "title": title,
         "idle_s": idle_seconds(), "at": time.time()}
    _CACHE.update(at=time.time(), v=v)
    return v


def note(v=None):
    """Live model ke liye chhota sa lamhe ka note (Roman, ek line)."""
    v = v or read()
    bits = []
    if v.get("call"):
        bits.append("User shayad CALL par hai (" + ", ".join(v["call"]) + " mic par)")
    if v.get("video"):
        bits.append("screen par VIDEO/presentation chal rahi hai")
    if v.get("app"):
        bits.append(f"saamne: {v['app']}" + (f" - {v['title']}" if v.get("title") else ""))
    if v.get("idle_s", 0) > 120:
        bits.append(f"User {v['idle_s'] // 60} min se keyboard/mouse se door")
    return "; ".join(bits)


if __name__ == "__main__":
    import json
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    v = read()
    print(json.dumps(v, ensure_ascii=False), f"({(time.time() - t0) * 1000:.0f} ms)")
    print("NOTE:", note(v))
