"""Upgrade-in-place check (run on a clean PC AFTER fresh_install_check.py, with the same installer).

It starts the installed Margus, runs the installer again the way Margus' own update button does
(/SILENT /RELAUNCH=1), and checks that:
  - the installer closes the running Margus and installs,
  - Margus opens again by itself,
  - the user's data (contacts.json written by the fresh-install check) is still there.

Usage: python tests/upgrade_check.py <path to MargusSetup.exe> [--install-dir DIR]
"""
import argparse
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

FAILS = []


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


def wait(fn, secs, want=True):
    end = time.time() + secs
    while time.time() < end:
        if bool(fn()) == want:
            return True
        time.sleep(1)
    return False


def margus_pids():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Margus.exe", "/FO", "CSV", "/NH"],
                         capture_output=True, text=True).stdout
    return [ln.split(",")[1].strip('"') for ln in out.splitlines() if ln.startswith('"Margus.exe"')]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("installer")
    ap.add_argument("--install-dir", default=os.path.expandvars(r"%LOCALAPPDATA%\Programs\Margus"))
    a = ap.parse_args()
    d = Path(a.install_dir)
    contacts = d / "contacts.json"
    before = contacts.read_text(encoding="utf-8") if contacts.exists() else ""
    check(bool(before), "user data exists before the update (contacts.json)")

    subprocess.Popen([str(d / "Margus.exe")], cwd=str(d))
    check(wait(ui_up, 150), "Margus is running before the update")
    old = margus_pids()

    t0 = time.time()
    r = subprocess.run([a.installer, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/RELAUNCH=1", "/TASKS="],
                       timeout=600)
    check(r.returncode == 0, "installer finished without error", f"exit {r.returncode}, {time.time() - t0:.0f}s")
    check(not any(p in margus_pids() for p in old) or not old, "the old Margus was closed by the installer")
    check(wait(ui_up, 150), "Margus opened again by itself after the update")
    after = contacts.read_text(encoding="utf-8") if contacts.exists() else ""
    check(after == before, "user data is unchanged after the update")

    for pid in margus_pids():
        subprocess.run(["taskkill", "/PID", pid, "/T", "/F"], capture_output=True)
    print(f"\n{'ALL PASSED' if not FAILS else str(len(FAILS)) + ' FAILED: ' + '; '.join(FAILS)}")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
