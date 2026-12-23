"""MARGUS DIMAAG 3.0 (2026-12-13) - Claude Opus 5.5 par asal worker.

User: "pura laptop control kare, coding kare, YouTube/FB/TikTok/Insta/Reddit/X sambhale,
khud dekhe, khud banaye... pro level, ek hi dafa". Design: docs/margus-3.0-design.md

Dhaancha:
  Anadia (awaaz, Gemini Live)  --start_job/job_status/job_answer/stop_job-->  yahan
  Har bada kaam = JOB:
     shared/jobs/<id>/job.json   (goal, haalat, kharch, sawal, session_id)
     shared/jobs/<id>/log.txt
     Documents/Margus Projects/<slug>/   (kaam ki jagah - files yahin banti hain)
  Engine: Claude Agent SDK (wohi engine jis par Claude Code chalta hai) -
     built-in: Bash, Read, Write, Edit, Glob, Grep, WebSearch, WebFetch, TodoWrite, Task (subagents)
     Margus ke apne (in-process MCP "margus"):
        laptop        - Margus ke purane ~130 auzaar ek darwaze se (apps, windows, WhatsApp, files...)
        laptop_tools  - un auzaaron ki fehrist
        browser       - Margus ka apna browser (agent-browser, apna profile - logins yaad)
        look          - screen ki tasveer (dekh kar faisla)
        ask_user      - sawal / ijazat (awaaz + Jobs page), jawab ka intezar
        progress      - User ko chhoti si khabar (Jobs page + kabhi awaaz)
  Hifazat: can_use_tool - har "ask" wale qadam par Margus ki policy:
     band: OS/disk ko nuqsan (margus_shell), project se bahar mitana
     User se poochho: project se bahar likhna/badalna, bhejna/post/kharidna/login, khatarnak laptop tools
     baqi: chalne do
  Kharch: har job ki hadd (max_budget_usd), Settings se.
  Schedule: shared/jobs/schedules.json - "daily HH:MM" / "weekly mon HH:MM" par naya job.
"""
import asyncio
import json
import os
import re
import threading
import time
import uuid
from pathlib import Path

BASE = Path(__file__).resolve().parent
HOOKS = {}          # assistant_app deta hai: ui_push, ui, inject, tool_exec, tool_names, screenshot
JOBS = {}           # id -> Job (yaad me)
_LOCK = threading.Lock()
MODEL = "claude-opus-5-5"
FALLBACK = "claude-sonnet-5-5"
DEFAULT_BUDGET = 3.0
PROJECTS = Path.home() / "Documents" / "Margus Projects"
USER_DIRS = [Path.home() / d for d in ("Desktop", "Documents", "Downloads", "Pictures", "Videos", "Music")]

# Bhejna/post/kharidna/login jaise kaam - hamesha User ki haan
_ASK_WORDS = re.compile(r"\b(send|post|publish|upload|tweet|reply|comment|buy|purchase|checkout|pay|login|log in|sign in|"
                        r"delete|remove|unsubscribe|follow|like|share|bhej|post kar|kharid|dele?te)\b", re.I)


def _h(name):
    f = HOOKS.get(name)
    return f if callable(f) else (lambda *a, **k: None)


def _jobs_dir():
    d = BASE / "shared" / "jobs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _key():
    try:
        import margus_keys
        k = margus_keys.read(BASE, "anthropic")
        if k:
            return k.strip()
    except Exception:
        pass
    return (os.environ.get("ANTHROPIC_API_KEY") or "").strip()


def _playbook_sources():
    """(naam -> file) : nayi playbooks, skills (SKILL.md), awaaz ke packs, purani guides."""
    out = {}
    for f in sorted((BASE / "playbooks").glob("*.md")):
        out[f.stem] = f
    for f in sorted((BASE / "shared" / "workflows").rglob("*")):
        if f.suffix.lower() in (".md", ".txt") and f.is_file():
            out.setdefault(f.stem, f)
    for f in sorted((BASE / "skills").glob("*/SKILL.md")):
        out.setdefault(f.parent.name, f)
    for f in sorted((BASE / "brain").glob("*.txt")):
        out.setdefault(f.stem, f)
    return out


def playbook_catalog():
    lines = []
    for name, f in _playbook_sources().items():
        try:
            head = f.read_text(encoding="utf-8", errors="replace").strip().splitlines()
        except Exception:
            continue
        desc = ""
        for h in head[:8]:
            h = h.strip().lstrip("#").strip()
            if h.lower().startswith("description:"):
                desc = h.split(":", 1)[1].strip()
                break
            if h and not h.startswith("---") and not h.lower().startswith("name:"):
                desc = desc or h
        kind = "playbook" if f.parent.name == "playbooks" else "skill" if f.name == "SKILL.md" else "guide"
        lines.append(f"- {name} [{kind}]: {desc[:110]}")
    return "\n".join(lines)


def read_playbook(name):
    src = _playbook_sources()
    f = src.get(str(name or "").strip())
    if not f:
        cands = [k for k in src if str(name).lower() in k.lower()]
        f = src.get(cands[0]) if cands else None
    if not f:
        return "Ye playbook nahi mili. Fehrist:\n" + playbook_catalog()
    return f.read_text(encoding="utf-8", errors="replace")[:40000]


# ---------------------------------------------------------------- channels (2026-12-14)
PLATFORMS = {"youtube": ("youtube.com",), "facebook": ("facebook.com", "fb.com"), "instagram": ("instagram.com",),
             "tiktok": ("tiktok.com",), "reddit": ("reddit.com",), "x": ("x.com", "twitter.com")}


