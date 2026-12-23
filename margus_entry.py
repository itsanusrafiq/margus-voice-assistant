# -*- coding: utf-8 -*-
"""Margus software ka darwaza (PyInstaller entry).

Aik hi Margus.exe har kaam karta hai:
  Margus.exe            -> assistant (dimagh + kaan)
  Margus.exe --live     -> Live guftagu wala hissa
  Margus.exe --ui       -> software window (chehra)
  Margus.exe --pointer X Y -> Show Me ring
Dev mode me ye file istemal nahi hoti (purane .py chalte hain).
"""
# 2026-12-23 HALKA: numpy ka OpenBLAS har process me ~225 MB reserve karta tha (har core ka ek thread).
# Margus ke chhote audio hisaab ko ek thread kaafi hai. numpy import se PEHLE lagana zaroori hai.
import os as _os_blas
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    _os_blas.environ.setdefault(_v, "1")
import multiprocessing
import sys


def _fix_streams():
    """Windowed exe me sys.stdout/stderr None hote hain - koi
    bhi print ya server ki log line pure process ko gira deti
    hai (page ka ERR_EMPTY_RESPONSE isi se aya tha). Streams
    ko aik log file ki taraf kar do."""
    import os
    from pathlib import Path
    # Console log ki hadd (2026-10-28): purana log 7MB+
    # ho gaya tha (error storm) - har process start par
    # 2MB se bara ho to purane ko alag kar do.
    try:
        _b = (Path(sys.executable).resolve().parent
              if getattr(sys, "frozen", False)
              else Path(__file__).resolve().parent)
        _cl = _b / "shared" / "console.log"
        if _cl.exists() and _cl.stat().st_size > 2000000:
            os.replace(_cl, _b / "shared" / "console-old.log")
    except Exception:
        pass
    for name in ("stdout", "stderr"):
        if getattr(sys, name, None) is None:
            try:
                base = (Path(sys.executable).resolve().parent
                        if getattr(sys, "frozen", False)
                        else Path(__file__).resolve().parent)
                setattr(sys, name, open(base / "shared" /
                        "console.log", "a", encoding="utf-8",
                        errors="replace"))
            except Exception:
                setattr(sys, name, open(os.devnull, "w"))


def _alive_flag():
    """NTFY crash ishara (Build B): pichli dafa Margus unclean
    band hua tha (crash/kill/bijli) to is start par flag pehle
    se mile ga - ek margus_crash alert jayega (notify khud
    dedupe kare ga). Saaf band hone par assistant_app flag
    mita deta hai."""
    try:
        from pathlib import Path
        base = (Path(sys.executable).resolve().parent
                if getattr(sys, "frozen", False)
                else Path(__file__).resolve().parent)
        flag = base / "shared" / "session-alive.flag"
        flag.parent.mkdir(parents=True, exist_ok=True)
        flag.write_text("alive", encoding="utf-8")
        # 2026-12-14: ntfy hata diya - crash ka phone ishara ab nahi jata (flag sirf hisaab ke liye).
    except Exception:
        pass


def _run():
    _fix_streams()
    multiprocessing.freeze_support()
    args = sys.argv[1:]
    # Safety net (2026-10-28): koi bhi unhandled exception
    # PyInstaller ka "Unhandled exception in script" dialog
    # NA dikhaye - traceback console.log me jaye aur process
    # saaf band ho, taake app ka loop dobara launch kar sake.
    # (Asal sabak: mic na khulne par Live crash dialog aya tha.)
    try:
        if args[:1] == ["--live"]:
            import live_mode
            live_mode.main()
        elif args[:1] == ["--ui"]:
            import ui_host
            ui_host.main()
        elif args[:1] == ["--glow"]:
            sys.argv = [sys.argv[0]] + args[1:]
            import edge_glow
            edge_glow.main()
        elif args[:1] == ["--pointer"]:
            sys.argv = [sys.argv[0]] + args[1:]
            import pointer_overlay
            pointer_overlay.main()
        else:
            _alive_flag()
            import assistant_app  # noqa: F401 - module hi program hai
    except Exception:
        import traceback
        traceback.print_exc()
        try:
            sys.stderr.flush()
        except Exception:
            pass


if __name__ == "__main__":
    _run()
