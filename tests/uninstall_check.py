"""Uninstall check (run on a clean PC after the install and update checks).

It starts Margus, adds the app's own "start with Windows" entry, then runs the uninstaller silently
(the "delete your data?" question then takes its default answer: No). It checks that:
  - the running Margus was closed and Margus.exe is gone,
  - the "start with Windows" entry is gone,
  - the user's data (contacts.json) is kept, because the user did not say yes.

Usage: python tests/uninstall_check.py [--install-dir DIR]
"""
import argparse
import os
import subprocess
import sys
import time
import urllib.request
import winreg
from pathlib import Path

FAILS = []
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"


def check(ok, what, detail=""):
    print(("PASS " if ok else "FAIL ") + what + (f"  ({detail})" if detail else ""), flush=True)
    if not ok:
        FAILS.append(what)


def ui_up():
    try:
        with urllib.request.urlopen("http://127.0.0.1:8772/", timeout=3) as r:
            return r.status == 200
    except Exception:
        return False


def running():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Margus.exe", "/NH"], capture_output=True, text=True).stdout
    return "Margus.exe" in out


def run_value():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as k:
            return winreg.QueryValueEx(k, "Margus")[0]
    except OSError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--install-dir", default=os.path.expandvars(r"%LOCALAPPDATA%\Programs\Margus"))
    a = ap.parse_args()
    d = Path(a.install_dir)
    unins = sorted(d.glob("unins*.exe"))
    if not unins:
        check(False, "uninstaller exists")
        return 1
    check(True, "uninstaller exists", unins[-1].name)
    if not running():
        subprocess.Popen([str(d / "Margus.exe")], cwd=str(d))
    end = time.time() + 150
    while time.time() < end and not ui_up():
        time.sleep(1)
    check(ui_up(), "Margus is running before the uninstall")
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, "Margus", 0, winreg.REG_SZ, f'"{d / "Margus.exe"}" --autostart')
    check(bool(run_value()), "start-with-Windows entry set (like Settings > Startup)")

    r = subprocess.run([str(unins[-1]), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], timeout=300)
    end = time.time() + 60
    while time.time() < end and (d / "Margus.exe").exists():
        time.sleep(1)
    check(r.returncode == 0, "uninstaller finished", f"exit {r.returncode}")
    check(not running(), "Margus is not running after uninstall")
    check(not (d / "Margus.exe").exists(), "program files are removed")
    check(run_value() is None, "start-with-Windows entry is removed")
    check((d / "contacts.json").exists(), "user data is kept when the user did not choose to delete it")
    print(f"\n{'ALL PASSED' if not FAILS else str(len(FAILS)) + ' FAILED: ' + '; '.join(FAILS)}")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
