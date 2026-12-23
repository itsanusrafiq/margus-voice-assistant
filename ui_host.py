# -*- coding: utf-8 -*-
"""Jarvis ka chehra - apni alag software window (pywebview).

User ka hukm 2026-10-27 13:07: interface browser (Chrome --app)
ki jagah ek proper software ki tarah chale, apni alag jagah par.
Ye chhota sa host orb wali page (margus_ui.html, port 8772) ko
ek native window me kholta hai - na address bar, na browser.
Window ka title "MARGUS" hai, taskbar me apna icon ata hai.
Assistant (assistant_app.py) ise alag process me chalata hai;
ise band karne se assistant NAHI rukta (sunna/bolna app ke
andar hai), aur Chrome band karne se ab ye window NAHI marti.

BUILD 2.15 (User ka hukm 2026-10-28 ~15:06):
- Gola BILKUL CHHOTA (150px) - chhoti PNG/icon jitna. Screen
  cover nahi karega; User laptop par kaam karta rahega.
- Gola JAHAN CHHORA JAYE WAHEEN rahe - us ki jagah
  shared/orb-pos.json me yaad rehti hai, khud top-center
  wapas NAHI jata. Pehli dafa default: upar-dayen kone me.
- BAND = BAND: window saaf band ho (user ne band kiya)
  to shared/user-quit.txt par nishan lag jata hai - main
  app phir dobara NAHI kholta aur khud bhi band ho jata
  hai. Supervisor ka zabardasti kill is nishan ko NAHI
  lagata, is liye asal hang/crash par recovery chalti
  rehti hai.
"""
import os

# WebView2 ki pehli-dafa wali tayyari embedded window ko
# rok deti hai - is liye sirf --no-first-run lazmi hai
# (2026-10-27 ki parakh: is ke baghair window ka title
# "(Not Responding)" ho jata hai, is ke sath bilkul theek).
os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = \
    "--no-first-run"

import json
import sys
import threading
import time
from pathlib import Path

import webview

# FIXED PROFILE (User ka hukm 2026-10-28): WebView2 ka
# profile hamesha app folder ke andar "webview-profile"
# me rahe. Temp wala purana tareeqa har safai/deploy
# par urh jata tha, is liye location permission ka
# popup har dafa wapas aa jata tha. Ab jo choice user
# ek dafa kare (Allow ya Block) woh yaad rehti hai -
# popup sirf pehli dafa (har install par ek dafa).
if getattr(sys, "frozen", False):
    _BASE = Path(sys.executable).resolve().parent
else:
    _BASE = Path(__file__).resolve().parent
PROFILE_DIR = _BASE / "webview-profile"
SHARED = _BASE / "shared"
POS_FILE = SHARED / "orb-pos.json"
QUIT_FILE = SHARED / "user-quit.txt"

# UI STORM FIX (2026-10-28, User ki instruction par):
# pywebview ki internal logging is machine par ek hi
# recursion error ko baar baar bohat bade messages me
# likhti thi (console.log 7MB+ ho gaya) - ye UI thread
# ko bhari karke window ko "(Not Responding)" kar
# deti thi, khaas taur par kisi click ke waqt. Is liye
# pywebview ka logger bilkul band kar diya hai.
import logging
logging.getLogger("pywebview").setLevel(logging.CRITICAL)
logging.getLogger("pywebview").handlers = []

# SABAK (2026-10-27, parakh se sabit): WEBVIEW2 ke diet flags
# (--disable-gpu waghera) is machine par window ko hang kar
# dete hain - title me (Not Responding) aa jata hai, halanke
# page chalti rehti hai. Flags MAT lagao. CPU ki bachat page
# ke apne halke animation plan se hoti hai.

URL = "http://127.0.0.1:8772/margus_ui.html"
SIZE = 118

# NOTCH MINI (User ka hukm 2026-11-12 ~18:47): mini ab
# gola nahi - screen ke upar beech me latka hua NOTCH
# pill hai (Desktop Presence jesa, jo User ne
# khud reference diya tha). Hover par thoda bara hota
# hai (Dynamic Island andaaz); poora pill ek click par
# full window wapas kholta hai. Size PHYSICAL px me
# hain - Win32 SetWindowPos inhi par chalta hai (ye
# process DPI-aware hai: full rect 1920x1080 sabit).
NOTCH_W, NOTCH_H = 250, 40      # 2026-12-14 User: "notch bilkul chhoti - sirf naam, mic, halat" (pehle 460x64)
NOTCH_W2, NOTCH_H2 = 250, 40    # hover par bhi wahi - ab bari nahi hoti
NOTCH_Y = 0                     # top kinare se chipka


def _ledger(msg):
    """UI ke aham waqiyat ka record (shared/ui-ledger.log) -
    tashkhees ke liye (pehle saboot, phir ilaj). Kabhi fail
    ho to bhi UI ko rokna nahi."""
    try:
        SHARED.mkdir(parents=True, exist_ok=True)
        with open(SHARED / "ui-ledger.log", "a",
                  encoding="utf-8") as fh:
            fh.write(time.strftime("%Y-%m-%d %H:%M:%S ")
                     + str(msg) + "\n")
    except Exception:
        pass


def _screen_w():
    try:
        import ctypes
        return ctypes.windll.user32.GetSystemMetrics(0)
    except Exception:
        return 1920


def _default_pos():
    """Pehli dafa: upar-dayen kone me, kinare se thoda hat kar."""
    return (max(0, _screen_w() - SIZE - 14), 12)


def _load_pos():
    try:
        d = json.loads(POS_FILE.read_text(encoding="utf-8"))
        x, y = int(d["x"]), int(d["y"])
        sw = _screen_w()
        if -20 <= x <= sw - 40 and -10 <= y <= 1200:
            return (x, y)
    except Exception:
        pass
    return _default_pos()


