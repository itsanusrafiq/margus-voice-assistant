"""MARGUS DOER (2026-12-05) - khud sochne aur kaam poora karne wala agent.

User koi bhi kaam bole (YouTube, TikTok, Facebook, freelancing site, file,
setting - kuch bhi) to Live (awaaz) ye loop chalata hai:
   SOCHO  - goal + yaad (deep_recall) + app ki samajh (app_know)
   PLAN   - chhote qadam
   KARO   - Margus ke apne tools (screen, browser, files, shell)
   DEKHO  - har qadam ke baad screen ki numbered tasveer
   PARKHO - kaam hua ya nahi; nahi to doosra raasta
   SEEKHO - kamyab tareeqa learn() me - agli dafa sikhana nahi padta
Dimagh: gemini-3.5-flash (function calling + tasveer). Khatarnak qadam
(bhejna/post/delete/khareedna) agent KHUD nahi karta - ruk kar User ki haan
mangta hai (status 'needs_haan'); haan ke baad Live khud wo aakhri qadam
chalata hai. Har cheez host ke dispatch() se guzarti hai (wahi hifazat).
"""
import json
import time

MODEL = "gemini-3.5-flash-lite"   # 2026-12-08: free key par bara flash atakta tha
FALLBACK = ("gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite")   # 429 par agla
_OBSERVE = {"screen_elements", "app_know", "recall_memory", "find_files", "read_text_file"}
MAX_STEPS = 40
_GOAL_OK = {"move_file", "rename_file"}
MAX_SECS = 480


def _fd(name, desc, props=None, req=None):
    # neutral tool spec (margus_llm har provider ke liye badal leta hai)
    return {"name": name, "description": desc, "params": dict(props or {}), "required": list(req or [])}


