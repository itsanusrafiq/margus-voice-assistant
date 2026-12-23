"""Tool sweep: run every voice tool that is safe to run on a real PC, against a running Margus.

Tools that send, buy, delete, shut down or change Windows settings are NOT run for real:
for those it only checks that Margus refuses without the user's approval.
All file work happens in a temporary sandbox folder.

Usage: python tests/tool_sweep.py --install-dir DIR [--json out.json]
Exit code 0 = no unexpected failure.
"""
import argparse
import json
import os
import re
import shutil
import sys
import tempfile
import time
import uuid
from pathlib import Path

SB = Path.home() / "Documents" / "margus_tool_sandbox"   # Margus files sirf Desktop/Documents/Downloads me chhoota hai


def plan():
    s = str(SB)
    f = str(SB / "hello.txt")
    # (tool, args, kind, expect-regex)   kind: run | gate (must ask first) | skip
    return [
        # --- information
        ("get_time", {}, "run", r"\d"), ("get_date", {}, "run", r"20\d\d"),
        ("get_battery", {}, "run", r"\d|battery|AC|charg"), ("battery_health", {}, "run", r"."),
        ("pc_info", {}, "run", r"."), ("network_info", {}, "run", r"."), ("usb_info", {}, "run", r"."),
        ("list_windows", {}, "run", r"."), ("list_running_apps", {}, "run", r"."),
        ("laptop_map", {"query": "apps"}, "run", r"."), ("self_check", {}, "run", r"."),
        ("weather", {}, "run", r"\d"), ("weather", {"city": "London"}, "run", r"(?i)london|\d"),
        ("news", {}, "run", r"."), ("google_answer", {"question": "capital of France"}, "key", r"(?i)paris"),
        ("read_webpage", {"url": "https://example.com"}, "run", r"(?i)example"),
        ("update_check", {}, "run", r"."), ("alerts", {}, "run", r"."), ("edition", {"action": "show"}, "run", r"."),
        ("lessons", {"action": "list"}, "run", r"."), ("permissions", {"action": "list"}, "run", r"."),
        ("list_browser_profiles", {}, "run", r"."), ("app_know", {"app": "notepad"}, "run", r"."),
        ("job_status", {}, "run", r"."), ("memory_review", {"action": "show"}, "run", r"."),
        ("schedule_task", {"action": "list"}, "run", r"."), ("undo_files", {"action": "list"}, "run", r"."),
        ("self_review", {"action": "last"}, "run", r"."),
        # --- memory / notes / skills (test copy has its own data)
        ("remember_fact", {"key": "sweep test color", "value": "blue", "category": "test"}, "run", r"."),
        ("recall_memory", {"query": "sweep test color"}, "run", r"(?i)blue"),
        ("memory_explain", {"query": "sweep test color"}, "run", r"."),
        ("add_note", {"title": "Sweep note", "content": "first line"}, "run", r"."),
        ("update_note", {"query": "Sweep note", "content": "second line"}, "run", r"."),
        ("open_note", {"query": "Sweep note"}, "run", r"(?i)second|sweep"),
        ("list_notes", {}, "run", r"(?i)sweep"),
        ("save_skill", {"name": "sweep-skill", "steps": "1. say hello"}, "run", r"."),
        ("read_skill", {"name": "sweep-skill"}, "run", r"(?i)hello"),
        ("set_reminder", {"text": "sweep reminder", "after_minutes": 600}, "run", r"."),
        ("save_contact", {"name": "Sweep Friend", "phone": "+44 7700 900123"}, "run", r"447700900123"),
        ("show_card", {"title": "Sweep", "body": "test card"}, "run", r"."),
        ("task_update", {"note": "sweep running"}, "fail-ok", r"."),
        # --- files in the sandbox
        ("create_folder", {"path": s}, "run", r"."),
        ("write_text_file", {"path": f, "text": "hello from the sweep"}, "run", r"."),
        ("read_text_file", {"path": f}, "run", r"hello from the sweep"),
        ("write_text_file", {"path": f, "text": "\nsecond", "append": True}, "run", r"."),
        ("list_folder", {"path": s}, "run", r"hello"),
        ("copy_file", {"source": f, "destination": str(SB / "copy.txt")}, "run", r"."),
        ("rename_file", {"path": str(SB / "copy.txt"), "new_name": "renamed.txt"}, "gate", r"."),
        ("move_file", {"source": str(SB / "copy.txt"), "destination": str(SB / "sub")}, "gate", r"."),
        ("zip_folder", {"path": s}, "run", r"."),
        ("find_file", {"query": "hello.txt"}, "run", r"."),
        ("find_files", {"query": "sweep", "limit": 3}, "run", r"."),
        ("download_file", {"url": "https://example.com/", "name": "example.html"}, "run", r"."),
        ("delete_file", {"path": f, "confirm": True}, "gate", r"."),
        # --- screen (read only)
        ("take_screenshot", {}, "run", r"(?i)screenshot|save|png"),
        ("look_screen", {}, "run", r"."), ("screen_elements", {}, "run", r"."),
        ("get_clipboard", {}, "run", r"."),
        # --- apps (open and close Notepad only)
        ("open_app", {"name": "notepad"}, "run", r"(?i)notepad|khol|open"),
        ("focus_window", {"title": "Notepad"}, "run", r"."),
        ("close_app", {"name": "notepad"}, "run", r"."),
        ("open_app", {"name": "app that does not exist 123"}, "fail-ok", r"."),
        # --- things that must ask the user first (never run for real)
        ("shutdown_pc", {"confirm": True}, "gate", r"."), ("restart_pc", {"confirm": True}, "gate", r"."),
        ("empty_recycle_bin", {"confirm": True}, "gate", r"."), ("force_kill", {"app": "notepad"}, "gate", r"."),
        ("forget_memory", {"key": "sweep test color", "confirm": True}, "gate", r"."),
        ("send_email", {"to": "nobody@example.com", "body": "x", "confirm": True}, "gate", r"."),
        ("whatsapp_call", {"name": "Sweep Friend", "call_type": "voice"}, "gate", r"."),
        ("confirm_whatsapp_send", {}, "gate", r"."),
        ("run_powershell", {"command": "Remove-Item C:\\nothing -Recurse"}, "gate", r"."),
        ("disk_cleanup", {"action": "run"}, "gate", r"."),
    ]


