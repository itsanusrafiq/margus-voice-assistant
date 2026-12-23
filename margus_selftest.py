"""MARGUS SELF-TEST (2026-12-09, User: "Margus khud dekhe us ki skills/tools me kya
theek hai kya nahi" - pehle wo sirf 'kar raha hun' keh deta tha aur kuch nahi chalta tha).

Asal me har tool MEHFOOZ tareeqe se chalata hai (kuch bhejna/delete/band/badalna NAHI),
har ek ka natija + waqt naapta hai, skills ki files parakhta hai, dimagh (Gemini) aur
glow jaise hisse check karta hai, aur report likhta hai:
  shared/self-test/self-test-YYYYmmdd-HHMM.md   (+ .json)

run(base, call, extra) -> dict(report)
  call(name, args) -> str      app ka asal tool chalane wala (_live_tool_exec)
  extra: {"shot": fn, "usb": fn, "contacts": int, "glow": fn, "brain": fn, "mind_skills": fn}
"""
import json
import re
import time
from pathlib import Path

# (naam, tool, args, kya dekhna hai) - sab sirf PARHNE / DEKHNE wale
SAFE_CHECKS = [
    ("Waqt", "get_time", {}, r"\d"),
    ("Tareekh", "get_date", {}, r"20\d\d"),
    ("Battery", "get_battery", {}, r"\d"),
    ("Laptop info", "pc_info", {}, r"."),
    ("Internet / network", "network_info", {}, r"."),
    ("USB / devices", "usb_info", {}, r"."),
    ("Khuli windows", "list_windows", {}, r"."),
    ("Chalti apps", "list_running_apps", {}, r"."),
    ("Clipboard parhna", "get_clipboard", {}, None),
    ("Desktop folder", "list_folder", {"path": "Desktop"}, r"."),
    ("Downloads folder", "list_folder", {"path": "Downloads"}, r"."),
    ("File dhoondna", "find_file", {"query": "desktop.ini"}, None),
    ("Files ke andar dhoondna", "find_files", {"query": "the"}, None),
    ("Yaad (memory)", "recall_memory", {"query": "User"}, r"."),
    ("Mausam", "weather", {}, r"."),
    ("Khabrein", "news", {}, r"."),
    ("Web page parhna", "read_webpage", {"url": "https://example.com"}, r"(?i)example"),
    ("Google se jawab", "google_answer", {"question": "Aaj ki tareekh kya hai?"}, r"\d"),
    ("Browser profiles", "list_browser_profiles", {}, r"."),
    ("Notes ki fehrist", "list_notes", {}, None),
    ("Reminders/alerts", "alerts", {}, None),
]


def _status(res, want):
    r = str(res or "")
    low = r.lower()
    if r.startswith("[[FAIL") or "traceback" in low or "exception" in low[:200]:
        return "FAIL"
    if "ruko - ye khatarnak" in low:
        return "BLOCKED"
    if want and not re.search(want, r):
        return "WEAK"
    return "PASS"


_SKILL_TOOL = {"lock-pc": "lock_pc", "open-app": "open_app", "system-info": "pc_info",
               "take-screenshot": "take_screenshot", "volume-media": "volume_control",
               "web-search": "web_search", "whatsapp-message": "whatsapp_message"}


def _live_tools(base):
    try:
        t = (Path(base) / "live_mode.py").read_text(encoding="utf-8")
        return set(re.findall(r'\{"name": "(\w+)"', t))
    except Exception:
        return set()


def _skills(base):
    out = []
    tools = _live_tools(base)
    root = Path(base) / "skills"
    if not root.exists():
        return out
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        f = d / "SKILL.md"
        if not f.exists():
            out.append((d.name, "FAIL", "SKILL.md nahi hai"))
            continue
        try:
            t = f.read_text(encoding="utf-8")
        except Exception as e:
            out.append((d.name, "FAIL", f"parhi nahi gayi: {e}"))
            continue
        probs = []
        if not re.search(r"(?m)^name:\s*\S", t):
            probs.append("name nahi")
        if not re.search(r"(?m)^description:\s*\S", t):
            probs.append("description nahi")
        if not any(h in t for h in ("## Procedure", "## Steps", "Qadam", "## Tareeqa", "## Pakke usool")):
            probs.append("tareeqa (Procedure) nahi")
        tool = _SKILL_TOOL.get(d.name, d.name.replace("-", "_"))
        has_tool = tool in tools
        if re.search(r"(?mi)^(> DRAFT|version:.*draft)", t[:800]):   # asal draft-nishan, aam lafz 'DRAFT' nahi
            # DRAFT = sirf likhi hui tafseel; asal kaam tool karta hai - tool ho to theek
            if has_tool:
                out.append((d.name, "PASS" if not probs else "WEAK",
                            f"tafseel (draft) - asal kaam '{tool}' tool karta hai, wo maujood hai"
                            + (f"; {', '.join(probs)}" if probs else "")))
                continue
            probs.append("abhi DRAFT hai aur is ka tool nahi mila")
        out.append((d.name, "WEAK" if probs else "PASS", ", ".join(probs) or "theek"))
    return out