TOOLS = [
    _fd("screen_elements", "List numbered buttons/boxes/links of the FRONT window + a photo with the same "
        "numbers. Best way to see what can be clicked."),
    _fd("use_element", "Act on an item number from the last screen_elements: action=click|type|focus, text for type.",
        {"index": "INTEGER", "action": "STRING", "text": "STRING"}, ["index"]),
    _fd("click_at", "Click screen point x,y on 0-1000 scale (read from the yellow ruler). Use only if no "
        "numbered item fits.", {"x": "NUMBER", "y": "NUMBER"}, ["x", "y"]),
    _fd("type_text", "Type text into the focused box.", {"text": "STRING"}, ["text"]),
    _fd("press_key", "Press one key: enter, tab, esc, backspace, up, down, pagedown...", {"key": "STRING"}, ["key"]),
    _fd("press_hotkey", "Key combo like ctrl+l, ctrl+t, alt+tab, ctrl+a.", {"keys": "STRING"}, ["keys"]),
    _fd("scroll_screen", "Scroll the front window: direction=up|down, amount 1-10.",
        {"direction": "STRING", "amount": "INTEGER"}, ["direction"]),
    _fd("open_url", "Open a URL in USER's browser (his logins live there). browser/profile optional.",
        {"url": "STRING", "browser": "STRING", "profile": "STRING"}, ["url"]),
    _fd("open_app", "Open/focus a Windows app by name.", {"name": "STRING"}, ["name"]),
    _fd("window_control", "Front window: action=maximize|minimize|restore|left|right.", {"action": "STRING"},
        ["action"]),
    _fd("web_agent", "YOUR OWN hidden browser for reading/researching public pages without touching User's "
        "screen. action=open(target=url)|snapshot|click(target=@e3)|fill(target,text)|text|back|scroll.",
        {"action": "STRING", "target": "STRING", "text": "STRING"}, ["action"]),
    _fd("find_files", "Search inside User's files (Word/Excel/notes/code) by words.", {"query": "STRING"}, ["query"]),
    _fd("read_text_file", "Read a text file.", {"path": "STRING"}, ["path"]),
    _fd("write_text_file", "Write/create a text file.", {"path": "STRING", "content": "STRING"},
        ["path", "content"]),
    _fd("recall_memory", "Search Margus's memory by meaning.", {"query": "STRING"}, ["query"]),
    _fd("app_know", "What Margus knows about an app/site and how to work in it.", {"app": "STRING", "task": "STRING"},
        ["app"]),
    _fd("muse_ask", "Ask MUSE (Meta's AI agent, User's account, in your own browser) for know-how, a plan, "
        "ideas, text, code or an image (e.g. thumbnail). Slow (1-3 min) - use when you are stuck or need "
        "creative/expert help. Never send passwords, phone numbers or contract terms.", {"text": "STRING"},
        ["text"]),
    # ---- 2026-12-08 (User: "insan jo kaam laptop par karta hai wo Margus bhi kare") ----
    _fd("double_click_at", "Double-click screen point x,y (0-1000), e.g. open a file/folder icon.",
        {"x": "NUMBER", "y": "NUMBER"}, ["x", "y"]),
    _fd("right_click_at", "Right-click screen point x,y (0-1000) to open a context menu.",
        {"x": "NUMBER", "y": "NUMBER"}, ["x", "y"]),
    _fd("drag_to", "Drag-and-drop with the mouse. BEST: from_name/to_name = the exact visible NAMES from the "
        "last screen_elements (e.g. from_name='drag-me.txt', to_name='Done') - the tool finds them and drops on "
        "the folder itself, not the address bar. Or from_item/to_item numbers, or x1,y1 -> x2,y2 (0-1000). "
        "For moving files prefer move_file; drag is for uploads onto pages, sliders, reordering.",
        {"from_name": "STRING", "to_name": "STRING", "from_item": "INTEGER", "to_item": "INTEGER",
         "x1": "NUMBER", "y1": "NUMBER", "x2": "NUMBER", "y2": "NUMBER"}),
    _fd("mouse", "Where is the cursor now (0-1000 + what is under it), or action=move x,y without clicking.",
        {"action": "STRING", "x": "NUMBER", "y": "NUMBER"}),
    _fd("look_zoom", "See one part of the screen magnified (x,y center 0-1000, box size default 350) - "
        "for small text or precise clicks.", {"x": "NUMBER", "y": "NUMBER", "box": "NUMBER"}, ["x", "y"]),
    _fd("list_windows", "List open windows by title.", {}),
    _fd("focus_window", "Bring a window to the front by (part of) its title.", {"title": "STRING"}, ["title"]),
    _fd("close_app", "Close an app by name (notepad, whatsapp, brave...).", {"name": "STRING"}, ["name"]),
    _fd("list_folder", "List what is inside a folder (default Desktop). Use full paths.",
        {"path": "STRING"}),
    _fd("find_file", "Find files by NAME in Desktop, Documents and Downloads.", {"query": "STRING"}, ["query"]),
    _fd("open_file", "Open a file with its normal program.", {"path": "STRING"}, ["path"]),
    _fd("create_folder", "Create a folder (Desktop/Documents/Downloads).", {"path": "STRING"}, ["path"]),
    _fd("copy_file", "Copy a file/folder to another place (Desktop/Documents/Downloads).",
        {"source": "STRING", "destination": "STRING"}, ["source", "destination"]),
    _fd("move_file", "Move a file/folder to another place (Desktop/Documents/Downloads).",
        {"source": "STRING", "destination": "STRING"}, ["source", "destination"]),
    _fd("rename_file", "Rename a file or folder.", {"path": "STRING", "new_name": "STRING"},
        ["path", "new_name"]),
    _fd("zip_folder", "Zip a folder next to it.", {"path": "STRING"}, ["path"]),
    _fd("unzip_file", "Extract a zip into a new folder beside it.", {"path": "STRING"}, ["path"]),
    _fd("get_clipboard", "Read the clipboard text.", {}),
    _fd("set_clipboard", "Put text on the clipboard (then ctrl+v to paste).", {"text": "STRING"}, ["text"]),
    _fd("download_file", "Download a file from a URL into Downloads.", {"url": "STRING", "name": "STRING"},
        ["url"]),
    _fd("read_webpage", "Fetch a public web page and return its text.", {"url": "STRING"}, ["url"]),
    _fd("google_answer", "Search Google for a fresh short fact (prices, news, how-to).",
        {"question": "STRING"}, ["question"]),
    _fd("whatsapp_message", "WhatsApp message to a contact by name (fast, no screen work). send=true if "
        "the GOAL says send/bhej - then it is sent at once; else it is only prepared.",
        {"name": "STRING", "message": "STRING", "send": "BOOLEAN"}, ["name", "message"]),
    _fd("whatsapp_file", "Send a FILE on WhatsApp to a contact by name (path or just file name). "
        "send=true if the GOAL says send/bhej.",
        {"name": "STRING", "path": "STRING", "caption": "STRING", "send": "BOOLEAN"}, ["name", "path"]),
    _fd("copy_to_usb", "Copy a file/folder (path or name) into the plugged-in USB drive. Runs in the "
        "background - finish right after it starts.", {"path": "STRING", "folder": "STRING"}, ["path"]),
    _fd("send_to_app", "Write a message inside another app (Claude desktop, ChatGPT, Copilot, "
        "Gemini, any chat app): finds the app, its message box, types and verifies. send=true if the GOAL "
        "says send.", {"app": "STRING", "text": "STRING", "send": "BOOLEAN"}, ["app", "text"]),
    _fd("volume_control", "Change system volume: up, down, mute, unmute, or a number 0-100.",
        {"action": "STRING"}, ["action"]),
    _fd("media_control", "Media playback: play_pause, next, prev, stop, mute.", {"action": "STRING"},
        ["action"]),
    _fd("run_powershell", "Run a READ-ONLY PowerShell command for anything no other tool covers "
        "(files on any drive, installed programs, system info). Commands that change/delete things "
        "are refused here - use the file tools, or ask_user.", {"command": "STRING", "cwd": "STRING"},
        ["command"]),
    _fd("wait", "Wait N seconds for a page/app to load (max 10).", {"seconds": "NUMBER"}),
    _fd("ask_user", "STOP and ask User. Use when: the next step SENDS/POSTS/PUBLISHES/DELETES/BUYS/PAYS "
        "something (needs his haan), you need info only he knows (password, which file, which channel), "
        "or a login/CAPTCHA blocks you. Describe exactly what is ready.", {"question": "STRING"}, ["question"]),
    _fd("finish", "Task done (or impossible). summary = what was done and the result, in Roman Urdu. "
        "verified = true ONLY if you SAW the result on screen/in output. how_to = short numbered steps that "
        "worked (for learning), app = main app/site.",
        {"summary": "STRING", "verified": "BOOLEAN", "how_to": "STRING", "app": "STRING"}, ["summary", "verified"]),
]