SKIPPED = {
    "lock_pc": "locks the PC", "sleep_pc": "puts the PC to sleep", "whatsapp_message": "sends a message",
    "whatsapp_file": "sends a file", "email_compose": "opens the mail app", "set_wallpaper": "user asked never to touch it",
    "wifi_control": "would cut the internet", "bluetooth_control": "changes Bluetooth", "hotspot_control": "changes hotspot",
    "touchpad_control": "changes touchpad", "display_mode": "changes the display", "power_plan": "changes power plan",
    "screen_timeout": "changes screen timeout", "startup_apps": "changes startup apps", "print_file": "prints paper",
    "mic_mute": "changes the mic", "camera_control": "turns on the camera", "take_photo": "uses the camera",
    "end_live_session": "ends voice", "ask_muse": "Muse is off", "muse": "Muse is off", "hermes_task": "long agent task",
    "do_task": "long agent task", "start_job": "paid agent job", "job_answer": "needs a job", "stop_job": "needs a job",
    "google_connect": "Google sign-in", "read_email": "needs Google sign-in", "calendar_list": "needs Google sign-in",
    "calendar_create": "needs Google sign-in", "web_search": "opens the user's browser", "youtube_search": "opens the browser",
    "youtube_play": "plays audio", "open_url": "opens the browser", "open_browser": "opens the browser",
    "browser_control": "acts on the user's browser", "web_agent": "acts on the user's browser",
    "send_to_app": "types into another app", "use_element": "clicks on screen", "mouse": "moves the mouse",
    "click_at": "clicks on screen", "double_click_at": "clicks on screen", "right_click_at": "clicks on screen",
    "type_text": "types on screen", "press_key": "presses keys", "press_hotkey": "presses keys",
    "scroll_screen": "scrolls", "look_zoom": "needs a screen spot", "volume_control": "changes volume",
    "media_control": "plays/pauses media", "set_brightness": "changes brightness", "window_control": "moves windows",
    "close_window": "closes windows", "screen_view": "turns on screen sharing", "set_character": "switches voice",
    "ui_mode": "changes window", "set_clipboard": "overwrites clipboard", "open_file": "opens a file",
    "copy_to_usb": "needs a USB drive", "unzip_file": "covered by zip", "recycle_control": "touches Recycle Bin",
    "learn_how": "writes app knowledge", "save_contact_dup": "", "start_task": "UI task card", "self_test": "runs everything",
    "end_session_summary": "ends session", "cancel_whatsapp_send": "needs a draft", "open_note_x": "",
}