def run(base, call, extra=None, progress=None):
    extra = extra or {}
    t_all = time.time()
    rows = []

    def add(group, name, status, detail, secs):
        rows.append({"group": group, "name": name, "status": status,
                     "detail": str(detail)[:240].replace("\n", " "), "secs": round(secs, 1)})
        if progress:
            try:
                progress(len(rows), name, status)
            except Exception:
                pass

    # 1) tools - asal me chala kar
    for nm, tool, args, want in SAFE_CHECKS:
        t0 = time.time()
        try:
            res = call(tool, dict(args))
        except Exception as e:
            res = f"[[FAIL: exception]] {e}"
        st = _status(res, want)
        dt = time.time() - t0
        if tool == "get_clipboard":                  # clipboard me password ho sakta hai - matn report me NAHI
            res = f"clipboard parha ({len(str(res))} harf) - matn report me nahi likha"
        if st == "PASS" and dt > 20:
            st = "SLOW"
        add("Tools", f"{nm} ({tool})", st, res, dt)

    # 1b) khud-sudhaar ki pehli seerhi: fail/kamzor tool ek dafa dobara (waqti galti vs asli masla)
    for r in rows:
        if r["status"] in ("FAIL", "WEAK"):
            spec = next((x for x in SAFE_CHECKS if r["name"] == f"{x[0]} ({x[1]})"), None)
            if not spec:
                continue
            time.sleep(3)
            t0 = time.time()
            try:
                res2 = call(spec[1], dict(spec[2]))
            except Exception as e:
                res2 = f"[[FAIL: exception]] {e}"
            st2 = _status(res2, spec[3])
            if st2 == "PASS":
                r["status"] = "PASS"
                r["detail"] = "pehli dafa atka, dobara chalane par theek (waqti masla) - " + r["detail"][:150]
            else:
                r["detail"] = "dobara bhi " + st2 + " - " + str(res2)[:180].replace("\n", " ")

    # 2) aankh: screenshot
    for nm, key in (("Screenshot (aankh)", "shot"), ("USB pehchan", "usb"), ("Dimagh (Gemini)", "brain"),
                    ("Glow (control ki chamak)", "glow"), ("Seekhe hue tareeqe (memory skills)", "mind_skills")):
        fn = extra.get(key)
        if not fn:
            add("Hisse", nm, "SKIP", "is test ka hissa nahi mila", 0)
            continue
        t0 = time.time()
        try:
            ok, detail = fn()
            add("Hisse", nm, "PASS" if ok else "FAIL", detail, time.time() - t0)
        except Exception as e:
            add("Hisse", nm, "FAIL", f"{type(e).__name__}: {e}", time.time() - t0)

    if "contacts" in extra:
        n = int(extra.get("contacts") or 0)
        add("Hisse", "WhatsApp contacts", "PASS" if n > 0 else "FAIL", f"{n} contacts load", 0)

    # 3) skills ki files
    for nm, st, detail in _skills(base):
        add("Skills", nm, st, detail, 0)

    total = time.time() - t_all
    cnt = {}
    for r in rows:
        cnt[r["status"]] = cnt.get(r["status"], 0) + 1
    rep = {"at": time.strftime("%Y-%m-%d %H:%M"), "secs": round(total, 1), "counts": cnt, "rows": rows}

    out_dir = Path(base) / "shared" / "self-test"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M")
    (out_dir / f"self-test-{stamp}.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    md = [f"# Margus self-test - {rep['at']}", "",
          f"Waqt: {rep['secs']}s | " + " | ".join(f"{k}: {v}" for k, v in sorted(cnt.items())), ""]
    for g in ("Tools", "Hisse", "Skills"):
        md.append(f"## {g}")
        for r in rows:
            if r["group"] == g:
                md.append(f"- **{r['status']}** {r['name']} ({r['secs']}s) - {r['detail']}")
        md.append("")
    (out_dir / f"self-test-{stamp}.md").write_text("\n".join(md), encoding="utf-8")
    rep["file"] = str(out_dir / f"self-test-{stamp}.md")
    return rep


def summary(rep):
    c = rep.get("counts", {})
    bad = [r for r in rep.get("rows", []) if r["status"] in ("FAIL", "BLOCKED", "WEAK", "SLOW")]
    s = (f"Self-test mukammal ({rep.get('secs')}s): {c.get('PASS', 0)} theek, {c.get('FAIL', 0)} fail, "
         f"{c.get('WEAK', 0)} kamzor, {c.get('SLOW', 0)} dheemay, {c.get('SKIP', 0)} chhore.")
    if bad:
        s += " Masle: " + "; ".join(f"{r['name']} = {r['status']} ({r['detail'][:70]})" for r in bad[:8])
    return s