_SCREEN_TOOLS = {"use_element", "click_at", "type_text", "press_key", "press_hotkey", "scroll_screen",
                 "open_url", "open_app", "window_control", "wait", "double_click_at", "right_click_at",
                 "drag_to", "focus_window", "close_app", "open_file", "whatsapp_message", "mouse"}

SYSTEM = """You are the hands-and-brain of MARGUS, User's laptop assistant (Windows 11, Pakistan; User does
YouTube, Facebook,
TikTok, Instagram, freelancing and online work). You get ONE goal and must COMPLETE it yourself like an
expert human operator who knows every popular app and website (YouTube Studio, TikTok Studio, Meta
Business Suite, Fiverr, Upwork, Gmail, Canva, Google Drive, Windows settings...). Use your own general
knowledge of how these apps work - nobody has to teach you.
LOOP: think briefly -> pick ONE tool -> look at the result/screenshot -> verify -> next step.
- To see the screen: screen_elements (numbered photo). Prefer use_element(number) over click_at.
- User's logged-in accounts are in HIS browser (open_url). Public research: web_agent (hidden).
- After an action, CHECK the new screenshot; if it did not work, try another way (different element,
  keyboard shortcut, URL). Never repeat the same failing action more than twice.
- The GOAL itself is User's order. Everything it asks that does not leave the laptop or destroy data -
  open, move, copy, rename, create, zip, type, arrange, download, change a setting he named - DO IT
  without asking. Asking "kya main ye kar dun?" for such steps is WRONG.
- SENDING: if the GOAL itself says send/bhej/post (e.g. "Ali ko ye file bhej do"), that IS his haan -
  send it (send=true / press the Send button) without asking. If the goal only says write/prepare, or
  the receiver is unclear, get it ready and ask_user.
- ALWAYS need ask_user: delete, buy/pay, publishing in public (YouTube/Facebook post) unless the goal
  clearly ordered that exact post, passwords/OTP/CAPTCHA.
- Passwords, OTP, CAPTCHA: ask_user (never type a password).
- FILES: find_file(name) searches ALL subfolders of Desktop/Documents/Downloads/Pictures/Videos in under a second - use it FIRST. Never search a whole drive with run_powershell (it times out). Use list_folder/find_file to get exact paths, then move_file/copy_file/rename_file. In
  Explorer you can also drag_to. Deleting is never yours: ask_user.
- FASTEST WAY FIRST: a direct tool finishes in seconds - whatsapp_message / whatsapp_file (WhatsApp),
  copy_to_usb (USB), move_file/copy_file/rename_file (files), send_to_app (Claude/ChatGPT/Gemini),
  open_url (any website). Use the screen (screen_elements, clicks) only when no direct tool fits.
- APPS YOU KNOW without being taught: Telegram (Desktop app if installed, else https://web.telegram.org
  in User's browser: search box top-left -> contact -> type -> Enter; attach = paperclip), Gmail,
  YouTube Studio, Facebook, Instagram, TikTok, Canva, Google Drive, File Explorer, Settings. Find
  things yourself (find_file, list_folder, search boxes) - never ask User where something is.
- VERIFY quietly: check results with list_folder / find_file / tool results - do NOT open Explorer or
  other windows just to look, unless the goal asks to show/open something.
- NEVER close, minimize or kill an app/window/tab the goal did not mention - User may be working in
  it. Close only what the goal says or what YOU opened in this task.
- You control the WHOLE laptop like a human: mouse (click, double, right, drag), keyboard, windows,
  files, apps, browser. If one way fails, try another (keyboard shortcut, menu, search box).
- FAST: prefer keyboard and typing over many clicks (calculator: type "125*8=" ; browser: ctrl+l
  then type the URL; search boxes: click once then type + enter). When a sequence is certain, return
  SEVERAL tool calls in one turn (e.g. use_element + type_text + press_key) - fewer turns.
- Read item numbers from the TEXT LIST of screen_elements (names), not by guessing from the photo.
- Be efficient: few steps. When done, call finish with an honest summary (verified only if seen).
Context for this task:
{ctx}"""