def _save_pos(x, y):
    try:
        SHARED.mkdir(parents=True, exist_ok=True)
        POS_FILE.write_text(json.dumps({"x": int(x), "y": int(y)}),
                            encoding="utf-8")
    except Exception:
        pass


def _my_hwnd():
    """Apni hi window ka handle - TITLE se nahi, apni
    process id se dhoondo (title wala rasta is machine
    par naqabil-e-bharosa sabit hua - region kabhi laga
    hi nahi, is liye box dikhta raha). Sab se bari
    visible window hi asal chehra hai."""
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        me = os.getpid()
        found = []
        WNDENUMPROC = ctypes.WINFUNCTYPE(
            wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def _cb(hwnd, lparam):
            try:
                pid = wintypes.DWORD()
                u.GetWindowThreadProcessId(
                    hwnd, ctypes.byref(pid))
                if pid.value == me and u.IsWindowVisible(
                        hwnd):
                    r = wintypes.RECT()
                    u.GetWindowRect(hwnd, ctypes.byref(r))
                    area = (r.right - r.left) * (
                        r.bottom - r.top)
                    if area > 1000:
                        found.append((area, hwnd))
            except Exception:
                pass
            return True

        u.EnumWindows(WNDENUMPROC(_cb), 0)
        if found:
            found.sort(reverse=True)
            return found[0][1]
    except Exception:
        pass
    return None


_WIN = None


def _off_gui():
    """True jab hum window ke apne thread par NAHI hain.
    RACE FIX 2026-11-29 (round 2): pehle .NET ka InvokeRequired dekhte
    thay - lekin window ka handle abhi na bana ho to wo False deta hai
    aur kaam peeche wale thread se chal kar phir deadlock ho jata tha.
    pywebview (winforms) window ko HAMESHA Python ke main thread par
    chalata hai, is liye seedha thread ki pehchan dekho - .NET ko
    chhoona hi nahi."""
    # ROUND 3 (2026-11-29, stack dump se SABIT): pywebview window ko
    # main thread par NAHI, apne alag STA thread par chalata hai - is
    # liye 'main thread' wali pehchan ghalat thi (window ka apna thread
    # khud ko 'bahar' samajh kar ruk jata tha). Sahi raasta: handle ban
    # jaye to .NET ka InvokeRequired (handle ke baad bharosemand); handle
    # na ho to 'bahar' maano (pehle handle ka intezaar hoga).
    try:
        n = _WIN.native if _WIN is not None else None
        if n is None or not n.IsHandleCreated:
            return True
        return bool(n.InvokeRequired)
    except Exception:
        return True


def _wait_handle(timeout=8.0):
    """Window ka .NET handle banne tak ruko (peeche wale thread se
    IsHandleCreated parhna mehfooz hai). True = handle tayyar."""
    end = time.time() + timeout
    while time.time() < end:
        try:
            n = _WIN.native if _WIN is not None else None
            if n is not None and n.IsHandleCreated:
                return True
        except Exception:
            pass
        time.sleep(0.1)
    return False


def _gui(fn):
    """HANG FIX 2026-11-29: webview.start() ka callback aur js_api
    calls ALAG thread par chalte hain. Wahan se .NET window ko
    chhoona (maximize, on_top, ShowInTaskbar, CoreWebView2) GIL ke
    sath deadlock karta tha - 'Margus.exe is not responding'. Ab
    .NET wala har kaam BeginInvoke se window ke apne thread par
    jata hai, aur hum intezaar NAHI karte."""
    if _off_gui():
        if not _wait_handle():
            return False   # handle hi nahi bana - chhoona khatarnak, chhor do
        try:
            from System import Action
            _WIN.native.BeginInvoke(Action(fn))
            return True
        except Exception:
            return False   # GUI thread par na bhej sake to chhor do - yahan se chhoona hi deadlock hai
    try:
        fn()
        return True
    except Exception:
        return False


def _win_async(cmd=None, topmost=None):
    """Win32 ke NON-BLOCKING raste: ShowWindowAsync aur
    SetWindowPos(SWP_ASYNCWINDOWPOS). Kisi thread ko rokte nahi."""
    try:
        import ctypes
        u = ctypes.windll.user32
        hwnd = _my_hwnd()
        if not hwnd:
            return False
        if topmost is not None:
            # HWND_TOPMOST=-1 / HWND_NOTOPMOST=-2;
            # NOSIZE|NOMOVE|NOACTIVATE|ASYNCWINDOWPOS
            u.SetWindowPos(hwnd, ctypes.c_void_p(-1 if topmost else -2), 0, 0, 0, 0,
                           0x0001 | 0x0002 | 0x0010 | 0x4000)
        if cmd is not None:
            u.ShowWindowAsync(hwnd, cmd)
        return True
    except Exception:
        return False
_REGION_STATE = [None]


def _form_hwnd():
    """pywebview ki asal Form ka handle - sab se pakka
    rasta. Na mile to None."""
    try:
        w = _WIN
        if w is not None and getattr(w, "native", None) \
                is not None:
            h = w.native.Handle
            try:
                return int(h.ToInt64())
            except Exception:
                return int(h)
    except Exception:
        pass
    return None


def _notch_rect(big):
    """NOTCH MINI: mini window ki asal jagah/size -
    screen ke upar beech me, top kinare se chipka hua
    pill. big=True hover wali bari surat. (x, y, w, h)
    PHYSICAL px me."""
    sw = _screen_w()
    if big:
        w, h = NOTCH_W2, NOTCH_H2
    else:
        w, h = NOTCH_W, NOTCH_H
    return (max(0, (sw - w) // 2), NOTCH_Y, w, h)


def _fix_notch_rect(hwnd, big):
    """Notch window ko Win32 se seedha karo: size/jagah
    bilkul _notch_rect wali. Sirf tab haath lagata hai
    jab rect asal me ghalat ho - aam surat me har 2s
    wali parakh khamosh rehti hai. Return: True agar
    window ko hilaya gaya ho."""
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        r = wintypes.RECT()
        if not u.GetWindowRect(hwnd, ctypes.byref(r)):
            return False
        x, y, w, h = _notch_rect(big)
        if (r.left, r.top, r.right - r.left,
                r.bottom - r.top) != (x, y, w, h):
            u.SetWindowPos(hwnd, None, x, y, w, h,
                           0x0004 | 0x0010)
            return True
    except Exception:
        pass
    return False


def _unlock_min_size():
    """Form ki MinimumSize khol do: pywebview is
    machine par window ki min size 300x150 bandh deta
    hai (WM_GETMINMAXINFO se sabit) - is liye koi bhi
    resize 150x150 nahi ho pata tha, gola hamesha
    300x150 ka dabba raha. .NET se seedha 10x10 kar do,
    phir Win32 ka size fix asal me lagega."""
    if _off_gui():  # HANG FIX 2026-11-29: .NET sirf window ke thread par
        _gui(lambda: _unlock_min_size())
        return
    try:
        w = _WIN
        if w is not None and getattr(w, "native", None) \
                is not None:
            from System.Drawing import Size
            w.native.MinimumSize = Size(10, 10)
    except Exception:
        pass


def _set_round_region(on, shape="ellipse"):
    """GOLA = GOLA (User ka hukm 2026-10-28 ~15:33): mini
    mode me window ko GOL kaat do - box gayab, desktop
    par sirf round gola dikhega, aur gole ke bahar ke
    click neeche wali window ko jayenge. Full mode me
    katai hata do (poora rectangle).
    MARGUS BUILD (2026-10-28): katai ab WinForms ke apne
    Region se hoti hai (.NET GraphicsPath ellipse ->
    form.Region) - Win32 SetWindowRgn is machine par
    region register to kar deta tha lekin DWM usay
    visuals me laagu NAHI karta tha (gola hamesha dabbe
    me dikha). .NET wala rasta phir bhi fail ho to
    purana Win32 rasta fallback hai.
    BUILD 3.1 FIX: region SIRF tab lagao jab mode/size
    badla ho (change-only). Pehle har 2s naya Region
    bana kar purana Dispose hota tha - UI thread ke
    paint se takra kar --ui process hi mar jata tha
    (har 1-3 min supervisor relaunch). Ab na Dispose
    hai, na baar baar ki chhed-chhad.
    NOTE: transparent=True wala tajurba is machine par
    FAIL hua (poori window hi gayab ho gayi) - is liye
    gola region + dark disc se banta hai, alpha se
    nahi."""
    if _off_gui():  # HANG FIX 2026-11-29: .NET sirf window ke thread par
        _gui(lambda: _set_round_region(on, shape))
        return
    # --- change-only gate ---
    try:
        w = _WIN
        form = None
        if w is not None:
            form = getattr(w, "native", None)
        if form is not None:
            cw = int(form.ClientSize.Width)
            ch = int(form.ClientSize.Height)
        else:
            cw = ch = 0
    except Exception:
        cw = ch = 0
    state = (bool(on), cw, ch, shape)
    if _REGION_STATE[0] == state:
        return
    # --- pehla rasta: .NET form.Region ---
    try:
        if form is not None:
            if not on:
                form.Region = None
                _REGION_STATE[0] = state
                return
            if cw > 0 and ch > 0:
                from System.Drawing import Region
                from System.Drawing.Drawing2D import \
                    GraphicsPath
                path = GraphicsPath()
                if shape == "pill":
                    # NOTCH: gol konon wala mustateel
                    # (Dynamic Island jesa pill)
                    rad = max(10, min(30, ch // 2))
                    d = rad * 2
                    path.AddArc(0, 0, d, d, 180, 90)
                    path.AddArc(cw - d, 0, d, d, 270, 90)
                    path.AddArc(cw - d, ch - d, d, d, 0, 90)
                    path.AddArc(0, ch - d, d, d, 90, 90)
                    path.CloseFigure()
                else:
                    path.AddEllipse(0, 0, cw, ch)
                form.Region = Region(path)
                _REGION_STATE[0] = state
                return
    except Exception:
        pass
    # --- fallback: purana Win32 rasta ---
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        hwnd = _my_hwnd()
        if not hwnd:
            return
        if not on:
            u.SetWindowRgn(hwnd, None, True)
            _REGION_STATE[0] = state
            return
        r = wintypes.RECT()
        u.GetWindowRect(hwnd, ctypes.byref(r))
        w = r.right - r.left
        h = r.bottom - r.top
        if w > 0 and h > 0:
            if shape == "pill":
                rgn = ctypes.windll.gdi32.CreateRoundRectRgn(
                    0, 0, w + 1, h + 1, 56, 56)
            else:
                rgn = ctypes.windll.gdi32.CreateEllipticRgn(
                    0, 0, w + 1, h + 1)
            u.SetWindowRgn(hwnd, rgn, True)
            _REGION_STATE[0] = state
    except Exception:
        pass


def _mark_user_quit():
    try:
        SHARED.mkdir(parents=True, exist_ok=True)
        QUIT_FILE.write_text(str(time.time()), encoding="utf-8")
    except Exception:
        pass


class Api:
    """Page se window control. FLOAT MODE (2.15): Margus aam
    tor par ek CHHOTA sa gola bankar rehta hai - jahan
    User use chhor de, waheen. Orb par click = full
    screen; MINI button = wapas chhota gola (usi jagah)."""

    def __init__(self):
        self._win = None
        self.mode = "mini"
        self._mode_at = time.time()
        self.mini_big = False
        self.mini_at = 0.0
        self.hover_at = 0.0

    def mini(self):
        # NOTCH MINI (2026-11-12): gola khatam - mini ab
        # screen ke upar beech me latka NOTCH pill hai.
        # Jagah FIXED hai (top-centre); purani orb-pos
        # wali azaadi is mode me nahi rahi (hukm yahi
        # hai: camera ke neeche, beech me latka hua).
        if self.mode in ("full", "windowed"):
            _save_big_pref(self.mode)        # 2026-12-09: wapas wahi size jo User ne chhora tha
        self.mode = "mini"
        self._mode_at = time.time()
        self.mini_big = False
        _ledger("mini() called - notch")
        self.mini_at = time.time()
        try:
            import ctypes
            hwnd = _my_hwnd()
            if hwnd:
                # maximized halat se pehle bahar niklo,
                # warna resize adha adhoora rehta hai
                ctypes.windll.user32.ShowWindow(hwnd, 9)
        except Exception:
            pass
        _win_async(topmost=True)  # HANG FIX 2026-11-29
        _unlock_min_size()
        try:
            import ctypes
            hwnd = _my_hwnd()
            if hwnd:
                x, y, w, h = _notch_rect(False)
                ctypes.windll.user32.SetWindowPos(
                    hwnd, None, x, y, w, h, 0x0004 | 0x0010)
                _ledger("notch rect %dx%d @%d,%d"
                        % (w, h, x, y))
        except Exception:
            pass
        _REGION_STATE[0] = None
        _set_round_region(True, "pill")

    def mini_hover(self, big):
        """Page hover par bulati hai: notch pill thoda
        bara (Dynamic Island andaaz) ya wapas chhota.
        Sirf mini mode me; size Win32 se seedha lagta
        hai aur region bhi naye size par ban jata hai."""
        try:
            if self.mode != "mini":
                return
            big = bool(big)
            if big == self.mini_big:
                return
            # HANG FIX (2026-11-12 mini round 2): hover
            # tabdeeli par pabandiyan - mini me ghusne ke
            # pehle 1.0s hover nazar-andaz (shrink hote
            # waqt cursor ke neeche se jhoota mouseenter
            # aata hai), aur do tabdeeliyon ke beech kam
            # az kam 0.7s. Har tabdeeli ek Win32 resize +
            # region set hai; tez ulta-seedha hi UI hang
            # ki jad ki sab se mazboot nishani hai.
            _now = time.time()
            if _now - getattr(self, "mini_at", 0) < 1.0:
                return
            if _now - getattr(self, "hover_at", 0) < 0.7:
                return
            self.hover_at = _now
            self.mini_big = big
            _ledger("mini_hover big=%s" % big)
            import ctypes
            hwnd = _my_hwnd()
            if hwnd:
                x, y, w, h = _notch_rect(big)
                ctypes.windll.user32.SetWindowPos(
                    hwnd, None, x, y, w, h, 0x0004 | 0x0010)
            _set_round_region(True, "pill")
        except Exception:
            pass

    def full(self):
        self.mode = "full"
        self._mode_at = time.time()
        self.mini_big = False
        _ledger("full() called")
        _REGION_STATE[0] = None
        _set_round_region(False)
        # HANG FIX 2026-11-29: pywebview ka on_top/maximize is thread
        # se deadlock karta tha - ab sirf non-blocking Win32.
        _win_async(topmost=False)
        # 2026-12-09: User aakhri dafa aam (chhoti) window me tha to wahi wapas
        if _big_pref() == "windowed":
            try:
                import ctypes
                u = ctypes.windll.user32
                hwnd = _my_hwnd()
                if hwnd:
                    u.ShowWindow(hwnd, 9)
                    x, y, w, h = _windowed_rect()
                    u.SetWindowPos(hwnd, None, x, y, w, h, 0x0004 | 0x0010)
                    self.mode = "windowed"
                    self._mode_at = time.time()
                    _ledger("full(): User ki pasand - windowed %dx%d" % (w, h))
                    return
            except Exception:
                pass
        # BUILD 3.1: pywebview ka maximize is machine par
        # chup chaap fail ho jata tha (window 150x150 hi
        # rehti thi, sirf on_top gir jata tha). Win32 se
        # zabardasti maximize karo; wo bhi na ho to
        # SetWindowPos se poori screen par phaila do.
        try:
            import ctypes
            from ctypes import wintypes
            u = ctypes.windll.user32
            hwnd = _my_hwnd()
            if hwnd:
                u.ShowWindowAsync(hwnd, 3)
                time.sleep(0.4)
                try:
                    _L, _T, _R, _B = _work_area()       # 2026-12-09: taskbar na dhaanke
                    u.SetWindowPos(hwnd, None, _L, _T, _R - _L, _B - _T, 0x0004 | 0x0010)
                    time.sleep(0.1)
                except Exception:
                    pass
                r = wintypes.RECT()
                u.GetWindowRect(hwnd, ctypes.byref(r))
                _ledger("full rect after maximize: %dx%d"
                        % (r.right - r.left, r.bottom - r.top))
                if (r.right - r.left) < 600:
                    sw = u.GetSystemMetrics(0)
                    sh = u.GetSystemMetrics(1)
                    u.SetWindowPos(hwnd, None, 0, 0, sw,
                                   sh - 48, 0x0004 | 0x0010 | 0x4000)
                    time.sleep(0.3)
                    u.GetWindowRect(hwnd, ctypes.byref(r))
                    _ledger("full rect after SetWindowPos: "
                            "%dx%d" % (r.right - r.left,
                                       r.bottom - r.top))
        except Exception:
            pass

    def quit(self):
        """Page ke BAND KARO button se: nishan lagao aur
        window band karo - main app bhi band ho jayega."""
        _mark_user_quit()
        try:
            # HANG FIX 2026-11-29: .NET destroy() peeche ke thread se
            # nahi - Win32 WM_CLOSE post karo (non-blocking).
            import ctypes
            hwnd = _my_hwnd()
            if hwnd:
                ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)
            else:
                self._win.destroy()
        except Exception:
            pass

    def winmin(self):
        """MINIMIZE (User ka hukm 2026-11-01): window
        taskbar me jayegi - aam software ki tarah. Taskbar
        ke icon par click karne se wapas ayegi."""
        _ledger("winmin() called")
        _win_async(cmd=6)  # SW_MINIMIZE, non-blocking (HANG FIX 2026-11-29)

    def winmax(self):
        """SIZE TOGGLE (User ka hukm 2026-11-02): window
        fullscreen hai to aam size ki window banao, aam
        window hai to wapas fullscreen kar do. Upar wale
        buttons (— minimize, ✕ close) ke sath naya button
        isi ko bulata hai - pehle ye option hi nahi tha,
        window har waqt poori screen par phaili rehti thi."""
        _ledger("winmax() called")
        try:
            import ctypes
            u = ctypes.windll.user32
            hwnd = _my_hwnd()
            if not hwnd:
                return
            if self.mode == "windowed":
                _save_big_pref("full")
                self.full()
                return
            _save_big_pref("windowed")
            u.ShowWindow(hwnd, 9)  # SW_RESTORE
            x, y, w, h = _windowed_rect()
            u.SetWindowPos(hwnd, None, x, y, w, h,
                           0x0004 | 0x0010)
            self.mode = "windowed"
            self._mode_at = time.time()
            _ledger("winmax: windowed %dx%d @%d,%d" % (w, h, x, y))
        except Exception:
            pass

    # 2026-12-09 (User: "apps ki tarah upar line nahi, chhota-bara sahi nahi hota"):
    # frameless window ko Windows ka APNA move/resize loop - snap, Win+arrow sab chalta hai.
    # PostMessage = non-blocking (HANG FIX wala usool), .NET ko nahi chhoota.
    def win_mode(self):
        return self.mode

    def drag_start(self, ox=0, oy=0):
        try:
            import ctypes
            from ctypes import wintypes
            if self.mode not in ("full", "windowed"):
                return
            u = ctypes.windll.user32
            hwnd = _my_hwnd()
            if not hwnd:
                return
            if self.mode == "full":
                # bari window ko ghaseeto = Windows ki tarah pehle aam size, cursor ke neeche
                pt = wintypes.POINT()
                u.GetCursorPos(ctypes.byref(pt))
                r = wintypes.RECT()
                u.GetWindowRect(hwnd, ctypes.byref(r))
                rel = (pt.x - r.left) / float(max(1, r.right - r.left))
                _x, _y, w, h = _windowed_rect()
                u.ShowWindow(hwnd, 9)
                u.SetWindowPos(hwnd, None, int(pt.x - w * rel), max(0, pt.y - 22), w, h, 0x0004 | 0x0010)
                self.mode = "windowed"
                self._mode_at = time.time()
                _save_big_pref("windowed")
                ox = oy = 0                       # nayi jagah cursor ke neeche - purani jagah bekaar
            # Frameless par SC_DRAGMOVE bhi nahi chalta - khud ghaseeto (button daba rahe tab tak)
            if _RESIZING[0]:
                return
            _RESIZING[0] = True
            threading.Thread(target=_manual_move, args=(self, int(ox or 0), int(oy or 0)), daemon=True).start()
        except Exception as e:
            _ledger("drag_start fail: " + repr(e)[:80])

    def resize_start(self, edge):
        try:
            import ctypes
            code = {"w": 1, "e": 2, "n": 3, "nw": 4, "ne": 5, "s": 6, "sw": 7, "se": 8}.get(str(edge))
            if self.mode != "windowed" or not code:
                return
            # Frameless window par Windows ka SC_SIZE nahi chalta (WS_THICKFRAME nahi) - is liye
            # khud: button daba rahe tab tak cursor ke sath rect badlo (~60 fps).
            if _RESIZING[0]:
                return
            _RESIZING[0] = True
            threading.Thread(target=_manual_resize, args=(str(edge),), daemon=True).start()
        except Exception as e:
            _ledger("resize_start fail: " + repr(e)[:80])


WIN_MIN_CSS = (740, 500)        # is se chhoti window me upar ki patti/khaane tang ho jate hain
WIN_DEF_CSS = (1120, 720)


def _scale():
    try:
        import ctypes
        h = _my_hwnd()
        d = ctypes.windll.user32.GetDpiForWindow(h) if h else 0
        return (d or 96) / 96.0
    except Exception:
        return 1.0


def _min_wh():
    k = _scale()
    return int(WIN_MIN_CSS[0] * k), int(WIN_MIN_CSS[1] * k)


_RESIZING = [False]


def _manual_resize(edge):
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    try:
        hwnd = _my_hwnd()
        if not hwnd:
            return
        r0 = wintypes.RECT()
        u.GetWindowRect(hwnd, ctypes.byref(r0))
        p0 = wintypes.POINT()
        u.GetCursorPos(ctypes.byref(p0))
        mw, mh = _min_wh()
        L, T, R, B = _work_area()
        last = None
        t_end = time.time() + 120
        while (u.GetAsyncKeyState(0x01) & 0x8000) and time.time() < t_end:
            p = wintypes.POINT()
            u.GetCursorPos(ctypes.byref(p))
            dx, dy = p.x - p0.x, p.y - p0.y
            l, t, r, b = r0.left, r0.top, r0.right, r0.bottom
            if "w" in edge:
                l = min(r0.right - mw, r0.left + dx)
            if "e" in edge:
                r = max(r0.left + mw, r0.right + dx)
            if "n" in edge:
                t = max(T, min(r0.bottom - mh, r0.top + dy))
            if "s" in edge:
                b = max(r0.top + mh, r0.bottom + dy)
            cur = (l, t, r, b)
            if cur != last:
                last = cur
                u.SetWindowPos(hwnd, None, l, t, r - l, b - t, 0x0004 | 0x0010)   # NOZORDER|NOACTIVATE
            time.sleep(0.016)
        if last:
            _save_windowed_rect(last[0], last[1], last[2] - last[0], last[3] - last[1])
            _ledger("resize %s -> %dx%d" % (edge, last[2] - last[0], last[3] - last[1]))
    except Exception as e:
        _ledger("manual resize fail: " + repr(e)[:80])
    finally:
        _RESIZING[0] = False


_SNAP_PREV = [None]


def _manual_move(api, ox=0, oy=0):
    """Patti pakar kar ghaseetna + Windows jaisa snap: upar = poori screen, baen/daaen kinara = aadhi."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    try:
        hwnd = _my_hwnd()
        if not hwnd:
            return
        r0 = wintypes.RECT()
        u.GetWindowRect(hwnd, ctypes.byref(r0))
        p0 = wintypes.POINT()
        u.GetCursorPos(ctypes.byref(p0))
        # asal pakarne ki jagah (page ne mouse-down ki screen jagah bheji) - der ka farq na pade
        if ox or oy:
            if abs(p0.x - ox) < 80 and abs(p0.y - oy) < 80:
                p0.x, p0.y = ox, oy
        w, h = r0.right - r0.left, r0.bottom - r0.top
        L, T, R, B = _work_area()
        ps = _SNAP_PREV[0]
        if ps and (r0.top, r0.bottom) == (T, B) and w == (R - L) // 2:
            # aadhi screen se bahar = snap se pehle wala size wapas (Windows jaisa), cursor ke neeche
            rel = (p0.x - r0.left) / float(max(1, w))
            w, h = ps
            nx, ny = int(p0.x - w * rel), max(T, p0.y - 22)
            u.SetWindowPos(hwnd, None, nx, ny, w, h, 0x0004 | 0x0010)
            r0.left, r0.top = nx, ny
            _SNAP_PREV[0] = None
        last, p = None, p0
        t_end = time.time() + 120
        while (u.GetAsyncKeyState(0x01) & 0x8000) and time.time() < t_end:
            p = wintypes.POINT()
            u.GetCursorPos(ctypes.byref(p))
            x = r0.left + (p.x - p0.x)
            y = max(T, r0.top + (p.y - p0.y))          # patti screen ke upar se bahar na jaye
            if (x, y) != last:
                last = (x, y)
                u.SetWindowPos(hwnd, None, x, y, 0, 0, 0x0001 | 0x0004 | 0x0010)   # NOSIZE
            time.sleep(0.016)
        if p.y <= T + 1:
            api.winmax() if api.mode == "windowed" else None        # upar le gaye = bari
            _ledger("snap: top -> full")
        elif p.x <= L + 1 or p.x >= R - 2:
            half = (R - L) // 2
            _SNAP_PREV[0] = (w, h)
            nx = L if p.x <= L + 1 else L + half
            u.SetWindowPos(hwnd, None, nx, T, half, B - T, 0x0004 | 0x0010)
            _ledger("snap: %s half" % ("left" if nx == L else "right"))
        elif last:
            _save_windowed_rect(last[0], last[1], w, h)
    except Exception as e:
        _ledger("manual move fail: " + repr(e)[:80])
    finally:
        _RESIZING[0] = False


def _rect_file():
    try:
        return _BASE / "shared" / "window-rect.json"
    except Exception:
        return None


def _work_area():
    import ctypes
    from ctypes import wintypes
    r = wintypes.RECT()
    try:
        ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(r), 0)   # SPI_GETWORKAREA
        return r.left, r.top, r.right, r.bottom
    except Exception:
        u = ctypes.windll.user32
        return 0, 0, u.GetSystemMetrics(0), u.GetSystemMetrics(1) - 48


def _windowed_rect():
    """Aam window ka size/jagah: pichhli dafa jo User ne banaya (yaad), warna beech me 1180x740.
    Hamesha screen ke andar (doosri screen hat gayi ho to bhi)."""
    L, T, R, B = _work_area()
    sw, sh = R - L, B - T
    x = y = None
    k = _scale()
    w, h = int(WIN_DEF_CSS[0] * k), int(WIN_DEF_CSS[1] * k)
    mw, mh = _min_wh()
    try:
        f = _rect_file()
        if f and f.exists():
            d = json.loads(f.read_text(encoding="utf-8"))
            if "w" in d:
                x, y, w, h = int(d["x"]), int(d["y"]), int(d["w"]), int(d["h"])
    except Exception:
        x = y = None
    w = max(min(mw, sw), min(w, sw))
    h = max(min(mh, sh), min(h, sh))
    if x is None or x < L - w + 120 or x > R - 120 or y < T or y > B - 60:
        x, y = L + (sw - w) // 2, T + max(0, (sh - h) // 2 - 24)
    return x, y, w, h


def _rect_data():
    try:
        f = _rect_file()
        return json.loads(f.read_text(encoding="utf-8")) if f and f.exists() else {}
    except Exception:
        return {}


def _write_rect_data(d):
    try:
        f = _rect_file()
        if f:
            f.write_text(json.dumps(d), encoding="utf-8")
    except Exception:
        pass


def _save_windowed_rect(x, y, w, h):
    d = _rect_data()
    d.update({"x": x, "y": y, "w": w, "h": h})
    _write_rect_data(d)


def _big_pref():
    return _rect_data().get("big", "full")


def _save_big_pref(mode):
    d = _rect_data()
    d["big"] = mode
    _write_rect_data(d)


def _windowed_watch(api, hwnd, last):
    """Aam window: size/jagah yaad rakho, had se chhoti na ho, aur snap/Win+Up se bari
    hui to mode 'full' (aur ulta) - taake button ka nishan sahi rahe."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    if time.time() - getattr(api, "_mode_at", 0) < 4:
        return                           # abhi mode badla - window ko jagah lene do
    zoomed = bool(u.IsZoomed(hwnd))
    r = wintypes.RECT()
    u.GetWindowRect(hwnd, ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    L, T, R, B = _work_area()
    WIN_MIN_W, WIN_MIN_H = _min_wh()
    if zoomed and (r.left, r.top, r.right, r.bottom) != (L, T, R, B) and not (u.GetKeyState(0x01) & 0x8000):
        u.SetWindowPos(hwnd, None, L, T, R - L, B - T, 0x0004 | 0x0010)   # bari = taskbar ke upar tak
        return
    if api.mode == "windowed":
        if zoomed:
            api.mode = "full"
            api._mode_at = time.time()
            _save_big_pref("full")
            return
        if (w < WIN_MIN_W or h < WIN_MIN_H) and not (u.GetKeyState(0x01) & 0x8000):
            u.SetWindowPos(hwnd, None, 0, 0, max(w, WIN_MIN_W), max(h, WIN_MIN_H), 0x0002 | 0x0004 | 0x0010)
            return
        cur = (r.left, r.top, w, h)
        if cur != last[0] and not (u.GetKeyState(0x01) & 0x8000):
            last[0] = cur
            _save_windowed_rect(*cur)
    elif (api.mode == "full" and not zoomed and w < (R - L) * 0.9 and h < (B - T) * 0.9
          and w >= _min_wh()[0] and h >= _min_wh()[1]):
        api.mode = "windowed"            # Win+Down / snap se chhoti hui
        api._mode_at = time.time()
        _save_big_pref("windowed")


def _pos_tracker(api):
    """Har 2s: mini mode me window ki asal jagah dekho;
    badli ho (User ne ghaseeta ho) to yaad kar lo. Full
    mode me jagah save NAHI hoti. Ye thread sirf file
    likhta hai - window ko kabhi hilata NAHI."""
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    last = [None]
    time.sleep(3)
    while True:
        try:
            if api.mode == "mini":
                # NOTCH (2026-11-12): jagah FIXED hai
                # (top-centre) - ghaseetna/yaad karna
                # nahi. Sirf ye parakh: rect agar notch
                # wali surat me na ho (kisi ne hila diya
                # ho, ya hover size atak gaya ho) to
                # wapas seedha kar do. .NET helpers is
                # thread se bilkul nahi (neeche dekho).
                hwnd = _my_hwnd()
                if hwnd:
                    # HANG FIX (2026-11-12 mini round 2):
                    # is background thread se .NET helpers
                    # KABHI nahi - 2026-11-07 audit me yahi
                    # pattern UI hang ki ek wajah sabit
                    # hua tha. Sirf Win32 rect seedha
                    # karo; region sirf API raste se
                    # banta hai (mini/mini_hover/full).
                    _fix_notch_rect(hwnd, api.mini_big)
            elif api.mode in ("windowed", "full"):
                hwnd = _my_hwnd()
                if hwnd:
                    _windowed_watch(api, hwnd, last)
        except Exception:
            pass
        time.sleep(1 if api.mode in ("windowed", "full") else 2)


# Build Z (2026-11-01): WebView2 IJAAZAT (permission) hook.
# Bina handler ke WebView2 page ki camera/mic request ko
# default DENY kar deta hai - gesture camera is liye
# "CAMERA NAHI MILA" deta tha (page tak pohanch hi nahi
# hoti thi). Ab camera + mic ke liye Allow milega, aur
# hook lagne ka saboot shared/perm-hook.txt me likhega.
_PERM_HANDLER = [None]


def _on_media_permission(sender, args):
    try:
        from Microsoft.Web.WebView2.Core import (
            CoreWebView2PermissionKind as _K,
            CoreWebView2PermissionState as _S)
        if args.PermissionKind in (_K.Camera, _K.Microphone):
            args.State = _S.Allow
    except Exception:
        pass


def _find_webview_control(ctrl, depth=0):
    try:
        if depth > 6:
            return None
        for i in range(ctrl.Controls.Count):
            c = ctrl.Controls[i]
            try:
                if "WebView2" in c.GetType().FullName:
                    return c
            except Exception:
                pass
            r = _find_webview_control(c, depth + 1)
            if r is not None:
                return r
    except Exception:
        return None
    return None


_PERM_REFS = []


def _perm_note(txt):
    try:
        (SHARED / "perm-hook.txt").write_text(
            txt + " " + time.strftime("%H:%M:%S"),
            encoding="utf-8")
    except Exception:
        pass


def _hook_permissions(win):
    """GUI thread par chalega (webview.start ka callback) -
    Build AA: pehle ye kaam ek alag thread se hota tha aur
    window ka UI thread phans jata tha (Not Responding).
    Ab koi dusra thread native window ko haath NAHI
    lagayega; hook ya to foran lagega, ya WebView2 ke
    tayyar hote hi (InitializationCompleted par)."""
    try:
        native = win.native
        if native is None:
            return "nonative"
        wv = _find_webview_control(native)
        if wv is None:
            return "nocontrol"
        core = None
        try:
            core = wv.CoreWebView2
        except Exception:
            core = None
        if core is not None:
            core.PermissionRequested += _on_media_permission
            _PERM_REFS.append(_on_media_permission)
            _perm_note("HOOKED direct")
            return "hooked"

        def _on_init(sender, args):
            try:
                c2 = wv.CoreWebView2
                if c2 is not None:
                    c2.PermissionRequested += \
                        _on_media_permission
                    _PERM_REFS.append(_on_media_permission)
                    _perm_note("HOOKED on-init")
                    _ledger("perm hook: on-init Allow")
            except Exception as exc:
                _perm_note("INITFAIL " + repr(exc)[:100])

        _PERM_REFS.append(_on_init)
        wv.CoreWebView2InitializationCompleted += _on_init
        # Build AB: event kabhi kabhi pehle hi guzar chuka
        # hota hai (event phir kabhi nahi aata) - is liye
        # GUI thread par hi ek halka WinForms Timer bhi
        # laga do: har 1.5s core ko dekho, milte hi hook
        # lagao aur ruk jao. Koi dusra thread NAHI.
        try:
            from System.Windows.Forms import Timer as _FTimer
            _tmr = _FTimer()
            _tmr.Interval = 1500
            _state = {"n": 0}

            def _tick(sender, args):
                try:
                    _state["n"] += 1
                    c3 = wv.CoreWebView2
                    if c3 is not None:
                        c3.PermissionRequested += \
                            _on_media_permission
                        _PERM_REFS.append(_on_media_permission)
                        _perm_note("HOOKED timer")
                        _ledger("perm hook: timer Allow")
                        _tmr.Stop()
                    elif _state["n"] > 20:
                        _tmr.Stop()
                        _perm_note("TIMEOUT core nahi mila")
                except Exception:
                    if _state["n"] > 20:
                        _tmr.Stop()

            _tmr.Tick += _tick
            _PERM_REFS.append(_tick)
            _PERM_REFS.append(_tmr)
            _tmr.Start()
        except Exception:
            pass
        return "init-hooked+timer"
    except Exception as exc:
        return "ERR " + repr(exc)[:100]


def _boot_full(api):
    """START = FULL INTERFACE (User ka hukm 2026-10-28): chhota
    gola abhi ke liye band - Margus khulte hi BADA interface
    ayega, jaise pehle tha, har cheez nazar ayegi. Mini sirf
    drawer ya tool se milega, start par nahi."""
    try:
        time.sleep(0.8)
        _ledger("boot: full interface default")
        # HANG FIX 2026-11-29: permission hook aur taskbar wala .NET
        # kaam ab window ke apne thread par (BeginInvoke) - pehle yahi
        # boot par 'Not Responding' ki wajah tha.
        _gui(lambda: _ledger("perm hook: "
                             + str(_hook_permissions(api._win))))
        # FIX 2026-12-05: window on_top=True se banti thi aur full mode
        # me bhi TOPMOST reh jati - Calculator/Chrome sab ko dhak leti,
        # screen ke kaam (clicks, numbered tasveer) ghalat ho jate. Full =
        # aam window; notch (mini) apna topmost khud lagata hai.
        _win_async(topmost=False)
        def _no_top():
            if api._win.native is not None:
                api._win.native.TopMost = False
        _gui(_no_top)
        # Taskbar (User ka hukm 2026-11-01): window taskbar
        # me apne icon ke sath dikhe - aam software ki tarah.

        def _taskbar():
            if api._win.native is not None \
                    and not api._win.native.ShowInTaskbar:
                api._win.native.ShowInTaskbar = True
            # ICON FIX 2026-12-01: window/taskbar par Margus ka apna logo
            try:
                import sys as _s
                from System.Drawing import Icon as _Icon
                _base = Path(_s.executable).resolve().parent if getattr(_s, "frozen", False) else Path(__file__).resolve().parent
                _ico = _base / "margus.ico"
                if _ico.exists() and api._win.native is not None:
                    api._win.native.Icon = _Icon(str(_ico))
            except Exception as _e:
                _ledger("icon fail: " + repr(_e)[:80])
        _gui(_taskbar)
        api.full()
        _fix_window_styles()
    except Exception:
        pass


def _fix_window_styles():
    """MINIMIZE FIX 2026-11-29: frameless window par WS_MINIMIZEBOX /
    WS_SYSMENU nahi hote - Windows use taskbar click se minimize/restore
    nahi karta (minimize ho kar wapas nahi khulti thi). Sirf style bits
    jodo (kuch nazar nahi aata), Win32 se - .NET ko nahi chhoote."""
    try:
        import ctypes
        u = ctypes.windll.user32
        hwnd = _my_hwnd()
        if not hwnd:
            return
        GWL_STYLE = -16

        def _apply():
            st = u.GetWindowLongW(hwnd, GWL_STYLE)
            u.SetWindowLongW(hwnd, GWL_STYLE, st | 0x00020000 | 0x00080000)
            _ledger("window styles: minimize box on")
        # window ke apne thread par (peeche se SetWindowLong bhi rukta tha)
        _gui(_apply)
    except Exception as e:
        _ledger("window styles fail: " + repr(e)[:80])


def main():
    global _WIN
    api = Api()
    x, y = _load_pos()
    # Marhala 2 (2026-11-07): window seedha FULL size me bane -
    # pehle 960x640 ki chhoti window dikh kar phir bari hoti
    # thi, wo jhalak khatam.
    try:
        import ctypes as _ct
        _sw = _ct.windll.user32.GetSystemMetrics(0)
        _sh = _ct.windll.user32.GetSystemMetrics(1)
    except Exception:
        _sw, _sh = 1920, 1080
    win = webview.create_window(
        "MARGUS", URL, width=_sw, height=_sh,
        x=0, y=0, frameless=True, on_top=True, easy_drag=False,
        min_size=(10, 10),
        background_color="#04070c",
        js_api=api)
    api._win = win
    _WIN = win
    # CLOSE FIX 2026-11-29: window kisi bhi raste se band ho (X, taskbar
    # "Close window", Alt+F4) to user-quit ka nishan lagao - supervisor
    # ise crash samajh kar dobara NAHI kholega. Band = band.
    try:
        # CRASH FIX 2026-12-06: crash me bhi 'closed' chal jata tha aur nishan
        # 'user ne band kiya' lag kar POORA Margus band ho jata tha (19:25 wala).
        # Ab nishan 3s baad - tab tak process zinda ho (saaf band) tabhi. Crash
        # me process pehle hi mar jata hai, supervisor window dobara kholta hai.
        win.events.closed += lambda *a: threading.Timer(3.0, _mark_user_quit).start()
    except Exception:
        pass
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    threading.Thread(target=_pos_tracker, args=(api,),
                     daemon=True).start()
    _clean = [False]
    try:
        webview.start(_boot_full, api,
                      storage_path=str(PROFILE_DIR),
                      private_mode=False)
        _clean[0] = True
    finally:
        # Audit fix 2026-11-07: webview.start() EXCEPTION
        # par bhi finally chalta tha - ek startup fail
        # (profile lock waghera) "user ne band kiya" ban
        # kar poora software band kar deta tha. Ab nishan
        # sirf saaf band par lagega.
        if _clean[0]:
            _mark_user_quit()


if __name__ == "__main__":
    main()