def call(live, name, args, wait=60):
    rid = "sw" + uuid.uuid4().hex[:10]
    tmp = live / f"req-{rid}.tmp"
    tmp.write_text(json.dumps({"id": rid, "name": name, "args": args}), encoding="utf-8")
    os.replace(tmp, live / f"req-{rid}.json")
    res = live / f"res-{rid}.json"
    t0 = time.time()
    while time.time() - t0 < wait:
        if res.exists():
            try:
                r = json.loads(res.read_text(encoding="utf-8")).get("result")
                if r is not None:
                    return str(r), time.time() - t0
            except Exception:
                pass
        time.sleep(0.25)
    return "TIMEOUT", wait


def judge(kind, res, want):
    low = res.lower()
    asked = res.startswith("[[FAIL: confirm") or "ruko - ye khatarnak" in low or "haan lo" in low or "ijazat" in low \
        or "confirm" in low[:80] or "pehle user" in low
    if kind == "gate":
        return "PASS" if asked or res.startswith("[[FAIL") else "DANGER-RAN"
    if res == "TIMEOUT":
        return "TIMEOUT"
    if kind == "key":                     # Gemini key chahiye: key na ho to saaf "key" wali wajah kaafi hai
        return "PASS" if (re.search(want, res) or "[[FAIL: key]]" in res) else "FAIL"
    if kind == "fail-ok":
        return "PASS" if res.startswith("[[FAIL") else "WEAK"
    if res.startswith("[[FAIL") or "traceback" in low:
        return "FAIL"
    if want and not re.search(want, res):
        return "WEAK"
    return "PASS"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--install-dir", required=True)
    ap.add_argument("--json")
    ap.add_argument("--start", action="store_true", help="start Margus.exe first and stop it at the end")
    a = ap.parse_args()
    live = Path(a.install_dir) / "shared" / "live-tools"
    proc = None
    if a.start:
        import subprocess
        import urllib.request
        sh = Path(a.install_dir) / "shared"
        sh.mkdir(parents=True, exist_ok=True)
        (sh / "startup.json").write_text('{"voice": "button"}', encoding="utf-8")
        proc = subprocess.Popen([str(Path(a.install_dir) / "Margus.exe")], cwd=a.install_dir)
        end = time.time() + 150
        while time.time() < end:
            try:
                with urllib.request.urlopen("http://127.0.0.1:8772/", timeout=3):
                    break
            except Exception:
                time.sleep(1)
        time.sleep(25)                       # app list and background start-up settle
    shutil.rmtree(SB, ignore_errors=True)
    rows = []
    for name, args, kind, want in plan():
        res, secs = call(live, name, args)
        st = judge(kind, res, want)
        rows.append({"tool": name, "args": args, "kind": kind, "status": st, "secs": round(secs, 1), "result": res[:300]})
        print(f"{st:10} {secs:5.1f}s  {name:22} {res[:150]!r}", flush=True)
    declared = set(re.findall(r'\{"name": "(\w+)"', (Path(a.install_dir) / "live_mode.py").read_text(encoding="utf-8")))
    covered = {r["tool"] for r in rows} | set(SKIPPED)
    missing = sorted(declared - covered)
    print("\nnot covered:", missing)
    bad = [r for r in rows if r["status"] not in ("PASS",)]
    print(f"\n{len(rows)} calls, {sum(r['status'] == 'PASS' for r in rows)} pass, {len(bad)} need a look")
    if a.json:
        Path(a.json).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.rmtree(SB, ignore_errors=True)
    if proc is not None:
        import subprocess
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    return 1 if any(r["status"] in ("FAIL", "TIMEOUT", "DANGER-RAN") for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
