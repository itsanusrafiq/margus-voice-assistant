"""MARGUS AGENT - task dispatcher (C3 design par apna version).

Kaam: ek task (title + steps) le kar tartib se chalata hai.
Har step ek tool call hai jo host ke dispatch se guzarta hai
(assistant_app ka _live_tool_exec). teen usool:

1. HIFAZAT GATE: khatarnak steps (send/delete/rename/pay wale)
   pehle confirm() se haan lete hain - haan na mile to task
   WAITING par ruk jata hai, step NAHI chalta.
2. VERIFY: har step ke baad natija parakha jata hai -
   "(VERIFIED" wala tag, ya step ka "expect" lafz natije me.
3. RASEED: aakhir me chhoti report banti hai jo boli ja sakti
   hai, aur TASK.md me diary entry lagti hai.

Host sirf do cheezein deta hai:
  dispatch(tool_name, args) -> str   (natija)
  confirm(step_dict) -> bool         (haan ya na)
Is liye ye module akela bhi test ho sakta hai.
"""
import time

try:
    import margus_danger
except Exception:  # frozen app me file se load (host wala hi tareeqa)
    import importlib.util as _ilu
    import pathlib as _pl
    _spec = _ilu.spec_from_file_location(
        "margus_danger",
        _pl.Path(__file__).with_name("margus_danger.py"))
    margus_danger = _ilu.module_from_spec(_spec)
    _spec.loader.exec_module(margus_danger)

try:
    import margus_tags
except Exception:  # frozen app me file se load
    import importlib.util as _ilu2
    import pathlib as _pl2
    _spec2 = _ilu2.spec_from_file_location(
        "margus_tags",
        _pl2.Path(__file__).with_name("margus_tags.py"))
    margus_tags = _ilu2.module_from_spec(_spec2)
    _spec2.loader.exec_module(margus_tags)

# Khatarnak tools - bina confirm ke NAHI chalenge.
# Fehrist ab margus_danger registry se ati hai (Fix Wave 1, P1) —
# purani haath ki list me delete_file/send_email hai hi nahi thay,
# yahi HIGH finding thi. Gate: margus_danger.is_danger(tool).


def _verify(step, result):
    """Fix Wave 2 (W2-1c): faisla sirf host ke TAG ka hai.
    Substring wali purani khush-gumani khatam - tag na aye
    to halat UNKNOWN hai, kamyabi farz nahi hoti.
    Wapas: (state, note) - state: verified|ok|fail|unknown.
    'expect' ab faisla NAHI karta, sirf raseed ka note hai."""
    state, wajah, _txt = margus_tags.parse_tag(result or "")
    note = ""
    if state == "verified":
        note = "verified (host jaanch)"
    elif state == "ok":
        note = "ok (tag)"
    elif state == "fail":
        note = "fail: " + (wajah or "?")
    else:
        note = "tag nahi aya - parakh nahi ho saki"
    expect = step.get("expect")
    if expect and expect.lower() not in (result or "").lower():
        note += f" | expect '{expect}' natije me nahi mila"
    return state, note


def run_task(task, dispatch, confirm, diary=None):
    """task = {"title": str, "steps": [{"tool":..., "args":{},
    "expect": optional str, "optional": bool}]}
    Wapas: {"title", "status": done|waiting|failed|partial,
            "steps": [...], "report": str}"""
    title = (task.get("title") or "Task").strip()
    steps_out = []
    status = "done"
    done_n = 0
    counts = {}
    unk_n = 0
    opt_bad = []

    def log(msg):
        if diary:
            try:
                diary(f"[agent] {msg}")
            except Exception:
                pass

    log(f"Task shuru: {title}")
    for i, step in enumerate(task.get("steps", []), 1):
        tool = step.get("tool", "")
        args = step.get("args", {}) or {}
        rec = {"n": i, "tool": tool, "args": args}

        # 1) Hifazat gate
        if margus_danger.is_danger(tool):
            ok = False
            try:
                ok = bool(confirm(step))
            except Exception:
                ok = False
            rec["confirmed"] = ok
            if not ok:
                rec["result"] = "confirm nahi mila - step roka"
                rec["verified"] = False
                steps_out.append(rec)
                status = "waiting"
                log(f"Step {i} {tool}: gate par ruk gaya")
                break

        # 2) Chalao
        try:
            result = dispatch(tool, args)
        except Exception as e:
            result = f"error: {e}"
        result = str(result)

        # 3) Verify - PEHLE pure natije par, record ke liye
        # kata hua hissa BAAD me (tartib ulti karna mana hai).
        vstate, vnote = _verify(step, result)
        rec["result"] = result[:300]
        rec["verified"] = vstate in ("ok", "verified")
        rec["verify_state"] = vstate
        rec["verify_note"] = vnote
        steps_out.append(rec)
        counts[vstate] = counts.get(vstate, 0) + 1
        log(f"Step {i} {tool}: {vnote}")
        if vstate in ("ok", "verified"):
            done_n += 1
        elif vstate == "fail":
            if step.get("optional"):
                opt_bad.append(tool)
            else:
                status = "failed" if done_n == 0 else "partial"
                break
        else:  # unknown
            if step.get("optional"):
                opt_bad.append(tool)
            else:
                unk_n += 1
        time.sleep(0.05)

    log("VERIFY-SUMMARY ok=%d verified=%d fail=%d unknown=%d"
        % (counts.get("ok", 0), counts.get("verified", 0),
           counts.get("fail", 0), counts.get("unknown", 0)))
    if status == "done" and unk_n:
        status = "done_unverified"

    # Raseed - boli ja sakne wali chhoti report
    total = len(task.get("steps", []))
    if status == "done_unverified":
        report = (f"Task: {title}. Kaam ho gaya hai, lekin "
                  f"ek qadam ki pakki parakh nahi ho saki.")
    elif status == "done":
        report = f"Task pura ho gaya: {title}. {done_n}/{total} steps theek."
    elif status == "waiting":
        report = (f"Task ruk gaya hai: {title}. Ek step par apki "
                  f"haan chahiye, wahan khara hun.")
    elif status == "partial":
        report = (f"Task aadha hua: {title}. {done_n}/{total} steps "
                  f"ho gaye, ek par masla aya - diary me detail hai.")
    else:
        report = (f"Task nahi ho paya: {title}. Pehle hi step par "
                  f"masla aya, diary me detail hai.")
    if opt_bad and status in ("done", "done_unverified"):
        report += (" Ek ikhtiyari qadam nahi ho saka: "
                   + ", ".join(opt_bad) + ".")
    out = {"title": title, "status": status,
           "steps": steps_out, "report": report}
    log(f"Task khatam: {status} - {report}")
    return out
