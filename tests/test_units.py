"""Unit tests for the parts that must never go wrong (run: python tests/test_units.py).

No network, no microphone and no Margus window are needed.
"""
import hashlib
import io
import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
FAILS = []


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what, flush=True)
    if not ok:
        FAILS.append(what)


# ---------------------------------------------------------------- updater (GitHub releases)
import margus_update as U  # noqa: E402


class _Resp(io.BytesIO):
    def __init__(self, data, headers=None):
        super().__init__(data)
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def _fake_http(files):
    def http(url, timeout=15):
        name = url.rsplit("/", 1)[-1]
        if name not in files:
            raise OSError("404 " + name)
        data = files[name]
        return _Resp(data, {"Content-Length": str(len(data))})
    return http


inst = b"MZ fake installer " * 5000
sha = hashlib.sha256(inst).hexdigest()
info = {"version": "9.9.9", "sha256": sha, "size": len(inst), "installer": "MargusSetup.exe", "changes": ["New thing"]}
U._http = _fake_http({"version.json": json.dumps(info).encode(), "MargusSetup.exe": inst})
c = U.github_check("3.3.2")
check(c.get("available") and c.get("new_version") == "9.9.9" and c.get("source") == "github", "update: newer release is found")
check(not U.github_check("9.9.9").get("available"), "update: same version is not offered")
check(not U.github_check("10.0.0").get("available"), "update: older release is not offered")
d = Path(tempfile.mkdtemp())
seen = []
p = U.github_download(d, c, lambda pct, got: seen.append(pct))
check(p.exists() and p.read_bytes() == inst and seen and seen[-1] == 100, "update: download is complete and verified")
bad = dict(c, sha256="0" * 64)
try:
    U.github_download(Path(tempfile.mkdtemp()), bad)
    check(False, "update: wrong sha256 is refused")
except ValueError:
    check(True, "update: wrong sha256 is refused")
for evil in ({"sha256": ""}, {"installer": "..\\evil.exe"}, {"installer": "x.bat"}):
    try:
        U.github_download(Path(tempfile.mkdtemp()), dict(c, **evil))
        check(False, f"update: bad release info refused {evil}")
    except ValueError:
        check(True, f"update: bad release info refused {list(evil)[0]}={list(evil.values())[0]!r}")
U._http = _fake_http({})
off = U.github_check("3.3.2")
check(not off.get("available") and "error" in off, "update: offline gives a clear error")
pb = Path(tempfile.mkdtemp())
(pb / U.PERSONAL_MARK).write_text("x", encoding="utf-8")
U.DEFAULT_SOURCE = str(pb / "no-such-build")
r = U.check(pb, "3.3.2")
check(r.get("source") != "github" and "personal" in str(r.get("error", "")).lower(), "update: personal build never uses GitHub")

# ---------------------------------------------------------------- report (privacy)
import margus_report as R  # noqa: E402

b = Path(tempfile.mkdtemp())
(b / "shared").mkdir()
(b / "shared" / "console.log").write_text(
    "TypeError: boom for me@mail.com key AIzaSyA1234567890abcdefghijklmnopqrstu\n"
    "USER (sunna): mera number 03001234567 hai\n"
    "DOER 2: whatsapp_message {\"name\": \"Ali\", \"message\": \"private plan\"} -> FAIL\n", encoding="utf-8")
rep = R.build(b, "It froze. Call +92 300 1234567", True, "1.0")
check(all(x not in rep for x in ("AIzaSy", "me@mail", "03001234567", "1234567", "private plan", "USER (sunna)")),
      "report: no keys, emails, numbers or chats")
check("TypeError" in rep and "It froze" in rep, "report: keeps the error and the user's words")
check(R.github_url(rep).startswith(R.ISSUES_URL) and len(R.github_url("x" * 20000)) < 20000, "report: GitHub link is built and capped")

# ---------------------------------------------------------------- problem messages
import margus_errors as E  # noqa: E402

k, m = E.explain("429 RESOURCE_EXHAUSTED quota limit: 20 per day", "en")
check(k == "muft_hadd_din" and "your time" in m and ("AM" in m or "PM" in m), "errors: daily limit in English with local reset time")
k2, m2 = E.explain("429 Too Many Requests", "ur")
check(k2 == "muft_hadd_minute" and "Gemini" in m2, "errors: minute limit in Urdu")

# ---------------------------------------------------------------- prefs / Light mode
import margus_prefs as P  # noqa: E402

pd = tempfile.mkdtemp()
P.save(pd, {"lite_mode": "bogus"})
check(P.get(pd)["lite_mode"] == "auto", "prefs: unknown Light mode value becomes auto")
P.save(pd, {"lite_mode": "on"})
check(P.lite_effective(pd) is True, "prefs: Light mode on")

# ---------------------------------------------------------------- live voice helpers
import live_mode as L  # noqa: E402

yes = ["کر دو۔", "kar do", "haan bhej do", "ji theek hai", "ok send kar do", "bilkul", "हाँ भेज दो", "haan bhejna hai"]
no = ["کیا ہوا؟", "nahi abhi mat bhejo", "ruko", "hmm", "na", "message karna do", "नहीं"]
check(all(L._said_yes(t) for t in yes) and not any(L._said_yes(t) for t in no), "voice: yes/no is understood")
check(L._clean_tx("<no speech>{pause}") == "" and L._clean_tx("Theek hai {pause}") == "Theek hai", "voice: stage directions removed")
lb = Path(tempfile.mkdtemp())
L.BASE = lb
for lg, must in (("en", "ENGLISH"), ("hi", "HINDI"), ("ur", "URDU")):
    (lb / "live-lang.txt").write_text(lg, encoding="utf-8")
    rule = L._lang_rule()
    check(must in rule and "naam USER" not in rule, f"voice: language rule for {lg}")
(lb / "live-lang.txt").write_text("ur", encoding="utf-8")
check("kripya" in L._lang_rule() and "Hindi/Sanskrit".upper() in L._lang_rule().upper(), "voice: Urdu rule bans Hindi words")
check("Always reply in the language" in L.SYSTEM and "If he speaks English" not in L.SYSTEM, "voice: main prompt follows the chosen language")

# ---------------------------------------------------------------- romanizer (what the user said, in chat)
import margus_roman as MR  # noqa: E402

for ur, want in (("اسکرین پہ چیک کر کے بتا", "screen pe check kar ke bata"), ("رائٹ سائیڈ پہ کیا نظر ا رہا ہے؟", "right side"),
                 ("مائک بند کر۔", "mic band kar."), ("کلاؤڈ کارڈ", "Claude card"), ("لیپ ٹاپ", "laptop"),
                 ("واٹس ایپ پر میسج بھیجو", "WhatsApp par message bhejo"), ("باتیں", "baatein"), ("کی", "ki"),
                 ("انادیہ فل سکرین پہ آؤ", "Anadia full screen pe aao"), ("मैंने कहा हेलो", "maine kaha hello")):
    got = MR.to_roman(ur)
    check(want.lower() in got.lower(), f"roman: {ur} -> {got}")

print(f"\n{'ALL PASSED' if not FAILS else str(len(FAILS)) + ' FAILED: ' + '; '.join(FAILS)}")
sys.exit(1 if FAILS else 0)