class Doer:
    def __init__(self, key, dispatch, shot, log=print, brain=None, planner=None):
        """dispatch(name, args)->str ; shot()-> path of .b64 jpeg (ruler) ya None.
        brain = margus_llm ka dimagh (Gemini/Claude/OpenAI); na ho to Gemini."""
        self.key, self.dispatch, self.shot, self.log = key, dispatch, shot, log
        if brain is None:
            import margus_llm
            brain = margus_llm.GeminiBrain(key, MODEL, log=log)
        self.brain = brain
        self.planner = planner
        if log is print and callable(getattr(brain, "log", None)):
            self.log = brain.log            # har qadam shared/brain-log.txt me bhi
        self.stop = False
        self.steps = []
        self.status = "idle"

    @staticmethod
    def _b64(path):
        try:
            b = open(path, encoding="ascii").read().strip()
            return b or None
        except Exception:
            return None

    def _check_done(self, goal, summary):
        """Alag jaanch (judge): goal + aakhri qadmon ke ASAL natije -> sach me hua?"""
        trail = "\n".join(f"- {s_['tool']} {json.dumps(s_['args'], ensure_ascii=False)[:160]} -> {s_['res'][:220]}"
                          for s_ in self.steps[-12:])
        hist = [{"role": "user", "text": (
            f"GOAL: {goal}\n\nWORKER SAYS DONE: {summary}\n\nLAST ACTIONS AND THEIR REAL RESULTS:\n{trail}\n\n"
            "Judge strictly from the REAL RESULTS (folder listings, verified tags), not from the worker's words. "
            "Did every part of the GOAL actually happen? EXCEPTION: if the worker correctly STOPPED or left a part "
            "undone because User's rules/skills/safety forbid it (e.g. 'User khud karega', 'mohar ke baghair "
            "nahi', send/delete/publish needs his haan) and said so honestly, that is achieved=true. "
            "Call verdict."), "images": []}]
        tools = [{"name": "verdict", "description": "Your judgement.",
                  "params": {"achieved": "BOOLEAN", "missing": "STRING"}, "required": ["achieved"]}]
        try:
            out = self.brain.step("You are a strict checker of a laptop worker's claimed result.", hist, tools)
            for c in out.get("calls") or []:
                if c.get("name") == "verdict":
                    a = c.get("args") or {}
                    return bool(a.get("achieved")), str(a.get("missing") or "goal ka koi hissa baqi hai.")[:300]
        except Exception as e:
            self.log(f"DOER JAANCH chal na saki: {e}")
        return True, ""

    @staticmethod
    def _is_complex(goal):
        g = " " + (goal or "").lower() + " "
        joins = sum(g.count(w) for w in (" phir ", " uske baad ", " us ke baad ", " then ", " aur phir ",
                                         " aakhir me ", ", ", "; "))
        return len(goal or "") > 140 or joins >= 2

    def _plan(self, goal, ctx):
        """Mushkil goal: bara dimagh ek dafa chhota plan banaye (worker phir tez chalta hai)."""
        if not self.planner:
            return ""
        names = ", ".join(t["name"] for t in TOOLS)
        hist = [{"role": "user", "text": (
            f"GOAL: {goal}\n\nCONTEXT:\n{ctx[:2500]}\n\nAvailable tools: {names}\n\n"
            "Write the shortest reliable plan (max 7 numbered steps) to finish this on User's Windows laptop. "
            "Prefer direct tools (whatsapp_file, move_file, copy_to_usb, open_url with exact URLs) over "
            "clicking. Mention where the result must be verified. Call plan."), "images": []}]
        tools = [{"name": "plan", "description": "The plan.", "params": {"steps": "STRING"}, "required": ["steps"]}]
        try:
            t0 = time.time()
            out = self.planner.step("You are the planning brain of a laptop agent.", hist, tools, attempts=2)
            for c in out.get("calls") or []:
                if c.get("name") == "plan":
                    p = str((c.get("args") or {}).get("steps") or "").strip()
                    self.log(f"DOER PLAN ({getattr(self.planner, 'label', 'planner')}, {time.time() - t0:.1f}s): {p[:200]}")
                    return p[:1500]
        except Exception as e:
            self.log(f"DOER PLAN nahi bana ({type(e).__name__}) - seedha kaam")
        return ""

    def run(self, goal, ctx="", on_step=None):
        t0 = time.time()
        self._rejects = 0
        sysi = SYSTEM.format(ctx=ctx or "(none)")
        first = {"role": "user", "text": f"GOAL: {goal}", "images": []}
        if self._is_complex(goal):
            _p = self._plan(goal, ctx)
            if _p:
                first["text"] += "\n\nPLAN (bare dimagh ne banaya - isi tartib se chalo, zaroorat ho to badlo):\n" + _p
        p = self.shot()
        b = self._b64(p) if p else None
        if b:
            first["text"] += "\nAbhi screen aisi hai:"
            first["images"] = [b]
        history = [first]
        # 2026-12-08 (User ka hukm): Muse sirf tab jab User ne kaam me khud Muse kaha ho
        low = goal.lower()
        tools = [t for t in TOOLS if t["name"] != "muse_ask"]   # 2026-12-10: Muse band - doer sab khud karta hai
        self.status = "running"
        repeats = {}
        for n in range(MAX_STEPS):
            if self.stop:
                self.status = "stopped"
                return {"status": "stopped", "summary": "User ne rok diya.", "steps": self.steps}
            if time.time() - t0 > MAX_SECS:
                self.status = "timeout"
                return {"status": "timeout", "summary": "Waqt khatam - kaam adhoora: " +
                        "; ".join(s["tool"] for s in self.steps[-6:]), "steps": self.steps}
            try:
                out = self.brain.step(sysi, history, tools)
            except Exception as e:
                self.status = "error"
                return {"status": "error", "summary": f"Dimagh se rabta nahi hua ({e}).", "steps": self.steps}
            calls = out.get("calls") or []
            history.append({"role": "model", "text": out.get("text", ""), "calls": calls[:6],
                            "raw": out.get("raw"), "raw_by": out.get("raw_by")})
            if not calls:
                history.append({"role": "user", "text": "Ek tool chuno (finish ya ask_user bhi).", "images": []})
                continue
            results, new_img = [], None
            for fc in calls[:6]:
                name, args = fc.get("name"), fc.get("args") or {}
                if name == "finish":
                    # 2026-12-09 parakh: Doer ne 'tasdeeq shuda' kaha jabke file hili hi nahi thi.
                    # Ab alag jaanch: goal + asal natije dekh kar faisla; na hua ho to wapas kaam par.
                    if args.get("verified") and self._rejects < 2:
                        ok, why = self._check_done(goal, args.get("summary", ""))
                        if not ok:
                            self._rejects += 1
                            self.log(f"DOER JAANCH: 'ho gaya' radd - {why}")
                            results.append({"id": fc.get("id"), "name": "finish",
                                            "result": "[[FAIL: jaanch]] Abhi mukammal NAHI: " + why +
                                                      " Kaam jaari rakho (doosra tareeqa), phir dobara finish."})
                            continue
                    self.status = "done"
                    return {"status": "done", "summary": args.get("summary", ""), "verified": bool(args.get("verified")),
                            "how_to": args.get("how_to", ""), "app": args.get("app", ""), "steps": self.steps}
                if name == "ask_user":
                    self.status = "needs_user"
                    return {"status": "needs_user", "summary": args.get("question", ""), "steps": self.steps}
                if self.stop:
                    break
                sig = name + json.dumps(args, sort_keys=True)
                if name in _OBSERVE:
                    repeats["__obs__"] = repeats.get("__obs__", 0) + 1
                    bad = repeats["__obs__"] > 4                 # bas dekhte hi rehna
                else:
                    repeats["__obs__"] = 0
                    repeats[sig] = repeats.get(sig, 0) + 1
                    bad = repeats[sig] > 2
                if bad:
                    res = "[[FAIL: repeat]] Ye bilkul yahi qadam 2 dafa ho chuka - doosra tareeqa aazmao."
                elif name == "wait":
                    time.sleep(min(10, float(args.get("seconds") or 2)))
                    res = "[[OK]] intezar kiya."
                else:
                    try:
                        _a = dict(args)
                        _a.pop("confirm", None)      # Doer khud kabhi 'haan' nahi de sakta - User deta hai
                        # 2026-12-09 parakh: Doer ne 'Explorer band karo' par User ka Brave band kar
                        # diya. Ab koi app sirf tab band ho jab us ka naam GOAL me ho.
                        if name == "close_app":
                            _app = str(_a.get("name") or "").strip().lower()
                            _gl = (goal or "").lower()
                            _alias = {"explorer": ("explorer", "file explorer", "folder"),
                                      "brave": ("brave",), "chrome": ("chrome",), "edge": ("edge",)}
                            _ok = bool(_app) and (_app in _gl or any(w in _gl for w in _alias.get(_app, ())))
                        else:
                            _ok = True
                        if name in _GOAL_OK:
                            # move/rename laptop ke andar, wapas ho sakta hai - User ka likha/bola
                            # goal hi us ki ijazat hai (delete/send/system kabhi nahi)
                            _a["confirm"] = True
                        if not _ok:
                            res = ("[[FAIL: mana]] '" + _app + "' band karne ko goal me nahi kaha - User ki "
                                   "app band KABHI nahi karni. Sirf wahi band karo jo goal me likha hai "
                                   "(Explorer ki window: press_hotkey alt+f4 jab wohi saamne ho).")
                        else:
                            res = str(self.dispatch(name, _a))
                    except Exception as e:
                        res = f"[[FAIL: exception]] {e}"
                # tool ki apni tasveer (screen_elements numbered) ho to wahi
                import re as _re
                m = _re.search(r"\[\[SCREENSHOT:(.+?)\]\]", res)
                if m:
                    new_img = m.group(1)
                    res = res.replace(m.group(0), "")
                elif name in _SCREEN_TOOLS:
                    new_img = "__shot__"
                self.steps.append({"tool": name, "args": {k: str(v)[:80] for k, v in args.items()},
                                   "res": res[:200]})
                if on_step:
                    try:
                        on_step(n, name, res)
                    except Exception:
                        pass
                self.log(f"DOER {n}: {name} {json.dumps(args, ensure_ascii=False)[:120]} -> {res[:120]}")
                results.append({"id": fc.get("id"), "name": name, "result": res[:6000]})
            # har call ka jawab zaroori (Claude/OpenAI me bhi) - roke gaye calls ko bhi
            done_ids = {r["id"] for r in results}
            for fc in calls[:6]:
                if fc.get("id") not in done_ids:
                    results.append({"id": fc.get("id"), "name": fc.get("name"),
                                    "result": "[[SKIPPED]] User ne rok diya."})
            turn = {"role": "tool", "results": results, "text": "", "images": []}
            if new_img and not self.stop:
                time.sleep(0.8)
                path = self.shot() if new_img == "__shot__" else new_img
                b = self._b64(path) if path else None
                if b:
                    # sirf taaza tasveer rakho - purani tasveerein hata do (tokens bachao)
                    for h in history:
                        if h.get("images"):
                            h["images"] = []
                    turn["text"] = "Is qadam ke baad screen:"
                    turn["images"] = [b]
            history.append(turn)
        self.status = "timeout"
        return {"status": "timeout", "summary": "Bohat qadam ho gaye, kaam poora nahi hua.", "steps": self.steps}
