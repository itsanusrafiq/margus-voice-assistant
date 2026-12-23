"""Har build se pehle/baad: Margus ke tools ka dhaancha sahi hai? (2026-12-09)
  py -3.13 C:\\Margus\\tests\\smoke_static.py
- live (awaaz) aur Doer ke har tool ka asal handler assistant_app.py me hai?
- har file compile hoti hai?
Exit code 1 = masla mila."""
import py_compile
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
bad = 0

for f in ("assistant_app.py", "live_mode.py", "margus_doer.py", "margus_llm.py", "margus_search.py",
          "margus_selftest.py", "margus_roman.py", "margus_audio_meter.py", "edge_glow.py",
          "tool_timeouts.py", "margus_danger.py", "margus_entry.py"):
    try:
        py_compile.compile(str(ROOT / f), doraise=True)
    except Exception as e:
        print("COMPILE FAIL", f, e)
        bad += 1

app = (ROOT / "assistant_app.py").read_text(encoding="utf-8")


def has_handler(t):
    pats = [rf'name\s*==\s*"{t}"', rf'name\s+in\s+\([^)]*"{t}"', rf'n\s*==\s*"{t}"']
    return any(re.search(p, app) for p in pats)


import live_mode  # noqa: E402
import margus_doer  # noqa: E402

live = [d["name"] for d in live_mode.TOOLS[0]["functionDeclarations"]]
LIVE_SELF = {"end_live_session"}                       # live_mode khud sambhalta hai
DOER_SELF = {"finish", "ask_user", "wait", "muse_ask"}  # Doer khud sambhalta hai
miss_live = [t for t in live if t not in LIVE_SELF and not has_handler(t)]
miss_doer = [t["name"] for t in margus_doer.TOOLS if t["name"] not in DOER_SELF and not has_handler(t["name"])]
print(f"Live tools: {len(live)}, handler nahi: {miss_live or 'koi nahi'}")
print(f"Doer tools: {len(margus_doer.TOOLS)}, handler nahi: {miss_doer or 'koi nahi'}")
bad += len(miss_live) + len(miss_doer)

dups = sorted({t for t in live if live.count(t) > 1})
if dups:
    print("DOHRAYE tools:", dups)
    bad += len(dups)

print("NATIJA:", "THEEK" if not bad else f"{bad} masle")
sys.exit(1 if bad else 0)