def load_channels():
    try:
        v = json.loads((BASE / "shared" / "channels.json").read_text(encoding="utf-8"))
        return v if isinstance(v, list) else []
    except Exception:
        return []


def save_channels(items):
    clean = []
    for it in (items or [])[:40]:
        if not isinstance(it, dict):
            continue
        plat = str(it.get("platform") or "").lower()
        name = str(it.get("name") or "").strip()[:60]
        if plat not in PLATFORMS or not name:
            continue
        clean.append({"id": str(it.get("id") or uuid.uuid4().hex[:6])[:12], "platform": plat, "name": name,
                      "about": str(it.get("about") or "")[:600], "language": str(it.get("language") or "")[:40],
                      "schedule": str(it.get("schedule") or "")[:120], "autopost": bool(it.get("autopost"))})
    (BASE / "shared" / "channels.json").write_text(json.dumps(clean, ensure_ascii=False, indent=1), encoding="utf-8")
    return clean


def _channels_block():
    ch = load_channels()
    if not ch:
        return ""
    lines = ["\n\n=== USER'S CHANNELS (use these names exactly; autopost=yes means User allowed you to publish on that "
             "channel without asking each time - still ask for anything else: login, follow, comment, DM, delete, buy) ==="]
    for c in ch:
        lines.append(f"- [{c['platform']}] {c['name']} | autopost={'yes' if c['autopost'] else 'no'} | "
                     f"lang={c.get('language') or '-'} | schedule={c.get('schedule') or '-'} | {c.get('about') or ''}")
    return "\n".join(lines)


def _autopost_ok(job, label):
    """Browser ka Post/Upload/Publish button: kya User ne is job ke channel par khud post ki ijazat di hai?
    Shartein: label sirf post/publish/upload/share/schedule; job ke goal me us channel ka naam; channel autopost;
    aur browser abhi usi platform ki site par."""
    if not re.search(r"(?i)\b(post|publish|upload|share|schedule|tweet)\b", label or ""):
        return False
    if re.search(r"(?i)\b(buy|pay|order|checkout|delete|remove|follow|subscribe|like|comment|reply|sign|log ?in|donate)\b", label or ""):
        return False
    url = (job.d.get("_url") or "").lower()
    goal = (job.d.get("goal") or "").lower()
    for c in load_channels():
        if c.get("autopost") and c["name"].lower() in goal and any(d in url for d in PLATFORMS.get(c["platform"], ())):
            return True
    return False


def _settings():
    try:
        s = json.loads((BASE / "shared" / "brain3.json").read_text(encoding="utf-8"))
        return s if isinstance(s, dict) else {}
    except Exception:
        return {}


def save_settings(changes):
    s = _settings()
    for k in ("budget", "model", "autopost"):
        if k in changes:
            s[k] = changes[k]
    (BASE / "shared" / "brain3.json").write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
    return s


def sdk_ok():
    try:
        import claude_agent_sdk  # noqa: F401
        return True
    except Exception:
        return False


def _engine():
    e = BASE / "engine" / "claude.exe"
    return str(e) if e.exists() else None


def ready():
    """Naya dimaag chal sakta hai? (SDK + engine + Anthropic key)"""
    if not sdk_ok():
        return False, "Claude Agent SDK nahi mila"
    if not _key():
        return False, "Anthropic key nahi lagi (Jobs page par lagayein)"
    try:
        import claude_agent_sdk
        if not _engine() and not (Path(claude_agent_sdk.__file__).parent / "_bundled" / "claude.exe").exists():
            return False, "Claude engine nahi mila"
    except Exception:
        pass
    return True, "tayyar"


def status():
    ok, why = ready()
    s = _settings()
    return {"ready": ok, "why": why, "model": s.get("model") or MODEL, "budget": float(s.get("budget") or DEFAULT_BUDGET),
            "has_key": bool(_key()), "jobs": list_jobs()[:30], "schedules": load_schedules(), "channels": load_channels()}


# ---------------------------------------------------------------- jobs
def _slug(goal):
    s = re.sub(r"[^a-z0-9]+", "-", goal.lower()).strip("-")[:40].strip("-") or "kaam"
    return time.strftime("%m%d-%H%M-") + s


