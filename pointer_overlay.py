"""Show Me pointer (Build 2) - screen par kisi jagah aik gol
ring jhalakta hai taaki User ko nazar aye Jarvis kis cheez ki
taraf ishara kar raha hai. Alag chhoti process: click-through,
topmost, ~1.3 sec me khud band. Args: x y (physical pixels)."""
import sys
import ctypes

try:
    ctypes.windll.user32.SetProcessDPIAware()
except Exception:
    pass

import tkinter as tk


def main():
    try:
        x = int(float(sys.argv[1]))
        y = int(float(sys.argv[2]))
    except Exception:
        return
    R = 46
    root = tk.Tk()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    try:
        root.attributes("-transparentcolor", "magenta")
    except Exception:
        pass
    root.geometry(f"{2 * R + 8}x{2 * R + 8}+{x - R - 4}+{y - R - 4}")
    cv = tk.Canvas(root, width=2 * R + 8, height=2 * R + 8,
                   bg="magenta", highlightthickness=0)
    cv.pack()
    try:
        hwnd = root.winfo_id()
        style = ctypes.windll.user32.GetWindowLongW(hwnd, -20)
        ctypes.windll.user32.SetWindowLongW(
            hwnd, -20,
            style | 0x80000 | 0x20 | 0x08000000)  # layered+transparent+noactivate
    except Exception:
        pass
    steps = [(46, 3), (34, 3), (24, 4), (40, 2)]

    def draw(i):
        cv.delete("all")
        if i >= len(steps):
            root.destroy()
            return
        r, w = steps[i]
        c = 4 + R
        cv.create_oval(c - r, c - r, c + r, c + r,
                       outline="#38e1ff", width=w)
        cv.create_oval(c - 3, c - 3, c + 3, c + 3,
                       outline="#38e1ff", width=2)
        root.after(260, draw, i + 1)

    draw(0)
    root.mainloop()


if __name__ == "__main__":
    main()
