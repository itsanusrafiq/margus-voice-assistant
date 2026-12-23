"""Fresh-install check: run on a clean Windows PC after installing MargusSetup.exe.

What it checks (exit code 0 = all passed):
  1. The install folder has Margus.exe and NO personal files (keys, contacts, databases).
  2. Margus.exe starts and keeps running.
  3. The interface is served on 127.0.0.1:8772 (and not the removed Deadlines screen).
  4. The local WebSocket accepts the app's own session token, and refuses a wrong
     token and a foreign web page (origin check).
  5. "about" answers with a version, "features" is reported.
  6. Starting the voice without a Gemini key gives the clear "need_key" answer.

Usage:  python tests/fresh_install_check.py [--install-dir DIR] [--keep-running]
"""
import argparse
import asyncio
import json
import os
import re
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
    return ok


def wait_for(fn, secs, step=1.0):
    end = time.time() + secs
    while time.time() < end:
        try:
            v = fn()
            if v:
                return v
        except Exception:
            pass
        time.sleep(step)
    return None


async def ws_session(token, origin="http://127.0.0.1:8772", send=(), listen=6.0):
    import websockets
    got = []
    try:
        async with websockets.connect("ws://localhost:8771", origin=origin, open_timeout=10) as ws:
            await ws.send(json.dumps({"type": "hello", "token": token}))
            for m in send:
                await ws.send(json.dumps(m))
            end = time.time() + listen
            while time.time() < end:
                try:
                    raw = await asyncio.wait_for(ws.recv(), timeout=max(0.2, end - time.time()))
                except asyncio.TimeoutError:
                    break
                try:
                    got.append(json.loads(raw))
                except Exception:
                    pass
    except Exception as e:
        got.append({"type": "_closed", "error": str(e)[:160]})
    return got


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--install-dir", default=os.path.expandvars(r"%LOCALAPPDATA%\Programs\Margus"))
    ap.add_argument("--keep-running", action="store_true")
    ap.add_argument("--start-timeout", type=int, default=150)
    a = ap.parse_args()
    d = Path(a.install_dir)

    # 1. install folder
    exe = d / "Margus.exe"
    if not check(exe.is_file(), "Margus.exe is installed", str(exe)):
        return 1
    private = [p for p in d.rglob("*") if p.is_file() and (
        re.match(r"(?i)^(gemini-key|anthropic-key|contacts\.json|laptop-memory|deadlines_seed|graph\.json)", p.name)
        or p.suffix.lower() in (".dpapi", ".db"))]
    check(not private, "no personal files in a fresh install", ", ".join(x.name for x in private[:5]))

    # 2. start
    proc = subprocess.Popen([str(exe)], cwd=str(d))
    print(f"started Margus.exe pid {proc.pid}", flush=True)
    try:
        # 3. interface
        def page():
            with urllib.request.urlopen("http://127.0.0.1:8772/", timeout=5) as r:
                return r.read().decode("utf-8", "replace") if r.status == 200 else None
        t_start = time.time()
        html = wait_for(page, a.start_timeout, 0.5)
        print(f"interface served {time.time() - t_start:.1f}s after start", flush=True)
        if not check(bool(html), "interface is served on 127.0.0.1:8772"):
            return 1
        check("Margus" in html, "interface looks like Margus")
        check('id="vDead"' not in html and "deadRender" not in html, "removed Deadlines screen is gone")
        check("__MARGUS_LITE__" not in html and "__MARGUS_TOKEN__" not in html, "page placeholders are filled in")
        check(proc.poll() is None, "Margus.exe is still running after start")

        # 4. token + security
        tok_file = d / "shared" / "session-token.txt"
        token = wait_for(lambda: tok_file.read_text(encoding="utf-8").strip(), 30)
        if not check(bool(token), "session token was written"):
            return 1
        msgs = asyncio.run(ws_session(token, send=[{"type": "about_get"}], listen=8))
        types = [m.get("type") for m in msgs]
        about = next((m for m in msgs if m.get("type") == "about"), None)
        check(bool(about and about.get("version") not in (None, "?")), "about answers with a version",
              (about or {}).get("version", "none"))
        feats = next((m for m in msgs if m.get("type") == "features"), None)
        check(bool(feats), "features are reported", json.dumps(feats) if feats else ",".join(map(str, types[:12])))

        bad_tok = asyncio.run(ws_session("wrong-token", send=[{"type": "about_get"}], listen=3))
        check(not any(m.get("type") == "about" for m in bad_tok), "wrong token is refused")
        bad_org = asyncio.run(ws_session(token, origin="https://evil.example", send=[{"type": "about_get"}], listen=3))
        check(not any(m.get("type") == "about" for m in bad_org), "foreign web page is refused")

        # 6. no key -> clear answer
        nk = asyncio.run(ws_session(token, send=[{"type": "live_start"}], listen=8))
        check(any(m.get("type") == "need_key" for m in nk), "voice without a key asks for the Gemini key",
              ",".join(sorted({str(m.get("type")) for m in nk}))[:200])

        # 7. real tools through the app's own tool channel
        live = d / "shared" / "live-tools"

        def tool(name, args, wait=40):
            import uuid
            rid = "ci" + uuid.uuid4().hex[:10]
            live.mkdir(parents=True, exist_ok=True)
            tmp = live / f"req-{rid}.tmp"
            tmp.write_text(json.dumps({"id": rid, "name": name, "args": args}), encoding="utf-8")
            os.replace(tmp, live / f"req-{rid}.json")
            res = live / f"res-{rid}.json"
            got = wait_for(lambda: res.exists() and json.loads(res.read_text(encoding="utf-8")).get("result"), wait, 0.5)
            return str(got or "TIMEOUT")

        r = tool("get_time", {})
        check("OK" in r and "TIMEOUT" not in r, "tool get_time works", r[:80])
        r = tool("save_contact", {"name": "Test Friend", "phone": "+92 300 1234567"})
        check("Test Friend" in r and "923001234567" in r, "tool save_contact saves a contact", r[:100])
        cf = d / "contacts.json"
        check(cf.exists() and "923001234567" in cf.read_text(encoding="utf-8"), "contacts.json was written")
        r = tool("save_contact", {"name": "No Code", "phone": "03001234567"})
        check("country code" in r.lower(), "number without country code is refused", r[:100])

        # 7b. opening Margus again while it runs (e.g. from the notch) must bring the full window back
        ledger = d / "shared" / "ui-ledger.log"
        tool("ui_mode", {"action": "mini"})
        time.sleep(3)
        n0 = len(ledger.read_text(encoding="utf-8", errors="replace").splitlines()) if ledger.exists() else 0
        p2 = subprocess.Popen([str(exe)], cwd=str(d))
        try:
            p2.wait(30)
            second_exited = True
        except subprocess.TimeoutExpired:
            second_exited = False
            p2.kill()
        time.sleep(4)
        new = ledger.read_text(encoding="utf-8", errors="replace").splitlines()[n0:] if ledger.exists() else []
        check(second_exited, "a second copy of Margus closes itself")
        check(any("full() called" in ln for ln in new), "opening Margus again brings its full window back",
              "; ".join(x[20:60] for x in new[-3:]))
        check(proc.poll() is None, "the first Margus is still running")

        # 8. startup timing (BOOT marks written by the app to shared/console.log)
        log = d / "shared" / "console.log"
        boots = {}
        try:
            for ln in log.read_text(encoding="utf-8", errors="replace").splitlines():
                m = re.match(r"BOOT \+([\d.]+)s (.+)", ln.strip())
                if m:
                    boots[m.group(2).strip()] = float(m.group(1))
        except Exception:
            pass
        print("startup:", ", ".join(f"{k} {v:.1f}s" for k, v in boots.items()) or "no BOOT marks", flush=True)
        check("window opening" in boots and boots["window opening"] <= 10, "window starts opening within 10 s",
              f"{boots.get('window opening', 'none')}")
        check("page connected" in boots and boots["page connected"] <= 25, "page connects within 25 s",
              f"{boots.get('page connected', 'none')}")

        time.sleep(10)
        check(proc.poll() is None, "Margus.exe is still running at the end")
    finally:
        log = d / "shared" / "console.log"
        if log.exists():
            tail = log.read_text(encoding="utf-8", errors="replace").splitlines()[-60:]
            print("----- last lines of shared/console.log -----")
            print("\n".join(tail))
        if not a.keep_running and proc.poll() is None:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)

    print(f"\n{'ALL PASSED' if not FAILS else str(len(FAILS)) + ' FAILED: ' + '; '.join(FAILS)}")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