class Job:
    def __init__(self, data):
        self.d = data
        self.dir = _jobs_dir() / data["id"]
        self.dir.mkdir(parents=True, exist_ok=True)
        self.answer_evt = threading.Event()
        self.answer = None
        self.stop = threading.Event()
        self.thread = None

    @property
    def id(self):
        return self.d["id"]

    def save(self):
        tmp = self.dir / "job.tmp"
        tmp.write_text(json.dumps(self.d, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.dir / "job.json")

    def log(self, msg):
        line = time.strftime("%Y-%m-%d %H:%M:%S ") + str(msg)
        try:
            with open(self.dir / "log.txt", "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass

    def event(self, kind, text, speak=False):
        ev = {"t": time.time(), "kind": kind, "text": str(text)[:600]}
        self.d.setdefault("events", []).append(ev)
        self.d["events"] = self.d["events"][-80:]
        self.d["updated"] = time.time()
        self.save()
        self.log(f"{kind.upper()}: {text}")
        _h("ui_push")({"type": "job_event", "id": self.id, "event": ev, "job": self.public()})
        if speak:
            _h("inject")(f"MARGUS KA KAAM ('{self.d['title']}'): {text} - User ko ek chhoti si line me batao.")

    def public(self):
        d = self.d
        return {k: d.get(k) for k in ("id", "title", "goal", "status", "cost", "budget", "question", "qid", "summary",
                                      "workdir", "created", "updated", "turns", "open_path")} | \
            {"last": (d.get("events") or [{}])[-1].get("text", "")}


def _load_all():
    for f in sorted(_jobs_dir().glob("*/job.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            if d["id"] not in JOBS:
                if d.get("status") in ("working", "starting"):
                    d["status"] = "paused"       # app band hua tha - User kahe to aage
                JOBS[d["id"]] = Job(d)
        except Exception:
            pass


def list_jobs():
    with _LOCK:
        if not JOBS:
            _load_all()
        return [j.public() for j in sorted(JOBS.values(), key=lambda j: -(j.d.get("updated") or 0))]


def _find(ref):
    """id, ya title/goal ka hissa, ya 'last'."""
    list_jobs()
    ref = str(ref or "").strip().lower()
    js = sorted(JOBS.values(), key=lambda j: -(j.d.get("updated") or 0))
    if not ref or ref in ("last", "latest", "akhri", "aakhri"):
        return js[0] if js else None
    for j in js:
        if j.id.lower() == ref:
            return j
    for j in js:
        if ref in (j.d.get("title", "") + " " + j.d.get("goal", "")).lower():
            return j
    return None


def start_job(goal, title="", budget=None, workdir=""):
    ok, why = ready()
    if not ok:
        return {"ok": False, "error": why}
    goal = str(goal or "").strip()
    if len(goal) < 4:
        return {"ok": False, "error": "kaam saaf nahi"}
    jid = time.strftime("%m%d%H%M%S") + "-" + uuid.uuid4().hex[:4]
    wd = Path(workdir) if workdir else PROJECTS / _slug(title or goal)
    wd.mkdir(parents=True, exist_ok=True)
    b = float(budget or _settings().get("budget") or DEFAULT_BUDGET)
    j = Job({"id": jid, "title": (title or goal)[:70], "goal": goal, "status": "starting", "cost": 0.0, "budget": b,
             "workdir": str(wd), "created": time.time(), "updated": time.time(), "events": [], "turns": 0})
    with _LOCK:
        JOBS[jid] = j
    j.save()
    j.event("start", f"Kaam shuru: {j.d['title']}")
    _run(j)
    return {"ok": True, "id": jid, "title": j.d["title"], "workdir": str(wd), "budget": b}


def resume_job(ref, note=""):
    j = _find(ref)
    if not j:
        return {"ok": False, "error": "ye kaam nahi mila"}
    if j.thread and j.thread.is_alive():
        return {"ok": False, "error": "ye kaam pehle se chal raha hai"}
    ok, why = ready()
    if not ok:
        return {"ok": False, "error": why}
    j.d["status"] = "starting"
    j.stop.clear()
    j.save()
    _run(j, note or "Continue the job from where you stopped. Check PLAN.md and the files first.")
    return {"ok": True, "id": j.id}


def stop_job(ref):
    j = _find(ref)
    if not j:
        return {"ok": False, "error": "ye kaam nahi mila"}
    j.stop.set()
    j.answer = "STOP"
    j.answer_evt.set()
    j.d["status"] = "stopped"
    j.save()
    j.event("stop", "User ke kehne par roka")
    return {"ok": True, "id": j.id}


def answer_job(ref, text):
    """User ka jawab (haan/nahi ya likha hua) - sawal wale job ko."""
    js = [j for j in (JOBS.values() if JOBS else []) if j.d.get("status") == "waiting"]
    j = _find(ref) if ref else (sorted(js, key=lambda x: -(x.d.get("updated") or 0))[0] if js else None)
    if not j or j.d.get("status") != "waiting":
        return {"ok": False, "error": "koi kaam jawab ka intezar nahi kar raha"}
    j.answer = str(text or "").strip() or "haan"
    j.answer_evt.set()
    return {"ok": True, "id": j.id}


def job_summary_for_voice():
    js = list_jobs()[:5]
    if not js:
        return "Abhi koi bada kaam nahi chal raha."
    out = []
    for j in js:
        s = {"working": "chal raha hai", "starting": "shuru ho raha hai", "waiting": "aap ke jawab ka intezar",
             "done": "mukammal", "failed": "ruk gaya (masla)", "stopped": "roka gaya", "paused": "ruka hua (aage chal sakta hai)",
             "budget": "kharch ki hadd par ruka"}.get(j["status"], j["status"])
        line = f"'{j['title']}': {s}, kharch ${j.get('cost') or 0:.2f}"
        if j["status"] == "waiting" and j.get("question"):
            line += f". Sawal: {j['question']}"
        elif j.get("last"):
            line += f". Aakhri: {j['last'][:140]}"
        out.append(line)
    return " | ".join(out)


# ---------------------------------------------------------------- engine
SYSTEM_APPEND = """
You are MARGUS, User's autonomous worker on their Windows laptop. Anadia (his voice assistant) hands you jobs.
Work like a senior professional and finish jobs end to end with real, verified results:
- Start by writing PLAN.md in the working folder (goal, deliverables, checklist). Keep it updated.
- Do the work with real tools. Verify for real (run code, run tests, open the page with the browser tool and look, check files exist).
  Never claim something works without checking. If something fails, fix it and check again.
- Quality bar: professional, polished, complete. No placeholders, no lorem ipsum, no half-done parts.
- Research when you need facts or current information (WebSearch/WebFetch) instead of guessing.
- Use subagents (Task) for big independent parts: coder, researcher, social, video.
- Laptop control: use the `laptop` tool (call `laptop_tools` once to see names) for apps, windows, WhatsApp, volume, files outside the project, etc.
  Use `browser` for websites (it is Margus's own browser profile; User logs in there himself). Use `look` to see the screen when needed.
- Send short `progress` updates at real milestones (not every step). Language for User: simple Roman Urdu.
- Ask with `ask_user` only when a decision truly changes the result, or for permission. Never post, send, publish, buy, pay, log in,
  or delete outside the working folder without his explicit yes (the system will also stop you).
- Passwords, OTPs, card numbers: never type or read them; ask User to do that part himself.
- When done: README.md (what, where, how to open/run, simple words), then finish with a short Roman Urdu summary as your final message
  and say which file/folder/URL to open.
"""

def _context_block():
    """Har job me: User ke baare me pakki yaad + training ki fehrist."""
    parts = []
    try:
        mem = _h("mem_context")(3500)
        if mem:
            parts.append("\n\n=== MEMORY (shared with Anadia) ===\n" + str(mem)[:3800])
    except Exception:
        pass
    parts.append(_channels_block())
    try:
        parts.append("\n\n=== TRAINING (read the matching ones with the playbook tool before you start; "
                     "ALWAYS read 00-how-margus-works) ===\n" + playbook_catalog()[:9000])
    except Exception:
        pass
    return "".join(parts)


AGENTS = {
    "coder": ("Builds and fixes software, websites, scripts and automations. Writes complete, tested code.",
              "You are a senior software engineer. Write complete, production-quality code, run it, test it, fix it until it works. Report what you built and how you verified it."),
    "researcher": ("Finds facts, trends, competitors, sources and data on the web and summarizes them.",
                   "You are a meticulous researcher. Search the web, read primary sources, cross-check, and return a concise, sourced summary with links."),
    "social": ("Plans and writes social media content (YouTube, Facebook, TikTok, Instagram, Reddit, X): ideas, scripts, titles, captions, hashtags, schedules, analytics review.",
               "You are a social media growth strategist and copywriter. Produce platform-native content and plans. Never post anything yourself; prepare drafts for approval."),
    "video": ("Produces videos: script to voiceover (TTS), visuals, editing and rendering with ffmpeg, thumbnails.",
              "You are a video producer. Use ffmpeg and available tools to produce finished video files. Verify the output plays (ffprobe) and report the file paths."),
}


_DEL_RE = re.compile(r"(?i)(\bRemove-Item\b|\bri\b|\brm\b|\brmdir\b|\brd\b|\bdel\b|\berase\b|\bunlink\b|shutil\.rmtree|os\.remove|"
                     r"Clear-RecycleBin|\bMove-Item\b.*\$null)")
_POST_RE = re.compile(r"(?i)(-Method\s+(Post|Put|Delete|Patch)|curl\b.*\s-(X|d|F)\b|--data\b|requests\.(post|put|delete)|"
                      r"Send-MailMessage|smtplib)")
# Browser: jin buttons/khaano par dabana "bhejna/post/kharidna/login" ho sakta hai
_ACT_LABEL = re.compile(r"(?i)\b(post|send|publish|upload|share|tweet|reply|comment|submit|buy|purchase|order|checkout|pay|"
                        r"donate|subscribe|follow|like|delete|remove|sign ?in|log ?in|sign ?up|confirm|bhej|kharid)\b")
_COMPOSE_LABEL = re.compile(r"(?i)(message|comment|reply|post|tweet|caption|what'?s on your mind|write something|status)")


def _paths(cmd):
    """Command me jitne raaste (Windows, Git-Bash, ghar wale) - quote samait."""
    out = []
    for m in re.finditer(r'"([^"]+)"|\'([^\']+)\'', cmd):
        q = m.group(1) or m.group(2)
        if re.match(r"(?i)([a-z]:[\\/]|/[a-z]/|~[\\/]|\$home|\$env:|%userprofile%|\.\.[\\/])", q):
            out.append(q)
    out += re.findall(r"(?i)(?<![\w\"'])(?:[a-z]:[\\/][^\s'\";|&<>]*|/[a-z]/[^\s'\";|&<>]*|~[\\/]?[^\s'\";|&<>]*|"
                      r"\$home[^\s'\";|&<>]*|\$env:\w+[^\s'\";|&<>]*|%userprofile%[^\s'\";|&<>]*|\.\.[\\/][^\s'\";|&<>]*)", cmd)
    return out


def _norm(p, wd):
    """Git-Bash (/c/x), ~, $HOME, %USERPROFILE% ko asal Windows raaste me."""
    s = str(p).strip().strip('"').strip("'")
    home = str(Path.home())
    s = re.sub(r"(?i)^(\$home|\$env:userprofile|%userprofile%|~)", lambda m: home, s)
    m = re.match(r"^/([a-zA-Z])/(.*)$", s)
    if m:
        s = f"{m.group(1)}:/{m.group(2)}"
    q = Path(s).expanduser()
    return (wd / q).resolve() if not q.is_absolute() else q.resolve()


def _policy(job, tool, inp):
    """Margus ki hifazat: ('allow'|'ask'|'deny', wajah). Review 2026-12-14: Git-Bash raaste, rm, browser buttons."""
    wd = Path(job.d["workdir"]).resolve()
    name = tool.split("__")[-1]
    allowed = [Path(x) for x in job.d.get("allow_dirs") or []]

    def inside(p, for_delete=False):
        try:
            q = _norm(p, wd)
        except Exception:
            return False
        if q == wd or wd in q.parents:
            return True
        if not for_delete:
            for a in allowed:
                if q == a or a in q.parents:
                    return True
        return False

    if tool in ("Read", "Glob", "Grep", "WebSearch", "WebFetch", "TodoWrite", "Task", "Agent", "NotebookRead"):
        return "allow", ""
    if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        p = inp.get("file_path") or inp.get("notebook_path") or ""
        return ("allow", "") if inside(p) else ("ask", f"project folder se bahar file badalna: {p}")
    if tool in ("Bash", "PowerShell"):
        cmd = str(inp.get("command") or "")
        try:
            import margus_shell
            kind, why = margus_shell.classify_powershell(cmd)
        except Exception:
            kind, why = "write", "jaanch nahi ho saki"
        if kind == "blocked":
            return "deny", why
        paths = _paths(cmd)
        if _POST_RE.search(cmd):
            return "ask", "ye command internet par kuch bhej/badal sakta hai: " + cmd[:120]
        if _DEL_RE.search(cmd):
            bad = [x for x in paths if not inside(x, for_delete=True)]
            if bad or re.search(r"(?i)\brm\b[^|;&]*\s-[a-z]*r[a-z]*f?\s+(\*|\.|/)(\s|$)", cmd):
                return "ask", "project folder se bahar kuch mitana: " + ", ".join(bad[:3] or [cmd[:80]])
        if kind == "write" or re.search(r"(?i)\b(mv|cp|Move-Item|Copy-Item|Rename-Item|New-Item|Set-Content|Out-File|mkdir|robocopy|xcopy)\b", cmd):
            bad = [x for x in paths if not inside(x)]
            if bad:
                return "ask", "project folder se bahar badlav: " + ", ".join(bad[:3])
        return "allow", ""
    if name == "laptop":
        t = str(inp.get("tool") or "")
        a = json.dumps(inp.get("args") or {}, ensure_ascii=False)
        danger = False
        try:
            import margus_danger
            danger = bool(margus_danger.is_danger(t))
        except Exception:
            pass
        if danger or re.search(r"(confirm_whatsapp_send|send_email|whatsapp_call|shutdown|restart|delete|empty_recycle|force_kill|"
                               r"move_file|run_powershell|run_python|email_compose|whatsapp_file)", t):
            return "ask", f"laptop: {t} {a[:140]}"
        return "allow", ""
    if name == "browser":
        argv = [str(x) for x in (inp.get("args") or [])]
        verb = (argv[0] if argv else "").lower()
        if verb in ("click", "dblclick", "check", "select", "upload", "press", "keyboard", "type", "fill"):
            label = _ref_label(job, argv[1] if len(argv) > 1 else "")
            if verb in ("click", "dblclick", "check") and (_ACT_LABEL.search(label) or _ACT_LABEL.search(" ".join(argv[1:]))):
                if _autopost_ok(job, label):
                    return "allow", ""
                return "ask", f"browser me '{label or argv[1:]}' dabana (shayad bhejna/post/kharidna/login)"
            if verb == "upload":
                return "ask", "browser me file upload: " + " ".join(argv[1:])[:120]
            if verb in ("press", "keyboard") and "enter" in " ".join(argv[1:]).lower() and _COMPOSE_LABEL.search(job.d.get("last_fill", "")):
                return "ask", f"browser me '{job.d.get('last_fill')}' wala message/post Enter se bhejna"
            if verb in ("fill", "type"):
                job.d["last_fill"] = label
                if re.search(r"(?i)(password|passcode|otp|cvv|card number|pin)", label):
                    return "deny", "password/OTP/card wale khaane me Margus kabhi nahi likhta - User khud bhare"
        return "allow", ""
    return "allow", ""


def _ref_label(job, ref):
    """agent-browser ke aakhri snapshot se @eN ka naam (button "Post" [ref=e5])."""
    ref = str(ref or "").lstrip("@")
    if not ref:
        return ""
    snap = job.d.get("_snap", "")
    m = re.search(r'([a-z]+)\s+"([^"]*)"[^\n]*\[ref=' + re.escape(ref) + r'\]', snap)
    return (m.group(1) + " " + m.group(2)).strip() if m else ""


def _remember_dirs(job, tool, inp):
    wd = Path(job.d["workdir"]).resolve()
    cand = [inp.get("file_path") or ""] if tool in ("Write", "Edit", "MultiEdit") else _paths(str(inp.get("command") or ""))
    keep = set(job.d.get("allow_dirs") or [])
    for c in cand:
        try:
            q = _norm(c, wd)
            d = q if q.is_dir() else q.parent
            if d != d.parent and len(d.parts) > 3:      # drive ya ghar ka poora folder kabhi nahi
                keep.add(str(d))
        except Exception:
            pass
    job.d["allow_dirs"] = sorted(keep)[:20]
    job.save()


def _ask(job, question, kind="sawal", timeout=900):
    """User se poochho (awaaz + Jobs page) aur jawab ka intezar."""
    job.answer = None
    job.answer_evt.clear()
    job.d["status"] = "waiting"
    job.d["question"] = question
    job.d["qid"] = uuid.uuid4().hex[:6]
    job.save()
    job.event("ask", question)
    _h("ui_push")({"type": "job_ask", "id": job.id, "qid": job.d["qid"], "question": question, "kind": kind, "title": job.d["title"]})
    _h("inject")(f"MARGUS KO AAP KI ZAROORAT ('{job.d['title']}'): {question} - User se ye seedha poochho; "
                 f"wo jo kahe wo job_answer tool se Margus ko do.")
    got = job.answer_evt.wait(timeout)
    job.d["question"] = ""
    job.d["status"] = "working"
    job.save()
    if not got:
        return None
    return job.answer


def _yes(ans):
    return bool(ans) and bool(re.match(r"\s*(haan|han|ji|jee|yes|ok|okay|theek|thik|kar do|kardo|bhej do|go|allow|zaroor|bilkul)", ans, re.I))


def _run(job, prompt=None):
    t = threading.Thread(target=lambda: asyncio.run(_job_main(job, prompt)), daemon=True, name=f"job-{job.id}")
    job.thread = t
    t.start()


async def _job_main(job, prompt=None):
    from claude_agent_sdk import (AssistantMessage, SystemMessage, ClaudeAgentOptions, ClaudeSDKClient, PermissionResultAllow,
                                  PermissionResultDeny, ResultMessage, TextBlock, ToolUseBlock, create_sdk_mcp_server,
                                  tool)
    try:
        from claude_agent_sdk import AgentDefinition
    except Exception:
        AgentDefinition = None

    # ---- Margus ke apne auzaar ----
    @tool("laptop", "Run one of Margus's laptop tools (apps, windows, WhatsApp, volume, files, system...). "
                    "Call laptop_tools first to get exact names and their arguments.", {"tool": str, "args": dict})
    async def t_laptop(a):
        name = str(a.get("tool") or "")
        args = a.get("args") or {}
        if name in ("start_job", "job_status", "job_answer", "stop_job"):
            return {"content": [{"type": "text", "text": "ye Anadia ke tools hain"}]}
        res = await asyncio.to_thread(_h("tool_exec"), name, args)
        return {"content": [{"type": "text", "text": str(res)[:12000]}]}

    @tool("laptop_tools", "List Margus's laptop tools with a one-line description and argument names.", {})
    async def t_list(a):
        return {"content": [{"type": "text", "text": str(_h("tool_names")() or "")[:30000]}]}

    @tool("browser", "Control Margus's own browser (agent-browser CLI). args examples: ['open','https://x.com'], "
                     "['snapshot','-i'] (interactive elements with @refs), ['click','@e3'], ['fill','@e2','text'], "
                     "['get','text','body'], ['screenshot','C:/path/shot.png'], ['back'], ['press','Enter'].", {"args": list})
    async def t_browser(a):
        try:
            import margus_browser
            margus_browser.init(BASE)
            argv = [str(x) for x in (a.get("args") or [])]
            if argv and argv[0] == "open":
                await asyncio.to_thread(margus_browser.ensure, "margus")
            r = await asyncio.to_thread(margus_browser.ab, "margus", argv, 90)
            txt = r if isinstance(r, str) else json.dumps(r, ensure_ascii=False, default=str)
            if argv and argv[0] in ("snapshot", "open", "click", "back", "forward", "reload"):
                job.d["_snap"] = txt[-60000:]
            if argv and argv[0] == "open" and len(argv) > 1:
                job.d["_url"] = argv[1][:300]
            m_url = re.search(r"https?://[^\s\"']+", txt[:400])
            if m_url and argv and argv[0] in ("open", "click", "back", "forward", "reload", "snapshot"):
                job.d["_url"] = m_url.group(0)[:300]
        except Exception as e:
            txt = f"browser masla: {e}"
        return {"content": [{"type": "text", "text": txt[:20000]}]}

    @tool("look", "Take a screenshot of User's screen and return it so you can see it.", {})
    async def t_look(a):
        p = await asyncio.to_thread(_h("screenshot"), "brain3")
        try:
            import base64
            from PIL import Image
            im = Image.open(p).convert("RGB")
            im.thumbnail((1600, 1600))
            fp = Path(str(p) + ".jpg")
            im.save(fp, "JPEG", quality=75)
            b = base64.b64encode(fp.read_bytes()).decode()
            return {"content": [{"type": "image", "data": b, "mimeType": "image/jpeg"}]}
        except Exception as e:
            return {"content": [{"type": "text", "text": f"screenshot masla: {e}"}]}

    @tool("ask_user", "Ask User a question or for permission and wait for his answer (up to 15 min).", {"question": str})
    async def t_ask(a):
        ans = await asyncio.to_thread(_ask, job, str(a.get("question") or ""))
        if ans == "STOP":
            return {"content": [{"type": "text", "text": "User ne kaam rok diya. Stop now."}]}
        return {"content": [{"type": "text", "text": f"User: {ans}" if ans else "User ne 15 minute me jawab nahi diya. "
                                                                                 "Jo ho sake wo karo, faisla wala hissa chhor do aur bata do."}]}

    @tool("progress", "Tell User a short milestone update (Roman Urdu). speak=true only for important news.", {"text": str, "speak": bool})
    async def t_progress(a):
        job.event("progress", str(a.get("text") or ""), speak=bool(a.get("speak")))
        return {"content": [{"type": "text", "text": "ok"}]}

    @tool("playbook", "Margus's training: how to do each kind of job (YouTube, social media, video/ffmpeg, websites, software, "
                      "research, files, Windows, drama business, and 60+ skills). No name = list all; with name = read it.",
          {"name": str})
    async def t_playbook(a):
        nm = str(a.get("name") or "").strip()
        return {"content": [{"type": "text", "text": read_playbook(nm) if nm else playbook_catalog()}]}

    @tool("memory_recall", "Search Margus's shared long-term memory about User, people, channels, projects, preferences.",
          {"query": str})
    async def t_recall(a):
        r = await asyncio.to_thread(_h("mem_recall"), str(a.get("query") or ""))
        return {"content": [{"type": "text", "text": str(r or "Kuch nahi mila.")[:8000]}]}

    @tool("memory_save", "Save a durable fact to Margus's long-term memory (key like 'channel:my-channel:stats', "
                         "'user:pasand:x', 'person:name'). Only lasting facts, never secrets or passwords.",
          {"key": str, "value": str, "category": str})
    async def t_save(a):
        r = await asyncio.to_thread(_h("mem_save"), str(a.get("key") or ""), str(a.get("value") or ""),
                                    str(a.get("category") or "work"))
        return {"content": [{"type": "text", "text": str(r or "ok")}]}

    server = create_sdk_mcp_server(name="margus", version="3.1.0", tools=[t_laptop, t_list, t_browser, t_look, t_ask, t_progress,
                                                                          t_playbook, t_recall, t_save])

    async def can_use(tool_name, inp, ctx):
        if job.stop.is_set():
            return PermissionResultDeny(message="User ne kaam rok diya", interrupt=True)
        verdict, why = _policy(job, tool_name, inp or {})
        if verdict == "allow":
            return PermissionResultAllow()
        if verdict == "deny":
            job.event("blocked", f"{tool_name}: {why}")
            return PermissionResultDeny(message=f"Margus ki hifazat ne roka: {why}. Doosra mehfooz tareeqa dhoondo.")
        ans = await asyncio.to_thread(_ask, job, f"Ijazat chahiye: {why}. Kar dun?", "ijazat")
        if ans == "STOP":
            return PermissionResultDeny(message="User ne kaam rok diya", interrupt=True)
        if _yes(ans):
            job.event("allowed", why)
            if tool_name.endswith("__laptop"):
                ni = dict(inp or {})
                ni["args"] = dict(ni.get("args") or {}, confirm=True)
                return PermissionResultAllow(updated_input=ni)
            if tool_name in ("Write", "Edit", "MultiEdit") or "bahar badlav" in why:
                _remember_dirs(job, tool_name, inp or {})
            return PermissionResultAllow()
        job.event("denied", why)
        return PermissionResultDeny(message=f"User ne mana kiya ({ans or 'jawab nahi'}). Ye mat karo; baqi kaam jari rakho ya bata do.")

    agents = None
    if AgentDefinition:
        agents = {k: AgentDefinition(description=v[0], prompt=v[1], model="inherit") for k, v in AGENTS.items()}
    s = _settings()
    wd = Path(job.d["workdir"])
    env = {"ANTHROPIC_API_KEY": _key(), "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}
    opts = dict(
        system_prompt={"type": "preset", "preset": "claude_code", "append": SYSTEM_APPEND + _context_block()},
        model=s.get("model") or MODEL,
        fallback_model=FALLBACK,
        cwd=str(wd),
        add_dirs=[str(d) for d in USER_DIRS if d.exists()],
        mcp_servers={"margus": server},
        allowed_tools=["mcp__margus__laptop_tools", "mcp__margus__look", "mcp__margus__ask_user", "mcp__margus__progress",
                       "mcp__margus__playbook", "mcp__margus__memory_recall", "mcp__margus__memory_save"],
        can_use_tool=can_use,
        permission_mode="default",
        setting_sources=[],
        max_budget_usd=max(0.2, float(job.d.get("budget") or DEFAULT_BUDGET) - float(job.d.get("cost") or 0)),
        env=env,
        stderr=lambda line: job.log("ENGINE: " + str(line)[:300]),
    )
    if agents:
        opts["agents"] = agents
    if _engine():
        opts["cli_path"] = _engine()
    if job.d.get("session_id"):
        opts["resume"] = job.d["session_id"]
    try:
        options = ClaudeAgentOptions(**opts)
    except TypeError:
        for k in ("fallback_model", "stderr", "agents"):
            opts.pop(k, None)
        options = ClaudeAgentOptions(**opts)

    first = prompt or (f"JOB from User: {job.d['goal']}\n\nWorking folder: {wd}\n"
                       f"Budget: ${job.d.get('budget')}. Finish completely and verify.")
    job.d["status"] = "working"
    job.save()
    job.event("working", "Margus kaam par lag gaya")
    last_text = ""
    try:
        async with ClaudeSDKClient(options=options) as client:
            await client.query(first)
            async for msg in client.receive_response():
                if job.stop.is_set():
                    try:
                        await client.interrupt()
                    except Exception:
                        pass
                    break
                if isinstance(msg, SystemMessage) and getattr(msg, "subtype", "") == "init":
                    sid = (getattr(msg, "data", None) or {}).get("session_id")
                    if sid:
                        job.d["session_id"] = sid
                        job.save()
                if isinstance(msg, AssistantMessage):
                    for b in msg.content:
                        if isinstance(b, TextBlock) and b.text.strip():
                            last_text = b.text.strip()
                            job.log("SOCH: " + last_text[:400])
                        elif isinstance(b, ToolUseBlock):
                            job.d["turns"] = int(job.d.get("turns") or 0) + 1
                            job.event("tool", _tool_line(b.name, b.input))
                elif isinstance(msg, ResultMessage):
                    job.d["session_id"] = msg.session_id
                    job.d["cost"] = round(float(job.d.get("cost") or 0) + float(msg.total_cost_usd or 0), 4)
                    if msg.result:
                        last_text = msg.result.strip()
                    sub = getattr(msg, "subtype", "") or ""
                    if "budget" in sub:
                        job.d["status"] = "budget"
                    elif msg.is_error:
                        job.d["status"] = "failed"
                    else:
                        job.d["status"] = "done"
        if job.stop.is_set():
            job.d["status"] = "stopped"
    except Exception as e:  # noqa: BLE001
        job.d["status"] = "budget" if "budget" in (str(e) + str(getattr(e, "subtype", ""))).lower() else "failed"
        job.log(f"MASLA: {type(e).__name__}: {e}")
        last_text = last_text or f"Masla: {e}"
    job.d["summary"] = last_text[:3000]
    m = re.search(r"([A-Za-z]:\\[^\n\"'`]+?\.(html|mp4|pdf|docx|xlsx|png|jpg|txt|md|py|zip))", last_text)
    job.d["open_path"] = m.group(1) if m else job.d.get("workdir")
    job.save()
    msg = {"done": "Kaam mukammal", "failed": "Kaam me masla aa gaya", "budget": "Kharch ki hadd par ruk gaya",
           "stopped": "Kaam roka gaya"}.get(job.d["status"], job.d["status"])
    job.event(job.d["status"], f"{msg}. {last_text[:300]}", speak=job.d["status"] in ("done", "failed", "budget"))
    _h("ui_push")({"type": "jobs", "jobs": list_jobs()[:30]})


def _tool_line(name, inp):
    n = name.split("__")[-1]
    inp = inp or {}
    if n in ("Write", "Edit", "MultiEdit"):
        return f"{n}: {Path(str(inp.get('file_path', ''))).name}"
    if n in ("Bash", "PowerShell"):
        return f"Command: {str(inp.get('command', ''))[:90]}"
    if n == "WebSearch":
        return f"Talash: {inp.get('query', '')}"
    if n == "WebFetch":
        return f"Parh raha: {str(inp.get('url', ''))[:90]}"
    if n == "laptop":
        return f"Laptop: {inp.get('tool')}"
    if n == "browser":
        return "Browser: " + " ".join(str(x) for x in (inp.get("args") or []))[:90]
    if n in ("Task", "Agent"):
        return f"Saathi ({inp.get('subagent_type', '')}): {str(inp.get('description', ''))[:80]}"
    return n


# ---------------------------------------------------------------- schedules
def load_schedules():
    try:
        return json.loads((_jobs_dir() / "schedules.json").read_text(encoding="utf-8"))
    except Exception:
        return []


def save_schedules(items):
    (_jobs_dir() / "schedules.json").write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")


def add_schedule(goal, when, title=""):
    """when: 'daily 09:00' | 'weekly mon 18:30'"""
    if not re.fullmatch(r"(daily \d{1,2}:\d{2}|weekly (mon|tue|wed|thu|fri|sat|sun) \d{1,2}:\d{2})", when.strip().lower()):
        return {"ok": False, "error": "waqt ki shakl: 'daily 09:00' ya 'weekly mon 18:30'"}
    items = load_schedules()
    it = {"id": uuid.uuid4().hex[:6], "goal": goal, "title": title or goal[:60], "when": when.strip().lower(), "last": ""}
    items.append(it)
    save_schedules(items)
    return {"ok": True, **it}


def remove_schedule(sid):
    items = [x for x in load_schedules() if x.get("id") != sid]
    save_schedules(items)
    return {"ok": True}


def schedule_tick(now=None):
    """Har minute: jo waqt aa gaya us ka naya job (din me ek dafa)."""
    now = now or time.localtime()
    items, changed = load_schedules(), False
    days = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
    for it in items:
        parts = it["when"].split()
        hhmm = parts[-1]
        h, m = (int(x) for x in hhmm.split(":"))
        due = (now.tm_hour, now.tm_min) >= (h, m)
        if parts[0] == "weekly" and days[now.tm_wday] != parts[1]:
            due = False
        stamp = time.strftime("%Y-%m-%d", now)
        if due and it.get("last") != stamp:
            it["last"] = stamp
            changed = True
            r = start_job(it["goal"], title=it.get("title", ""))
            if not r.get("ok"):
                _h("ui")("sys", f"Schedule '{it.get('title')}' nahi chala: {r.get('error')}")
    if changed:
        save_schedules(items)


def _schedule_loop():
    while True:
        try:
            if load_schedules():
                schedule_tick()
        except Exception as e:  # noqa: BLE001
            print("BRAIN3 SCHEDULE:", e)
        time.sleep(60)


def init(base, **hooks):
    global BASE
    BASE = Path(base)
    HOOKS.update(hooks)
    list_jobs()
    threading.Thread(target=_schedule_loop, daemon=True, name="brain3-schedule").start()


if __name__ == "__main__":
    print(json.dumps(status(), ensure_ascii=False, indent=1)[:2000])
