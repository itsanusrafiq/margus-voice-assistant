"""EDGE GLOW (2026-12-08, User: jab Margus computer chala raha ho to screen ke
kinaron par halki chamak dikhe - pata chale ke Margus control me hai).

Alag chhoti process (pointer_overlay jaisi): har kinare par patli pattiyan, andar
ki taraf halki hoti hui (glow). Click-through + topmost + taskbar me nahi.
SetWindowDisplayAffinity(EXCLUDEFROMCAPTURE) - Margus ke apne screenshots me
nazar NAHI aati, us ki nazar kharab nahi hoti.

NOTCH (User, 2026-12-08): glow notch ke UPAR nahi aata - notch ke GIRD se guzarta
hai (Claude / Meta AI jaisa): upar ki patti notch par ruk jati hai aur notch ke
baayen, neeche aur daayen kinare ke sath chalti hai. Notch = Margus ki choti
window (title MARGUS) jab wo screen ke upar sikdi hui ho.

Chalti rehti hai jab tak shared/doer-active.txt mojood hai (Doer khatam -> file
hat jati hai -> glow 0.3s me band). Hifazat: 45 min baad khud band.
"""
import ctypes
import math
import os
import sys
import time
from ctypes import wintypes
from pathlib import Path

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import tkinter as tk

COLOR = "#FFB347"                      # Margus ka amber (notch ke dot jaisa)
# (motai px, alpha) - bahar se andar
LAYERS = ((3, 0.80), (4, 0.42), (5, 0.24), (7, 0.12), (9, 0.05))
MAX_LIFE = 45 * 60
HIDE = (1, 1, -50, -50)                # chhupi patti (screen se bahar)


def _flag_path():
    if len(sys.argv) > 1 and sys.argv[1]:
        return Path(sys.argv[1])
    base = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
    return base / "shared" / "doer-active.txt"


def _style(win):
    u = ctypes.windll.user32
    try:
        hwnd = int(win.wm_frame(), 16)
    except Exception:
        hwnd = win.winfo_id()
    try:
        ex = u.GetWindowLongW(hwnd, -20)
        # layered + transparent (click-through) + toolwindow (taskbar me nahi) + noactivate
        u.SetWindowLongW(hwnd, -20, ex | 0x80000 | 0x20 | 0x80 | 0x08000000)
    except Exception:
        pass
    try:
        if not os.environ.get("GLOW_VISIBLE_TEST"):
            u.SetWindowDisplayAffinity(hwnd, 0x11)   # WDA_EXCLUDEFROMCAPTURE (Win10 2004+)
    except Exception:
        pass


def notch_rect(W):
    """Margus ki window agar screen ke upar choti 'notch' bani ho to us ka rect, warna None."""
    if os.environ.get("GLOW_FAKE_NOTCH"):                     # test ke liye
        a = [int(v) for v in os.environ["GLOW_FAKE_NOTCH"].split(",")]
        return tuple(a)
    u = ctypes.windll.user32
    hwnd = u.FindWindowW(None, "MARGUS")
    if not hwnd or not u.IsWindowVisible(hwnd) or u.IsIconic(hwnd):
        return None
    r = wintypes.RECT()
    if not u.GetWindowRect(hwnd, ctypes.byref(r)):
        return None
    w, h = r.right - r.left, r.bottom - r.top
    if r.top <= 8 and 0 < w < W * 0.7 and 0 < h < 260:
        return (r.left, max(0, r.top), r.right, r.bottom)
    return None


def layout(W, H, notch):
    """Har layer ke liye pattiyon ke rect: (w, h, x, y)."""
    out = []
    off = 0
    for th, _al in LAYERS:
        rects = [(W, th, 0, H - off - th),                 # neeche
                 (th, H, off, 0),                          # baayen
                 (th, H, W - off - th, 0)]                 # daayen
        if notch:
            nx1, ny1, nx2, ny2 = notch
            lx2 = max(0, nx1 - off - th)                   # notch se pehle tak
            rx1 = min(W, nx2 + off + th)                   # notch ke baad se
            rects += [
                (max(1, lx2), th, 0, off) if lx2 > 0 else HIDE,          # upar-baayen
                (max(1, W - rx1), th, rx1, off) if rx1 < W else HIDE,    # upar-daayen
                (th, max(1, ny2 + off), nx1 - off - th, 0),              # notch ka baayan kinara
                (th, max(1, ny2 + off), nx2 + off, 0),                   # notch ka daayan kinara
                (max(1, nx2 - nx1 + 2 * (off + th)), th, nx1 - off - th, ny2 + off),  # notch ke neeche
            ]
        else:
            rects += [(W, th, 0, off), HIDE, HIDE, HIDE, HIDE]
        out.append(rects)
        off += th
    return out


def main():
    flag = _flag_path()
    root = tk.Tk()
    root.withdraw()
    W = ctypes.windll.user32.GetSystemMetrics(0)
    H = ctypes.windll.user32.GetSystemMetrics(1)
    strips = []                                            # [(toplevel, alpha, layer, slot)]
    first = layout(W, H, notch_rect(W))
    for li, (th, al) in enumerate(LAYERS):
        for si, (w, h, x, y) in enumerate(first[li]):
            t = tk.Toplevel(root)
            t.overrideredirect(True)
            t.attributes("-topmost", True)
            t.configure(bg=COLOR)
            t.geometry(f"{w}x{h}+{x}+{y}")
            t.attributes("-alpha", al)
            t.update_idletasks()
            _style(t)
            strips.append([t, al, li, si, (w, h, x, y)])
    t0 = time.time()
    state = {"notch": notch_rect(W)}

    def tick():
        if not flag.exists() or time.time() - t0 > MAX_LIFE:
            root.destroy()
            return
        n = notch_rect(W)
        if n != state["notch"]:                            # notch hili/bani/gayi -> pattiyan nayi jagah
            state["notch"] = n
            lay = layout(W, H, n)
            for st in strips:
                g = lay[st[2]][st[3]]
                if g != st[4]:
                    st[4] = g
                    try:
                        st[0].geometry(f"{g[0]}x{g[1]}+{g[2]}+{g[3]}")
                    except Exception:
                        pass
        k = 0.72 + 0.28 * math.sin((time.time() - t0) * 2.4)   # halki saans jaisi dhadkan
        for st in strips:
            try:
                st[0].attributes("-alpha", max(0.02, st[1] * k))
                st[0].lift()
            except Exception:
                pass
        root.after(120, tick)

    tick()
    root.mainloop()


if __name__ == "__main__":
    main()
