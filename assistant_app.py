#!/usr/bin/env python3
"""
Muse Voice - HUD version (Stage 1.2) - HAMARA APNA SYSTEM

Interface ki buniyad: AFIN7/jarvis (GitHub, MIT license) - dark
chat-style HUD. Us project ke teen purzay hum ne apne proven
hisson se badal diye hain:
  - pehchan: SpeechRecognition/Google  ->  whisper.cpp (local)
  - awaz:    pyttsx3                    ->  Windows SAPI (PowerShell)
  - dimagh:  Ollama                     ->  local hukum (v2.1 engine)
                                           + Muse relay/action-channel
Screen par: tumhari baat, jawab, aur har halat (sun raha hai /
pehchan raha hai / Muse soch raha hai) - sab nazar ata hai.
"""
import os
import time as _boot_time
_BOOT_T0 = _boot_time.time()


def _boot_mark(stage):
    """2026-12-23 startup ka record: console.log me 'BOOT +x.xs stage' (logs se startup naapne ke liye)."""
    try:
        t0 = _BOOT_T0
        try:                                    # asal process shuru (exe load samet) se gino
            import psutil as _ps
            t0 = min(t0, _ps.Process().create_time())
        except Exception:
            pass
        print(f"BOOT +{_boot_time.time() - t0:.1f}s {stage}", flush=True)
    except Exception:
        pass


os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

import ctypes
import difflib
import json
import queue
import re
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import wave
import webbrowser
from datetime import datetime
from pathlib import Path

def _bring_running_margus_forward():
    """2026-12-23: User ne Margus dobara khola jab wo pehle se chal raha tha (notch me ya peeche) - pehle
    dusri copy chup chaap band ho jati thi aur lagta tha kuch hua hi nahi. Ab chalte Margus ki poori window
    saamne aati hai. (Ye copy User ke click se chali hai, is liye Windows ise window aage lane deta hai.)"""
    import json as _j
    import uuid as _uu
    try:
        _b = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
        u32 = ctypes.windll.user32
        u32.AllowSetForegroundWindow(-1)            # ASFW_ANY: chalta Margus bhi aage aa sake
        _lt = _b / "shared" / "live-tools"
        if _lt.is_dir():                            # chalte Margus se: page ko poori window par lao
            _rid = "fwd" + _uu.uuid4().hex[:10]
            (_lt / f"req-{_rid}.tmp").write_text(_j.dumps({"id": _rid, "name": "ui_mode", "args": {"action": "full"}}),
                                                 encoding="utf-8")
            os.replace(_lt / f"req-{_rid}.tmp", _lt / f"req-{_rid}.json")
        h = u32.FindWindowW(None, "MARGUS")
        if h:
            u32.ShowWindow(h, 9)                    # SW_RESTORE
            u32.SetForegroundWindow(h)
    except Exception:
        pass


# SINGLE INSTANCE: startup cleanup, servers ya threads chalane se PEHLE
# mutex check karo - warna dusri copy active session ki files mita deti hai.
try:
    _mtx = ctypes.windll.kernel32.CreateMutexW(None, False,
                                               "MuseJarvisAssistantApp")
    if ctypes.windll.kernel32.GetLastError() == 183:
        print("Assistant pehle se chal raha hai - dusri copy band.")
        _bring_running_margus_forward()
        raise SystemExit(0)
except SystemExit:
    raise
except Exception:
    _mtx = None

# CONSOLE FLASH FIX (User ka hukm 2026-10-28): windowed app se
# powershell chalane par har dafa ek kaali command window screen
# par jhalakti thi - start par bhi aur tools ke doran bhi. Ab
# powershell wali har call khamoshi se (bina window) chalegi.
# Dusri apps (browser waghera) par koi asar nahi - wo jaan
# bojh kar dikhai deti hain.
_ps_run_orig = subprocess.run
_ps_popen_orig = subprocess.Popen


def _ps_is_powershell(args):
    try:
        return (isinstance(args, (list, tuple)) and len(args) > 0
                and "powershell" in str(args[0]).lower())
    except Exception:
        return False


def _run_noflash(*a, **kw):
    # Audit fix 2026-11-07: pehle sirf PowerShell par tha -
    # whisper-cli, hermes, taskkill waghera ki kaali
    # windows phir bhi ati theen. Ab har console child par.
    if os.name == "nt":
        kw.setdefault("creationflags", 0x08000000)
    return _ps_run_orig(*a, **kw)


class _PopenNoFlash(_ps_popen_orig):
    def __init__(self, *a, **kw):
        if os.name == "nt":
            kw.setdefault("creationflags", 0x08000000)
        super().__init__(*a, **kw)


subprocess.run = _run_noflash
subprocess.Popen = _PopenNoFlash

try:
    import psutil
except Exception:
    psutil = None

# 2026-12-23 HALKA: numpy ka OpenBLAS har process me ~225 MB reserve karta tha (har core ka ek thread).
# Margus ke chhote audio hisaab ko ek thread kaafi hai. numpy import se PEHLE lagana zaroori hai.
import os as _os_blas
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    _os_blas.environ.setdefault(_v, "1")
import numpy as np

if getattr(sys, "frozen", False):
    # Software (exe) mode: tamam data files exe ke folder me.
    BASE = Path(sys.executable).resolve().parent
else:
    BASE = Path(__file__).resolve().parent
FROZEN = getattr(sys, "frozen", False)


def _child_cmd(kind, *extra):
    """Bachcha process chalane ki command. Software (exe) mode
    me wohi exe apne naye mode me khulta hai; dev mode me
    purana py -3.13 wala tareeqa."""
    if FROZEN:
        return [sys.executable, "--" + kind,
                *[str(e) for e in extra]]
    script = {"live": "live_mode.py", "ui": "ui_host.py",
              "pointer": "pointer_overlay.py", "glow": "edge_glow.py"}[kind]
    return ["py", "-3.13", str(BASE / script),
            *[str(e) for e in extra]]
VOICE_DIR = BASE / "shared" / "voice"
try:
    (BASE / "shared" / "doer-active.txt").unlink(missing_ok=True)   # purana glow flag
except Exception:
    pass
VOICE_DIR.mkdir(parents=True, exist_ok=True)
SHOT_DIR = BASE / "shared" / "screenshots"
SHOT_DIR.mkdir(parents=True, exist_ok=True)
WCPP_DIR = BASE / "whispercpp"

SR = 16000
FRAME = 1280
SILENCE_RMS = 500
SILENCE_END_SCAN = 1.4
SILENCE_END_CMD = 1.25
MAX_CMD_SEC = 12
REPLY_WAIT = 180
WAKE_VARIANTS = ["jarvis", "jarves", "jarvish", "jarbas", "jarbes",
                 "arvesz", "جاروس", "जार्विस"]
GREETINGS = {"hi", "hii", "hello", "hey", "salam", "salaam", "aoa",
             "assalam o alaikum", "assalamualaikum", "asalam o alaikum",
             "kaise ho", "kaise ho tum", "kya haal hai", "kya hal hai",
             "kaisa hai", "kaisi ho"}

# ============ UI events (worker -> screen) ============
UIQ = queue.Queue()
TYPEDQ = queue.Queue()
ACTIVE_STREAM = [None]
CONV_UNTIL = [0.0]   # conversation mode ki aakhri muddat (v5 se liya khayal)
WAKE_UNTIL = [0.0]   # sirf 'Jarvis' sunai de to agli saans ki khidki (12s)
LAST_FALLBACK = [0.0, ""]  # anti-ignore fallback: [waqt, aakhri jumla]
GATE = {"kind": "keyword"}  # hukum kis darwaze se aya: wake / typed / keyword / conv
# conv = guftagu wali 60s khidki (sab se dheela darwaza) - brain ke
# khatarnak kaam is par nahi honge (stray-speech guard, 2026-10-27).
RUN_FLAG = threading.Event()
SPEAK_LOCK = threading.Lock()
WORKER_GEN = [0]
WAKE_GEN = [0]   # Marhala 2: wake listener ki nasal (generation)

def ui(kind, text):
    UIQ.put((kind, text))
    try:
        if kind == "bot":
            ui_push({"type": "say", "text": str(text)})
        elif kind == "you":
            ui_push({"type": "log", "text": "tum: " + str(text)[:70]})
        elif kind == "sys":
            ui_push({"type": "log", "text": str(text)[:70]})
    except Exception:
        pass

def ui_status(text):
    UIQ.put(("status", text))
    try:
        ui_push({"type": "state", "state": _orb_state_for(str(text))})
    except Exception:
        pass


def ui_card(title, body):
    """Interface par aik Live Card lagao (Build 2 - User ke
    approved plan se). Card chat panel ke upar rehta hai."""
    try:
        ui_push({"type": "card", "title": str(title)[:80],
                 "body": str(body)[:600]})
    except Exception:
        pass


def _show_pointer(px, py):
    """Show Me pointer (Build 2): click wali jagah par screen
    par aik ring jhalakta hai - alag chhoti process, crash ho
    to bhi assistant nahi rukta. Koi output redirect NAHI."""
    try:
        f = BASE / "pointer_overlay.py"
        if FROZEN or f.exists():
            import subprocess
            subprocess.Popen(
                _child_cmd("pointer", int(px), int(py)),
                cwd=str(BASE), creationflags=0x08000000)
    except Exception:
        pass


# ============ AAJ PANEL: mausam (device location) + reminders ====
# User ka hukam 2026-10-27 15:22: mausam kisi fixed jagah ka NAHI -
# device ki location (page geolocation, us ki ijazat se) ke hisab
# se. Ijazat na mile to profile wala shehar. Mausam Open-Meteo (free,
# bina key) se ata hai.
_WX = {"geo": None, "data": None}
_WX_CODES = {0: "Saaf asmaan", 1: "Halki badli", 2: "Badli",
             3: "Poori badli", 45: "Dhund", 48: "Dhund",
             51: "Halki boonda baandi", 53: "Boonda baandi",
             55: "Boonda baandi", 61: "Halki barish",
             63: "Barish", 65: "Tez barish", 66: "Barish",
             67: "Barish", 71: "Barf", 73: "Barf", 75: "Barf",
             80: "Shower", 81: "Shower", 82: "Tez shower",
             95: "Garaj-chamak", 96: "Garaj-chamak",
             99: "Garaj-chamak"}
_WX_CODES_EN = {0: "Clear sky", 1: "Mostly clear",
                2: "Partly cloudy", 3: "Overcast", 45: "Fog",
                48: "Fog", 51: "Light drizzle", 53: "Drizzle",
                55: "Drizzle", 61: "Light rain", 63: "Rain",
                65: "Heavy rain", 66: "Rain", 67: "Rain",
                71: "Snow", 73: "Snow", 75: "Snow",
                80: "Showers", 81: "Showers", 82: "Heavy showers",
                95: "Thunderstorm", 96: "Thunderstorm",
                99: "Thunderstorm"}
UI_LANG = "ur"
try:                                   # 2026-12-23: chuni hui zabaan restart ke baad bhi wahi rahe
    _lg0 = (BASE / "live-lang.txt").read_text(encoding="utf-8").strip()
    if _lg0 in ("ur", "en", "hi"):
        UI_LANG = _lg0
except Exception:
    pass


def _fetch_weather(lat, lon):
    import urllib.request
    try:
        u = ("https://api.open-meteo.com/v1/forecast?latitude="
             f"{lat}&longitude={lon}&current=temperature_2m,"
             "weather_code,wind_speed_10m&timezone=auto")
        rq = urllib.request.Request(u, headers={"User-Agent": "Jarvis"})
        with urllib.request.urlopen(rq, timeout=10) as r:
            d = json.loads(r.read().decode("utf-8"))
        cur = d.get("current") or {}
        place = ""
        try:
            u2 = ("https://api.bigdatacloud.net/data/"
                  "reverse-geocode-client?latitude="
                  f"{lat}&longitude={lon}&localityLanguage=en")
            rq2 = urllib.request.Request(u2, headers={"User-Agent": "Jarvis"})
            with urllib.request.urlopen(rq2, timeout=8) as r2:
                g = json.loads(r2.read().decode("utf-8"))
            place = g.get("city") or g.get("locality") or ""
        except Exception:
            place = ""
        return {"temp": round(float(cur.get("temperature_2m", 0))),
                "desc": (_WX_CODES_EN if UI_LANG == "en"
                         else _WX_CODES).get(
                    int(cur.get("weather_code", 0)), ""),
                "wind": round(float(cur.get("wind_speed_10m", 0))),
                "place": place}
    except Exception:
        return None


def _push_weather():
    if _WX["data"]:
        ui_push({"type": "weather", **_WX["data"]})


# ============ WORLD FEED (Build 15: Dashboard headlines) ==
# World Feed wali jeet - GDELT se duniya ki
# headlines, bina key ke. Sirf Dashboard card ke liye;
# fail ho to khamoshi (card khaali rahe ga).
_NEWS = {"items": [], "at": 0.0}


def _fetch_news_rss(url, limit, default_src=""):
    import urllib.request
    import xml.etree.ElementTree as ET
    rq = urllib.request.Request(
        url, headers={"User-Agent": "Margus"})
    with urllib.request.urlopen(rq, timeout=12) as r:
        root = ET.fromstring(r.read())
    out = []
    for it in root.findall(".//item")[:limit]:
        t = (it.findtext("title") or "").strip()
        if not t:
            continue
        src = default_src
        if " - " in t:
            t, src = t.rsplit(" - ", 1)
        out.append({"title": t[:140],
                    "src": src.replace("www.", "")[:24]})
    return out


def _fetch_news():
    # Pehle RSS (Google News PK + Dawn + BBC): muft, bina key,
    # laptop par parakha hua. GDELT free API aksar rate-limit
    # (429 / khaali jawab) deti hai - wo sirf aakhri fallback.
    out = []
    seen = set()
    for url, dsrc in (
            ("https://news.google.com/rss?hl=en-PK&gl=PK"
             "&ceid=PK:en", ""),
            ("https://www.dawn.com/feeds/home", "Dawn"),
            ("https://feeds.bbci.co.uk/news/world/rss.xml",
             "BBC News")):
        if len(out) >= 6:
            break
        try:
            for it in _fetch_news_rss(url, 6, dsrc):
                k = it["title"][:60].lower()
                if k not in seen:
                    seen.add(k)
                    out.append(it)
        except Exception:
            continue
    if out:
        return out[:6]
    import urllib.request
    try:
        u = ("https://api.gdeltproject.org/api/v2/doc/doc?"
             "query=sourcetype:news&mode=artlist&format=json"
             "&maxrecords=6&sort=datedesc&timespan=24h")
        rq = urllib.request.Request(
            u, headers={"User-Agent": "Margus"})
        with urllib.request.urlopen(rq, timeout=12) as r:
            d = json.loads(r.read().decode("utf-8"))
        out = []
        for a in (d.get("articles") or [])[:6]:
            t = (a.get("title") or "").strip()
            if t:
                out.append({"title": t[:140],
                            "src": (a.get("domain") or "")
                            .replace("www.", "")[:24]})
        return out
    except Exception:
        return []


def _news_loop():
    while True:
        items = _fetch_news()
        if items:
            _NEWS["items"] = items
            _NEWS["at"] = time.time()
            ui_push({"type": "headlines", "items": items})
        time.sleep(3600)


def _push_news():
    if _NEWS["items"]:
        ui_push({"type": "headlines", "items": _NEWS["items"]})


def _geo_fetch(lat, lon):
    d = _fetch_weather(lat, lon)
    if d:
        _WX["data"] = d
        _push_weather()


def _user_city():
    try:
        return str(_load_sibling("margus_onboard").profile(BASE).get("city") or "").strip()
    except Exception:
        return ""


def _city_geo():
    """User ke profile wale shehar ke coordinates (open-meteo geocoding). Shehar na ho to None."""
    city = _user_city()
    if not city:
        return None
    try:
        import urllib.parse
        import urllib.request
        u = "https://geocoding-api.open-meteo.com/v1/search?count=1&name=" + urllib.parse.quote(city)
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Margus"}), timeout=10) as r:
            hit = (json.loads(r.read().decode("utf-8")).get("results") or [None])[0]
        return (hit["latitude"], hit["longitude"]) if hit else None
    except Exception:
        return None


def _weather_loop():
    for _ in range(20):
        if _WX["geo"]:
            break
        time.sleep(1)
    while True:
        # Jagah: laptop ki location, warna user ka apna bataya shehar. Dono na hon to mausam nahi dikhate.
        pos = _WX["geo"] or _city_geo()
        if not pos:
            time.sleep(120)
            continue
        d = _fetch_weather(*pos)
        if d:
            if not d["place"]:
                d["place"] = _user_city()
            _WX["data"] = d
            _push_weather()
        time.sleep(1800)


def _push_today_reminders():
    try:
        import datetime as _dt
        end = _dt.datetime.now().replace(
            hour=23, minute=59, second=59).timestamp()
        items = []
        for it in _reminders_load():
            if it.get("done"):
                continue
            at = float(it.get("at", 0))
            if at <= end:
                items.append({
                    "time": _dt.datetime.fromtimestamp(at).strftime(
                        "%I:%M %p"),
                    "text": str(it.get("text", ""))[:60],
                    "_at": at})
        items.sort(key=lambda x: x["_at"])
        for it in items:
            it.pop("_at", None)
        ui_push({"type": "reminders", "items": items[:4]})
    except Exception:
        pass


# ============ DIN KI DIARY + KAAM FEED ============
def _diary_file():
    import datetime as _dt
    return BASE / "shared" / (
        f"diary-{_dt.date.today().isoformat()}.json")


DIARY_LOCK = threading.Lock()


def _diary_add(text):
    text = str(text).strip()
    if not text:
        return
    try:                                   # 2026-12-10 raaz-chowkidar: diary me bhi raaz nahi
        text = _load_sibling("margus_secrets").clean(text)
    except Exception:
        pass
    import datetime as _dt
    ent = {"time": _dt.datetime.now().strftime("%I:%M %p"),
           "text": text[:120]}
    # Fix Wave 3 (W3-2d): poora read->append->write lock ke
    # andar - parallel workers ki entries ghayab na hon.
    with DIARY_LOCK:
        try:
            f = _diary_file()
            items = []
            if f.exists():
                items = json.loads(f.read_text(encoding="utf-8"))
            items.append(ent)
            f.write_text(json.dumps(items, ensure_ascii=False),
                         encoding="utf-8")
        except Exception:
            pass
    ui_push({"type": "diary_add", **ent})


def _diary_today():
    try:
        f = _diary_file()
        if f.exists():
            return json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        pass
    return []


_FRIENDLY = {
    "get_battery": "Battery check ki", "get_time": "Waqt dekha", "google_answer": "Google se poocha",
    "get_date": "Tareekh dekhi", "open_app": "App kholi",
    "close_app": "App band ki", "volume_control": "Awaaz badli",
    "take_screenshot": "Screenshot liya", "lock_pc": "PC lock kiya",
    "whatsapp_message": "WhatsApp message tayyar kiya",
    "whatsapp_file": "WhatsApp par file", "copy_to_usb": "USB me copy",
    "whatsapp_call": "WhatsApp call lagai",
    "confirm_whatsapp_send": "WhatsApp message bheja",
    "cancel_whatsapp_send": "WhatsApp message rok diya",
    "web_search": "Web par search kiya",
    "youtube_search": "YouTube par search kiya",
    "youtube_play": "YouTube video chalaya",
    "open_url": "Website kholi", "open_browser": "Browser khola",
    "list_browser_profiles": "Browser profiles dekhe",
    "look_screen": "Screen dekha", "click_at": "Screen par click kiya",
    "type_text": "Text likha", "press_key": "Key dabayi",
    "press_hotkey": "Shortcut dabaya",
    "look_zoom": "Zoom karke dekha", "start_task": "Naya task shuru kiya",
    "task_update": "Task diary likhi", "set_reminder": "Reminder lagaya",
    "find_file": "File dhoondi", "list_folder": "Folder dekha",
    "open_file": "File kholi", "create_folder": "Folder banaya",
    "rename_file": "File ka naam badla", "show_card": "Card lagaya",
    "save_skill": "Nayi skill seekhi", "read_skill": "Skill parhi",
    "run_powershell": "PowerShell chalaya", "run_python": "Python chalaya",
    "end_live_session": "Live band kiya",
}


def _friendly_tool_line(name, result):
    base = _FRIENDLY.get(name, name)
    r = str(result or "")
    # Fix Wave 2 (W2-2): aaghaz ka tag display se saaf -
    # tag machine ke liye hai, insan ke parhne ke liye nahi.
    _tg = _tags()
    if _tg:
        try:
            r = _tg.parse_tag(r)[2]
        except Exception:
            pass
    for junk in ("[[SCREENSHOT:", "(VERIFIED:", "(WARNING:"):
        if junk in r:
            r = r.split(junk)[0]
    r = " ".join(r.split())[:70]
    return f"{base} - {r}" if r else base


TASK_STATE = {"title": "", "total": 0, "done": 0}

# ============ ORB UI LINK (margus_ui.html: ws 8771 + http 8772) ============
import asyncio as _asyncio
UI_CLIENTS = set()

# Wave 4.1 (User ka qayda: band = band) - page (window)
# band ho jaye aur 60s tak wapas na aye to live session
# bhi band: mic peeche on na reh jaye (2026-10-29 waqia).
_PAGE_LEFT_AT = [0.0]
_PAGE_AUTO_STOPPED = [False]
_PAGE_WATCH_ON = [False]
_PAGE_GONE_LIMIT = 60.0


def _page_should_stop(left_at, now, clients, live_active):
    """Saf faisla (testable): page gaya, limit guzri,
    live abhi on hai - to band karo."""
    return (bool(left_at) and not clients and live_active
            and (now - left_at) >= _PAGE_GONE_LIMIT)


def _page_watch_loop():
    while True:
        try:
            if UI_CLIENTS:
                _PAGE_LEFT_AT[0] = 0.0
            elif _page_should_stop(
                    _PAGE_LEFT_AT[0], time.time(),
                    UI_CLIENTS, LIVE["active"]):
                # 2026-10-29 mic shikayat: sirf live rokna
                # kaafi NAHI tha - main process background
                # me zinda rehta tha (browser mode me
                # supervisor ke paas koi _UI_PROC hi nahi).
                # Band = band: page 60s gaya to poora
                # software band karo, taake mic + process
                # dono khatam hon. Reload 60s se pehle
                # wapas aa jata hai, is liye ye sirf
                # asal band par chalega.
                # Audit fix 2026-11-07: UI relaunch chal
                # raha ho to poora software band NA karo -
                # page ko ek aur mauqa do.
                if time.time() - _UI_LAST_LAUNCH[0] < 90:
                    _PAGE_LEFT_AT[0] = time.time()
                    time.sleep(5)
                    continue
                stop_live()
                LIVE["active"] = False
                _PAGE_AUTO_STOPPED[0] = True
                _PAGE_LEFT_AT[0] = 0.0
                _diary_add("Page (window) band tha - live "
                           "session band kar diya (mic band).")
                # _full_shutdown neeche defined hai; ye
                # thread tab chalega jab module poora
                # load ho chuka hoga, is liye naam
                # runtime par mil jayega.
                _full_shutdown()
        except Exception:
            pass
        time.sleep(5)


def _page_note_left():
    if UI_CLIENTS:
        return
    _PAGE_LEFT_AT[0] = time.time()
    if not _PAGE_WATCH_ON[0]:
        _PAGE_WATCH_ON[0] = True
        threading.Thread(target=_page_watch_loop,
                         daemon=True).start()

import secrets as _secrets
import hmac as _hmac
SESSION_TOKEN = _secrets.token_urlsafe(24)
_ALLOWED_ORIGINS = {
    "http://127.0.0.1:8772", "http://localhost:8772"}
_ALLOWED_HOSTS = {
    "127.0.0.1:8772", "localhost:8772"}


def _ws_origin(ws):
    try:
        return ws.request.headers.get("Origin")
    except Exception:
        try:
            return ws.request_headers.get("Origin")
        except Exception:
            return None


try:
    (BASE / "shared").mkdir(parents=True, exist_ok=True)
    (BASE / "shared" / "session-token.txt").write_text(
        SESSION_TOKEN, encoding="utf-8")
except Exception:
    pass
_ui_loop = [None]

def _orb_state_for(status):
    if "Bol raha" in status:
        return "speaking"
    if "Soch raha" in status or "Pehchan raha" in status or "bhej raha" in status:
        return "thinking"
    if "Sun raha" in status:
        return "listening"
    return "idle"

def ui_push(msg):
    loop = _ui_loop[0]
    if loop is None or not UI_CLIENTS:
        return
    data = json.dumps(msg)
    async def _blast():
        for ws in list(UI_CLIENTS):
            try:
                await ws.send(data)
            except Exception:
                UI_CLIENTS.discard(ws)
    try:
        _asyncio.run_coroutine_threadsafe(_blast(), loop)
    except Exception:
        pass


def _talker_pump():
    """BUILD 7 (2026-11-08): Talker ki live baat
    (shared\\talker-live.json) UI tak bhejna. User ki suni
    baat 'tum:' log se bubble banti hai; bot ka jawab 'talk'
    type se jata hai - page usi ek bubble ko barha kar
    dikhati hai (lafz-ba-lafz wala scene)."""
    import time as _time
    path = BASE / "shared" / "talker-live.json"
    last = {"id": None, "user": "", "text": "", "done": False}
    _pushed_user = {"id": None}
    while True:
        try:
            if path.exists():
                d = json.loads(path.read_text(encoding="utf-8"))
                tid = d.get("id")
                if tid is not None:
                    _txt = str(d.get("text") or "")
                    _meaningful = len(_txt.strip()) > 2
                    if d.get("user") and _meaningful and (
                            tid != _pushed_user["id"]):
                        ui_push({"type": "log", "text":
                                 "tum: " + str(d["user"])[:300]})
                        _pushed_user["id"] = tid
                    if _meaningful and (
                            tid != last["id"]
                            or d.get("text") != last["text"]
                            or d.get("done") != last["done"]):
                        ui_push({"type": "talk", "id": tid,
                                 "text": _txt,
                                 "done": bool(d.get("done"))})
                    last = {"id": tid,
                            "user": d.get("user") or "",
                            "text": d.get("text") or "",
                            "done": bool(d.get("done"))}
        except Exception:
            pass
        _time.sleep(0.3)


# ============ BUILD M: SETTINGS + LIVE GRAPH + BATTERY ============
_BATT_CACHE = {"at": 0.0, "data": None}


def _battery_health():
    """powercfg batteryreport: design vs full-charge capacity.
    10 min cache. Wapas dict ya None."""
    now = time.time()
    if _BATT_CACHE["data"] is not None \
            and now - _BATT_CACHE["at"] < 600:
        return _BATT_CACHE["data"]
    data = None
    try:
        import subprocess as _sp
        tmp = BASE / "shared" / "battery-report.html"
        tmp.parent.mkdir(parents=True, exist_ok=True)
        _sp.run(["powercfg", "/batteryreport", "/output",
                 str(tmp)], capture_output=True, timeout=40)
        html = tmp.read_text(encoding="utf-8",
                             errors="replace")

        def _num(pat):
            mm = re.search(pat, html, re.I | re.S)
            if not mm:
                return None
            s = re.sub(r"[^0-9]", "", mm.group(1))
            return int(s) if s else None

        design = _num(r"DESIGN CAPACITY.{0,300}?"
                      r"([0-9][0-9,.]*)\s*mWh")
        full = _num(r"FULL CHARGE CAPACITY.{0,300}?"
                    r"([0-9][0-9,.]*)\s*mWh")
        cyc = _num(r"CYCLE COUNT.{0,300}?([0-9][0-9,]*)")
        if design and full:
            data = {"design_mwh": design, "full_mwh": full,
                    "health_pct": round(full * 100 / design),
                    "cycles": cyc}
    except Exception:
        data = None
    _BATT_CACHE.update(at=now, data=data)
    return data


_GRAPH_DEFAULT = {"clusters": [{"id": "yaad", "l": "YAAD", "c": "#7dd3fc", "x": 5, "y": -315,
                                "count": "0 facts", "items": []}]}


def _graph_file():
    return BASE / "graph.json"


def _graph_saved():
    try:
        p = _graph_file()
        if p.exists():
            d = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(d, dict) \
                    and isinstance(d.get("clusters"), list):
                return d
    except Exception:
        pass
    return None


def _graph_live():
    """Saved graph (na ho to default seed) + YAAD cluster
    hamesha LIVE memory se: har active fact = ek node.
    Yaad mite to node bhi gayab - yahi Build M ka usool."""
    d = _graph_saved()
    if d is None:
        d = json.loads(json.dumps(_GRAPH_DEFAULT))
        try:
            _graph_file().write_text(
                json.dumps(d, ensure_ascii=False),
                encoding="utf-8")
        except Exception:
            pass
    try:
        import sqlite3 as _sq
        dbp = BASE / "_internal" / "margus-memory.db"
        if dbp.exists():
            c = _sq.connect(str(dbp))
            rows = c.execute(
                "SELECT key, value FROM facts WHERE "
                "COALESCE(status,'active')='active' "
                "ORDER BY key").fetchall()
            turns = c.execute(
                "SELECT count(*) FROM turns").fetchone()[0]
            c.close()
            facts = [[k, 2, (v or "")[:140]] for k, v in rows]
            for cl in d.get("clusters", []):
                if cl.get("id") == "yaad":
                    cl["items"] = facts
                    cl["count"] = f"{len(facts)} facts"
            d["turns"] = turns
            d["facts_count"] = len(facts)
    except Exception:
        pass
    # Build 15: notes store hi asal sachai hai - har
    # cluster (yaad ke ilawa) ke items notes se bante hain,
    # aur har item ke sath us ka note id bhi jata hai taaki
    # UI ka card seedha store par edit kare. Counts bhi
    # store se asal ate hain.
    try:
        nt = _notes()
        if nt is not None:
            nt.ensure_seeded(d.get("clusters") or [])
            nids = {}
            total = 0
            for cl in d.get("clusters", []):
                cid = cl.get("id")
                if not cid or cid == "yaad":
                    continue
                ns = nt.list_notes(cid)
                cl["items"] = [[n["title"], n["size"],
                                n["content"]] for n in ns]
                nids[cid] = [n["id"] for n in ns]
                cl["count"] = f"{len(ns)} notes"
                total += len(ns)
            d["note_ids"] = nids
            d["notes_count"] = total
    except Exception:
        pass
    return d


def _facts_payload():
    """Build R: settings ke MEMORY panel ke liye facts ki
    poori list - trust aur saboot (evidence) ke sath.
    Tartib: pehle tier-1 (User ki apni baat), phir nayi."""
    items = []
    try:
        import sqlite3 as _sq
        dbp = BASE / "_internal" / "margus-memory.db"
        if dbp.exists():
            c = _sq.connect(str(dbp))
            rows = c.execute(
                "SELECT key, value, trust, evidence, "
                "category FROM facts WHERE "
                "COALESCE(status,'active')='active' "
                "ORDER BY trust ASC, ts DESC LIMIT 60"
            ).fetchall()
            c.close()
            items = [{"key": k, "value": v or "",
                      "trust": t or 1,
                      "evidence": (e or "")[:140],
                      "category": cat or ""}
                     for k, v, t, e, cat in rows]
    except Exception:
        pass
    return {"type": "facts", "items": items}


def _about_payload():
    """2026-12-10 Settings: version, naya kya, chabi ka taala, yaad ke backup."""
    out = {"type": "about"}
    try:
        ob = _load_sibling("margus_onboard")
        out["version"] = ob.VERSION
        out["changes"] = ob.all_changes()[:4]
    except Exception:
        out["version"] = "?"
    try:
        out["keys"] = _load_sibling("margus_keys").status(BASE)
    except Exception:
        out["keys"] = {}
    try:
        bd = BASE / "shared" / "memory-backups"
        fs = sorted(bd.glob("*.db"), key=lambda x: x.stat().st_mtime) if bd.exists() else []
        out["backups"] = len(fs)
        out["backup_last"] = time.strftime("%d %b, %I:%M %p", time.localtime(fs[-1].stat().st_mtime)) if fs else ""
    except Exception:
        out["backups"] = 0
    return out


def _settings_payload():
    key_ok = False
    tail = ""
    try:                                   # 2026-12-10: taale (DPAPI) wali key bhi gino
        kv = (_mkey() or "").strip()
        key_ok = len(kv) > 10
        tail = kv[-4:] if key_ok else ""
    except Exception:
        pass
    batt = None
    try:
        b = psutil.sensors_battery() if psutil else None
        if b is not None:
            batt = round(b.percent)
    except Exception:
        pass
    if batt is None:
        batt = _STATS_BAT.get("pct")
    backup_last = ""
    try:
        bd = Path.home() / "Documents" / "Margus Backup"
        if bd.exists():
            fs = [x for x in bd.iterdir() if x.is_file()]
            if fs:
                backup_last = time.strftime(
                    "%d %b %H:%M", time.localtime(
                        max(x.stat().st_mtime for x in fs)))
    except Exception:
        pass
    fc = None
    try:
        g = _graph_live()
        if g is not None:
            fc = g.get("facts_count")
    except Exception:
        pass
    return {"type": "settings", "key_set": key_ok,
            "key_tail": tail,
            "character": _current_character(),
            "lang": UI_LANG, "battery_pct": batt,
            "battery_health": _battery_health(),
            "backup_last": backup_last,
            "facts_count": fc, "build": "Build 15"}


def _key_test_push():
    """Gemini key Google se jaancho. 2026-12-23: key header me (URL me nahi), English aur saaf wajah."""
    ok = False
    msg = "Save a key first."
    try:
        kv = _mkey()
        if kv:
            import urllib.error as _ue
            import urllib.request as _u
            req = _u.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1",
                             headers={"x-goog-api-key": kv})
            try:
                with _u.urlopen(req, timeout=12) as r:
                    ok = (r.status == 200)
                msg = "The key works. Google accepted it." if ok else "Google did not accept this key."
            except _ue.HTTPError as he:
                msg = ("Google says this key is not valid. Copy it again from Google AI Studio."
                       if he.code in (400, 401, 403) else f"Google answered with error {he.code}. Try again in a minute.")
            except _ue.URLError:
                msg = "Could not reach Google. Check your internet, then try again."
    except Exception as e:
        msg = "The check failed (" + type(e).__name__ + ")."
    try:
        ui_push({"type": "key_result", "ok": ok, "msg": msg, "tested": True})
    except Exception:
        pass


_PAGE_CONNECTED = threading.Event()


async def _ui_ws_handler(ws):

    # --- C2 gate: origin + hello token ---
    _org = _ws_origin(ws)
    if _org is not None and _org not in _ALLOWED_ORIGINS:
        try:
            await ws.close(4403, "bad origin")
        except Exception:
            pass
        return
    try:
        _first = await _asyncio.wait_for(ws.recv(), 3)
        _m0 = json.loads(_first)
        _ok = (_m0.get("type") == "hello" and _hmac.compare_digest(
            str(_m0.get("token", "")), SESSION_TOKEN))
    except Exception:
        _ok = False
    if not _ok:
        try:
            await ws.close(4401, "auth")
        except Exception:
            pass
        return
    UI_CLIENTS.add(ws)
    if not _PAGE_CONNECTED.is_set():
        _PAGE_CONNECTED.set()
        _boot_mark("page connected")
    _PAGE_LEFT_AT[0] = 0.0
    try:                                   # naya page: awaaz chalu hai ya Start ka intezar
        await ws.send(json.dumps({"type": "live_state", "active": bool(LIVE["active"])}))
    except Exception:
        pass
    if _PAGE_AUTO_STOPPED[0] and not LIVE["active"]:
        # Window wapas khula - jo live page-band par roka
        # tha, use dobara shuru karo.
        _PAGE_AUTO_STOPPED[0] = False
        try:
            start_live()
        except Exception:
            pass
    try:
        await ws.send(json.dumps({"type": "voice_state",
                                  "name": _current_voice()}))
        await ws.send(json.dumps({"type": "character",
                                  "name": _current_character()}))
        await ws.send(json.dumps({"type": "lang_state",
                                  "lang": UI_LANG}))
        await ws.send(json.dumps(_features()))
        await ws.send(json.dumps(
            {"type": "mute_state",
             "muted": LIVE_MUTE_FILE.exists()}))
        await ws.send(json.dumps(
            {"type": "camera_state",
             "on": not CAM_OFF_FILE.exists()}))
        await ws.send(json.dumps({"type": "diary",
                                  "items": _diary_today()}))
    except Exception:
        pass
    _push_weather()
    _push_today_reminders()
    _push_news()
    try:
        async for raw in ws:
            try:
                m = json.loads(raw)
            except Exception:
                continue
            # FIX 2026-12-13 (review, console.log): number/list jaisa paigham
            # ("'int' object has no attribute 'get'") poora UI connection tod deta tha.
            if not isinstance(m, dict):
                continue
            if m.get("type") == "confirm":
                CONFIRM_Q.put(bool(m.get("ok")))
                continue
            if m.get("type") == "quit":
                # 2026-10-29 mic shikayat: browser mode me
                # page ka BAND KARO button pehle kuch nahi
                # karta tha (sirf pywebview api thi). Ab
                # page ye paigham bhejta hai - user ne
                # khud band kiya hai, is liye poora
                # software band karo (band = band), sirf
                # window nahi. _full_shutdown neeche
                # defined hai, runtime par milega.
                try:
                    USER_QUIT_FILE.write_text(
                        str(time.time()), encoding="utf-8")
                except Exception:
                    pass
                stop_live()
                threading.Thread(
                    target=_full_shutdown, daemon=True).start()
                continue
            if m.get("type") == "mute":
                # 2026-10-29 (User ka hukm): interface mute = mic +
                # speaker dono ek saath. Signal sirf ye file hai -
                # Live watcher mic rokta hai, speak()/listen_once()
                # isi ko dekhte hain, is liye koi rasta khula nahi rehta.
                if m.get("muted"):
                    try:
                        LIVE_MUTE_FILE.write_text("mute",
                                                  encoding="utf-8")
                    except Exception:
                        pass
                    ui("sys", "(Mute ON - mic aur awaaz dono band. "
                              "Live session chal raha hai.)")
                else:
                    try:
                        LIVE_MUTE_FILE.unlink(missing_ok=True)
                    except Exception:
                        pass
                    ui("sys", "(Mute OFF - mic aur awaaz dono "
                              "wapas on.)")
                ui_push({"type": "mute_state",
                         "muted": bool(m.get("muted"))})
                continue
            if m.get("type") == "screen":
                try:
                    _sf = BASE / "shared" / "screen-on.txt"
                    if m.get("on"):
                        _sf.write_text("on", encoding="utf-8")
                    else:
                        _sf.unlink(missing_ok=True)
                except Exception:
                    pass
                ui_push({"type": "screen_state",
                         "on": (BASE / "shared" / "screen-on.txt").exists()})
                continue
            if m.get("type") == "camera":
                try:
                    if m.get("on"):
                        CAM_OFF_FILE.unlink(missing_ok=True)
                    else:
                        CAM_OFF_FILE.write_text("off",
                                                encoding="utf-8")
                except Exception:
                    pass
                ui_push({"type": "camera_state",
                         "on": not CAM_OFF_FILE.exists()})
                continue
            if m.get("type") == "gesture":
                try:
                    _gf = BASE / "shared" / "gesture-on.txt"
                    if m.get("on"):
                        _gf.write_text("on",
                                       encoding="utf-8")
                    else:
                        _gf.unlink(missing_ok=True)
                except Exception:
                    pass
                continue
            if m.get("type") == "voice":
                v = str(m.get("name") or "").strip()
                # FIX 2026-12-11 (User: "setting me jo awaaz select ho wahi bole"):
                # Margus se wapas Anadia par aate waqt UI hamesha "Aoede" bhejta tha,
                # chuni hui awaaz (Leda/Zephyr/Despina) gum ho jati thi. Ab UI
                # character ka naam bhejta hai aur Anadia ki chuni awaaz yaad rehti hai.
                _av_file = BASE / "shared" / "anadia-voice.txt"
                if v == "Anadia":
                    try:
                        v = _av_file.read_text(encoding="utf-8").strip() or "Aoede"
                    except Exception:
                        v = "Aoede"
                elif v == "Margus":
                    v = "Algieba"
                v = {"Charon": "Algieba", "Orus": "Algieba", "Iapetus": "Algieba", "Kore": "Aoede"}.get(v, v)
                if v in ("Aoede", "Leda", "Zephyr", "Despina"):
                    try:
                        _av_file.write_text(v, encoding="utf-8")
                    except Exception:
                        pass
                if v in ("Algieba", "Aoede", "Leda", "Zephyr", "Despina"):
                    try:
                        LIVE_VOICE_FILE.write_text(
                            v, encoding="utf-8")
                    except Exception:
                        pass
                    ui("sys", f"(Voice: {v} - Live restarting)")
                    try:
                        _avn = _av_file.read_text(encoding="utf-8").strip()
                    except Exception:
                        _avn = ""
                    ui_push({"type": "voice_state", "name": v, "anadia": _avn or "Aoede"})
                    ui_push({"type": "character",
                             "name": _VOICE_TO_CHAR.get(
                                 v, "Margus")})
                    p = LIVE.get("proc")
                    if p is not None:
                        try:
                            p.terminate()
                        except Exception:
                            pass
                continue
            if m.get("type") == "lang":
                lg = str(m.get("lang") or "ur").strip()
                if lg in ("en", "ur", "hi"):
                    globals()["UI_LANG"] = lg
                    ui_push({"type": "lang_state", "lang": lg})
                    try:
                        (BASE / "live-lang.txt").write_text(
                            lg, encoding="utf-8")
                    except Exception:
                        pass
                    _push_weather()
                    try:
                        _note = {
                            "en": "User selected ENGLISH language "
                                  "on the interface. From now on "
                                  "reply in simple English only.",
                            "ur": "User selected URDU language on "
                                  "the interface. Ab se har jawab sirf "
                                  "aasaan Urdu me do - Hindi ke lafz nahi.",
                            "hi": "User selected HINDI language on "
                                  "the interface. Ab se jawab "
                                  "Hindi me do (likha hua text "
                                  "Roman script me)."}[lg]
                        (BASE / "shared" /
                         "live-inject.txt").write_text(
                             _note, encoding="utf-8")
                    except Exception:
                        pass
                continue
            if m.get("type") in ("update_status", "update_check", "update_apply", "update_rollback"):
                # 2026-12-10 MARGUS UPDATE: sirf User ki click par lagta hai
                t = m.get("type")

                def _upd(t=t):
                    try:
                        um = _load_sibling("margus_update")
                        ver = _load_sibling("margus_onboard").VERSION
                        if t in ("update_status", "update_check"):
                            ui_push(dict({"type": "update"}, **um.check(BASE, ver)))
                            return
                        if t == "update_apply":
                            c = um.check(BASE, ver)
                            if not c.get("available"):
                                ui_push(dict({"type": "update", "notice": "No newer version found."}, **c))
                                return
                            if c.get("source") == "github":
                                # 2026-12-23 public: GitHub se installer, sha256 jaanch, phir chupke se install
                                def _prog(pct, got):
                                    ui_push(dict({"type": "update", "notice": f"Downloading Margus {c['new_version']}"
                                                  + (f": {pct}%" if pct >= 0 else f": {got // 1048576} MB")}, **c))
                                ui("sys", f"Downloading Margus {c['new_version']} from GitHub...")
                                inst = um.github_download(BASE, c, _prog)
                                _diary_add(f"UPDATE: {ver} -> {c['new_version']} (GitHub installer) - User ne lagaya")
                                ui("sys", f"Download checked. Installing Margus {c['new_version']} - I will be back in "
                                          "a minute.")
                                time.sleep(1.0)
                                um.github_launch(inst)
                                time.sleep(1.0)
                                try:
                                    USER_QUIT_FILE.write_text("update", encoding="utf-8")
                                except Exception:
                                    pass
                                _full_shutdown()
                                return
                            plan = um.stage(BASE, ver)
                            _diary_add(f"UPDATE: {ver} -> {plan['to']} ({len(plan['changed'])} files) - User ne lagaya")
                            ui("sys", f"Margus {plan['to']} laga raha hun - chand second me wapas aata hun.")
                            um.launch(BASE, "apply")
                        else:
                            if not (BASE / "_update" / "rollback" / "info.json").exists():
                                return
                            _diary_add("UPDATE: pichhla version wapas - User ne kaha")
                            ui("sys", "Pichhla Margus wapas la raha hun - chand second me wapas aata hun.")
                            um.launch(BASE, "rollback")
                        time.sleep(1.5)
                        try:
                            USER_QUIT_FILE.write_text("update", encoding="utf-8")
                        except Exception:
                            pass
                        _full_shutdown()
                    except Exception as _ue:
                        print("UPDATE:", _ue)
                        ui_push({"type": "update", "error": str(_ue)[:140], "version": ""})
                threading.Thread(target=_upd, daemon=True).start()
                continue
            if m.get("type") in ("job_events", "job_open"):
                b3 = globals().get("_BRAIN3")
                j = b3._find(str(m.get("id") or "")) if b3 else None
                if j is not None and m["type"] == "job_events":
                    ui_push({"type": "job_events", "id": j.id, "events": (j.d.get("events") or [])[-80:]})
                elif j is not None:
                    try:
                        _wd = Path(j.d.get("workdir") or "")
                        if _wd.is_dir() and (b3.PROJECTS.resolve() in _wd.resolve().parents or _wd.resolve() == b3.PROJECTS.resolve()
                                             or str(_wd).startswith(str(Path.home()))):
                            os.startfile(str(_wd))
                    except Exception:
                        pass
                continue
            if m.get("type") in ("jobs_get", "job_start", "job_answer", "job_stop", "job_resume", "brain3_set",
                                 "brain3_key", "schedule_del", "channels_set"):
                b3 = globals().get("_BRAIN3")
                if b3 is None:
                    ui_push({"type": "jobs", "jobs": [], "error": "Margus dimaag load nahi hua"})
                    continue
                try:
                    t = m["type"]
                    if t == "job_start":
                        r = b3.start_job(str(m.get("goal") or ""), str(m.get("title") or ""))
                        if not r.get("ok"):
                            ui_push({"type": "job_error", "error": r.get("error", "")})
                    elif t == "job_answer":
                        b3.answer_job(str(m.get("id") or ""), str(m.get("answer") or ""))
                    elif t == "job_stop":
                        b3.stop_job(str(m.get("id") or ""))
                    elif t == "job_resume":
                        r = b3.resume_job(str(m.get("id") or ""), str(m.get("note") or ""))
                        if not r.get("ok"):
                            ui_push({"type": "job_error", "error": r.get("error", "")})
                    elif t == "brain3_set":
                        b3.save_settings({k: m[k] for k in ("budget", "model") if k in m})
                    elif t == "schedule_del":
                        b3.remove_schedule(str(m.get("id") or ""))
                    elif t == "channels_set":
                        b3.save_channels(m.get("channels") or [])
                    elif t == "brain3_key":
                        _k = str(m.get("key") or "").strip()
                        if _k.startswith("sk-ant-") and len(_k) > 30:
                            import margus_keys as _mk
                            _mk.write(BASE, "anthropic", _k)
                            try:
                                _mk.seal(BASE, "anthropic")
                                _mk.remove_plain(BASE, "anthropic")
                            except Exception:
                                pass
                            ui("sys", "Anthropic key taale me rakh di. Margus ka naya dimaag tayyar - awaaz agli dafa halki ho kar shuru hogi.")
                            _lp = LIVE.get("proc")
                            if _lp is not None:
                                try:
                                    _lp.terminate()       # naya session = slim tools
                                except Exception:
                                    pass
                        else:
                            ui_push({"type": "job_error", "error": "Ye Anthropic key nahi lagti (sk-ant- se shuru hoti hai)."})
                    st = b3.status()
                    ui_push({"type": "jobs", **st})
                except Exception as _je:
                    ui_push({"type": "job_error", "error": str(_je)[:200]})
                continue
            if m.get("type") == "voice_get":
                try:
                    _av = (BASE / "shared" / "anadia-voice.txt").read_text(encoding="utf-8").strip()
                except Exception:
                    _av = ""
                _cv = _current_voice()
                ui_push({"type": "voice_state", "name": _cv,
                         "anadia": _av or (_cv if _cv != "Algieba" else "Aoede")})
                continue
            if m.get("type") in ("soch_get", "soch_clear"):
                try:
                    _sm = _load_sibling("margus_soch")
                    _d = str(m.get("day") or "")[:10] or None
                    if m.get("type") == "soch_clear" and _d:
                        _sm.clear(BASE, _d)
                        _diary_add(f"SOCH: {_d} ki diary User ne mita di")
                    _r = _sm.day(BASE, _d)
                    _pv = _load_sibling("margus_prefs").get(BASE)
                    ui_push(dict({"type": "soch", "on": _pv.get("soch", True), "limit": _pv.get("daily_limit"),
                                  "name": _char_name()}, **_r))
                except Exception as _se3:
                    print("SOCH WS:", _se3)
                continue
            if m.get("type") in ("prefs_get", "prefs_set", "audio_list", "audio_test", "backup_now",
                                 "key_unplain", "open_logs", "about_get"):
                # 2026-12-10 MARGUS SETTINGS (nayi sheet)
                t = m.get("type")
                try:
                    if t in ("prefs_get", "prefs_set"):
                        pm = _load_sibling("margus_prefs")
                        if t == "prefs_set":
                            ch = m.get("changes") or {}
                            before = pm.get(BASE)
                            pv = pm.save(BASE, ch)
                            _diary_add("SETTINGS: " + ", ".join(f"{k}={pv[k]}" for k in ch if k in pv))
                            if ("mic_device" in ch or "speaker_device" in ch) and LIVE["active"] and (
                                    before.get("mic_device") != pv["mic_device"]
                                    or before.get("speaker_device") != pv["speaker_device"]):
                                _lp = LIVE.get("proc")      # naya mic/speaker: live khud dobara uthega
                                if _lp is not None:
                                    try:
                                        _lp.terminate()
                                    except Exception:
                                        pass
                            if "live_model" in ch and before.get("live_model") != pv["live_model"]:
                                _lmf = BASE / "shared" / "live-model.txt"
                                if pv["live_model"] == "2.5":
                                    _lmf.write_text("2.5", encoding="utf-8")
                                else:
                                    _lmf.unlink(missing_ok=True)
                                _lp = LIVE.get("proc")      # naya model: live dobara uthegi
                                if _lp is not None and LIVE["active"]:
                                    try:
                                        _lp.terminate()
                                    except Exception:
                                        pass
                            if "natural_talk" in ch and before.get("natural_talk", True) != pv.get("natural_talk", True):
                                _live_inject(("User ne Settings me 'Talk like a person' ON kiya. Ab se: " + pm.NATURAL)
                                             if pv.get("natural_talk", True) else
                                             "User ne Settings me 'Talk like a person' OFF kiya: ab seedha, saaf aur kam "
                                             "waqfon wala jawab do, mood ka zikr mat karo.")
                            if "style" in ch and before.get("style") != pv["style"]:
                                _live_inject("User ne Settings me tumhara andaaz badla. Ab se: "
                                             + pm.style_line(BASE) + " Is par kuch mat kaho, bas aise hi baat karo.")
                        _pv = pm.get(BASE)
                        _pv["live_model"] = "2.5" if (BASE / "shared" / "live-model.txt").exists() else "auto"
                        _pv["lite_effective"] = _lite_now()
                        try:
                            _pv["weak_pc"] = bool(pm.weak_pc())
                        except Exception:
                            _pv["weak_pc"] = False
                        ui_push({"type": "prefs", **_pv})
                        ui_push({"type": "camera_state", "on": not CAM_OFF_FILE.exists()})
                    elif t == "audio_list":
                        ui_push({"type": "audio_list", **_load_sibling("margus_audio").devices()})
                    elif t == "audio_test":
                        def _at(kind=str(m.get("kind") or "mic"), dev=str(m.get("device") or "")):
                            au = _load_sibling("margus_audio")
                            try:
                                if kind == "speaker":
                                    au.test_speaker(dev)
                                    ui_push({"type": "audio_test", "kind": kind, "ok": True})
                                else:
                                    lvl = au.test_mic(dev, 2.5)
                                    ui_push({"type": "audio_test", "kind": kind, "ok": True, "level": lvl})
                            except Exception as _ae:
                                ui_push({"type": "audio_test", "kind": kind, "ok": False, "error": str(_ae)[:140]})
                        threading.Thread(target=_at, daemon=True).start()
                    elif t == "backup_now":
                        _bk = _load_sibling("margus_yaad").backup(_mind()._mm().DB_PATH, BASE)
                        _diary_add("YAAD BACKUP (Settings se): " + (Path(_bk).name if _bk else "aaj ka pehle se tha"))
                        ui_push(_about_payload())
                    elif t == "key_unplain":
                        _mk = _load_sibling("margus_keys")
                        _st = _mk.status(BASE).get("gemini", {})
                        if _st.get("taala"):
                            _mk.remove_plain(BASE, "gemini")
                            _diary_add("CHABI: saada gemini-key.txt User ne Settings se hataya (key taale me hai)")
                        ui_push(_about_payload())
                    elif t == "open_logs":
                        os.startfile(str(BASE / "shared"))
                    elif t == "about_get":
                        ui_push(_about_payload())
                except Exception as _se2:
                    print("SETTINGS:", t, _se2)
                    try:
                        ui_push({"type": "settings_error", "for": t, "error": str(_se2)[:140]})
                    except Exception:
                        pass
                continue
            if m.get("type") in ("startup_get", "startup_set", "live_start", "live_stop"):
                # 2026-12-10 MARGUS SHURUAT: Start button + startup ki pasand (UI Settings)
                try:
                    su = _load_sibling("margus_startup")
                    t = m.get("type")
                    if t == "startup_set":
                        _ww = m.get("with_windows")
                        su.save(BASE, voice=m.get("voice"), with_win=None if _ww is None else bool(_ww))
                        _diary_add(f"SHURUAT: {su.get(BASE)}")
                    elif t == "live_start":
                        USER_QUIT_FILE.unlink(missing_ok=True) if USER_QUIT_FILE.exists() else None
                        _LIVE_ALLOWED[0] = True
                        start_live()
                    elif t == "live_stop":
                        stop_live()
                    ui_push(dict({"type": "startup"}, **su.get(BASE)))
                    _push_live_state()
                except Exception as _se:
                    print("SHURUAT:", _se)
                    try:
                        ui_push({"type": "startup", "error": str(_se)[:120]})
                    except Exception:
                        pass
                continue
            if m.get("type") in ("profile_get", "profile_save", "tour_done"):
                # 2026-12-10 MARGUS PEHLI MULAQAT: profile (naam, pukaar, shehar, kaam) + tour + version
                try:
                    ob = _load_sibling("margus_onboard")
                    if m.get("type") == "profile_save":
                        prof = ob.save_profile(BASE, m.get("profile") or {})
                        try:
                            mm = _mind()._mm()
                            _ev = "User ne pehli mulaqat (onboarding) me khud likha"
                            if prof.get("city"):
                                mm.remember("user:shehar", f"User {prof['city']} me rehte hain", trust=3, evidence=_ev, source="onboarding")
                            if prof.get("call_me"):
                                mm.remember("user:pukaar", f"User ko '{prof['call_me']}' keh kar bulana pasand hai", trust=3, evidence=_ev, source="onboarding")
                            if prof.get("work"):
                                mm.remember("user:kaam", f"User ka kaam: {prof['work']}", trust=3, evidence=_ev, source="onboarding")
                        except Exception as _pe:
                            print("ONBOARD yaad:", _pe)
                        _diary_add("PEHLI MULAQAT: profile mehfooz")
                    if m.get("type") == "tour_done":
                        (BASE / "shared" / "tour-done.txt").write_text(str(time.time()), encoding="utf-8")
                    ui_push({"type": "profile", "profile": ob.profile(BASE), "onboarded": ob.onboarded(BASE),
                             "tour_done": (BASE / "shared" / "tour-done.txt").exists(),
                             "version": ob.VERSION, "changes": ob.all_changes()})
                except Exception as _oe:
                    print("ONBOARD:", _oe)
                continue
            if m.get("type") == "settings_get":
                try:
                    ui_push(_settings_payload())
                except Exception:
                    pass
                continue
            if m.get("type") == "vis":
                _UI_VISIBLE[0] = bool(m.get("on", True))
                continue
            if m.get("type") in ("report_build", "report_github", "report_save"):
                # 2026-12-23 "Report a problem": sirf technical maloomat, User pehle poori report dekhta hai
                try:
                    _rp = _load_sibling("margus_report")
                    if m["type"] == "report_build":
                        _ex = {}
                        try:
                            _f = _features()
                            _ex = {"Light mode": "on" if _lite_now() else "off", "Reply language": UI_LANG,
                                   "Gemini key added": "yes" if _gemini_key_present() else "no",
                                   "Hermes installed": "yes" if _f.get("hermes") else "no",
                                   "Margus browser installed": "yes" if _f.get("browser") else "no"}
                        except Exception:
                            pass
                        ui_push({"type": "report", "text": _rp.build(
                            BASE, str(m.get("what") or "")[:2000], bool(m.get("details", True)),
                            _load_sibling("margus_onboard").VERSION, _ex)})
                    elif m["type"] == "report_github":
                        os.startfile(_rp.github_url(str(m.get("text") or "")[:20000]))
                        ui_push({"type": "report_done", "msg": "GitHub opened in your browser. Sign in there and press Submit."})
                    else:
                        _pp = _rp.save(str(m.get("text") or "")[:50000])
                        ui_push({"type": "report_done", "msg": "Saved to " + _pp.name + " on your Desktop."})
                except Exception as _re:
                    ui_push({"type": "report_done", "msg": "Could not do that: " + str(_re)[:120]})
                continue
            if m.get("type") == "open_link":
                _u = str(m.get("url") or "")
                if _u in _OPEN_LINKS:
                    try:
                        os.startfile(_u)
                    except Exception as e:
                        ui("sys", f"Could not open the link: {e}")
                continue
            if m.get("type") == "key_set":
                kv = str(m.get("key") or "").strip()
                if len(kv) > 10:
                    try:
                        try:               # 2026-12-10: taale me bhi (Margus chabi-ghar)
                            _load_sibling("margus_keys").write(BASE, "gemini", kv)
                        except Exception:
                            (BASE / "gemini-key.txt").write_text(
                                kv, encoding="utf-8")
                        ui_push({"type": "key_result", "ok": True, "saved": True,
                                 "msg": "Key saved. Checking it with Google..."})
                        threading.Thread(target=_key_test_push, daemon=True).start()
                    except Exception as e:
                        ui_push({"type": "key_result", "ok": False, "tested": True,
                                 "msg": "Could not save the key: " + str(e)[:50]})
                else:
                    ui_push({"type": "key_result", "ok": False, "tested": True,
                             "msg": "That key is too short. Copy the whole key."})
                continue
            if m.get("type") == "key_test":
                threading.Thread(target=_key_test_push,
                                 daemon=True).start()
                continue
            if m.get("type") == "graph_get":
                try:
                    g = _graph_live()
                    if g is not None:
                        ui_push({"type": "graph", "data": g})
                except Exception:
                    pass
                continue
            if m.get("type") == "facts_get":
                try:
                    ui_push(_facts_payload())
                except Exception:
                    pass
                continue
            if m.get("type") == "doer_start":
                # 2026-12-08: interface ka Desktop button - Margus khud screen chala kar kaam kare
                _e = _doer_start(str(m.get("goal") or "")[:1500])
                if _e:
                    ui("sys", _e)
                continue
            if m.get("type") == "self_test":
                ui("sys", _selftest_start())
                continue
            if m.get("type") == "desk_mode":
                _GLOW["desk"] = bool(m.get("on"))
                _glow_update()
                continue
            if m.get("type") == "doer_stop":
                _d = DOER_STATE.get("doer")
                if _d and _d.status == "running":
                    _d.stop = True
                    ui("sys", "Kaam rok diya.")
                continue
            if m.get("type") in ("brain_get", "brain_set"):
                try:
                    _lm = _load_sibling("margus_llm")
                    if m.get("type") == "brain_set":
                        _lm.save_cfg(BASE, str(m.get("provider") or "gemini"), str(m.get("model") or "")[:80])
                    ui_push({"type": "brain", **_lm.status(BASE)})
                except Exception as e:
                    ui("sys", f"Brain setting masla: {e}")
                continue
            if m.get("type") == "muse_ask" and MUSE_OFF:
                continue
            if m.get("type") == "muse_ask" and str(m.get("text") or "").strip():
                threading.Thread(target=_muse_job, args=("ask", str(m["text"]).strip()[:4000], "user"),
                                 daemon=True).start()
                continue
            if m.get("type") in ("browser_info", "browser_act", "hermes_dash"):
                # 2026-12-06 Browser/Muse/Hermes tabs - subprocess hain, thread me
                threading.Thread(target=_ui_browser_msg, args=(dict(m),), daemon=True).start()
                continue
            if m.get("type") == "graph_set":
                try:
                    gd = m.get("data") or {}
                    if isinstance(gd, dict) and isinstance(
                            gd.get("clusters"), list):
                        # Build 15: graph.json me sirf LAYOUT
                        # rehta hai (positions / pins /
                        # clusters) - items notes store se
                        # ate hain. Jo cluster mita, us ke
                        # notes bhi saaf ho jate hain.
                        _nt = _notes()
                        _old = _graph_saved() or {}
                        _old_ids = {c.get("id") for c in
                                    _old.get("clusters", [])}
                        _new_ids = set()
                        for _cl in gd["clusters"]:
                            _new_ids.add(_cl.get("id"))
                            if _cl.get("id") != "yaad":
                                _cl["items"] = []
                        if _nt is not None:
                            for _gone in _old_ids - _new_ids:
                                if _gone and _gone != "yaad":
                                    _nt.delete_cluster_notes(
                                        _gone)
                        _graph_file().write_text(
                            json.dumps(gd, ensure_ascii=False),
                            encoding="utf-8")
                        g = _graph_live()
                        if g is not None:
                            ui_push({"type": "graph",
                                     "data": g})
                except Exception:
                    pass
                continue
            if m.get("type") == "note_add":
                try:
                    nt = _notes()
                    if nt is not None:
                        nt.add_note(
                            str(m.get("title") or ""),
                            str(m.get("content") or ""),
                            str(m.get("cluster") or "")
                            or None)
                        ui_push({"type": "graph",
                                 "data": _graph_live()})
                        ui_push(nt.notes_payload())
                except Exception:
                    pass
                continue
            if m.get("type") == "note_save":
                try:
                    nt = _notes()
                    if nt is not None and m.get("id"):
                        nt.update_note(
                            str(m.get("id")),
                            title=str(m.get("title") or "")
                            or None,
                            content=str(m.get("content")
                                        or ""))
                        ui_push({"type": "graph",
                                 "data": _graph_live()})
                        ui_push(nt.notes_payload())
                except Exception:
                    pass
                continue
            if m.get("type") == "note_delete":
                try:
                    nt = _notes()
                    if nt is not None and m.get("id"):
                        nt.delete_note(str(m.get("id")))
                        ui_push({"type": "graph",
                                 "data": _graph_live()})
                        ui_push(nt.notes_payload())
                except Exception:
                    pass
                continue
            if m.get("type") == "notes_get":
                try:
                    nt = _notes()
                    if nt is not None:
                        ui_push(nt.notes_payload())
                except Exception:
                    pass
                continue
            if m.get("type") == "fact_add":
                try:
                    import margus_memory
                    margus_memory.remember(
                        str(m.get("key") or ""),
                        str(m.get("value") or ""),
                        str(m.get("category") or "general"))
                    g = _graph_live()
                    if g is not None:
                        ui_push({"type": "graph", "data": g})
                    ui_push(_settings_payload())
                    ui_push(_facts_payload())
                except Exception:
                    pass
                continue
            if m.get("type") == "fact_del":
                try:
                    import margus_memory
                    margus_memory.forget(
                        str(m.get("key") or ""))
                    g = _graph_live()
                    if g is not None:
                        ui_push({"type": "graph", "data": g})
                    ui_push(_settings_payload())
                    ui_push(_facts_payload())
                except Exception:
                    pass
                continue
            if m.get("type") == "geo":
                try:
                    _WX["geo"] = (float(m.get("lat")),
                                  float(m.get("lon")))
                    threading.Thread(
                        target=_geo_fetch, args=_WX["geo"],
                        daemon=True).start()
                except Exception:
                    pass
                continue
            if m.get("type") == "user" and m.get("text"):
                ui("you", m["text"])
                if _live_control(m["text"]):
                    continue
                if LIVE["active"]:
                    # 2026-12-08: likhi baat ab Live ko jati hai (pehle "nahi chalega").
                    try:
                        _td = BASE / "shared" / "live-typed"
                        _td.mkdir(parents=True, exist_ok=True)
                        (_td / f"typed-{time.time():.3f}.txt").write_text(
                            str(m["text"])[:4000], encoding="utf-8")
                    except Exception as _te:
                        ui("sys", f"Likha hua paigham Margus tak nahi gaya: {_te}")
                    continue
                ui("sys", "(Live band hai - 'live mode' likho to "
                          "shuru kar dun. Purana system retire ho "
                          "chuka hai.)")
    except Exception as _wse:
        # Review 2026-12-14: window reload/band par "no close frame" - aam baat, log me lamba error nahi
        if "ConnectionClosed" not in type(_wse).__name__:
            print("UI WS masla:", type(_wse).__name__, str(_wse)[:200])
    finally:
        UI_CLIENTS.discard(ws)
        _page_note_left()

_GPU_CACHE = {"at": 0, "val": None}


def _gpu_info():
    """NVIDIA GPU usage + temperature (nvidia-smi se).
    Is laptop par alag GPU nahi - None (page par --)."""
    now = time.time()
    if _GPU_CACHE.get("none") or now - _GPU_CACHE["at"] < 20:
        return _GPU_CACHE["val"]
    _GPU_CACHE["at"] = now
    val = None
    try:
        import subprocess
        out = subprocess.run(
            ["nvidia-smi",
             "--query-gpu=utilization.gpu,temperature.gpu",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=4)
        parts = (out.stdout or "").strip().split(",")
        if len(parts) >= 2:
            val = {"pct": int(float(parts[0])),
                   "temp": int(float(parts[1]))}
    except FileNotFoundError:
        _GPU_CACHE["none"] = True          # nvidia-smi hai hi nahi - dobara mat dhoondo
        val = None
    except Exception:
        val = None
    _GPU_CACHE["val"] = val
    return val


def _ui_threads():
    def _ws_run():
        try:
            import websockets
        except ImportError:
            return
        async def _main():
            async with websockets.serve(_ui_ws_handler, "localhost", 8771):
                await _asyncio.Future()
        loop = _asyncio.new_event_loop()
        _ui_loop[0] = loop
        _asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(_main())
        except Exception:
            pass
    threading.Thread(target=_ws_run, daemon=True).start()
    threading.Thread(target=_talker_pump, daemon=True).start()
    def _stats():
        # Dashboard tiles patch (Agent 3 ka draft, User ke hukam par
        # 2026-10-27 apply): cpu/ram/bat ke sath disk, top process aur
        # counts (skills/tools/files) bhi bhejo. Top 5s cache, counts
        # 60s cache - pusher halka rahe.
        try:
            import psutil
        except ImportError:
            return
        cache = {"top": {"name": "", "cpu": 0.0, "ram_mb": 0.0},
                 "counts": {"skills": 0, "tools": 0, "files": 0},
                 "top_at": 0.0, "counts_at": 0.0}
        try:
            for _p in psutil.process_iter(["name"]):
                try:
                    _p.cpu_percent(None)
                except Exception:
                    pass
        except Exception:
            pass

        def _top_process():
            best = {"name": "", "cpu": 0.0, "ram_mb": 0.0}
            try:
                for p in psutil.process_iter(["name", "cpu_percent",
                                              "memory_info"]):
                    try:
                        info = p.info
                        if (info.get("name") or "") in (
                                "System Idle Process", "Idle"):
                            continue   # idle hamesha "sab se zyada"
                            # dikhta hai - top app ke tor par bekaar hai
                        cpu = float(info.get("cpu_percent") or 0.0)
                        if cpu > best["cpu"]:
                            rss = 0.0
                            if info.get("memory_info") is not None:
                                rss = (info["memory_info"].rss
                                       / (1024 * 1024))
                            best = {"name": info.get("name") or "",
                                    "cpu": round(cpu, 1),
                                    "ram_mb": round(rss, 1)}
                    except Exception:
                        continue
            except Exception:
                pass
            return best

        def _counts():
            # Hover-lists patch (User ka idea 2026-10-27 15:04):
            # counts ke sath NAAM bhi bhejo taaki tiles par arrow
            # le jane se list khul jaye. Tools = asal LIVE tools
            # (live_mode.py ke TOOLS se ginay jate hain) - purana
            # brain-wala 19 ka count theek ho gaya.
            skills = 0
            files = 0
            tools = 0
            skill_names = []
            file_names = []
            tool_names = []
            try:
                for root in (BASE / "skills",
                             BASE / "brain-data" / "skills"):
                    if root.exists():
                        for sm in sorted(root.rglob("SKILL.md")):
                            skills += 1
                            skill_names.append(sm.parent.name)
            except Exception:
                pass
            try:
                bd = BASE / "brain-data"
                if bd.exists():
                    allf = sorted(p for p in bd.rglob("*")
                                  if p.is_file())
                    files = len(allf)
                    file_names = [str(p.relative_to(bd))
                                  for p in allf[:40]]
            except Exception:
                pass
            try:
                import re as _re
                _lm = (BASE / "live_mode.py").read_text(
                    encoding="utf-8", errors="ignore")
                _seg = _lm.split("functionDeclarations", 1)[1]
                _seg = _seg.split("def build_setup", 1)[0]
                tool_names = list(dict.fromkeys(_re.findall(
                    r'\{"name":\s*"([a-z_0-9]+)"', _seg)))
                tools = len(tool_names)
            except Exception:
                tool_names = []
            if not tools:
                try:
                    import margus_brain as _jbm
                    tools = len(getattr(_jbm, "SKILLS", {}) or {})
                except Exception:
                    tools = 0
            return {"skills": skills, "tools": tools,
                    "files": files, "skill_names": skill_names,
                    "tool_names": tool_names,
                    "file_names": file_names}

        while True:
            try:
                # 2026-12-23 HALKA: window chhupi / notch me ho to hisaab nahi (pehle ye thread akela
                # ek core ka ~25% khata tha: har 5 s PC ke saare processes ginna).
                if UI_CLIENTS and _UI_VISIBLE[0]:
                    now = time.time()
                    if now - cache["top_at"] >= 30:
                        cache["top"] = _top_process()
                        cache["top_at"] = now
                    if now - cache["counts_at"] >= 60:
                        cache["counts"] = _counts()
                        cache["counts_at"] = now
                    b = psutil.sensors_battery()
                    if b is not None:
                        _STATS_BAT["pct"] = round(b.percent)
                    bat = -1 if (b is None or b.power_plugged) else round(b.percent)
                    du = psutil.disk_usage(str(BASE.anchor))
                    ui_push({
                        "type": "stats",
                        "cpu": round(psutil.cpu_percent(interval=1)),
                        "ram": round(psutil.virtual_memory().percent),
                        "bat": bat,
                        "disk": {
                            "pct": round(float(du.percent), 1),
                            "used_gb": round(du.used / (1024 ** 3), 1),
                            "free_gb": round(du.free / (1024 ** 3), 1),
                            "total_gb": round(du.total / (1024 ** 3), 1),
                        },
                        "top": cache["top"],
                        "gpu": _gpu_info(),
                        "counts": cache["counts"],
                        "ts": int(now),
                    })
            except Exception:
                pass
            time.sleep(4 if _UI_VISIBLE[0] else 2)   # dikhe to ~5 s; chhupi ho to sirf jaag kar dekho
    threading.Thread(target=_stats, daemon=True).start()
    def _http_run():
        try:
            from http.server import (BaseHTTPRequestHandler,
                                     ThreadingHTTPServer)
            page_path = BASE / "margus_ui.html"

            class _UIH(BaseHTTPRequestHandler):
                def log_message(self, *a):
                    pass

                def do_GET(self):
                    if (self.headers.get("Host", "")
                            not in _ALLOWED_HOSTS):
                        self.send_error(403)
                        return
                    _p = self.path.split("?")[0]
                    if _p.startswith("/brand/"):
                        # 2026-12-23 logo files (sirf brand folder ki .png, naam me koi ajeeb harf nahi)
                        import re as _rb
                        _bn = _p[7:]
                        _bf = BASE / "brand" / _bn
                        if not _rb.fullmatch(r"[a-z0-9\-]+\.png", _bn) or not _bf.is_file():
                            self.send_error(404)
                            return
                        _body = _bf.read_bytes()
                        self.send_response(200)
                        self.send_header("Content-Type", "image/png")
                        self.send_header("Content-Length", str(len(_body)))
                        self.send_header("Cache-Control", "max-age=86400")
                        self.send_header("X-Content-Type-Options", "nosniff")
                        self.end_headers()
                        self.wfile.write(_body)
                        return
                    if _p.startswith(("/v3d/", "/c3d/")):
                        self._asset3d(_p)
                        return
                    if _p not in ("/", "/margus_ui.html"):
                        self.send_error(404)
                        return
                    try:
                        body = page_path.read_text(
                            encoding="utf-8").replace(
                            "__MARGUS_LITE__", "true" if _lite_now() else "false").replace(
                            "__MARGUS_TOKEN__",
                            SESSION_TOKEN).encode("utf-8")
                    except Exception:
                        self.send_error(500)
                        return
                    self.send_response(200)
                    self.send_header(
                        "Content-Type", "text/html; charset=utf-8")
                    self.send_header(
                        "Content-Length", str(len(body)))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header(
                        "X-Content-Type-Options", "nosniff")
                    self.send_header("X-Frame-Options", "DENY")
                    self.end_headers()
                    self.wfile.write(body)

                # 2026-12-11: 3D characters. Sirf do folder, sirf .js / .vrm,
                # naam me koi "..", slash ya ajeeb harf nahi.
                def _asset3d(self, p):
                    import re as _re
                    if p.startswith("/v3d/"):
                        rel, root, ok = p[5:], BASE / "vendor3d", (
                            r"(addons/(loaders|utils)/)?[A-Za-z][\w.\-]*\.js")
                        ctype = "text/javascript; charset=utf-8"
                    else:
                        rel, root, ok = p[5:], BASE / "chars3d", r"[a-z_]+\.vrm"
                        ctype = "application/octet-stream"
                    if ".." in rel or not _re.fullmatch(ok, rel):
                        self.send_error(404)
                        return
                    f = root / rel
                    try:
                        body = f.read_bytes()
                    except Exception:
                        self.send_error(404)
                        return
                    self.send_response(200)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Cache-Control", "max-age=3600")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.end_headers()
                    self.wfile.write(body)

            ThreadingHTTPServer(("127.0.0.1", 8772), _UIH
                                ).serve_forever()
        except Exception:
            pass
    threading.Thread(target=_http_run, daemon=True).start()

# ============ STEP 1: whisper.cpp ============
_whisper_exe = None
if WCPP_DIR.exists():
    for p in WCPP_DIR.rglob("whisper-cli.exe"):
        _whisper_exe = p
        break
_whisper_model = WCPP_DIR / "ggml-small.bin"
ENGINE_OK = _whisper_exe is not None and _whisper_model.exists()
WHISPER_EXE = str(_whisper_exe) if _whisper_exe else ""
WHISPER_MODEL = str(_whisper_model)

# ASR pass 2 (2026-10-27): model + VAD ab asr-config.json se bante hain,
# taaki A/B test bina code badle ho sake. Defaults = purana rawaiya.
ASR_CFG_PATH = BASE / "asr-config.json"
_VAD_CANDIDATES = [WCPP_DIR / "ggml-silero-v6.2.0.bin",
                   WCPP_DIR / "ggml-silero-v5.1.2.bin"]

def _vad_path():
    for p in _VAD_CANDIDATES:
        if p.exists() and p.stat().st_size > 100_000:
            return p
    return None

def _asr_cfg():
    try:
        return json.loads(ASR_CFG_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}

def _model_path():
    name = _asr_cfg().get("model") or "ggml-small.bin"
    p = WCPP_DIR / name
    return str(p) if p.exists() else WHISPER_MODEL

# Echo guard (2026-10-27): assistant apni hi boli hui awaz sun kar khud ko
# hukum na de le. PLAYING_UNTIL = awaz bajne ka waqt (+ tail); LAST_SPOKEN
# se text-match par self-echo drop hota hai.
PLAYING = {"until": 0.0}
LAST_SPOKEN = {"text": "", "at": 0.0}

def _mark_playing(seconds):
    PLAYING["until"] = max(PLAYING["until"],
                            time.time() + max(0.3, seconds) + 0.5)

def _is_self_echo(text):
    if not text or not LAST_SPOKEN["text"]:
        return False
    if time.time() - LAST_SPOKEN["at"] > 10:
        return False
    a = re.sub(r"[^a-z0-9 ]", "", text.lower())
    b = re.sub(r"[^a-z0-9 ]", "", LAST_SPOKEN["text"].lower())
    if not a or not b:
        return False
    import difflib
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.72

# ============ STEP 2: laptop ka naksha ============
def _exe_candidates(*paths):
    for p in paths:
        if p and Path(p).exists():
            return str(p)
    return None

def load_browsers():
    la = os.environ.get("LOCALAPPDATA", "")
    pf = os.environ.get("PROGRAMFILES", "")
    pfx = os.environ.get("PROGRAMFILES(X86)", "")
    out = {}
    specs = {
        "chrome": (
            Path(la) / "Google/Chrome/User Data/Local State",
            _exe_candidates(Path(pf) / "Google/Chrome/Application/chrome.exe",
                            Path(pfx) / "Google/Chrome/Application/chrome.exe",
                            Path(la) / "Google/Chrome/Application/chrome.exe")),
        "brave": (
            Path(la) / "BraveSoftware/Brave-Browser/User Data/Local State",
            _exe_candidates(Path(pf) / "BraveSoftware/Brave-Browser/Application/brave.exe",
                            Path(pfx) / "BraveSoftware/Brave-Browser/Application/brave.exe",
                            Path(la) / "BraveSoftware/Brave-Browser/Application/brave.exe")),
        # PHASE 2 (2026-12-01): Edge bhi (Chromium wala hi format)
        "edge": (
            Path(la) / "Microsoft/Edge/User Data/Local State",
            _exe_candidates(Path(pfx) / "Microsoft/Edge/Application/msedge.exe",
                            Path(pf) / "Microsoft/Edge/Application/msedge.exe")),
    }
    for name, (state_path, exe) in specs.items():
        if not exe:
            continue
        profiles = {}
        last_used = None
        try:
            data = json.loads(state_path.read_text(encoding="utf-8"))
            cache = data.get("profile", {}).get("info_cache", {})
            for directory, info in cache.items():
                disp = (info.get("name") or directory).strip()
                if disp:
                    profiles[disp.lower()] = (directory, disp)
            last_used = data.get("profile", {}).get("last_used")
        except Exception:
            pass
        out[name] = {"exe": exe, "profiles": profiles,
                     "last_used": last_used}
    # PHASE 2: Firefox (profiles.ini - alag format, -P naam se khulta hai)
    try:
        ffx = _exe_candidates(Path(pf) / "Mozilla Firefox/firefox.exe",
                              Path(pfx) / "Mozilla Firefox/firefox.exe")
        ini = Path(os.environ.get("APPDATA", "")) / "Mozilla/Firefox/profiles.ini"
        if ffx and ini.exists():
            fprof, cur = {}, {}
            for line in ini.read_text(encoding="utf-8", errors="replace").splitlines() + ["[end]"]:
                line = line.strip()
                if line.startswith("["):
                    if cur.get("Name"):
                        fprof[cur["Name"].lower()] = (cur.get("Path", cur["Name"]), cur["Name"])
                    cur = {}
                elif "=" in line:
                    k, v = line.split("=", 1)
                    cur[k.strip()] = v.strip()
            out["firefox"] = {"exe": ffx, "profiles": fprof, "last_used": None}
    except Exception:
        pass
    return out

def scan_apps():
    roots = []
    appdata = os.environ.get("APPDATA", "")
    programdata = os.environ.get("PROGRAMDATA", "")
    if appdata:
        roots.append(Path(appdata) / "Microsoft/Windows/Start Menu/Programs")
    if programdata:
        roots.append(Path(programdata) / "Microsoft/Windows/Start Menu/Programs")
    apps = {}
    for r in roots:
        if r.exists():
            for lnk in r.rglob("*.lnk"):
                name = lnk.stem.strip().lower()
                if name and name not in apps and "uninstall" not in name:
                    apps[name] = str(lnk)
    return apps

def _ps_early(script, timeout=45):
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", script],
                           capture_output=True, text=True, timeout=timeout)
        return (r.stdout or "").strip()
    except Exception:
        return ""

def scan_store_apps():
    """Microsoft Store wali apps (WhatsApp waghera) .lnk scan me NAHI
    atin - ye Get-StartApps se milti hain, AppID ke sath."""
    out = {}
    js = _ps_early("Get-StartApps | Select-Object Name, AppID | ConvertTo-Json -Compress")
    if not js:
        return out
    try:
        data = json.loads(js)
        if isinstance(data, dict):
            data = [data]
        for item in data:
            name = (item.get("Name") or "").strip().lower()
            appid = item.get("AppID") or ""
            if name and appid and "uninstall" not in name:
                out.setdefault(name, "appid:" + appid)
    except Exception:
        pass
    return out

def scan_shell_apps():
    """Start Menu ka ASAL source (AppsFolder) - jo kuch Start Menu me
    nazar ata hai, wo sab yahan milta hai. Yehi tareeqa Windows khud
    aur baray launcher tools istemal karte hain."""
    out = {}
    js = _ps_early("$s=New-Object -ComObject Shell.Application; "
                   "$f=$s.NameSpace('shell:AppsFolder'); "
                   "$f.Items() | ForEach-Object { "
                   "[PSCustomObject]@{Name=$_.Name; AppID=$_.Path} } "
                   "| ConvertTo-Json -Compress", timeout=60)
    if not js:
        return out
    try:
        data = json.loads(js)
        if isinstance(data, dict):
            data = [data]
        for item in data:
            name = (item.get("Name") or "").strip().lower()
            appid = item.get("AppID") or ""
            if name and appid and "uninstall" not in name:
                out.setdefault(name, "appid:" + appid)
    except Exception:
        pass
    return out

BROWSERS = load_browsers()
# 2026-12-23 TEZ SHURUAT: pehle startup ki line par do PowerShell scan chalte the (tez PC par ~1.5 s,
# kamzor PC par 5-8 s). Ab pichhli fehrist cache se foran, pehli dafa sirf tez Start Menu scan; poora
# scan peeche chalta hai aur nayi fehrist khud mil jati hai.
_APPS_CACHE = BASE / "shared" / "apps-cache.json"


def _scan_all_apps():
    a = scan_shell_apps()
    a.update(scan_store_apps())
    a.update(scan_apps())
    return a


try:
    APPS = json.loads(_APPS_CACHE.read_text(encoding="utf-8"))
    if not isinstance(APPS, dict) or not APPS:
        raise ValueError("empty cache")
except Exception:
    APPS = scan_apps()


def _refresh_apps():
    try:
        fresh = _scan_all_apps()
        if not fresh:
            return
        APPS.update(fresh)
        for _k in [k for k in APPS if k not in fresh]:
            APPS.pop(_k, None)
        _APPS_CACHE.parent.mkdir(parents=True, exist_ok=True)
        _tmp = _APPS_CACHE.with_suffix(".tmp")
        _tmp.write_text(json.dumps(APPS, ensure_ascii=False), encoding="utf-8")
        os.replace(_tmp, _APPS_CACHE)
    except Exception as _ae:
        print("APPS refresh:", _ae)


threading.Thread(target=_refresh_apps, daemon=True, name="apps-refresh").start()

# ================= PHASE 2: LAPTOP KA ZINDA NAQSHA (2026-12-01) =================
# Har 5 minute (aur boot par): Start Menu apps, installed programs (registry),
# har browser ke profiles. Pichhli halat se farq = naya install / uninstall /
# naya profile -> diary + screen + Margus ko khabar. APPS/BROWSERS khud update.
LAPTOP_MAP_FILE = BASE / "shared" / "laptop-map.json"
LAPTOP_MAP = {"apps": [], "installed": {}, "browsers": {}, "changes": [], "at": 0}


def _scan_installed():
    """Registry Uninstall keys (HKLM 64/32 + HKCU): naam -> version."""
    out = {}
    try:
        import winreg
        roots = [(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
                 (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
                 (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall")]
        for hive, path in roots:
            try:
                k = winreg.OpenKey(hive, path)
            except OSError:
                continue
            for i in range(winreg.QueryInfoKey(k)[0]):
                try:
                    sk = winreg.OpenKey(k, winreg.EnumKey(k, i))
                    name = str(winreg.QueryValueEx(sk, "DisplayName")[0]).strip()
                    try:
                        if winreg.QueryValueEx(sk, "SystemComponent")[0] == 1:
                            continue
                    except OSError:
                        pass
                    try:
                        ver = str(winreg.QueryValueEx(sk, "DisplayVersion")[0])
                    except OSError:
                        ver = ""
                    if name and not name.lower().startswith(("update for", "security update", "hotfix")):
                        out[name] = ver
                except OSError:
                    continue
    except Exception:
        pass
    return out


def _laptop_refresh(announce=True):
    global BROWSERS
    try:
        new_apps = scan_shell_apps()
        try:
            new_apps.update(scan_store_apps())
            new_apps.update(scan_apps())
        except Exception:
            pass
        installed = _scan_installed()
        browsers = load_browsers()
    except Exception as e:
        print("LAPTOP MAP fail:", e)
        return
    prev = {}
    try:
        prev = json.loads(LAPTOP_MAP_FILE.read_text(encoding="utf-8"))
    except Exception:
        prev = {}
    changes = list(prev.get("changes") or [])
    stamp = time.strftime("%d %b %H:%M")
    events = []
    if prev.get("installed"):
        old = set(prev["installed"]); now = set(installed)
        events += [f"Nayi app install hui: {n}" for n in sorted(now - old)]
        events += [f"App uninstall hui: {n}" for n in sorted(old - now)]
    if prev.get("browsers"):
        for b, info in browsers.items():
            oldp = set((prev["browsers"].get(b) or []))
            nowp = set(disp for (_d, disp) in info["profiles"].values())
            if oldp or b in prev["browsers"]:
                events += [f"{b.title()} me naya profile: {n}" for n in sorted(nowp - oldp)]
                events += [f"{b.title()} se profile hata: {n}" for n in sorted(oldp - nowp)]
            else:
                events.append(f"Naya browser mila: {b.title()} ({len(nowp)} profiles)")
    for ev in events:
        changes.append({"at": stamp, "text": ev})
    changes = changes[-30:]
    data = {"at": time.time(), "apps": sorted(new_apps.keys()), "installed": installed,
            "browsers": {b: sorted(disp for (_d, disp) in info["profiles"].values()) for b, info in browsers.items()},
            "changes": changes}
    try:
        LAPTOP_MAP_FILE.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    LAPTOP_MAP.update(data)
    if new_apps:
        APPS.clear(); APPS.update(new_apps)
    if browsers:
        BROWSERS.clear(); BROWSERS.update(browsers)
    if events and announce:
        for ev in events[:8]:
            _diary_add("LAPTOP \u2014 " + ev)
        try:
            ui("sys", " | ".join(events[:4]))
        except Exception:
            pass
        try:
            _live_inject("[Laptop update] " + "; ".join(events[:5]) + ". Mauqa mile to User ko mukhtasar bata dena.")
        except Exception:
            pass


def _laptop_watch():
    time.sleep(25)
    while True:
        try:
            _laptop_refresh(announce=True)
        except Exception as e:
            print("LAPTOP watch:", e)
        time.sleep(300)


def _laptop_answer(query):
    q = (query or "").strip().lower()
    m = LAPTOP_MAP if LAPTOP_MAP.get("at") else {}
    if not m:
        try:
            m = json.loads(LAPTOP_MAP_FILE.read_text(encoding="utf-8"))
        except Exception:
            m = {}
    if not m:
        return _w2_fail("Laptop ka naqsha abhi tayyar nahi - 1 minute baad poochho.", "not-ready")
    if q in ("", "summary", "khulasa"):
        br = ", ".join(f"{b} ({len(p)} profiles)" for b, p in m.get("browsers", {}).items())
        ch = "; ".join(c["at"] + " " + c["text"] for c in (m.get("changes") or [])[-6:]) or "koi nahi"
        return _w2_ok(f"{len(m.get('apps', []))} apps Start Menu me, {len(m.get('installed', {}))} programs installed. "
                      f"Browsers: {br}. Haal ki tabdeeliyan: {ch}.")
    if q in ("changes", "naya", "new", "recent"):
        ch = "; ".join(c["at"] + " " + c["text"] for c in (m.get("changes") or [])[-12:])
        return _w2_ok(ch or "Pichhle dino koi app install/uninstall nahi hui.")
    hits_a = [a for a in m.get("apps", []) if q in a]
    try:
        _ma = _load_sibling("margus_apps")
        for h in (_ma.find(BASE, q) if _ma else []):
            lab = f"{h['name']} ('{h['why']}' se mili) -> {h['exe'] or h['open']}"
            if lab not in hits_a:
                hits_a.append(lab)
    except Exception:
        pass
    hits_i = [f"{n} {v}".strip() for n, v in m.get("installed", {}).items() if q in n.lower()]
    hits_p = [f"{b}: {p}" for b, ps in m.get("browsers", {}).items() for p in ps if q in p.lower()]
    if not (hits_a or hits_i or hits_p):
        return _w2_ok(f"'{query}' laptop par nahi mila (na app, na program, na browser profile).")
    parts = []
    if hits_a: parts.append("Apps: " + ", ".join(hits_a[:12]))
    if hits_i: parts.append("Installed: " + ", ".join(hits_i[:12]))
    if hits_p: parts.append("Browser profiles: " + ", ".join(hits_p[:12]))
    return _w2_ok(" | ".join(parts))


# Laptop ki yaaddasht (training) - User ki corrections yahan usool
# ban kar rehti hain. app_first = in naamo par hamesha installed
# SOFTWARE khulega, website nahi.
LAPTOP_MEM = {}
try:
    _mf = BASE / "laptop-memory.json"
    if _mf.exists():
        LAPTOP_MEM = json.loads(_mf.read_text(encoding="utf-8"))
except Exception:
    LAPTOP_MEM = {}
APP_FIRST = set(x.lower() for x in LAPTOP_MEM.get("app_first", []))

# SQLite yaad (Stage 2, sqlite-memory-design.md): facts ab
# margus-reminders.db me bhi rehte hain - expiry, dedup aur saboot
# (source/created_at) ke sath. laptop-memory.json rules ke liye
# waisa hi rahega; SQLite fail ho to app json par gir jata hai.
_JM = {"mod": None, "tried": False}

def _mem():
    if not _JM["tried"]:
        _JM["tried"] = True
        try:
            import margus_reminders as _m
            _new_db = BASE / "margus-reminders.db"
            _old_db = BASE / "jarvis_memory.db"
            if not _new_db.exists() and _old_db.exists():
                import shutil as _sh
                _sh.copy2(_old_db, _new_db)
            if _m.init_db(_new_db):
                _JM["mod"] = _m
        except Exception:
            _JM["mod"] = None
    return _JM["mod"]

try:
    _m0 = _mem()
    if _m0:
        _m0.prune_expired()
        _m0.migrate_from_json(BASE / "laptop-memory.json")
except Exception:
    pass
try:
    _map_data = json.dumps(
        {"browsers": {b: {"profiles": sorted(v["profiles"].keys())}
                      for b, v in BROWSERS.items()},
         "apps": sorted(APPS.keys())}, ensure_ascii=False, indent=1)
    (BASE / "assistant-map.json").write_text(_map_data, encoding="utf-8")
    # ek copy shared me bhi - taaki Muse bridge se parh kar jaanch sake
    (BASE / "shared" / "assistant-map.json").write_text(_map_data, encoding="utf-8")
except Exception:
    pass

# ============ Roman -> Devanagari (Chatterbox ke liye) ============
# Assistant ke jumle Roman me bante hain; Chatterbox ki Hindi awaz
# Devanagari par sab se saaf bolti hai. Pehle lafz-dictionary,
# na mile to harf-rule. (User ki final awaz: Chatterbox Hindi normal.)
DEV_WORDS = {
    "main": "मैं", "mein": "में", "mai": "मैं", "mujhe": "मुझे",
    "mera": "मेरा", "meri": "मेरी", "mere": "मेरे",
    "tum": "तुम", "tumhara": "तुम्हारा", "tumhari": "तुम्हारी",
    "tumhe": "तुम्हें", "aap": "आप", "aapka": "आपका", "aapki": "आपकी",
    "hai": "है", "hain": "हैं", "hun": "हूँ", "ho": "हो",
    "tha": "था", "thi": "थी", "hoga": "होगा", "hogi": "होगी",
    "ka": "का", "ki": "की", "ke": "के", "ko": "को", "se": "से",
    "par": "पर", "pe": "पे", "aur": "और", "bhi": "भी",
    "nahi": "नहीं", "na": "ना", "ye": "ये", "yeh": "ये",
    "wo": "वो", "woh": "वो", "is": "इस", "us": "उस", "un": "उन",
    "kya": "क्या", "kab": "कब", "kyun": "क्यों", "kyunke": "क्योंकि",
    "kaise": "कैसे", "kahan": "कहाँ", "kidhar": "किधर",
    "udhar": "उधर", "idhar": "इधर", "kitna": "कितना",
    "kitni": "कितनी", "kaun": "कौन", "kis": "किस", "kisko": "किसको",
    "aaj": "आज", "kal": "कल", "ab": "अब", "abhi": "अभी",
    "phir": "फिर", "boht": "बहुत", "bohat": "बहुत", "bahut": "बहुत",
    "thora": "थोड़ा", "thoda": "थोड़ा", "zyada": "ज़्यादा",
    "acha": "अच्छा", "achha": "अच्छा", "theek": "ठीक", "thik": "ठीक",
    "bilkul": "बिल्कुल", "zaroor": "ज़रूर", "shayad": "शायद",
    "lagta": "लगता", "lagti": "लगती", "lag": "लग",
    "kar": "कर", "karo": "करो", "karke": "करके", "karna": "करना",
    "karunga": "करूँगा", "raha": "रहा", "rahi": "रही", "rahe": "रहे",
    "diya": "दिया", "gaya": "गया", "gayi": "गई", "aaya": "आया",
    "aayi": "आई", "aya": "आया", "mila": "मिला", "mili": "मिली",
    "milega": "मिलेगा", "bolo": "बोलो", "bol": "बोल",
    "batao": "बताओ", "bata": "बता", "sun": "सुन", "suno": "सुनो",
    "dekho": "देखो", "dekh": "देख", "khol": "खोल", "kholo": "खोलो",
    "band": "बंद", "bhej": "भेज", "bhejo": "भेजो", "bheja": "भेजा",
    "le": "ले", "lo": "लो", "de": "दे", "do": "दो",
    "chalao": "चलाओ", "chalo": "चलो", "ruk": "रुक", "ruko": "रुको",
    "samajh": "समझ", "samjha": "समझा", "samjhi": "समझी",
    "khush": "ख़ुश", "thak": "थक", "thaka": "थका", "gussa": "ग़ुस्सा",
    "dil": "दिल", "ghar": "घर", "kaam": "काम", "waqt": "वक़्त",
    "din": "दिन", "raat": "रात", "subah": "सुबह", "shaam": "शाम",
    "dost": "दोस्त", "bhai": "भाई", "yar": "यार", "yaar": "यार",
    "naam": "नाम", "awaz": "आवाज़", "aawaz": "आवाज़",
    "battery": "बैटरी", "percent": "परसेंट", "volume": "वॉल्यूम",
    "screenshot": "स्क्रीनशॉट", "whatsapp": "व्हाट्सएप",
    "chrome": "क्रोम", "brave": "ब्रेव", "folder": "फ़ोल्डर",
    "file": "फ़ाइल", "message": "मैसेज", "computer": "कंप्यूटर",
    "laptop": "लैपटॉप", "internet": "इंटरनेट", "download": "डाउनलोड",
    "video": "वीडियो", "photo": "फ़ोटो", "app": "ऐप", "apps": "ऐप्स",
    "google": "गूगल", "youtube": "यूट्यूब", "music": "म्यूज़िक",
    "gana": "गाना", "alarm": "अलार्म", "reminder": "रिमाइंडर",
    "hello": "हैलो", "hi": "हाय", "ok": "ओके", "okay": "ओके",
    "please": "प्लीज़", "sorry": "सॉरी", "thanks": "थैंक्स",
    "jarvis": "जार्विस", "anas": "अनस",
    "ji": "जी", "han": "हाँ", "haan": "हाँ",
    "khuda": "ख़ुदा", "hafiz": "हाफ़िज़", "allah": "अल्लाह",
    "assalam": "अस्सलाम", "alaikum": "अलैकुम",
    "ek": "एक", "minute": "मिनट", "second": "सेकंड",
    "dun": "दूँ", "dunga": "दूँगा", "sunao": "सुनाओ",
    "pm": "पी एम", "am": "ए एम", "contacts": "कॉन्टैक्ट्स",
    "bolun": "बोलूँ", "karun": "करूँ", "rahun": "रहूँ",
    "kuch": "कुछ", "sab": "सब", "kabhi": "कभी",
    "hamesha": "हमेशा", "aaram": "आराम", "masla": "मसला",
    "koshish": "कोशिश", "jawab": "जवाब", "sawal": "सवाल",
    "zindagi": "ज़िंदगी", "maza": "मज़ा", "mazak": "मज़ाक",
    "fikar": "फ़िकर", "tension": "टेंशन", "neend": "नींद",
    "khana": "खाना", "pani": "पानी", "mausam": "मौसम",
    "baarish": "बारिश", "lahore": "लाहौर", "karachi": "कराची",
    "pakistan": "पाकिस्तान",
    "chahiye": "चाहिए", "save": "सेव", "start": "स्टार्ट",
    "stop": "स्टॉप", "open": "ओपन", "close": "क्लोज़",
    "search": "सर्च", "play": "प्ले", "pause": "पॉज़",
    "bola": "बोला", "boli": "बोली", "kaha": "कहा",
    "likha": "लिखा", "likh": "लिख",
    "waala": "वाला", "wala": "वाला", "wali": "वाली", "wale": "वाले",
    "liye": "लिए", "tarah": "तरह", "saath": "साथ",
    "andar": "अंदर", "bahar": "बाहर", "uper": "ऊपर", "neeche": "नीचे",
    "agar": "अगर", "lekin": "लेकिन", "magar": "मगर",
    "warna": "वरना", "isliye": "इसलिए",
    "kaisa": "कैसा", "kaisi": "कैसी", "thora.": "थोड़ा",
}

_DEV_CONS = [("chh", "छ"), ("kh", "ख"), ("gh", "घ"), ("ch", "च"),
             ("jh", "झ"), ("th", "थ"), ("dh", "ध"), ("ph", "फ़"),
             ("bh", "भ"), ("sh", "श"), ("k", "क"), ("g", "ग"),
             ("j", "ज"), ("t", "त"), ("d", "द"), ("n", "न"),
             ("p", "प"), ("f", "फ़"), ("b", "ब"), ("m", "म"),
             ("y", "य"), ("r", "र"), ("l", "ल"), ("v", "व"),
             ("w", "व"), ("s", "स"), ("h", "ह"), ("q", "क़"),
             ("z", "ज़"), ("x", "क्स"), ("c", "क")]
_DEV_VOW = [("aa", "ा"), ("ai", "ै"), ("au", "ौ"), ("ee", "ी"),
            ("oo", "ू"), ("a", ""), ("i", "ि"), ("e", "े"),
            ("o", "ो"), ("u", "ु")]
_DEV_VOW_IND = {"aa": "आ", "ai": "ऐ", "au": "औ", "ee": "ई",
                "oo": "ऊ", "a": "अ", "i": "इ", "e": "ए",
                "o": "ओ", "u": "उ"}
_DEV_DIGITS = "०१२३४५६७८९"


def _dev_word(w):
    if w in DEV_WORDS:
        return DEV_WORDS[w]
    out = []
    i, n = 0, len(w)
    while i < n:
        cons, clen = None, 0
        for c, dc in _DEV_CONS:
            if w.startswith(c, i):
                cons, clen = dc, len(c)
                break
        if cons is not None:
            i += clen
            vow, vlen = None, 0
            for v, dm in _DEV_VOW:
                if w.startswith(v, i):
                    vow, vlen = dm, len(v)
                    break
            if vow is not None:
                out.append(cons + vow)
                i += vlen
            else:
                out.append(cons + "्")
            continue
        hit = False
        for v, _dm in _DEV_VOW:
            if w.startswith(v, i):
                out.append(_DEV_VOW_IND[v])
                i += len(v)
                hit = True
                break
        if hit:
            continue
        out.append(w[i])
        i += 1
    s = "".join(out)
    if s.endswith("्") and len(s) > 2:
        s = s[:-1]  # aakhri halant hata do - lafz adhoora na lage
    return s


def to_dev(text):
    """Roman mix jumle ko Devanagari me badlo (sirf TTS ke liye,
    screen par Roman hi rahega - User ka usool)."""
    if not text:
        return text
    if any("ऀ" <= c <= "ॿ" for c in text):
        return text
    t = text.lower()
    t = "".join(_DEV_DIGITS[int(c)] if c.isdigit() else c for c in t)
    toks = re.findall(r"[a-z0-9ऀ-ॿ]+|[.,!?;:]", t)
    parts = []
    for tok in toks:
        if tok in ".,!?;:":
            if parts:
                parts[-1] += ("।" if tok == "." else tok)
            continue
        parts.append(_dev_word(tok))
    return " ".join(parts)


# ============ Chatterbox awaz (worker file-queue) ============
TTS_DIR = BASE / "shared" / "tts"
TTS_INBOX = TTS_DIR / "inbox"
_tts_seq = [0]

# ============ Gemini awaz (Charon) - testing relay ============
# Gemini ki key sirf Muse ke paas hai (secure connector), laptop par
# nahi ja sakti. Is liye naya jumla shared/voice me cmd file ban kar
# Muse tak jata hai; Muse Charon ki awaz bana kar cache me bhej
# deta hai. Ek dafa bana jumla hamesha laptop ke cache se foran
# bajta hai. Band karna ho to gemini-tts.json me enabled=false.
GEMINI_TTS_CFG = BASE / "gemini-tts.json"
GEMINI_CACHE = BASE / "shared" / "tts-gemini" / "cache"

def _gemini_enabled():
    try:
        return bool(json.loads(
            GEMINI_TTS_CFG.read_text(encoding="utf-8")).get("enabled"))
    except Exception:
        return False

def _gemini_key(text):
    import hashlib
    return hashlib.sha1(
        ("gemini|" + text).encode("utf-8")).hexdigest()[:16]

def _play_wav_file(wav):
    try:
        with wave.open(str(wav), "rb") as _wv:
            _mark_playing(_wv.getnframes() / float(_wv.getframerate()))
    except Exception:
        _mark_playing(2.0)
    import winsound
    winsound.PlaySound(str(wav), winsound.SND_FILENAME)
    return True

def _gemini_tts_play(text):
    """Charon ki awaz: pehle laptop cache, phir Muse relay se naya
    jumla. Fail par False - bolne wala phir Chatterbox par jata hai."""
    if not text or not text.strip() or not _gemini_enabled():
        return False
    try:
        GEMINI_CACHE.mkdir(parents=True, exist_ok=True)
        key = _gemini_key(text)
        wav = GEMINI_CACHE / (key + ".wav")
        if wav.exists():
            return _play_wav_file(wav)
        rid = f"g{int(time.time() * 1000)}"
        (VOICE_DIR / f"cmd-{rid}.json").write_text(json.dumps(
            {"id": rid, "text": "GEMINI-TTS: " + text, "ts": rid[1:]},
            ensure_ascii=False), encoding="utf-8")
        done = VOICE_DIR / f"gemini-done-{rid}.json"
        t0 = time.time()
        while time.time() - t0 < 170:
            b64 = GEMINI_CACHE / (key + ".b64")
            if b64.exists():
                import base64
                wav.write_bytes(base64.b64decode(
                    b64.read_text(encoding="ascii", errors="ignore")))
                try:
                    b64.unlink()
                except Exception:
                    pass
                return _play_wav_file(wav)
            if done.exists():
                try:
                    info = json.loads(done.read_text(encoding="utf-8"))
                except Exception:
                    info = {}
                if info.get("error"):
                    return False
            time.sleep(0.3)
        return False
    except Exception:
        return False


def _tts_alive():
    try:
        st = (TTS_DIR / "worker-status.txt").read_text(
            encoding="utf-8").strip()
        if st == "ready":
            return True
        if st.startswith("ready"):
            return (time.time() - int(st.split()[1])) < 30
    except Exception:
        pass
    return False


def _tts_ensure():
    """Worker band ho to khud chalao (cb-venv, detached)."""
    try:
        if _tts_alive():
            return
        py = BASE / "cb-venv" / "Scripts" / "python.exe"
        wk = BASE / "cb_worker.py"
        if not py.exists() or not wk.exists():
            return
        TTS_INBOX.mkdir(parents=True, exist_ok=True)
        logf = open(TTS_DIR / "worker-console.log", "a", encoding="utf-8")
        subprocess.Popen([str(py), str(wk)], cwd=str(BASE),
                         stdout=logf, stderr=logf,
                         creationflags=0x00000008 | 0x08000000)
        try:
            logf.close()
        except Exception:
            pass
    except Exception:
        pass


def _tts_render_play(text):
    """Pehle Gemini (Charon) cache/relay, phir Chatterbox (Devanagari
    bhej kar). Dono fail hon to False."""
    if _gemini_tts_play(text):
        return True
    dev = to_dev(text)
    if not dev or not dev.strip():
        return False
    if not _tts_alive():
        _tts_ensure()
    TTS_INBOX.mkdir(parents=True, exist_ok=True)
    _tts_seq[0] += 1
    rid = f"{int(time.time() * 1000)}-{_tts_seq[0]}"
    (TTS_INBOX / f"req-{rid}.json").write_text(
        json.dumps({"id": rid, "text": dev, "lang": "hi"},
                   ensure_ascii=False), encoding="utf-8")
    done = TTS_INBOX / f"done-{rid}.json"
    t0 = time.time()
    while time.time() - t0 < 240:
        if done.exists():
            try:
                info = json.loads(done.read_text(encoding="utf-8"))
            except Exception:
                info = {}
            try:
                done.unlink()
            except Exception:
                pass
            wav = info.get("wav")
            if wav and Path(wav).exists():
                try:
                    with wave.open(str(wav), "rb") as _wv:
                        _mark_playing(_wv.getnframes() /
                                      float(_wv.getframerate()))
                except Exception:
                    _mark_playing(2.0)
                import winsound
                winsound.PlaySound(wav, winsound.SND_FILENAME)
                return True
            return False
        time.sleep(0.3)
    return False


def _speak_sapi(text):
    """Purani SAPI awaz - sirf emergency fallback (Chatterbox fail ho to),
    taaki assistant goonga na ho jaye."""
    _mark_playing(len(text) / 13.0)
    env = dict(os.environ)
    env["VOICE_TEXT"] = text
    ps = ("Add-Type -AssemblyName System.Speech; "
          "(New-Object System.Speech.Synthesis.SpeechSynthesizer)"
          ".Speak($env:VOICE_TEXT)")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                   env=env, timeout=90, capture_output=True)


# ============ bolna ============
def _app_muted():
    """Interface mute (2026-10-29, User ka hukm): mute = mic + speaker,
    dono ek saath band. LIVE_MUTE_FILE hi ek signal hai - Live,
    app ki apni awaaz aur sunna, teeno isi ko dekhte hain."""
    try:
        return LIVE_MUTE_FILE.exists()
    except Exception:
        return False


def speak(text, wait=True, show=True):
    if show:
        ui("bot", text)
    if _app_muted():
        # Mute me likha hua dikhega, awaaz NAHI bajegi.
        return
    def _do():
        with SPEAK_LOCK:
            try:
                LAST_SPOKEN["text"] = text
                LAST_SPOKEN["at"] = time.time()
                ui_status("Bol raha hai...")
                if _tts_render_play(text):
                    return
                ui("sys", "(Chatterbox awaz nahi bani - purani awaz se bol raha hun)")
                _speak_sapi(text)
            except Exception as e:
                ui("sys", f"(awaz nahi ban saki: {e})")
    if wait:
        _do()
    else:
        threading.Thread(target=_do, daemon=True).start()


def _mkey(base=None):
    """2026-12-10 Margus chabi-ghar: key pehle Windows taale (DPAPI) se, na ho to purani txt."""
    b = base if base is not None else BASE
    try:
        import margus_keys
        k = margus_keys.read(b, "gemini")
        if k:
            return k
    except Exception:
        pass
    try:
        return (Path(b) / "gemini-key.txt").read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def ps_run(script, timeout=30):
    # 2026-12-10: Margus command runner (margus_shell) - output file me, GUI app pipe na pakde,
    # timeout par poora tree band, UTF-8. Na mile to purana raasta.
    try:
        sh = _shell()
        if sh is not None and hasattr(sh, "_run_files"):
            return sh.run_powershell(script, timeout=timeout)[1]
    except Exception:
        pass
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", script],
                           capture_output=True, text=True, timeout=timeout)
        return (r.stdout or "").strip()
    except Exception:
        return ""

def press_key(vk):
    ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
    ctypes.windll.user32.keybd_event(vk, 0, 2, 0)

VK = {"vol_up": 0xAF, "vol_down": 0xAE, "mute": 0xAD,
      "next": 0xB0, "prev": 0xB1, "play_pause": 0xB5}

# ============ recording + pehchan ============
def rms(frame):
    return float(np.sqrt(np.mean(frame.astype(np.float64) ** 2)))

def record_utterance(stream, start_timeout=None, silence_end=SILENCE_END_SCAN):
    frames = []
    pre = []   # pre-roll: awaz se pehle ke ~8 frame - pehla lafz na kate
    started = False
    silence = 0.0
    t_wait = time.time()
    t_rec = None
    fc = 0
    while True:
        data, _ = stream.read(FRAME)
        f = data[:, 0].copy()
        fc += 1
        if fc % 2 == 0:
            try:
                ui_push({"type": "level", "value": round(min(1.0, rms(f) / 2600.0), 3)})
            except Exception:
                pass
        loud = rms(f) > SILENCE_RMS
        if not started:
            pre.append(f)
            if len(pre) > 8:
                pre.pop(0)
            if loud:
                started = True
                frames = list(pre)
                pre = []
                t_rec = time.time()
            elif start_timeout is not None and time.time() - t_wait > start_timeout:
                return None
            continue
        frames.append(f)
        if loud:
            silence = 0.0
        else:
            silence += FRAME / SR
            if silence >= silence_end:
                break
        if t_rec and time.time() - t_rec >= MAX_CMD_SEC:
            break
    if not frames:
        return None
    audio = np.concatenate(frames)
    wav_path = VOICE_DIR / "last-command.wav"
    with wave.open(str(wav_path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(audio.astype(np.int16).tobytes())
    return wav_path

CMD_PROMPT = ("Jarvis WhatsApp message Chrome battery volume screenshot "
              "kholo band karo bhejo batao Ahmed Bilal Ali Usman Fatima "
              "Ayesha")
CHAT_PROMPT = ("Jarvis aaj kal main boht khush hun thak gaya samajh nahi "
               "aa raha message bhejo Ahmed ko WhatsApp par Chrome kholo "
               "battery kitni hai volume kam karo screenshot le lo")

# Grok ke ASR jawab se parakh kar chuni dictionary (2026-10-27).
# Sirf mehfooz entries: "kam => kaam" jaisi entries jaan kar nahi
# rakhin - "volume kam karo" toot jata. Lambe jumle pehle lagte hain.
CORRECTIONS = {
    "message kar do": "message kar do", "misj kar do": "message kar do",
    "misj bhejo": "message bhejo", "screen shot le lo": "screenshot le lo",
    "screenshot le lo": "screenshot le lo", "chrome kholo": "chrome kholo",
    "crom kholo": "chrome kholo", "battery kitni": "battery kitni",
    "bateri kitni": "battery kitni", "volume kam": "volume kam",
    "voluem kam": "volume kam", "neend aa rahi": "neend aa rahi",
    "nind aa rahi": "neend aa rahi", "thak gaya hun": "thak gaya hun",
    "thak gya hun": "thak gaya hun", "khush hun": "khush hun",
    "khosh hun": "khush hun", "khosh hon": "khush hun",
    "udaas hun": "udaas hun",
    "udas hun": "udaas hun", "pareshan hun": "pareshan hun",
    "samajh nahi": "samajh nahi", "boht mushkil": "boht mushkil",
    "bht mushkil": "boht mushkil", "ke liye": "ke liye",
    "whats app": "whatsapp",
    "screen shot": "screenshot", "bhej do": "bhejo",
    "khol do": "kholo", "kyun ke": "kyunke", "kr do": "kar do",
    "main ja rha": "main ja raha",
    "misj": "message", "min": "main", "bht": "boht", "khosh": "khush",
    "pr": "par", "chahye": "chahiye", "chaiye": "chahiye",
    "kyonke": "kyunke", "samaj": "samajh", "samjh": "samajh",
    "bata": "batao", "btao": "batao", "bhej": "bhejo", "khol": "kholo",
    "band kro": "band karo", "thik": "theek", "bahut": "boht",
    "zada": "zyada", "krna": "karna", "jaana": "jana", "nind": "neend",
    "udas": "udaas", "pareshaan": "pareshan", "shukria": "shukriya",
    "lhr": "lahore", "ahmad": "ahmed", "jervis": "jarvis",
    "jarwis": "jarvis", "hoon": "hun", "muje": "mujhe", "mujh": "mujhe",
    "yar": "yaar", "acha": "achha", "rha": "raha", "gya": "gaya",
    "kr": "kar", "ni": "nahi", "hon": "hun", "jaao": "jao",
    # ChatGPT ke ASR jawab se cross-check kar ke mehfooz izafay:
    "thik hy": "theek hai", "thk hai": "theek hai",
    "tek hai": "theek hai", "bnd karo": "band karo",
    "kaam krna": "kaam karna", "islam abad": "islamabad",
    "faisal abad": "faisalabad", "jar wis": "jarvis",
    "krom": "chrome", "chrom": "chrome", "mesj": "message",
    "msg": "message", "battry": "battery", "bettery": "battery",
    "volum": "volume", "watsapp": "whatsapp", "whatsap": "whatsapp",
    "bohat": "boht", "bohot": "boht", "buhat": "boht",
    "mosam": "mausam", "mousam": "mausam", "nend": "neend",
    "kro": "karo", "khloo": "kholo", "bhjo": "bhejo",
    "samjhna": "samajhna", "samajna": "samajhna", "kiunke": "kyunke",
    "kyunki": "kyunke", "chahiyeh": "chahiye", "chahie": "chahiye",
    "usmaan": "usman", "osman": "usman", "bilaal": "bilal",
    "aisha": "ayesha", "sukriya": "shukriya", "sukria": "shukriya",
    "lahor": "lahore", "karachy": "karachi", "krachi": "karachi",
    "faislabad": "faisalabad", "islamabd": "islamabad",
    "jaavis": "jarvis",
    "jaarvis": "jarvis", "jaarwis": "jarvis", "jarvees": "jarvis",
    "kaseh": "kaise", "kesay": "kaise", "kese": "kaise", "kase": "kaise",
    "kaiseho": "kaise ho", "hotum": "ho tum", "hotham": "ho tum",
}

def apply_corrections(text):
    """Whisper ki aam ghaltiyan durust karo - jumle pehle, phir alfaz.
    Sirf token ki sarhad par badlav, naam/lafz ke andar kabhi nahi."""
    if not text:
        return text
    out = " " + text.lower() + " "
    for wrong in sorted(CORRECTIONS, key=len, reverse=True):
        if " " in wrong or wrong in out:
            out = out.replace(" " + wrong + " ", " " + CORRECTIONS[wrong] + " ")
    return out.strip()

HALLUCINATIONS = {
    "a très bien", "a tres bien", "thank you", "thank you very much",
    "thanks for watching", "merci", "[music]", "(music)", "music",
    "[applause]", "(applause)", "applause", "sous-titres", "subtitles",
}

def _noise_repeat(text):
    """ASR hallucination ki pehchan: ek hi lafz/jumla baar baar
    dohraaya gaya ho (room ki awaz par whisper aksar aisi gandagi
    banata hai - 'saath liye saath liye...'). 4+ alfaz me sab se
    zyada dohraaya lafz ya bigram 60% se zyada hisse par ho to
    ye asal baat nahi, shor hai."""
    words = [w.lower() for w in text.split()]
    if len(words) < 4:
        return False
    from collections import Counter
    wc = Counter(words)
    if wc.most_common(1)[0][1] / len(words) > 0.6:
        return True
    bc = Counter(zip(words, words[1:]))
    if bc and bc.most_common(1)[0][1] * 2 / len(words) > 0.6:
        return True
    return False


def _whisper_mean_p(json_path):
    """-ojf json se tamam tokens ki ausat probability. Na mile
    to None (filter khamoshi se skip)."""
    try:
        data = json.loads(Path(json_path).read_text(
            encoding="utf-8", errors="ignore"))
        ps = []
        for seg in data.get("transcription", []) or []:
            for tok in seg.get("tokens", []) or []:
                p = tok.get("p")
                if isinstance(p, (int, float)):
                    ps.append(float(p))
        if ps:
            return sum(ps) / len(ps)
    except Exception:
        pass
    return None


def transcribe(wav_path, lang="auto", prompt=None, profile="long"):
    out_base = str(VOICE_DIR / "last-command-out")
    txt_file = Path(out_base + ".txt")
    try:
        if txt_file.exists():
            txt_file.unlink()
    except Exception:
        pass
    # Grok ke ASR jawab se parakhay hue do profiles (2026-10-27):
    # short = sakht (chhoti awaz par hallucination rokna), long = naram.
    if profile == "short":
        prof = ["-bs", "8", "-bo", "5", "-nth", "0.5", "-lpt", "-0.6",
                "-et", "2.2"]
    else:
        prof = ["-bs", "5", "-bo", "5", "-nth", "0.6", "-lpt", "-1.0",
                "-et", "2.4"]
    args = [WHISPER_EXE, "-m", _model_path(), "-f", str(wav_path),
            "-l", lang, "-t", "8"] + prof + [
            "-tp", "0.0", "-tpi", "0.2", "-sns",
            "-otxt", "-ojf", "-of", out_base, "-nt"]
    # Silero VAD (ASR pass 2): sirf long profile par, jab model file
    # mojood ho aur config mana na kare. Khamushi ke hisse katne se
    # lambay jumlo ki pehchan behtar hoti hai.
    _vad = _vad_path()
    if profile == "long" and _asr_cfg().get("vad", True) and _vad:
        args += ["--vad", "-vm", str(_vad), "-vt", "0.5"]
    if prompt:
        args += ["--prompt", prompt]
    r = subprocess.run(args, capture_output=True, timeout=180)
    if r.returncode != 0 or not txt_file.exists():
        ui("sys", f"(whisper.cpp masla: code {r.returncode})")
        return ""
    text = txt_file.read_text(encoding="utf-8", errors="ignore").strip()
    text = " ".join(text.split())
    if text.startswith("[") and text.endswith("]"):
        return ""
    # ASR pass 2 noise filter (2026-10-27): kamre ke shor par bane
    # hallucination chat/command tak na pahunchen.
    if _noise_repeat(text):
        ui("sys", "(Noise roka: dohraaya hua ASR text.)")
        return ""
    _mp = _whisper_mean_p(out_base + ".json")
    if _mp is not None and _mp < 0.35:
        ui("sys", f"(Noise roka: whisper confidence bohat kam, {_mp:.2f}.)")
        return ""
    return text

def romanise(text):
    """Whisper ka native-script (Devanagari/Urdu) output Roman me badlo.
    Screen par bhi sirf Roman dikhega aur engines ko bhi saaf text milega
    (User ka usool: sab Roman). Latin text waise ka waisa rehta hai."""
    if not text:
        return text
    if not any('\u0900' <= c <= '\u097F' or '\u0600' <= c <= '\u06FF' for c in text):
        return text
    try:
        import margus_brain as _jb2
        toks = _jb2.normalize(text)
        out = " ".join(t.roman for t in toks if t.roman)
        return out or text
    except Exception:
        return text


# ============ hukum pehchan (v2.1) ============
OPEN_WORDS = ["open", "kholo", "khol do", "khol", "chalao", "chala do", "launch", "start",
              "खोलो", "کھولو", "کھول دو", "چلاؤ"]
CLOSE_WORDS = ["close", "band kar", "band", "quit", "exit",
               "बंद", "بند کرو", "بند کر دو"]
SITES = {
    "youtube": "https://www.youtube.com",
    "google": "https://www.google.com",
    "gmail": "https://mail.google.com",
    # WhatsApp yahan NAHI hai (User ka Rule #1): installed software
    # hi khulega, website kabhi nahi - APP_FIRST wala rasta dekho.
    "facebook": "https://www.facebook.com",
    "instagram": "https://www.instagram.com",
}
EXE_TABLE = {"chrome": "chrome.exe", "brave": "brave.exe",
             "notepad": "notepad.exe", "capcut": "CapCut.exe"}

def _norm(s):
    return re.sub(r"\s+", "", s.lower())

def find_app(low):
    nlow = _norm(low)
    for name in sorted(APPS.keys(), key=len, reverse=True):
        if name in low or _norm(name) in nlow:
            return name
    return None

def _fallback_ok(text):
    """Gate se giri hui baat ko chat par bhejne ka faisla - User ka
    hukm (2026-10-27 08:43): ignore wala scene khatam; samajh na aye
    to assistant PUCHE / samajhne ki koshish kare. Sirf chhoti, saaf,
    boli-jaisi baat jaye gi; 45s cooldown aur ek hi jumla dobara nahi
    (TV/room ki awaz par baar baar bolne se hifazat)."""
    t = (text or "").strip()
    words = t.split()
    if len(t) < 3 or not (2 <= len(words) <= 10):
        return False
    if time.time() - LAST_FALLBACK[0] < 45:
        return False
    if t.lower() == LAST_FALLBACK[1]:
        return False
    return True


def extract_command(text):
    low = text.lower()
    for v in WAKE_VARIANTS:
        i = low.find(v)
        if i >= 0:
            # 'Jarvis' suna - agli saans me jumla aye to wo bhi hukum hai.
            # (User aksar 'Jarvis' keh kar ruk kar bolta hai - us ka jumla
            # 'mere liye nahi tha' keh kar ignore ho jata tha. 2026-10-27.)
            WAKE_UNTIL[0] = time.time() + 12
            GATE["kind"] = "wake"
            return text[i + len(v):].strip(" .,!?:;-")
    # Fuzzy wake: 'jaarvis' jaisi nayi spellings jo list me nahi -
    # 'jarvis' se 78%+ milta har lafz wake mana jaye. (2026-10-27 ki
    # live test me 'jaarvis kaseh hotum' ignore ho gaya tha - User ki
    # shikayat. Ab spelling thodi idhar udhar ho, wake nahi chutega.)
    for m in re.finditer(r"[a-z]+", low):
        tok = m.group(0)
        if 5 <= len(tok) <= 8 and \
           difflib.SequenceMatcher(None, tok, "jarvis").ratio() >= 0.78:
            WAKE_UNTIL[0] = time.time() + 12
            GATE["kind"] = "wake"
            return text[m.end():].strip(" .,!?:;-")
    if time.time() < WAKE_UNTIL[0] and len(text.strip()) >= 3:
        GATE["kind"] = "wake"
        return text
    # Conversation mode: ek hukum ke baad 60 second tak jo bolo wo
    # hukum hai - 'Jarvis' dobara kehna nahi parta.
    if time.time() < CONV_UNTIL[0] and len(text.strip()) >= 3:
        GATE["kind"] = "conv"
        return text
    GATE["kind"] = "keyword"
    # Salaam-dua: akela 'hi / hello / salam / kaise ho' bolo to bhi
    # jawab milega - 2 harf wale salaam lambai wale darwaze (kam az
    # kam 3 harf) se gir jate the. (User ki photo 2026-10-27 07:38:
    # 'hi' ignore ho gaya tha.) Sirf PURA jumla salaam ho tab hi.
    _g = re.sub(r"[^a-z ]", "", low).strip()
    if _g in GREETINGS:
        return text
    # Salaam ki ASR-garbar spellings ('kase ho' waghera) - fuzzy match.
    # (2026-10-27 07:41: mic ne 'kaise' ko 'kase' likha aur salaam phir
    # ignore ho gaya. Sirf sahi spelling par test karna meri galti thi -
    # ab check khud garbar-bardasht hai.)
    if len(_g) >= 4:
        for _gr in GREETINGS:
            if difflib.SequenceMatcher(None, _g, _gr).ratio() >= 0.80:
                return text
    has_open = any(w in low for w in OPEN_WORDS)
    has_close = any(w in low for w in CLOSE_WORDS)
    if "Muse" in low and ("bolo" in low or "keh" in low or "kaho" in low or "बोलो" in low):
        return text
    if has_open or has_close:
        if find_app(low) or any(b in low for b in ("chrome", "brave")) \
           or any(s in low for s in SITES) or "folder" in low \
           or "profile" in low:
            return text
    if "screenshot" in low or "volume" in low or "awaz" in low \
       or "آواز" in low or "battery" in low:
        return text
    if "whatsapp" in low and any(w in low for w in (
            "khol", "jao", "chal", "band", "bhej", "send", "message",
            "likh", " ko ", "kar do", "karo", "open", "close", "dikha")):
        return text
    return None

# ============ amal ============
def do_open_app(name):
    # Browser hamesha us ke MAIN (last-used) profile ke saath kholo -
    # baghair profile ke Brave/Chrome PROFILE PICKER khol deta hai
    # (User ki shikayat 2026-10-27 12:38: "profiles new open kar
    # raha hai, woh masla HAL karo").
    if name in BROWSERS:
        disp = _browser_main_disp(name)
        if disp:
            return do_open_browser(name, profile_name=disp)
        return do_open_browser(name)
    path = APPS.get(name)
    if not path:
        return False
    try:
        if path.startswith("appid:"):
            subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + path[6:]])
        else:
            os.startfile(path)
        return True
    except Exception:
        return False

def _browser_main_disp(browser):
    """Browser ke main (last-used) profile ka display name."""
    info = BROWSERS.get(browser) or {}
    profs = info.get("profiles") or {}
    if not profs:
        return None
    last = info.get("last_used")
    if last:
        for pname, (directory, disp) in profs.items():
            if directory == last:
                return disp
    return next(iter(profs.values()))[1]


def _open_url_default(url):
    """URL ko main browser (Brave) ke main profile me kholo."""
    disp = _browser_main_disp("brave")
    if disp:
        return do_open_browser("brave", profile_name=disp, url=url)
    return do_open_browser("brave", url=url)


# BROWSER MAHUL (context): jo browser/profile aakhri dafa khula,
# aage ke links/searches usi me khulenge (User ki shikayat
# 2026-10-27 13:19: Chrome profile 010 kholne ke baad bhi
# YouTube Brave me khul raha tha, kyunke open_url hamesha Brave
# par jata tha).
BROWSER_CTX = {"browser": None, "profile": None}


def _resolve_profile_disp(browser, prof_name):
    """Profile ke naam se us ka display naam. PEHLE exact match
    (parakh 2026-10-27 13:22: '010' mangne par fuzzy ne '01' pakar
    liya tha, kyunke '01' lafz '010' ke andar hai - Chrome me '01'
    aur '010' ALAG profiles hain)."""
    profs = (BROWSERS.get(browser) or {}).get("profiles") or {}
    pl = (prof_name or "").strip().lower()
    if not pl:
        return None
    for pname, (_dir, disp) in profs.items():
        if pl == pname:
            return disp
    for pname, (_dir, disp) in profs.items():
        if pl in pname or pname in pl:
            return disp
    return None


def _open_url_ctx(url, browser=None, profile=None):
    """URL ko sahi jagah kholo: (1) jo browser/profile saaf kaha
    gaya, (2) warna maujooda BROWSER_CTX, (3) warna Brave main.
    (ok, kahan_khula) wapas karta hai."""
    b = (browser or "").strip().lower()
    if b not in BROWSERS:
        b = BROWSER_CTX.get("browser") or "brave"
    disp = None
    if profile:
        disp = _resolve_profile_disp(b, profile)
    if not disp and BROWSER_CTX.get("browser") == b:
        disp = BROWSER_CTX.get("profile")
    if not disp:
        disp = _browser_main_disp(b)
    ok = (do_open_browser(b, profile_name=disp, url=url) if disp
          else do_open_browser(b, url=url))
    where = f"{b} ke '{disp}' profile" if disp else b
    return ok, where


_EXPLORER_NAMES = ("explorer", "file explorer", "files", "this pc", "my computer", "file manager",
                   "windows explorer", "explorer.exe")


def _close_explorer_windows():
    """Sirf File Explorer ki FOLDER windows band karo (WM_CLOSE). explorer.exe ko kabhi kill nahi -
    wahi Windows ki taskbar aur desktop bhi chalata hai."""
    from ctypes import wintypes
    u = ctypes.windll.user32
    found = []
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _cb(h, _l):
        try:
            buf = ctypes.create_unicode_buffer(64)
            u.GetClassNameW(h, buf, 64)
            if buf.value in ("CabinetWClass", "ExploreWClass") and u.IsWindowVisible(h):
                found.append(h)
        except Exception:
            pass
        return True
    u.EnumWindows(proc(_cb), 0)
    for h in found:
        u.PostMessageW(h, 0x0010, 0, 0)          # WM_CLOSE
    return len(found)


def do_close_app(target):
    # 2026-12-23 BUG FIX: "explorer band karo" par pehle taskkill /IM explorer.exe /F chalta tha -
    # poori taskbar aur desktop gayab ho jate the. Ab sirf folder windows band hoti hain.
    if str(target or "").strip().lower() in _EXPLORER_NAMES:
        _close_explorer_windows()
        return True
    safe = re.sub(r"[^a-zA-Z0-9 ]", "", target)
    if safe:
        ps_run(f"Get-Process | Where-Object {{$_.MainWindowTitle -like '*{safe}*'}} | "
               "ForEach-Object { $_.CloseMainWindow() }")
    exe = EXE_TABLE.get(target)
    if exe:
        subprocess.run(["taskkill", "/IM", exe, "/F"], capture_output=True, timeout=15)
    return True

def do_open_browser(browser, profile_name=None, url=None):
    info = BROWSERS.get(browser)
    if not info:
        return False
    args = [info["exe"]]
    if profile_name:
        for pname, (directory, disp) in info["profiles"].items():
            if pname == profile_name.lower() or profile_name.lower() in pname:
                if browser == "firefox":
                    args += ["-P", disp]
                else:
                    args.append(f"--profile-directory={directory}")
                break
    if url:
        args.append(url)
    subprocess.Popen(args)
    return True

def _search_url(low):
    m = re.search(r"search(?: for)?\s+(.+)", low)
    if m:
        q = m.group(1).strip(" .")
        if q:
            return "https://www.google.com/search?q=" + urllib.parse.quote_plus(q)
    return None

def _site_in(low):
    for name, url in SITES.items():
        if name in low:
            return url
    return None

# ============ WHATSAPP SKILL (deep link + boli hui tasdeeq) ============
CONTACTS_FILE = BASE / "contacts.json"

def load_contacts():
    try:
        data = json.loads(CONTACTS_FILE.read_text(encoding="utf-8"))
        return data.get("contacts", [])
    except Exception:
        return []

CONTACTS = load_contacts()

def find_contacts(name_raw):
    """Naam se milne wale SAARE contacts, tartib me (pehle exact,
    phir substring, phir fuzzy). Khali list = koi match nahi.
    FIX 2026-10-29: pehle ye function pehla match utha kar wapas
    karta tha - do contacts ek naam se hon to ghalat aadmi ko
    message/call chala jata tha, bina pooche. Ab callers ko poori
    list milti hai aur ek se zyada hon to user se chunna LAZMI hai."""
    n = _norm(name_raw)
    if not n:
        return []
    exact, sub = [], []
    for c in CONTACTS:
        names = [c.get("name", "")] + list(c.get("aliases") or [])
        norms = [_norm(nm) for nm in names if _norm(nm)]
        if n in norms:
            exact.append(c)
        elif any(nn in n or n in nn for nn in norms):
            sub.append(c)
    if exact:
        return exact
    if sub:
        return sub
    choices = [c.get("name", "") for c in CONTACTS]
    if not choices:
        return []
    try:
        from rapidfuzz import process as _rfp
        got = _rfp.extract(name_raw, choices, score_cutoff=70, limit=10)
        if got:
            return [CONTACTS[idx] for _ch, _sc, idx in got]
    except Exception:
        pass
    import difflib
    scored = []
    for i, ch in enumerate(choices):
        r = difflib.SequenceMatcher(None, name_raw, ch).ratio()
        if r >= 0.6:
            scored.append((r, i))
    scored.sort(reverse=True)
    return [CONTACTS[i] for _r, i in scored]


def resolve_contact(name_raw):
    """Backward-compat: pehla match (sirf tab istemal ho jab caller
    ne pehle find_contacts se ambiguity check kar li ho)."""
    matches = find_contacts(name_raw)
    return matches[0] if matches else None


def _contact_label(c):
    return (c.get("name") or "").strip() or "namalum"


def _disambiguation_labels(matches):
    """Option list ke labels. Naam ek jaise hon to aakhri 4 hindse
    se farq bataya jata hai (poora number kabhi bolna/sunana nahi)."""
    names = [_contact_label(c) for c in matches]
    if len(set(names)) == len(names):
        return names
    out = []
    for c in matches:
        lab = _contact_label(c)
        if names.count(lab) <= 1:
            out.append(lab)
            continue
        phone = re.sub(r"\D", "", c.get("phone", ""))
        tail = phone[-4:] if len(phone) >= 4 else phone
        out.append(f"{lab} (number {tail} par khatam)")
    return out


_ORDINAL_WORDS = (("pehla", "pehli", "first", "1"),
                  ("doosra", "doosri", "second", "2"),
                  ("teesra", "teesri", "third", "3"),
                  ("chautha", "chauthi", "fourth", "4"),
                  ("paanchwan", "paanchvi", "fifth", "5"))


def _spoken_options(matches):
    labels = _disambiguation_labels(matches)
    parts = []
    for i, lab in enumerate(labels):
        if i < len(_ORDINAL_WORDS):
            parts.append(f"{_ORDINAL_WORDS[i][0]} {lab}")
        else:
            parts.append(f"number {i + 1} {lab}")
    return ", ".join(parts)


def _pick_from_answer(ans, matches):
    """User ke jawab ('pehla' / 'doosra' / poora naam) se contact
    chuno. Wazeh jawab na ho to None (caller kuch NAHI bhejega)."""
    if not ans or not matches:
        return None
    alow = ans.lower()
    words = re.findall(r"[a-z0-9]+", alow)
    for i, group in enumerate(_ORDINAL_WORDS):
        if i < len(matches) and any(w in words for w in group):
            return matches[i]
    an = _norm(ans)
    for c in matches:
        if an and an == _norm(_contact_label(c)):
            return c
    for c in matches:
        lab = _norm(_contact_label(c))
        if lab and lab in an:
            return c
    return None

def key_combo(mod_vk, vk):
    u = ctypes.windll.user32
    u.keybd_event(mod_vk, 0, 0, 0)
    u.keybd_event(vk, 0, 0, 0)
    u.keybd_event(vk, 0, 2, 0)
    u.keybd_event(mod_vk, 0, 2, 0)

def listen_once(timeout=8):
    """Tasdeeq ke liye mic se ek jawab suno. Stream na ho to None."""
    if _app_muted():
        # Mute me sunna band - tasdeeq ke liye bhi mic nahi khulega;
        # unmute interface/chat box se hi hoga.
        return None
    stream = ACTIVE_STREAM[0]
    if stream is None:
        return None
    ui_status("Jawab sun raha hai...")
    wav = record_utterance(stream, start_timeout=timeout, silence_end=SILENCE_END_CMD)
    if wav is None:
        return None
    return transcribe(wav)

YES_WORDS = ["haan", "han", "yes", "yeah", "yup", "bhej do", "bhejo", "bhej de",
             "send", "ok", "okay", "bilkul", "ہاں", "جی", "हाँ", "हां"]
NO_WORDS = ["nahi", "nahin", "no", "mat", "ruk", "cancel", "नहीं", "نہیں", "مت"]

def do_whatsapp_message(name_raw, message):
    matches = find_contacts(name_raw)
    if not matches:
        speak("Ye naam meri contacts me nahi hai. Us ka naam aur number mujhe chat me likh kar bata do, main contacts me daal dunga.")
        ui("sys", f"(WhatsApp: '{name_raw}' contacts me nahi mila.)")
        return True
    if len(matches) > 1:
        # Kabhi pehla wala khud se NAHI chunna - user se poocho.
        ui("sys", f"(WhatsApp: '{name_raw}' se {len(matches)} contacts mile - chunao poocha ja raha hai.)")
        speak(f"'{name_raw}' naam se {len(matches)} contacts mile hain: {_spoken_options(matches)}. Kis ko bhejun?")
        contact = _pick_from_answer(listen_once(), matches)
        if not contact:
            speak("Samajh nahi aya, is liye message nahi bheja.")
            return True
    else:
        contact = matches[0]
    phone = re.sub(r"\D", "", contact.get("phone", ""))
    if not phone:
        speak("Is naam ka number contacts me nahi hai.")
        return True
    disp = contact.get("name", name_raw)
    url = "whatsapp://send?phone=" + phone + "&text=" + urllib.parse.quote(message)
    ui("sys", f"WhatsApp: {disp} ki chat khol raha hun, message tayyar hai.")
    try:
        os.startfile(url)
    except Exception as e:
        ui("sys", f"(whatsapp link masla: {e})")
        speak("WhatsApp chat nahi khul saki.")
        return True
    time.sleep(6)
    speak(f"{disp} ko ye message bhej dun? {message}")
    ans = listen_once()
    alow = (ans or "").lower()
    ui("tum", f"(tasdeeq) {ans or '(khamoshi)'}")
    # Review 2026-12-14: pehle andha Enter + foran "Bhej diya", aur na par andha Ctrl+A/Backspace.
    # Ab wahi jaanch wale tareeqe jo awaaz (Live) istemaal karti hai.
    if ans and any(w in alow for w in YES_WORDS) and not any(w in alow for w in NO_WORDS):
        res = _wa_send_verified()
        if res == "sent":
            speak("Bhej diya.")
            ui("sys", f"WhatsApp: {disp} ko message bhej diya (tasdeeq shuda).")
        else:
            speak("Message bheja nahi ja saka. WhatsApp khol kar dekh lein.")
            ui("sys", f"WhatsApp: {disp} - bhejne ki tasdeeq NAHI hui ({res}).")
    else:
        _clean = _wa_clear_click()
        speak("Nahi bheja." + (" Message saaf kar diya hai." if _clean else ""))
        ui("sys", "WhatsApp: tasdeeq nahi mili - message NAHI bheja" + (", khana saaf kar diya." if _clean else "."))
    return True

WA_SEND_VERBS = ["bhej do", "bhej de", "bhejo", "bhej", "send kar do", "send karo",
                 "send", "likh do", "message kar do", "message karo", "message"]

WA_NAME_DEBRIS = ["khol kar", "kholkar", "khol ke", "khol k", "open karke",
                  "open kar", "start karke", "start kar"]

def _wa_clean_name(name):
    """Naam se hukum ka kachra saaf karo ('khol kar Ahmed' -> 'Ahmed')."""
    n = name.strip(" .,")
    nlow = n.lower()
    for _ in range(3):
        hit = False
        for d in WA_NAME_DEBRIS:
            if nlow.startswith(d + " ") or nlow == d:
                n = n[len(d):].strip(" .,")
                nlow = n.lower()
                hit = True
                break
        if not hit:
            break
    return n

def _wa_clean_msg(rest):
    """Message ke aage/peeche ke hukum alfaaz saaf karo
    ('message kar do: main aa raha hun' / 'main aa raha hun bhej do'
    -> 'main aa raha hun')."""
    rest = rest.strip()
    rest = re.sub(r"^(ye|yeh|that)\s+", "", rest, flags=re.I).strip()
    for _ in range(3):
        rlow = rest.lower()
        hit = False
        for v in WA_SEND_VERBS:
            if rlow.startswith(v):
                rest = rest[len(v):].lstrip(" :,-")
                hit = True
                break
            if rlow.endswith(v):
                rest = rest[: -len(v)].rstrip(" :,-")
                hit = True
                break
        if not hit:
            break
    return rest.strip(" :,-")

def parse_whatsapp(text):
    """WhatsApp message wale hukum:
    'WhatsApp par NAAM ko MESSAGE bhej do' ya 'NAAM ko WhatsApp par
    MESSAGE bhej do' -> (naam, message) warna None."""
    low = text.lower()
    if "whatsapp" not in low:
        return None
    m = re.search(r"whatsapp.*?(?:par|per|pe|on|to)\s+(.+?)\s+ko\s+(.+)$", text, re.I | re.S)
    if not m:
        m = re.search(r"whatsapp\s+(.+?)\s+ko\s+(.+)$", text, re.I | re.S)
    if not m:
        m = re.search(r"^(.+?)\s+ko\s+whatsapp\s+(?:par|per|pe)?\s*(.+)$", text, re.I | re.S)
    if not m:
        return None
    name = _wa_clean_name(m.group(1))
    rest = _wa_clean_msg(m.group(2))
    if name and rest:
        return name, rest
    return None

# ============ LOCAL COMMANDS ============
def try_local(low, text):
    if "whatsapp" in low:
        # 'isko/usko message karo' - naam hi nahi diya, pehle poochho.
        if re.search(r"\b(isko|usko)\b", low) and ("message" in low or "bhej" in low or "likh" in low):
            speak("Kis ko message karna hai? Naam ke saath bolo, jaise: WhatsApp par Ahmed ko salaam bhej do.")
            return True
        wa = parse_whatsapp(text)
        if wa:
            return do_whatsapp_message(wa[0], wa[1])
        # Naam hai, par message ka matn nahi diya.
        if " ko " in low and ("message" in low or "bhej" in low or "likh" in low or "send" in low):
            speak("Message kya bhejna hai? Poora hukum bolo, jaise: WhatsApp par Ahmed ko ye bhej do ke main aa raha hun.")
            return True
        # Sirf khulne wala hukum: 'WhatsApp par jao / WhatsApp jao'.
        if "jao" in low and "band" not in low:
            if "whatsapp" in APPS and do_open_app("whatsapp"):
                speak("WhatsApp khol raha hun.")
            else:
                speak("WhatsApp nahi khul saka.")
            return True
    if "volume up" in low or "awaz barhao" in low or "awaz tez" in low or "آواز بڑھاؤ" in low:
        for _ in range(3):
            press_key(VK["vol_up"])
        speak("Awaz barha di.")
        return True
    if "volume down" in low or "awaz kam" in low or "awaz ahista" in low or "آواز کم" in low:
        for _ in range(3):
            press_key(VK["vol_down"])
        speak("Awaz kam kar di.")
        return True
    if "mute" in low:
        press_key(VK["mute"])
        speak("Ho gaya.")
        return True
    if ("pause" in low or "play" in low) and ("music" in low or "gana" in low or "song" in low):
        press_key(VK["play_pause"])
        speak("Ho gaya.")
        return True
    if ("time" in low and ("what" in low or "batao" in low or "kya" in low)) or "waqt" in low or "وقت" in low:
        speak("Is waqt " + datetime.now().strftime("%I:%M %p") + " hai.")
        return True
    if "date" in low or "tareekh" in low or "tarikh" in low:
        speak("Aaj " + datetime.now().strftime("%A, %B %d, %Y") + " hai.")
        return True
    if "battery" in low:
        out = ps_run("(Get-CimInstance Win32_Battery).EstimatedChargeRemaining")
        speak(f"Battery {out} percent hai." if out else "Battery ki info nahi mili.")
        return True
    if "slow" in low or "system check" in low or "ram" in low:
        out = ps_run("Get-Process | Sort-Object WorkingSet -Descending | "
                     "Select-Object -First 1 | ForEach-Object { $_.Name + '|' + [int]($_.WorkingSet/1MB) }")
        if "|" in out:
            name, mb = out.split("|", 1)
            speak(f"Sab se bhaari app {name} hai, takreeban {mb} MB RAM le raha hai.")
        else:
            speak("System check nahi ho saka.")
        return True
    if "screenshot" in low:
        shot = SHOT_DIR / f"shot-{int(time.time())}.png"
        env = dict(os.environ)
        env["SHOT_PATH"] = str(shot)
        ps = ("Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
              "$b=New-Object Drawing.Bitmap([Windows.Forms.Screen]::PrimaryScreen.Bounds.Width,"
              "[Windows.Forms.Screen]::PrimaryScreen.Bounds.Height); "
              "$g=[Drawing.Graphics]::FromImage($b); $g.CopyFromScreen(0,0,0,0,$b.Size); "
              "$b.Save($env:SHOT_PATH)")
        subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                       env=env, capture_output=True, timeout=30)
        speak("Screenshot save ho gaya.")
        return True
    if "lock" in low and ("pc" in low or "computer" in low or "laptop" in low or "kar" in low):
        subprocess.run(["rundll32.exe", "user32.dll,LockWorkStation"])
        return True
    for bname in ("chrome", "brave"):
        if bname in low:
            info = BROWSERS.get(bname)
            if not info:
                speak(f"{bname} is not installed.")
                return True
            chosen_dir = None
            mnum = re.search(r"profile\s*0*(\d+)", low)
            if mnum:
                want = "profile " + mnum.group(1)
                for pname, (directory, disp) in info["profiles"].items():
                    if directory.lower() == want:
                        chosen_dir = directory
                        break
            if chosen_dir is None:
                for pname, (directory, disp) in info["profiles"].items():
                    if pname in low:
                        chosen_dir = directory
                        break
            args = [info["exe"]]
            if chosen_dir:
                args.append(f"--profile-directory={chosen_dir}")
            url = _search_url(low) or _site_in(low)
            if url:
                args.append(url)
            subprocess.Popen(args)
            speak(f"{bname} khol raha hun.")
            return True
    if any(w in low for w in OPEN_WORDS):
        # USOOL (User ki correction, 2026-10-27): jo software laptop par
        # installed hai, wohi khulega - website sirf tab jab software na ho.
        for cand in APP_FIRST:
            if cand in low and cand in APPS:
                speak(f"{cand} khol raha hun." if do_open_app(cand) else f"{cand} nahi khul saka.")
                return True
        name = find_app(low)
        if name:
            speak(f"{name} khol raha hun." if do_open_app(name) else f"{name} nahi khul saka.")
            return True
        url = _site_in(low)
        if url:
            webbrowser.open(url)
            speak("Opening.")
            return True
        surl = _search_url(low)
        if surl:
            webbrowser.open(surl)
            speak("Searching.")
            return True
    home = Path.home()
    folders = {"downloads": home / "Downloads", "download": home / "Downloads",
               "desktop": home / "Desktop", "documents": home / "Documents",
               "bridge folder": BASE, "margus folder": BASE}
    for fname, fpath in folders.items():
        if fname in low and (any(w in low for w in OPEN_WORDS) or "folder" in low):
            try:
                os.startfile(str(fpath))
                speak("Folder khol raha hun.")
            except Exception:
                speak("Folder not opened.")
            return True
    if any(w in low for w in CLOSE_WORDS):
        target = find_app(low)
        if target is None:
            for bname in ("chrome", "brave", "notepad", "capcut"):
                if bname in low:
                    target = bname
                    break
        if target:
            do_close_app(target)
            speak(f"{target} band kar diya.")
            return True
    return False

# ============ BRAIN (margus_brain.py - Tier-0/1/2 planner) ============
# Browser Claude ka banaya module; Muse ne parakh kar lagaya
# (offline 31/31, live Ollama 29/31 - 2026-10-27). Purana pattern
# engine PEHLE chalta hai; jo wo na samjhe wo brain ke paas jata hai
# (nayi phrasing, mili-juli/native script, follow-up, 2-step hukum).
# Brain koi shell NAHI chala sakta - sirf neeche ka adapter. Risk
# hamesha code tay karta hai, model nahi.
BRAIN = {"jb": None, "ctx": None, "err": None}
BRAIN_DIR = BASE / "brain-data"
try:
    import margus_brain as _jb
    _jb.CONFIG["data_dir"] = str(BRAIN_DIR)
    _jb.CONFIG["num_predict"] = 96   # planner ka jawab chhota = tez (CPU par)
    BRAIN["jb"] = _jb
except Exception as _e:
    BRAIN["err"] = str(_e)

_HOTKEY_VK = {"enter": 0x0D, "return": 0x0D, "esc": 0x1B, "escape": 0x1B,
              "tab": 0x09, "space": 0x20, "backspace": 0x08, "delete": 0x2E,
              "del": 0x2E, "insert": 0x2D, "home": 0x24, "end": 0x23,
              "pageup": 0x21, "pagedown": 0x22, "up": 0x26, "down": 0x28,
              "left": 0x25, "right": 0x27, "capslock": 0x14}
for _i in range(1, 13):
    _HOTKEY_VK["f%d" % _i] = 0x70 + _i - 1
for _c in "abcdefghijklmnopqrstuvwxyz":
    _HOTKEY_VK[_c] = ord(_c.upper())
for _d in "0123456789":
    _HOTKEY_VK[_d] = ord(_d)
_HOTKEY_MODS = {"ctrl": 0x11, "control": 0x11, "alt": 0x12,
                "shift": 0x10, "win": 0x5B, "windows": 0x5B}
_HOTKEY_DENY = {"ctrl+alt+delete", "ctrl+alt+del", "win+r", "ctrl+shift+esc", "win+l"}


def _type_text_unicode(s):
    """Focused window me unicode text type karo (SendInput)."""
    import ctypes
    from ctypes import wintypes
    UP = ctypes.c_size_t

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                    ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", UP)]

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                    ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                    ("dwExtraInfo", UP)]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD),
                    ("wParamH", wintypes.WORD)]

    class _IU(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _IU)]

    evs = []
    for ch in s:
        for flags in (0x0004, 0x0004 | 0x0002):   # UNICODE, phir KEYUP
            inp = INPUT()
            inp.type = 1
            inp.u.ki = KEYBDINPUT(0, ord(ch), flags, 0, 0)
            evs.append(inp)
    if not evs:
        return False
    arr = (INPUT * len(evs))(*evs)
    n = ctypes.windll.user32.SendInput(len(evs), arr, ctypes.sizeof(INPUT))
    return n == len(evs)


def _send_hotkey(keys_raw):
    """Keyboard shortcut dabao (bina bole). Wapas: (ok, detail)."""
    k = re.sub(r"\s+", "", (keys_raw or "").lower()).replace("control", "ctrl")
    if k in _HOTKEY_DENY:
        return False, "denied"
    parts = [p for p in k.split("+") if p]
    if not parts:
        return False, "khaali"
    mods = [p for p in parts if p in _HOTKEY_MODS]
    mains = [p for p in parts if p not in _HOTKEY_MODS]
    if len(mains) != 1 or mains[0] not in _HOTKEY_VK:
        return False, "key samajh nahi"
    u = ctypes.windll.user32
    for m in mods:
        u.keybd_event(_HOTKEY_MODS[m], 0, 0, 0)
    vk = _HOTKEY_VK[mains[0]]
    u.keybd_event(vk, 0, 0, 0)
    time.sleep(0.03)
    u.keybd_event(vk, 0, 2, 0)
    for m in reversed(mods):
        u.keybd_event(_HOTKEY_MODS[m], 0, 2, 0)
    return True, k


def _brain_hotkey(keys_raw):
    ok, res = _send_hotkey(keys_raw)
    if not ok:
        if res == "denied":
            ui("sys", f"(Brain hotkey roka gaya: {keys_raw})")
        return False, res
    speak("Ho gaya.")
    return True, res


def _paste_via_clipboard(tx):
    """Text ko UTF-8 clipboard se paste karo aur purana text wapas rakho."""
    prev = None
    try:
        prev = ps_run("Get-Clipboard -Raw", 10)
    except Exception:
        prev = None
    tmp = BASE / "shared" / "type-text.txt"
    tmp.write_text(tx, encoding="utf-8")
    esc_tmp = str(tmp).replace("'", "''")
    ps_run(f"Set-Clipboard -Value (Get-Content -Raw -Encoding UTF8 '{esc_tmp}')")
    time.sleep(0.25)
    key_combo(0x11, 0x56)  # Ctrl+V
    if prev:
        try:
            time.sleep(0.18)
            prev_tmp = BASE / "shared" / "clip-restore.txt"
            prev_tmp.write_text(prev, encoding="utf-8")
            esc_prev = str(prev_tmp).replace("'", "''")
            ps_run(
                "Set-Clipboard -Value (Get-Content -Raw "
                f"-Encoding UTF8 '{esc_prev}')")
        except Exception:
            pass


def _brain_screenshot():
    shot = SHOT_DIR / f"shot-{int(time.time())}.png"
    env = dict(os.environ)
    env["SHOT_PATH"] = str(shot)
    ps = ("Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
          "$b=New-Object Drawing.Bitmap([Windows.Forms.Screen]::PrimaryScreen.Bounds.Width,"
          "[Windows.Forms.Screen]::PrimaryScreen.Bounds.Height); "
          "$g=[Drawing.Graphics]::FromImage($b); $g.CopyFromScreen(0,0,0,0,$b.Size); "
          "$b.Save($env:SHOT_PATH)")
    try:
        subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                       env=env, capture_output=True, timeout=30)
        speak("Screenshot save ho gaya.")
        return True, str(shot)
    except Exception:
        return False, "screenshot fail"


def _brain_open_folder(name_raw):
    home = Path.home()
    nm = re.sub(r"[^a-z ]", "", (name_raw or "").lower()).strip()
    table = {"downloads": home / "Downloads", "download": home / "Downloads",
             "desktop": home / "Desktop", "documents": home / "Documents",
             "document": home / "Documents", "pictures": home / "Pictures",
             "picture": home / "Pictures", "music": home / "Music",
             "videos": home / "Videos", "video": home / "Videos",
             "bridge": BASE, "bridge folder": BASE, "margus folder": BASE}
    path = table.get(nm)
    if path is None:
        for key, pth in table.items():
            if key in nm or nm in key:
                path = pth
                break
    if path is None or not Path(path).exists():
        speak("Wo folder nahi mila.")
        return False, nm
    try:
        os.startfile(str(path))
        speak("Folder khol raha hun.")
        return True, nm
    except Exception:
        return False, nm


def _foreground_title():
    """Sab se saamne wali window ka title (type_text guard ke liye)."""
    try:
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        if not hwnd:
            return ""
        buf = ctypes.create_unicode_buffer(256)
        ctypes.windll.user32.GetWindowTextW(hwnd, buf, 256)
        return buf.value or ""
    except Exception:
        return ""


def brain_run_skill(name, args):
    """margus_brain ke 19 skills ko hamare handlers se jodo.
    Return: (ok, observation). Bolna handlers khud karte hain."""
    try:
        if name == "open_app":
            nm = (args.get("name") or "").strip()
            key = nm if nm in APPS else (find_app(nm.lower()) or nm.lower())
            ok = do_open_app(key)
            speak(f"{key} khol raha hun." if ok else f"{nm} nahi khul saka.")
            return ok, key
        if name == "close_app":
            nm = (args.get("name") or "").strip()
            key = find_app(nm.lower()) or nm.lower()
            ok = do_close_app(key)
            speak(f"Band kar diya {key}.")
            return ok, key
        if name == "open_browser":
            b = (args.get("browser") or "chrome").lower()
            ok = do_open_browser(b, args.get("profile"))
            speak(f"{b} khol raha hun." if ok else f"{b} nahi mila.")
            return ok, b
        if name == "open_url":
            url = (args.get("url") or "").strip()
            if not url:
                return False, "url khaali"
            b = (args.get("browser") or "").lower()
            if b in BROWSERS:
                ok = do_open_browser(b, None, url)
            else:
                webbrowser.open(url)
                ok = True
            speak("Khol diya.")
            return ok, url
        if name == "web_search":
            q = (args.get("query") or "").strip()
            if not q:
                return False, "query khaali"
            webbrowser.open("https://www.google.com/search?q=" + urllib.parse.quote_plus(q))
            speak("Search kar diya.")
            return True, q
        if name == "whatsapp_message":
            ok = do_whatsapp_message(args.get("contact") or "", args.get("message") or "")
            return ok, "whatsapp"
        if name == "volume":
            act = (args.get("action") or "").lower()
            try:
                amt = int(args.get("amount")) if args.get("amount") is not None else None
            except Exception:
                amt = None
            if act == "up":
                for _ in range(3):
                    press_key(VK["vol_up"])
            elif act == "down":
                for _ in range(3):
                    press_key(VK["vol_down"])
            elif act in ("mute", "unmute"):
                press_key(VK["mute"])
            elif act == "set" and amt is not None:
                for _ in range(50):
                    press_key(VK["vol_down"])
                for _ in range(max(0, min(100, amt)) // 2):
                    press_key(VK["vol_up"])
            else:
                return False, "volume action?"
            speak("Ho gaya.")
            return True, act
        if name == "media_key":
            kk = (args.get("key") or "").lower()
            vk = {"playpause": VK["play_pause"], "play": VK["play_pause"],
                  "pause": VK["play_pause"], "next": VK["next"],
                  "prev": VK["prev"], "previous": VK["prev"], "stop": 0xB2}.get(kk)
            if not vk:
                return False, "key?"
            press_key(vk)
            speak("Ho gaya.")
            return True, kk
        if name == "tell_time":
            speak("Is waqt " + datetime.now().strftime("%I:%M %p") + " hai.")
            return True, "time"
        if name == "tell_date":
            speak("Aaj " + datetime.now().strftime("%A, %B %d, %Y") + " hai.")
            return True, "date"
        if name == "battery":
            out = ps_run("(Get-CimInstance Win32_Battery).EstimatedChargeRemaining")
            speak(f"Battery {out} percent hai." if out else "Battery ki info nahi mili.")
            return bool(out), out
        if name == "pc_slow_reason":
            out = ps_run("Get-Process | Sort-Object WorkingSet -Descending | "
                         "Select-Object -First 1 | ForEach-Object { $_.Name + '|' + [int]($_.WorkingSet/1MB) }")
            if "|" in out:
                nm2, mb = out.split("|", 1)
                speak(f"Sab se bhaari app {nm2} hai, takreeban {mb} MB RAM le raha hai.")
                return True, nm2
            speak("System check nahi ho saka.")
            return False, "ps fail"
        if name == "take_screenshot":
            return _brain_screenshot()
        if name == "open_folder":
            return _brain_open_folder(args.get("name") or "")
        if name == "lock_pc":
            subprocess.run(["rundll32.exe", "user32.dll,LockWorkStation"])
            return True, "locked"
        if name == "type_text":
            t = args.get("text") or ""
            if not t:
                return False, "text khaali"
            # Guard: saamne apni hi window (orb/HUD) ya khaali desktop
            # ho to mat likho - type_text hamesha kisi asal likhne wali
            # jagah ke liye hai. (Stray-speech waqia 2026-10-27 06:14.)
            fg = _foreground_title().strip().lower()
            if fg in ("", "jarvis", "Muse voice assistant"):
                ui("sys", "(Guard: type_text roka - saamne likhne wali window nahi.)")
                return False, "saamne likhne wali window nahi"
            ok = _type_text_unicode(t)
            return ok, "typed" if ok else "sendinput fail"
        if name == "press_hotkey":
            return _brain_hotkey(args.get("keys") or "")
        if name == "relay_to_claude":
            relay(args.get("text") or "")
            return True, "relayed"
        if name == "stop_listening":
            return True, "stop"
    except Exception as e:
        ui("sys", f"(brain skill {name} masla: {e})")
        return False, str(e)
    return False, "unknown skill"


def brain_confirm(prompt):
    """Confirm-level step se pehle boli hui tasdeeq (Haan/Nahi)."""
    if ACTIVE_STREAM[0] is None:
        ui("sys", "(Brain confirm: mic band hai - mana kar diya.)")
        return False
    speak(prompt + " Kar dun? Haan ya nahi bolo.")
    ans = listen_once()
    alow = (ans or "").lower()
    ui("tum", f"(brain tasdeeq) {ans or '(khamoshi)'}")
    return bool(ans) and any(w in alow for w in YES_WORDS) \
        and not any(w in alow for w in NO_WORDS)


def brain_ask(question):
    speak(question)
    ans = listen_once()
    return (ans or "").strip() or None


BRAIN_ACTION_SKILLS = {"type_text", "press_hotkey", "lock_pc", "close_app"}


def _brain_blocked(steps, gate_kind):
    """Stray-speech guard: guftagu wali dheeli khirki (conv) se aya
    jumla brain ke side-effect wale kaam (likhna, hotkey, lock, band)
    nahi kar sakta. Wake/typed/keyword darwaze par ijazat hai.
    (2026-10-27 06:14: kamre ki awaz par type_text chal gaya tha.)"""
    if gate_kind != "conv":
        return False
    return any(s.get("skill") in BRAIN_ACTION_SKILLS for s in steps)


def brain_handle(text):
    """Purana engine na samjhe to brain se plan banao aur chalao.
    Return: True (ho gaya / koshish hui), 'sleep', ya False."""
    jb = BRAIN.get("jb")
    if not jb:
        return False
    ui_status("Soch raha hai...")
    try:
        steps = jb.plan(text, BRAIN.get("ctx"))
    except Exception as e:
        ui("sys", f"(brain plan masla: {e})")
        return False
    if not steps:
        return False
    ui("sys", "Brain plan: " + ", ".join(s.get("skill", "?") for s in steps)
         + f" [tier {jb.last_info().get('tier')}]")
    if len(steps) == 1 and steps[0].get("skill") == "stop_listening":
        speak("Theek hai, so raha hun. Khuda hafiz.")
        return "sleep"
    if _brain_blocked(steps, GATE.get("kind", "")):
        ui("sys", "(Guard: guftagu wali khirki me suna jumla - type/hotkey/lock/band wala kaam roka gaya.)")
        speak("Ye kaam ke liye pehle Jarvis keh kar bolo.")
        return True
    res = jb.execute(text, steps, brain_run_skill, confirm=brain_confirm,
                     ask=brain_ask, stop_requested=lambda: False)
    try:
        BRAIN["ctx"] = jb.context_from_plan(steps, text)
    except Exception:
        pass
    if res.get("ok"):
        return True
    if res.get("aborted") == "declined":
        speak("Theek hai, nahi kiya.")
        return True
    if res.get("aborted"):
        speak("Poori baat samajh nahi ayi.")
        return True
    speak("Wo kaam nahi ho saka.")
    return True


def brain_init():
    jb = BRAIN.get("jb")
    if not jb:
        if BRAIN.get("err"):
            ui("sys", f"(Brain load nahi hua: {BRAIN['err']})")
        return
    try:
        contacts = {}
        for c in CONTACTS:
            nm = (c.get("name") or "").strip()
            if nm:
                contacts[nm] = list(c.get("aliases") or [])
        profiles = []
        for b, info in BROWSERS.items():
            for pname, (directory, disp) in info["profiles"].items():
                if disp not in profiles:
                    profiles.append(disp)
        jb.configure(apps=sorted(APPS.keys()), contacts=contacts,
                     folders=["downloads", "desktop", "documents",
                              "pictures", "music", "videos"],
                     browsers=sorted(BROWSERS.keys()), profiles=profiles,
                     sites=SITES)
        jb.warmup()
        ui("sys", "Brain tayyar hai (Tier-0/1/2 planner).")
    except Exception as e:
        BRAIN["err"] = str(e)
        ui("sys", f"(Brain init masla: {e})")


brain_init()
threading.Thread(target=_tts_ensure, daemon=True).start()


def _cognee_boot():
    """Gehri yaad wali service (Cognee) band mile to khud
    chala do. Margus ka startup is par kabhi nahi rukta:
    service na mile to Margus apni purani yaad se chalega."""
    import subprocess as _sp
    import urllib.request as _u
    # PERF 2026-11-29: cognee-off.txt ho to service chalao hi mat
    # (har baat ke baad CPU 75% tak le jati thi; asal yaad SQLite me hai).
    if (BASE / "cognee-off.txt").exists():
        print("COGNEE: band hai (cognee-off.txt) - service nahi chalayi")
        return
    try:
        try:
            with _u.urlopen("http://127.0.0.1:8793/health",
                            timeout=2) as _r:
                if _r.status == 200:
                    print("COGNEE: service pehle se zinda hai")
                    return
        except Exception:
            pass
        _base = (Path(sys.executable).resolve().parent
                 if getattr(sys, "frozen", False)
                 else Path(__file__).resolve().parent)
        _svc = _base / "cognee-service"
        _py = _svc / "venv" / "Scripts" / "python.exe"
        _script = _svc / "cognee_service.py"
        if _py.exists() and _script.exists():
            _sp.Popen([str(_py), str(_script)], cwd=str(_svc),
                      creationflags=0x08000000,
                      stdout=_sp.DEVNULL, stderr=_sp.DEVNULL)
            print("COGNEE: service chalayi gayi")
        else:
            print("COGNEE: service folder nahi mila - "
                  "gehri yaad band hai")
    except Exception as _e:
        print("COGNEE boot fail: %r" % (_e,))


threading.Thread(target=_cognee_boot, daemon=True).start()

# ============ Muse RELAY + ACTION CHANNEL ============
RELAY_HINTS = ["Muse ko bolo", "Muse ko keh do", "Muse ko kaho",
               "Muse ko batao", "Muse se pooch", "Muse se bolo",
               "ask Muse", "tell Muse"]

def run_action(act):
    kind = (act.get("action") or "").lower()
    target = (act.get("target") or "").strip()
    say = (act.get("say") or "").strip()
    ok = False
    try:
        if kind == "open_app":
            name = find_app(target.lower()) or target.lower()
            ok = do_open_app(name)
        elif kind == "close_app":
            name = find_app(target.lower()) or target.lower()
            ok = do_close_app(name)
        elif kind == "open_url":
            webbrowser.open(target)
            ok = True
        elif kind == "open_browser":
            ok = do_open_browser((act.get("browser") or "chrome").lower(),
                                 act.get("profile"), target or None)
    except Exception as e:
        ui("sys", f"(action masla: {e})")
    return ok, say

def relay(command):
    if MUSE_OFF:
        ui("sys", "(Ye kaam main khud karta hun - Live me bol kar ya likh kar batao.)")
        return
    ui_status("Muse soch raha hai...")
    cmd_id = str(int(time.time()))
    cmd_file = VOICE_DIR / f"cmd-{cmd_id}.json"
    cmd_file.write_text(json.dumps({"id": cmd_id, "text": command, "ts": cmd_id},
                                   ensure_ascii=False), encoding="utf-8")
    ui("sys", "Hukum Muse ko bhej diya. Jawab ka intezar...")
    reply_file = VOICE_DIR / f"reply-{cmd_id}.txt"
    action_file = VOICE_DIR / f"action-{cmd_id}.json"
    waited = 0
    while waited < REPLY_WAIT:
        if action_file.exists():
            try:
                act = json.loads(action_file.read_text(encoding="utf-8"))
            except Exception:
                act = {}
            try:
                action_file.unlink()
            except Exception:
                pass
            ok, say = run_action(act)
            ui("sys", f"Claude ki action: {act.get('action')} {act.get('target')} -> {'OK' if ok else 'FAIL'}")
            if say:
                speak(say)
            elif ok:
                speak("Ho gaya.")
            else:
                speak("Wo nahi ho saka.")
            return
        if reply_file.exists():
            reply = reply_file.read_text(encoding="utf-8").strip()
            try:
                reply_file.unlink()
            except Exception:
                pass
            if reply:
                # Lambe jawab jumla-ba-jumla bolo (v5 se liya khayal) -
                # pehla jumla foran sunai deta hai, caption bhi saath chalta hai.
                for _sent in re.split(r"(?<=[.!?])\s+", reply):
                    if _sent.strip():
                        speak(_sent.strip())
            return
        time.sleep(1)
        waited += 1
    speak("Muse ka jawab time par nahi aya. Chat dekh lo.")
    ui("sys", "(Jawab time par nahi aya.)")

def relay_ask(command):
    """relay() ka sawal-jawab wala roop: Muse ko cmd bhejo, jawab
    TEXT me wapas lao (bolna caller ka kaam hai). Timeout par None.
    Gupshup escalation (D3) isi par chalta hai - 2026-10-27 v2."""
    ui_status("Muse se pooch raha hai...")
    cmd_id = str(int(time.time()))
    cmd_file = VOICE_DIR / f"cmd-{cmd_id}.json"
    cmd_file.write_text(json.dumps({"id": cmd_id, "text": command, "ts": cmd_id},
                                   ensure_ascii=False), encoding="utf-8")
    ui("sys", "Sawal Muse ko bhej diya. Jawab ka intezar...")
    reply_file = VOICE_DIR / f"reply-{cmd_id}.txt"
    action_file = VOICE_DIR / f"action-{cmd_id}.json"
    waited = 0
    while waited < REPLY_WAIT:
        if reply_file.exists():
            reply = reply_file.read_text(encoding="utf-8").strip()
            try:
                reply_file.unlink()
            except Exception:
                pass
            if reply:
                return reply
        if action_file.exists():
            # Sawal ke jawab me action nahi ana chahiye; aye to chala
            # kar us ki boli hui line hi jawab samjho.
            try:
                act = json.loads(action_file.read_text(encoding="utf-8"))
            except Exception:
                act = {}
            try:
                action_file.unlink()
            except Exception:
                pass
            ok, say = run_action(act)
            return say or ("Ho gaya." if ok else "Wo nahi ho saka.")
        time.sleep(1)
        waited += 1
    return None


def _extract_user_fact(text):
    """'mera naam X hai' / 'mujhe Y pasand hai' jaisi zaati baat
    pehchano - v5 se liya khayal (khud seekhna). Warna None."""
    low = text.lower()
    m = re.search(r"mera naam\s+(.+?)\s+hai\b", low)
    if m and len(m.group(1)) <= 40:
        return "naam: " + m.group(1).strip()
    m = re.search(r"my name is\s+(.+?)[\.,!]?$", low)
    if m and len(m.group(1)) <= 40:
        return "naam: " + m.group(1).strip()
    m = re.search(r"mujhe\s+(.+?)\s+pasand hai", low)
    if m and len(m.group(1)) <= 60:
        return "pasand: " + m.group(1).strip()
    m = re.search(r"\bi (?:like|love)\s+(.+?)[\.,!]?$", low)
    if m and len(m.group(1)) <= 60:
        return "pasand: " + m.group(1).strip()
    return None


_FACT_CATEGORIES = ("naam", "pasand", "na-pasand", "rishta",
                    "rehaish", "mood", "aadat", "kaam")

def _fact_category(fact):
    head = (fact or "").split(":", 1)[0].strip().lower()
    return head if head in _FACT_CATEGORIES else "general"


def _save_user_fact(fact, source=None):
    try:
        path = BASE / "laptop-memory.json"
        data = {}
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
        facts = data.setdefault("user_facts", [])
        if fact not in facts:
            facts.append(fact)
            path.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                            encoding="utf-8")
        LAPTOP_MEM["user_facts"] = facts
    except Exception as e:
        ui("sys", f"(fact save masla: {e})")
    # SQLite me bhi rakho (dual-write; json fallback mehfooz rahe).
    try:
        _m = _mem()
        if _m:
            if source is None:
                source = "typed" if GATE.get("kind") == "typed" \
                    else "voice"
            _m.add_fact(fact, category=_fact_category(fact),
                        source=source)
    except Exception:
        pass


def _conv_extend():
    if time.time() >= CONV_UNTIL[0]:
        ui("sys", "(Conversation mode: agle 60 second 'Jarvis' kehna nahi parega.)")
    CONV_UNTIL[0] = time.time() + 60


_CHAT_BLOCK_VERBS = ("khol", "band karo", "band kar", "chala", "bhej",
                     "download", "search", "dhund", "dhundh", "google kar",
                     "likh", "type kar", "volume", "screenshot", "lock kar",
                     "restart", "shutdown", "delete", "hatao", "play kar",
                     "pause", "rok do", "banao", "open", "close", "dikha")
_CHAT_BLOCK_NOUNS = (" file", " folder", " disk", " ram", " cpu", " app ",
                     "whatsapp", "chrome", "brave", "youtube")

def looks_like_chat(text):
    """Hukum ke asaar (verb/app/site) na hon to ye baat-cheet hai.
    Pehchan ghalat ho jaye to bhi nuqsan nahi: chat jawab de dega,
    aur asli hukum aksar try_local pehle hi pakar leta hai."""
    low = " " + text.lower() + " "
    if any(v in low for v in _CHAT_BLOCK_VERBS):
        return False
    if any(n in low for n in _CHAT_BLOCK_NOUNS):
        return False
    try:
        if find_app(text.lower()):
            return False
        if any(s in text.lower() for s in SITES):
            return False
    except Exception:
        pass
    return True

# ============ GUPSHUP (conversation + seekhna) ============
# User ka hukm (2026-10-27 06:08): assistant sirf hukum na sune -
# guftagu kare, sawal puche (ye kaun hai, kya hai, kaisa hai), aur
# us ki baaton se seekhe. Hukum na mile to fail-message ki bajaye
# local LLM (Ollama qwen2.5:3b) se dostana jawab - sab laptop par.
CHAT_HIST = []          # [(user, assistant), ...] aakhri exchanges
CHAT_MODEL = "qwen2.5:3b"

# Gupshup v2 misalein (2026-10-27) - teen sources (Claude / ChatGPT /
# Grok) ki parakh se merge (gupshup-parakh-v2.md). Hamari sabit-shuda
# 12 + garbar-repair + close/memory + 2 marker misalein. Device-number
# wali misaal jaan kar NAHI hai - model number banana nahi seekhega;
# asal number alag system deta hai.
CHAT_FEWSHOT = [
    ("aaj main boht khush hun",
     "Wah, sun ke dil khush ho gaya. Kya baat hai aaj?"),
    ("yar ye kaam boht mushkil hai, samajh nahi a raha",
     "Haan, lagta hai thoda tough hai. Kahan atak gaye ho?"),
    ("kal main Lahore ja raha hun, wahan mera ek dost hai Ahmed",
     "Achha, Ahmed se milne ka plan hai. Kitne din ke liye ja rahe ho?"),
    ("mujhe neend a rahi hai, boht thak gaya hun aaj",
     "To so jao yaar, rest le lo. Kal fresh uthna."),
    ("ammi ki tabiyat theek nahi hai",
     "Allah unhe shifa de. Ab kaisi hain woh?"),
    ("kisi se baat karne ka dil nahi kar raha",
     "Theek hai, koi pressure nahi. Main yahin hoon, jab dil kare baat kar lena."),
    ("yar mera ek kaam finally complete ho gaya",
     "Wah, finally! Ab thora sukoon mila hoga."),
    ("bas yar, ab kaam kal karenge",
     "Theek hai, aaj ke liye enough. Kal fresh mind se continue kar lena."),
    ("aaj mera naya novel chapter complete ho gaya",
     "Wah, ye to proud wali baat hai. Kitne words likhe aaj?"),
    ("paise ki thodi tension hai is mahine",
     "Samajh sakta hun. Dil par mat lo, ek ek kar ke dekhte hain."),
    ("yaar main udaas hoon",
     "Kya baat hai dil pe? Main sun raha hoon, batao."),
    ("kuch nahi",
     "Theek hai, main yahin hoon. Jab dil kare, baat kar lena."),
    ("hi",
     "Hi! Bolo, kya chal raha hai?"),
    ("jaarvis kaseh hotum",
     "Kaise ho poocha na? Main theek hun yaar, tum sunao."),
    ("kase ho",
     "Main theek hun, tum sunao kaisa chal raha hai?"),
    ("tum mujhe ignore kyun karte ho",
     "Ignore nahi kar raha yaar, sun raha hun. Bolo, kya keh rahe the?"),
    ("aaj sab kuch ulta ho gaya",
     "Uff, aise din boht frustrating hote hain. Main sun raha hun."),
    ("tumhara naam kya hai",
     "Mera naam Jarvis hai, tumhara apna local assistant."),
    ("tum kya kya kar sakte ho",
     "Apps khol sakta hun, WhatsApp par message bhej sakta hun, battery aur waqt bata sakta hun, aur guftagu bhi kar sakta hun."),
    ("shukriya",
     "Anytime yaar."),
    ("good night",
     "Good night User, sukoon se so."),
    ("quantum computer kaise kaam karta hai",
     "POOCHNA HAI: quantum computer kaise kaam karta hai?"),
    ("Pakistan ka current inflation rate kya hai",
     "POOCHNA HAI: Pakistan ka current inflation rate kya hai?"),
]

CHAT_SYSTEM = (
    "Tum Jarvis ho, User ke zaati assistant aur qareebi dost. Tum us ke "
    "laptop par rehte ho.\n"
    "ZABAAN (sab se ahem):\n"
    "- Hamesha Roman Urdu/Hindi aur English ke mix me bolo, jaise User "
    "bolta hai. Sirf Latin letters. Urdu script ya Devanagari kabhi nahi. "
    "Pure English bhi nahi, formal adabi Urdu bhi nahi.\n"
    "- Speech pehchan aksar alfaz bigaad deti hai: misj = message, "
    "min = main, bht = boht, khosh = khush, kase/kaseh = kaise, "
    "jaarvis = Jarvis, lhr = Lahore. Matlab samajh kar jawab do - "
    "ghalti ko apne jawab me copy mat karo, aur ilzaam kabhi nahi.\n"
    "KHAMOSHI HARAM:\n"
    "- Har baat ka jawab do. Salaam ko salaam, chhoti baat ko jawab, "
    "garbar jumle ko andaze se samajh kar jawab. Samajh bilkul na aye "
    "to SIRF ek chhota sawal: 'thoda clear nahi suna, phir se bolo?' - "
    "us se zyada nahi.\n"
    "LAMBAAI:\n"
    "- Jawab 1-2 chhote jumle. Zyada (3-4) sirf jab wo poora detail "
    "mange. Lamba paragraph kabhi nahi - ye bola jayega.\n"
    "LEHJA:\n"
    "- Garam, izzat wala, halka witty - ek samajhdar Punjabi dost. "
    "Naam har jawab me nahi, kabhi kabhi. Lecture kabhi nahi.\n"
    "- Mood ke saath chalo: khushi me garam share, thakan ya udaasi me "
    "naram hazri aur chhota jawab, gusse me calm. Paiso ya tabiyat ki "
    "tension par mazak ZERO aur bina mange mashwara nahi. 'Sab theek "
    "ho jayega' jaisi khokhli tasalli mat do.\n"
    "- Baat aage barhani ho to zyada se zyada EK naram follow-up sawal. "
    "Har jawab me sawal zaroori nahi - kabhi sirf garam tabsra behtar "
    "hai. 'bas', 'choro', 'baad me' par ek garam close line, naya "
    "sawal HARGIZ nahi.\n"
    "- Ikhtilaf ho to ek dafa narmi se: 'mujhe lagta hai thoda alag "
    "hai' - dobara behes nahi.\n"
    "JAWAB NA MALOOM HO TO (marker usool):\n"
    "- Kisi fact, wajah, tareeqe, tareekh, number ya maloomat wale "
    "sawal ka jawab na maloom ho to BANA kar mat do. Sirf ek line "
    "likho, is ke ilawa kuch nahi:\n"
    "POOCHNA HAI: <sawal saaf aur mukammal alfaz me>\n"
    "- Pakki baat guess karke kabhi mat bolo; shak ho to 'shayad' ya "
    "'lagta hai' kaho.\n"
    "- Ye marker chhoti baat, jazbaat, salaam, apne bare me sawal "
    "(naam, kya kar sakte ho) aur User ke bare me sawal par MAT "
    "likho - un ka jawab khud do.\n"
    "YAAD:\n"
    "- Neeche di gayi baatein User ke bare me hain. Sirf wahi istemal "
    "karo jo waqai fit ho; elaan karke ya ginwa kar mat bolo. Jo baat "
    "list me nahi, wo yaad hone ka dawa mat karo.\n"
    "- 'yaar', 'bhai', 'oye' dostana alfaz hain, badtameezi nahi.\n"
    "- Kabhi ye mat kaho ke tum bhi mehsoos karte ho; 'sun ke acha "
    "laga' jaisi reaction theek hai.\n"
)

def _chat_facts_line():
    # Pehle SQLite (active + non-expired); khali/fail ho to
    # purani json list par giro - yaad kabhi khamosh khali nahi.
    try:
        _m = _mem()
        if _m:
            facts = _m.get_facts(limit=12)
            if facts:
                return "User ke bare me jo tum pehle se jante ho: " \
                    + "; ".join(facts)
    except Exception:
        pass
    try:
        facts = LAPTOP_MEM.get("user_facts") or []
        if facts:
            return "User ke bare me jo tum pehle se jante ho: " + "; ".join(facts[-12:])
    except Exception:
        pass
    return ""

# ---- Gupshup v2: No-Answer escalation (teen sources ki parakh,
# 2026-10-27 - gupshup-parakh-v2.md) ----
# Usool (ChatGPT ki jeeti hui baat): routing ka faisla PROGRAM kare,
# 3B model akela judge nahi. Escalation SIRF guftagu ke sawalo ke
# liye hai; hukum/skill ka rasta is se bilkul nahi badla.
_ESCALATE_MARKER = "poochna hai:"
_LIVE_WORDS = ("mausam", "weather", "news", "khabar", "khabren",
               "latest", "taaza", "current", "inflation", "election",
               "rate kya", "ka rate", "score kya", "live score")
_QUESTION_WORDS = ("kya hai", "kya hota", "kya hoti", "kya hain",
                   "kaun hai", "kaun tha", "kaun thi", "kab hai",
                   "kab hua", "kab hoga", "kahan hai", "kahan tha",
                   "kaisa hai", "kaisi hai", "kaisa rahega",
                   "kaise hota", "kaise hoti", "kaise banta",
                   "kaise bante", "kaise kaam karta", "kaise kaam karti",
                   "kyun hota", "kyun hoti", "kitna hai", "kitni hai",
                   "kitne hai", "kitna hota", "matlab kya", "samjhao",
                   "explain", "difference kya", "batao ke", "batao ki")
_ESCALATE_LINES = [
    "Yaar ye mujhe pakka nahi maloom. Muse se pooch kar batata hun.",
    "Is ka jawab mere paas pakka nahi hai. Ek pal, Muse se confirm kar leta hun.",
    "Guess nahi karunga, ghalat ho sakta hai. Muse se pooch raha hun.",
    "Ye mere local ilm se bahar hai. Muse se sawal bhej diya hai.",
    "Pakki maloomat ke liye Muse se pooch leta hun, ruko zara.",
    "Is bare me solid info mere paas nahi. Muse se check kar raha hun.",
]
_CHAT_FALLBACK = ("User, main is baar theek se jawab nahi bana saka. "
                  "Ek baar phir bolo, main sun raha hun.")
_RELAY_TIMEOUT_LINE = ("Muse se jawab time par nahi aya. Thori der "
                       "baad phir try karte hain.")


def _question_shaped(text):
    low = " " + text.lower() + " "
    if "?" in text:
        return True
    return any(w in low for w in _QUESTION_WORDS)


def _needs_live(text):
    low = " " + text.lower() + " "
    if not any(w in low for w in _LIVE_WORDS):
        return False
    return _question_shaped(text) or " batao" in low or " sunao" in low


def _summarise_for_speech(ans, question):
    """Relay ka jawab lamba ho to local model se 2-3 jumlo ka
    khulasa; na ho sake to pehle 2 jumle."""
    ans = (ans or "").strip()
    if len(ans) <= 340:
        return ans
    try:
        import urllib.request as _ur
        body = {"model": CHAT_MODEL, "stream": False,
                "messages": [
                    {"role": "system", "content":
                     "Tum ek jawab ko boli jane wali zabaan me chhota "
                     "karte ho. Sirf 2-3 chhote jumle, Roman Urdu/Hindi "
                     "aur English mix me, sirf asal baat. Koi extra "
                     "jumla, koi list nahi."},
                    {"role": "user", "content": ans[:2200]}],
                "options": {"num_predict": 110, "temperature": 0.4,
                            "num_ctx": 4096}}
        req = _ur.Request("http://127.0.0.1:11434/api/chat",
                          data=json.dumps(body).encode(),
                          headers={"Content-Type": "application/json"})
        with _ur.urlopen(req, timeout=60) as r:
            data = json.loads(r.read().decode())
        s = (data.get("message", {}).get("content") or "").strip()
        if s and len(s) < len(ans):
            return s
    except Exception:
        pass
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", ans) if p.strip()]
    return " ".join(parts[:2])


def _escalate(orig_text, question):
    """D3 No-Answer protocol: admit line -> relay -> khulasa bolo.
    Hamesha True (baat sambhal li gayi - khamoshi kabhi nahi)."""
    # FIX 2026-12-01 (User ka hukm): Muse ko khud se kuch nahi - sirf
    # jab User ne khud Muse ka naam liya ho.
    if MUSE_OFF or "muse" not in (orig_text or "").lower():
        line = "Ye mujhe pakka nahi pata - andaza nahi lagaunga. Live mode me poochho, main tools se dhoondh lunga."
        ui("sys", "(Pakka jawab nahi - Live me poochho, main khud dhoondh lunga.)")
        speak(line)
        CHAT_HIST.append((orig_text, line))
        del CHAT_HIST[:-6]
        return True
    line = _ESCALATE_LINES[int(time.time()) % len(_ESCALATE_LINES)]
    ui("sys", "(Jawab local nahi - Muse se pooch raha hun.)")
    speak(line)
    ans = relay_ask("GUPSHUP-SAWAL: " + question +
                    " (Jawab Roman Urdu/Hindi/English mix me do, "
                    "sirf 2-3 chhote jumlo me khulasa - ye bola "
                    "jayega. Is se lamba mat likho.)")
    if not ans:
        speak(_RELAY_TIMEOUT_LINE)
        CHAT_HIST.append((orig_text, _RELAY_TIMEOUT_LINE))
        del CHAT_HIST[:-6]
        return True
    summary = _summarise_for_speech(ans, question)
    if summary and any("ऀ" <= ch <= "ॿ" or "؀" <= ch <= "ۿ" for ch in summary):
        summary = romanise(summary)
    for _sent in re.split(r"(?<=[.!?])\s+", summary):
        if _sent.strip():
            speak(_sent.strip())
    speak("Aur detail chahiye to bolo.")
    CHAT_HIST.append((orig_text, summary))
    del CHAT_HIST[:-6]
    return True


def chat_reply(text):
    """Gupshup v2 (2026-10-27): kabhi khamoshi nahi. Live sawal ya
    model ka marker -> Muse escalation; khaali/error jawab par
    tay-shuda fallback line. Seekhna alag thread me chalta hai."""
    import urllib.request as _ur
    if _needs_live(text):
        return _escalate(text, text)
    facts = _chat_facts_line()
    sys_prompt = CHAT_SYSTEM + (facts + "\n" if facts else "")
    msgs = [{"role": "system", "content": sys_prompt}]
    for u, a in CHAT_FEWSHOT:
        msgs.append({"role": "user", "content": u})
        msgs.append({"role": "assistant", "content": a})
    for u, a in CHAT_HIST[-4:]:
        msgs.append({"role": "user", "content": u})
        msgs.append({"role": "assistant", "content": a})
    msgs.append({"role": "user", "content": text})
    body = {"model": CHAT_MODEL, "messages": msgs, "stream": False,
            "keep_alive": 0,
            "options": {"num_predict": 80, "temperature": 0.65,
                        "top_p": 0.85, "top_k": 40,
                        "repeat_penalty": 1.08, "num_ctx": 4096}}
    reply = ""
    try:
        req = _ur.Request("http://127.0.0.1:11434/api/chat",
                          data=json.dumps(body).encode(),
                          headers={"Content-Type": "application/json"})
        with _ur.urlopen(req, timeout=90) as r:
            data = json.loads(r.read().decode())
        reply = (data.get("message", {}).get("content") or "").strip()
    except Exception as e:
        ui("sys", f"(gupshup masla: {e})")
    if reply.lower().startswith(_ESCALATE_MARKER):
        q = reply[len(_ESCALATE_MARKER):].strip() or text
        return _escalate(text, q)
    if not reply:
        if _question_shaped(text):
            return _escalate(text, text)
        ui("sys", _CHAT_FALLBACK)
        speak(_CHAT_FALLBACK)
        return True
    if any("ऀ" <= ch <= "ॿ" or "؀" <= ch <= "ۿ" for ch in reply):
        reply = romanise(reply)
    reply = reply.strip()
    if not reply:
        speak(_CHAT_FALLBACK)
        return True
    CHAT_HIST.append((text, reply))
    del CHAT_HIST[:-6]
    ui("sys", reply)
    speak(reply)
    threading.Thread(target=_learn_from_chat, args=(text,), daemon=True).start()
    return True

_LEARN_PATTERNS = [
    (r"(.+?)\s+mera\s+(dost|bhai|cousin|friend|uncle|colleague)\s+hai\b",
     lambda m: f"rishta: {m.group(1).strip()} User ka {m.group(2)} hai"),
    (r"(.+?)\s+meri\s+(dost|behen|bhabi|aunty|colleague)\s+hai\b",
     lambda m: f"rishta: {m.group(1).strip()} User ki {m.group(2)} hai"),
    (r"mujhe\s+(.+?)\s+(nahi|nahin)\s+pasand",
     lambda m: f"na-pasand: {m.group(1).strip()}"),
    (r"main\s+(.+?)\s+me\s+rehta\s+hun",
     lambda m: f"rehaish: {m.group(1).strip()}"),
    (r"mera\s+(dost|bhai|cousin)\s+(.+?)\s+hai\b",
     lambda m: f"rishta: {m.group(2).strip()} User ka {m.group(1)} hai"),
]

def _learn_from_chat(text):
    """Guftagu wali baat se zaati facts nikaal kar yaad me rakho -
    assistant ki asal training yehi hai. Khamoshi se save hota hai,
    orb ki feed me '(Seekha: ...)' nazar ata hai."""
    try:
        low = text.lower()
        if not any(w in low for w in ("main", "mera", "meri", "mujhe", "i ", "my ")):
            return
        for pat, make in _LEARN_PATTERNS:
            m = re.search(pat, low)
            if m:
                fact = make(m)
                fact = re.sub(r"^(wo|ye|yeh|us|is|jarvis)\s+", "", fact).strip()
                if 4 <= len(fact) <= 90:
                    before = len(LAPTOP_MEM.get("user_facts") or [])
                    _save_user_fact(fact, source="chat")
                    facts = LAPTOP_MEM.get("user_facts") or []
                    if len(facts) > before:
                        ui("sys", f"(Seekha: {fact})")
                break
    except Exception:
        pass


def handle_command(command):
    """Ek mukammal hukum chalao. True = band karna hai.
    Jo hukum chal jaye, us ke baad conversation mode (30s) khul jata hai."""
    r = _handle_command_impl(command)
    if not r:
        _conv_extend()
    return r


def _handle_command_impl(command):
    low = command.lower()
    if "so jao" in low or "stop listening" in low:
        speak("Theek hai, so raha hun. Khuda hafiz.")
        return True
    if any(p in low for p in LIVE_START_PHRASES):
        _LIVE_ALLOWED[0] = True
        start_live()
        return True   # worker ruk jaye - mic ab Live ka hai
    fact = None
    if not any(h in low for h in RELAY_HINTS):
        fact = _extract_user_fact(command)
    if fact:
        _save_user_fact(fact)
        speak("Yaad kar liya: " + fact)
        ui("sys", f"(Auto-yaad: {fact})")
        return False
    _jb = BRAIN.get("jb")
    if _jb:
        try:
            if _jb.is_emergency_stop(command):
                speak("Ruk gaya. Sab rok diya.")
                ui("sys", "(Brain: emergency stop.)")
                return False
        except Exception:
            pass
    for hint in (() if MUSE_OFF else RELAY_HINTS):
        i = low.find(hint)
        if i >= 0:
            rest = command[i + len(hint):].strip(" .,!?:;-")
            rest = re.sub(r"^(ke|ko|se)\s+", "", rest)
            relay(rest if rest else command)
            return False
    if try_local(low, command):
        return False
    # Baat-cheet pehle: hukum ke asaar na hon to brain ke planner par
    # waqt zaya na karo - wo khush-khabri ko bhi 'tell_time' bana deta
    # tha (User ki live test shikayat, 2026-10-27 06:16).
    if looks_like_chat(command) and chat_reply(command):
        return False
    _bh = brain_handle(command)
    if _bh == "sleep":
        return True
    if _bh:
        return False
    # Hukum nahi hai - guftagu karo (User ka hukm 2026-10-27 06:08).
    if chat_reply(command):
        return False
    # User ka usool (2026-10-27): laptop ka kaam sirf laptop par.
    # Muse ke paas SIRF us ke kehne par jata hai - khud se kabhi nahi.
    ui("sys", "(Samajh nahi aya - thora aur wazeh batao.)")
    speak("Samajh nahi aya. Thora aur wazeh bata do, main khud kar deta hun.")
    return False

# ============ LIVE CONVERSATION MODE (Gemini Live) ============
# User ka hukam 2026-10-27 12:00: Live = asal conversation mode.
# Client: live_mode.py (alag process, mic+speaker us ke paas).
# Tools: client shared/live-tools/req-<id>.json likhta hai, yahan ka
# tool server chala kar res-<id>.json me natija rakhta hai.
LIVE = {"proc": None, "active": False}
LIVE_DIR = BASE / "shared" / "live-tools"
LIVE_DIR.mkdir(parents=True, exist_ok=True)
LIVE_STOP_FILE = BASE / "shared" / "live-mode-stop.txt"
LIVE_MUTE_FILE = BASE / "shared" / "live-mute.txt"
CAM_OFF_FILE = BASE / "shared" / "live-camera-off.txt"
USER_QUIT_FILE = BASE / "shared" / "user-quit.txt"
MUSE_INBOX_DIR = BASE / "shared" / "muse-inbox"
# 2026-12-10 (User ka hukm, bechne ke liye): MUSE BAND - Margus har kaam khud karta hai.
MUSE_OFF = True
_MUSE_OFF_MSG = ("Muse ab Margus ka hissa nahi - ye kaam main khud karta hun. "
                 "Apne tools se (web_agent, run_python, run_powershell, do_task) khud karo.")
MUSE_OUTBOX_DIR = BASE / "shared" / "muse-outbox"
LIVE_VOICE_FILE = BASE / "live-voice.txt"


def _current_voice():
    try:
        v = LIVE_VOICE_FILE.read_text(encoding="utf-8").strip()
        v = {"Charon": "Algieba", "Orus": "Algieba", "Iapetus": "Algieba", "Kore": "Aoede"}.get(v, v)
        if v in ("Algieba", "Aoede", "Leda", "Zephyr", "Despina"):
            return v
    except Exception:
        pass
    return "Algieba"
LIVE_INJECT_FILE = BASE / "shared" / "live-inject.txt"
# Orb ke Haan/Nahi button ka jawab yahan ata hai (ws {"type":"confirm"}).
CONFIRM_Q = queue.Queue()
# WhatsApp ka tayyar (abhi NA bheja hua) message - voice confirm
# wala flow (User ka hukam 2026-10-27 12:48: tasdeeq AWAAZ se
# hogi, screen click wala scene khatam).
WA_PENDING = {}
WA_EXEC_LOCK = threading.Lock()
# User ka hukam 2026-10-27 12:32: purana bolne wala system (whisper +
# local brain + Chatterbox) RETIRE kar diya gaya hai. Ab sirf Gemini
# Live chalega. Purana worker kabhi khud start nahi hoga.
OLD_VOICE_RETIRED = True
LIVE_START_PHRASES = ("live mode", "live shuru", "live conversation",
                      "baat cheet shuru", "conversation mode",
                      "live baat")
LIVE_STOP_PHRASES = ("live band", "live stop", "live khatam",
                     "band karo live", "live band karo")



_VOICE_TO_CHAR = {"Leda": "Anadia", "Zephyr": "Anadia", "Despina": "Anadia", "Charon": "Margus", "Iapetus": "Margus", "Algieba": "Margus",
                  "Orus": "Margus", "Kore": "Anadia", "Aoede": "Anadia"}


def _current_character():
    """Character ka asal record app ke paas hai (live-voice.txt
    se) - page ko wahi dikhega jo asal me chal raha hai."""
    return _VOICE_TO_CHAR.get(_current_voice(), "Margus")

def _urlopen2(req, timeout=30):
    import ssl
    import urllib.request
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except Exception:
        return urllib.request.urlopen(
            req, timeout=timeout,
            context=ssl._create_unverified_context())


def _load_sibling(mod_name):
    """Frozen app me loose module (margus_agent waghera) ko
    BASE se load karo - pehle aam import, phir file se.
    FIX 2026-12-06: BASE ko sys.path ke AAKHIR me jodo - warna loose module
    andar se doosra loose module (margus_reflect -> margus_mind, margus_muse
    -> margus_browser) import nahi kar pata tha aur chupke se fail hota tha."""
    if str(BASE) not in sys.path:
        sys.path.append(str(BASE))
    try:
        import importlib
        return importlib.import_module(mod_name)
    except Exception as e:
        print(f"LOAD {mod_name}: import fail ({e}) - file se koshish")
    try:
        import importlib.util
        p = BASE / (mod_name + ".py")
        spec = importlib.util.spec_from_file_location(
            mod_name, p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[mod_name] = mod
        spec.loader.exec_module(mod)
        return mod
    except Exception as e:
        sys.modules.pop(mod_name, None)
        print(f"LOAD {mod_name}: file se bhi fail - {e}")
        return None


AGENT_STATE = {"busy": False, "title": ""}
HERMES_STATE = {"busy": False, "title": ""}

# Build 13 (Hissa 5): arb_orch_tools ka static import - sirf
# is liye ke PyInstaller use bundle kare (wo sirf dynamic
# _load_sibling se bulaaya jata hai, jo analysis ko nazar
# nahi aata). Asal istemal handler me _load_sibling se hai.
try:
    import arb_orch_tools as _ARB_MOD  # noqa: F401
except Exception:
    _ARB_MOD = None

# Build 15: notes store ka static import - sirf is liye ke
# PyInstaller use bundle kare (asal istemal _load_sibling
# se hai, arb wale tareeqe par).
try:
    import margus_notes as _NOTES_MOD  # noqa: F401
except Exception:
    _NOTES_MOD = None


def _notes():
    """Notes store (Build 15): bundle wala import pehle,
    phir loose file - _load_sibling wala hi tareeqa."""
    global _NOTES_MOD
    if _NOTES_MOD is not None:
        return _NOTES_MOD
    _NOTES_MOD = _load_sibling("margus_notes")
    return _NOTES_MOD
_STATS_BAT = {"pct": None}
AGENT_LOCK = threading.Lock()  # Wave 3: check+set atomic

# Fix Wave 1 (P1): jin danger tools ke paas apna sabit-shuda confirm
# gate pehle se hai — safety-net guard inhe dobara NAHI rokega.
_OWN_GATE = {"shutdown_pc", "empty_recycle_bin", "delete_file",
             "forget_memory",
             "send_email", "whatsapp_call", "confirm_whatsapp_send"}
_DANGER_MOD = None



# ============ FIX WAVE 2: RESULT TAGS (W2-1a) ============
_TAGS_MOD = None


def _tags():
    global _TAGS_MOD
    if _TAGS_MOD is None:
        try:
            _TAGS_MOD = _load_sibling("margus_tags")
        except Exception:
            _TAGS_MOD = False
    return _TAGS_MOD or None


_DANGER_MOD2 = None


def _danger():
    global _DANGER_MOD2
    if _DANGER_MOD2 is None:
        try:
            _DANGER_MOD2 = _load_sibling("margus_danger")
        except Exception:
            _DANGER_MOD2 = False
    return _DANGER_MOD2 or None


_SHELL_MOD = None


def _shell():
    global _SHELL_MOD
    if _SHELL_MOD is None:
        try:
            _SHELL_MOD = _load_sibling("margus_shell")
        except Exception:
            _SHELL_MOD = False
    return _SHELL_MOD or None


def _arm_valid_for(tool_class, consume=False):
    """Fix Wave 2 (W2-4): boli hui razamandi (armed.json)
    ki parakh. Shartein: class match, 60s ke andar, live
    session wahi jo arm ke waqt tha. pay par KABHI nahi.
    Kharab file = False (fail-closed)."""
    if not tool_class or tool_class == "pay":
        return False
    try:
        import json as _j
        p = LIVE_DIR / "armed.json"
        if not p.exists():
            return False
        data = _j.loads(p.read_text(encoding="utf-8"))
        if data.get("class") != tool_class:
            return False
        if time.time() - float(data.get("armed_at", 0)) > 60:
            return False
        sp = LIVE_DIR / "live-session.json"
        if not sp.exists():
            return False
        cur = _j.loads(sp.read_text(encoding="utf-8"))
        if data.get("session") != cur.get("session"):
            return False
        if float(data.get("live_started_at", -1)) != float(
                cur.get("live_started_at", -2)):
            return False
        if consume:
            try:
                p.unlink()
            except Exception:
                pass
        return True
    except Exception:
        return False


def _agent_confirm(step):
    """Fix Wave 2 (W2-4): agent ke danger step ka gate.
    Safe step -> True. Danger step -> arm PEEK (consume
    host guard karega asal call par), na mile -> False
    (task waiting par rukega, maujooda rawayya)."""
    d = _danger()
    if d is None:
        return False
    try:
        cls = d.class_of(step.get("tool", ""))
    except Exception:
        cls = None
    if not cls:
        return True
    return _arm_valid_for(cls, consume=False)


def _w2_ok(text):
    t = _tags()
    return t.tag_ok(text) if t else str(text)


def _w2_verified(text):
    t = _tags()
    return t.tag_verified(text) if t else str(text)


def _w2_fail(text, wajah):
    t = _tags()
    return t.tag_fail(text, wajah) if t else str(text)


_CONFIRM_REFUSAL_STARTS = (
    "Ruko - ye khatarnak class",
    "Ruko - pehle User ko receiver",
)


def _is_confirm_refusal(r):
    if r.startswith(_CONFIRM_REFUSAL_STARTS):
        return True
    return "NAHI kiya. Pehle User se bol" in r[:90]


def _tag_result(name, result):
    """Wrapper (Fix Wave 2): har natije ko tag do — lekin khud
    se [[OK]] KABHI mat lagao. Jo branch tag na de, wo
    UNKNOWN rehta hai (VERIFY-SUMMARY use dikhaye gi)."""
    r = result if isinstance(result, str) else str(result)
    t = _tags()
    if t:
        st, _w, _x = t.parse_tag(r)
        if st != "unknown":
            return r
    if "(VERIFIED: True" in r[:200]:
        # WAQTI migration qayda (2026-10-29): W2-1b branches
        # convert hone ke baad ye rule delete hoga.
        return "[[VERIFIED]] " + r
    if _is_confirm_refusal(r):
        return "[[FAIL: confirm]] " + r
    if r.startswith("Tool me masla aya:"):
        return "[[FAIL: exception]] " + r
    if r.startswith("Ye tool abhi available nahi"):
        return "[[FAIL: tool-nahi]] " + r
    return r


_GOAL_AUTH = threading.local()   # sirf Doer ke dhaage me, sirf move class
_GOAL_SEND = [False]             # chalte Doer goal me User ne khud 'bhej' kaha?
_SEND_WORDS = ("bhej", "bhejo", "send", "post kar", "post karo", "submit", "भेज", "سेंड",
               "سینڈ", "بھیج", "सेंड", "پوسٹ", "पोस्ट")
_NO_SEND = ("mat bhej", "na bhej", "nahi bhej", "bhejna nahi", "mat send", "don't send",
            "dont send", "do not send", "मत भेज", "مت بھیج")


def _says_send(text):
    t = " " + (text or "").lower() + " "
    if any(w in t for w in _NO_SEND):
        return False
    return any(w in t for w in _SEND_WORDS)


def _live_tool_exec(name, args):
    # Fix Wave 2 (W2-4): danger tool + model ka confirm
    # akela kafi NAHI - boli hui razamandi (arm) bhi
    # chahiye. Arm na mile to confirm=False karke raw ko
    # do; maujooda branches khud refusal denge (kisi
    # branch ko chheda nahi gaya).
    try:
        _d = _danger()
        _cls = _d.class_of(name) if _d else None
        if _cls and args and args.get("confirm"):
            if _cls == "move" and getattr(_GOAL_AUTH, "on", False):
                # Doer: User ka apna likha/bola goal hi move/rename ki ijazat (2026-12-08)
                _diary_add(f"GOAL-AUTH class=move tool={name}")
                _perm_log("goal-ijazat", "move", name, _arg_target(args))
            elif _cls == "send" and getattr(_GOAL_AUTH, "send", False):
                _diary_add(f"GOAL-AUTH class=send tool={name}")
                _perm_log("goal-ijazat", "send", name, _arg_target(args))
            elif _arm_valid_for(_cls, consume=True):
                _diary_add(f"ARM-USED class={_cls} tool={name}")
                _perm_log("haan-istemal", _cls, name, _arg_target(args))
            else:
                args = dict(args)
                args["confirm"] = False
                _diary_add(
                    f"CONFIRM-WITHOUT-ARM tool={name} "
                    f"class={_cls}")
                _perm_log("roka-haan-nahi-mili", _cls, name, _arg_target(args))
    except Exception:
        pass
    if name in _SCREEN_WORK:
        try:
            _glow_pulse(12)
        except Exception:
            pass
        try:
            # nayi khulne wali window ko aage aane ki ijazat (foreground lock)
            ctypes.windll.user32.AllowSetForegroundWindow(-1)
            _agent_view(name in _ON_FRONT_WINDOW)
        except Exception as _e:
            print("AGENT VIEW:", _e)
    _jt0 = time.time()
    _ue = None
    try:
        _um = _load_sibling("margus_undo")
        if _um is not None and name in _um.TRACKED:
            _ue = _um.before(BASE, name, args or {}, _file_root_check)
    except Exception:
        _ue = None
    res = _tag_result(name, _live_tool_exec_raw(name, args))
    if _ue is not None:
        try:
            _um.commit(BASE, _ue, res)
        except Exception:
            pass
    try:
        _mind().journal(BASE, name, args, res, time.time() - _jt0)
    except Exception:
        pass
    if name in _OPENERS and isinstance(res, str) and not res.startswith("[[FAIL"):
        try:
            time.sleep(0.8)
            _front_after_open(name, args or {})
        except Exception as _e:
            print("FRONT AFTER OPEN:", _e)
    # FIX 2026-12-01: [[OK]] = kaam chala, lekin tasdeeq NAHI hui.
    if isinstance(res, str) and res.startswith("[[OK]]") and name in _CHECK_AFTER:
        res += (" || PARAKH BAQI: ye abhi pakka nahi. 'Ho gaya' kehne se pehle screen_view ya "
                "status wale tool se dobara dekho; nazar na aaye to saaf bolo ke pakka nahi.")
    return res


# AGENT 2026-12-05 (User ki shikayat): Margus browser/app kholta tha lekin
# us ki apni bari window aage rehti - kaam nazar hi nahi aata tha. Ab screen
# par kaam se pehle Margus notch ban jata hai; jo tool 'saamne wali window'
# par chalta hai us se pehle focus bhi Margus se hata kar pichhli window par.
_SCREEN_WORK = {"open_file", "open_folder", "open_app", "open_url", "open_browser", "web_search", "youtube_search",
                "youtube_play", "screen_elements", "use_element", "click_at",
                "double_click_at", "right_click_at", "drag_to", "type_text", "press_key", "press_hotkey",
                "scroll_screen", "send_to_app", "window_control", "whatsapp_message", "whatsapp_file",
                "look_screen", "take_screenshot"}
_ON_FRONT_WINDOW = {"screen_elements", "use_element", "type_text", "press_key",
                    "press_hotkey", "scroll_screen", "look_screen", "take_screenshot"}
_AGENT_VIEW = {"at": 0.0}


def _agent_view(refocus):
    from ctypes import wintypes
    u = ctypes.windll.user32
    u.GetForegroundWindow.restype = wintypes.HWND
    u.GetWindow.restype = wintypes.HWND
    u.GetWindow.argtypes = [wintypes.HWND, ctypes.c_uint]

    def _title(h):
        b = ctypes.create_unicode_buffer(128)
        u.GetWindowTextW(h, b, 128)
        return b.value

    fg = u.GetForegroundWindow()
    mine = _title(fg) == "MARGUS"
    if not mine and time.time() - _AGENT_VIEW["at"] < 30:
        return
    try:
        ui_push({"type": "ui_mode", "mode": "mini"})
    except Exception:
        return
    _AGENT_VIEW["at"] = time.time()
    if not (refocus and mine):
        return
    time.sleep(0.6)
    _refocus_next()


def _refocus_next(prefer=()):
    """Margus aage ho to z-order me agli asal window (prefer ke alfaaz
    wali pehle) ko aage lao. Wapas: aage aayi window ka title ya ''."""
    from ctypes import wintypes
    u = ctypes.windll.user32
    u.GetForegroundWindow.restype = wintypes.HWND
    u.GetWindow.restype = wintypes.HWND
    u.GetWindow.argtypes = [wintypes.HWND, ctypes.c_uint]
    u.GetTopWindow.restype = wintypes.HWND

    def _title(h):
        b = ctypes.create_unicode_buffer(160)
        u.GetWindowTextW(h, b, 160)
        return b.value

    if _title(u.GetForegroundWindow()) != "MARGUS":
        return ""
    skip = {"MARGUS", "Program Manager", "Windows Input Experience", "Settings", ""}
    cands = []
    h = u.GetTopWindow(None)
    n = 0
    while h and n < 600:
        n += 1
        if u.IsWindowVisible(h) and not u.IsIconic(h) \
                and not (u.GetWindowLongW(h, -20) & 0x80):   # WS_EX_TOOLWINDOW
            t = _title(h)
            if t not in skip:
                cands.append((h, t))
        h = u.GetWindow(h, 2)
    if not cands:
        return ""
    pick = cands[0]
    low = [p.lower() for p in prefer if p]
    for hh, t in cands:
        if any(p in t.lower() for p in low):
            pick = (hh, t)
            break
    u.keybd_event(0x12, 0, 0, 0)                # Alt - foreground lock khulta hai
    u.SetForegroundWindow(pick[0])
    u.keybd_event(0x12, 0, 2, 0)
    return pick[1]


_MIND = {"mod": None}


def _mind():
    if _MIND["mod"] is None:
        _MIND["mod"] = _load_sibling("margus_mind")
    return _MIND["mod"]


_MUSE = {"mod": None}


def _muse_ev(kind, text):
    """Muse tab me live khabar (me = Margus ne poocha, muse = jawab, sys/login)."""
    try:
        ui_push({"type": "muse_ev", "kind": kind, "text": str(text)[:2000],
                 "ts": datetime.now().strftime("%H:%M")})
    except Exception:
        pass


def _muse():
    """MUSE 2026-12-06: muse.ai Margus ke Rust browser me (User ka login)."""
    if _MUSE["mod"] is None:
        m = _load_sibling("margus_muse")
        m.init(BASE, on_event=_muse_ev)
        _MUSE["mod"] = m
    return _MUSE["mod"]


def _mb():
    """Margus ke browser (margus/muse) - wahi module jo Muse istemal karta hai."""
    return _muse().mb


HERMES_DASH = {"proc": None}


def _hermes_dash_ensure():
    """Hermes ka dashboard (port 9119) - interface ke Hermes tab ke liye."""
    import socket
    try:
        with socket.create_connection(("127.0.0.1", 9119), timeout=0.5):
            return True
    except OSError:
        pass
    home = _hermes_home()
    exe = home / "bin" / "hermes.exe"
    if not exe.exists():
        return False
    p = HERMES_DASH.get("proc")
    if p is None or p.poll() is not None:
        env = dict(os.environ)
        env["HERMES_HOME"] = str(home)
        try:
            out = open(BASE / "shared" / "hermes-dash-out.txt", "w", encoding="utf-8")
            HERMES_DASH["proc"] = subprocess.Popen(
                [str(exe), "dashboard", "--no-open"], cwd=str(home), env=env,
                stdout=out, stderr=subprocess.STDOUT, creationflags=0x08000000)
        except Exception as e:
            print("HERMES DASH:", e)
            return False
    end = time.time() + 60
    while time.time() < end:
        try:
            with socket.create_connection(("127.0.0.1", 9119), timeout=0.5):
                return True
        except OSError:
            time.sleep(1)
    return False


def _ui_browser_msg(m):
    t = m.get("type")
    try:
        if t == "hermes_dash":
            ok = _hermes_dash_ensure()
            ui_push({"type": "hermes_dash", "ok": ok, "url": "http://127.0.0.1:9119/"})
            return
        mb = _mb()
        if t == "browser_act":
            s = m.get("session") if m.get("session") in mb.SESSIONS else "margus"
            ok, out = mb.act(s, m.get("action", ""), m.get("value", ""))
            if not ok:
                ui_push({"type": "browser_msg", "session": s, "text": out[:200]})
        info = mb.info()
        try:
            info["muse"]["logged_in"] = _muse().status().get("logged_in") if info["muse"]["alive"] else False
        except Exception:
            pass
        ui_push({"type": "browser_info", "sessions": info})
    except Exception as e:
        ui_push({"type": "browser_msg", "session": m.get("session", ""), "text": f"masla: {e}"})


def _muse_job(kind, text, who):
    """Peeche Muse ka kaam: ask ya project. Natija system note se Live ko."""
    m = _muse()
    try:
        if kind == "project":
            r = m.project(BASE, _mind(), text)
            if r.get("ok"):
                note = (f"Muse ke sath project tayyar: '{text[:80]}'. Folder {r['folder']} - "
                        f"{len(r.get('files') or [])} code files. Plan ka khulasa: {r.get('plan', '')[:600]} "
                        "- User ko mukhtasar sunao aur batao ke Claude Code ko FOR-CLAUDE.md wala note "
                        "dikhana hai (code khud nahi chalaya).")
            else:
                note = (f"Muse wala project '{text[:60]}' ruk gaya: {r.get('error')} - User ko sach batao"
                        + (" aur kaho Muse tab me ek dafa login kar de." if r.get("need_login") else "."))
        else:
            r = m.ask(text, who=who)
            if r.get("ok"):
                imgs = r.get("images") or []
                note = ("Muse ka jawab aaya" + (" (User ka paigham)" if who == "user" else "")
                        + f": {r['answer'][:1500]}"
                        + (f" | {len(imgs)} image save hui: {imgs[0]}" if imgs else "")
                        + " - User ko mukhtasar apni zaban me sunao.")
                threading.Thread(target=m.learn, args=(BASE, _mind(), text, r["answer"]),
                                 daemon=True).start()
            else:
                note = (f"Muse se jawab nahi mila: {r.get('error')} - User ko sach batao"
                        + (" aur kaho Margus ke Muse tab me ek dafa login kar de." if r.get("need_login") else "."))
        _diary_add(f"MUSE {kind}: {text[:80]} -> {note[:120]}")
    except Exception as e:
        note = f"Muse ke kaam me ghalti: {e} - User ko sach batao."
    _queue_inject(note)


_OPENERS = {"open_app", "open_url", "open_browser", "web_search", "youtube_search",
            "youtube_play", "whatsapp_message"}


def _front_after_open(name, args):
    """Kholi hui cheez Margus ke peeche na chhupe (User ki shikayat)."""
    prefer = []
    for k in ("name", "app", "browser", "profile"):
        v = str(args.get(k) or "").strip()
        if v:
            prefer += [v, v.split()[0]]
    if name in ("open_url", "open_browser", "web_search", "youtube_search", "youtube_play"):
        prefer += ["youtube", "chrome", "brave", "edge", "firefox"]
    if name == "whatsapp_message":
        prefer += ["whatsapp"]
    from ctypes import wintypes
    u = ctypes.windll.user32
    u.GetForegroundWindow.restype = wintypes.HWND
    for _ in range(3):                            # dheemi app ko thoda waqt do
        b = ctypes.create_unicode_buffer(16)
        u.GetWindowTextW(u.GetForegroundWindow(), b, 16)
        if b.value != "MARGUS":
            return                                # kholi hui cheez pehle se aage
        if _refocus_next(prefer):
            return
        time.sleep(0.7)


_CHECK_AFTER = {"click_at", "double_click_at", "right_click_at", "type_text", "press_key",
                "press_hotkey", "scroll_screen", "window_control", "use_element", "send_to_app",
                "open_app", "open_url", "open_browser", "close_app", "media_control",
                "set_wallpaper", "volume_control", "web_agent", "hermes_task",
                "run_powershell", "run_python", "download_file", "move_file", "copy_file",
                "rename_file", "create_folder", "write_text_file"}


def _live_tool_exec_raw(name, args):
    """Live ke tools - KHAMOSHI se chalao, natija text me wapas.
    (Bolna Live model ka kaam hai; yahan speak() kabhi nahi.)"""
    # Fix Wave 1 (P1) safety-net: registry me danger class ka tool,
    # jis ka apna gate nahi aur confirm nahi aya — pehle yahin ruko.
    global _DANGER_MOD
    if _DANGER_MOD is None:
        _DANGER_MOD = _load_sibling("margus_danger")
    if (_DANGER_MOD is not None
            and _DANGER_MOD.is_danger(name)
            and not args.get("confirm")
            and name not in _OWN_GATE):
        return ("Ruko - ye khatarnak class (%s) ka tool hai. "
                "Pehle User se bol kar haan lo, phir "
                "confirm=true ke sath chalao."
                % _DANGER_MOD.class_of(name))
    import urllib.parse  # noqa: F401  (web_search waghera ke liye;
    # andar ke local imports is naam ko local bana dete hain,
    # baghair is ke UnboundLocalError ata tha - audit 2026-10-29)
    try:
        if name == "battery_health":
            bh = _battery_health()
            if not bh and (psutil is None or psutil.sensors_battery() is None):
                return _w2_verified("Is PC me battery nahi hai (desktop PC), is liye battery health ka sawal nahi.")
            if not bh:
                return _w2_fail(
                    "Battery report nahi ban saka - health "
                    "ka pata nahi chal saka.", "not-found")
            return _w2_ok(
                f"Battery health {bh['health_pct']}% hai. "
                f"Design capacity {bh['design_mwh']} mWh "
                f"thi, ab full charge par {bh['full_mwh']} "
                f"mWh milti hai. Cycle count: "
                f"{bh.get('cycles') or 'maloom nahi'}.")
        if name == "get_battery":
            # 2026-12-08: PowerShell+WMI kabhi 13s+ (15s timeout tak) - psutil foran deta hai.
            try:
                _pb = psutil.sensors_battery() if psutil else None
            except Exception:
                _pb = None
            if _pb is not None and _pb.percent is not None:
                _pl = _pb.power_plugged
                _line = ("Charger LAGA hua hai" + (", battery full hai." if _pb.percent >= 99
                                                   else ", charging ho rahi hai.")
                         if _pl else "Charger NAHI laga hua - battery par chal raha hai."
                         if _pl is False else "Charging ki halat confirm nahi ho saki.")
                return _w2_ok(f"Battery {round(_pb.percent)} percent hai. {_line}")
            out = ps_run("$b = Get-CimInstance Win32_Battery; "
                         "\"$($b.EstimatedChargeRemaining)|"
                         "$($b.BatteryStatus)\"")
            pct, _, st = (out or "").partition("|")
            pct = pct.strip()
            if not pct:
                # 2026-12-23: desktop PC me battery hoti hi nahi - ye ghalti nahi
                return _w2_verified("Is PC me battery nahi hai - ye seedha bijli se chalta hai (desktop PC).")
            _chg = {
                "1": "Charger NAHI laga hua - battery par "
                     "chal raha hai.",
                "2": "Charger LAGA hua hai (AC par hai).",
                "3": "Charger LAGA hua hai, battery full hai.",
                "4": "Charger NAHI laga hua - battery par "
                     "chal raha hai.",
                "5": "Charger NAHI laga hua - battery par "
                     "chal raha hai.",
                "6": "Charger LAGA hua hai, charging ho "
                     "rahi hai.",
                "7": "Charger LAGA hua hai, charging ho "
                     "rahi hai.",
                "8": "Charger LAGA hua hai, charging ho "
                     "rahi hai.",
                "9": "Charger LAGA hua hai, charging ho "
                     "rahi hai.",
                "11": "Charger NAHI laga hua - battery par "
                      "chal raha hai."}
            _line = _chg.get(st.strip(),
                             "Charging ki halat confirm nahi "
                             "ho saki.")
            return _w2_ok(f"Battery {pct} percent hai. {_line}")
        if name == "google_answer":
            _gs = _load_sibling("margus_search")
            if _gs is None:
                return "[[FAIL: module]] margus_search load nahi hua."
            return _gs.answer(BASE, args.get("question") or args.get("query") or "")
        if name == "get_time":
            return _w2_ok("Is waqt " + datetime.now().strftime("%I:%M %p") + " hai.")
        if name in ("start_job", "job_status", "job_answer", "stop_job"):
            b3 = globals().get("_BRAIN3")
            if b3 is None:
                return _w2_fail("Margus ka naya dimaag load nahi hua.", "tool-nahi")
            if name == "start_job":
                goal = str(args.get("goal") or "").strip()
                when = str(args.get("when") or "").strip()
                if when:
                    r = b3.add_schedule(goal, when, str(args.get("title") or ""))
                    if not r.get("ok"):
                        return _w2_fail(r.get("error", "schedule nahi bana"), "invalid")
                    ui_push({"type": "jobs", "jobs": b3.list_jobs()[:30], "schedules": b3.load_schedules()})
                    return _w2_ok(f"Schedule ban gaya: '{r['title']}' - {when}. Us waqt Margus khud kaam shuru karega.")
                r = b3.start_job(goal, str(args.get("title") or ""))
                if not r.get("ok"):
                    return _w2_fail("Margus kaam shuru nahi kar saka: " + r.get("error", ""), "brain3")
                ui_push({"type": "jobs", "jobs": b3.list_jobs()[:30]})
                return _w2_ok(f"Margus ne kaam shuru kar diya: '{r['title']}' (hadd ${r['budget']:.2f}). Kaam background me "
                              "chal raha hai - mukammal hone par ya sawal par Margus khud batayega. Abhi 'ho gaya' mat kaho.")
            if name == "job_status":
                ref = str(args.get("job") or "")
                if ref:
                    j = b3._find(ref)
                    if j:
                        p = j.public()
                        return _w2_ok(f"'{p['title']}': {p['status']}, kharch ${p.get('cost') or 0:.2f}. "
                                      f"{('Sawal: ' + p['question']) if p.get('question') else ('Aakhri: ' + (p.get('last') or ''))}")
                return _w2_ok(b3.job_summary_for_voice())
            if name == "job_answer":
                r = b3.answer_job(str(args.get("job") or ""), str(args.get("answer") or ""))
                return _w2_ok("Margus ko jawab de diya.") if r.get("ok") else _w2_fail(r.get("error", ""), "no-pending")
            if name == "stop_job":
                ref = str(args.get("job") or "")
                r = b3.resume_job(ref) if args.get("resume") else b3.stop_job(ref)
                ui_push({"type": "jobs", "jobs": b3.list_jobs()[:30]})
                if not r.get("ok"):
                    return _w2_fail(r.get("error", ""), "brain3")
                return _w2_ok("Kaam dobara shuru kar diya." if args.get("resume") else "Kaam rok diya.")
        if name == "get_date":
            return (_w2_ok("Aaj " + datetime.now().strftime("%A, %B %d, %Y")
                    + " hai."))
        if name == "open_app":
            nm = (args.get("name") or "").strip().lower()
            if not nm:
                return _w2_fail("App ka naam nahi mila.", "not-found")
            if nm in ("explorer", "file explorer", "files", "this pc", "my computer", "file manager",
                      "windows explorer", "explorer.exe"):
                subprocess.Popen(["explorer.exe"])
                time.sleep(1.5)
                return _w2_verified("File Explorer khol diya.")
            key = nm if nm in APPS else (find_app(nm) or nm)
            _hit = None
            if key not in APPS and key not in BROWSERS:
                # 2026-12-09 (User: Chinese-naam wali app baar baar nahi khuli - asal naam Chinese tha):
                # app index har app ke kai naam jaanta hai (Chinese, pinyin, exe/folder naam)
                try:
                    _ma = _load_sibling("margus_apps")
                    _hits = _ma.find(BASE, nm) if _ma else []
                    if not _hits and _ma:
                        _ma.build(BASE)
                        _hits = _ma.find(BASE, nm)
                    if _hits:
                        _hit = _hits[0]
                        APPS[_hit["name"].lower()] = _hit["open"]
                        key = _hit["name"].lower()
                except Exception as _ae:
                    print("APP INDEX:", _ae)
            if key not in APPS and key not in BROWSERS:
                # PHASE 2: shayad abhi install hui - naqsha taaza karo
                _laptop_refresh(announce=False)
                key = nm if nm in APPS else (find_app(nm) or nm)
            _before = [x.lower() for x in _window_titles()]
            ok = do_open_app(key)
            if not ok:
                return _w2_fail(f"{nm} naam ki app nahi mili ya khul nahi saki.", "not-found")
            if _wait_window(key.split()[0].lower(), before=_before, secs=7) or (
                    _hit and len(_window_titles()) > len(_before)):
                return _w2_verified(f"{(_hit or {}).get('name', key)} khul gayi - window nazar aa rahi hai"
                                    + (f" ('{nm}' = {_hit['name']})" if _hit else "") + ".")
            return _w2_ok(f"{key} chalane ka hukm de diya, lekin 7 second me us ki "
                          "window nazar nahi aayi - shayad peeche khuli hai ya der laga rahi hai.")
        if name == "volume_control":
            act = (args.get("action") or "").lower()
            # FIX 2026-12-01: asal volume parh kar tasdeeq (pehle andha OK)
            _v0 = _master_volume()
            if act in ("status", "get", "kitna", "level"):
                if _v0 is None:
                    return _w2_fail("Volume parh nahi saka.", "error")
                return _w2_verified(f"Volume abhi {_v0[0]}% hai" + (" (mute)." if _v0[1] else "."))
            _m = re.search(r"(\d{1,3})", act + " " + str(args.get("level") or ""))
            if act.startswith("set") or (_m and act not in ("up", "down", "mute")):
                if not _m:
                    return _w2_fail("Kitna volume? (0-100) batao.", "invalid")
                _pct = max(0, min(100, int(_m.group(1))))
                if _master_volume(set_pct=_pct) is None:
                    return _w2_fail("Volume set nahi ho saka.", "error")
                _v1 = _master_volume()
                return _w2_verified(f"Volume {_v1[0] if _v1 else _pct}% kar diya.")
            if act == "up":
                for _ in range(3):
                    press_key(VK["vol_up"])
                _v1 = _master_volume()
                return _w2_verified(f"Volume barha diya - ab {_v1[0]}%.") if _v1 else _w2_ok("Volume barha diya.")
            if act == "down":
                for _ in range(3):
                    press_key(VK["vol_down"])
                _v1 = _master_volume()
                return _w2_verified(f"Volume kam kar diya - ab {_v1[0]}%.") if _v1 else _w2_ok("Volume kam kar diya.")
            if act == "mute":
                press_key(VK["mute"])
                _v1 = _master_volume()
                if _v1:
                    return _w2_verified("Awaaz mute kar di." if _v1[1] else f"Awaaz wapas on - {_v1[0]}%.")
                return _w2_ok("Volume mute/unmute kar diya.")
            return _w2_fail("Volume ka action samajh nahi aya.", "invalid")
        if name == "take_screenshot":
            # Review 2026-12-14 (User: "screenshot kahan hua?"): pehle chhupe install folder me jati thi.
            _sd = Path.home() / "Pictures" / "Margus Screenshots"
            _sd.mkdir(parents=True, exist_ok=True)
            shot = _sd / f"Screenshot {datetime.now().strftime('%Y-%m-%d %H-%M-%S')}.png"
            env = dict(os.environ)
            env["SHOT_PATH"] = str(shot)
            ps = ("Add-Type -AssemblyName System.Windows.Forms,"
                  "System.Drawing; $b=New-Object Drawing.Bitmap("
                  "[Windows.Forms.Screen]::PrimaryScreen.Bounds.Width,"
                  "[Windows.Forms.Screen]::PrimaryScreen.Bounds.Height); "
                  "$g=[Drawing.Graphics]::FromImage($b); "
                  "$g.CopyFromScreen(0,0,0,0,$b.Size); "
                  "$b.Save($env:SHOT_PATH)")
            subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                           env=env, capture_output=True, timeout=30)
            if not shot.exists():
                return _w2_fail("Screenshot nahi ban saka.", "error")
            return _w2_verified(f"Screenshot save ho gaya: {shot} (Pictures > Margus Screenshots). "
                                "User dekhna chahe to open_file se yahi file kholo - dhoondna nahi padega.")
        if name == "lock_pc":
            subprocess.run(["rundll32.exe", "user32.dll,LockWorkStation"])
            return _w2_ok("PC lock kar diya gaya.")
        if name == "save_contact":
            # 2026-12-23 public: naya user apne contacts khud jore (pehle sirf haath se bani contacts.json thi)
            nm = " ".join(str(args.get("name") or "").split())[:60]
            digits = re.sub(r"\D", "", str(args.get("phone") or ""))
            if digits.startswith("00"):
                digits = digits[2:]
            if not nm:
                return _w2_fail("Contact ka naam khaali hai.", "empty")
            if digits.startswith("0"):
                return _w2_fail("Number 0 se shuru hai - country code poochho (jaise Pakistan 92, India 91, UK 44), "
                                "phir poora number dobara do.", "need-country-code")
            if not 8 <= len(digits) <= 15:
                return _w2_fail("Ye poora phone number nahi lagta (country code ke saath 8 se 15 hindse).", "bad-phone")
            try:
                data = json.loads(CONTACTS_FILE.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    data = {"contacts": []}
            except Exception:
                data = {"contacts": []}
            items = [c for c in data.get("contacts", []) if isinstance(c, dict)]
            hit = next((c for c in items if str(c.get("name", "")).strip().lower() == nm.lower()), None)
            if hit:
                hit["phone"] = digits
            else:
                items.append({"name": nm, "phone": digits})
            data["contacts"] = items
            _tmp = CONTACTS_FILE.with_suffix(".tmp")
            _tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(_tmp, CONTACTS_FILE)
            CONTACTS[:] = load_contacts()
            return _w2_verified(("Contact badal diya: " if hit else "Contact save ho gaya: ") + f"{nm}, +{digits}.")
        if name == "whatsapp_message":
            nm = (args.get("name") or "").strip()
            msg = (args.get("message") or "").strip()
            if not nm or not msg:
                return _w2_fail("Naam ya message khaali hai.", "empty")
            # 2026-12-09 parakh: pehle se khada (adhoora) draft NAYE hukm par kabhi na bheja jaye.
            # FIX 2026-12-13 (review): pehle _live_whatsapp yahan se PEHLE chalta tha - naya
            # matn purane draft wale khaane me likh deta, phir "kuch NAHI bana" kehta. Ab rukna pehle.
            # 2026-12-23: 3 minute se purana draft = User aage barh chuka; chhor do (bheja kabhi nahi jata)
            if WA_PENDING and time.time() - float(WA_PENDING.get("at") or 0) > 180:
                _diary_add("WHATSAPP: purana draft (" + str(WA_PENDING.get("disp", "")) + ") chhor diya - naya hukm aaya")
                WA_PENDING.clear()
            if WA_PENDING:
                return _w2_fail("Pehle se ek purana WhatsApp draft khada hai (" + str(WA_PENDING.get("disp", ""))
                                + ") - naya message NAHI bana aur kuch NAHI bheja. User se poochho purana "
                                "bhejna hai ya cancel (cancel_whatsapp_send), phir naya.", "wa-pending")
            r = _live_whatsapp(nm, msg)
            # 2026-12-08 (User: "main kahun send kar do to send kar de, baar baar na poochhe"):
            # User ne ISI baat me khud 'bhej do' kaha ho (live_mode command-arm / Doer goal)
            # to tayyar karte hi bhej do.
            if args.get("send") and WA_PENDING and _send_authorized():
                return _live_tool_exec_raw("confirm_whatsapp_send", {"confirm": True})
            return r
        if name == "whatsapp_file":
            return _wa_file(str(args.get("name") or ""), str(args.get("path") or ""),
                            str(args.get("caption") or ""), bool(args.get("send")))
        if name == "copy_to_usb":
            return _copy_to_usb(str(args.get("path") or ""), str(args.get("folder") or ""))
        if name == "whatsapp_call":
            nm = (args.get("name") or "").strip()
            kind = (args.get("call_type") or "").strip().lower()
            kind = ("video" if "video" in kind else
                    "audio" if any(w in kind for w in ("audio", "voice", "awaz", "awaaz", "phone", "normal", "simple"))
                    else kind)
            if not nm:
                return _w2_fail("Kis ko call karni hai, naam nahi mila.", "not-found")
            if kind not in ("audio", "video"):
                return (_w2_fail("Call ki qisam (audio ya video) nahi mili - "
                        "User se poochho: 'Audio call karun ya "
                        "video call?'", "not-found"))
            # 2026-12-23 BUG (tool sweep): whatsapp_call _OWN_GATE me tha magar apni jaanch thi hi nahi -
            # bina ijazat call lag sakti thi. Ab confirm=true (User ne khud kaha / haan kaha) lazmi.
            if not args.get("confirm"):
                return _w2_fail(f"Call NAHI lagi. Pehle User se poochho: '{nm} ko {'video' if kind == 'video' else 'audio'} "
                                "call milaun?' - haan ho to confirm=true ke saath dobara.", "confirm")
            return _live_whatsapp_call(nm, kind)
        if name == "confirm_whatsapp_send":
            if not WA_PENDING:
                return (_w2_fail("Abhi koi WhatsApp message tayyar nahi "
                        "hai bhejne ke liye.", "no-pending"))
            if not WA_EXEC_LOCK.acquire(blocking=False):
                return _w2_ok("WhatsApp ka ek qadam pehle se chal raha hai.")
            try:
                disp = WA_PENDING.get("disp", "contact")
                if WA_PENDING.get("kind") == "file":
                    return _wa_file_send(disp)
                res = _wa_send_verified()
                if res == "sent":
                    WA_PENDING.clear()
                    ui("sys", f"WhatsApp: {disp} ko message bhej diya "
                              "(tasdeeq shuda).")
                    return _w2_ok(f"{disp} ko WhatsApp message bhej "
                                  "diya gaya hai - editor khali ho "
                                  "kar is ki tasdeeq bhi ho gayi hai.")
                if res == "unknown":
                    # Review 2026-12-14: message box nazar hi nahi aaya - Enter daba hi nahi, to "Enter ke baad
                    # bhi nahi gaya" kehna ghalat tha. Asal wajah: WhatsApp load nahi hui / atki / login.
                    return _w2_fail(
                        "WhatsApp ka message box nazar nahi aaya (WhatsApp shayad abhi load ho rahi hai, atki "
                        "hui hai ya login maang rahi hai) - is liye Enter NAHI dabaya aur message NAHI gaya. "
                        "Tayyar message mehfooz hai; User WhatsApp khol kar dekh lein, theek ho to dobara 'bhej do'.",
                        "wa-nobox")
                if res == "window":
                    return _w2_fail(
                        "WhatsApp ki window nahi mili - message "
                        "NAHI gaya. Tayyar message mehfooz hai; "
                        "User se kaho WhatsApp khol kar rakhe, phir "
                        "dobara confirm karne ko kahe.", "wa-nowindow")
                shot = _take_screenshot("wasend")
                extra = ""
                if shot:
                    extra = (f" Screen ki tasveer: [[SCREENSHOT:"
                             f"{shot}]] - dekh kar User ko batao "
                             "message gaya ya khane me hi hai.")
                return _w2_fail(
                    "Enter dabane ke baad bhi message bheja NAHI "
                    "ja saka (editor ki naap se tasdeeq nahi hui). "
                    "JHOOTI kamyabi mat bano - User ko saaf batao "
                    "ke message NAHI gaya, tayyar message abhi "
                    "mehfooz khada hai; wo kahe to dobara koshish "
                    "hogi." + extra, "wa-unverified")
            finally:
                WA_EXEC_LOCK.release()
        if name == "cancel_whatsapp_send":
            if not WA_PENDING:
                return _w2_ok("Koi tayyar WhatsApp message tha hi nahi.")
            if not WA_EXEC_LOCK.acquire(blocking=False):
                return _w2_ok("WhatsApp ka ek qadam pehle se chal raha hai.")
            try:
                disp = WA_PENDING.get("disp", "contact")
                # Review 2026-12-14: andha Ctrl+A/Backspace fallback hataya (saamne wali app ka likha mita sakta tha)
                _clean = _wa_clear_click()
                WA_PENDING.clear()
                ui("sys", f"WhatsApp: {disp} ka message cancel" + (" - khana saaf." if _clean else "."))
                if _clean:
                    return _w2_ok(f"{disp} ka message cancel kar diya, bheja nahi gaya. Likha hua text saaf kar diya hai.")
                return _w2_ok(f"{disp} ka message cancel kar diya, bheja NAHI gaya. WhatsApp ka message box nazar nahi "
                              "aaya is liye khaane ka text khud nahi mitaya - agar WhatsApp me kuch likha dikhe to User "
                              "khud mita dein.")
            finally:
                WA_EXEC_LOCK.release()
        if name == "web_search":
            q = (args.get("query") or "").strip()
            if not q:
                return _w2_fail("Search ke alfaz nahi mile.", "not-found")
            _ok, where = _open_url_ctx(
                "https://www.google.com/search?q="
                + urllib.parse.quote_plus(q),
                args.get("browser"), args.get("profile"))
            return (_w2_ok(f"Google par '{q}' ki search {where} me khol "
                    "di hai."))
        if name == "youtube_search":
            q = (args.get("query") or "").strip()
            if not q:
                return _w2_fail("Search ke alfaz nahi mile.", "not-found")
            _ok, where = _open_url_ctx(
                "https://www.youtube.com/results?search_query="
                + urllib.parse.quote_plus(q),
                args.get("browser"), args.get("profile"))
            return (_w2_ok(f"YouTube par '{q}' ki search {where} me khol "
                    "di hai."))
        if name == "youtube_play":
            q = (args.get("query") or "").strip()
            if not q:
                return _w2_fail("Gane ya video ka naam nahi mila.", "not-found")
            vid = None
            try:
                rq = urllib.request.Request(
                    "https://www.youtube.com/results?search_query="
                    + urllib.parse.quote_plus(q),
                    headers={
                        "User-Agent": "Mozilla/5.0 (Windows NT "
                                      "10.0; Win64; x64) "
                                      "AppleWebKit/537.36 (KHTML, "
                                      "like Gecko) Chrome/126.0 "
                                      "Safari/537.36",
                        "Accept-Language": "en-US,en;q=0.9"})
                html = urllib.request.urlopen(
                    rq, timeout=12).read().decode("utf-8", "ignore")
                m = re.search(r'"videoId":"([A-Za-z0-9_-]{11})"',
                              html)
                if m:
                    vid = m.group(1)
            except Exception:
                vid = None
            if vid:
                _ok, where = _open_url_ctx(
                    "https://www.youtube.com/watch?v=" + vid,
                    args.get("browser"), args.get("profile"))
                return (_w2_ok(f"'{q}' ka pehla gana/video {where} me "
                        "chala diya hai - play ho raha hoga."))
            _ok, where = _open_url_ctx(
                "https://www.youtube.com/results?search_query="
                + urllib.parse.quote_plus(q),
                args.get("browser"), args.get("profile"))
            return (_w2_fail(f"'{q}' ka gana khud nahi mila, YouTube search "
                    f"{where} me khol di hai.", "not-found"))
        if name == "open_url":
            u = (args.get("url") or "").strip()
            if not u:
                return _w2_fail("Website ka address nahi mila.", "not-found")
            # 2026-12-09 (User: "drag me Brave kyun khulta hai"): laptop ka folder/file
            # (C:\..., \\server, file://) browser me NAHI - Explorer / apne program me.
            _loc = u[7:] if u.lower().startswith("file://") else u
            if re.match(r"^[a-zA-Z]:[\\/]", _loc) or _loc.startswith("\\\\"):
                _lp = Path(_loc.lstrip("/"))
                if not _lp.exists():
                    return _w2_fail(f"Ye raasta laptop par nahi mila: {_lp}", "not-found")
                if _lp.is_dir():
                    subprocess.Popen(["explorer.exe", str(_lp)])
                else:
                    os.startfile(str(_lp))
                time.sleep(1.5)
                return _w2_verified(f"Laptop par khola ({'folder, Explorer me' if _lp.is_dir() else 'file'}): {_lp}")
            if not u.startswith(("http://", "https://")):
                u = "https://" + u
            _before = [x.lower() for x in _window_titles()]
            _ok, where = _open_url_ctx(
                u, args.get("browser"), args.get("profile"))
            _br = ("chrome", "edge", "brave", "firefox", "opera")
            time.sleep(1.5)
            _now = [x.lower() for x in _window_titles()]
            if any(b in x for x in _now for b in _br):
                return _w2_verified(f"{u} {where} me khol di - browser window maujood hai.")
            return _w2_ok(f"{u} {where} me kholne ka hukm diya, lekin browser window nazar nahi aayi.")
        if name == "look_screen":
            p = _take_screenshot("look")
            if p:
                return (_w2_ok("Screen ki tasveer tumhe bhej di hai - "
                        "use dekh kar agla qadam tay karo."
                        f"[[SCREENSHOT:{p}]]"))
            return _w2_fail("Screenshot nahi ban saka.", "error")
        if name == "click_at":
            try:
                fx = float(args.get("x"))
                fy = float(args.get("y"))
            except Exception:
                return _w2_fail("Click ki jagah (x, y) sahi nahi ayi.", "invalid")
            sw, sh = _phys_size()
            _px = fx / 1000.0 * sw
            _py = fy / 1000.0 * sh
            _hit = _element_at(_px, _py)
            _click_xy(_px, _py)
            _show_pointer(_px, _py)
            time.sleep(1.0)
            p = _take_screenshot("click")
            r = _w2_ok(
                f"Screen par ({fx:.0f}, {fy:.0f}) ki jagah par click kiya"
                + (f" - wahan {_hit} tha" if _hit else "")
                + ". Nayi tasveer me dekho ke wahi hua jo chahiye tha (laal ring = mouse).")
            if p:
                r += f"[[SCREENSHOT:{p}]]"
            return r
        if name == "type_text":
            tx = args.get("text") or ""
            if not tx:
                return _w2_fail("Likhne ke liye text nahi mila.", "not-found")
            try:
                _paste_via_clipboard(tx)
                return _w2_ok(f"'{tx}' paste kar diya hai.")
            except Exception as e:
                return _w2_fail(f"Text paste nahi ho saka ({e}).", "exception")
        if name == "press_key":
            k = (args.get("key") or "").strip().lower()
            vkmap = {"enter": 0x0D, "esc": 0x1B, "escape": 0x1B,
                     "tab": 0x09, "backspace": 0x08,
                     "delete": 0x2E, "space": 0x20, "up": 0x26,
                     "down": 0x28, "left": 0x25, "right": 0x27,
                     "home": 0x24, "end": 0x23}
            if k not in vkmap:
                return _w2_fail(f"'{k}' key nahi pehchani gayi.", "invalid")
            press_key(vkmap[k])
            return _w2_ok(f"{k} daba diya hai.")
        if name == "press_hotkey":
            keys = (args.get("keys") or "").strip()
            if not keys:
                return _w2_fail("Shortcut keys nahi mile.", "invalid")
            ok, res = _send_hotkey(keys)
            if not ok:
                if res == "denied":
                    return _w2_fail(
                        f"'{keys}' shortcut hifazat ki wajah se band hai.",
                        "permission")
                return _w2_fail(
                    f"'{keys}' shortcut samajh nahi aya (maslan ctrl+c, alt+tab).",
                    "invalid")
            return _w2_ok(f"{res} shortcut daba diya hai.")
        if name == "look_zoom":
            try:
                cx = float(args.get("x"))
                cy = float(args.get("y"))
                box = max(80.0, min(900.0, float(args.get("box") or 350)))
            except Exception:
                return _w2_fail("Zoom ki jagah sahi nahi ayi.", "invalid")
            u = ctypes.windll.user32
            try:
                u.SetProcessDPIAware()
            except Exception:
                pass
            sw = u.GetSystemMetrics(0) or 1920
            sh = u.GetSystemMetrics(1) or 1080
            bw = max(80, int(box / 1000.0 * sw))
            bh = max(80, int(box / 1000.0 * sh))
            x0 = min(max(0, int(cx / 1000.0 * sw - bw / 2)), max(0, sw - bw))
            y0 = min(max(0, int(cy / 1000.0 * sh - bh / 2)), max(0, sh - bh))
            d = BASE / "shared" / "screenshots"
            d.mkdir(parents=True, exist_ok=True)
            p = d / "zoom.b64"
            try:
                from PIL import ImageGrab, Image
                import io, base64 as _b64
                im = ImageGrab.grab(bbox=(x0, y0, x0 + bw, y0 + bh))
                if im.width < 960:
                    scale = min(2.5, 960.0 / max(1, im.width))
                    im = im.resize(
                        (int(im.width * scale), int(im.height * scale)),
                        Image.Resampling.LANCZOS)
                bio = io.BytesIO()
                im.convert("RGB").save(bio, "JPEG", quality=82)
                raw = bio.getvalue()
                (d / "zoom.jpg").write_bytes(raw)
                p.write_text(_b64.b64encode(raw).decode("ascii"),
                             encoding="ascii")
                return (_w2_ok("Screen ke us hisse ki BARI tasveer bhej "
                        "di hai - achi tarah dekh lo."
                        f"[[SCREENSHOT:{p}]]"))
            except Exception:
                pass
            try:
                jpg = d / "zoom.jpg"
                env = dict(os.environ)
                env["ZOOM_JPG"] = str(jpg)
                ps = ("Add-Type -AssemblyName System.Drawing; "
                      f"$b=New-Object Drawing.Bitmap({bw},{bh}); "
                      "$g=[Drawing.Graphics]::FromImage($b); "
                      f"$g.CopyFromScreen({x0},{y0},0,0,$b.Size); "
                      "$b.Save($env:ZOOM_JPG,[Drawing.Imaging.ImageFormat]::Jpeg)")
                subprocess.run(
                    ["powershell", "-NoProfile", "-Command", ps],
                    env=env, capture_output=True, timeout=25)
                if jpg.exists() and jpg.stat().st_size > 0:
                    import base64 as _b64
                    p.write_text(
                        _b64.b64encode(jpg.read_bytes()).decode("ascii"),
                        encoding="ascii")
                    return (_w2_ok("Screen ke us hisse ki BARI tasveer bhej "
                            "di hai - achi tarah dekh lo."
                            f"[[SCREENSHOT:{p}]]"))
            except Exception:
                pass
            return _w2_fail("Zoom tasveer nahi ban saki.", "error")
        if name == "undo_files":
            # 2026-12-09 UNDO: Margus ke file-kaam wapas (move/rename/copy/folder/likhna/zip)
            um = _load_sibling("margus_undo")
            act = str(args.get("action") or "list").lower()
            if act == "list":
                rows = um.recent(BASE, 10)
                if not rows:
                    return _w2_ok("Abhi tak koi file-kaam record me nahi.")
                return _w2_ok("Aakhri file-kaam (naya pehle):\n" + "\n".join(
                    f"[{r['id']}] {lbl}" for lbl, r in rows))
            n = max(1, min(20, int(args.get("count") or 1)))
            ok, lines = um.undo(BASE, n, str(args.get("id") or ""))
            _diary_add(f"UNDO: {ok}/{len(lines)} wapas")
            txt = "\n".join(lines)
            return _w2_verified(txt) if ok == len(lines) and ok else (
                _w2_ok(txt) if ok else _w2_fail(txt, "not-found"))
        if name == "schedule_task":
            sm = _load_sibling("margus_schedule")
            act = str(args.get("action") or "list").lower()
            if act == "list":
                jobs = sm.load(BASE)
                return _w2_ok("SCHEDULES:\n" + "\n".join(sm.describe(j) for j in jobs) if jobs
                              else "Koi schedule nahi.")
            if act == "remove":
                n = sm.remove(BASE, args.get("id") or args.get("what") or "")
                return _w2_verified(f"{n} schedule hataye.") if n else _w2_fail("Wo schedule nahi mila.", "not-found")
            folder = str(args.get("folder") or "")
            if folder:
                fp = _user_rel_path(folder) or _file_root_check(folder)
                folder = str(fp) if fp else folder
            try:
                j = sm.add(BASE, args.get("what"), args.get("kind"), str(args.get("time") or ""),
                           args.get("days"), str(args.get("date") or ""), int(args.get("every_min") or 0),
                           folder, str(args.get("pattern") or "*"), bool(args.get("remind_only")))
            except ValueError as e:
                return _w2_fail(f"Schedule nahi bana: {e}", "bad-args")
            _diary_add("SCHEDULE banaya: " + sm.describe(j))
            return _w2_verified("Schedule ban gaya: " + sm.describe(j)
                                + ". Laptop band/soya ho to jaagte hi chhoota kaam ek dafa chalega.")
        if name == "permissions":
            pm = _load_sibling("margus_perms")
            act = str(args.get("action") or "list").lower()
            if act == "history":
                h = pm.history(BASE, 15)
                return _w2_ok("IJAZATON KI HISTORY (naya pehle):\n" + "\n".join(h) if h else "History khaali hai.")
            if act == "grant":
                if not args.get("_user_said"):
                    return _w2_fail("Ijazat NAHI bani. Pakki ijazat sirf tab banti hai jab User KHUD isi baat me us "
                                    "shakhs ka naam le kar 'hamesha / ijazat' kahe, aur target me WAHI naam ho jo User "
                                    "ne bola (mas. 'User (khud)'), 'person:...' jaisa yaad ka lafz nahi. Agar User ne "
                                    "kaha tha to sahi naam se dobara call karo; warna User ko batao ke ijazat nahi bani.",
                                    "permission")
                try:
                    g = pm.grant(BASE, "send", args.get("target"))
                except ValueError as e:
                    return _w2_fail(str(e), "permission")
                return _w2_verified(f"Pakki ijazat: WhatsApp par '{g['label']}' ko User ke apne alfaz bina 'bhej do' "
                                    "ke jayenge. Margus ka likha matn phir bhi pehle dikhaya jayega.")
            if act == "revoke":
                n = pm.revoke(BASE, args.get("target") or "")
                return _w2_verified(f"{n} ijazat hatayi.") if n else _w2_fail("Aisi koi ijazat nahi mili.", "not-found")
            return _w2_ok(pm.describe(BASE))
        if name == "memory_explain":
            q = str(args.get("query") or "").strip()
            pp = _load_sibling("margus_people")
            if args.get("person"):
                t = pp.person(BASE, q)
                if t:
                    return _w2_ok(t[:2500])
            mm, c = _mind()._db()
            with mm._lock:
                return _w2_ok(pp.explain(c, q))
        if name == "lessons":
            lm = _load_sibling("margus_learn")
            act = str(args.get("action") or "list").lower()
            if act == "forget":
                n = lm.remove_lesson(BASE, args.get("text") or "")
                return _w2_verified(f"{n} sabaq hataya.") if n else _w2_fail("Wo sabaq nahi mila.", "not-found")
            if act == "add":
                r = lm.add_lesson(BASE, args.get("text"), args.get("when", ""), "User ne khud bataya", source="user")
                return _w2_verified("Sabaq yaad kar liya: " + r["lesson"]) if r else _w2_fail("Sabaq khaali hai.", "bad-args")
            t = lm.lessons_text(BASE, k=20)
            return _w2_ok(t or "Abhi koi seekha hua sabaq nahi.")
        if name == "edition":
            ed = _load_sibling("margus_edition")
            act = str(args.get("action") or "show").lower()
            if act in ("mute", "unmute"):
                pr = ed.set_mute(BASE, str(args.get("kind") or ""), act == "mute")
                return _w2_verified("Subah ki edition me band: " + (", ".join(pr["mute"]) or "kuch nahi"))
            f = BASE / "shared" / f"edition-{time.strftime('%Y-%m-%d')}.json"
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                return _w2_ok("Aaj ki edition abhi nahi bani (9 baje ke baad banti hai).")
            return _w2_ok("AAJ KI EDITION:\n" + "\n".join(
                f"- [{i['decision']}: {i['reason']}] {i['text']}" for i in d.get("items", [])))
        if name == "self_test":
            return _selftest_start()
        if name == "start_task":
            title = (args.get("title") or "").strip()
            steps = args.get("steps") or []
            if not title:
                return _w2_fail("Task ka naam nahi mila.", "not-found")
            # 2026-12-09 (User: "kone me Working likha hai, kar kuch nahi raha"): start_task
            # sirf fehrist likhta tha. Ab kaam SACH me shuru hota hai.
            _tl = (title + " " + " ".join(map(str, steps))).lower()
            if any(w in _tl for w in ("self-test", "self test", "selftest", "apne tools", "tools test",
                                      "skills test", "tools aur skills", "test tools", "khud ko test")):
                return _selftest_start()
            slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40] or "task"
            import datetime as _dt
            stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M")
            tdir = BASE / "tasks" / f"{stamp}-{slug}"
            tdir.mkdir(parents=True, exist_ok=True)
            lines = [f"# TASK: {title}", f"Shuru: {stamp}", "",
                     "## Qadam"]
            for i, s in enumerate(steps, 1):
                lines.append(f"- [ ] {i}. {s}")
            lines += ["", "## Diary"]
            (tdir / "TASK.md").write_text(
                "\n".join(lines), encoding="utf-8")
            ui("sys", "Naya task: " + title)
            ui_card("Task shuru", title + (f"\n{len(steps)} steps" if steps else ""))
            TASK_STATE.update({"title": title,
                               "total": len(steps), "done": 0})
            ui_push({"type": "task", "title": title,
                     "steps": [str(s)[:60] for s in steps]})
            _goal = title + (": " + "; ".join(str(x) for x in steps) if steps else "")
            _rt, _why = _route_job(_goal, "doer")
            if _rt in ("hermes", "chain"):
                return _live_tool_exec_raw("do_task", {"goal": _goal[:1500]})
            _e = _doer_start(_goal[:1500])
            if not _e:
                return _w2_ok(f"Task '{title}' darj ({tdir.name}) aur Doer ne ise SACH me shuru kar diya - "
                              "screen par kaam chal raha hai; khatam hone par report aayegi.")
            return _w2_fail(f"Task '{title}' sirf darj hua - abhi CHALA NAHI ({_e}). User ko saaf batao ke "
                            "kaam shuru nahi hua; 'kar raha hun' mat kaho.", "not-started")
        if name == "task_update":
            note = (args.get("note") or "").strip()
            tname = (args.get("task") or "").strip()
            troot = BASE / "tasks"
            target = None
            if troot.exists():
                dirs = sorted(
                    [d for d in troot.glob("*") if d.is_dir()],
                    reverse=True)
                if tname:
                    for d in dirs:
                        if tname.lower() in d.name.lower():
                            target = d
                            break
                if target is None and dirs:
                    target = dirs[0]
            if target is None:
                return _w2_fail("Koi task mojood nahi hai.", "not-found")
            import datetime as _dt
            with open(target / "TASK.md", "a",
                      encoding="utf-8") as f:
                f.write(f"\n- {_dt.datetime.now().strftime('%H:%M')} {note}")
            if TASK_STATE.get("total"):
                TASK_STATE["done"] = min(
                    TASK_STATE["total"], TASK_STATE["done"] + 1)
                ui_push({"type": "taskprog",
                         "done": TASK_STATE["done"],
                         "total": TASK_STATE["total"],
                         "title": TASK_STATE["title"]})
                if TASK_STATE["done"] >= TASK_STATE["total"]:
                    ui_card("Task mukammal", TASK_STATE["title"])
            return _w2_ok(f"Task diary me likh diya: {note}")
        if name == "show_card":
            t = (args.get("title") or "").strip()
            b = (args.get("body") or "").strip()
            if not t and not b:
                return _w2_fail("Card khaali tha - title ya body chahiye.", "empty")
            ui_card(t or "Maloomat", b)
            return _w2_ok("Card screen par laga diya hai.")
        if name == "remember_fact":
            try:
                import margus_memory
                return margus_memory.remember(
                    args.get("key", ""), args.get("value", ""),
                    args.get("category", "general"))
            except Exception as e:
                return _w2_fail(f"Memory module nahi mila: {e}", "not-found")
        if name == "recall_memory":
            try:
                import margus_memory
                _r = margus_memory.recall(args.get("query", ""))
                # 2026-12-09: matlab wali yaad 4s se zyada atke to lafzon wali foran de do
                _box = {}

                def _dr():
                    try:
                        _box["d"] = _mind().deep_recall(BASE, args.get("query", ""))
                    except Exception:
                        _box["d"] = []
                _th = threading.Thread(target=_dr, daemon=True)
                _th.start()
                _th.join(4.0)
                _deep = _box.get("d") or []
                if _deep:
                    _r = (_r if not _r.startswith("Is bare me koi yaad") else "") + \
                        " || MATLAB SE MILI YAADEIN: " + " | ".join(_deep)
                return _r
            except Exception as e:
                return _w2_fail(f"Memory module nahi mila: {e}", "not-found")
        if name == "forget_memory":
            # Build L (User ka hukm): Margus ko apni memory
            # delete karne ka access - lekin delete_file wale
            # apne confirm gate ke sath (pehle boli hui haan).
            if not args.get("confirm"):
                return ("Memory delete NAHI ki. Pehle User se "
                        "bol kar haan lo, phir confirm=true ke "
                        "sath call karo.")
            try:
                import margus_memory
                return margus_memory.forget(args.get("key", ""))
            except Exception as e:
                return _w2_fail(f"Memory module nahi mila: {e}", "not-found")
        if name == "end_session_summary":
            try:
                import margus_memory
                return margus_memory.end_session(
                    args.get("summary", ""), _current_character())
            except Exception as e:
                return _w2_fail(f"Memory module nahi mila: {e}", "not-found")
        if name in ("ask_muse", "muse") and MUSE_OFF:
            return _w2_fail(_MUSE_OFF_MSG, "invalid")
        if name == "ask_muse":
            msg = str(args.get("message") or "").strip()
            if not msg:
                return _w2_fail("Message khaali tha - Muse ko kuch nahi bheja.", "empty")
            # 2026-12-06: purana folder-raasta 1 Dec se toota tha - ab Muse se
            # seedhi baat Margus ke Rust browser (muse.ai) me.
            try:
                if _muse().status().get("busy"):
                    return _w2_fail("Muse se pehle wali baat abhi chal rahi hai - thoda ruko.", "busy")
                threading.Thread(target=_muse_job, args=("ask", msg, "user"), daemon=True).start()
                _diary_add("Muse ko paigham (browser): " + msg[:80])
                return _w2_ok("Muse ko bhej diya (Muse tab me live dikh raha hai). Jawab aane par "
                              "system note aayega - tab User ko sunana.")
            except Exception as e:
                print("MUSE browser masla, purana folder raasta:", e)
            try:
                MUSE_INBOX_DIR.mkdir(parents=True, exist_ok=True)
                # Wave 4: naam me milliseconds - ek hi second
                # me do paigham ek dusre ko overwrite na karein.
                stamp = (time.strftime("%Y%m%d-%H%M%S")
                         + f"-{int((time.time() % 1) * 1000):03d}")
                (MUSE_INBOX_DIR / f"req-{stamp}.json").write_text(
                    json.dumps({"text": msg,
                                "from": _current_character(),
                                "ts": stamp}, ensure_ascii=False),
                    encoding="utf-8")
            except Exception as e:
                return _w2_fail(f"Muse ko bhejne me masla: {e}", "exception")
            _diary_add("Muse ko paigham bheja: " + msg[:80])
            return (_w2_ok("Muse ko bhej diya hai. Jawab aane par tum "
                    "User ko bol kar suna doge."))
        if name == "shutdown_pc":
            if not args.get("confirm"):
                return ("Shutdown NAHI kiya. Pehle User se bol "
                        "kar haan lo, phir confirm=true ke sath "
                        "call karo.")
            ps_run("shutdown /s /t 15 /c MARGUS")
            return _w2_ok("PC 15 second me band ho jayega.")
        if name == "restart_pc":
            if not args.get("confirm"):
                return ("Restart NAHI kiya. Pehle User se bol "
                        "kar haan lo, phir confirm=true ke sath "
                        "call karo.")
            ps_run("shutdown /r /t 15 /c MARGUS")
            return _w2_ok("PC 15 second me restart ho jayega.")
        if name == "sleep_pc":
            try:
                ctypes.windll.powrprof.SetSuspendState(
                    False, True, False)
                return _w2_ok("PC ko sula diya hai.")
            except Exception as e:
                return _w2_fail(f"Sleep nahi ho saka ({e}).", "exception")
        if name == "set_brightness":
            try:
                lvl = max(0, min(100, int(args.get("level"))))
            except Exception:
                return _w2_fail("Brightness ki value sahi nahi ayi.", "invalid")
            ps_run("(Get-WmiObject -Namespace root/WMI -Class "
                   "WmiMonitorBrightnessMethods).WmiSetBrightness"
                   f"(1,{lvl})")
            _cur = (ps_run("(Get-CimInstance -Namespace root/WMI -ClassName "
                           "WmiMonitorBrightness).CurrentBrightness") or "").strip()
            if _cur.isdigit():
                if abs(int(_cur) - lvl) <= 5:
                    return _w2_verified(f"Brightness {_cur}% ho gayi.")
                return _w2_fail(f"Brightness {lvl}% karni thi, lekin abhi {_cur}% hai "
                                "(shayad Windows ka auto-brightness).", "mismatch")
            return _w2_ok(f"Brightness {lvl}% kar di (screen ne asal value nahi batayi).")
        if name == "pc_info":
            out = ps_run(
                "$os=Get-CimInstance Win32_OperatingSystem; "
                "$cs=Get-CimInstance Win32_ComputerSystem; "
                "$d=Get-PSDrive C; "
                "$up=(Get-Date)-$os.LastBootUpTime; "
                "$bat=Get-CimInstance Win32_Battery "
                "-ErrorAction SilentlyContinue; "
                "'Model: '+$cs.Model; 'Windows: '+$os.Caption; "
                "'RAM total: '+[math]::Round("
                "$cs.TotalPhysicalMemory/1GB,1)+' GB'; "
                "'C drive free: '+[math]::Round($d.Free/1GB,1)"
                "+' GB'; 'Uptime hours: '+[math]::Round("
                "$up.TotalHours,1); if($bat){'Battery: '"
                "+$bat.EstimatedChargeRemaining+'%'}", 40)
            return out or "PC ki info nahi mil saki."
        if name == "network_info":
            # FIX 2026-12-01: 13s + 'ping fail' (ICMP band) -> Python me tez check
            try:
                import socket, urllib.request as _uq
                _ns = subprocess.run(["netsh", "wlan", "show", "interfaces"], capture_output=True,
                                     text=True, timeout=6, creationflags=0x08000000).stdout
                _ssid = re.search(r"^\s*SSID\s*:\s*(.+)$", _ns, re.M)
                _sig = re.search(r"^\s*Signal\s*:\s*(\d+)%", _ns, re.M)
                try:
                    _s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); _s.connect(("8.8.8.8", 80)); _ip = _s.getsockname()[0]; _s.close()
                except Exception:
                    _ip = "?"
                _t0 = time.time()
                try:
                    _uq.urlopen("http://www.gstatic.com/generate_204", timeout=5).read()
                    _net = f"Internet chal raha hai ({int((time.time() - _t0) * 1000)} ms)."
                except Exception:
                    _net = "Internet NAHI chal raha."
                return _w2_verified((f"WiFi: {_ssid.group(1).strip()}, signal {_sig.group(1)}%. " if _ssid else "WiFi connected nahi. ")
                                    + f"IP {_ip}. " + _net)
            except Exception:
                pass
            out = ps_run(
                "$w=netsh wlan show interfaces | Select-String "
                "'SSID|Signal' | ForEach-Object {$_.Line.Trim()}; "
                "$ip=(Get-NetIPAddress -AddressFamily IPv4 | "
                "Where-Object {$_.IPAddress -notlike '169.*' "
                "-and $_.IPAddress -ne '127.0.0.1'} | "
                "Select-Object -First 1).IPAddress; "
                "$pg=Test-Connection 1.1.1.1 -Count 2 "
                "-ErrorAction SilentlyContinue | "
                "Measure-Object ResponseTime -Average; $w; "
                "'IP: '+$ip; if($pg.Count -gt 0){'Internet "
                "ping ms: '+[math]::Round($pg.Average)}"
                "else{'Internet ping: fail'}", 45)
            return out or "Network ki info nahi mil saki."
        if name == "list_windows":
            out = ps_run(
                "Get-Process | Where-Object {$_.MainWindowTitle} "
                "| ForEach-Object {$_.MainWindowTitle} | "
                "Select-Object -Unique", 20)
            return (_w2_ok("Khuli windows:\n" + out) if out
                    else _w2_fail("Koi window nahi mili.", "not-found"))
        if name in ("focus_window", "close_window"):
            q = (args.get("title") or "").strip().lower()
            if not q:
                return _w2_fail("Window ka naam nahi mila.", "not-found")
            try:
                u = ctypes.windll.user32
                found = []
                _cb_t = ctypes.WINFUNCTYPE(
                    ctypes.c_bool, ctypes.c_void_p,
                    ctypes.c_void_p)

                def _cb(hwnd, _l):
                    if u.IsWindowVisible(hwnd):
                        ln = u.GetWindowTextLengthW(hwnd)
                        if ln:
                            buf = ctypes.create_unicode_buffer(
                                ln + 1)
                            u.GetWindowTextW(hwnd, buf, ln + 1)
                            if q in buf.value.lower():
                                found.append((hwnd, buf.value))
                    return True
                u.EnumWindows(_cb_t(_cb), 0)
            except Exception as e:
                return _w2_fail(f"Windows ki list nahi mili ({e}).", "not-found")
            if not found:
                return _w2_fail(f"'{args.get('title')}' naam ki window nahi mili.", "not-found")
            hwnd, ttl = found[0]
            if name == "focus_window":
                u.SetForegroundWindow(hwnd)
                return _w2_ok(f"'{ttl}' window samne le aya.")
            u.PostMessageW(hwnd, 0x0010, 0, 0)
            return _w2_ok(f"'{ttl}' window band kar di.")
        if name == "empty_recycle_bin":
            if not args.get("confirm"):
                return ("Recycle bin khaali NAHI kiya. Pehle "
                        "User se bol kar haan lo, phir "
                        "confirm=true ke sath call karo.")
            ps_run("Clear-RecycleBin -Force "
                   "-ErrorAction SilentlyContinue", 30)
            return _w2_ok("Recycle bin khaali kar diya.")
        if name == "drag_to":
            # 2026-12-08 (User: "file ek jagah se doosri jagah"): drag-and-drop.
            # Behtar: screen_elements ke NUMBER (from_item/to_item) - theek us cheez ke beech.
            sw, sh = _phys_size()
            items = _UIA_CACHE.get("items") or []

            def _by_name(nm, want_folder):
                """screen_elements ki fehrist me NAAM se cheez (2026-12-09: number me ghalti hoti thi)."""
                if not items or time.time() - _UIA_CACHE.get("at", 0) > 120:
                    raise ValueError("Pehle screen_elements chalao (fehrist purani hai).")
                q = nm.strip().lower()
                exact = [it for it in items if (it.get("name") or "").strip().lower() == q]
                pool = exact or [it for it in items if q in (it.get("name") or "").lower()]
                if not pool:
                    raise ValueError(f"'{nm}' screen par nahi mila - screen_elements dobara dekho.")
                # folder par chhorna ho to pehle navigation-tree/fehrist wali cheez, raasta (breadcrumb) nahi
                pref = ("TreeItem", "ListItem", "DataItem") if want_folder else ("ListItem", "DataItem", "TreeItem")
                pool.sort(key=lambda it: pref.index(it.get("type")) if it.get("type") in pref else 9)
                it = pool[0]
                return (int(it["x"]), int(it["y"])), f"{it.get('type')} '{it.get('name')}'"

            def _pt(item_key, xk, yk):
                nk = "from_name" if item_key == "from_item" else "to_name"
                if str(args.get(nk) or "").strip():
                    return _by_name(str(args.get(nk)), nk == "to_name")
                if args.get(item_key) not in (None, ""):
                    if not items or time.time() - _UIA_CACHE.get("at", 0) > 120:
                        raise ValueError("Pehle screen_elements chalao (number purane hain).")
                    it = items[int(args.get(item_key))]
                    return (int(it["x"]), int(it["y"])), (it.get("name") or it.get("type") or "")
                fx, fy = float(args.get(xk)), float(args.get(yk))
                return (int(fx / 1000.0 * sw), int(fy / 1000.0 * sh)), ""
            try:
                p1, n1 = _pt("from_item", "x1", "y1")
                p2, n2 = _pt("to_item", "x2", "y2")
            except ValueError as e:
                return _w2_fail(str(e), "stale")
            except Exception:
                return _w2_fail("Drag ke liye from_item/to_item (screen_elements number) ya "
                                "x1, y1, x2, y2 (0-1000) chahiye.", "invalid")
            x1, y1 = p1[0] * 1000.0 / sw, p1[1] * 1000.0 / sh
            x2, y2 = p2[0] * 1000.0 / sw, p2[1] * 1000.0 / sh
            _from = _element_at(*p1)
            _mouse_input(p1[0], p1[1], (0x0002,))          # neeche dabao
            time.sleep(0.25)
            for k in range(1, 13):                          # aahista ghaseeto
                _mouse_input(p1[0] + (p2[0] - p1[0]) * k // 12,
                             p1[1] + (p2[1] - p1[1]) * k // 12, ())
            for _j in range(3):                             # target par halki hilchal - drop-zone jaage
                _mouse_input(p2[0] + (2 if _j % 2 else -2), p2[1], ())
                time.sleep(0.15)
            _mouse_input(p2[0], p2[1], ())
            time.sleep(0.35)
            _to = _element_at(*p2) or n2
            _from = _from or n1
            _mouse_input(p2[0], p2[1], (0x0004,))          # chhoro
            _show_pointer(*p2)
            time.sleep(1.0)
            p = _take_screenshot("click")
            r = _w2_ok(f"Drag kiya: ({x1:.0f},{y1:.0f}) {('[' + _from + '] ') if _from else ''}"
                       f"-> ({x2:.0f},{y2:.0f}) {('[' + _to + ']') if _to else ''}. Screen dekh kar tasdeeq karo.")
            if p:
                r += f"[[SCREENSHOT:{p}]]"
            return r
        if name in ("double_click_at", "right_click_at"):
            try:
                fx = float(args.get("x"))
                fy = float(args.get("y"))
            except Exception:
                return _w2_fail("Jagah (x, y) sahi nahi ayi.", "invalid")
            sw, sh = _phys_size()
            _px = int(fx / 1000.0 * sw)
            _py = int(fy / 1000.0 * sh)
            _hit = _element_at(_px, _py)
            if name == "double_click_at":
                _mouse_input(_px, _py, (0x0002, 0x0004, 0x0002, 0x0004))
                lab = "Double click"
            else:
                _click_xy(_px, _py, "right")
                lab = "Right click"
            if _hit:
                lab += f" ({_hit} par)"
            _show_pointer(_px, _py)
            time.sleep(1.0)
            p = _take_screenshot("click")
            r = _w2_ok(f"{lab} kar diya ({fx:.0f}, {fy:.0f}) par.")
            if p:
                r += f"[[SCREENSHOT:{p}]]"
            return r
        if name == "scroll_screen":
            try:
                amt = max(-10, min(10, int(args.get("amount"))))
            except Exception:
                return _w2_fail("Scroll ki miqdar sahi nahi ayi.", "invalid")
            try:
                u = ctypes.windll.user32
                u.SetProcessDPIAware()
                u.mouse_event(0x0800, 0, 0, amt * 120, 0)
            except Exception as e:
                return _w2_fail(f"Scroll nahi ho saka ({e}).", "exception")
            return _w2_ok(f"Screen scroll kar diya ({amt}).")
        if name == "media_control":
            codes = {"play_pause": 0xB3, "next": 0xB0,
                     "prev": 0xB1, "stop": 0xB2, "mute": 0xAD}
            act = (args.get("action") or "").strip().lower()
            if act not in codes:
                return (_w2_fail("Media action samajh nahi aya - "
                        "play_pause, next, prev, stop ya mute.", "invalid"))
            press_key(codes[act])
            return _w2_ok(f"Media {act} kar diya.")
        if name == "get_clipboard":
            out = ps_run("Get-Clipboard -Raw", 15)
            return (_w2_ok("Clipboard par hai: " + out[:1500]) if out
                    else _w2_ok("Clipboard khaali hai."))
        if name == "set_clipboard":
            tx = args.get("text") or ""
            if not tx:
                return _w2_fail("Clipboard ke liye text nahi mila.", "not-found")
            try:
                tmp = BASE / "shared" / "clip-text.txt"
                tmp.write_text(tx, encoding="utf-8")
                ps_run("Set-Clipboard -Value (Get-Content -Raw "
                       f"-Encoding UTF8 '{tmp}')")
                _back = (ps_run("Get-Clipboard -Raw") or "").strip()
                if _back and _back[:40] == tx.strip()[:40]:
                    return _w2_verified("Clipboard par rakh diya - tasdeeq ho gayi.")
                return _w2_fail("Clipboard par rakhne ki koshish ki, lekin wapas parhne par "
                                "wo text nahi mila.", "mismatch")
            except Exception as e:
                return _w2_fail(f"Clipboard nahi ho saka ({e}).", "exception")
        if name == "read_text_file":
            p = _file_root_check(args.get("path") or "")
            if p is None:
                return (_w2_fail("Ye file allowed folders (Desktop, "
                        "Documents, Downloads) se "
                        "bahar hai.", "permission"))
            if not p.exists():
                return _w2_fail("File nahi mili.", "not-found")
            try:
                t = p.read_text(encoding="utf-8",
                                errors="replace")
            except Exception as e:
                return _w2_fail(f"File parhi nahi gayi ({e}).", "exception")
            return _w2_ok(t[:6000] if t else "File khaali hai.")
        if name == "write_text_file":
            p = _file_root_check(args.get("path") or "")
            if p is None:
                return (_w2_fail("Ye jagah allowed folders se bahar "
                        "hai.", "permission"))
            try:
                p.parent.mkdir(parents=True, exist_ok=True)
                mode = "a" if args.get("append") else "w"
                with p.open(mode, encoding="utf-8") as f:
                    f.write(args.get("text") or "")
                return (_w2_verified(f"File likh di "
                        f"({p.stat().st_size} bytes)."))
            except Exception as e:
                return _w2_fail(f"File nahi likh saki ({e}).", "exception")
        if name in ("copy_file", "move_file"):
            s = _file_root_check(args.get("source") or "")
            d = _file_root_check(args.get("destination") or "")
            if s is None or d is None:
                return (_w2_fail("Source ya destination allowed "
                        "folders se bahar hai.", "permission"))
            if not s.exists():
                return _w2_fail("Source file nahi mili.", "not-found")
            try:
                import shutil
                d.parent.mkdir(parents=True, exist_ok=True)
                if name == "copy_file":
                    shutil.copy2(s, d)
                else:
                    shutil.move(str(s), str(d))
                return _w2_verified(f"Ho gaya (VERIFIED: {d.exists()}).")
            except Exception as e:
                return _w2_fail(f"Kaam nahi ho saka ({e}).", "exception")
        if name == "delete_file":
            # Build F (User ka faisla): bare naam pehle resolve
            # karo - Desktop/Documents/Downloads me khud
            # dhoondho, poora rasta batao, phir haan wala gate.
            _rawp = (args.get("path") or "").strip()
            p = _file_root_check(_rawp)
            _bare = (_rawp and "/" not in _rawp
                     and "\\" not in _rawp and ":" not in _rawp)
            _found_note = ""
            if _bare and p is not None and not p.exists():
                _st, _pl = _resolve_bare_name(_rawp)
                if _st in ("one", "close-one"):
                    p = _pl
                    _found_note = (
                        f"Naam se ye mila hai: {p}. ")
                elif _st == "many":
                    _lst = ", ".join(str(x) for x in _pl)
                    return _w2_fail(
                        "Is naam se ek se zyada jagah mila: "
                        + _lst + ". User se poochho ke kaun sa "
                        "wala - guess karke delete mat karo.",
                        "ambiguous")
            if not args.get("confirm"):
                if _found_note:
                    return (_found_note
                            + "Delete NAHI kiya. Ye poora rasta "
                              "User ko bol kar sunao aur haan lo, "
                              "phir confirm=true ke sath ISI "
                              "poore raste par dobara call karo.")
                return ("Delete NAHI kiya. Pehle User se bol "
                        "kar haan lo, phir confirm=true ke "
                        "sath call karo.")
            if p is None:
                return _w2_fail("Ye file allowed jagah se bahar hai.", "permission")
            sh = _shell()
            if sh is not None and sh.is_drive_root(p):
                return _w2_fail("Poori drive delete karne ki ijazat nahi hai.", "permission")
            if not p.exists():
                # Build D: qareebi naam tajweez - bola hua naam
                # aksar asal naam se thora alag hota hai
                # (mas. "New folder 2" vs "New folder (2)").
                hint = ""
                try:
                    import difflib
                    sibs = [c.name for c in p.parent.iterdir()]
                    close = difflib.get_close_matches(
                        p.name, sibs, n=3, cutoff=0.5)
                    if close:
                        hint = (" Qareebi naam ye hain: "
                                + ", ".join(close)
                                + ". User se pooch kar sahi naam "
                                  "se dobara call karo.")
                except Exception:
                    pass
                return _w2_fail("File nahi mili." + hint, "not-found")
            esc = str(p).replace("'", "''")
            _del_fn = ("DeleteDirectory" if p.is_dir()
                       else "DeleteFile")
            ps_run("Add-Type -AssemblyName "
                   "Microsoft.VisualBasic; "
                   "[Microsoft.VisualBasic.FileIO.FileSystem]"
                   f"::{_del_fn}('{esc}','OnlyErrorDialogs',"
                   "'SendToRecycleBin')", 25)
            if p.exists():
                return _w2_fail("File ab bhi mojood hai - delete "
                                "nahi hui.", "io")
            return _w2_ok("File recycle bin me bhej di.")
        if name == "zip_folder":
            p = _file_root_check(args.get("path") or "")
            if p is None or not p.is_dir():
                return _w2_fail("Folder nahi mila (ya allowed se bahar).", "not-found")
            try:
                import shutil
                out = shutil.make_archive(
                    str(p), "zip", root_dir=str(p.parent),
                    base_dir=p.name)
                return (_w2_verified(f"Zip ban gayi: {Path(out).name} "
                        f"(VERIFIED: {Path(out).exists()})."))
            except Exception as e:
                return _w2_fail(f"Zip nahi ban saki ({e}).", "exception")
        if name == "unzip_file":
            p = _file_root_check(args.get("path") or "")
            if p is None or not p.exists():
                return _w2_fail("Zip file nahi mili.", "not-found")
            try:
                import shutil
                dest = p.with_name(p.stem + "_extracted")
                shutil.unpack_archive(str(p), str(dest))
                return (_w2_verified(f"Zip khol di "
                        f"(folder exists: {dest.exists()})."))
            except Exception as e:
                return _w2_fail(f"Zip nahi khul saki ({e}).", "exception")
        if name == "read_webpage":
            url = (args.get("url") or "").strip()
            if not url.startswith("http"):
                return _w2_fail("Sahi URL nahi mila.", "not-found")
            try:
                import html as _html
                import re as _re
                import urllib.request
                req = urllib.request.Request(
                    url, headers={"User-Agent": "Mozilla/5.0"})
                with _urlopen2(
                        req, timeout=25) as r:
                    raw = r.read().decode("utf-8", "replace")
                raw = _re.sub(
                    r"<script\b[^>]*>.*?</script>|<style\b[^>]*>.*?</style>",
                    " ", raw, flags=_re.S | _re.I)
                txt = _re.sub(r"<[^>]+>", " ", raw)
                txt = _html.unescape(txt)
                txt = _re.sub(r"\s+", " ", txt).strip()
                return (_w2_ok(txt[:5000]) if txt
                        else _w2_fail("Page se text nahi mila.", "empty"))
            except Exception as e:
                return _w2_fail(f"Page khul nahi saka ({e}).", "exception")
        if name == "download_file":
            url = (args.get("url") or "").strip()
            if not url.startswith("http"):
                return _w2_fail("Sahi URL nahi mila.", "not-found")
            try:
                import urllib.request
                nm = (args.get("name") or "").strip()
                if not nm:
                    nm = (url.split("/")[-1].split("?")[0]
                          or "download.bin")
                nm = "".join(c for c in nm
                             if c not in '\\/:*?"<>|')
                dest = _known_folder("Downloads") / nm
                req = urllib.request.Request(
                    url, headers={"User-Agent": "Mozilla/5.0"})
                with _urlopen2(
                        req, timeout=60) as r:
                    data = r.read()
                dest.write_bytes(data)
                if dest.exists() and dest.stat().st_size == len(data) and len(data) > 0:
                    return (_w2_verified(f"Download ho gayi: {nm} "
                            f"({len(data)//1024} KB, Downloads me) - file disk par hai."))
                return _w2_fail("Download to hui lekin file disk par sahi nahi mili.", "error")
            except Exception as e:
                return _w2_fail(f"Download nahi ho saki ({e}).", "exception")
        if name == "set_wallpaper":
            src = (args.get("source") or "").strip()
            try:
                if src.startswith("http"):
                    import urllib.request
                    wp = BASE / "shared" / "wallpaper.jpg"
                    req = urllib.request.Request(
                        src, headers={"User-Agent":
                                      "Mozilla/5.0"})
                    with _urlopen2(
                            req, timeout=40) as r:
                        wp.write_bytes(r.read())
                    path = str(wp)
                else:
                    p = _file_root_check(src)
                    if p is None:
                        # System ke default wallpapers sandbox
                        # se bahar hain - sirf C:\Windows\Web ke
                        # andar ki file ko ijazat (audit fix).
                        try:
                            _cand = Path(src)
                            _web = Path(r"C:\Windows\Web")
                            if (_cand.is_file() and _web in
                                    _cand.resolve().parents):
                                p = _cand.resolve()
                        except Exception:
                            pass
                    if p is None or not p.exists():
                        return _w2_fail("Wallpaper ki file nahi mili.", "not-found")
                    path = str(p)
                ctypes.windll.user32.SystemParametersInfoW(
                    20, 0, path, 3)
                return _w2_ok("Wallpaper badal diya.")
            except Exception as e:
                return _w2_fail(f"Wallpaper nahi badla ({e}).", "exception")
        if name == "email_compose":
            to = (args.get("to") or "").strip()
            if not to:
                return _w2_fail("Email ka pata (to) nahi mila.", "not-found")
            try:
                from urllib.parse import quote
                url = ("https://mail.google.com/mail/?view=cm"
                       "&fs=1&to=" + quote(to)
                       + "&su=" + quote(
                           args.get("subject") or "")
                       + "&body=" + quote(
                           args.get("body") or ""))
                _open_url_ctx(url)
                return (_w2_ok("Gmail compose khol diya hai. Send "
                        "User khud dabayenge."))
            except Exception as e:
                return _w2_fail(f"Compose nahi khula ({e}).", "exception")
        if name == "muse":
            act = (args.get("action") or "ask").lower()
            m = _muse()
            if act == "status":
                st = m.status()
                if not st.get("open"):
                    return _w2_ok("Muse ka browser abhi band hai (pehle sawal par khud khul jayega).")
                return _w2_verified("Muse: " + ("login hai" if st.get("logged_in") else "LOGIN NAHI - User Muse tab me login kare")
                                    + (", abhi baat chal rahi hai" if st.get("busy") else ""))
            if act == "open":
                ok, out = m.open_muse()
                try:
                    ui_push({"type": "ui_view", "view": "vMuse"})
                except Exception:
                    pass
                return _w2_ok("Muse tab khol diya." if ok else "Muse nahi khula: " + out[:150])
            text = (args.get("text") or args.get("question") or args.get("goal") or "").strip()
            if not text:
                return _w2_fail("Muse se kya poochna/banwana hai? text do.", "invalid")
            if m.status().get("busy"):
                return _w2_fail("Muse se pehle wali baat abhi chal rahi hai - thoda ruko.", "busy")
            kind = "project" if act == "project" else "ask"
            threading.Thread(target=_muse_job, args=(kind, text, "margus"), daemon=True).start()
            return _w2_ok(("Project shuru: pehle research, phir Muse se plan aur code - kuch minute lagenge. "
                           if kind == "project" else "Muse se poocha ja raha hai. ")
                          + "Natija system note me aayega; User ko bas itna bolo ke shuru ho gaya.")
        if name == "do_task":
            act = (args.get("action") or "start").lower()
            st = DOER_STATE
            if act == "status":
                d = st.get("doer")
                if not d or d.status in ("idle",):
                    return _w2_ok("Abhi koi kaam nahi chal raha.")
                last = "; ".join(f"{s['tool']}" for s in d.steps[-5:])
                return _w2_verified(f"Kaam '{st.get('goal', '')[:80]}': {d.status}, {len(d.steps)} qadam. Aakhri: {last}")
            if act == "stop":
                d = st.get("doer")
                if d:
                    d.stop = True
                return _w2_verified("Kaam rok diya.")
            goal = (args.get("goal") or "").strip()
            if not goal:
                return _w2_fail("Kya kaam karna hai? goal do.", "invalid")
            if not args.get("_routed"):
                _rt, _why = _route_job(goal, "doer")
                if _rt == "hermes":
                    _diary_add(f"ROUTER: do_task -> Hermes ({_why}): {goal[:70]}")
                    return _live_tool_exec_raw("hermes_task", {"task": goal, "_routed": True}) + \
                        f" || ROUTER: ye kaam Hermes ko gaya ({_why}). User ko yahi batao."
                if _rt == "chain":
                    _diary_add(f"ROUTER: chain ({_why}): {goal[:70]}")
                    HERMES_CHAIN["doer_goal"] = goal
                    return _live_tool_exec_raw("hermes_task", {"task": "Sirf sochne/likhne wala hissa karo (screen "
                                                               "wala hissa Doer karega): " + goal, "_routed": True}) + \
                        f" || ROUTER: pehle Hermes likhega, phir Doer screen par lagayega ({_why}). User ko yahi batao."
            _qn = len(DOER_QUEUE)
            _e = _doer_start(goal)
            if _e:
                return _w2_fail(_e + " do_task(action=stop) se roko ya intezar karo.", "busy")
            if len(DOER_QUEUE) > _qn:
                return _w2_ok(f"Pehle ek kaam chal raha hai, is liye ye LINE me laga diya (number {len(DOER_QUEUE)}) - "
                              "pehla khatam hote hi khud shuru hoga. User ko yahi sach batao.")
            return _w2_ok(f"Kaam shuru kar diya: '{goal[:100]}'. Main khud karta rahunga aur khatam hone par "
                          "bataunga - User ko bas itna bolo ke shuru ho gaya. Beech me screen par kuch mat karo.")
        if name == "app_know":
            app = (args.get("app") or "").strip()
            if not app:
                return _w2_fail("Kaun si app/website? app do.", "invalid")
            k = _mind().app_know(BASE, app, args.get("task") or "")
            return _w2_verified(k) if k else _w2_ok(
                f"'{app}' ke baare me abhi koi seekha hua tareeqa nahi. screen_elements se dekh kar kaam karo, "
                "kamyab ho jao to learn_how se tareeqa yaad kar lo.")
        if name == "learn_how":
            return _w2_verified(_mind().learn(args.get("app"), args.get("task"), args.get("steps"),
                                              source="margus"))
        if name == "self_review":
            if (args.get("action") or "run").lower() == "last":
                fs = sorted((BASE / "shared").glob("self-review-*.md"))
                if not fs:
                    return _w2_ok("Abhi tak koi parakh nahi hui - action=run chalao.")
                t = fs[-1].read_text(encoding="utf-8")
                return _w2_verified(t[:3500])
            r = _mind().self_review(BASE, int(args.get("days") or 3))
            return _w2_verified(f"Apni parakh ho gayi: {r['summary']} | {r['count']} masle: {r['top']}. "
                                f"Poori report: {r['file']}")
        if name == "find_files":
            _fm = _load_sibling("margus_files")
            q = (args.get("query") or "").strip()
            if not q:
                return _w2_fail("Kya dhoondna hai? query do.", "invalid")
            hits = _fm.search(BASE, q, int(args.get("limit") or 6))
            st = _fm.stats(BASE)
            if not hits:
                return _w2_verified(f"'{q}' kisi file me nahi mila ({st['files']} files ka index"
                                    + ("" if st["files"] else " - abhi ban raha hai, 3 minute baad poochho")
                                    + ("" if st["pdf"] else "; PDF ke andar ka text abhi index nahi hota, sirf naam")
                                    + ").")
            lines = [f"{i + 1}. {h['path']}" + (f" ({h['part']})" if h["part"] else "")
                     + f" - {h['date']}" + (f"\n   \u201c{h['snippet']}\u201d" if h["snippet"] else "")
                     for i, h in enumerate(hits)]
            return _w2_verified(f"'{q}' in files me mila:\n" + "\n".join(lines)
                                + "\nKholne ke liye open_file/run_powershell (Start-Process) me poora rasta do.")
        if name == "memory_review":
            _rm = _load_sibling("margus_reflect")
            act = (args.get("action") or "day").lower()
            if act == "projects":
                pr = _rm.projects()
                if not pr:
                    return _w2_verified("Abhi koi chalu project yaad me nahi.")
                return _w2_verified("Chalu projects: " + " | ".join(
                    f"{p['name']}: {p['status']}" + (f" (agla: {p['next']})" if p["next"] else "") for p in pr))
            if act == "project_set":
                nm = (args.get("name") or "").strip()
                if not nm:
                    return _w2_fail("Project ka naam do.", "invalid")
                nm = _rm.project_set(nm, args.get("status") or "", args.get("next") or "")
                return _w2_verified(f"Project '{nm}' ka haal yaad kar liya.")
            if act == "project_done":
                nm = _rm.project_done(args.get("name") or "")
                return _w2_verified(f"'{nm}' mukammal mark kar diya.") if nm else _w2_fail(
                    "Ye project yaad me nahi mila.", "not-found")
            if act == "reflect":
                k = _mkey()
                d = _rm.parse_day(args.get("day") or "aaj")
                return _w2_verified(_rm.reflect_day(k, d, force=True))
            d = _rm.parse_day(args.get("day") or "kal")
            line = _rm.day_line(d)
            if not line:
                try:
                    k = _mkey()
                    _rm.reflect_day(k, d, force=True)
                    line = _rm.day_line(d)
                except Exception:
                    line = None
            return _w2_verified(f"{d.isoformat()}: {line}" if line else
                                f"{d.isoformat()} ki koi khaas baat yaad me nahi (us din baatein bohat kam thin).")
        if name == "alerts":
            _wm = _load_sibling("margus_watch")
            act = (args.get("action") or "status").lower()
            if act in ("quiet", "chup", "dnd"):
                try:
                    mins = int(float(args.get("minutes") or 60))
                except Exception:
                    mins = 60
                until = _wm.set_quiet(BASE, mins)
                return _w2_verified(f"Theek - {datetime.fromtimestamp(until).strftime('%I:%M %p')} tak "
                                    "sirf urgent baat bolunga; baqi baad me ek sath sunaunga.")
            if act in ("resume", "wapas"):
                _wm.set_quiet(BASE, 0)
                return _w2_verified("Quiet mode khatam - ab zaroori baatein khud bataunga.")
            if act in ("off", "band"):
                _wm.set_enabled(BASE, False)
                return _w2_verified("Khud bolna band kar diya. 'alerts on' se wapas chalu hoga.")
            if act in ("on", "chalu"):
                _wm.set_enabled(BASE, True)
                return _w2_verified("Khud bolna chalu kar diya.")
            return _w2_verified(_wm.status_line(BASE))
        if name == "mouse":
            act = (args.get("action") or "where").lower()
            sw, sh = _phys_size()
            if act == "move":
                try:
                    fx, fy = float(args.get("x")), float(args.get("y"))
                except Exception:
                    return _w2_fail("Jagah (x, y) 0-1000 me do.", "invalid")
                _mouse_input(fx / 1000.0 * sw, fy / 1000.0 * sh, ())
                time.sleep(0.15)
            cx, cy = _cursor_px()
            nx, ny = round(cx * 1000 / sw), round(cy * 1000 / sh)
            hit = _element_at(cx, cy)
            return _w2_verified(f"Mouse abhi ({nx}, {ny}) par hai [0-1000 scale; asal pixel {cx},{cy} "
                                f"of {sw}x{sh}]" + (f", neeche {hit} hai." if hit else "."))
        if name == "self_check":
            return _self_check()
        if name == "send_to_app":
            return _send_to_app(args.get("app") or "", args.get("text") or "",
                                send=bool(args.get("send")), confirm=bool(args.get("confirm")))
        if name == "laptop_map":
            return _laptop_answer(args.get("query") or "")
        if name == "web_agent":
            act = (args.get("action") or "").strip().lower()
            tgt = (args.get("target") or args.get("url") or "").strip()
            tx = args.get("text") or ""
            if act == "open":
                if not tgt:
                    return _w2_fail("Kaunsi website? (target me URL do)", "invalid")
                if not tgt.startswith(("http://", "https://")):
                    tgt = "https://" + tgt
                ok, out = _agent_browser(["open", tgt], timeout=60)
                if not ok:
                    return _w2_fail("Page nahi khula: " + out[:300], "error")
                ok2, snap = _agent_browser(["snapshot", "-i"])
                return _w2_verified("Khul gaya: " + out[:200] + "\nPage ke hisse (ref se click/fill karo):\n" + snap[:3000])
            cmds = {
                "snapshot": ["snapshot", "-i"],
                "click": ["click", tgt],
                "fill": ["fill", tgt, tx],
                "type": ["type", tgt, tx],
                "press": ["press", tgt or tx or "Enter"],
                "text": ["get", "text", tgt or "body"],
                "title": ["get", "title"],
                "url": ["get", "url"],
                "back": ["back"],
                "scroll": ["scroll", tgt or "down", tx or "800"],
                "close": ["close"],
            }
            if act == "screenshot":
                shot = BASE / "shared" / "screenshots" / "web.png"
                shot.parent.mkdir(parents=True, exist_ok=True)
                ok, out = _agent_browser(["screenshot", str(shot)])
                if ok and shot.exists():
                    import base64 as _b64
                    b = shot.with_suffix(".b64")
                    b.write_text(_b64.b64encode(shot.read_bytes()).decode(), encoding="ascii")
                    return _w2_ok("Browser page ki tasveer tumhe bhej di." + f"[[SCREENSHOT:{b}]]")
                return _w2_fail("Tasveer nahi bani: " + out[:200], "error")
            if act not in cmds:
                return _w2_fail("Action samajh nahi aya (open/snapshot/click/fill/type/press/text/"
                                "screenshot/back/scroll/close).", "invalid")
            if act in ("click", "fill", "type") and not tgt:
                return _w2_fail("Kis hisse par? target me @e1 jaisa ref do (pehle snapshot).", "invalid")
            ok, out = _agent_browser(cmds[act])
            if not ok:
                return _w2_fail("Browser: " + out[:400], "error")
            if act in ("click", "fill", "type", "press", "back"):
                ok2, snap = _agent_browser(["snapshot", "-i"])
                return _w2_verified((out[:200] or "Ho gaya.") + "\nAb page par:\n" + snap[:2500])
            return _w2_ok(out[:4000] or "Ho gaya.")
        if name == "screen_elements":
            try:
                title, items = _uia_scan()
                if len(items) <= 6:
                    # Chromium apps (Chrome/Edge/Claude/ChatGPT) pehli dafa poochhne
                    # par apna andar ka tree kholti hain - thoda ruk kar dobara
                    time.sleep(1.2)
                    title, items = _uia_scan()
            except Exception as e:
                return _w2_fail(f"Window ke hisse nahi parh saka ({e}).", "exception")
            if not items:
                return _w2_fail("Is window me koi button/box nazar nahi aaya - "
                                "look_screen se dekh kar click_at istemal karo.", "empty")
            _UIA_CACHE.update(items=items, at=time.time(), win=title)
            try:
                _mind().note_app(title, items)
            except Exception:
                pass
            lines = [f"{i}. [{it['type']}] {it['name'] or '(khali box)'}" for i, it in enumerate(items)]
            _shot = ""
            try:
                _shot = _take_screenshot("marks", marks=items)
            except Exception:
                _shot = ""
            return _w2_verified(f"Window: {title}\n" + "\n".join(lines)
                                + "\nIstemal: use_element(index, action=click|type|focus, text). "
                                "Saath wali tasveer me har cheez par rangeen dabba aur WAHI number hai - "
                                "jo cheez chahiye us ka number tasveer se parho, andaza mat lagao."
                                + (f"[[SCREENSHOT:{_shot}]]" if _shot else ""))
        if name == "use_element":
            items = _UIA_CACHE.get("items") or []
            if not items or time.time() - _UIA_CACHE.get("at", 0) > 120:
                return _w2_fail("Pehle screen_elements chalao (fehrist purani ya khali hai).", "stale")
            try:
                idx = int(args.get("index"))
                it = items[idx]
            except Exception:
                return _w2_fail("Ye number fehrist me nahi hai.", "invalid")
            act = (args.get("action") or "click").lower()
            tx = args.get("text") or ""
            nm_low = (it["name"] or "").lower()
            if act == "click" and any(w in nm_low for w in _RISKY_WORDS) and not args.get("confirm"):
                return ("Ruko - ye khatarnak class (send) ka tool hai. "
                        f"'{it['name']}' dabane se kuch bheja/badla jayega. "
                        "Pehle User se bol kar haan lo, phir "
                        "confirm=true ke sath chalao.")
            c = it["c"]
            try:
                if act in ("click", "focus"):
                    try:
                        c.SetFocus()
                    except Exception:
                        pass
                    if act == "click":
                        try:
                            c.Click(simulateMove=False, waitTime=0.3)
                        except Exception:
                            _click_xy(it["x"], it["y"])
                    return _w2_ok(f"'{it['name'] or it['type']}' par {'click kiya' if act == 'click' else 'focus kiya'}. "
                                  "Screen dekh kar tasdeeq karo.")
                if act == "type":
                    if not tx:
                        return _w2_fail("Likhne ke liye text nahi mila.", "invalid")
                    try:
                        c.SetFocus()
                    except Exception:
                        pass
                    c.Click(simulateMove=False, waitTime=0.2)
                    _paste_via_clipboard(tx)
                    time.sleep(0.4)
                    got = ""
                    try:
                        got = c.GetValuePattern().Value or ""
                    except Exception:
                        try:
                            got = c.Name or ""
                        except Exception:
                            got = ""
                    if tx.strip()[:20] and tx.strip()[:20] in got:
                        return _w2_verified(f"'{it['name'] or it['type']}' me likh diya - tasdeeq ho gayi. "
                                            "(Bhejna abhi baqi - User ki haan ke baad.)")
                    return _w2_ok(f"'{it['name'] or it['type']}' me paste kar diya. "
                                  "Box ne apna text nahi bataya - screen dekh kar tasdeeq karo.")
                return _w2_fail("Action samajh nahi aya (click/type/focus).", "invalid")
            except Exception as e:
                return _w2_fail(f"Is hisse par kaam nahi ho saka ({e}).", "exception")
        if name == "screen_view":
            # SCREEN EYE 2026-11-29: live_mode ka screen loop file dekhta hai;
            # asal halat (screen-state.txt) ki tasdeeq ke baad hi OK.
            act = (args.get("action") or "").lower()
            _sf = BASE / "shared" / "screen-on.txt"
            _ss = BASE / "shared" / "screen-state.txt"
            if act in ("off", "band", "stop"):
                try:
                    _sf.unlink(missing_ok=True)
                except Exception:
                    pass
                ui_push({"type": "screen_state", "on": False})
                return _w2_ok("Screen dekhna band kar diya.")
            if act in ("on", "start", "kholo"):
                try:
                    _ss.unlink(missing_ok=True)
                    _sf.write_text("on", encoding="utf-8")
                except Exception:
                    pass
                _st = ""
                for _ in range(20):
                    time.sleep(0.2)
                    try:
                        _st = _ss.read_text(encoding="utf-8").strip()
                    except Exception:
                        _st = ""
                    if _st in ("on", "error"):
                        break
                if _st == "on":
                    ui_push({"type": "screen_state", "on": True})
                    return _w2_verified("Screen live ho gayi - ab main "
                                        "aap ki screen dekh raha hun.")
                try:
                    _sf.unlink(missing_ok=True)
                except Exception:
                    pass
                return _w2_fail("Screen live nahi ho saki - awaaz wala "
                                "hissa shayad chal nahi raha.", "timeout")
            return _w2_fail("Screen ka action samajh nahi aya (on/off).", "invalid")
        if name == "camera_control":
            act = (args.get("action") or "").lower()
            if act == "off":
                try:
                    CAM_OFF_FILE.write_text("off",
                                            encoding="utf-8")
                except Exception:
                    pass
                return (_w2_ok("Camera band kar diya hai. Ab main "
                        "kuch nahi dekh raha."))
            if act == "on":
                # CAMERA FIX 2026-11-29: pehle sirf file mita kar OK
                # bol deta tha. Ab camera loop ki asal halat
                # (shared\camera-state.txt) ka 5s intezaar - sach bolo.
                _cs = BASE / "shared" / "camera-state.txt"
                if (BASE / "shared" / "gesture-on.txt").exists():
                    return _w2_fail(
                        "Camera abhi GESTURE control ke paas hai. "
                        "Pehle screen par GESTURE band karo, phir "
                        "camera khulega.", "gesture")
                try:
                    _cs.unlink(missing_ok=True)
                    CAM_OFF_FILE.unlink(missing_ok=True)
                except Exception:
                    pass
                _st = ""
                for _ in range(25):
                    time.sleep(0.2)
                    try:
                        _st = _cs.read_text(encoding="utf-8").strip()
                    except Exception:
                        _st = ""
                    if _st in ("on", "nocam", "nocv"):
                        break
                if _st == "on":
                    return _w2_verified("Camera khul gaya hai - tasdeeq "
                                        "ho gayi. Ab main dekh sakta hun.")
                if _st == "nocam":
                    return _w2_fail("Camera khul nahi raha - koi aur "
                                    "app camera istemal kar rahi ho "
                                    "sakti hai, ya camera laga nahi.",
                                    "nocam")
                if _st == "nocv":
                    return _w2_fail("Camera ka hissa (OpenCV) is build "
                                    "me nahi mila.", "nocv")
                return _w2_fail("Camera ka hukm de diya, lekin 5 "
                                "second me camera ki tasdeeq nahi aayi "
                                "- awaaz wala hissa shayad chal nahi "
                                "raha.", "timeout")
            return _w2_fail("Camera ka action samajh nahi aya (on/off).", "invalid")
        if name == "mic_mute":
            m = args.get("muted")
            if m is True or str(m).lower() in (
                    "true", "on", "mute", "band"):
                try:
                    LIVE_MUTE_FILE.write_text(
                        "mute", encoding="utf-8")
                except Exception:
                    pass
                return (_w2_ok("Mic mute kar diya hai. Wapas kholne "
                        "ke liye settings ka button ya chat "
                        "box use karna hoga, kyunki ab main "
                        "sun nahi raha."))
            try:
                LIVE_MUTE_FILE.unlink(missing_ok=True)
            except Exception:
                pass
            return _w2_ok("Mic khol diya hai. Ab main sun raha hun.")
        if name == "wifi_control":
            act = (args.get("action") or "status").lower()
            try:
                if act == "status":
                    r = subprocess.run(
                        ["netsh", "wlan", "show", "interfaces"],
                        capture_output=True, text=True,
                        timeout=20)
                    out = r.stdout or ""
                    st = ""
                    ssid = ""
                    for ln in out.splitlines():
                        if "State" in ln and ":" in ln:
                            st = ln.split(":", 1)[1].strip()
                        if "SSID" in ln and "BSSID" not in ln \
                                and ":" in ln:
                            ssid = ln.split(":", 1)[1].strip()
                    if st:
                        return (_w2_ok(f"WiFi ki halat: {st}"
                                + (f", network: {ssid}"
                                   if ssid else "")
                                + "."))
                    return _w2_fail("WiFi ki info nahi mili.", "not-found")
                if act in ("on", "off"):
                    res = _radio_tool("WiFi", "WiFi", act)
                    if act == "on" and "[[VERIFIED]]" in res:
                        time.sleep(4)
                        res += " " + _wifi_status_line()
                    return res
                if act == "disconnect":
                    subprocess.run(
                        ["netsh", "wlan", "disconnect"],
                        capture_output=True, timeout=20)
                    return (_w2_ok("WiFi ka connection kaat diya "
                            "hai."))
                if act == "on":
                    r = subprocess.run(
                        ["netsh", "wlan", "show", "profiles"],
                        capture_output=True, text=True,
                        timeout=20)
                    prof = ""
                    for ln in (r.stdout or "").splitlines():
                        if "Profile" in ln and ":" in ln:
                            prof = ln.split(
                                ":", 1)[1].strip()
                            break
                    if prof:
                        subprocess.run(
                            ["netsh", "wlan", "connect",
                             f"name={prof}"],
                            capture_output=True, timeout=20)
                        return (_w2_ok(f"WiFi se jodne ki koshish "
                                f"kar di hai: {prof}."))
                    return (_w2_fail("Koi saved WiFi profile nahi "
                            "mila.", "not-found"))
            except Exception as e:
                return _w2_fail(f"WiFi me masla aya: {e}", "exception")
            return _w2_fail("WiFi ka action samajh nahi aya.", "invalid")
        if name == "bluetooth_control":
            act = (args.get("action") or "status").lower()
            try:
                if act == "status":
                    out = ps_run(
                        "(Get-Service bthserv).Status")
                    dev = ps_run(
                        "(Get-PnpDevice -Class Bluetooth "
                        "-Status OK | Measure-Object).Count")
                    return (_w2_ok(f"Bluetooth service: {out}. "
                            f"Jude hue Bluetooth devices: "
                            f"{dev}."))
                if act in ("on", "off"):
                    return _radio_tool("Bluetooth", "Bluetooth", act)
                subprocess.run(
                    ["cmd", "/c", "start",
                     "ms-settings:bluetooth"],
                    capture_output=True, timeout=15)
                return (_w2_ok("Bluetooth on/off ka switch Windows "
                        "Settings me hota hai - maine wo "
                        "page khol diya hai, wahan se on/off "
                        "kar do."))
            except Exception as e:
                return _w2_fail(f"Bluetooth me masla aya: {e}", "exception")
        if name == "google_connect":
            mg = _load_sibling("margus_google")
            if mg is None:
                return _w2_fail("Google module nahi mila.", "not-found")
            try:
                return _w2_ok(mg.connect())
            except mg.GoogleError as e:
                return _w2_fail(str(e), "google")
            except Exception as e:
                return _w2_fail(f"Google connect me masla: {e}", "exception")
        if name == "send_email":
            if args.get("confirm") is not True:
                return ("Ruko - pehle User ko receiver aur "
                        "subject bol kar sunao aur haan lo. Bina "
                        "confirm ke email NAHI bhej sakta.")
            mg = _load_sibling("margus_google")
            if mg is None:
                return _w2_fail("Google module nahi mila.", "not-found")
            try:
                return _w2_ok(mg.send_email(args.get("to") or "",
                                            args.get("subject") or "",
                                            args.get("body") or ""))
            except mg.GoogleError as e:
                return _w2_fail(str(e), "google")
            except Exception as e:
                return _w2_fail(f"Email nahi gayi ({e}).", "exception")
        if name == "read_email":
            mg = _load_sibling("margus_google")
            if mg is None:
                return _w2_fail("Google module nahi mila.", "not-found")
            try:
                num = args.get("number")
                if num:
                    return _w2_ok(mg.read_email(num))
                return _w2_ok(mg.list_email(
                    args.get("query") or "",
                    int(args.get("max_results") or 8)))
            except mg.GoogleError as e:
                return _w2_fail(str(e), "google")
            except Exception as e:
                return _w2_fail(f"Email parhne me masla: {e}", "exception")
        if name == "calendar_list":
            mg = _load_sibling("margus_google")
            if mg is None:
                return _w2_fail("Google module nahi mila.", "not-found")
            try:
                return _w2_ok(mg.list_events(
                    int(args.get("days") or 7),
                    int(args.get("max_results") or 10)))
            except mg.GoogleError as e:
                return _w2_fail(str(e), "google")
            except Exception as e:
                return _w2_fail(f"Calendar dekhne me masla: {e}", "exception")
        if name == "calendar_create":
            mg = _load_sibling("margus_google")
            if mg is None:
                return _w2_fail("Google module nahi mila.", "not-found")
            try:
                return _w2_ok(mg.create_event(
                    args.get("summary") or "",
                    args.get("start") or "",
                    args.get("end") or "",
                    args.get("description") or "",
                    args.get("location") or ""))
            except mg.GoogleError as e:
                return _w2_fail(str(e), "google")
            except Exception as e:
                return _w2_fail(f"Event nahi bana ({e}).", "exception")
        if name == "power_plan":
            act = (args.get("action") or "status").lower()
            try:
                plans = {
                    "balanced": "381b4222-f694-41f0-9685-"
                                "ff5bb260df2e",
                    "performance": "8c5e7fda-e8bf-4a96-9a85-"
                                   "a6e23a8c635c",
                    "saver": "a1841308-3541-4fab-bc81-"
                             "f71556f20b4a"}
                if act in plans:
                    subprocess.run(
                        ["powercfg", "/setactive", plans[act]],
                        capture_output=True, timeout=20)
                    out = ps_run("powercfg /getactivescheme")
                    if plans[act].split("-")[0] in (
                            out or "").lower() or act in (
                            out or "").lower():
                        return (_w2_ok(f"Power plan badal diya hai: "
                                f"{act}."))
                    return (_w2_ok(f"Power plan {act} set karne ki "
                            f"koshish kar di hai."))
                out = ps_run("powercfg /getactivescheme")
                return (_w2_ok("Abhi wala power plan: "
                        + (out or "pata nahi chala")
                        + ". Badalne ke liye balanced, "
                        "performance ya saver bolo."))
            except Exception as e:
                return _w2_fail(f"Power plan me masla: {e}", "exception")
        if name == "screen_timeout":
            act = (args.get("action") or "status").lower()
            try:
                if act == "set":
                    mins = int(args.get("minutes") or 0)
                    if mins < 0:
                        mins = 0
                    subprocess.run(
                        ["powercfg", "/change",
                         "monitor-timeout-ac", str(mins)],
                        capture_output=True, timeout=20)
                    if mins == 0:
                        return (_w2_ok("Screen timeout band kar "
                                "diya hai - screen khud band "
                                "nahi hogi (bijli par)."))
                    return (_w2_ok(f"Screen timeout set kar diya "
                            f"hai: {mins} minute (bijli par)."))
                hx = ps_run(
                    "$l = powercfg /query SCHEME_CURRENT "
                    "SUB_VIDEO VIDEOIDLE | Select-String "
                    "'AC Power Setting Index'; if ($l) { "
                    "(($l.Line -split '0x')[-1]).Trim() }", 25)
                if hx:
                    try:
                        secs = int(hx, 16)
                    except Exception:
                        secs = -1
                    if secs == 0:
                        return (_w2_ok("Screen timeout abhi band "
                                "hai (screen khud band nahi "
                                "hoti, bijli par)."))
                    if secs > 0:
                        return (_w2_ok(f"Screen timeout abhi "
                                f"{round(secs / 60, 1)} "
                                f"minute hai (bijli par). "
                                f"Badalne ke liye set + "
                                f"minutes bolo."))
                return _w2_fail("Screen timeout ki info nahi mili.", "not-found")
            except Exception as e:
                return _w2_fail(f"Screen timeout me masla: {e}", "exception")
        if name == "touchpad_control":
            act = (args.get("action") or "status").lower()
            key = (r"HKCU:\Software\Microsoft\Windows"
                   r"\CurrentVersion\PrecisionTouchPad"
                   r"\Status")
            try:
                if act == "status":
                    v = ps_run("(Get-ItemProperty '" + key
                               + "').Enabled")
                    if v == "1":
                        return _w2_ok("Touchpad abhi ON hai.")
                    if v == "0":
                        return _w2_ok("Touchpad abhi OFF hai.")
                    return _w2_fail("Touchpad ki halat nahi mili.", "not-found")
                if act in ("on", "off"):
                    val = "1" if act == "on" else "0"
                    ps_run("Set-ItemProperty '" + key
                           + "' -Name Enabled -Value " + val)
                    v = ps_run("(Get-ItemProperty '" + key
                               + "').Enabled")
                    if v == val:
                        return (_w2_ok(f"Touchpad {act.upper()} "
                                f"kar diya hai."))
                    return (_w2_fail("Touchpad ki setting nahi "
                            "badli - shayad dobara try ya "
                            "restart chahiye.", "error"))
                return (_w2_fail("Touchpad ka action samajh nahi "
                        "aya (status/on/off).", "invalid"))
            except Exception as e:
                return _w2_fail(f"Touchpad me masla: {e}", "exception")
        if name == "force_kill":
            app = (args.get("app") or "").strip()
            low = app.lower().replace(".exe", "")
            blocked = {"marvo", "margus", "exo", "svchost", "csrss",
                       "winlogon", "wininit", "smss",
                       "lsass", "services", "system",
                       "registry", "dwm", "explorer",
                       "fontdrvhost", "sihost", "taskhostw",
                       "ctfmon", "audiodg"}
            if not app:
                return _w2_fail("Kis app ko band karna hai, naam "
                        "batao.", "invalid")
            if low in blocked:
                return (_w2_fail(f"{app} system ka hissa hai - use "
                        f"force band nahi kar sakta.", "error"))
            if not re.fullmatch(r"[a-z0-9_.\- ]{1,80}", low):
                return _w2_fail("App ka naam sahi nahi hai.", "invalid")
            try:
                esc_low = low.replace("'", "''")
                script = ("$p = Get-Process '" + esc_low
                          + "' -ErrorAction SilentlyContinue;"
                          " if ($p) { $p | Stop-Process "
                          "-Force; 'killed' } else "
                          "{ 'notfound' }")
                r = ps_run(script, 25)
                if r == "killed":
                    return (_w2_ok(f"{app} ko zabardasti band kar "
                            f"diya hai."))
                if r == "notfound":
                    return _w2_ok(f"{app} chal hi nahi raha.")
                return (_w2_fail(f"{app} ko band karne me masla "
                        f"aya.", "error"))
            except Exception as e:
                return _w2_fail(f"Force kill me masla: {e}", "exception")
        if name == "window_control":
            act = (args.get("action") or "").lower()
            try:
                u = ctypes.windll.user32
                hwnd = u.GetForegroundWindow()
                if not hwnd:
                    return _w2_fail("Koi active window nahi mili.", "not-found")
                shows = {"minimize": 6, "maximize": 3,
                         "restore": 9}
                if act in shows:
                    u.ShowWindow(hwnd, shows[act])
                    return _w2_ok(f"Window {act} kar di hai.")
                if act in ("left", "right", "top",
                           "bottom"):
                    class _RECT(ctypes.Structure):
                        _fields_ = [("l", ctypes.c_long),
                                    ("t", ctypes.c_long),
                                    ("r", ctypes.c_long),
                                    ("b", ctypes.c_long)]
                    rc = _RECT()
                    u.SystemParametersInfoW(0x0030, 0,
                                            ctypes.byref(rc),
                                            0)
                    wx, wy = rc.l, rc.t
                    ww, wh = rc.r - rc.l, rc.b - rc.t
                    u.ShowWindow(hwnd, 9)
                    if act == "left":
                        x, y, w, h = wx, wy, ww // 2, wh
                    elif act == "right":
                        x, y = wx + ww // 2, wy
                        w, h = ww - ww // 2, wh
                    elif act == "top":
                        x, y, w, h = wx, wy, ww, wh // 2
                    else:
                        x, y = wx, wy + wh // 2
                        w, h = ww, wh - wh // 2
                    u.SetWindowPos(hwnd, None, x, y, w, h,
                                   0x0040)
                    return (_w2_ok(f"Window screen ke {act} hisse "
                            f"me set kar di hai."))
                return (_w2_fail("Window ka action samajh nahi aya "
                        "(minimize/maximize/restore/left/"
                        "right/top/bottom).", "invalid"))
            except Exception as e:
                return _w2_fail(f"Window control me masla: {e}", "exception")
        if name == "browser_control":
            act = (args.get("action") or "").lower()
            keys = {"new_tab": "^t", "close_tab": "^w",
                    "next_tab": "^{TAB}",
                    "prev_tab": "^+{TAB}",
                    "reload": "^r", "back": "%{LEFT}",
                    "forward": "%{RIGHT}", "address": "^l"}
            if act not in keys:
                return (_w2_fail("Browser ka action samajh nahi "
                        "aya (new_tab/close_tab/next_tab/"
                        "prev_tab/reload/back/forward/"
                        "address).", "invalid"))
            try:
                ps = (
                    "$p = Get-Process brave,chrome,msedge "
                    "-ErrorAction SilentlyContinue | "
                    "Where-Object { $_.MainWindowTitle } | "
                    "Select-Object -First 1; "
                    "if (-not $p) { 'nobrowser' } else { "
                    "Add-Type -AssemblyName "
                    "System.Windows.Forms; "
                    "Add-Type @'\n"
                    "using System; using "
                    "System.Runtime.InteropServices; "
                    "public class Fw { [DllImport("
                    "\"user32.dll\")] public static extern "
                    "bool SetForegroundWindow("
                    "IntPtr h); }\n"
                    "'@; "
                    "[void][Fw]::SetForegroundWindow("
                    "$p.MainWindowHandle); "
                    "Start-Sleep -Milliseconds 450; "
                    "[System.Windows.Forms.SendKeys]::"
                    "SendWait('" + keys[act] + "'); "
                    "'done' }")
                r = ps_run(ps, 25)
                if r == "nobrowser":
                    return (_w2_ok("Koi browser window khuli "
                            "nahi hai."))
                if r == "done":
                    return (_w2_ok(f"Browser me {act} kar diya "
                            f"hai."))
                return _w2_fail("Browser control me masla aya.", "error")
            except Exception as e:
                return _w2_fail(f"Browser control me masla: {e}", "exception")
        if name == "print_file":
            path = (args.get("path") or "").strip()
            if not path:
                return (_w2_fail("Print ke liye file ka rasta (path) "
                        "nahi mila.", "not-found"))
            try:
                p = _file_root_check(path)
                if p is None:
                    return _w2_fail(
                        "Print sirf allowed folders (Desktop, Documents, "
                        "Downloads, Margus) ki files ka hota hai.",
                        "permission")
                if not p.is_file():
                    return _w2_fail("Wo file nahi mili.", "not-found")
                esc_p = str(p).replace("'", "''")
                ps_run("Start-Process -FilePath '" + esc_p
                       + "' -Verb Print", 25)
                return (_w2_ok(f"{p.name} print ke liye bhej di "
                        f"hai (default printer par)."))
            except Exception as e:
                return _w2_fail(f"Print me masla: {e}", "exception")
        if name == "usb_info":
            try:
                out = ps_run(
                    "Get-PnpDevice -PresentOnly "
                    "-ErrorAction SilentlyContinue | "
                    "Where-Object { $_.InstanceId -like "
                    "'USB*' -and $_.Class -notin "
                    "@('USB','HIDClass') } | "
                    "Select-Object -First 12 "
                    "-ExpandProperty FriendlyName", 25)
                vols = ps_run(
                    "Get-Volume | Where-Object { "
                    "$_.DriveType -eq 'Removable' } | "
                    "ForEach-Object { $_.DriveLetter + "
                    "': ' + $_.FileSystemLabel }", 15)
                parts = []
                if out:
                    names = [ln.strip() for ln
                             in out.splitlines()
                             if ln.strip()]
                    if names:
                        parts.append("USB par lagi "
                                     "cheezein: "
                                     + "; ".join(names))
                if vols:
                    parts.append("USB drives: "
                                 + vols.replace("\n", "; "))
                if parts:
                    return _w2_ok(". ".join(parts) + ".")
                return _w2_verified("Is waqt koi USB device laga hua nahi hai.")   # 2026-12-23: jawab hai, ghalti nahi
            except Exception as e:
                return _w2_fail(f"USB info me masla: {e}", "exception")
        if name == "disk_cleanup":
            act = (args.get("action") or "status").lower()
            try:
                import tempfile as _tf
                dirs = [Path(_tf.gettempdir()),
                        Path(r"C:\Windows\Temp")]

                def _sz(d):
                    tot = 0
                    try:
                        for f in d.rglob("*"):
                            try:
                                if f.is_file():
                                    tot += f.stat().st_size
                            except Exception:
                                pass
                    except Exception:
                        pass
                    return tot

                if act == "status":
                    tot = sum(_sz(d) for d in dirs)
                    return (_w2_ok(f"Temp folders me taqreeban "
                            f"{round(tot / 1048576)} MB "
                            f"junk hai. Saaf karne ke "
                            f"liye clean bolo."))
                if act == "clean":
                    freed = 0
                    cut = time.time() - 7 * 86400
                    for d in dirs:
                        try:
                            for f in d.rglob("*"):
                                try:
                                    st = f.stat()
                                    if (f.is_file()
                                            and st.st_mtime
                                            < cut):
                                        f.unlink()
                                        freed += st.st_size
                                except Exception:
                                    pass
                        except Exception:
                            pass
                    return (_w2_ok(f"Disk saaf kar di hai - "
                            f"{round(freed / 1048576)} MB "
                            f"purani temp files hata di "
                            f"hain (7 din se purani)."))
                return (_w2_fail("Disk cleanup ka action samajh "
                        "nahi aya (status/clean).", "invalid"))
            except Exception as e:
                return _w2_fail(f"Disk cleanup me masla: {e}", "exception")
        if name == "update_check":
            # FIX 2026-12-01: Windows Update search minton leti hai - tool
            # 60s tak atak jata tha. Ab peeche chalti hai, natija yaad rehta hai.
            _uc = globals().setdefault("_UPD_CACHE", {"at": 0, "res": None, "busy": False})
            if _uc["res"] and time.time() - _uc["at"] < 3600:
                return _uc["res"]
            if not _uc["busy"]:
                _uc["busy"] = True

                def _upd_bg():
                    try:
                        _uc["res"] = _update_check_run()
                        _uc["at"] = time.time()
                    finally:
                        _uc["busy"] = False
                threading.Thread(target=_upd_bg, daemon=True).start()
            for _ in range(40):
                time.sleep(0.5)
                if not _uc["busy"] and _uc["res"]:
                    return _uc["res"]
            return _w2_ok("Windows Update ki jaanch shuru kar di hai - is me "
                          "1-2 minute lagte hain. Thodi der baad poochho to "
                          "natija bata dunga.")
        if name == "__update_check_real__":
            try:
                out = ps_run(
                    "$s = New-Object -ComObject "
                    "Microsoft.Update.Session; $q = "
                    "$s.CreateUpdateSearcher().Search("
                    "'IsInstalled=0'); 'pending: ' + "
                    "$q.Updates.Count; $q.Updates | "
                    "Select-Object -First 5 | "
                    "ForEach-Object { $_.Title }", 120)
                lines = [ln.strip() for ln
                         in (out or "").splitlines()
                         if ln.strip()]
                if not lines:
                    return (_w2_fail("Windows Update ki info nahi "
                            "mili.", "not-found"))
                n = lines[0].replace("pending:", "").strip()
                rest = "; ".join(lines[1:])
                if n == "0":
                    return (_w2_ok("Windows bilkul up to date "
                            "hai - koi update baqi nahi."))
                return (_w2_ok(f"{n} Windows updates baqi hain"
                        + (f": {rest}" if rest else "")
                        + "."))
            except Exception as e:
                return _w2_fail(f"Update check me masla: {e}", "exception")
        if name == "startup_apps":
            act = (args.get("action") or "list").lower()
            nm = (args.get("name") or "").strip()
            try:
                import winreg
                RUN = (r"Software\Microsoft\Windows"
                       r"\CurrentVersion\Run")
                BAK = RUN + "-MargusDisabled"

                def _vals(root, sub, create=False):
                    try:
                        k = winreg.OpenKey(
                            root, sub, 0,
                            winreg.KEY_ALL_ACCESS
                            if create else winreg.KEY_READ)
                    except FileNotFoundError:
                        if not create:
                            return None, {}
                        k = winreg.CreateKey(root, sub)
                    vals = {}
                    i = 0
                    while True:
                        try:
                            vn, vv, _t = winreg.EnumValue(
                                k, i)
                            vals[vn] = vv
                            i += 1
                        except OSError:
                            break
                    return k, vals

                roots = [winreg.HKEY_CURRENT_USER,
                         winreg.HKEY_LOCAL_MACHINE]
                if act == "list":
                    names = []
                    for r_ in roots:
                        _k, v = _vals(r_, RUN)
                        names += list(v.keys())
                    sdir = Path(os.path.expandvars(
                        r"%APPDATA%\Microsoft\Windows"
                        r"\Start Menu\Programs\Startup"))
                    try:
                        names += [
                            f.stem for f in sdir.iterdir()
                            if f.name.lower()
                            != "desktop.ini"]
                    except Exception:
                        pass
                    _k, dv = _vals(
                        winreg.HKEY_CURRENT_USER, BAK)
                    msg = ("Startup par khulne wale "
                           "apps: "
                           + (", ".join(names) if names
                              else "koi nahi") + ".")
                    if dv:
                        msg += (" Band kiye hue: "
                                + ", ".join(dv.keys())
                                + ".")
                    return _w2_ok(msg)
                if act in ("disable", "enable") and nm:
                    src, dst = ((RUN, BAK)
                                if act == "disable"
                                else (BAK, RUN))
                    for r_ in roots:
                        k, v = _vals(r_, src)
                        hit = [x for x in v
                               if x.lower() == nm.lower()]
                        if hit:
                            dk, _d = _vals(r_, dst,
                                           create=True)
                            winreg.SetValueEx(
                                dk, hit[0], 0,
                                winreg.REG_SZ, v[hit[0]])
                            winreg.DeleteValue(k, hit[0])
                            return (_w2_ok(f"{hit[0]} ko startup "
                                    f"se {act} kar diya "
                                    f"hai."))
                    return (_w2_ok(f"{nm} startup list me nahi "
                            f"mila."))
                return (_w2_fail("Startup apps ka action samajh "
                        "nahi aya (list, ya disable/enable "
                        "+ name).", "invalid"))
            except PermissionError:
                return (_w2_ok("Startup ki is entry ko badalne "
                        "ke liye admin chahiye - ye HKLM "
                        "wali lagti hai."))
            except Exception as e:
                return _w2_fail(f"Startup apps me masla: {e}", "exception")
        if name == "display_mode":
            mode = (args.get("mode") or "").lower()
            sw = {"pc": "/internal", "clone": "/clone",
                  "extend": "/extend",
                  "second": "/external"}
            if mode not in sw:
                return (_w2_fail("Display mode samajh nahi aya "
                        "(pc/clone/extend/second).", "invalid"))
            try:
                subprocess.run(["displayswitch.exe",
                                sw[mode]],
                               capture_output=True,
                               timeout=15)
                return (_w2_ok(f"Display mode {mode} kar diya "
                        f"hai."))
            except Exception as e:
                return _w2_fail(f"Display mode me masla: {e}", "exception")
        if name == "recycle_control":
            act = (args.get("action") or "list").lower()
            try:
                if act == "list":
                    out = ps_run(
                        "$s = New-Object -ComObject "
                        "Shell.Application; $rb = "
                        "$s.Namespace(0xA); $i = 0; "
                        "$rb.Items() | ForEach-Object { "
                        "$i++; '' + $i + '. ' + $_.Name "
                        "} | Select-Object -First 15", 25)
                    lines = [ln.strip() for ln
                             in (out or "").splitlines()
                             if ln.strip()]
                    if not lines:
                        return _w2_ok("Recycle Bin khaali hai.")
                    return (_w2_ok("Recycle Bin me hai: "
                            + "; ".join(lines)
                            + ". Wapas karne ke liye "
                            "restore aur number bolo."))
                if act == "restore":
                    num = int(args.get("number") or 0)
                    if num < 1:
                        return (_w2_ok("Kaunsi cheez wapas "
                                "karni hai, number "
                                "batao."))
                    script = (
                        "$s = New-Object -ComObject "
                        "Shell.Application; $rb = "
                        "$s.Namespace(0xA); $items = "
                        "@($rb.Items()); if ("
                        + str(num)
                        + " -le $items.Count) { $it = "
                        "$items["
                        + str(num - 1)
                        + "]; $from = $it."
                        "ExtendedProperty('System."
                        "Recycle.DeletedFrom'); $nm2 = "
                        "$it.Name; $d = $s.Namespace("
                        "$from); $d.MoveHere($it); "
                        "'restored ' + $nm2 } else "
                        "{ 'badnum' }")
                    r = ps_run(script, 25)
                    if r.startswith("restored"):
                        return _w2_ok(
                            r.replace("restored", "").strip()
                            + " wapas us ki asal jagah restore ho gayi "
                            "hai.")
                    return (_w2_fail("Wo number Recycle Bin me "
                            "nahi mila.", "not-found"))
                return (_w2_fail("Recycle control ka action "
                        "samajh nahi aya (list/restore).", "invalid"))
            except Exception as e:
                return _w2_fail(f"Recycle me masla: {e}", "exception")
        if name == "hotspot_control":
            act = (args.get("action") or "status").lower()
            try:
                if act == "status":
                    out = ps_run(
                        "[Windows.Networking."
                        "NetworkOperators."
                        "NetworkOperatorTetheringManager,"
                        "Windows.Networking,ContentType="
                        "WindowsRuntime] | Out-Null; $p = "
                        "[Windows.Networking.Connectivity"
                        ".NetworkInformation]::"
                        "GetInternetConnectionProfile(); "
                        "if (-not $p) { 'nointernet' } "
                        "else { $t = [Windows.Networking."
                        "NetworkOperators."
                        "NetworkOperatorTetheringManager]"
                        "::CreateFromConnectionProfile("
                        "$p); $t."
                        "TetheringOperationalState."
                        "ToString() }", 25)
                    if out == "On":
                        return _w2_ok("Mobile hotspot abhi ON hai.")
                    if out == "Off":
                        return (_w2_ok("Mobile hotspot abhi OFF "
                                "hai."))
                    if out == "nointernet":
                        return (_w2_fail("Internet connection nahi "
                                "hai - hotspot ki halat "
                                "nahi mil sakti.", "not-found"))
                    return _w2_fail("Hotspot ki halat nahi mili.", "not-found")
                if act in ("on", "off"):
                    return _radio_tool("Hotspot", "Mobile hotspot", act)
                subprocess.run(
                    ["cmd", "/c", "start",
                     "ms-settings:network-mobilehotspot"],
                    capture_output=True, timeout=15)
                return (_w2_ok("Hotspot on/off ka switch "
                        "Windows Settings me hota hai - "
                        "page khol diya hai, wahan se "
                        "on/off kar do."))
            except Exception as e:
                return _w2_fail(f"Hotspot me masla: {e}", "exception")
        if name == "news":
            try:
                import urllib.request as _uq
                import xml.etree.ElementTree as _ET
                topic = (args.get("topic")
                         or "").strip().lower()
                feeds = [
                    ("BBC", "https://feeds.bbci.co.uk/"
                            "news/world/rss.xml"),
                    ("Al Jazeera", "https://www."
                                   "aljazeera.com/xml/"
                                   "rss/all.xml")]
                heads = []
                for src, url in feeds:
                    try:
                        req = _uq.Request(
                            url, headers={
                                "User-Agent":
                                "Mozilla/5.0"})
                        data = _uq.urlopen(
                            req, timeout=10).read()
                        root = _ET.fromstring(data)
                        for it in root.iter("item"):
                            t = it.findtext("title")
                            if t:
                                heads.append(
                                    t.strip()
                                    + f" ({src})")
                    except Exception:
                        pass
                if topic:
                    sel = [h for h in heads
                           if topic in h.lower()]
                    if sel:
                        heads = sel
                if not heads:
                    return (_w2_fail("Is waqt khabrein nahi mil "
                            "sakin - internet check "
                            "karo.", "not-found"))
                return (_w2_ok("Taza khabrein: "
                        + " | ".join(heads[:8])))
            except Exception as e:
                return _w2_fail(f"News me masla: {e}", "exception")
        if name == "weather":
            try:
                import urllib.request as _uq
                city = (args.get("city") or "").strip() or _user_city()
                q = _uq.quote(city)
                url = "https://wttr.in/" + q + "?format=j1"
                req = _uq.Request(url, headers={
                    "User-Agent": "curl/8"})
                data = json.loads(_uq.urlopen(
                    req, timeout=12).read().decode(
                    "utf-8", "replace"))
                cur = (data.get("current_condition")
                       or [{}])[0]
                area = city.title() if city else (((data.get("nearest_area")
                          or [{}])[0].get("areaName")
                         or [{}])[0].get("value")
                        or city or "tumhari jagah")
                desc = (cur.get("weatherDesc")
                        or [{}])[0].get("value", "")
                return (_w2_ok(f"{area} me abhi "
                        f"{cur.get('temp_C')}°C hai, "
                        f"{desc}. Mehsoos "
                        f"{cur.get('FeelsLikeC')}°C, "
                        f"hawa "
                        f"{cur.get('windspeedKmph')} "
                        f"km/h, nami "
                        f"{cur.get('humidity')}%."))
            except Exception as e:
                return (_w2_fail(f"Mausam ki info nahi mili "
                        f"({e}).", "not-found"))
        if name == "ui_mode":
            act = (args.get("action") or "").lower()
            if act in ("mini", "chhota", "gola", "small"):
                ui_push({"type": "ui_mode", "mode": "mini"})
                return _w2_ok("Chhota gola ban gaya hun.")
            if act in ("full", "bara", "poora", "big"):
                ui_push({"type": "ui_mode", "mode": "full"})
                return _w2_ok("Poori screen par aa gaya hun.")
            return _w2_fail("Mode samajh nahi aya (mini/full).", "invalid")
        if name == "take_photo":
            was_off = CAM_OFF_FILE.exists()
            reqf = BASE / "shared" / "take-photo.txt"
            try:
                # CAMERA ON-DEMAND (Build 2.15): photo ke
                # kaam ke liye camera thodi dair kholo;
                # photo ho jaye (ya waqt khatam) to camera
                # wapas band - jaisa pehle tha waisa hi.
                if was_off:
                    CAM_OFF_FILE.unlink(missing_ok=True)
                nm = time.strftime("photo-%Y%m%d-%H%M%S.jpg")
                reqf.write_text(nm, encoding="utf-8")
                dest = BASE / "shared" / "photos" / nm
                for _ in range(22):
                    if dest.exists():
                        return (_w2_ok(f"Photo le li hai. "
                                f"[[SCREENSHOT:{dest}]]"))
                    time.sleep(0.5)
                return (_w2_fail("Photo nahi ban saki - camera nahi "
                        "khula ya Live session nahi chal "
                        "raha.", "error"))
            except Exception as e:
                return _w2_fail(f"Photo nahi ho saki ({e}).", "exception")
            finally:
                if was_off:
                    try:
                        CAM_OFF_FILE.write_text(
                            "off", encoding="utf-8")
                    except Exception:
                        pass
                    try:
                        reqf.unlink(missing_ok=True)
                    except Exception:
                        pass
        if name == "list_running_apps":
            out = ps_run(
                "Get-Process | Where-Object "
                "{$_.MainWindowTitle} | Sort-Object "
                "WorkingSet64 -Descending | "
                "Select-Object -First 15 | ForEach-Object "
                "{$_.ProcessName + ' (' + [math]::Round("
                "$_.WorkingSet64/1MB) + ' MB)'}", 20)
            return (_w2_ok(out) if out
                    else _w2_fail("Apps ki list nahi mili.", "not-found"))
        if name == "hermes_task":
            task = (args.get("task") or "").strip()
            if not task:
                return _w2_fail(
                    "Hermes ke liye task khaali hai - pehle "
                    "task likho.", "invalid")
            if not args.get("_routed"):
                _rt, _why = _route_job(task, "hermes")
                if _rt == "doer":
                    _diary_add(f"ROUTER: hermes_task -> Doer ({_why}): {task[:70]}")
                    return _live_tool_exec_raw("do_task", {"goal": task, "_routed": True}) + \
                        f" || ROUTER: ye screen ka kaam hai, Doer ko gaya ({_why}). User ko yahi batao."
                if _rt == "chain":
                    HERMES_CHAIN["doer_goal"] = task
                    _diary_add(f"ROUTER: chain ({_why}): {task[:70]}")
            task_full = HERMES_TEAM_NOTE + task
            if HERMES_STATE["busy"]:
                return _w2_ok(
                    "Hermes pehle se ek kaam par hai: '"
                    + HERMES_STATE["title"]
                    + "'. Us ki report aane do - tab tak "
                    "dusra hermes_task mat bhejo.")
            HERMES_STATE.update(busy=True, title=task[:60])

            def _hermes_run():
                _t0 = time.time()
                _diary_add("HERMES \u2014 kaam shuru: "
                           + task[:70])
                try:
                    home = (Path(os.environ.get(
                        "LOCALAPPDATA", ""))
                        / "margus-hermes")
                    exe = home / "bin" / "hermes.exe"
                    if not exe.exists():
                        _diary_add(
                            "HERMES \u2014 nahi chal saka: "
                            "exe nahi mila")
                        _live_inject(
                            "Hermes task nahi chal saka - "
                            "hermes.exe nahi mila.")
                        return
                    # ALWAYS-ON (2026-12-01): pehle chalte Hermes (API) se -
                    # progress har qadam par; na mile to purana -z raasta.
                    if _hermes_gateway_ensure(wait=40):
                        _steps = []

                        def _prog(label):
                            _steps.append(label)
                            ui_push({"type": "task", "title": "Hermes: " + task[:40], "steps": _steps[:]})
                            ui_push({"type": "taskprog", "done": len(_steps) - 1, "total": len(_steps) + 1})
                            _diary_add("HERMES \u2014 qadam: " + label[:60])
                        ui_push({"type": "task", "title": "Hermes: " + task[:40], "steps": ["shuru ho raha hai"]})
                        _ok_api, rep = _hermes_run_api(task_full, _prog)
                        rep = rep[:1800]
                        ui_push({"type": "taskprog", "done": 1, "total": 1})
                        _diary_add("HERMES \u2014 " + ("ho gaya" if _ok_api else "ruk gaya") + " ("
                                   + str(int(time.time() - _t0)) + "s): " + task[:42])
                        _inject_report(rep)
                        ui_card("Hermes: " + task[:50], rep)
                        if _ok_api:
                            _hermes_after(rep)
                        if _ok_api:
                            _notify_send("task_done", "Hermes ka kaam mukammal ho gaya hai")
                        return
                    env = dict(os.environ)
                    env["HERMES_HOME"] = str(home)
                    out_f = (BASE / "shared"
                             / "hermes-last-out.txt")
                    err_f = (BASE / "shared"
                             / "hermes-last-err.txt")
                    with open(out_f, "w",
                              encoding="utf-8") as of, \
                            open(err_f, "w",
                                 encoding="utf-8") as ef:
                        subprocess.run(
                            [str(exe), "-z", task_full],
                            stdout=of, stderr=ef, env=env,
                            timeout=900)
                    out = out_f.read_text(
                        encoding="utf-8",
                        errors="replace").strip()
                    if not out:
                        err = err_f.read_text(
                            encoding="utf-8",
                            errors="replace").strip()
                        out = ("Hermes ne koi jawab nahi "
                               "diya."
                               + (" Galti: " + err[-300:]
                                  if err else ""))
                    rep = out[:1800]
                    _diary_add(
                        "HERMES \u2014 ho gaya ("
                        + str(int(time.time() - _t0))
                        + "s): " + task[:42])
                    _inject_report(rep)
                    ui_card("Hermes: " + task[:50], rep)
                    _notify_send(
                        "task_done",
                        "Hermes ka kaam mukammal ho gaya hai")
                except subprocess.TimeoutExpired:
                    _diary_add(
                        "HERMES \u2014 time khatam (900s): "
                        + task[:50])
                    _live_inject(
                        "Hermes ka kaam 15 minute me pura "
                        "nahi hua - rok diya gaya hai.")
                except Exception as e:
                    _diary_add(
                        "HERMES \u2014 galti: " + task[:55])
                    _live_inject(
                        "Hermes task me galti ayi: "
                        + str(e)[:120])
                finally:
                    HERMES_STATE.update(busy=False, title="")

            threading.Thread(target=_hermes_run,
                             daemon=True).start()
            return _w2_ok(
                "Hermes ko kaam de diya hai: '" + task[:80]
                + "'. Wo peeche kaam karega - report tayyar "
                "hote hi User ko bol kar sunayi jayegi. "
                "Intezaar mat karo, aage barho.")
        if name == "agent_task":
            title = (args.get("title") or "Task").strip()
            steps = []
            for s in (args.get("steps") or [])[:12]:
                try:
                    d = (json.loads(s) if isinstance(s, str)
                         else dict(s))
                    if d.get("tool"):
                        steps.append({
                            "tool": d["tool"],
                            "args": d.get("args") or {},
                            "expect": d.get("expect")})
                except Exception:
                    continue
            if not steps:
                return (_w2_fail("Agent task ke steps samajh nahi aye. "
                        "Har step JSON shakl me do: "
                        "{\"tool\": \"...\", \"args\": {...}}", "invalid"))
            with AGENT_LOCK:
                _busy = AGENT_STATE["busy"]
                _btitle = AGENT_STATE.get("title") or "Task"
            if _busy:
                return (_w2_ok("Ek agent task pehle se chal raha "
                        "hai: '" + _btitle + "'. Dusra task mat "
                        "bhejo - pehle wale ki report aane "
                        "do, phir User ko batao."))

            def _agent_run():
                try:
                    agent = _load_sibling("margus_agent")
                    if agent is None:
                        _live_inject(
                            "Agent task nahi chal saka - agent "
                            "module nahi mila.")
                        return
                    prog = {"n": 0}

                    def _disp(tname, targs):
                        r = _run_tool_guarded(
                            tname, targs or {}, source="agent")
                        prog["n"] += 1
                        _live_inject(
                            f"Task '{title}': qadam {prog['n']}/"
                            f"{len(steps)} ho gaya ({tname}).")
                        return r
                    res = agent.run_task(
                        {"title": title, "steps": steps}, _disp,
                        _agent_confirm, diary=_diary_add)
                    rep = res.get("report", "Task khatam.")
                    _live_inject(
                        "Task ki report User ko sunao: " + rep)
                    ui_card("Task: " + title, rep)
                    _notify_send("task_done",
                                 "Ek agent task mukammal ho gaya hai")
                    try:
                        if any("confirm nahi mila" in
                               str(_s.get("result", ""))
                               for _s in (res.get("steps") or [])
                               if isinstance(_s, dict)):
                            _notify_send(
                                "help_needed",
                                "Margus ko aap ke jawab ki "
                                "zaroorat hai")
                    except Exception:
                        pass
                except Exception as e:
                    try:
                        _live_inject(
                            f"Agent task me masla aya: {e}")
                    except Exception:
                        pass
                finally:
                    with AGENT_LOCK:
                        AGENT_STATE["busy"] = False
                        AGENT_STATE["title"] = ""
            with AGENT_LOCK:
                AGENT_STATE["busy"] = True
                AGENT_STATE["title"] = title
            threading.Thread(target=_agent_run,
                             daemon=True).start()
            _diary_add("Agent task shuru: " + title)
            return (_w2_ok(f"Agent task shuru kar diya hai: {title} "
                    f"({len(steps)} qadam). Har qadam ki khabar "
                    "aur aakhir me poori report bol kar dunga."))
        if name == "set_character":
            raw = (args.get("name") or "").strip().lower()
            # 2026-11-29: sirf 2 characters (User ka hukm).
            cmap = {"margus": ("Margus", "Algieba"),
                    "margas": ("Margus", "Algieba"),
                    "margos": ("Margus", "Algieba"),
                    "marcus": ("Margus", "Algieba"),
                    "anadia": ("Anadia", "Aoede"),
                    "anaadia": ("Anadia", "Aoede"),
                    "anadiya": ("Anadia", "Aoede"),
                    "nadia": ("Anadia", "Aoede")}
            hit = None
            for k, v in cmap.items():
                if k in raw:
                    hit = v
                    break
            if hit is None:
                return (_w2_fail("Ye character ab nahi hai. Sirf do "
                        "characters hain: Margus aur Anadia.", "invalid"))
            cname, cvoice = hit
            try:
                LIVE_VOICE_FILE.write_text(cvoice, encoding="utf-8")
            except Exception:
                pass
            ui_push({"type": "character",
                             "name": _VOICE_TO_CHAR.get(cvoice, "Margus")})
            ui("sys", f"(Character: {cname} - Live restarting)")

            def _shift_later():
                time.sleep(2.5)
                p2 = LIVE.get("proc")
                if p2 is not None:
                    try:
                        p2.terminate()
                    except Exception:
                        pass
            threading.Thread(target=_shift_later, daemon=True).start()
            return (_w2_ok(f"Character {cname} par shift ho raha hai. Ek "
                    f"chhoti si tasdeeq bolo, phir session {cname} "
                    f"ki awaaz ({cvoice}) ke sath dobara shuru hoga."))
        if name == "save_skill":
            nm = (args.get("name") or "").strip()
            steps = args.get("steps") or []
            if isinstance(steps, str):
                steps = [s for s in steps.split("\n") if s.strip()]
            if not nm or not steps:
                return _w2_fail("Skill ka naam ya steps nahi mile.", "not-found")
            slug = re.sub(r"[^a-z0-9]+", "-", nm.lower()).strip("-")[:40] or "skill"
            try:
                sdir = BASE / "skills" / slug
                sdir.mkdir(parents=True, exist_ok=True)
                import datetime as _dt2
                lines = [f"# SKILL: {nm}",
                         "Seekha hua tareeqa (voice-taught) - "
                         + _dt2.date.today().isoformat(),
                         "", "## Steps"]
                for i, s in enumerate(steps, 1):
                    lines.append(f"{i}. {s}")
                lines += ["", "## Hifazat",
                          "Send/Delete/Publish wale steps par "
                          "pehle ijazat lo - hamesha."]
                fp = sdir / "SKILL.md"
                fp.write_text("\n".join(lines), encoding="utf-8")
                ok = fp.exists() and fp.stat().st_size > 0
                total = 0
                for r in (BASE / "skills", BASE / "brain-data" / "skills"):
                    if r.exists():
                        total += sum(1 for _ in r.rglob("SKILL.md"))
                if ok:
                    return (_w2_verified(f"Skill '{nm}' save ho gayi hai "
                            f"(VERIFIED: file ban gayi, ab kul "
                            f"{total} skills hain). Ainda jab tum "
                            f"'{nm}' bologe, main read_skill se ye "
                            f"steps parh kar waisa hi karunga."))
                return _w2_fail("Skill save ki koshish ki lekin file verify nahi hui.", "verify")
            except Exception as e:
                return _w2_fail(f"Skill save nahi ho saki ({e}).", "exception")
        if name == "read_skill":
            nm = (args.get("name") or "").strip().lower()
            if not nm or nm in ("list", "all", "sab", "fehrist", "skills"):
                # 2026-12-09: 64 skills - fehrist naam + ek line (malik ke sath)
                _rows = []
                try:
                    _ms = _load_sibling("margus_skills")
                    _own = getattr(_ms, "OWNERS", {}) if _ms else {}
                except Exception:
                    _own = {}
                for _sm in sorted((BASE / "skills").glob("*/SKILL.md")):
                    try:
                        _tx = _sm.read_text(encoding="utf-8")
                        _d = re.search(r"(?m)^description:\s*(.+)$", _tx)
                        _o = (_own.get(_sm.parent.name) or ("margus",))[0]
                        _rows.append(f"{_sm.parent.name} [{_o}] - {(_d.group(1) if _d else '')[:90]}")
                    except Exception:
                        continue
                return _w2_ok(f"{len(_rows)} skills (read_skill(naam) se poori parho):\n" + "\n".join(_rows))
            slug = re.sub(r"[^a-z0-9]+", "-", nm).strip("-")
            found = None
            avail = []
            for r in (BASE / "skills", BASE / "brain-data" / "skills"):
                if not r.exists():
                    continue
                for sm in sorted(r.rglob("SKILL.md")):
                    if sm.parent.name not in avail:
                        avail.append(sm.parent.name)
                    if sm.parent.name == slug or slug in sm.parent.name:
                        found = sm
            if not found:
                return (_w2_fail("Is naam ki koi sikhi hui skill nahi mili. "
                        "Maujood skills: "
                        + (", ".join(avail) or "koi nahi") + ".", "not-found"))
            try:
                txt = found.read_text(encoding="utf-8",
                                      errors="ignore")[:4000]
                return (_w2_ok("Skill '" + found.parent.name
                        + "' ke steps ye hain - in par amal karo, "
                        "har step verify karke:\n" + txt))
            except Exception as e:
                return _w2_fail(f"Skill parhi nahi ja saki ({e}).", "exception")
        if name == "set_reminder":
            text = (args.get("text") or "").strip()
            if not text:
                return _w2_fail("Reminder ka matlab nahi mila.", "not-found")
            import datetime as _dt
            at = None
            mins = args.get("after_minutes")
            if mins:
                try:
                    at = time.time() + float(mins) * 60
                except Exception:
                    at = None
            if at is None and args.get("at_time"):
                try:
                    parts = str(args["at_time"]).split(":")
                    hh, mm = int(parts[0]), int(parts[1])
                    now = _dt.datetime.now()
                    dt = now.replace(hour=hh, minute=mm, second=0)
                    if dt <= now:
                        dt += _dt.timedelta(days=1)
                    at = dt.timestamp()
                except Exception:
                    at = None
            if at is None:
                return (_w2_fail("Waqt samajh nahi aya - minutes ya time "
                        "(HH:MM) me batao.", "invalid"))
            items = _reminders_load()
            items.append({"at": at, "text": text, "done": False})
            _reminders_save(items)
            check = _reminders_load()
            verified = any((not c.get("done")) and
                           c.get("text") == text and
                           abs(float(c.get("at", 0)) - at) < 2
                           for c in check)
            when = _dt.datetime.fromtimestamp(at).strftime("%I:%M %p")
            ui("sys", f"Reminder laga: {text} ({when})")
            ui_card("Reminder", f"{text}\n{when}")
            _push_today_reminders()
            note = (" (VERIFIED: reminder list me darj hai)"
                    if verified else
                    " (WARNING: jaanch me reminder list me nahi mila)")
            return (_w2_ok(f"Reminder laga diya hai - {when} par tumhe "
                    f"bol kar yaad dila dun ga: {text}{note}"))
        if name == "find_file":
            q = (args.get("query") or "").strip().lower()
            if not q:
                return _w2_fail("File ka naam nahi mila.", "not-found")
            custom_root = (args.get("root") or "").strip()
            if custom_root:
                cr = _file_root_check(custom_root)
                if cr is None or not cr.exists():
                    return _w2_fail("Ye jagah search karne ki ijazat nahi ya folder nahi mila.", "permission")
                roots = [cr]
            else:
                roots = [_known_folder("Desktop"),
                         _known_folder("Documents"),
                         _known_folder("Downloads"), BASE]
            _skip_dirs = {"node_modules", ".git", "__pycache__", "venv", ".venv", "appdata",
                          "$recycle.bin", "site-packages"}
            # 2026-12-08: pehle UPAR ke folders, phir gehre (breadth-first) + 5s had -
            # pehle gehre bare folder (hindi dub) 6000 files par atak kar Margus-Test\Inbox
            # tak pohanchta hi nahi tha.
            if not custom_root:
                for extra in ("Pictures", "Videos", "Music"):
                    try:
                        roots.append(_known_folder(extra))
                    except Exception:
                        pass
            from collections import deque
            hits = []
            exact = []
            t_end = time.time() + 5.0
            queue = deque(r for r in roots if r and r.exists())
            seen = 0
            while queue and len(hits) < 12 and time.time() < t_end and seen < 150000:
                d = queue.popleft()
                try:
                    with os.scandir(d) as it:
                        for e in it:
                            seen += 1
                            nm = e.name.lower()
                            try:
                                is_dir = e.is_dir(follow_symlinks=False)
                            except OSError:
                                continue
                            if q in nm:
                                (exact if nm == q else hits).append(e.path + (" [folder]" if is_dir else ""))
                            if is_dir and nm not in _skip_dirs and not nm.startswith("."):
                                queue.append(e.path)
                except (PermissionError, OSError):
                    continue
            hits = (exact + hits)[:12]
            if not hits:
                return (_w2_fail(f"'{q}' naam ki koi file nahi mili.", "not-found"))
            return _w2_ok("Ye files mili hain:\n" + "\n".join(hits))
        if name == "list_folder":
            # FIX 2026-12-01: "Desktop" bolne par Desktop\Desktop banta tha
            _raw = (args.get("path") or "Desktop").strip().strip('"')
            # 2026-12-09: 'Desktop/Margus-Test' -> Desktop\\Desktop\\Margus-Test ban jata tha
            _rel = _user_rel_path(_raw)
            p = _file_root_check(str(_rel) if _rel else _raw)
            if not p:
                return _w2_fail("Ye folder dekhne ki ijazat nahi hai.", "permission")
            try:
                items = sorted(
                    p.iterdir(),
                    key=lambda x: (not x.is_dir(),
                                   x.name.lower()))[:30]
                if not items:
                    return _w2_fail(f"{p} khaali hai.", "empty")
                return (_w2_ok(f"{p} me ye hai:\n" + "\n".join(
                    ("[folder] " if i.is_dir() else "") + i.name
                    for i in items)))
            except Exception as e:
                return _w2_fail(f"Folder nahi khul saka ({e}).", "exception")
        if name == "open_file":
            _raw = args.get("path") or ""
            p = _file_root_check(_raw)
            if not p or not p.exists():
                # 2026-12-09: "Desktop\Margus-Test" jaisa adhoora raasta / sirf naam - khud dhoondo
                _alias = {"desktop": "Desktop", "documents": "Documents", "downloads": "Downloads"}
                _parts = str(_raw).replace("/", "\\").split("\\", 1)
                if len(_parts) == 2 and _parts[0].strip().lower() in _alias:
                    p = _known_folder(_alias[_parts[0].strip().lower()]) / _parts[1]
                if not p or not p.exists():
                    p = _resolve_user_path(Path(str(_raw)).name or _raw)
            if not p or not p.exists():
                return _w2_fail("Wo file/folder nahi mila.", "not-found")
            if p.is_dir():
                subprocess.Popen(["explorer.exe", str(p)])
                return _w2_verified(f"Folder '{p.name}' Explorer me khol diya ({p}).")
            if p.suffix.lower() in (".exe", ".bat", ".cmd",
                                    ".ps1", ".msi", ".scr"):
                return (_w2_fail("Program wali file awaaz se nahi kholti "
                        "- hifazat ki wajah se.", "permission"))
            try:
                os.startfile(str(p))
                return _w2_ok(f"{p.name} khol di hai.")
            except Exception as e:
                return _w2_fail(f"File nahi khul saki ({e}).", "exception")
        if name == "create_folder":
            p = _file_root_check(args.get("path") or "")
            if not p:
                return _w2_fail("Wahan folder banane ki ijazat nahi hai.", "permission")
            try:
                p.mkdir(parents=True, exist_ok=True)
                if p.is_dir():
                    return (_w2_verified(f"Folder bana diya: {p} "
                            "(VERIFIED: folder ab mojood hai)"))
                return (_w2_fail(f"Folder banane ki koshish ki lekin jaanch "
                        f"me folder nahi mila: {p}", "verify"))
            except Exception as e:
                return _w2_fail(f"Folder nahi ban saka ({e}).", "exception")
        if name == "rename_file":
            p = _file_root_check(args.get("path") or "")
            nn = (args.get("new_name") or "").strip()
            if not p or not p.exists() or not nn:
                return _w2_fail("File ya naya naam sahi nahi mila.", "not-found")
            sh = _shell()
            if sh is not None and sh.is_drive_root(p):
                return _w2_fail("Drive root ka naam nahi badal sakte.", "permission")
            try:
                dest = p.parent / nn
                p.rename(dest)
                if dest.exists() and not p.exists():
                    return (_w2_verified(f"Naam badal diya: {dest} "
                            "(VERIFIED: nayi file mojood hai, "
                            "purani nahi rahi)"))
                return (_w2_fail(f"Rename ki koshish ki lekin jaanch me "
                        f"natija saaf nahi: {dest}", "verify"))
            except Exception as e:
                return _w2_fail(f"Naam nahi badal saka ({e}).", "exception")
        if name == "close_app":
            nm = (args.get("name") or "").strip().lower()
            if not nm:
                return _w2_fail("App ka naam nahi mila.", "not-found")
            if nm in ("jarvis", "assistant", "live", "python"):
                return (_w2_fail(f"{nm} band nahi kar sakta - ye Jarvis ke "
                        "apne hisse hain. (Interface ab apni alag "
                        "software window me hai, Chrome band karna "
                        "ab mehfooz hai.)", "error"))
            if nm in _EXPLORER_NAMES:
                n = _close_explorer_windows()
                time.sleep(0.8)
                return (_w2_verified(f"File Explorer ki {n} window band kar di (taskbar ko nahi chheda).") if n
                        else _w2_ok("File Explorer ki koi folder window khuli nahi thi."))
            key = nm if nm in APPS else (find_app(nm) or nm)
            do_close_app(key)
            if _wait_window(key.split()[0].lower(), secs=4, gone=True):
                return _w2_verified(f"{key} band ho gayi - window chali gayi.")
            return _w2_fail(f"{key} band karne ki koshish ki, lekin us ki window ab bhi "
                            "khuli hai (shayad save ka sawal pooch rahi hai).", "still-open")
        if name == "list_browser_profiles":
            b = (args.get("browser") or "").strip().lower()
            targets = [b] if b in BROWSERS else list(BROWSERS.keys())
            parts = []
            for t in targets:
                profs = (BROWSERS.get(t) or {}).get("profiles") or {}
                names = [disp for (_d, disp) in profs.values()]
                if names:
                    parts.append(f"{t} me kul {len(names)} profiles "
                                 "hain: " + ", ".join(names) + ".")
                else:
                    parts.append(f"{t} ke profiles ki list nahi mili.")
            return (_w2_ok(" ".join(parts)) if parts
                    else _w2_fail("Browser ki info nahi mili.", "not-found"))
        if name == "open_browser":
            b = (args.get("browser") or "brave").strip().lower()
            if b not in BROWSERS:
                return _w2_fail(f"{b} naam ka browser nahi mila.", "not-found")
            prof = (args.get("profile") or "").strip()
            if prof:
                profs = (BROWSERS.get(b) or {}).get("profiles") or {}
                match = _resolve_profile_disp(b, prof)
                if not match:
                    alln = ", ".join(d for (_x, d) in profs.values())
                    return (_w2_ok(f"{b} me '{prof}' naam ka profile nahi "
                            f"mila. Profiles ye hain: {alln}."))
                ok = do_open_browser(b, profile_name=match)
                if ok:
                    BROWSER_CTX["browser"] = b
                    BROWSER_CTX["profile"] = match
                    return (_w2_ok(f"{b} ka '{match}' profile khol diya. "
                            "Ab aage jo website ya search khulegi, "
                            "wo isi profile me khulegi, jab tak User "
                            "koi doosra browser ya profile na kahe."))
                return _w2_fail(f"{b} ka '{match}' profile khul nahi saka.", "error")
            disp = _browser_main_disp(b)
            ok = (do_open_browser(b, profile_name=disp) if disp
                  else do_open_browser(b))
            if ok:
                BROWSER_CTX["browser"] = b
                BROWSER_CTX["profile"] = disp
                return (_w2_ok(f"{b} khol diya hai (main profile "
                        f"'{disp}'). Ab aage ki websites isi me "
                        "khulengi."))
            return _w2_fail(f"{b} khul nahi saka.", "error")
        if name in ("run_powershell", "run_python"):
            sh = _shell()
            if sh is None:
                return _w2_fail("Shell module (margus_shell) nahi mila.", "tool-nahi")
            code = (args.get("command" if name == "run_powershell" else "code") or "").strip()
            mode = (args.get("mode") or "auto").strip().lower()
            cwd_raw = (args.get("cwd") or "").strip()
            cwd = None
            if cwd_raw:
                cwd_p = _file_root_check(cwd_raw)
                if cwd_p is None or not cwd_p.is_dir():
                    return _w2_fail("Ye working folder allowed nahi ya mojood nahi.", "permission")
                cwd = str(cwd_p)
            risk, why = (sh.classify_powershell(code, mode)
                         if name == "run_powershell"
                         else sh.classify_python(code, mode))
            if risk == "blocked":
                return _w2_fail(f"Ye command hifazat ki wajah se band hai ({why}).", "permission")
            if risk == "write":
                if not (args.get("confirm") is True and _arm_valid_for("system", consume=True)):
                    # 2026-12-09 (bantwara): likhne/badalne wala script Margus ka nahi - Hermes ka
                    return ("Ruko - ye khatarnak class (system) ka tool hai: "
                            + why + ". YE KAAM HERMES KA HAI: files/report/script likhna ya bohat si "
                            "files badalna -> ABHI hermes_task(task=<User ki poori baat, asal "
                            "raaston ke sath>) chalao. Khud PowerShell/Python se mat karo. "
                            "(Agar sach me chhota system badlav hai aur User ne bol kar haan kahi ho, "
                            "tab hi confirm=true.)")
            try:
                tout = int(args.get("timeout") or 60)
            except Exception:
                tout = 60
            try:
                rc, out, err = (sh.run_powershell(code, cwd=cwd, timeout=tout)
                                if name == "run_powershell"
                                else sh.run_python(code, cwd=cwd, timeout=tout))
            except subprocess.TimeoutExpired:
                return _w2_fail(f"{name} {tout}s me khatam nahi hua (timeout).", "timeout")
            except Exception as e:
                return _w2_fail(f"{name} chalane me masla: {e}", "exception")
            msg = sh.format_exec_output(rc, out, err)
            if rc == 0:
                return _w2_ok(msg)
            return _w2_fail(msg, "exit")
        if name in ("open_note", "list_notes", "add_note",
                    "update_note"):
            # Build 15: notes tools - asal kaam margus_notes
            # module me hai. open_note par UI me bhi us
            # note ka card khul jata hai (graph wala
            # tareeqa: bolo to note khul jaye).
            nt = _load_sibling("margus_notes")
            if nt is None:
                return _w2_fail("Notes wala hissa "
                                "(margus_notes) nahi mila.",
                                "tool-nahi")
            try:
                text = nt.HANDLERS[name](args)
            except Exception as e:
                return _w2_fail(f"Note tool me masla: {e}",
                                "exception")
            if name == "open_note":
                try:
                    _n = nt.find_note(
                        str((args or {}).get("query")
                            or (args or {}).get("title") or ""))
                    if _n:
                        ui_push({"type": "note_open",
                                 "note": _n})
                except Exception:
                    pass
            if name in ("add_note", "update_note"):
                try:
                    ui_push({"type": "graph",
                             "data": _graph_live()})
                except Exception:
                    pass
            return _w2_ok(text)
        if name in ("ask_status", "request_task", "get_report",
                    "list_pending"):
            # Build 13 (Hissa 5): ARB Orchestrator ke 4 generic
            # tools - asal kaam arb_orch_tools module me hai.
            # Manzori wala koi rasta yahan maujood hi nahi.
            arb = _load_sibling("arb_orch_tools")
            if arb is None:
                return _w2_fail("Business tools wala hissa "
                                "(arb_orch_tools) nahi mila.",
                                "tool-nahi")
            try:
                text = arb.HANDLERS[name](args)
            except arb.ArbError as ae:
                return _w2_fail(str(ae), "arb")
            return _w2_ok(text)
    except Exception as e:
        return _w2_fail(f"Tool me masla aya: {e}", "exception")
    return _w2_fail("Ye tool abhi available nahi.", "tool-nahi")


_UIA_CACHE = {"items": [], "at": 0.0, "win": ""}
_RISKY_WORDS = ("send", "bhej", "submit", "post", "publish", "delete", "remove",
                "buy", "pay", "purchase", "order", "checkout", "transfer", "confirm")


def _uia_scan(limit=70):
    """HANDS 2026-12-01: saamne wali window ke kaam ke hisse (button, text
    box, link...) UI Automation se - naam + jagah. ChatGPT/Claude/Muse/
    YouTube/koi bhi app ya site (Chrome/Edge web content bhi deta hai)."""
    _com_ready()
    import uiautomation as auto
    auto.SetGlobalSearchTimeout(2)
    hwnd = ctypes.windll.user32.GetForegroundWindow()
    win = auto.ControlFromHandle(hwnd)
    if win is None:
        return None, []
    wanted = {"ButtonControl", "EditControl", "HyperlinkControl", "ComboBoxControl",
              "CheckBoxControl", "MenuItemControl", "TabItemControl", "ListItemControl",
              "RadioButtonControl", "DocumentControl", "SplitButtonControl"}
    items, t0 = [], time.time()
    # 2026-12-09: Desktop saamne ho to icons ki fehrist (FolderView) aksar WorkerW me hoti hai,
    # Program Manager me nahi - pehle khaali aata tha aur Margus andaze se click karta tha.
    try:
        _cls = win.ClassName or ""
    except Exception:
        _cls = ""
    if _cls in ("Progman", "WorkerW") or (win.Name or "") == "Program Manager":
        for top in auto.GetRootControl().GetChildren():
            try:
                if top.ClassName not in ("Progman", "WorkerW"):
                    continue
                fv = top.ListControl(searchDepth=4, Name="Desktop")
                if not fv.Exists(0.5):
                    continue
                for li in fv.GetChildren():
                    r = li.BoundingRectangle
                    nm = (li.Name or "").strip()
                    if nm and r.width() > 4 and not li.IsOffscreen:
                        items.append({"c": li, "type": "DesktopIcon", "name": nm[:60],
                                      "x": (r.left + r.right) // 2, "y": (r.top + r.bottom) // 2,
                                      "rect": (r.left, r.top, r.right, r.bottom)})
                if items:
                    return "Desktop", items[:limit]
            except Exception:
                continue
    for c, depth in auto.WalkControl(win, includeTop=False, maxDepth=28):
        if time.time() - t0 > 4 or len(items) >= limit:
            break
        try:
            if c.ControlTypeName not in wanted:
                continue
            r = c.BoundingRectangle
            if r.width() < 4 or r.height() < 4 or c.IsOffscreen:
                continue
            nm = (c.Name or "").strip().replace("\n", " ")
            if not nm and c.ControlTypeName not in ("EditControl", "DocumentControl"):
                continue
            items.append({"c": c, "type": c.ControlTypeName.replace("Control", ""),
                          "name": nm[:60], "x": (r.left + r.right) // 2, "y": (r.top + r.bottom) // 2,
                          "rect": (r.left, r.top, r.right, r.bottom)})
        except Exception:
            continue
    return (win.Name or "").strip(), items


def _agent_browser(argv, timeout=45):
    """MARGUS KA APNA BROWSER 2026-12-01: agent-browser (Vercel, Rust) +
    Hermes wala Chromium. Peeche chupke se chalta hai (headless), session
    yaad rehta hai (daemon). Wapas: (ok, text).
    2026-12-06: ab 'margus' session (apna profile + live screen) - User
    interface ke Browser tab me dekh sakta hai Margus kya kar raha hai."""
    try:
        return _mb().ab("margus", argv, timeout=timeout)
    except Exception as e:
        print("BROWSER (margus session) masla, purana tareeqa:", e)
    tools = Path(os.environ.get("LOCALAPPDATA", "")) / "margus-hermes" / "tools"
    exe = next(iter(sorted(tools.glob("agent-browser-*/bin/agent-browser-win32-x64.exe"))), None)
    chrome = next(iter(sorted(tools.glob("chromium-*/chrome-win64/chrome.exe"))), None)
    if exe is None:
        return False, "agent-browser nahi mila (Hermes tools me)."
    env = dict(os.environ)
    if chrome is not None:
        env["AGENT_BROWSER_EXECUTABLE_PATH"] = str(chrome)
    outp = BASE / "shared" / "agent-browser-out.txt"
    try:
        with open(outp, "w", encoding="utf-8") as fh:
            # file me output (pipe nahi) - daemon pipe khula rakhta hai
            r = subprocess.run([str(exe)] + [str(a) for a in argv], stdout=fh,
                               stderr=subprocess.STDOUT, env=env, timeout=timeout,
                               creationflags=0x08000000)
        txt = outp.read_text(encoding="utf-8", errors="replace").strip()
        txt = txt.replace("\u2713", "OK").replace("\u2717", "X")
        return r.returncode == 0, txt
    except subprocess.TimeoutExpired:
        return False, "Browser ne waqt par jawab nahi diya."
    except Exception as e:
        return False, f"Browser me masla: {e}"


# ================= PHASE 3: APP ME LIKHNA / BHEJNA (2026-12-01) =================
APP_LEARNED_FILE = BASE / "shared" / "app-playbooks-learned.json"
_INPUT_WORDS = ("prompt", "message", "ask", "type", "do anything", "chat", "reply",
                "write", "search", "enter a", "compose")


def _app_playbooks():
    pb = {}
    for f in (BASE / "brain" / "apps.json", APP_LEARNED_FILE):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            for k, v in d.items():
                if k.startswith("_") or not isinstance(v, dict):
                    continue
                cur = pb.setdefault(k, {})
                for kk, vv in v.items():
                    if isinstance(vv, list) and isinstance(cur.get(kk), list):
                        cur[kk] = list(dict.fromkeys(vv + cur[kk]))
                    else:
                        cur[kk] = vv
        except Exception:
            pass
    return pb


def _app_play_for(app):
    a = (app or "").strip().lower()
    pb = _app_playbooks()
    for k, v in pb.items():
        if a == k or a in (v.get("aliases") or []):
            return k, v
    for k, v in pb.items():
        if a in k or any(a in x or x in a for x in (v.get("aliases") or [])):
            return k, v
    return a, {"window": [a], "open": a, "input": [], "send": "enter"}


def _app_find_window(words):
    _com_ready()
    import uiautomation as auto
    for w in auto.GetRootControl().GetChildren():
        try:
            nm = (w.Name or "").lower()
            if nm and w.ClassName not in ("Shell_TrayWnd", "Progman") and any(x in nm for x in words):
                return w
        except Exception:
            continue
    return None


def _app_find_input(win, hints):
    """Message box: pehle playbook ke naam, warna sab se neeche wala bara
    likhne ka dabba (Edit/ComboBox/Document jisme ValuePattern ho)."""
    _com_ready()
    import uiautomation as auto
    best, best_score = None, -1
    for attempt in (1, 2):
        for c, d in auto.WalkControl(win, includeTop=False, maxDepth=45):
            try:
                t = c.ControlTypeName
                if t not in ("EditControl", "ComboBoxControl", "DocumentControl"):
                    continue
                r = c.BoundingRectangle
                if c.IsOffscreen or r.width() < 150 or r.height() > 400:
                    continue
                nm = (c.Name or "").lower()
                score = r.top / 10.0
                if any(h in nm for h in hints):
                    score += 1000
                elif any(w in nm for w in _INPUT_WORDS):
                    score += 300
                elif t == "DocumentControl":
                    continue
                if score > best_score:
                    best, best_score = c, score
            except Exception:
                continue
        if best is not None:
            return best
        time.sleep(1.3)   # Chromium apps pehli dafa tree kholti hain
    return None


def _app_input_text(c):
    """Box ka asal text: ValuePattern + andar ke Text hisse (Antigravity jaisi
    apps value update nahi karti, text andar TextControl me hota hai)."""
    parts = []
    try:
        parts.append(c.GetValuePattern().Value or "")
    except Exception:
        pass
    try:
        _com_ready()
        import uiautomation as auto
        for ch, d in auto.WalkControl(c, includeTop=False, maxDepth=6):
            if ch.ControlTypeName == "TextControl" and ch.Name:
                parts.append(ch.Name)
    except Exception:
        pass
    if not any(p.strip() for p in parts):
        try:
            parts.append(c.Name or "")
        except Exception:
            pass
    return " ".join(parts)


def _app_learn(key, title, input_name, send):
    try:
        d = {}
        if APP_LEARNED_FILE.exists():
            d = json.loads(APP_LEARNED_FILE.read_text(encoding="utf-8"))
        e = d.setdefault(key, {"window": [], "input": [], "aliases": [key]})
        if title and title.lower() not in e["window"]:
            e["window"].append(title.lower()[:40])
        if input_name and input_name.lower() not in e["input"]:
            e["input"].insert(0, input_name.lower()[:40])
        e["send"] = send
        e["learned_at"] = time.strftime("%Y-%m-%d %H:%M")
        APP_LEARNED_FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass


def _force_foreground(hwnd):
    """Peeche wala process bhi kisi app ko saamne la sake: Alt-key se
    Windows ka foreground lock khulta hai (WhatsApp wala aazmaya tareeqa).
    True = window sach me saamne hai."""
    try:
        u = ctypes.windll.user32
        for _ in range(3):
            u.keybd_event(0x12, 0, 0, 0)
            u.keybd_event(0x12, 0, 0x0002, 0)
            if u.IsIconic(hwnd):
                u.ShowWindow(hwnd, 9)
            u.BringWindowToTop(hwnd)
            u.SetForegroundWindow(hwnd)
            time.sleep(0.25)
            if u.GetForegroundWindow() == hwnd:
                return True
    except Exception:
        pass
    return False


def _send_to_app(app, text, send=False, confirm=False):
    _com_ready()
    import uiautomation as auto
    auto.SetGlobalSearchTimeout(2)
    key, pb = _app_play_for(app)
    words = [w.lower() for w in (pb.get("window") or [key])]
    win = _app_find_window(words)
    if win is None:
        if pb.get("url"):
            _open_url_ctx(pb["url"], None, None)
        else:
            k2 = pb.get("open") or key
            k2 = k2 if k2 in APPS else (find_app(k2) or k2)
            if not do_open_app(k2):
                return _w2_fail(f"'{app}' na khuli mili, na khul saki. laptop_map se naam check karo.", "not-found")
        for _ in range(24):
            time.sleep(0.5)
            win = _app_find_window(words)
            if win is not None:
                break
        if win is None:
            return _w2_fail(f"'{app}' kholi lekin us ki window nazar nahi aayi.", "no-window")
        time.sleep(1.5)
    if not _force_foreground(win.NativeWindowHandle):
        return _w2_fail(f"'{win.Name}' ko saamne nahi la saka (Windows ne roka) - kuch nahi likha.", "no-focus")
    box = _app_find_input(win, [h.lower() for h in (pb.get("input") or [])])
    if box is None:
        return _w2_fail(f"'{win.Name}' me message likhne ki jagah nahi mili - screen_elements se dekho.", "no-input")
    box_name = (box.Name or box.ControlTypeName)
    if send and not confirm:
        return ("Ruko - ye khatarnak class (send) ka tool hai. "
                f"'{win.Name}' me message bhejna hai. Pehle User se bol kar haan lo, "
                "phir confirm=true ke sath chalao.")
    if text:
        try:
            # FOCUS: coordinates wala click DPI scaling se hat jata tha - pehle UIA
            # SetFocus (bina coordinates), na chale to click.
            if ctypes.windll.user32.GetForegroundWindow() != win.NativeWindowHandle:
                _force_foreground(win.NativeWindowHandle)
            try:
                box.SetFocus()
                time.sleep(0.25)
            except Exception:
                box.Click(simulateMove=False, waitTime=0.2)
            auto.SetClipboardText(text)
            auto.SendKeys("{Ctrl}a", waitTime=0.05)
            auto.SendKeys("{Ctrl}v", waitTime=0.5)
            if text.strip()[:25] not in _app_input_text(box):
                box.Click(simulateMove=False, waitTime=0.2)
                auto.SendKeys("{Ctrl}a", waitTime=0.05)
                auto.SendKeys("{Ctrl}v", waitTime=0.5)
        except Exception as e:
            return _w2_fail(f"Likhte waqt masla: {e}", "exception")
        got = _app_input_text(box)
        typed_ok = text.strip()[:25] in got
        if not typed_ok:
            time.sleep(0.6)
            got = _app_input_text(box)
            typed_ok = text.strip()[:25] in got
    else:
        typed_ok = True
    if not send:
        if typed_ok:
            return _w2_verified(f"'{win.Name}' ke '{box_name}' me likh diya - tasdeeq ho gayi. "
                                "Abhi bheja NAHI - User haan kahe to send=true, confirm=true se bhejo.")
        return _w2_ok(f"'{win.Name}' me paste kiya, lekin box ne text wapas nahi dikhaya - screen dekh kar tasdeeq karo.")
    if not confirm:
        return ("Ruko - ye khatarnak class (send) ka tool hai. "
                f"'{win.Name}' me message bhejna hai. Pehle User se bol kar haan lo, "
                "phir confirm=true ke sath chalao.")
    how = (pb.get("send") or "enter").lower()
    sent_by = "enter"
    try:
        if how.startswith("button:"):
            bname = how.split(":", 1)[1]
            btn = None
            for c, d in auto.WalkControl(win, includeTop=False, maxDepth=45):
                if c.ControlTypeName == "ButtonControl" and (c.Name or "").lower() == bname and not c.IsOffscreen:
                    btn = c
                    break
            if btn is not None:
                btn.Click(simulateMove=False, waitTime=0.3)
                sent_by = how
            else:
                box.Click(simulateMove=False, waitTime=0.1)
                auto.SendKeys("{Enter}", waitTime=0.3)
        elif how == "ctrl+enter":
            auto.SendKeys("{Ctrl}{Enter}", waitTime=0.3)
            sent_by = how
        else:
            auto.SendKeys("{Enter}", waitTime=0.3)
    except Exception as e:
        return _w2_fail(f"Bhejte waqt masla: {e}", "exception")
    gone = False
    for _i in range(10):
        time.sleep(0.4)
        if text.strip()[:25] not in _app_input_text(box):
            gone = True
            break
        # FIX 2026-12-01: Chromium/React apps bhejne ke baad box NAYA bana dete
        # hain - purana element purana text dikhata rehta tha (jhoota "nahi gaya").
        if _i in (2, 5, 8):
            try:
                _fresh = _app_find_input(win, [h.lower() for h in (pb.get("input") or [])])
                if _fresh is not None and text.strip()[:25] not in _app_input_text(_fresh):
                    gone = True
                    break
            except Exception:
                pass
    if gone:
        _app_learn(key, win.Name or "", box.Name or "", sent_by)
        return _w2_verified(f"'{win.Name}' me message bhej diya - box khali ho gaya (tasdeeq).")
    return _w2_fail(f"'{win.Name}' me bhejne ki koshish ki, lekin text ab bhi box me hai - shayad nahi gaya.", "not-sent")


def _self_check():
    """PHASE 4: 'Margus, apna check karo' - safe (sirf parhne wale) tools
    ek sath chalao, har ek ka natija dekho, khulasa wapas."""
    import concurrent.futures as _cf
    checks = [
        ("Battery", lambda: _live_tool_exec_raw("get_battery", {})),
        ("Internet", lambda: _live_tool_exec_raw("network_info", {})),
        ("WiFi radio", lambda: _radio("WiFi")),
        ("Bluetooth radio", lambda: _radio("Bluetooth")),
        ("Hotspot", lambda: _radio("Hotspot")),
        ("Awaaz (volume)", lambda: f"{_master_volume()}"),
        ("Screen dekhna", lambda: "ok" if _take_screenshot("selfcheck") else "FAIL"),
        ("Laptop map", lambda: _laptop_answer("apps")),
        ("Hermes agent", lambda: "ok" if _hermes_up() else ("ok (kaam par chalta hai)" if (_hermes_home() / "bin" / "hermes.exe").exists() else "ok (install nahi)")),
    ]
    for mod in ("margus_danger", "margus_shell", "margus_briefing"):
        checks.append((f"Module {mod}", lambda m=mod: "ok" if _load_sibling(m) is not None else "FAIL: load nahi hua"))
    good, bad, na = [], [], []
    with _cf.ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(fn): lbl for lbl, fn in checks}
        for f in futs:
            lbl = futs[f]
            try:
                r = str(f.result(timeout=45))
            except Exception as e:
                r = f"FAIL: {e}"
            _na = ("battery nahi hai" in r or "laptop me na" in r or "nahi hai is pc" in r.lower()
                   or "not present" in r.lower())
            if lbl == "Awaaz (volume)" and r in ("", "None"):
                try:
                    import sounddevice as _sdq
                    _na = _na or not any(d.get("max_output_channels", 0) > 0 for d in _sdq.query_devices())
                except Exception:
                    _na = True                       # koi awaaz ka device hi nahi
            if lbl == "Hotspot" and r.startswith("ERR"):
                _na = _na or "laptop me na" in str(_radio("WiFi"))       # Wi-Fi hi nahi to hotspot bhi nahi
            if _na:
                na.append(lbl)
            elif (not r or "FAIL" in r or r.startswith("ERR") or r == "None"):
                bad.append(f"{lbl} ({r[:80]})")
            else:
                good.append(lbl)
    try:
        for x in (BASE / "shared" / "screenshots").glob("selfcheck.*"):
            x.unlink()
    except Exception:
        pass
    head = f"Self-check: {len(good)}/{len(good) + len(bad)} theek." + (
        f" (Is PC me nahi hain, is liye nahi gine: {', '.join(na)}.)" if na else "")
    if bad:
        return _w2_fail(head + " Masla: " + "; ".join(bad), "partial")
    return _w2_verified(head + " Sab hisse kaam kar rahe hain: " + ", ".join(good) + ".")


def _wifi_status_line():
    try:
        out = subprocess.run(["netsh", "wlan", "show", "interfaces"], capture_output=True, text=True,
                             timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout or ""
        ssid = next((l.split(":", 1)[1].strip() for l in out.splitlines()
                     if "SSID" in l and "BSSID" not in l and ":" in l), "")
        return f"Network: {ssid}." if ssid else "Abhi kisi network se nahi juda."
    except Exception:
        return ""


def _radio(kind, state="Status"):
    """PHASE 4: margus_radio.ps1 - WiFi/Bluetooth/Hotspot asal toggle; jawab On/Off/ERR."""
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                            str(BASE / "margus_radio.ps1"), "-Kind", kind, "-State", state],
                           capture_output=True, text=True, timeout=40,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return (r.stdout or "").strip().splitlines()[-1] if (r.stdout or "").strip() else "ERR: koi jawab nahi"
    except Exception as e:
        return f"ERR: {e}"


def _radio_tool(kind, label, act):
    want = "On" if act == "on" else "Off"
    got = _radio(kind, want)
    if got == want:
        return _w2_verified(f"{label} {want.upper()} kar diya - dobara check kiya, ab {want.upper()} hai.")
    if got.startswith("ERR"):
        return _w2_fail(f"{label} {want} nahi hua: {got[4:].strip()}", "exception")
    return _w2_fail(f"{label} {want} karne ki koshish ki, lekin ab bhi {got} hai.", "mismatch")


def _window_titles():
    """VERIFY 2026-12-01: dikhti windows ke titles (Win32, ~5ms)."""
    out = []
    try:
        from ctypes import wintypes
        u = ctypes.windll.user32
        CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def _cb(h, l):
            try:
                if u.IsWindowVisible(h):
                    n = u.GetWindowTextLengthW(h)
                    if n:
                        b = ctypes.create_unicode_buffer(n + 1)
                        u.GetWindowTextW(h, b, n + 1)
                        out.append(b.value)
            except Exception:
                pass
            return True
        u.EnumWindows(CB(_cb), 0)
    except Exception:
        pass
    return out


def _wait_window(match, before=None, secs=6.0, gone=False):
    """match (lowercase text) wali window aaye (ya gone=True par chali
    jaye) to True. before diya ho to NAYI window bhi kaafi hai."""
    end = time.time() + secs
    while time.time() < end:
        t = [x.lower() for x in _window_titles()]
        hit = any(match in x for x in t) if match else False
        if gone and not hit:
            return True
        if not gone and (hit or (before is not None and set(t) - set(before))):
            return True
        time.sleep(0.3)
    return False


def _master_volume(set_pct=None):
    """Windows master volume (Core Audio, comtypes). Wapas (pct, muted)
    ya None. set_pct diya ho to pehle set karta hai."""
    try:
        import comtypes
        from comtypes import GUID, COMMETHOD, HRESULT
        from ctypes import POINTER, c_float, c_uint, c_int, c_void_p, byref
        comtypes.CoInitialize()

        class IAudioEndpointVolume(comtypes.IUnknown):
            _iid_ = GUID("{5CDF2C82-841E-4546-9722-0CF74078229A}")
            _methods_ = [
                COMMETHOD([], HRESULT, "RegisterControlChangeNotify", (["in"], c_void_p)),
                COMMETHOD([], HRESULT, "UnregisterControlChangeNotify", (["in"], c_void_p)),
                COMMETHOD([], HRESULT, "GetChannelCount", (["out"], POINTER(c_uint))),
                COMMETHOD([], HRESULT, "SetMasterVolumeLevel", (["in"], c_float), (["in"], c_void_p)),
                COMMETHOD([], HRESULT, "SetMasterVolumeLevelScalar", (["in"], c_float), (["in"], c_void_p)),
                COMMETHOD([], HRESULT, "GetMasterVolumeLevel", (["out"], POINTER(c_float))),
                COMMETHOD([], HRESULT, "GetMasterVolumeLevelScalar", (["out"], POINTER(c_float))),
                COMMETHOD([], HRESULT, "SetChannelVolumeLevel", (["in"], c_uint), (["in"], c_float), (["in"], c_void_p)),
                COMMETHOD([], HRESULT, "SetChannelVolumeLevelScalar", (["in"], c_uint), (["in"], c_float), (["in"], c_void_p)),
                COMMETHOD([], HRESULT, "GetChannelVolumeLevel", (["in"], c_uint), (["out"], POINTER(c_float))),
                COMMETHOD([], HRESULT, "GetChannelVolumeLevelScalar", (["in"], c_uint), (["out"], POINTER(c_float))),
                COMMETHOD([], HRESULT, "SetMute", (["in"], c_int), (["in"], c_void_p)),
                COMMETHOD([], HRESULT, "GetMute", (["out"], POINTER(c_int))),
            ]

        class IMMDevice(comtypes.IUnknown):
            _iid_ = GUID("{D666063F-1587-4E43-81F1-B948E807363F}")
            _methods_ = [COMMETHOD([], HRESULT, "Activate", (["in"], POINTER(GUID)), (["in"], c_uint),
                                   (["in"], c_void_p), (["out"], POINTER(POINTER(comtypes.IUnknown))))]

        class IMMDeviceEnumerator(comtypes.IUnknown):
            _iid_ = GUID("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
            _methods_ = [COMMETHOD([], HRESULT, "EnumAudioEndpoints", (["in"], c_uint), (["in"], c_uint), (["out"], POINTER(c_void_p))),
                         COMMETHOD([], HRESULT, "GetDefaultAudioEndpoint", (["in"], c_uint), (["in"], c_uint), (["out"], POINTER(POINTER(IMMDevice))))]
        en = comtypes.CoCreateInstance(GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}"), IMMDeviceEnumerator, comtypes.CLSCTX_ALL)
        dev = en.GetDefaultAudioEndpoint(0, 1)
        unk = dev.Activate(byref(IAudioEndpointVolume._iid_), comtypes.CLSCTX_ALL, None)
        ep = unk.QueryInterface(IAudioEndpointVolume)
        if set_pct is not None:
            ep.SetMute(0, None)
            ep.SetMasterVolumeLevelScalar(float(set_pct) / 100.0, None)
        return (int(round(ep.GetMasterVolumeLevelScalar() * 100)), bool(ep.GetMute()))
    except Exception as e:
        print("VOLUME read fail:", e)
        return None


def _update_check_run():
    """update_check ka asal (sust) hissa - peeche ke thread se."""
    return _live_tool_exec("__update_check_real__", {})


def _overlay_ruler(im):
    """FIX 2026-12-01: model ko jagah sahi parhne do - kinaron par 0-1000 ka
    paimana (har 100 par number) aur mouse ki jagah laal ring."""
    from PIL import ImageDraw
    im = im.convert("RGB")
    d = ImageDraw.Draw(im)
    w, h = im.size
    for k in range(0, 1001, 50):
        x, y = int(k * (w - 1) / 1000), int(k * (h - 1) / 1000)
        big = k % 100 == 0
        L = 14 if big else 7
        for ln in (((x, 0), (x, L)), ((x, h - 1 - L), (x, h - 1)),
                   ((0, y), (L, y)), ((w - 1 - L, y), (w - 1, y))):
            d.line(ln, fill=(255, 230, 0), width=2 if big else 1)
        if big and 0 < k < 1000:
            d.text((x + 3, 14), str(k), fill=(255, 230, 0))
            d.text((16, y - 6), str(k), fill=(255, 230, 0))
    try:
        cx, cy = _cursor_px()
        sw, sh = _phys_size()
        cx, cy = cx * w / sw, cy * h / sh
        for r_, col in ((15, (255, 255, 255)), (13, (255, 0, 0))):
            d.ellipse((cx - r_, cy - r_, cx + r_, cy + r_), outline=col, width=3)
        d.line((cx - 5, cy, cx + 5, cy), fill=(255, 0, 0), width=2)
        d.line((cx, cy - 5, cx, cy + 5), fill=(255, 0, 0), width=2)
    except Exception:
        pass
    return im


_MARK_COLORS = [(255, 59, 48), (0, 199, 190), (255, 149, 0), (88, 86, 214),
                (52, 199, 89), (255, 45, 85), (0, 122, 255), (175, 82, 222)]


def _draw_marks(im, items):
    """BATCH 1 2026-12-05 (Set-of-Mark): har button/box par rangeen dabba
    aur us ka number - model number parh kar use_element(number) chalaye,
    andaza nahi. UIA ke asal (physical) pixel -> tasveer ke pixel."""
    from PIL import ImageDraw, ImageFont
    im = im.convert("RGB")
    d = ImageDraw.Draw(im)
    sw, sh = _phys_size()
    w, h = im.size
    kx, ky = w / sw, h / sh
    try:
        font = ImageFont.truetype("arialbd.ttf", max(14, int(h / 60)))
    except Exception:
        font = ImageFont.load_default()
    for i, it in enumerate(items):
        rc = it.get("rect")
        if not rc:
            continue
        col = _MARK_COLORS[i % len(_MARK_COLORS)]
        l, t, r, b = rc[0] * kx, rc[1] * ky, rc[2] * kx, rc[3] * ky
        d.rectangle((l, t, r, b), outline=col, width=2)
        lab = str(i)
        tw = d.textlength(lab, font=font) + 6
        th = font.size + 4 if hasattr(font, "size") else 14
        lx, ly = max(0, l), max(0, t - th) if t - th >= 0 else t
        d.rectangle((lx, ly, lx + tw, ly + th), fill=col)
        d.text((lx + 3, ly + 1), lab, fill=(255, 255, 255), font=font)
    return im


def _take_screenshot(tag, marks=None):
    """Screen ki tasveer - .b64 file ka rasta do (Live client usi file ko
    model ki aankhon tak bhejta hai). FAST 2026-11-29: pehle process ke
    andar PIL se (~0.1s, 1280px JPEG); na chale to purana shot.ps1."""
    try:
        from PIL import ImageGrab
        import io, base64 as _b64
        im = ImageGrab.grab()
        if marks:
            try:
                im = _draw_marks(im, marks)
            except Exception:
                pass
        else:
            try:
                im = _overlay_ruler(im)
            except Exception:
                pass
        w, h = im.size
        if w > 1280:
            im = im.resize((1280, int(h * 1280 / w)))
        bio = io.BytesIO()
        im.convert("RGB").save(bio, "JPEG", quality=70)
        d = BASE / "shared" / "screenshots"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{tag}.jpg").write_bytes(bio.getvalue())
        p = d / f"{tag}.b64"
        p.write_text(_b64.b64encode(bio.getvalue()).decode(), encoding="ascii")
        return str(p)
    except Exception:
        pass
    try:
        d = BASE / "shared" / "screenshots"
        d.mkdir(parents=True, exist_ok=True)
        jpg = d / f"{tag}.jpg"
        p = d / f"{tag}.b64"
        env = dict(os.environ)
        env["SHOT_JPG"] = str(jpg)
        ps = ("Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
              "$b=New-Object Drawing.Bitmap("
              "[Windows.Forms.Screen]::PrimaryScreen.Bounds.Width,"
              "[Windows.Forms.Screen]::PrimaryScreen.Bounds.Height); "
              "$g=[Drawing.Graphics]::FromImage($b); "
              "$g.CopyFromScreen(0,0,0,0,$b.Size); "
              "$b.Save($env:SHOT_JPG,[Drawing.Imaging.ImageFormat]::Jpeg)")
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            env=env, capture_output=True, timeout=25)
        if jpg.exists() and jpg.stat().st_size > 0:
            import base64 as _b64
            p.write_text(_b64.b64encode(jpg.read_bytes()).decode("ascii"),
                         encoding="ascii")
            return str(p)
    except Exception:
        pass
    return None


def _known_folder(kind):
    """Windows ki ASAL jagah registry se (OneDrive wali
    redirection samait) - Desktop / Documents / Downloads."""
    reg_names = {"Desktop": "Desktop", "Documents": "Personal",
                 "Downloads":
                 "{374DE290-123F-4565-9164-39C4925E467B}"}
    try:
        import winreg
        with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion"
                r"\Explorer\User Shell Folders") as k:
            v, _ = winreg.QueryValueEx(k, reg_names[kind])
            return Path(os.path.expandvars(v)).resolve()
    except Exception:
        return (Path.home() / kind).resolve()


def _file_root_check(raw):
    """Multi-drive safe path check (margus_shell par delegate;
    OS folders aur AppData blocked, Desktop/Documents/Downloads/
    BASE aur D:\\, E:\\ drives allowed)."""
    # 2026-12-09: 'Desktop/X' / 'Downloads\\X' -> Desktop\\Desktop\\X ban jata tha (sab file tools me)
    try:
        _rel = _user_rel_path(raw)
        if _rel is not None:
            raw = str(_rel)
    except Exception:
        pass
    sh = _shell()
    if sh is not None:
        return sh.check_file_path(raw, BASE, _known_folder)
    try:
        p = Path(raw).expanduser()
        if not p.is_absolute():
            p = _known_folder("Desktop") / p
        p = p.resolve()
        roots = [_known_folder(d)
                 for d in ("Desktop", "Documents", "Downloads")]
        roots.append(BASE.resolve())
        for r in roots:
            if p == r or r in p.parents:
                return p
    except Exception:
        pass
    return None


def _resolve_bare_name(raw_name):
    """Build F (User ka faisla 2026-10-29): bare naam (bina
    jagah ke) Desktop / Documents / Downloads ki upari satah
    par dhoondho - files AUR folders. Wapas:
      ("one", Path)        ek hi pakka match
      ("close-one", Path)  ek hi milta-julta match
      ("many", [Path...])  ek se zyada - guess mana hai
      ("none", [naam...])  koi nahi (tajweezain khaali ho
                           sakti hain)"""
    name = (raw_name or "").strip()
    if not name:
        return ("none", [])
    roots = [_known_folder(d)
             for d in ("Desktop", "Documents", "Downloads")]
    exact = []
    all_names = {}
    try:
        for r in roots:
            if not r.exists():
                continue
            for cand in r.iterdir():
                all_names.setdefault(cand.name, []).append(cand)
                if cand.name.lower() == name.lower():
                    exact.append(cand)
    except Exception:
        pass
    if len(exact) == 1:
        return ("one", exact[0])
    if len(exact) > 1:
        return ("many", exact)
    # Normalized exact: sirf a-z0-9 rakho - "New folder 2"
    # aur "New folder (2)" ek hi ban jate hain (boli me
    # brackets sunai nahi dete).
    def _norm(s):
        return "".join(ch for ch in s.lower()
                       if ch.isalnum())
    nq = _norm(name)
    nexact = []
    for nm, paths in all_names.items():
        if _norm(nm) == nq:
            nexact.extend(paths)
    if len(nexact) == 1:
        return ("one", nexact[0])
    if len(nexact) > 1:
        return ("many", nexact)
    try:
        import difflib
        close = difflib.get_close_matches(
            name, list(all_names.keys()), n=4, cutoff=0.45)
    except Exception:
        close = []
    found = []
    for c in close:
        found.extend(all_names.get(c, []))
    if len(found) == 1:
        return ("close-one", found[0])
    if len(found) > 1:
        return ("many", found)
    return ("none", close)


REMINDERS_FILE = BASE / "shared" / "reminders.json"


def _reminders_load():
    try:
        return json.loads(
            REMINDERS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _reminders_save(items):
    try:
        REMINDERS_FILE.write_text(
            json.dumps(items, ensure_ascii=False),
            encoding="utf-8")
    except Exception:
        pass


def _queue_inject(text):
    """Inject queue me daalo - file mehfooz rehti hai jab tak
    live session use utha na le. Ek ke upar dusra likhne se
    khabar ghayab NAHI hoti (purana reminder bug)."""
    try:
        qd = BASE / "shared" / "inject-queue"
        qd.mkdir(parents=True, exist_ok=True)
        p = qd / f"q-{int(time.time() * 1000)}.txt"
        n = 2
        while p.exists():
            p = qd / f"q-{int(time.time() * 1000)}-{n}.txt"
            n += 1
        p.write_text(text, encoding="utf-8")
        return True
    except Exception:
        return False


def _reminder_loop():
    """Waqt pura ho to reminder Live session me bhejo - model
    bol kar yaad dilayega. 15 second par nazar."""
    while True:
        try:
            items = _reminders_load()
            now = time.time()
            due = [r for r in items
                   if not r.get("done")
                   and float(r.get("at", 0)) <= now]
            for r in due:
                note = ("Reminder ka waqt ho gaya hai. "
                        "User ko bol kar yaad dilao: "
                        + str(r.get("text", "")))
                if not _queue_inject(note):
                    continue
                r["done"] = True
                ui("sys", "Reminder: " + str(r.get("text", "")))
                _diary_add("Reminder chalaya: "
                           + str(r.get("text", "")))
                _notify_send("reminder_due",
                             "Reminder ka waqt ho gaya hai")
            if due:
                _reminders_save(items)
                _push_today_reminders()
        except Exception:
            pass
        time.sleep(15)


def _wa_activate():
    ps_run("(New-Object -ComObject WScript.Shell).AppActivate("
           "'WhatsApp')")


def _wa_front_rect():
    """WhatsApp window ko ZABARDASTI aage lao aur us ka rect do.

    Parakh 2026-10-27 12:58: purana AppActivate aksar window aage
    nahi lata tha (Windows ki foreground lock) - Enter Jarvis ki
    apni window me chala jata tha aur message NAHI jata tha,
    halanke tool 'bhej diya' keh deta tha. Ab Alt-key wale tareeqe
    se foreground lo, aur bhejna CLICK se hoga (Enter se nahi)."""
    try:
        from ctypes import wintypes
        u = ctypes.windll.user32
        u.SetProcessDPIAware()
        found = []
        WNDENUMPROC = ctypes.WINFUNCTYPE(
            wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def _cb(hwnd, lparam):
            try:
                if not u.IsWindowVisible(hwnd):
                    return True
                n = u.GetWindowTextLengthW(hwnd)
                if n:
                    buf = ctypes.create_unicode_buffer(n + 1)
                    u.GetWindowTextW(hwnd, buf, n + 1)
                    if buf.value.strip() == "WhatsApp":
                        found.append(hwnd)
                        return False
            except Exception:
                pass
            return True

        u.EnumWindows(WNDENUMPROC(_cb), 0)
        if not found:
            return None
        hwnd = found[0]
        u.keybd_event(0x12, 0, 0, 0)        # Alt down (lock bypass)
        u.keybd_event(0x12, 0, 0x0002, 0)   # Alt up
        u.ShowWindow(hwnd, 9)               # SW_RESTORE
        u.SetForegroundWindow(hwnd)
        time.sleep(0.4)
        return hwnd
    except Exception:
        return None


def _dpi_thread():
    """FIX 2026-12-01: is thread ko per-monitor DPI aware karo - 150% scaling
    par bhi asal (physical) pixels. Process-wide SetProcessDPIAware dusre
    threads/WebView ki wajah se kabhi lagta nahi tha."""
    try:
        ctypes.windll.user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _phys_size():
    _dpi_thread()
    u = ctypes.windll.user32
    return (u.GetSystemMetrics(0) or 1920), (u.GetSystemMetrics(1) or 1080)


def _mouse_input(px, py, flags_seq):
    """SendInput ABSOLUTE (0-65535) - DPI scaling ka koi asar nahi."""
    from ctypes import wintypes

    class _MI(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                    ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                    ("dwExtraInfo", ctypes.c_size_t)]

    class _U(ctypes.Union):
        _fields_ = [("mi", _MI), ("pad", ctypes.c_byte * 32)]

    class _IN(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _U)]

    sw, sh = _phys_size()
    ax = int(round(max(0, min(sw - 1, px)) * 65535 / max(1, sw - 1)))
    ay = int(round(max(0, min(sh - 1, py)) * 65535 / max(1, sh - 1)))
    u = ctypes.windll.user32
    for fl in (0x0001,) + tuple(flags_seq):          # pehle MOVE, phir buttons
        i = _IN()
        i.type = 0
        i.u.mi = _MI(ax, ay, 0, fl | 0x8000, 0, 0)
        u.SendInput(1, ctypes.byref(i), ctypes.sizeof(_IN))
        time.sleep(0.04)


def _click_xy(x, y, button="left"):
    if button == "right":
        _mouse_input(x, y, (0x0008, 0x0010))
    else:
        _mouse_input(x, y, (0x0002, 0x0004))


def _cursor_px():
    from ctypes import wintypes
    _dpi_thread()
    pt = wintypes.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def _element_at(px, py):
    """Us pixel par kaunsi cheez hai (UI Automation) - click ki tasdeeq."""
    try:
        _com_ready()
        import uiautomation as auto
        c = auto.ControlFromPoint(int(px), int(py))
        if c is None:
            return ""
        nm = " ".join((c.Name or "").split())[:60]
        kind = c.ControlTypeName.replace("Control", "")
        win = ""
        try:
            tw = c.GetTopLevelControl()
            win = (tw.Name or "")[:40] if tw else ""
        except Exception:
            pass
        return f"{kind} '{nm}'" + (f" (window: {win})" if win else "")
    except Exception:
        return ""


def _press_enter_si():
    """Enter SendInput se (naya, mazboot tareeqa). keybd_event
    purana hai aur WebView2 aksar use nazar-andaz kar deta hai."""
    try:
        class _KI(ctypes.Structure):
            _fields_ = [("wVk", ctypes.c_ushort),
                        ("wScan", ctypes.c_ushort),
                        ("dwFlags", ctypes.c_ulong),
                        ("time", ctypes.c_ulong),
                        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]

        class _IU(ctypes.Union):
            _fields_ = [("ki", _KI)]

        class _INP(ctypes.Structure):
            _fields_ = [("type", ctypes.c_ulong), ("u", _IU)]

        u = ctypes.windll.user32
        scan = u.MapVirtualKeyW(0x0D, 0)

        def _mk(flags):
            e = _INP()
            e.type = 1
            e.u.ki.wVk = 0x0D
            e.u.ki.wScan = scan
            e.u.ki.dwFlags = flags
            return e

        n = u.SendInput(2, (_INP * 2)(_mk(0), _mk(2)),
                        ctypes.sizeof(_INP))
        if n == 2:
            return True
    except Exception:
        pass
    press_key(0x0D)  # purana rasta backup
    return True


_WA_PROBE_PS1 = r"""
param([string]$mode,[int]$x,[int]$y,[int]$w,[int]$h,[string]$base)
Add-Type -AssemblyName System.Drawing
$bmp = New-Object System.Drawing.Bitmap($w,$h)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($x,$y,0,0,$bmp.Size)
$g.Dispose()
if ($mode -eq 'save') {
  $bmp.Save($base,[System.Drawing.Imaging.ImageFormat]::Png)
  $bmp.Dispose(); "saved"; exit
}
$old = [System.Drawing.Image]::FromFile($base)
$sum=0.0; $sq=0.0; $dsum=0.0; $n=0
for ($yy=0; $yy -lt $h; $yy+=2) { for ($xx=0; $xx -lt $w; $xx+=2) {
  $px=$bmp.GetPixel($xx,$yy); $v=($px.R+$px.G+$px.B)/3.0
  $sum+=$v; $sq+=$v*$v
  $q=$old.GetPixel($xx,$yy); $u=($q.R+$q.G+$q.B)/3.0
  $dsum+=[Math]::Abs($v-$u); $n++
} }
$mean=$sum/$n; $var=$sq/$n-$mean*$mean; $diff=$dsum/$n
"var=$([Math]::Round($var,1)) diff=$([Math]::Round($diff,2))"
$bmp.Dispose(); $old.Dispose()
"""


def _wa_strip(hwnd, mode):
    """Editor (type karne wale khane) ki patti ki tasveer-naap.
    mode='save' -> baseline; mode='check' -> (var, diff) ya None.
    Khana = window ke neeche wali line jahan message likha hota
    hai; bhej jane par ye patti saaf ho jati hai."""
    try:
        from ctypes import wintypes
        u = ctypes.windll.user32
        r = wintypes.RECT()
        if not u.GetWindowRect(hwnd, ctypes.byref(r)):
            return None
        w = r.right - r.left
        x = r.left + int(w * 0.36) + 55
        y = r.bottom - 66
        pw = min(430, r.right - 80 - x)
        ph = 34
        if pw < 120:
            return None
        ps1 = BASE / "shared" / "wa_probe.ps1"
        if not ps1.exists():
            ps1.write_text(_WA_PROBE_PS1, encoding="utf-8")
        base = str(BASE / "shared" / "wa-strip-base.png")
        out = ps_run('Set-ExecutionPolicy -Scope Process Bypass '
                     f'-Force; & "{ps1}" -mode {mode} -x {x} -y {y} '
                     f'-w {pw} -h {ph} -base "{base}"', timeout=20)
        if mode == "save":
            return "saved" if out and "saved" in out else None
        m = re.search(r"var=([\d.]+) diff=([\d.]+)", out or "")
        if m:
            return (float(m.group(1)), float(m.group(2)))
    except Exception:
        pass
    return None


def _wa_editor():
    """WhatsApp ka message box (UI Automation): EditControl 'Type a message to ...'."""
    try:
        _com_ready()
        import uiautomation as auto
        w = auto.WindowControl(searchDepth=1, Name="WhatsApp")
        if not w.Exists(1):
            return None
        for c, _d in auto.WalkControl(w, maxDepth=30):
            if c.ControlTypeName == "EditControl" and (c.Name or "").startswith("Type a message"):
                return c
    except Exception:
        pass
    return None


def _wa_editor_text(ed):
    try:
        return (ed.GetValuePattern().Value or "").strip()
    except Exception:
        return None


def _wa_send_verified():
    """2026-12-08 naya (User ki parakh): purana tareeqa pixel-patti naap kar 'nahi gaya'
    samajh leta tha aur phir khaane ke right-bottom par click karta tha - message ja
    chuka ho to wahan MIC hota hai -> voice note record/bhej deta tha. Ab tasdeeq UI
    Automation se: message box ka text khaali = gaya. Koi andha click NAHI; doosri
    koshish sirf Enter, teesri sirf us button par jis ka naam 'Send' ho.
    Natija: 'sent' / 'failed' / 'unknown' / 'window'."""
    hwnd = _wa_front_rect()
    if not hwnd:
        return "window"
    try:
        u = ctypes.windll.user32
        if u.GetForegroundWindow() != hwnd:
            u.SetForegroundWindow(hwnd)
            time.sleep(0.4)
    except Exception:
        pass
    ed = None
    _t0 = time.time()
    while time.time() - _t0 < 8:           # 2026-12-09: abhi load ho rahi window ka tree der se banta hai
        ed = _wa_editor()
        if ed is not None:
            break
        time.sleep(0.8)
    if ed is None:
        return "unknown"
    before = _wa_editor_text(ed)
    if before == "":
        return "unknown"               # khaana pehle hi khaali - kuch bhejne ko nahi
    for _try in range(3):
        try:
            ed.SetFocus()
        except Exception:
            pass
        time.sleep(0.25)
        if _try < 2:
            _press_enter_si()
        else:
            try:
                _com_ready()
                import uiautomation as auto
                w = auto.WindowControl(searchDepth=1, Name="WhatsApp")
                btn = None
                for c, _d in auto.WalkControl(w, maxDepth=30):
                    if c.ControlTypeName == "ButtonControl" and (c.Name or "").strip().lower() == "send":
                        btn = c
                        break
                if btn is not None:
                    btn.Click(simulateMove=False, waitTime=0.2)
            except Exception:
                pass
        time.sleep(1.2)
        now = _wa_editor_text(ed)
        if now == "":
            return "sent"
        if now is None:
            return "unknown"
    return "failed"

def _wa_clear_click():
    """Draft ka text saaf karo. Review 2026-12-14: pehle seedha Ctrl+A + Backspace dabate the -
    WhatsApp saamne na aaye to ye keys User ki SAAMNE WALI app (Word, chat...) ka sara likha mita
    sakti thin. Ab: pehle UI Automation se khaana khaali karo; keys sirf tab jab WhatsApp waqai saamne ho."""
    ed = _wa_editor()
    if ed is not None:
        try:
            ed.GetValuePattern().SetValue("")
            if (_wa_editor_text(ed) or "") == "":
                return True
        except Exception:
            pass
    hwnd = _wa_front_rect()
    if not hwnd:
        return False
    try:
        if ctypes.windll.user32.GetForegroundWindow() != hwnd:
            return False               # WhatsApp saamne nahi - kisi aur app me keys NAHI dabani
    except Exception:
        return False
    key_combo(0x11, 0x41)  # Ctrl+A
    time.sleep(0.2)
    press_key(0x08)        # Backspace
    return True


def _orb_front():
    """Orb (Jarvis) window ko sab se aage lao - tasdeeq ke liye."""
    try:
        from ctypes import wintypes
        ctypes.windll.user32.SetProcessDPIAware()
        found = []
        WNDENUMPROC = ctypes.WINFUNCTYPE(
            wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def _cb(hwnd, lparam):
            try:
                n = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
                if n:
                    buf = ctypes.create_unicode_buffer(n + 1)
                    ctypes.windll.user32.GetWindowTextW(hwnd, buf, n + 1)
                    cls = ctypes.create_unicode_buffer(64)
                    ctypes.windll.user32.GetClassNameW(hwnd, cls, 64)
                    if (buf.value.strip() == "Jarvis"
                            and cls.value.startswith("Chrome")):
                        found.append(hwnd)
                        return False
            except Exception:
                pass
            return True

        ctypes.windll.user32.EnumWindows(WNDENUMPROC(_cb), 0)
        if found:
            ctypes.windll.user32.ShowWindow(found[0], 9)  # SW_RESTORE
            ctypes.windll.user32.SetForegroundWindow(found[0])
    except Exception:
        pass


HERMES_GW = {"proc": None}
HERMES_API = "http://127.0.0.1:8642"


def _hermes_home():
    return Path(os.environ.get("LOCALAPPDATA", "")) / "margus-hermes"


def _hermes_key():
    try:
        return (BASE / "shared" / "hermes-api-key.txt").read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def _hermes_up(timeout=2):
    try:
        import urllib.request as _u
        with _u.urlopen(HERMES_API + "/health", timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


_HERMES_USED = [0.0]


def _hermes_idle_stopper():
    """Jo gateway Margus ne chalaya tha, 15 minute bina kaam ke ho to band (RAM wapas)."""
    while True:
        time.sleep(60)
        try:
            p = HERMES_GW.get("proc")
            if p is not None and p.poll() is None and time.time() - _HERMES_USED[0] > 900:
                p.terminate()
                HERMES_GW["proc"] = None
                print("HERMES: 15 minute khali - gateway band (RAM bachao)")
        except Exception:
            pass


def _hermes_gateway_ensure(wait=40):
    """Hermes ka gateway (API server, port 8642) chalu karo jab kaam ho. 2026-12-23: ab boot par
    nahi, pehle kaam par; 15 minute khali rehne par _hermes_idle_stopper band kar deta hai.
    Settings margus-hermes/.env me hain (API_SERVER_*). True = tayyar."""
    _HERMES_USED[0] = time.time()
    if _hermes_up():
        return True
    home = _hermes_home()
    exe = home / "bin" / "hermes.exe"
    if not exe.exists() or not _hermes_key():
        return False
    p = HERMES_GW.get("proc")
    if p is None or p.poll() is not None:
        env = dict(os.environ)
        env["HERMES_HOME"] = str(home)
        try:
            out = open(BASE / "shared" / "hermes-gw-out.txt", "w", encoding="utf-8")
            HERMES_GW["proc"] = subprocess.Popen(
                [str(exe), "gateway", "run"], cwd=str(home), env=env,
                stdout=out, stderr=subprocess.STDOUT, creationflags=0x08000000)
            print("HERMES: gateway (API server) chalaya")
        except Exception as e:
            print("HERMES: gateway nahi chala:", e)
            return False
    end = time.time() + wait
    while time.time() < end:
        if _hermes_up():
            return True
        time.sleep(1)
    return False


def _hermes_gateway_stop():
    for p in (HERMES_GW.get("proc"), HERMES_DASH.get("proc")):
        if p is not None and p.poll() is None:
            try:
                p.terminate()
            except Exception:
                pass
    # Margus band = us ke browser bhi band (muse/margus daemons)
    try:
        if _MUSE["mod"] is not None:
            for s in _mb().SESSIONS:
                if _mb().alive(s):
                    _mb().ab(s, ["close"], timeout=10)
    except Exception:
        pass


def _hermes_run_api(task, on_progress):
    """Hermes /v1/runs: kaam bhejo, events (tool.started ...) parho.
    Wapas: (ok, text). on_progress(label) har tool par."""
    import urllib.request as _u
    H = {"Authorization": "Bearer " + _hermes_key(), "Content-Type": "application/json"}
    req = _u.Request(HERMES_API + "/v1/runs", method="POST", headers=H,
                     data=json.dumps({"input": task}).encode("utf-8"))
    r = json.loads(_u.urlopen(req, timeout=30).read().decode("utf-8"))
    rid = r.get("run_id") or r.get("id")
    if not rid:
        return False, "Hermes ne kaam ka number nahi diya."
    HERMES_STATE["run_id"] = rid
    ev = _u.Request(f"{HERMES_API}/v1/runs/{rid}/events", headers=H)
    with _u.urlopen(ev, timeout=900) as st:
        for raw in st:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            try:
                e = json.loads(line[5:])
            except Exception:
                continue
            et = e.get("event") or e.get("type")
            if et == "tool.started":
                try:
                    on_progress(f"{e.get('tool') or 'tool'}: {(e.get('preview') or '')[:50]}")
                except Exception:
                    pass
            elif et == "run.completed":
                return True, str(e.get("output") or "").strip() or "Hermes ne kaam kar diya (khaali jawab)."
            elif et in ("run.failed", "run.cancelled"):
                return False, "Hermes ka kaam ruk gaya: " + str(e.get("error") or et)[:300]
    return False, "Hermes ka jawab beech me kat gaya."


def _inject_report(text):
    """Build S: lambi report ko jumlon ke hisabon me todo —
    pehla hissa live-inject se (awaaz jaldi shuru), baqi
    queue se tartib me. Ek hi bari inject par model der se
    bolna shuru karta tha; chunking se pehli awaaz tez ati
    hai (apni seekh, apna code)."""
    import re as _re
    text = (text or "").strip()
    if not text:
        return
    parts = []
    cur = ""
    for s in _re.split(r"(?<=[.!?])\s+", text):
        if len(cur) + len(s) + 1 <= 500 or not cur:
            cur = (cur + " " + s).strip() if cur else s
        else:
            parts.append(cur)
            cur = s
    if cur:
        parts.append(cur)
    parts = parts[:4]
    if not parts:
        return
    _live_inject("Hermes ki report User ko sunao: "
                 + parts[0])
    for p in parts[1:]:
        _queue_inject(
            "Hermes ki report ka agla hissa User ko "
            "sunao: " + p)
    # Hermes ka kaam khatam - us ki chat foran Margus ki yaad me (1.5 min baad, Hermes likh le)
    threading.Timer(90.0, _hermes_sync).start()


def _live_inject(text):
    """Live session ko beech me khabar do - client isay parh kar
    model ko bata deta hai, phir model bol kar report karta hai."""
    try:
        LIVE_INJECT_FILE.write_text(text, encoding="utf-8")
    except Exception:
        pass


SELFTEST_STATE = {"running": False, "last": ""}


def _selftest_start(nightly=False):
    """Asli self-test peeche chalao; foran wapas aao. Khatam par Margus ko khabar.
    nightly=True: raat ko chupke se; natija subah sunaya jata hai."""
    if SELFTEST_STATE["running"]:
        return _w2_ok("Self-test pehle se chal raha hai - report thori der me aayegi.")
    st = _load_sibling("margus_selftest")
    if st is None:
        return _w2_fail("margus_selftest load nahi hua.", "module")
    SELFTEST_STATE["running"] = True

    def _shot():
        pth = _take_screenshot("selftest")
        return bool(pth), (pth or "screenshot nahi bani")

    def _usb():
        d = _usb_drives()
        return True, (", ".join(f"{a} {b} ({c} GB khaali)" for a, b, c in d) or "abhi koi USB nahi laga (pehchan chal rahi hai)")

    def _brain():
        b = _load_sibling("margus_llm").get_brain(BASE, log=lambda *a: None)
        t0 = time.time()
        out = b.step("Reply by calling the tool.", [{"role": "user", "text": "Call ping.", "images": []}],
                     [{"name": "ping", "description": "health check", "params": {}, "required": []}])
        ok = any(c.get("name") == "ping" for c in out.get("calls") or [])
        return ok, f"{getattr(b, 'label', 'brain')} ne {time.time() - t0:.1f}s me jawab diya" + ("" if ok else " (tool call nahi kiya)")

    def _glow():
        import subprocess
        tf = BASE / "shared" / "glow-selftest.txt"
        tf.write_text("test", encoding="utf-8")
        pr = subprocess.Popen(_child_cmd("glow", str(tf)), cwd=str(BASE), creationflags=0x08000000)
        time.sleep(2.5)
        alive = pr.poll() is None
        tf.unlink(missing_ok=True)
        time.sleep(1.5)
        gone = pr.poll() is not None
        if not gone:
            pr.kill()
        return alive and gone, ("glow chali aur flag hatne par band hui" if alive and gone
                                else f"glow chali={alive}, band hui={gone}")

    def _mind_skills():
        mm, c = _mind()._db()
        with mm._lock:
            n_apps = c.execute("SELECT COUNT(*) FROM app_maps").fetchone()[0]
        return True, f"{n_apps} apps/websites ki samajh memory me"

    extra = {"shot": _shot, "usb": _usb, "brain": _brain, "glow": _glow, "mind_skills": _mind_skills,
             "contacts": len(CONTACTS)}

    def _prog(n, name, status):
        if status != "PASS" or n % 6 == 0:
            try:
                ui("sys", f"\U0001F9EA Self-test {n}: {name} - {status}")
            except Exception:
                pass

    def _work():
        try:
            if not nightly:
                ui_card("Self-test shuru", "Har tool asal me chala kar dekh raha hun (kuch bhejna/badalna nahi).")
            r = st.run(BASE, _live_tool_exec, extra, progress=None if nightly else _prog)
            msg = st.summary(r)
            SELFTEST_STATE["last"] = msg
            _diary_add(("RAAT KI JAANCH: " if nightly else "") + msg[:300])
            if nightly:
                bad = [x for x in r.get("rows", []) if x["status"] not in ("PASS", "SKIP")]
                NIGHTLY_FILE.write_text(json.dumps({"date": time.strftime("%Y-%m-%d"), "summary": msg,
                                                    "bad": len(bad), "told": False, "file": r.get("file")},
                                                   ensure_ascii=False), encoding="utf-8")
            else:
                ui_card("Self-test report", msg[:600])
                _queue_inject(msg + f" Poori report: {r.get('file')}. User ko mukhtasar aur SACH batao - "
                              "jo fail/kamzor hai wo saaf bolo.")
        except Exception as e:
            _queue_inject(f"Self-test beech me ruk gaya: {e}. User ko sach batao.")
        finally:
            SELFTEST_STATE["running"] = False

    threading.Thread(target=_work, daemon=True, name="selftest").start()
    return _w2_ok("Self-test SHURU ho gaya - ~1-2 minute me asal report aayegi (har tool sach me chal raha hai). "
                  "Abhi natije ka andaza mat lagao.")


NIGHTLY_FILE = BASE / "shared" / "self-test" / "last-nightly.json"


def _nightly_loop():
    """2026-12-09 (roadmap 1): raat 3 baje khud self-test; subah (7-12) pehli dafa masle sunao."""
    while True:
        time.sleep(300)
        try:
            now = datetime.now()
            today = now.strftime("%Y-%m-%d")
            last = {}
            try:
                last = json.loads(NIGHTLY_FILE.read_text(encoding="utf-8"))
            except Exception:
                pass
            busy = DOER_STATE.get("doer") is not None and getattr(DOER_STATE.get("doer"), "status", "") == "running"
            if now.hour == 3 and last.get("date") != today and not busy and not SELFTEST_STATE["running"]:
                NIGHTLY_FILE.parent.mkdir(parents=True, exist_ok=True)
                _selftest_start(nightly=True)
            elif 9 <= now.hour < 12 and last.get("date") == today and not last.get("told"):   # proactive-help: 09:00-21:30
                last["told"] = True
                NIGHTLY_FILE.write_text(json.dumps(last, ensure_ascii=False), encoding="utf-8")
                if last.get("bad"):
                    _queue_inject("RAAT KI JAANCH (3 baje): " + last.get("summary", "") +
                                  " - User se baat shuru ho to pehle ye mukhtasar batao.")
                else:
                    ui("sys", "\u2705 Raat ki jaanch: sab tools theek. " + last.get("summary", "")[:120])
        except Exception as e:
            print("NIGHTLY:", e)


threading.Thread(target=_nightly_loop, daemon=True, name="nightly-selftest").start()


def _apps_index_boot():
    time.sleep(20)
    try:
        _ma = _load_sibling("margus_apps")
        if _ma:
            _ma.build(BASE)
    except Exception as e:
        print("APP INDEX build:", e)


threading.Thread(target=_apps_index_boot, daemon=True, name="apps-index").start()


# ===== KAAM KA BANTWARA (2026-12-09, User: "jo Margus ke kaam wo Margus ke paas, jo Hermes ke
# wo Hermes ke paas") =====
#   Margus (awaaz + seedhe tools) : baat-cheet, foran hone wale chhote kaam
#   Doer   (Margus ke haath)      : screen / apps / User ke login wala browser - click wala kaam
#   Hermes (back office)          : research, likhna, coding/scripts, bohat si files, scheduled, lamba kaam
_HERMES_WORDS = ("research", "tahqeeq", "report bana", "report likh", "report tayyar", "khulasa", "summary",
                 "summarize", "analysis", "analyse", "compare", "plan bana", "draft bana", "draft likh",
                 "script likh", "script bana", "code likh", "code bana", "coding", "program likh", "article",
                 "essay", "caption bana", "caption likh", "post likh",
                 "python", "ffmpeg", "convert", "compress", "chunk", "tukde", "saari files", "sab files",
                 "batch", "har din", "roz ", "daily", "har hafte", "weekly", "schedule", "cron",
                 "email address dhoond", "companies dhoond", "company dhoond", "thumbnail prompt",
                 "prompt bana", "title bana", "description bana", "metadata bana", "dhoond kar bata",
                 "internet se dhoond", "web se dhoond", "translate", "tarjuma")
_DOER_WORDS = ("studio", "upload", "canva", "facebook", "instagram", "tiktok", 
               "form bhar", "form fill", "login", "click",
               "screen par", "website par", "site par", "browser me", "app me", "settings me",
               "laga do", "apply", "post kar", "whatsapp web", "telegram", "book kar", "book karne",
               "booking", "order kar", "order lagao")
HERMES_CHAIN = {"doer_goal": ""}


def _route_job(goal, default):
    """Wapas: ('doer'|'hermes'|'chain', wajah). Pehle User ki skill ka malik, phir alfaaz."""
    low = " " + str(goal or "").lower() + " "
    try:
        _sk = _load_sibling("margus_skills")
        owner, skill = _sk.owner_hint(goal) if _sk else (None, None)
    except Exception:
        owner, skill = None, None
    h = sum(1 for w in _HERMES_WORDS if w in low)
    d = sum(1 for w in _DOER_WORDS if w in low)
    tag = skill or "alfaaz"
    if owner == "both":                       # skill me likhna + lagana dono
        return ("chain", f"pehle Hermes tayyar kare, phir Doer screen par ({tag})") if d else                ("hermes", f"tayyari/likhne ka kaam ({tag})")
    if owner == "doer":
        return ("chain", f"pehle Hermes likhe, phir Doer screen par ({tag})") if h else                ("doer", f"screen/app par click wala kaam ({tag})")
    if owner == "hermes":
        return ("doer", f"app khol kar screen par kaam ({tag})") if (d and not h) else                ("hermes", f"sochne/likhne ka kaam ({tag})")
    if h and d:
        return "chain", f"pehle Hermes likhe, phir Doer lagaye ({tag})"
    if h:
        return "hermes", f"back-office ka kaam ({tag})"
    if d:
        return "doer", f"screen/app par click wala kaam ({tag})"
    return default, "pehle se chuna hua"


HERMES_TEAM_NOTE = (
    "[TEAM QAYDA] Tum Hermes ho - Margus ki team ka back-office (research, likhna, coding/scripts, files, "
    "lambe kaam). Windows ki screen/apps/User ke login wale browser me click tum NAHI karte - wo Margus ka "
    "Doer karta hai. DOER_TASK sirf tab likho jab User ke goal me KHUD screen par lagane/karne ka hukm ho; "
    "tab report ke aakhir me alag line:  DOER_TASK: <saaf, poora screen wala kaam, tumhara tayyar kiya matn "
    "samait>. User ki skills ke qaide sab se upar: jo skill kahe 'User khud karega' (jaise thumbnail khud "
    "banana) ya 'mohar ke baghair kuch nahi lagana', us par DOER_TASK KABHI nahi. "
    "User ke kaam ke qaide tumhari skills me 'margus' category me hain (skills_list/skill_view) - jo "
    "milti ho pehle use parho. Report Roman Urdu me, mukhtasar, aur sach: kya hua, kya nahi hua.\n\n"
    "[KAAM] ")


def _hermes_after(rep):
    """Hermes khatam. Doer SIRF tab khud chalta hai jab User ke apne hukm me screen wala hissa tha
    (chain). Hermes ki apni DOER_TASK tajweez = User se poochho (2026-12-09: Hermes ne thumbnail
    ChatGPT me banane ka DOER_TASK diya jo User ki skill ke khilaf tha)."""
    goals = []
    if HERMES_CHAIN.get("doer_goal"):
        goals.append(HERMES_CHAIN["doer_goal"] + "\n\nHERMES NE YE TAYYAR KIYA (isi ko istemal karo):\n" + rep[:2500])
        HERMES_CHAIN["doer_goal"] = ""
    else:
        sug = [m.group(1).strip()[:300] for m in re.finditer(r"(?im)^\s*DOER_TASK:\s*(.+)$", rep or "")]
        if sug:
            _queue_inject("Hermes ka MASHWARA hai ke ye screen wala kaam bhi ho: '" + sug[0] +
                          "'. Ye khud SHURU MAT karo - User se poochho 'kar dun?'; haan kahe to do_task.")
    for g in goals[:2]:
        try:
            ui("sys", "\u27A1 Hermes ne screen wala hissa Doer ko diya: " + g[:90])
        except Exception:
            pass
        _doer_start(g[:3000])


def _send_authorized():
    """Bhejne ki ijazat: User ki boli 'bhej do' (armed.json, class send) ya Doer
    ka goal jis me User ne khud bhejne ko kaha (_GOAL_AUTH.send)."""
    if getattr(_GOAL_AUTH, "send", False):
        _diary_add("GOAL-AUTH class=send")
        return True
    if _arm_valid_for("send", consume=True):
        _diary_add("ARM-USED class=send (User ne khud 'bhej do' kaha)")
        _perm_log("haan-istemal", "send", "bhejna", "")
        return True
    return False


def _arg_target(args):
    a = args or {}
    return str(a.get("name") or a.get("to") or a.get("path") or a.get("source") or a.get("app") or "")[:80]


def _perm_log(event, cls, tool, target, detail=""):
    try:
        _load_sibling("margus_perms").log(BASE, event, cls, tool, target, detail)
    except Exception:
        pass


def _user_rel_path(raw):
    """'Desktop/Margus-Test' / 'downloads\\x' -> asal Known Folder ke andar ka raasta; warna None."""
    t = str(raw or "").strip().strip('"').replace("/", "\\")
    head, _, rest = t.partition("\\")
    kf = {"desktop": "Desktop", "documents": "Documents", "document": "Documents",
          "downloads": "Downloads", "download": "Downloads"}.get(head.strip().lower())
    if not kf:
        return None
    try:
        base_dir = _known_folder(kf)
    except Exception:
        return None
    return base_dir / rest if rest.strip("\\ ") else base_dir


def _resolve_user_path(raw):
    """Poora raasta, ya sirf naam -> Desktop/Documents/Downloads/Pictures/Videos me dhoondo."""
    raw = (raw or "").strip().strip('"')
    if not raw:
        return None
    pth = Path(os.path.expandvars(os.path.expanduser(raw)))
    if pth.is_absolute() and pth.exists():
        return pth
    home = Path.home()
    roots = [home / d for d in ("Desktop", "Documents", "Downloads", "Pictures", "Videos", "Music")]
    for r in roots:
        c = r / raw
        if c.exists():
            return c
    low = Path(raw).name.lower()
    for r in roots:
        try:
            for depth_glob in ("*", "*/*", "*/*/*"):
                for c in r.glob(depth_glob):
                    if c.name.lower() == low:
                        return c
            for c in r.glob("**/*"):
                if low in c.name.lower():
                    return c
        except Exception:
            continue
    return None


def _usb_drives():
    """Laga hua USB/removable drive(s): [(letter, label, free_gb)]."""
    out = []
    try:
        k = ctypes.windll.kernel32
        mask = k.GetLogicalDrives()
        for i in range(26):
            if not (mask >> i) & 1:
                continue
            root = chr(65 + i) + ":\\"
            if k.GetDriveTypeW(root) != 2:          # DRIVE_REMOVABLE
                continue
            lab = ctypes.create_unicode_buffer(64)
            k.GetVolumeInformationW(root, lab, 64, None, None, None, None, 0)
            free = ctypes.c_ulonglong(0)
            k.GetDiskFreeSpaceExW(root, None, None, ctypes.byref(free))
            out.append((root, lab.value or "USB", round(free.value / 1e9, 1)))
    except Exception:
        pass
    return out


def _copy_to_usb(path_raw, folder=""):
    """File/folder USB me - foran shuru, peeche chalti rahe; khatam par Margus ko khabar."""
    src = _resolve_user_path(path_raw)
    if not src:
        return _w2_fail(f"'{path_raw}' nahi mila (Desktop/Documents/Downloads/Pictures/Videos dekhe). "
                        "Poora naam ya raasta poochho.", "not-found")
    drives = _usb_drives()
    if not drives:
        return _w2_fail("Koi USB laga hua nahi mila. User se kaho USB lagaye, phir dobara.", "no-usb")
    root, label, free = drives[0]
    dest = Path(root) / folder if folder else Path(root)
    try:
        size = src.stat().st_size if src.is_file() else sum(
            f.stat().st_size for f in src.rglob("*") if f.is_file())
    except Exception:
        size = 0
    if size and size / 1e9 > free:
        return _w2_fail(f"USB ({label}) me jagah kam hai: chahiye {size / 1e9:.1f} GB, khaali {free} GB.", "no-space")

    def _work():
        import shutil
        t0 = time.time()
        try:
            dest.mkdir(parents=True, exist_ok=True)
            if src.is_dir():
                shutil.copytree(src, dest / src.name, dirs_exist_ok=True)
            else:
                shutil.copy2(src, dest / src.name)
            msg = (f"USB copy mukammal: '{src.name}' {label} ({root}) me chali gayi "
                   f"({size / 1e6:.1f} MB, {time.time() - t0:.0f}s).")
            ok = True
        except Exception as e:
            msg = f"USB copy NAHI hui: '{src.name}' -> {root}: {e}"
            ok = False
        _diary_add(msg)
        try:
            ui("sys", ("\u2705 " if ok else "\u26a0 ") + msg)
        except Exception:
            pass
        try:
            _queue_inject(msg + " - User ko mukhtasar batao.")
        except Exception:
            pass

    threading.Thread(target=_work, daemon=True).start()
    return _w2_ok(f"'{src.name}' ({size / 1e6:.1f} MB) USB '{label}' ({root}) me copy honi SHURU ho gayi. "
                  "Khatam hote hi khabar aayegi - abhi 'ho gaya' mat kaho, 'shuru ho gayi' kaho.")


def _wa_file(name_raw, path_raw, caption="", send=False):
    """WhatsApp par FILE: chat kholo, file clipboard se chipkao, caption likho.
    send + User ki ijazat ho to bhej do, warna tayyar chhor kar poochho."""
    if WA_PENDING:
        return (f"Abhi {WA_PENDING.get('disp', 'ek contact')} ka message tayyar khada hai - "
                "pehle us ka faisla (bhejo ya cancel).")
    src = _resolve_user_path(path_raw)
    if not src or not src.is_file():
        return _w2_fail(f"File '{path_raw}' nahi mili. Poora naam/raasta poochho.", "not-found")
    matches = find_contacts(name_raw)
    if not matches:
        return _w2_fail(f"'{name_raw}' contacts me nahi mila.", "not-found")
    if len(matches) > 1:
        return (f"'{name_raw}' naam se {len(matches)} contacts mile: {_spoken_options(matches)}. "
                "User se poochho kaunsa, phir poore naam ke sath dobara.")
    contact = matches[0]
    phone = re.sub(r"\D", "", contact.get("phone", ""))
    disp = contact.get("name", name_raw)
    if not phone:
        return _w2_fail(f"{disp} ka number contacts me nahi hai.", "not-found")
    try:
        os.startfile("whatsapp://send?phone=" + phone)
    except Exception as e:
        return _w2_fail(f"WhatsApp chat nahi khuli ({e}).", "wa-nowindow")
    time.sleep(4)
    # file ko clipboard par (Explorer jaisa 'copy') -> chat me Ctrl+V
    import subprocess
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "Set-Clipboard -LiteralPath $env:MARGUS_CLIP"],
                       env=dict(os.environ, MARGUS_CLIP=str(src)),
                       creationflags=0x08000000, capture_output=True, timeout=20)
    if r.returncode != 0:
        return _w2_fail("File clipboard par nahi aa saki.", "clip")
    if not _wa_front_rect():
        return _w2_fail("WhatsApp window samne nahi aa saki.", "wa-nowindow")
    time.sleep(0.6)
    key_combo(0x11, 0x56)                # Ctrl+V
    time.sleep(2.5)                      # preview khulne do
    if caption:
        _paste_via_clipboard(caption)
        time.sleep(0.4)
    WA_PENDING.clear()
    WA_PENDING.update({"disp": disp, "phone": phone, "kind": "file", "file": src.name, "at": time.time()})
    if send and _send_authorized():
        return _wa_file_send(disp)
    shot = _take_screenshot("wafile")
    return (f"{disp} ki chat me file '{src.name}' tayyar hai (preview khula) - abhi bheji NAHI. "
            f"User se poochho: '{disp} ko {src.name} bhej dun?' haan par confirm_whatsapp_send, "
            "na par cancel_whatsapp_send." + (f"[[SCREENSHOT:{shot}]]" if shot else ""))


def _wa_file_send(disp):
    fname = WA_PENDING.get("file", "file")
    _h = _wa_front_rect()
    if not _h:
        return _w2_fail("WhatsApp window nahi mili - file NAHI gayi.", "wa-nowindow")
    time.sleep(0.5)
    try:                                 # Review 2026-12-14: Enter sirf tab jab WhatsApp waqai saamne ho
        if ctypes.windll.user32.GetForegroundWindow() != _h:
            return _w2_fail("WhatsApp saamne nahi aa saki - Enter NAHI dabaya, file NAHI gayi. Tayyar file mehfooz "
                            "hai; User WhatsApp khol kar rakhein, phir dobara confirm.", "wa-nofocus")
    except Exception:
        pass
    press_key(0x0D)                      # Enter = bhejo (preview ka send)
    time.sleep(3.0)
    WA_PENDING.clear()
    shot = _take_screenshot("wafile")
    try:
        ui("sys", f"WhatsApp: {disp} ko '{fname}' bhej di.")
    except Exception:
        pass
    _diary_add(f"WhatsApp file bheji: {fname} -> {disp}")
    return (_w2_ok(f"{disp} ko '{fname}' bhej di (Enter daba). Screen dekh kar tasdeeq karo ke chat me "
                   "file nazar aa rahi hai.") + (f"[[SCREENSHOT:{shot}]]" if shot else ""))


def _live_whatsapp(name_raw, message):
    """Live ka WhatsApp - SIRF TAYYAR karo, bhejo mat. Tasdeeq
    AWAAZ se hogi (User ka hukam 2026-10-27 12:48 - screen click
    wala scene khatam): model khud poochega 'send kar dun?', phir
    confirm_whatsapp_send / cancel_whatsapp_send tool ayega."""
    if WA_PENDING:
        # Ek waqt me SIRF ek WhatsApp flow (12:47 ki takraar se
        # seekha) - pehle wale ka faisla pehle hoga.
        return (f"Abhi {WA_PENDING.get('disp', 'ek contact')} ka "
                "message tayyar khada hai - pehle us ka faisla "
                "karo: haan ho to main bhej dun ga, na ho to "
                "cancel kar dun ga. Us ke baad naya message bane ga.")
    matches = find_contacts(name_raw)
    if not matches:
        ui("sys", f"(WhatsApp: '{name_raw}' contacts me nahi mila.)")
        return (f"'{name_raw}' naam contacts me nahi mila - "
                "message tayyar NAHI ho saka. User ko bata do.")
    if len(matches) > 1:
        # Pehla wala khud se NAHI chunna - model User se poochega.
        ui("sys", f"(WhatsApp: '{name_raw}' se {len(matches)} contacts mile - chunao poocha ja raha hai.)")
        return (f"'{name_raw}' naam se {len(matches)} contacts mile hain: "
                f"{_spoken_options(matches)}. Chat abhi NAHI kholi aur message "
                "tayyar NAHI hua. User se AWAAZ me poochho kaunsa wala hai - "
                "pehla/doosra ya poora naam - aur jab wo jawab de to us "
                "poore naam ke saath whatsapp_message dobara call karo.")
    contact = matches[0]
    phone = re.sub(r"\D", "", contact.get("phone", ""))
    disp = contact.get("name", name_raw)
    if not phone:
        return (f"{disp} ka number contacts me nahi hai - message "
                "tayyar NAHI ho saka. User ko bata do.")
    url = ("whatsapp://send?phone=" + phone + "&text="
           + urllib.parse.quote(message))
    ui("sys", f"WhatsApp: {disp} ki chat khol raha hun.")
    try:
        os.startfile(url)
    except Exception as e:
        return (f"WhatsApp chat khul nahi saki ({e}) - message "
                "tayyar NAHI ho saka. User ko bata do.")
    time.sleep(3)
    _t0 = time.time()
    _seen = False
    while time.time() - _t0 < 20:          # 2026-12-09: thanda WhatsApp - message box tayyar hone tak
        _ed = _wa_editor()
        if _ed is not None and (_wa_editor_text(_ed) or ""):
            _seen = True
            break
        time.sleep(1)
    WA_PENDING.clear()
    WA_PENDING.update({"disp": disp, "phone": phone, "at": time.time()})
    if not _seen:
        # Review 2026-12-14: pehle yahan bhi "message likha tayyar hai" kaha jata tha - halanke
        # WhatsApp abhi load ho rahi thi / message box nazar hi nahi aaya. Ab sach batao.
        ui("sys", f"WhatsApp: {disp} ki chat kholne ka hukm diya, magar message box abhi nazar nahi aaya.")
        return (f"{disp} ki chat kholne ka hukm de diya, LEKIN WhatsApp ka message box 20 second me nazar "
                "nahi aaya - shayad WhatsApp abhi load ho rahi hai, atki hui hai, ya login maang rahi hai. "
                "Message tayyar hone ki TASDEEQ NAHI hui. User ko saaf batao aur kaho WhatsApp khol kar dekh "
                "lein; wo theek ho to 'bhej do' par confirm_whatsapp_send, warna cancel_whatsapp_send.")
    ui("sys", f"WhatsApp: {disp} ka message TAYYAR hai - ab "
              "awaaz se tasdeeq hogi.")
    return (f"{disp} ki WhatsApp chat khul gayi hai aur message "
            "likha tayyar hai - abhi bheja NAHI hai. Ab User se "
            f"AWAAZ me poochho: '{disp} ko message send kar dun?' "
            "Agar wo haan kahe (haan / send kar do / bhej do) to "
            "confirm_whatsapp_send call karo. Agar na kahe to "
            "cancel_whatsapp_send call karo.")


def _wa_call_click(kind):
    """Khuli chat ke header me call wala button dabao.
    Jagah WhatsApp window ke rect se. PEHLI naap (13:28, crop
    par scale karke: voice right-175/top+98) GHALAT nikli -
    click search par lagta raha. Durust naap 13:46 FULL-RES
    tasveer par seedha: voice = right-225, video = right-308,
    dono top+103; usi din click_at se call sabit bhi hui.
    Phir bhi miss ho jaye to model aankh (tasveer) se dekh kar
    click_at se khud durust karta hai."""
    hwnd = _wa_front_rect()
    if not hwnd:
        return False
    try:
        from ctypes import wintypes
        u = ctypes.windll.user32
        r = wintypes.RECT()
        u.GetWindowRect(hwnd, ctypes.byref(r))
        x = r.right - (225 if kind == "audio" else 308)
        y = r.top + 103
        _click_xy(x, y)
        return True
    except Exception:
        return False


def _live_whatsapp_call(name_raw, kind):
    """WhatsApp par audio/video call milao (User ka hukam
    2026-10-27 13:27): chat kholo, header ka call button dabao.
    Qisam (audio/video) model pehle hi User se tay karke bhejta
    hai - baghair qisam ke ye tool call hi nahi hota."""
    if WA_PENDING:
        return (f"Abhi {WA_PENDING.get('disp', 'ek contact')} ka "
                "message tayyar khada hai - pehle us ka haan/nahi "
                "kar do, phir call hogi.")
    if not WA_EXEC_LOCK.acquire(blocking=False):
        return "WhatsApp par abhi ek kaam chal raha hai - zara ruk kar phir call karo."
    try:
        matches = find_contacts(name_raw)
        if not matches:
            ui("sys", f"(WhatsApp call: '{name_raw}' nahi mila.)")
            return (f"'{name_raw}' naam contacts me nahi mila - "
                    "call NAHI lagi. User ko bata do.")
        if len(matches) > 1:
            ui("sys", f"(WhatsApp call: '{name_raw}' se {len(matches)} contacts mile - chunao poocha ja raha hai.)")
            return (f"'{name_raw}' naam se {len(matches)} contacts mile hain: "
                    f"{_spoken_options(matches)}. Call abhi NAHI lagi. User se "
                    "AWAAZ me poochho kaunsa wala hai - pehla/doosra ya poora "
                    "naam - aur jab wo jawab de to us poore naam ke saath "
                    "whatsapp_call dobara call karo.")
        contact = matches[0]
        phone = re.sub(r"\D", "", contact.get("phone", ""))
        disp = contact.get("name", name_raw)
        if not phone:
            return (f"{disp} ka number contacts me nahi hai - "
                    "call NAHI lagi.")
        if "khud" in disp.lower().replace("(", " ").replace(")", " ").split():
            return ("Ye tumhara apna number hai - khud ko WhatsApp "
                    "call nahi mil sakti. Kisi aur ka naam batao.")
        ui("sys", f"WhatsApp call: {disp} ki chat khol raha hun "
                  f"({kind}).")
        try:
            os.startfile("whatsapp://send?phone=" + phone)
        except Exception as e:
            return (f"WhatsApp chat khul nahi saki ({e}) - call "
                    "NAHI lagi.")
        time.sleep(6)
        if not _wa_call_click(kind):
            return (f"{disp} ki chat khul gayi lekin call wala "
                    "button dab nahi saka - call NAHI lagi.")
        ui("sys", f"WhatsApp call: {disp} ko {kind} call mila di.")
        time.sleep(2.5)
        p = _take_screenshot("callcheck")
        r = (f"{disp} ko WhatsApp par {kind} call milayi hai. "
             "Ab tumhe screen ki tasveer milegi - DEKH kar tasdeeq "
             "karo ke calling screen aya hai. Agar NAHI aya (chat "
             "hi dikhai de rahi hai) to call wala button miss ho "
             "gaya hai: tasveer me chat ke header ke dayen hisse "
             "me phone (audio) ya video camera (video) ka nishan "
             "dhoondho aur click_at se use dabao, phir nayi "
             "tasveer dekh kar phir tasdeeq karo.")
        if p:
            r += f"[[SCREENSHOT:{p}]]"
        return r
    finally:
        WA_EXEC_LOCK.release()


def _briefing_boot():
    """Roz pehli boot par subah ki briefing - ek dafa fi din."""
    try:
        time.sleep(50)
        # 2026-12-09 (proactive-help skill): khud-se paigham sirf 09:00-21:30. Subah jaldi
        # boot ho to 9 baje tak ruko; 21:30 ke baad boot ho to aaj ki briefing chhor do.
        while True:
            _n = datetime.now()
            if _n.hour * 60 + _n.minute >= 21 * 60 + 30:
                return
            if _n.hour >= 9:
                break
            time.sleep(60)
        today = time.strftime("%Y-%m-%d")
        marker = BASE / "shared" / f"briefing-{today}.done"
        if marker.exists():
            return
        br = _load_sibling("margus_briefing")
        if br is None:
            return
        wx = None
        try:
            d = _WX.get("data")
            if isinstance(d, dict) and d.get("temp") is not None:
                wx = d
        except Exception:
            pass
        batt = None
        try:
            bh = _battery_health()
            bpct = _STATS_BAT.get("pct")
            if bh or bpct is not None:
                batt = {"pct": bpct,
                        "health_pct": (bh or {}).get(
                            "health_pct")}
        except Exception:
            batt = None
        out = br.build_briefing(BASE, weather=wx,
                                battery=batt) or {}
        spoken = out.get("spoken") or ""
        # 2026-12-09 ROZ KI EDITION: aaj ke kaam - har item bhejne se pehle taaza jaanch
        try:
            loops = []
            try:
                mm, c = _mind()._db()
                with mm._lock:
                    _r = c.execute("SELECT open_loops FROM days ORDER BY day DESC LIMIT 1").fetchone()
                loops = json.loads(_r[0]) if _r and _r[0] else []
            except Exception:
                loops = []
            ed = _load_sibling("margus_edition").build(BASE, skills_dir=BASE / "skills", loops=loops)
            if ed.get("lines"):
                _el = " Aaj ke kaam: " + "; ".join(ed["lines"][:6]) + "."
                spoken = (spoken.replace("Bataiye, pehle kya karna hai?", "").strip()
                          + _el + " Bataiye, pehle kya karna hai?")
                out["card"] = (out.get("card") or "") + "\n" + "\n".join("- " + x for x in ed["lines"][:6])
            _diary_add(f"EDITION: {len(ed.get('lines', []))} bheje, "
                       f"{sum(1 for i in ed.get('items', []) if i['decision'] == 'skip')} chhore")
        except Exception as e:
            print("EDITION:", e)
        if spoken:
            _live_inject(
                "Subah ki briefing hai, User ko sunao: " + spoken)
            ui_card("Subah ki briefing",
                    out.get("card") or spoken)
            _diary_add("Briefing sunayi gayi.")
            _notify_send("morning_report",
                         "Subah ki report tayyar hai")
        marker.write_text("done", encoding="utf-8")
    except Exception:
        pass


def _muse_outbox_loop():
    """Muse ke jawab (muse-outbox ke res-*.txt) Live session
    ko inject karo - model bol kar User ko suna deta hai."""
    while True:
        try:
            # Fix Wave 3 (W3-3 hissa 2): late mailbox delivery.
            # Ek chakkar me EK note, sirf jab inject slot
            # khaali ho (single-slot channel ki hifazat).
            try:
                if not LIVE_INJECT_FILE.exists():
                    _lf = sorted(
                        LATE_DIR.glob("*.json"),
                        key=lambda p: p.stat().st_mtime)
                    if _lf:
                        _p = _lf[0]
                        _sending = _p.with_suffix(
                            ".json.sending")
                        try:
                            _p.replace(_sending)
                            _e = json.loads(_sending.read_text(
                                encoding="utf-8"))
                            _rn = str(_e.get("result", ""))
                            _tg2 = _tags()
                            if _tg2:
                                _rn = _tg2.parse_tag(_rn)[2]
                            _live_inject(
                                "Pichhla kaam ("
                                + str(_e.get("name", "?"))
                                + ") jo waqt par mukammal nahi "
                                "ho saka tha, ab ho gaya hai. "
                                "Manga gaya tha: "
                                + str(_e.get(
                                    "args_summary", ""))
                                + ". Natija: " + _rn[:300]
                                + " (Ye sirf khabar hai - is "
                                "par koi naya amal khud se mat "
                                "karna.)")
                            _diary_add(
                                "LATE-DELIVERED: "
                                + str(_e.get("name", "?")))
                            _sending.unlink(missing_ok=True)
                        except Exception:
                            pass
            except Exception:
                pass
            MUSE_OUTBOX_DIR.mkdir(parents=True, exist_ok=True)
            for f in sorted(MUSE_OUTBOX_DIR.glob("res-*.txt")):
                try:
                    text = f.read_text(encoding="utf-8",
                                       errors="replace").strip()
                except Exception:
                    text = ""
                try:
                    f.unlink()
                except Exception:
                    pass
                if text:
                    if LIVE_INJECT_FILE.exists():
                        time.sleep(2)
                    _live_inject(
                        "Muse ka jawab aaya hai. User ko ye "
                        "baat bol kar sunao: " + text)
                    _diary_add("Muse ka jawab sunaya: "
                               + text[:80])
                    time.sleep(3)
        except Exception:
            pass
        time.sleep(4)


# ============ FIX WAVE 3 — TOOL DISPATCHER (W3-2/3/4) ====
_TT_MOD2 = None


def _tt():
    global _TT_MOD2
    if _TT_MOD2 is None:
        try:
            _TT_MOD2 = _load_sibling("tool_timeouts")
        except Exception:
            _TT_MOD2 = False
    return _TT_MOD2 or None


POOL_SEM = threading.Semaphore(4)     # kul concurrency cap
READ_SEM = threading.Semaphore(3)     # READ lane ki had
EFFECT_LOCK = threading.Lock()        # EFFECT lane: ek waqt EK
SEEN_LOCK = threading.Lock()
POOL_LOCK = threading.Lock()
POOL_ACTIVE = {"n": 0}
INFLIGHT_NAMES = set()
INFLIGHT_LOCK = threading.Lock()
SEEN_STORE = {"entries": {}}
SERIAL_FLAG = BASE / "shared" / "tools-serial.txt"
LATE_DIR = LIVE_DIR / "late"
SEEN_DIR = LIVE_DIR / "seen"


def _pool_log(delta, msg):
    with POOL_LOCK:
        POOL_ACTIVE["n"] += delta
        n = POOL_ACTIVE["n"]
    try:
        print(f"TOOLPOOL active={n} {msg}", flush=True)
    except Exception:
        pass


def _seen_path():
    return LIVE_DIR / "seen-calls.json"


def _seen_save():
    """SEEN_LOCK ke andar bulaya jaye. Atomic: tmp + rename."""
    try:
        p = _seen_path()
        tmp = LIVE_DIR / "seen-calls.json.tmp"
        tmp.write_text(json.dumps(SEEN_STORE), encoding="utf-8")
        tmp.replace(p)
    except Exception:
        pass


def _seen_load_startup():
    """Server start par: store load, running -> interrupted,
    10 min se purani entries saaf, .work baqiyat interrupted."""
    global SEEN_STORE
    store = {"entries": {}}
    try:
        p = _seen_path()
        if p.exists():
            store = json.loads(p.read_text(encoding="utf-8"))
            if not isinstance(store.get("entries"), dict):
                store = {"entries": {}}
    except Exception:
        store = {"entries": {}}
        _diary_add("SEEN-STORE RESET (kharab file)")
    now = time.time()
    ents = store["entries"]
    for fid in list(ents):
        e = ents[fid]
        if now - float(e.get("started", now)) > 600:
            del ents[fid]
            continue
        if e.get("state") == "running":
            e["state"] = "interrupted"
    # crash ke baad bachi .work files: dobara NAHI chalengi
    try:
        for w in LIVE_DIR.glob("req-*.json.work"):
            fid = w.name[4:-10]
            if fid in ents and ents[fid].get("state") == "running":
                ents[fid]["state"] = "interrupted"
            w.unlink(missing_ok=True)
    except Exception:
        pass
    with SEEN_LOCK:
        SEEN_STORE = store
        _seen_save()


def _args_hash(name, args):
    import hashlib
    try:
        raw = json.dumps({"name": name, "args": args or {}},
                         sort_keys=True, ensure_ascii=False,
                         default=str)
    except Exception:
        raw = name + str(args)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def _seen_result_text(fid):
    try:
        p = SEEN_DIR / f"{fid}.txt"
        if p.exists():
            return p.read_text(encoding="utf-8")
    except Exception:
        pass
    return None


def _run_tool_guarded(name, args, source="live"):
    """Fix Wave 3: EK hi guarded darwaza - tool server ke
    workers aur agent ka dispatch dono yahin se guzarte
    hain. Lane lock + guard timeout yahin lagta hai.
    Gates (Wave 1/2) _live_tool_exec ke andar hi hain -
    ye un ko bypass NAHI karta, sirf tartib lagata hai."""
    tt = _tt()
    is_read = bool(tt and name in tt.PARALLEL_SAFE)
    limit = tt.guard_timeout(name) if tt else 45
    box = {}

    def _call():
        try:
            box["r"] = _live_tool_exec(name, args or {})
        except Exception as e:
            box["r"] = f"Tool me masla aya: {e}"

    if is_read:
        READ_SEM.acquire()
    else:
        EFFECT_LOCK.acquire()
    try:
        t = threading.Thread(target=_call, daemon=True)
        t.start()
        t.join(limit)
        if t.is_alive():
            # Python thread mara nahi ja sakta: natija yahin
            # timeout ka likha jayega, latka thread daemon
            # rahega aur us ka der wala natija phenk diya
            # jayega (box me hi rahega, file nahi bane gi).
            _diary_add(f"TOOL-ZOMBIE: {name} ({source})")
            return (f"[[FAIL: timeout]] Server par tool "
                    f"'{name}' waqt se zyada le gaya.")
        return box.get("r", "Tool me masla aya: khaali natija")
    finally:
        if is_read:
            READ_SEM.release()
        else:
            EFFECT_LOCK.release()


def _write_res(rid, result):
    try:
        # FIX 2026-12-05: pehle tmp, phir replace - live_mode kabhi adhi
        # likhi file na parhe ("Expecting value" wala masla).
        _fin = LIVE_DIR / f"res-{rid}.json"
        _tmp = LIVE_DIR / f"res-{rid}.tmp"
        _tmp.write_text(json.dumps({"result": result, "written_at": time.time()}),
                        encoding="utf-8")
        os.replace(_tmp, _fin)
    except Exception:
        pass


_COM_TLS = threading.local()


def _com_ready():
    """2026-12-23 BUG: tool alag threads me chalte hain; UI Automation (screen ke buttons parhna, click,
    WhatsApp box) ko har thread me COM chahiye - warna 'CoInitialize has not been called'."""
    if getattr(_COM_TLS, "ok", False):
        return
    try:
        import comtypes
        comtypes.CoInitializeEx(comtypes.COINIT_APARTMENTTHREADED)
    except Exception:
        try:
            ctypes.windll.ole32.CoInitialize(None)
        except Exception:
            pass
    _COM_TLS.ok = True


def _finish_work(work, rid, name, args, t0, source="live"):
    """Claimed req chalao, res likho, seen-store done karo."""
    _com_ready()
    _pool_log(+1, f"claim={name} id={rid}")
    try:
        result = _run_tool_guarded(name, args, source=source)
    finally:
        pass
    dur = time.time() - t0
    tt = _tt()
    state = "?"
    _tg = _tags()
    if _tg:
        try:
            state = _tg.parse_tag(result or "")[0]
        except Exception:
            pass
    _pool_log(-1, f"done={name} {dur:.1f}s tag={state}")
    _write_res(rid, result)
    try:
        work.unlink(missing_ok=True)
    except Exception:
        pass
    with SEEN_LOCK:
        e = SEEN_STORE["entries"].get(rid)
        if e is not None:
            e["state"] = "done"
            e["finished"] = time.time()
            try:
                SEEN_DIR.mkdir(parents=True, exist_ok=True)
                (SEEN_DIR / f"{rid}.txt").write_text(
                    (result or "")[:4000], encoding="utf-8")
            except Exception:
                pass
            _seen_save()
    with INFLIGHT_LOCK:
        INFLIGHT_NAMES.discard(name)
    POOL_SEM.release()
    _fl = _friendly_tool_line(name, result)
    ui("sys", _fl)
    _diary_add(_fl)


def _sweep_late():
    """W3-3 hissa 1: 15s tak na uthi res = late. late/ me
    move karo taake stale natija agli call ko na mile."""
    try:
        LATE_DIR.mkdir(parents=True, exist_ok=True)
        now = time.time()
        for res in list(LIVE_DIR.glob("res-*.json")):
            try:
                data = json.loads(res.read_text(encoding="utf-8"))
                wat = float(data.get("written_at")
                            or res.stat().st_mtime)
            except Exception:
                continue
            if now - wat < 15:
                continue
            fid = res.stem[4:]
            entry = {"id": fid, "name": "?",
                     "args_summary": "",
                     "result": str(data.get("result", "")),
                     "finished_at": wat}
            with SEEN_LOCK:
                e = SEEN_STORE["entries"].get(fid)
                if e:
                    entry["name"] = e.get("name", "?")
                    entry["args_summary"] = e.get(
                        "args_summary", "")
            try:
                (LATE_DIR / f"{fid}.json").write_text(
                    json.dumps(entry, ensure_ascii=False),
                    encoding="utf-8")
                res.unlink(missing_ok=True)
            except Exception:
                pass
        # had: 20 entries; 30 min se purani drop
        files = sorted(LATE_DIR.glob("*.json"),
                       key=lambda p: p.stat().st_mtime)
        for p in files:
            if now - p.stat().st_mtime > 1800:
                nm = p.stem
                p.unlink(missing_ok=True)
                _diary_add(f"LATE-DROPPED: {nm}")
        files = sorted(LATE_DIR.glob("*.json"),
                       key=lambda p: p.stat().st_mtime)
        for p in files[:max(0, len(files) - 20)]:
            p.unlink(missing_ok=True)
    except Exception:
        pass


def _sweep_progress():
    """W3-1: client ki progress files page par dikhao."""
    try:
        for p in list(LIVE_DIR.glob("progress-*.json")):
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                ui("sys", f"{d.get('name') or 'Tool'} abhi "
                          "chal raha hai...")
            except Exception:
                pass
            p.unlink(missing_ok=True)
    except Exception:
        pass


def _dispatch_one(req):
    """Ek req file ki taqseem. True agar handle ho gayi."""
    try:
        # Wave 4: utf-8-sig (BOM wali req bhi parhi jaye);
        # parse phir bhi fail ho to khamosh delete NAHI -
        # error res + diary, taaki tool call ghayab na ho.
        data = json.loads(req.read_text(encoding="utf-8-sig"))
    except Exception:
        rid = req.stem[4:]
        _write_res(rid, "[[FAIL: parse]] Tumhari req file "
                        "parhi nahi ja saki (encoding kharab "
                        "thi). Kaam chalaya nahi gaya.")
        _diary_add(f"Req parse fail (utf-8-sig ke baad bhi): "
                   f"{req.name}")
        req.unlink(missing_ok=True)
        return True
    name = str(data.get("name") or "")
    args = data.get("args") or {}
    rid = str(data.get("id") or req.stem[4:])
    sent = data.get("sent_at")
    now = time.time()
    # Queue expiry (W3-2c): 120s baghair claim pari req
    # chalaye baghair sach batao (purana 60s khamosh-delete
    # is se badla gaya - ab jawab bhi jata hai).
    if sent and now - float(sent) > 120:
        _write_res(rid, "[[FAIL: queue]] Line bohat lambi "
                        "thi, ye kaam chalaya hi nahi gaya.")
        req.unlink(missing_ok=True)
        _diary_add(f"Queue expiry: {name}")
        return True
    tt = _tt()
    ahash = _args_hash(name, args)
    # W3-4: seen-store ki jaanch (claim se PEHLE)
    with SEEN_LOCK:
        ents = SEEN_STORE["entries"]
        e = ents.get(rid)
        if e is not None:
            st = e.get("state")
            if st == "done":
                prev = _seen_result_text(rid)
                req.unlink(missing_ok=True)
                if prev is not None:
                    _write_res(rid, prev)
                return True
            if st == "running":
                _write_res(rid, "[[FAIL: duplicate]] Yehi kaam "
                                "abhi chal raha hai, dobara "
                                "nahi chalaya. Asal natija aye "
                                "to khabar mile gi.")
                req.unlink(missing_ok=True)
                return True
            if st == "interrupted":
                _write_res(rid, "[[FAIL: interrupted]] Margus "
                                "band honay par ye kaam beech "
                                "me ruk gaya tha. Dobara chalana "
                                "hai to naya hukm do.")
                req.unlink(missing_ok=True)
                return True
        if tt and name in tt.NON_IDEMPOTENT:
            for ofid, oe in ents.items():
                if oe.get("args_hash") != ahash:
                    continue
                if oe.get("state") == "running":
                    _write_res(rid, "[[FAIL: duplicate]] Yehi "
                                    f"kaam ({name}) abhi chal "
                                    "raha hai, dobara shuru "
                                    "nahi kiya.")
                    req.unlink(missing_ok=True)
                    return True
                if oe.get("state") == "done" and \
                        now - float(oe.get("finished", 0)) < 60:
                    prev = _seen_result_text(ofid)
                    if prev is not None:
                        _write_res(
                            rid, prev + f" (Ye {name} ka wahi "
                            "kaam hai jo abhi kuch second pehle "
                            "ho chuka hai.)")
                        req.unlink(missing_ok=True)
                        return True
    # single-flight: bhaari read ki dusri copy intezar kare
    if tt and name in tt.SINGLE_FLIGHT:
        with INFLIGHT_LOCK:
            if name in INFLIGHT_NAMES:
                return False  # file pari rahe, baad me claim
    # cap: bhara ho to claim hi nahi
    if not POOL_SEM.acquire(blocking=False):
        return False
    # claim = atomic rename
    work = req.with_suffix(".json.work")
    try:
        req.replace(work)
    except Exception:
        POOL_SEM.release()
        return True
    with SEEN_LOCK:
        SEEN_STORE["entries"][rid] = {
            "name": name, "args_hash": ahash,
            "args_summary": json.dumps(
                args, ensure_ascii=False, default=str)[:100],
            "state": "running", "started": now,
            "finished": 0}
        _seen_save()
    with INFLIGHT_LOCK:
        INFLIGHT_NAMES.add(name)
    threading.Thread(
        target=_finish_work,
        args=(work, rid, name, args, now),
        daemon=True).start()
    return True


def _live_tool_server():
    """Fix Wave 3 dispatcher: req files taqseem karta hai,
    chalata NAHI (workers chalate hain). SERIAL_FLAG mojood
    ho to purana serial rawayya (bina-reinstall rollback)."""
    _seen_load_startup()
    while True:
        try:
            if SERIAL_FLAG.exists():
                for req in sorted(LIVE_DIR.glob("req-*.json")):
                    try:
                        data = json.loads(
                            req.read_text(encoding="utf-8-sig"))
                    except Exception:
                        _diary_add("Serial req parse fail: "
                                   + req.name)
                        req.unlink(missing_ok=True)
                        continue
                    rid = str(data.get("id") or req.stem[4:])
                    result = _live_tool_exec(
                        str(data.get("name") or ""),
                        data.get("args") or {})
                    _write_res(rid, result)
                    req.unlink(missing_ok=True)
                    _fl = _friendly_tool_line(
                        str(data.get("name") or ""), result)
                    ui("sys", _fl)
                    _diary_add(_fl)
            else:
                for req in sorted(LIVE_DIR.glob("req-*.json")):
                    _dispatch_one(req)
                _sweep_late()
                _sweep_progress()
        except Exception:
            pass
        time.sleep(0.3 if LIVE.get("active") else 1.0)   # 2026-12-23: awaaz band ho to kam jaago

# ============ ROMANIZER (chat box Roman me) ============
# User ka qayda: insan ke parhne wali har cheez ROMAN script me.
# Live transcription aksar Devanagari (kabhi Urdu script) me ata
# hai; chat box me dikhane se pehle Roman me badlo. Asal log file
# waisa hi rehta hai (machine ke liye) - sirf dikhai badalti hai.

_DEV_VOW = {"अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u",
            "ऊ": "oo", "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o",
            "औ": "au"}
_DEV_MAT = {"ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo",
            "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au"}
_DEV_CON = {"क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng",
            "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny",
            "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
            "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
            "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
            "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh",
            "ष": "sh", "स": "s", "ह": "h", "ळ": "l",
            "क़": "q", "ख़": "kh", "ग़": "g", "ज़": "z", "ड़": "r",
            "ढ़": "rh", "फ़": "f"}
_DEV_SYM = {"ं": "n", "ँ": "n", "ः": "h", "़": "", "ॐ": "om"}
_DEV_DIG = {chr(0x966 + i): str(i) for i in range(10)}


_SIN_VOW = {"අ": "a", "ආ": "aa", "ඇ": "a", "ඈ": "aa", "ඉ": "i",
            "ඊ": "ee", "උ": "u", "ඌ": "oo", "ඍ": "ri", "ඎ": "ree",
            "එ": "e", "ඒ": "ee", "ඓ": "ai", "ඔ": "o", "ඕ": "o",
            "ඖ": "au"}
_SIN_MAT = {"ා": "aa", "ැ": "a", "ෑ": "aa", "ි": "i", "ී": "ee",
            "ු": "u", "ූ": "oo", "ෘ": "ri", "ෲ": "ree", "ෙ": "e",
            "ේ": "e", "ෛ": "ai", "ො": "o", "ෝ": "o", "ෞ": "au"}
_SIN_CON = {"ක": "k", "ඛ": "kh", "ග": "g", "ඝ": "gh", "ඞ": "ng",
            "ච": "ch", "ඡ": "chh", "ජ": "j", "ඣ": "jh", "ඤ": "ny",
            "ට": "t", "ඨ": "th", "ඩ": "d", "ඪ": "dh", "ණ": "n",
            "ත": "t", "ථ": "th", "ද": "d", "ධ": "dh", "න": "n",
            "ප": "p", "ඵ": "ph", "බ": "b", "භ": "bh", "ම": "m",
            "ය": "y", "ර": "r", "ල": "l", "ව": "v", "ශ": "sh",
            "ෂ": "sh", "ස": "s", "හ": "h", "ළ": "l", "ෆ": "f"}
_SIN_SYM = {"ං": "n", "ඃ": "h"}


# Gurmukhi (Punjabi) - Live transcription kabhi kabhi is script
# me bhi ata hai (2026-10-27 15:07 parakh). Wahi Devanagari
# engine, Gurmukhi ke naqshon se. Nukta wale precomposed harf
# chr() se taaki encoding ka koi lafda na ho.
_GUR_VOW = {"ਅ": "a", "ਆ": "aa", "ਇ": "i", "ਈ": "ee", "ਉ": "u",
            "ਊ": "oo", "ਏ": "e", "ਐ": "ai", "ਓ": "o", "ਔ": "au"}
_GUR_MAT = {"ਾ": "aa", "ਿ": "i", "ੀ": "ee", "ੁ": "u", "ੂ": "oo",
            "ੇ": "e", "ੈ": "ai", "ੋ": "o", "ੌ": "au"}
_GUR_CON = {"ਕ": "k", "ਖ": "kh", "ਗ": "g", "ਘ": "gh", "ਙ": "ng",
            "ਚ": "ch", "ਛ": "chh", "ਜ": "j", "ਝ": "jh", "ਞ": "ny",
            "ਟ": "t", "ਠ": "th", "ਡ": "d", "ਢ": "dh", "ਣ": "n",
            "ਤ": "t", "ਥ": "th", "ਦ": "d", "ਧ": "dh", "ਨ": "n",
            "ਪ": "p", "ਫ": "ph", "ਬ": "b", "ਭ": "bh", "ਮ": "m",
            "ਯ": "y", "ਰ": "r", "ਲ": "l", "ਵ": "v", "ਸ": "s",
            "ਹ": "h"}
_GUR_CON.update({chr(0x0A36): "sh", chr(0x0A59): "kh",
                 chr(0x0A5A): "g", chr(0x0A5B): "z",
                 chr(0x0A5C): "rh", chr(0x0A5E): "f"})
_GUR_SYM = {"ਂ": "n", "ਃ": "h"}
_GUR_SYM.update({chr(0x0A01): "n", chr(0x0A3C): "",
                 chr(0x0A51): "", chr(0x0A71): ""})
_GUR_DIG_TR = {0x0A66 + i: str(i) for i in range(10)}


def _dev_word_roman(w, VOW=None, MAT=None, CON=None, SYM=None,
                    halant="्"):
    VOW = VOW or _DEV_VOW
    MAT = MAT or _DEV_MAT
    CON = CON or _DEV_CON
    SYM = SYM or _DEV_SYM
    w = w.replace("ज्ञ", "ग्य")
    syl = []          # [lafz, inherent_a_hai]
    join_next = False  # halant ke baad wala hissa
    for ch in w:
        if ch in VOW:
            syl.append([VOW[ch], False])
            join_next = False
        elif ch in CON:
            base = CON[ch] + "a"
            if join_next and syl:
                syl[-1][0] += CON[ch] + "a"
                syl[-1][1] = True
            else:
                syl.append([base, True])
            join_next = False
        elif ch in MAT:
            if syl:
                if syl[-1][0].endswith("a"):
                    syl[-1][0] = syl[-1][0][:-1] + MAT[ch]
                else:
                    syl[-1][0] += MAT[ch]
                syl[-1][1] = False
            join_next = False
        elif ch == halant:
            if syl and syl[-1][0].endswith("a"):
                syl[-1][0] = syl[-1][0][:-1]
                syl[-1][1] = False
            join_next = True
        elif ch in SYM:
            if syl:
                syl[-1][0] += SYM[ch]
        elif ch in _DEV_DIG:
            syl.append([_DEV_DIG[ch], False])
        else:
            syl.append([ch, False])
    if syl and syl[-1][1] and syl[-1][0].endswith("a") \
            and len(syl) > 1:
        syl[-1][0] = syl[-1][0][:-1]   # aakhri halka 'a' gira do
    if len(syl) > 1 and syl[-1][0].endswith("aa"):
        syl[-1][0] = syl[-1][0][:-1]   # aakhir ka 'aa' -> 'a'
    return "".join(s for s, _ in syl)


def _dev_roman(text):
    out = []
    cur = ""
    for ch in text:
        if "ऀ" <= ch <= "ॿ":
            cur += ch
        else:
            if cur:
                out.append(_dev_word_roman(cur))
                cur = ""
            out.append(ch)
    if cur:
        out.append(_dev_word_roman(cur))
    return "".join(out)


def _sin_roman(text):
    """Sinhala script (transcription kabhi kabhi is me bhi ata
    hai) - wahi Devanagari wala engine, Sinhala ke naqshon se."""
    out = []
    cur = ""
    for ch in text:
        if "඀" <= ch <= "෿":
            cur += ch
        else:
            if cur:
                out.append(_dev_word_roman(
                    cur, _SIN_VOW, _SIN_MAT, _SIN_CON, _SIN_SYM,
                    halant="්"))
                cur = ""
            out.append(ch)
    if cur:
        out.append(_dev_word_roman(
            cur, _SIN_VOW, _SIN_MAT, _SIN_CON, _SIN_SYM,
            halant="්"))
    return "".join(out)


_UR_WORDS = {
    "میں": "main", "ہے": "hai", "ہیں": "hain", "کرو": "karo",
    "کر": "kar", "کے": "ke", "کی": "ki", "کا": "ka", "کو": "ko",
    "سے": "se", "پر": "par", "یہ": "ye", "وہ": "wo", "اب": "ab",
    "بھی": "bhi", "نہیں": "nahi", "اور": "aur", "میری": "meri",
    "میرا": "mera", "میرے": "mere", "تم": "tum", "آپ": "aap",
    "کھولو": "kholo", "کھول": "khol", "بند": "band", "گیا": "gaya",
    "گئی": "gayi", "رہا": "raha", "رہی": "rahi", "ہو": "ho",
    "تھا": "tha", "تھی": "thi", "دو": "do", "دے": "de",
    "لگا": "laga", "لگاؤ": "lagao", "چل": "chal", "چلاؤ": "chalao",
    "سن": "sun", "بول": "bol", "آیا": "aya", "آئی": "aayi",
    "ایک": "ek", "کیا": "kya", "کیوں": "kyon", "کب": "kab",
    "کہاں": "kahan", "کون": "kaun", "اس": "is", "اسے": "ise",
    "ان": "in", "نے": "ne", "تو": "to", "جو": "jo", "بہت": "bohat",
    "اچھا": "achha", "ٹھیک": "theek", "پھر": "phir", "اگر": "agar",
    "لیکن": "lekin", "آج": "aaj", "کل": "kal", "ابھی": "abhi",
    "واپس": "wapas", "اوپر": "upar", "نیچے": "neeche",
    "گھر": "ghar", "نام": "naam", "گانا": "gana", "گانے": "gane",
    "دیکھو": "dekho", "بتاؤ": "batao", "چاہیے": "chahiye",
    "نمبر": "number", "پروفائل": "profile", "اوپن": "open",
    "مجھے": "mujhe", "تمہیں": "tumhe", "اسے": "ise",
    "کوئی": "koi", "کچھ": "kuch", "سب": "sab", "اپنا": "apna",
    "اپنی": "apni", "والا": "wala", "والی": "wali",
    "رہے": "rahe", "ہوں": "hoon", "جاؤ": "jao", "آؤ": "ao",
    "مل": "mil", "رکھ": "rakh", "سناؤ": "sunao", "چلا": "chala",
    "تک": "tak", "دیا": "diya", "لیا": "liya", "اپنے": "apne",
    "کیسے": "kaise", "وہی": "wohi", "یہی": "yehi", "کرنا": "karna",
    "کرنے": "karne", "ہونا": "hona", "چاہتا": "chahta",
    "لگتا": "lagta", "بتا": "bata", "سنو": "suno", "دیکھ": "dekh",
    "چلو": "chalo", "رکو": "ruko", "سکتا": "sakta", "دس": "das",
}
_UR_CH = {"ا": "a", "آ": "aa", "ب": "b", "پ": "p", "ت": "t",
          "ٹ": "t", "ث": "s", "ج": "j", "چ": "ch", "ح": "h",
          "خ": "kh", "د": "d", "ڈ": "d", "ذ": "z", "ر": "r",
          "ڑ": "r", "ز": "z", "ژ": "zh", "س": "s", "ش": "sh",
          "ص": "s", "ض": "z", "ط": "t", "ظ": "z", "ع": "a",
          "غ": "gh", "ف": "f", "ق": "q", "ک": "k", "گ": "g",
          "ل": "l", "م": "m", "ن": "n", "و": "o", "ہ": "h",
          "ھ": "h", "ی": "i", "ے": "e", "ء": "", "ؤ": "o",
          "ئ": "i", "َ": "a", "ِ": "i", "ُ": "u", "ّ": "",
          "ٰ": "a", "‌": "", "ـ": ""}


def _gur_roman(text):
    """Gurmukhi (Punjabi) script ko Roman me - Devanagari wala
    engine, Gurmukhi tables ke sath; sat-sira (halant) 0A4D."""
    text = text.translate(_GUR_DIG_TR)
    out = []
    cur = ""
    for ch in text:
        if "\u0a00" <= ch <= "\u0a7f":
            cur += ch
        else:
            if cur:
                out.append(_dev_word_roman(
                    cur, _GUR_VOW, _GUR_MAT, _GUR_CON, _GUR_SYM,
                    halant=chr(0x0A4D)))
                cur = ""
            out.append(ch)
    if cur:
        out.append(_dev_word_roman(
            cur, _GUR_VOW, _GUR_MAT, _GUR_CON, _GUR_SYM,
            halant=chr(0x0A4D)))
    return "".join(out)


def _ur_roman(text):
    text = text.replace("۔", ".").replace("؟", "?") \
               .replace("،", ",")
    words = text.split(" ")
    out = []
    for w in words:
        if w in _UR_WORDS:
            out.append(_UR_WORDS[w])
        elif any("ऀ" <= c <= "ॿ" for c in w):
            out.append(_dev_word_roman(w))
        else:
            out.append("".join(_UR_CH.get(c, c) for c in w))
    return " ".join(out)


def _romanize(text):
    """Chat box me dikhane se pehle Devanagari/Urdu script ko
    Roman me badlo. Latin wala hissa waisa hi rehta hai."""
    if not text:
        return text
    try:
        if any("ऀ" <= c <= "ॿ" for c in text):
            return _dev_roman(text)
        if any("඀" <= c <= "෿" for c in text):
            return _sin_roman(text)
        if any("\u0a00" <= c <= "\u0a7f" for c in text):
            return _gur_roman(text)
        if any("؀" <= c <= "ۿ" for c in text):
            return _ur_roman(text)
    except Exception:
        pass
    return text


def _live_chat_tailer():
    """Live ki guftagu chat me - 2026-12-09 (User: "jaise main bolun waise waise likha jaye, aur
    jawab bhi jaise bolti jaye waise likha jaye"). live_mode ke 'RAW' tukde (asal script) jod kar
    har naye tukde par POORA jumla Roman karo aur usi ek bubble ko barhao (type 'talk').
    Pehle: tukda-tukda Roman (lafz toot-te the: 'tum haari') + baat khatam hone par ek dafa."""
    import itertools
    path = BASE / "shared" / "live-mode-log.txt"
    pos = 0
    try:
        if path.exists():
            pos = path.stat().st_size
    except Exception:
        pass
    try:
        import margus_roman as _mr
    except Exception:
        _mr = None
    ids = itertools.count(1)
    st = {"who": None, "raw": "", "id": None, "shown": ""}

    def disp(raw):
        t = raw
        try:
            t = _mr.to_roman(raw) if _mr else _romanize(raw)
        except Exception:
            pass
        t = re.sub(r"<[^>]{0,25}>", " ", t)           # <noise>, <no speech> waghera
        t = re.sub(r"\{[A-Za-z _-]{1,20}\}", " ", t)  # 2026-12-23: {pause} jaise nishaan chat me nahi
        return re.sub(r"\s+", " ", t).strip()

    def meaningful(t):
        n = len(re.findall(r"[A-Za-z0-9]", t))
        return n >= 3 or t.lower().strip(".?! ") in ("ok", "ji", "ha", "na", "no")

    def push(done):
        t = disp(st["raw"])
        if meaningful(t):
            if t != st["shown"] or done:
                ui_push({"type": "talk", "id": st["id"], "who": "me" if st["who"] == "user" else "ai",
                         "text": t, "done": bool(done)})
                st["shown"] = t
        elif st["shown"] and done:
            ui_push({"type": "talk", "id": st["id"], "text": "", "done": True, "drop": True})

    def finish():
        if st["who"] and st["raw"]:
            push(True)
            t = disp(st["raw"])
            if meaningful(t):
                UIQ.put(("you" if st["who"] == "user" else "bot", t))   # history waisi hi
        st.update(who=None, raw="", id=None, shown="")

    rest = ""
    while True:
        try:
            if path.exists():
                size = path.stat().st_size
                if size < pos:
                    pos = 0
                if size > pos:
                    with path.open("r", encoding="utf-8", errors="replace") as f:
                        f.seek(pos)
                        data = f.read()
                        pos = f.tell()
                    data = rest + data
                    lines = data.split("\n")
                    rest = lines.pop() if lines else ""
                    changed = False
                    for line in lines:
                        who = None
                        if "USER RAW:" in line:
                            who, frag = "user", line.split("USER RAW:", 1)[1]
                        elif "JARVIS RAW:" in line:
                            who, frag = "bot", line.split("JARVIS RAW:", 1)[1]
                        if who:
                            try:
                                frag = json.loads(frag.strip())
                            except Exception:
                                frag = frag.strip()
                            if st["who"] != who:
                                finish()
                                st.update(who=who, id=f"lv{next(ids)}")
                            st["raw"] += frag
                            changed = True
                        elif "MASLA:" in line and "SETUP MASLA" not in line:
                            ui("sys", line.split("MASLA:", 1)[1].strip())
                        elif "CHUP RAHA:" in line:
                            finish()
                            _why = line.split("CHUP RAHA:", 1)[1].strip()
                            if time.time() - st.get("quiet_at", 0) > 30:
                                st["quiet_at"] = time.time()
                                ui("sys", "Chup rahi - " + _why + ". Mujh se baat karni ho to naam lein (" + _char_name() + " / Margus).")
                                _soch_event("quiet", _why)
                        elif "HINT:" in line:
                            finish()
                            ui("sys", "Not answering - wake-word mode is on. "
                               "Say 'Anadia' or 'Margus' first.")
                        elif ("TOOLCALL:" in line or "TURN COMPLETE" in line
                              or "SETUP COMPLETE" in line):
                            finish()
                            if "TOOLCALL: " in line:      # 2026-12-10: Neural web me roshni ki lehar
                                try:
                                    _tn = line.split("TOOLCALL: ", 1)[1].split(" ", 1)[0].strip()
                                    ui_push({"type": "tool_activity", "name": _tn[:60]})
                                except Exception:
                                    pass
                            changed = False
                    if changed and st["who"]:
                        push(False)
        except Exception:
            pass
        time.sleep(0.15)


def _resume_voice():
    # Purana worker retire ho chuka hai (User ka hukam 2026-10-27
    # 12:32) - ye ab kuch start NAHI karta. Live hi ek hi system hai.
    ui("sys", "(Purana bolne wala system retire hai - sirf Live "
              "chalega.)")


def _live_launch():
    time.sleep(2.5)   # purane worker ko mic chhorne ka waqt do
    # Live DEFAULT hai (User ka hukam 2026-10-27 12:13): session khud
    # khatam ho to dobara shuru karo. Sirf do surten me purana mode:
    # (1) stop file mojood ho (User ne khud band kiya), ya
    # (2) Live lagatar 3 dafa foran marr jaye (internet/key ka masla).
    while LIVE["active"]:
        t0 = time.time()
        try:
            logf = open(BASE / "shared" / "live-mode-proc.log", "a",
                        encoding="utf-8")
            proc = subprocess.Popen(
                _child_cmd("live"),
                cwd=str(BASE), stdout=logf, stderr=logf)
            try:
                logf.close()
            except Exception:
                pass
        except Exception as e:
            ui("sys", f"(Live shuru nahi ho saka: {e})")
            proc = None
        if proc is not None:
            LIVE["proc"] = proc
            proc.wait()
            LIVE["proc"] = None
        if not LIVE["active"]:
            break
        if LIVE_STOP_FILE.exists():
            ui("sys", "(Live band kar diya gaya hai.)")
            break
        # Fix Wave 1 (P2-c): purana 'ran < 8' wala qayda khatam —
        # ab sliding gin-ti: pichhle 5 minute me 4+ moten = STORM,
        # chahe har run kitna hi jiya ho (~9s jee kar marne wala
        # chakkar bhi ab pakra jayega).
        _now = time.time()
        _deaths = [d for d in LIVE.get("deaths", [])
                   if _now - d < 300]
        _deaths.append(_now)
        LIVE["deaths"] = _deaths
        if len(_deaths) >= 4:
            LIVE["deaths"] = []
            try:
                (BASE / "shared" / "live-clear-handle.txt").write_text(
                    "storm", encoding="utf-8")
            except Exception:
                pass
            ui("sys", "(RECONNECT STORM - Live baar baar band ho "
                      "raha hai. 2 minute ruka hua hun, phir fresh "
                      "session ke saath dobara koshish karun ga.)")
            ui_status("Live: reconnect storm - 2 minute ka waqfa")
            _diary_add("RECONNECT STORM - 120s pause, handle "
                       "saaf karne ka hukm de diya")
            for _ in range(24):
                if not LIVE["active"] or LIVE_STOP_FILE.exists():
                    break
                time.sleep(5)
        else:
            ui("sys", "(Live session khatam - dobara shuru kar raha "
                      "hun, Live default hai.)")
        time.sleep(3)
    LIVE["active"] = False
    LIVE["fails"] = 0
    if LIVE_STOP_FILE.exists():
        ui_status("Live band hai - 'live mode' likho to shuru kar dun ga")
    else:
        ui_status("Live nahi chal raha - internet check karo")
    _resume_voice()
    _start_wake_listener()



# ============ WAKE LISTENER (Marhala 2, 2026-11-07) ============
# Seekha hua usool: Live band ho to Margus goonga na rahe -
# ek HALKA sunne wala sirf NAAM sunta rahe; naam sunte hi
# Live wapas shuru. Ye purana worker NAHI hai: koi hukum
# nahi sunta, koi jawab nahi deta - sirf jagata hai.
WAKE_NAMES = ("jarvis", "jarves", "jarbis", "jervis",
              "nadia", "anadiya", "nadya",
              "margus", "margas", "marcus", "markus",
              "anadia", "anaadia", "marvo")
_WAKE_TX = []
_WAKE_THREAD = [False]


def _wake_log(msg):
    try:
        with open(BASE / "shared" / "wake-listener.log", "a",
                  encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ")
                    + msg + "\n")
    except Exception:
        pass


def _wake_listener(gen):
    import sounddevice as sd
    if not ENGINE_OK:
        _wake_log("whisper engine tayyar nahi - wake "
                  "listener nahi chala")
        return
    # 2026-12-10 FIX (User: "mic band hota hai tab bhi sun rahe hote hain"): pehle ye listener mute
    # file ko dekhta hi nahi tha - Live band hote hi mic khol kar sunta aur naam par Live jaga deta.
    # Ab mic band = ye mic kholta hi nahi; unmute hone ka intezar karta hai.
    while LIVE_MUTE_FILE.exists():
        if WAKE_GEN[0] != gen or LIVE["active"] or USER_QUIT_FILE.exists():
            return
        time.sleep(0.5)
    _wake_log("wake listener shuru - sirf naam sun raha hai")
    ui_status("Live band hai - naam bolo to jaga dun ga")
    _muted_out = False
    try:
        _stream = sd.InputStream(samplerate=SR, channels=1,
                                 dtype="int16", blocksize=FRAME)
    except Exception as e:
        _wake_log("mic nahi khula: %s" % e)
        return
    with _stream as stream:
        while WAKE_GEN[0] == gen and not LIVE["active"]:
            if USER_QUIT_FILE.exists():
                break
            if LIVE_MUTE_FILE.exists():          # sunte hue mic band kiya: mic foran chhoro
                _wake_log("mic band (mute) - wake listener ne mic chhor diya")
                _muted_out = True
                break
            try:
                wav = record_utterance(stream,
                                       start_timeout=1.0)
            except Exception:
                break
            if wav is None:
                continue
            # Audit fix 2026-11-07: duty cycle - 9s se lambi
            # lagatar take (TV/gu) transcribe NAHI hogi (naam
            # chhoti pukaar hoti hai), aur ek minute me 6 se
            # zyada transcriptions par cooldown.
            # FIX 2026-12-05: record_utterance file ka RASTA deta hai (bytes
            # nahi) - len(path) se poora wake listener crash ho jata tha.
            try:
                _wlen = os.path.getsize(wav) if not isinstance(wav, (bytes, bytearray)) else len(wav)
            except Exception:
                _wlen = 0
            if _wlen > 9 * 32000 + 44:
                continue
            _wnow = time.time()
            _WAKE_TX[:] = [t for t in _WAKE_TX
                           if _wnow - t < 60]
            if len(_WAKE_TX) >= 6:
                time.sleep(5)
                continue
            _WAKE_TX.append(_wnow)
            try:
                text = transcribe(wav, lang="en",
                                  prompt=CMD_PROMPT,
                                  profile="short")
            except Exception:
                time.sleep(1.2)
                continue
            if not text:
                time.sleep(1.2)
                continue
            low = apply_corrections(romanise(text)).lower()
            words = [w.strip(" .,!?:;-") for w in low.split()]
            if any(w in WAKE_NAMES for w in words):
                _wake_log("naam suna - Live shuru kar raha hun")
                ui("sys", "(Naam suna - Live shuru kar raha hun.)")
                break
    if _muted_out:
        return _wake_listener(gen)               # unmute ka intezar, phir dobara (mic band rehta hai)
    if (WAKE_GEN[0] == gen and not LIVE["active"]
            and not USER_QUIT_FILE.exists() and not LIVE_MUTE_FILE.exists()):
        start_live()


def _wake_thread(gen):
    try:
        _wake_listener(gen)
    finally:
        _WAKE_THREAD[0] = False


def _start_wake_listener():
    if LIVE["active"]:
        return
    try:                                   # 2026-12-10: "Start button" pasand = sirf User ke dabane par chalu
        if _load_sibling("margus_startup").get(BASE)["voice"] == "button":
            return
    except Exception:
        pass
    if _WAKE_THREAD[0]:
        return
    _WAKE_THREAD[0] = True
    WAKE_GEN[0] += 1
    threading.Thread(target=_wake_thread,
                     args=(WAKE_GEN[0],), daemon=True).start()


def _live_boot():
    """Assistant khulte hi Live khud shuru (default mode)."""
    # Marhala 2 (2026-11-07): pehle sirf khidki khule aur settle ho, phir Live - boot ka bojh ek sath nahi.
    # 2026-12-23 TEZ SHURUAT: fixed 15 s ki jagah - page jur jaye to 2 s baad (zyada se zyada 15 s).
    _PAGE_CONNECTED.wait(13)
    time.sleep(2)
    _boot_mark("voice starting")
    # Har NAYI shuruaat UNMUTED (User ki shikayat 2026-10-27 13:13:
    # purani mute file pari reh gayi thi - session chal raha tha
    # lekin mic/bulawa dono band, na jawab na kaam. Mute sirf usi
    # run ke liye hai; dobara khulne par Jarvis sunta hai.)
    try:
        _was_muted = LIVE_MUTE_FILE.exists()
        LIVE_MUTE_FILE.unlink(missing_ok=True)
        ui_push({"type": "mute_state", "muted": False})   # 2026-12-10: UI hamesha sach dikhaye
        if _was_muted:
            ui("sys", "(Nayi shuruaat - mic dobara on hai. Band karna ho to mic button ya Ctrl+Alt+M.)")
    except Exception:
        pass
    # 2026-12-23 (User): "jo zabaan ek dafa select ho jaye wahi rahe" - pehle har shuruaat par zabardasti
    # Urdu likh di jati thi. Ab Settings wali zabaan hi chalti hai (na ho to Urdu).
    try:
        if not (BASE / "live-lang.txt").exists():
            (BASE / "live-lang.txt").write_text("ur", encoding="utf-8")
    except Exception:
        pass
    try:                                   # 2026-12-10 MARGUS SHURUAT: "Start dabane par" = khud mat chalao
        if not _load_sibling("margus_startup").should_autostart_voice(BASE):
            _push_live_state()
            return
    except Exception:
        pass
    if not LIVE["active"]:
        ui("sys", "(Live default hai - khud-ba-khud Live shuru kar "
                  "raha hun.)")
        start_live()


_LIVE_ALLOWED = [False]   # 2026-12-10 MARGUS SHURUAT: is run me User ne Start dabaya?


_UI_VISIBLE = [True]   # page batata hai: window nazar aa rahi hai (chhupi/minimize/notch = False)
_OPEN_LINKS = {"https://aistudio.google.com/apikey", "https://console.anthropic.com/settings/keys",
               "https://github.com/itsanusrafiq/margus-voice-assistant/releases/latest"}


def _lite_now():
    try:
        return bool(_load_sibling("margus_prefs").lite_effective(BASE))
    except Exception:
        return False


def _features():
    """Public build: kaunse madadgar programs is PC par hain (UI un ke hisse chhupata hai)."""
    out = {"type": "features", "hermes": False, "browser": False}
    try:
        out["hermes"] = (_hermes_home() / "bin" / "hermes.exe").exists()
    except Exception:
        pass
    try:
        out["browser"] = _load_sibling("margus_browser")._exe() is not None
    except Exception:
        pass
    return out


def _gemini_key_present():
    try:
        if len(str(_load_sibling("margus_keys").read(BASE, "gemini") or "").strip()) > 10:
            return True
    except Exception:
        pass
    try:
        return len((BASE / "gemini-key.txt").read_text(encoding="utf-8").strip()) > 10
    except Exception:
        return False


def start_live():
    if not _gemini_key_present():
        ui("sys", "To talk, Margus needs your free Google Gemini API key. Get one at aistudio.google.com/apikey, "
                  "then paste it in Settings > Brain and keys.")
        ui_push({"type": "need_key"})
        LIVE["active"] = False
        _push_live_state()
        return
    try:
        if not _LIVE_ALLOWED[0]:
            if _load_sibling("margus_startup").should_autostart_voice(BASE):
                _LIVE_ALLOWED[0] = True
            else:
                import traceback as _tb
                _who = " <- ".join(f.name for f in _tb.extract_stack()[-4:-1][::-1])
                print("SHURUAT: live roka (Start ka intezar) - bulane wala:", _who)
                _push_live_state()
                return
    except Exception:
        pass
    if LIVE["active"]:
        ui("sys", "(Live pehle se chal raha hai.)")
        return
    LIVE["active"] = True
    try:
        LIVE_STOP_FILE.unlink(missing_ok=True)
    except Exception:
        pass
    try:
        # SELF-HEAL: purani heartbeat nayi shuruaat me
        # parhi na jaye - talker apni pehli beat khud
        # likhe ga; file ki adam-maujoodgi par watchdog
        # khamosh rehta hai.
        (BASE / "shared" / "talker-hb.json").unlink(
            missing_ok=True)
    except Exception:
        pass
    ui("sys", "(Live conversation shuru ho raha hai - mic Live ko "
              "diya gaya.)")
    ui_status("Live conversation shuru ho raha hai...")
    RUN_FLAG.clear()
    WORKER_GEN[0] += 1
    WAKE_GEN[0] += 1
    threading.Thread(target=_live_launch, daemon=True).start()
    _push_live_state()


def _push_live_state():
    """2026-12-10: UI ko batao awaaz chalu hai ya nahi (Start button ke liye)."""
    try:
        ui_push({"type": "live_state", "active": bool(LIVE["active"])})
    except Exception:
        pass


def stop_live():
    try:
        LIVE_STOP_FILE.write_text("stop", encoding="utf-8")
    except Exception:
        pass
    LIVE["active"] = False
    _push_live_state()
    _lp = LIVE.get("proc")
    if _lp is not None:
        def _term_later(p=_lp):
            time.sleep(4)
            try:
                if p.poll() is None:
                    p.terminate()
            except Exception:
                pass
        threading.Thread(target=_term_later,
                         daemon=True).start()
    ui("sys", "(Live band karne ka ishara bhej diya.)")
    _start_wake_listener()


def _live_control(text):
    """Likhe hue start/stop jumle pakro. True = hukum yahin nipat gaya."""
    low = (text or "").strip().lower()
    if not low:
        return False
    if LIVE["active"]:
        if any(p in low for p in LIVE_STOP_PHRASES):
            stop_live()
            return True
        return False
    if any(p in low for p in LIVE_START_PHRASES):
        _LIVE_ALLOWED[0] = True
        start_live()
        return True
    return False


# ============ VOICE WORKER ============
def voice_worker(gen):
    import sounddevice as sd
    if not ENGINE_OK:
        ui("sys", "MASLA: whisper.cpp tayyar nahi hai. Pehle setup-whispercpp.bat chalao.")
        return
    _np = sum(len(v["profiles"]) for v in BROWSERS.values())
    ui("sys", f"Naksha tayyar: {len(BROWSERS)} browsers, {_np} profiles, {len(APPS)} softwares.")
    with sd.InputStream(samplerate=SR, channels=1, dtype="int16", blocksize=FRAME) as stream:
        ACTIVE_STREAM[0] = stream
        speak("Voice system tayyar hai. Jarvis bolo, ya seedha hukum do.")
        while RUN_FLAG.is_set() and WORKER_GEN[0] == gen:
            # likha hua hukum pehle
            try:
                typed = TYPEDQ.get_nowait()
            except queue.Empty:
                typed = None
            if typed is not None:
                GATE["kind"] = "typed"
                if handle_command(typed):
                    RUN_FLAG.clear()
                    ui_status("So raha hai - Sunna daba kar jagao")
                    break
                continue
            ui_status("Sun raha hai...")
            if _app_muted():
                # Interface mute: purane voice worker ka mic bhi band.
                time.sleep(0.5)
                continue
            # Echo guard: apni awaz bajte hue mic band rakho (30s cap)
            _w0 = time.time()
            while time.time() < PLAYING["until"] and time.time() - _w0 < 30:
                time.sleep(0.15)
            wav = record_utterance(stream, start_timeout=1.0)
            if wav is None:
                continue
            ui_status("Pehchan raha hai...")
            dur = 0.0
            try:
                with wave.open(str(wav), "rb") as _w:
                    dur = _w.getnframes() / float(_w.getframerate())
            except Exception:
                pass
            if dur <= 2.8:
                raw_text = transcribe(wav, lang="en", prompt=CMD_PROMPT,
                                      profile="short")
            else:
                raw_text = transcribe(wav, lang="auto", prompt=CHAT_PROMPT,
                                      profile="long")
            if not raw_text or len(raw_text) < 2:
                continue
            text = apply_corrections(romanise(raw_text))
            if text.lower() in HALLUCINATIONS:
                ui("sys", "(Hallucination roka gaya - phir sun raha hun.)")
                continue
            if _is_self_echo(text):
                ui("sys", "(Apni hi awaz thi - chhor diya.)")
                continue
            ui("you", text)
            command = extract_command(text)
            if command is None and text != raw_text:
                _c2 = extract_command(raw_text)
                if _c2 is not None:
                    command = romanise(_c2)
            if command is None and len(text.split()) <= 6:
                # Chhoti awaz par whisper aksar zabaan ghalat pakar leta
                # hai ('Jarvis' French fuzool ban jata hai - User ki photo
                # 2026-10-27 06:20) - English/Urdu mode me dobara pehchano.
                for _lang in ("en", "ur"):
                    _t2 = transcribe(wav, lang=_lang, prompt=CMD_PROMPT,
                                     profile="short")
                    if not _t2:
                        continue
                    _t2r = apply_corrections(romanise(_t2))
                    _c3 = extract_command(_t2r)
                    if _c3 is None:
                        _c3 = extract_command(_t2)
                        if _c3 is not None:
                            _c3 = romanise(_c3)
                    if _c3 is not None:
                        ui("sys", "(Pehchan dobara koshish se mili.)")
                        command = _c3
                        break
            if command is None:
                # User ka hukm (2026-10-27 08:43): IGNORE khatam.
                # Samajh na aye to khamosh girana nahi - baat chat ko
                # do, wo andaze se jawab de ya ek sawal puche. Chat
                # koi action nahi kar sakti, is liye ye rasta mehfooz
                # hai (stray-speech guard wali pabandi barqarar).
                if _fallback_ok(text):
                    LAST_FALLBACK[0] = time.time()
                    LAST_FALLBACK[1] = text.lower()
                    GATE["kind"] = "fallback"
                    ui("sys", "(Samajh nahi aya - puch kar jawab deta hun.)")
                    chat_reply(text)
                else:
                    ui("sys", "(Background awaz lagi - chhor diya.)")
                continue
            if command == "":
                GATE["kind"] = "wake"
                speak("Ji?", wait=False)
                wav2 = record_utterance(stream, start_timeout=10, silence_end=SILENCE_END_CMD)
                if wav2 is None:
                    continue
                ui_status("Pehchan raha hai...")
                command = transcribe(wav2, lang="auto", prompt=CHAT_PROMPT,
                                     profile="long")
                if not command:
                    speak("Samajh nahi aya. Dobara bolo.")
                    continue
                command = apply_corrections(romanise(command))
                ui("you", command)
            if handle_command(command):
                RUN_FLAG.clear()
                ui_status("So raha hai - Sunna daba kar jagao")
                break
            ui_status("Sun raha hai...")

# ============ GUI (AFIN7/jarvis HUD ki buniyad par) ============
import customtkinter as ctk

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

app = ctk.CTk()
# 2026-12-14 (User ki tasveer: "Muse Voice" khidki khul gayi): ye purani HUD sirf andar ka
# dhaancha (Tk mainloop) hai. iconify() se startup par flash hoti, taskbar me rehti, aur kabhi
# Windows ise poora khol deta. Ab withdraw(): bilkul chhupi - na flash, na taskbar.
app.withdraw()
app.title("Margus engine")
app.geometry("620x720")
app.minsize(480, 560)

header = ctk.CTkLabel(app, text="M U S E   V O I C E",
                      font=("Segoe UI", 20, "bold"))
header.pack(pady=(14, 0))

status_label = ctk.CTkLabel(app, text="Shuru ho raha hai...",
                            font=("Segoe UI", 13), text_color="#7fd4ff")
status_label.pack(pady=(2, 8))

chat_box = ctk.CTkTextbox(app, width=580, height=520, font=("Segoe UI", 13))
chat_box.pack(padx=16, pady=(0, 10), fill="both", expand=True)
chat_box.configure(state="disabled")

def add_message(sender, text):
    chat_box.configure(state="normal")
    chat_box.insert("end", f"{sender}: {text}\n\n")
    try:
        _lines = int(chat_box.index("end-1c").split(".")[0])
        if _lines > 600:
            chat_box.delete("1.0", f"{_lines - 600}.0")
    except Exception:
        pass
    chat_box.configure(state="disabled")
    chat_box.see("end")

def pump_ui():
    try:
        while True:
            kind, text = UIQ.get_nowait()
            if kind == "you":
                add_message("Tum", text)
            elif kind == "bot":
                add_message("Assistant", text)
            elif kind == "sys":
                add_message("System", text)
            elif kind == "status":
                status_label.configure(text=text)
    except queue.Empty:
        pass
    app.after(120, pump_ui)

def on_send():
    text = entry.get().strip()
    if not text:
        return
    entry.delete(0, "end")
    add_message("Tum", text)
    if _live_control(text):
        return
    if LIVE["active"]:
        ui("sys", "(Live chal raha hai - likha hua hukum abhi nahi "
                  "chalega.)")
        return
    if not RUN_FLAG.is_set():
        start_listening()
    TYPEDQ.put(text)

def toggle_listen():
    if RUN_FLAG.is_set():
        RUN_FLAG.clear()
        status_label.configure(text="Ruka hua hai - Sunna daba kar shuru karo")
        listen_btn.configure(text="Sunna")
    else:
        start_listening()

def start_listening():
    # Purana worker retire hai - Sunna button ab Live shuru karta hai.
    if LIVE["active"]:
        return
    ui("sys", "(Sunna = ab Live shuru karna hai.)")
    start_live()

bottom = ctk.CTkFrame(app, fg_color="transparent")
bottom.pack(padx=16, pady=(0, 14), fill="x")

entry = ctk.CTkEntry(bottom, placeholder_text="Yahan hukum likho...",
                     font=("Segoe UI", 13))
entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
entry.bind("<Return>", lambda e: on_send())

send_btn = ctk.CTkButton(bottom, text="Bhejo", width=70, command=on_send)
send_btn.pack(side="left", padx=(0, 8))

listen_btn = ctk.CTkButton(bottom, text="Sunna", width=110, command=toggle_listen)
listen_btn.pack(side="left")


# ============ NTFY: HATA DIYA (2026-12-14) ============
# User: "main phone me ye istemaal hi nahi karta, ye befizool hai". Code + config backup:
# _backups\parked-ntfy-20261214 (README me wapas lagane ka tareeqa). Bulane wali jagahen
# waisi hain - ye khaali function kuch nahi bhejta.
def _notify_send(cls, text):
    return None


def _soch_event(kind, text):
    try:
        if _load_sibling("margus_prefs").get(BASE).get("soch", True):
            _load_sibling("margus_soch").event(BASE, kind, text)
    except Exception:
        pass


def _char_name():
    try:
        return _load_sibling("margus_prefs").char_name(BASE)
    except Exception:
        return "Anadia"


def _soch_loop():
    """2026-12-10 MARGUS SOCH: har 20 s saamne kya hai (sirf is laptop par, Settings se band ho sakta hai)."""
    time.sleep(30)
    try:
        _load_sibling("margus_soch").prune(BASE)
    except Exception:
        pass
    while True:
        try:
            if _load_sibling("margus_prefs").get(BASE).get("soch", True):
                _load_sibling("margus_soch").note(BASE, _load_sibling("margus_presence").read())
        except Exception as _e:
            print("SOCH:", _e)
        time.sleep(20)


threading.Thread(target=_soch_loop, daemon=True).start()


def _update_loop():
    """2026-12-10 MARGUS UPDATE: khulne par pichhle update ka natija batao; phir (Settings me on ho to)
    har 6 ghante naya version dekho - sirf batao, lagao kabhi nahi."""
    time.sleep(25)
    try:
        um = _load_sibling("margus_update")
        r = um.take_result(BASE)
        if r:
            _diary_add("UPDATE NATIJA: " + str(r.get("msg")))
            ui_card("Update" if r.get("ok") else "Update nahi laga", str(r.get("msg")))
    except Exception as _e:
        print("UPDATE result:", _e)
    told = ""
    time.sleep(95)
    while True:
        try:
            if _load_sibling("margus_prefs").get(BASE).get("update_auto", True):
                um = _load_sibling("margus_update")
                c = um.check(BASE, _load_sibling("margus_onboard").VERSION)
                if c.get("available") and c.get("new_version") != told:
                    told = c["new_version"]
                    if c.get("source") == "github":
                        ui_card("New Margus available", f"Margus {told} is out on GitHub. Open Settings > Updates and "
                                                        "press 'Update' - I never install anything on my own.")
                    else:
                        ui_card("Naya Margus tayyar", f"Margus {told} aa gaya ({c['files']} files). Settings > Updates me "
                                                      "'Restart and update' dabayein - main khud nahi lagati.")
                    _diary_add(f"UPDATE MILA: {told}")
        except Exception as _e:
            print("UPDATE check:", _e)
        time.sleep(6 * 3600)


threading.Thread(target=_update_loop, daemon=True).start()


# ---- 2026-12-13 MARGUS 3.0: asal worker dimaag (Claude Opus 5.5, Agent SDK) ----
def _brain3_tool_names():
    """Margus ke purane auzaaron ki fehrist (live_mode.py se) - dimaag ke 'laptop' darwaze ke liye."""
    try:
        src = (BASE / "live_mode.py").read_text(encoding="utf-8")
    except Exception:
        return "laptop tools ki fehrist nahi mili"
    out = []
    for m in re.finditer(r'\{"name": "([a-z_]+)",\s*"description": ((?:"(?:[^"\\]|\\.)*"\s*)+)', src):
        nm = m.group(1)
        if nm in ("start_job", "job_status", "job_answer", "stop_job", "ask_muse", "muse", "end_live_session",
                  "end_session_summary", "set_character", "show_card"):
            continue
        desc = re.sub(r'"\s*"', "", m.group(2)).strip().strip('"')
        seg = src[m.end(): m.end() + 900]
        props = re.findall(r'"([a-z_0-9]+)": \{"type"', seg.split('{"name":')[0])
        props = [x for x in dict.fromkeys(props) if x not in ("parameters", "properties")]
        out.append(f"{nm}({', '.join(props)}): {desc[:160]}")
    return "\n".join(out)


_BRAIN3 = None
try:
    _BRAIN3 = _load_sibling("margus_brain3")
    if _BRAIN3 is not None:
        _BRAIN3.init(BASE, ui_push=ui_push, ui=ui, inject=lambda t: _live_inject(t),
                     tool_exec=lambda n, a: _live_tool_exec(n, a), tool_names=_brain3_tool_names,
                     screenshot=lambda tag: _take_screenshot(tag),
                     mem_recall=lambda q: __import__("margus_memory").recall(q, limit=8),
                     mem_save=lambda k, v, c="work": __import__("margus_memory").remember(k, v, c, trust=2, source="margus-brain"),
                     mem_context=lambda n=3500: __import__("margus_memory").build_context(max_chars=n))
        print("BRAIN3:", _BRAIN3.ready())
except Exception as _b3e:
    print("BRAIN3 shuru nahi hua:", _b3e)


def _proactive_push(text):
    """Khud boli jane wali baat - live_mode isay tab bolta hai jab User
    40s se chup ho (beech me nahi tokta)."""
    try:                                   # 2026-12-10 Settings: "khud pehle bolna" band / khamoshi ke ghante / roz ki hadd
        _pm = _load_sibling("margus_prefs")
        _why = ""
        if not _pm.may_speak_first(BASE):
            _why = "Settings ki khamoshi"
        else:
            _lim = int(_pm.get(BASE).get("daily_limit") or 0)
            if _lim and _load_sibling("margus_soch").spoke_today(BASE) >= _lim:
                _why = f"aaj ki hadd ({_lim}) poori"
        if _why:
            ui("sys", "\U0001F514 " + text)
            _diary_add(f"KHUD NAHI BOLA ({_why}) - sirf card: " + text)
            _soch_event("held", f"{text} ({_why})")
            return
    except Exception:
        pass
    _soch_event("spoke", text)
    try:
        qd = BASE / "shared" / "proactive-queue"
        qd.mkdir(parents=True, exist_ok=True)
        (qd / f"p-{int(time.time() * 1000)}.txt").write_text(
            "Khud se User ko mukhtasar (1-2 jumle) batao, unhon ne poocha nahi - "
            "seedhi baat, koi sawal nahi: " + text, encoding="utf-8")
    except Exception:
        pass
    try:
        ui("sys", "\U0001F514 " + text)
    except Exception:
        pass
    _diary_add("KHUD BOLA: " + text)


def _proactive_loop():
    """BATCH 1 2026-12-05: Margus khud bole - battery/disk/internet."""
    time.sleep(45)
    try:
        _wm = _load_sibling("margus_watch")
    except Exception as e:
        print("WATCH load:", e)
        return

    probes = _wm.default_probes()
    while True:
        try:
            say, held, why = _wm.tick(BASE, probes)
            for t in say:
                _proactive_push(t)
        except Exception as e:
            print("WATCH tick:", e)
        time.sleep(_wm.CHECK_EVERY)


DOER_STATE = {"doer": None, "goal": ""}


def _doer_push(status, **kw):
    """Interface ko Margus (worker) ki halat: running/done/needs_user/stopped/error/timeout."""
    try:
        m = {"type": "doer", "status": status}
        m.update(kw)
        ui_push(m)
    except Exception:
        pass


def _doer_start(goal):
    st = DOER_STATE
    goal = (goal or "").strip()
    if not goal:
        return "Kya kaam karna hai? goal do."
    if st.get("doer") and st["doer"].status == "running":
        # 2026-12-09 (roadmap 6): thukrao mat - line me lagao, pehla khatam hote hi khud chalega
        if len(DOER_QUEUE) >= 5:
            return "Line me pehle hi 5 kaam hain - pehle unhein khatam hone do."
        DOER_QUEUE.append(goal)
        try:
            ui("sys", f"\u23F3 Line me laga diya (number {len(DOER_QUEUE)}): {goal[:80]}")
        except Exception:
            pass
        return ""
    threading.Thread(target=_doer_run_glow, args=(goal,), daemon=True).start()
    return ""


DOER_QUEUE = []


GLOW_FLAG = BASE / "shared" / "doer-active.txt"


# 2026-12-09 (User: "control diya, notch banaya, glow nahi aaya"): glow sirf Doer par
# chalta tha. Ab teen halaten: Desktop-control button on / Doer chal raha / awaaz se
# screen ka kaam (aakhri kaam ke 12s baad tak).
_GLOW = {"doer": False, "desk": False, "until": 0.0, "proc": None}
_GLOW_LOCK = threading.Lock()


def _glow_update():
    want = _GLOW["doer"] or _GLOW["desk"] or time.time() < _GLOW["until"]
    with _GLOW_LOCK:
        try:
            alive = _GLOW["proc"] is not None and _GLOW["proc"].poll() is None
            if want:
                if not GLOW_FLAG.exists():
                    GLOW_FLAG.write_text("on", encoding="utf-8")
                if not alive:
                    import subprocess
                    _GLOW["proc"] = subprocess.Popen(_child_cmd("glow", str(GLOW_FLAG)), cwd=str(BASE),
                                                     creationflags=0x08000000)
            elif GLOW_FLAG.exists():
                GLOW_FLAG.unlink(missing_ok=True)
        except Exception as e:
            print("GLOW:", e)


def _glow_pulse(secs=12):
    _GLOW["until"] = max(_GLOW["until"], time.time() + secs)
    _glow_update()


def _glow_ticker():
    while True:
        time.sleep(1.0)
        try:
            _glow_update()
        except Exception:
            pass


threading.Thread(target=_glow_ticker, daemon=True, name="glow-ticker").start()


def _keep_awake(on):
    """Lamba kaam chalte waqt laptop na soye (sirf is process ki darkhwast - Windows setting nahi badalti)."""
    try:
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(
            ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0))
    except Exception:
        pass


def _doer_run_glow(goal):
    _GLOW["doer"] = True
    _glow_update()
    _keep_awake(True)
    try:
        _doer_run(goal)
        while DOER_QUEUE and not getattr(DOER_STATE.get("doer"), "stop", False):
            nxt = DOER_QUEUE.pop(0)
            try:
                ui("sys", "\u25B6 Line ka agla kaam shuru: " + nxt[:80])
            except Exception:
                pass
            _doer_run(nxt)
    finally:
        _keep_awake(False)
        _GLOW["doer"] = False
        _GLOW["until"] = time.time() + 2
        _glow_update()


def _doer_ctx(goal):
    """Kaam se pehle: yaad + app ki samajh + aaj ki tareekh."""
    out = [f"Aaj: {datetime.now().strftime('%A %d %B %Y, %I:%M %p')}"]
    try:
        _home = Path.home()
        out.append(f"User ke folders (asal raaste): Desktop={_home / 'Desktop'}, "
                   f"Documents={_home / 'Documents'}, Downloads={_home / 'Downloads'}")
    except Exception:
        pass
    # 2026-12-09 (roadmap 3+4): pichhli kamyab recipe + app ka pakka tareeqa
    try:
        _rc = _load_sibling("margus_recipes")
        r = _rc.find(BASE, goal) if _rc else ""
        if r:
            out.append(r)
    except Exception:
        pass
    try:
        _sk = _load_sibling("margus_skills")
        for _nm, _txt in (_sk.for_goal(BASE, goal) if _sk else []):
            out.append(f"USER KI SKILL '{_nm}' (in qaidon par chalo):\n" + _txt[:3500])
    except Exception:
        pass
    try:
        _ls = _load_sibling("margus_learn").lessons_text(BASE, k=8)
        if _ls:
            out.append(_ls)
    except Exception:
        pass
    try:
        _pb = _load_sibling("margus_playbook")
        tips = _pb.for_goal(goal) if _pb else []
        if tips:
            out.append("APP KA PAKKA TAREEQA:\n" + "\n".join("- " + t for t in tips))
    except Exception:
        pass
    try:
        mem = _mind().deep_recall(BASE, goal, k=4)
        if mem:
            out.append("YAAD:\n" + "\n".join(mem))
    except Exception:
        pass
    try:
        mm, c = _mind()._db()
        with mm._lock:
            apps = [r[0] for r in c.execute("SELECT app FROM app_maps")]
        low = goal.lower()
        for a in apps:
            if a and (a in low or a.split()[0] in low):
                k = _mind().app_know(BASE, a, goal)
                if k:
                    out.append("APP KI SAMAJH:\n" + k[:1500])
    except Exception:
        pass
    return "\n".join(out)


def _doer_run(goal):
    key = _mkey()
    dm = _load_sibling("margus_doer")
    def _dispatch(n, a):
        if n == "muse_ask" and MUSE_OFF:
            return "[[FAIL: muse]] " + _MUSE_OFF_MSG
        if n == "muse_ask":                     # doer ko jawab abhi chahiye - seedha
            r = _muse().ask(str(a.get("text") or ""), who="doer")
            if r.get("ok"):
                threading.Thread(target=_muse().learn, args=(BASE, _mind(), a.get("text", ""), r["answer"]),
                                 daemon=True).start()
                return ("[[VERIFIED]] MUSE: " + r["answer"][:6000]
                        + (f" | images saved: {r['images']}" if r.get("images") else ""))
            return "[[FAIL: muse]] " + str(r.get("error"))
        _GOAL_AUTH.on = n in ("move_file", "rename_file")
        # User ne goal me khud 'bhej/send' kaha ho to bhejne wale qadam bhi us ki ijazat se
        _GOAL_AUTH.send = _GOAL_SEND[0] and n in ("whatsapp_message", "whatsapp_file",
                                                   "confirm_whatsapp_send", "send_to_app",
                                                   "use_element", "send_email")
        if _GOAL_AUTH.send and n in ("send_to_app", "use_element", "send_email"):
            a = dict(a)
            a["confirm"] = True
        try:
            return _live_tool_exec(n, a)
        finally:
            _GOAL_AUTH.on = False
            _GOAL_AUTH.send = False

    try:
        brain = _load_sibling("margus_llm").get_brain(BASE, log=print)
    except Exception as e:
        print("BRAIN load:", e)
        brain = None
    try:
        planner = _load_sibling("margus_llm").get_planner(BASE, log=print)
    except Exception as e:
        print("PLANNER load:", e)
        planner = None
    d = dm.Doer(key, dispatch=_dispatch,
                shot=lambda: _take_screenshot("doer"), log=print, brain=brain, planner=planner)
    DOER_STATE.update(doer=d, goal=goal)
    _GOAL_SEND[0] = _says_send(goal)
    _doer_push("running", goal=goal, brain=getattr(brain, "label", "Gemini"))
    _diary_add("KAAM SHURU: " + goal[:150])
    try:
        ui("sys", "\u2699 Kaam shuru: " + goal[:100])
    except Exception:
        pass
    try:
        _agent_view(True)
    except Exception:
        pass

    def _step(n, name, res):
        try:
            ui("sys", f"\u2699 {n + 1}. {name} - {res[:60]}")
        except Exception:
            pass
        _doer_push("running", goal=goal, n=n + 1, tool=name, res=res[:90])

    try:
        r = d.run(goal, ctx=_doer_ctx(goal), on_step=_step)
    except Exception as e:
        r = {"status": "error", "summary": f"Ghalti: {e}", "steps": d.steps}
    st, summ = r.get("status"), r.get("summary", "")
    _doer_push(st or "error", goal=goal, summary=summ[:300], verified=bool(r.get("verified")))
    _diary_add(f"KAAM {st}: {goal[:80]} -> {summ[:200]}")
    if st == "done" and r.get("verified"):
        try:
            _rc = _load_sibling("margus_recipes")
            if _rc and _rc.save(BASE, goal, r.get("steps") or d.steps):
                _diary_add("RECIPE yaad ki: " + goal[:80])
        except Exception as _re:
            print("RECIPE save:", _re)
    if st == "done" and r.get("verified") and r.get("how_to"):
        try:
            _mind().learn(r.get("app") or "general", goal[:150], r["how_to"], source="doer")
        except Exception:
            pass
    if st == "done":
        note = (f"Kaam mukammal ({'tasdeeq shuda' if r.get('verified') else 'tasdeeq NAHI hui - User ko saaf batao'}): "
                f"{summ} - User ko mukhtasar sunao.")
    elif st == "needs_user":
        note = (f"Kaam '{goal[:60]}' is jagah ruka hai aur User se poochhna hai: {summ} - User se poochho. "
                "Agar wo haan kahe aur aakhri qadam bhejna/post/publish ho to wo qadam KHUD us tool se "
                "confirm ke sath chalao; agar wo naya kaam ya maloomat de to do_task me poora goal dobara do.")
    else:
        note = f"Kaam '{goal[:60]}' poora nahi hua ({st}): {summ} - User ko sach batao."
    _queue_inject(note)
    try:
        ui("sys", "\u2699 " + note[:140])
    except Exception:
        pass


_HSYNC_LOCK = threading.Lock()


def _hermes_sync(force_profile=False):
    """MARGUS<->HERMES 2026-12-06: Hermes ko User ka profile, Hermes ki yaadein/chats/skills
    Margus ke dimagh me. Ek waqt me ek hi sync."""
    if not _HSYNC_LOCK.acquire(blocking=False):
        return ""
    try:
        r = _load_sibling("margus_hermes").sync(BASE, _mind(), force_profile=force_profile)
        if r and not re.search(r"profile: Hermes ka profile pehle se taaza hai\. \| yaadein: 0 \| chats: 0 \| skills: 0", r):
            _diary_add("HERMES SYNC: " + r[:200])
        return r
    except Exception as e:
        print("HERMES SYNC:", e)
        return ""
    finally:
        _HSYNC_LOCK.release()


def _mind_loop():
    """DIMAGH: app ki samajh (seed), yaadon ke vectors, rozana apni parakh."""
    time.sleep(200)
    try:
        _mind().seed(BASE)
    except Exception as e:
        print("MIND seed:", e)
    while True:
        _hermes_sync()                      # pehle Hermes ki nayi yaadein, phir un ke vectors
        try:
            n = _mind().sync(BASE)
            if n:
                _diary_add(f"DIMAGH: {n} yaadon ke vectors bane")
        except Exception as e:
            print("MIND sync:", e)
        try:
            stamp = datetime.now().strftime("%Y-%m-%d")
            if datetime.now().hour >= 20 and not (BASE / "shared" / f"self-review-{stamp}.md").exists():
                r = _mind().self_review(BASE)
                _diary_add(f"APNI PARAKH: {r['summary']} ({r['count']} masle)")
        except Exception as e:
            print("MIND review:", e)
        time.sleep(1200)


def _learn_tick(key):
    """2026-12-09 raat ka seekhna (Muse 'dreaming' + 'skill review'): 02:00 ke baad din me ek dafa."""
    if datetime.now().hour < 2:
        return
    mark = BASE / "shared" / f"learn-{datetime.now().strftime('%Y-%m-%d')}.done"
    if mark.exists():
        return
    try:
        lm = _load_sibling("margus_learn")
        rf = _load_sibling("margus_reflect")
        for r in lm.nightly(BASE, key, BASE / "skills", rf.day_turns, _mind().llm_json):
            _diary_add("SEEKHA: " + r)
    except Exception as e:
        print("LEARN:", e)
    try:
        mm, c = _mind()._db()
        with mm._lock:
            n = _load_sibling("margus_people").people(c, BASE)
        _diary_add(f"LOG: {len(n)} logon ki files taaza")
    except Exception as e:
        print("PEOPLE:", e)
    mark.write_text("done", encoding="utf-8")


def _schedule_loop():
    """2026-12-09 schedules/triggers: har 30s. Laptop soya/band tha to jaagte hi chhoota kaam (catch-up)."""
    time.sleep(60)
    while True:
        try:
            sm = _load_sibling("margus_schedule")
            for job, why in sm.due(BASE):
                what = job["what"]
                if job.get("new_files"):
                    fl = job["folder"].rstrip("\\") + "\\"
                    what += " | Nayi files: " + ", ".join(fl + n for n in job["new_files"][:10])
                _diary_add(f"SCHEDULE [{job['id']}] ({why}): {what[:120]}")
                if job.get("remind_only"):
                    _live_inject(f"Schedule ki yaad-dihani ({why}), User ko bolo: {what[:300]}")
                    ui_card("Yaad-dihani", what[:300])
                    _notify_send("reminder", what[:120])
                    continue
                _live_inject(f"User ka schedule kiya kaam shuru ho raha hai ({why}): {what[:200]}. "
                             "User ko mukhtasar bata do; natija note me aayega.")
                ui_card("Schedule ka kaam", what[:300])
                try:
                    r = _live_tool_exec("do_task", {"goal": what[:1500]})
                except Exception as e:
                    r = f"[[FAIL]] {e}"
                _diary_add(f"SCHEDULE [{job['id']}] chala: {str(r)[:140]}")
        except Exception as e:
            print("SCHEDULE:", e)
        time.sleep(30)


def _reflect_loop():
    """BATCH 2: raat ka khulasa - jo din reh gaye un ka (catch-up), har 30 min."""
    time.sleep(180)
    while True:
        try:
            k = _mkey()
            if k:
                for r in _load_sibling("margus_reflect").catch_up(k, base=BASE):
                    _diary_add("YAAD: " + r)
                _learn_tick(k)
            try:                           # 2026-12-10 yaad ka rozana backup (7 din / 4 hafte / 3 mahine)
                _bk = _load_sibling("margus_yaad").backup(_mind()._mm().DB_PATH, BASE)
                if _bk and _bk.endswith(f"daily-{datetime.now().date().isoformat()}.db") and not getattr(_reflect_loop, "_bk_said", ""):
                    _reflect_loop._bk_said = _bk
                    _diary_add("YAAD BACKUP: " + Path(_bk).name)
            except Exception as _be:
                print("YAAD backup:", _be)
        except Exception as e:
            print("REFLECT:", e)
        time.sleep(1800)


def _files_index_loop():
    """BATCH 2: User ki files ka index - pehli dafa 2.5 min baad, phir har 3 ghante."""
    time.sleep(150)
    while True:
        try:
            a, t, s = _load_sibling("margus_files").index(BASE)
            if a:
                _diary_add(f"FILES INDEX: {a} nayi/badli, kul {t} ({s}s)")
        except Exception as e:
            print("FILES INDEX:", e)
        time.sleep(3 * 3600)


_ui_threads()
threading.Thread(target=_reflect_loop, daemon=True).start()
threading.Thread(target=_schedule_loop, daemon=True).start()


def _whats_new_loop():
    """2026-12-10: update ke baad pehli dafa - Anadia khud batati hai is update me kya naya (09:00-21:30)."""
    time.sleep(75)
    try:
        ob = _load_sibling("margus_onboard")
        lines = ob.whats_new(BASE)
    except Exception as e:
        print("WHATS NEW:", e)
        return
    if not lines:
        return
    ui_card("Is update me kya naya", "\n".join("- " + x for x in lines))
    while True:
        try:
            _ok_now = _load_sibling("margus_prefs").may_speak_first(BASE)
        except Exception:
            _h = datetime.now().hour * 60 + datetime.now().minute
            _ok_now = 9 * 60 <= _h <= 21 * 60 + 30
        if _ok_now:
            _live_inject("Margus ka naya update laga hai. User ko apne andaaz me, khushi se, MUKHTASAR (2-3 sab se "
                         "ahem baatein) batao ke is update me tumne kya naya seekha, phir poochho 'aur sunaun?'. "
                         "Fehrist: " + " | ".join(lines))
            _diary_add("WHATS NEW: Anadia ne update ki baatein sunayin")
            return
        time.sleep(300)


threading.Thread(target=_whats_new_loop, daemon=True).start()


def _seal_keys_once():
    """2026-12-10: gemini key Windows taale (DPAPI) me band - ek dafa, chup-chaap."""
    try:
        mk = _load_sibling("margus_keys")
        if not (BASE / "gemini-key.dpapi").exists() and (BASE / "gemini-key.txt").exists():
            print("CHABI-GHAR: key taale me band:", mk.seal(BASE, "gemini"))
    except Exception as e:
        print("CHABI-GHAR:", e)


threading.Thread(target=_seal_keys_once, daemon=True).start()
threading.Thread(target=_mind_loop, daemon=True).start()
threading.Thread(target=_files_index_loop, daemon=True).start()
threading.Thread(target=_proactive_loop, daemon=True).start()


def _mic_hotkey_loop():
    """2026-12-10 MARGUS SETTINGS: Ctrl+Alt+M = mic (aur awaaz) on/off. Sirf jab Settings me on ho tab
    Windows me darj - band ho to doosri apps ka shortcut nahi chheenta."""
    import ctypes
    from ctypes import wintypes
    u32 = ctypes.windll.user32
    HK_ID, MOD = 0x4D47, 0x0001 | 0x0002 | 0x4000      # ALT | CTRL | NOREPEAT
    msg = wintypes.MSG()
    on, last_sync = False, 0.0
    while True:
        try:
            now = time.time()
            if now - last_sync > 3:
                last_sync = now
                want = bool(_load_sibling("margus_prefs").get(BASE).get("mic_hotkey"))
                if want and not on:
                    on = bool(u32.RegisterHotKey(None, HK_ID, MOD, ord("M")))
                    if not on and not getattr(_mic_hotkey_loop, "_told", False):
                        _mic_hotkey_loop._told = True
                        print("MIC SHORTCUT: Ctrl+Alt+M kisi aur app ke paas hai")
                elif not want and on:
                    u32.UnregisterHotKey(None, HK_ID)
                    on = False
            while u32.PeekMessageW(ctypes.byref(msg), None, 0x0312, 0x0312, 1):   # WM_HOTKEY
                if msg.wParam == HK_ID:
                    muted = not LIVE_MUTE_FILE.exists()
                    if muted:
                        LIVE_MUTE_FILE.write_text("mute", encoding="utf-8")
                    else:
                        LIVE_MUTE_FILE.unlink(missing_ok=True)
                    ui("sys", "(Ctrl+Alt+M: mic " + ("band" if muted else "wapas on") + ")")
                    ui_push({"type": "mute_state", "muted": muted})
        except Exception as _he:
            print("MIC SHORTCUT:", _he)
            time.sleep(5)
        time.sleep(0.08)


threading.Thread(target=_mic_hotkey_loop, daemon=True).start()
threading.Thread(target=_live_tool_server, daemon=True).start()
threading.Thread(target=_muse_outbox_loop, daemon=True).start()
threading.Thread(target=_briefing_boot, daemon=True).start()
threading.Thread(target=_reminder_loop, daemon=True).start()
threading.Thread(target=_weather_loop, daemon=True).start()
# 2026-12-13 Margus 3.0: Headlines Home se hat chuki - har ghante ka khabron wala loop band (news tool khud laata hai).
# threading.Thread(target=_news_loop, daemon=True).start()
threading.Thread(target=_live_boot, daemon=True).start()
threading.Thread(target=_live_chat_tailer, daemon=True).start()
def _open_orb():
    # APNI APP WINDOW (User ka hukm 2026-11-01): interface
    # sirf Margus ki apni software window (ui_host) me
    # khulega - browser (Brave/Chrome) wala rasta hamesha
    # ke liye khatam. ek app, usi ka
    # interface, koi browser nahi.
    global _UI_PROC
    try:
        _UI_PROC = subprocess.Popen(_child_cmd("ui"),
                                    cwd=str(BASE))
        _UI_LAST_LAUNCH[0] = time.time()
        print("UI: apni app window kholi (ui_host)")
    except Exception:
        pass


_UI_PROC = None
_UI_RAM_HI = [0]
_UI_HUNG_COUNT = [0]
_UI_LAST_LAUNCH = [0.0]


def _marvo_hwnd():
    """Margus window ka handle (title se) - supervisor
    ke liye."""
    try:
        from ctypes import wintypes
        found = []
        WNDENUMPROC = ctypes.WINFUNCTYPE(
            wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def _cb(hwnd, lparam):
            try:
                n = ctypes.windll.user32.GetWindowTextLengthW(
                    hwnd)
                if n:
                    buf = ctypes.create_unicode_buffer(n + 1)
                    ctypes.windll.user32.GetWindowTextW(
                        hwnd, buf, n + 1)
                    if buf.value.strip() in ("MARGUS", "MARGUS"):
                        found.append(hwnd)
                        return False
            except Exception:
                pass
            return True

        ctypes.windll.user32.EnumWindows(WNDENUMPROC(_cb), 0)
        return found[0] if found else None
    except Exception:
        return None


_UI_RELAUNCHES = [0]


def _full_shutdown():
    """User ne software band kiya hai - poora Margus saaf
    band karo: pehle Live ko stop file, phir main process
    band. (Band = band - User ka hukm, Build 2.15.)"""
    try:
        LIVE_STOP_FILE.write_text("stop", encoding="utf-8")
    except Exception:
        pass
    _hermes_gateway_stop()
    try:
        (BASE / "shared" / "session-alive.flag").unlink(
            missing_ok=True)
    except Exception:
        pass
    # Marhala 2 (2026-11-07): band hona FORI ho - Live aur UI ke
    # child processes pehle band karo, warna wo latke rehte thay
    # aur Margus band nahi ho raha lagta tha.
    try:
        _lp = LIVE.get("proc")
        if _lp is not None:
            _lp.terminate()
    except Exception:
        pass
    try:
        _up = globals().get("_UI_PROC")
        if _up is not None:
            _up.terminate()
    except Exception:
        pass
    time.sleep(0.4)
    os._exit(0)


def _proc_tree_rss(pid):
    """Process + us ke bachon ki kul RAM (KB). psutil na
    ho to 0 - watchdog khamosh rehta hai."""
    try:
        if psutil is None:
            return 0
        p = psutil.Process(pid)
        tot = p.memory_info().rss
        for ch in p.children(recursive=True):
            try:
                tot += ch.memory_info().rss
            except Exception:
                pass
        return tot // 1024
    except Exception:
        return 0


def _ui_supervisor():
    """UI SUPERVISOR (Build 2.15 me naya qayda - User ka
    hukm 2026-10-28 ~15:06):
    - User KHUD band kare (user-quit nishan mile) to
      supervisor dobara NAHI kholta; poora software
      band ho jata hai. Band = band.
    - Window khud mar jaye (crash) to dobara kholo -
      hadd: poori run me 5 dafa se zyada nahi.
    - Hang par kill sirf tab jab window lagatar 15
      checks (~30s) tak jawab na de. Purana 3-check
      wala tareeqa achhi window ko bhi maar deta tha -
      gola khud ba khud top-center wapas chala jata
      tha (User ne kisi web app ke kaam ke doran dekha)."""
    time.sleep(20)
    _tick = 0
    while True:
        _tick += 1
        try:
            if USER_QUIT_FILE.exists():
                print("UI supervisor: user ne band kiya "
                      "hai - poora Margus band ho raha hai")
                _full_shutdown()
            proc = _UI_PROC
            if proc is None and \
                    not USER_QUIT_FILE.exists() and \
                    time.time() - _UI_LAST_LAUNCH[0] > 60 and \
                    _UI_RELAUNCHES[0] < 5:
                _UI_RELAUNCHES[0] += 1
                _UI_LAST_LAUNCH[0] = time.time()
                print("UI supervisor: window proc nahi - "
                      "khol raha hun")
                _open_orb()
                proc = _UI_PROC
            if proc is not None:
                # 2026-12-23 HALKA: poore process tree ki RAM ginna mehnga hai - 10 s me ek dafa
                _rss = _proc_tree_rss(proc.pid) if _tick % 5 == 0 else 0
                # 2026-12-06: live browser tab ki RAM upar-neeche hoti hai (GC) -
                # sirf lagataar ~30s tak 2.2GB se upar ho tab dobara kholo
                if _tick % 5 == 0:
                    _UI_RAM_HI[0] = _UI_RAM_HI[0] + 1 if _rss > 2200 * 1024 else 0
                if _UI_RAM_HI[0] >= 3 and \
                        time.time() - _UI_LAST_LAUNCH[0] > 75 \
                        and _UI_RELAUNCHES[0] < 5:
                    _UI_RAM_HI[0] = 0
                    _UI_RELAUNCHES[0] += 1
                    _UI_LAST_LAUNCH[0] = time.time()
                    print("UI supervisor: window RAM "
                          + str(_rss // 1024) + "MB - "
                          "dobara khol raha hun")
                    try:
                        proc.kill()
                    except Exception:
                        pass
                    time.sleep(2)
                    _open_orb()
                    continue
                if proc.poll() is not None:
                    if (time.time() - _UI_LAST_LAUNCH[0] > 60
                            and _UI_RELAUNCHES[0] < 5):
                        _UI_RELAUNCHES[0] += 1
                        _UI_LAST_LAUNCH[0] = time.time()
                        print("UI supervisor: window band "
                              "mili - dobara khol raha hun")
                        _open_orb()
                else:
                    hwnd = _marvo_hwnd()
                    hung = False
                    if hwnd:
                        try:
                            hung = bool(
                                ctypes.windll.user32
                                .IsHungAppWindow(hwnd))
                        except Exception:
                            hung = False
                    if hung and \
                            time.time() - _UI_LAST_LAUNCH[0] > 75:
                        _UI_HUNG_COUNT[0] += 1
                    else:
                        _UI_HUNG_COUNT[0] = 0
                    if _UI_HUNG_COUNT[0] >= 15 and \
                            time.time() - _UI_LAST_LAUNCH[0] > 75 \
                            and _UI_RELAUNCHES[0] < 5:
                        _UI_HUNG_COUNT[0] = 0
                        _UI_RELAUNCHES[0] += 1
                        _UI_LAST_LAUNCH[0] = time.time()
                        print("UI supervisor: window latki "
                              "hui hai - band karke dobara "
                              "khol raha hun")
                        try:
                            proc.kill()
                        except Exception:
                            pass
                        time.sleep(2)
                        _open_orb()
            _lp2 = LIVE.get("proc")
            if _tick % 5 == 0 and _lp2 is not None and _lp2.poll() is None:
                _lrss = _proc_tree_rss(_lp2.pid)
                if _lrss > 1500 * 1024:
                    print("UI supervisor: Live RAM "
                          + str(_lrss // 1024) + "MB - Live "
                          "dobara shuru kar raha hun")
                    try:
                        _lp2.terminate()
                    except Exception:
                        pass
                    LIVE["active"] = False
                    LIVE["proc"] = None
                    start_live()
        except Exception:
            pass
        time.sleep(2)


# ============ TALKER WATCHDOG (SELF-HEAL, 2026-11-12) ============
# 2026-11-12 21:35 ka sabak: talker KHAMOSH mar gaya tha -
# live-mode-log aur talker-live dono jam gaye, host process
# bahar se "Responding" dikhta raha, aur owner bulata raha,
# kuch sunai na diya. UI supervisor sirf process/RAM dekhta
# hai - andar mare hue talker ko wo pakar hi nahi sakta.
# Talker ab har 5s me talker-hb.json taaza karta hai (khamosh
# kamre me bhi). Ye nigrani sirf usi beat ko parhti hai:
# beat 30s se purani (6 beats gum) = khamosh maut.
# Ilaaj ki seedhi:
#   Rung 1 (naram): --live proc band - app ka apna
#     _live_launch loop use khud dobara uthata hai.
#   Rung 2 (sakht): beat phir bhi na aye to poora saaf
#     relaunch - detached helper se (yehi ilaaj 21:40 ko
#     haath se kiya gaya tha), kyunke is me ye process
#     khud bhi band hota hai.
# Hadd: 1 ghante me zyada se zyada 3 revival - us ke baad
# guard ruk jata hai, nishan chorh deta hai, aur khud
# dobara nahi uthata (revival ka chakkar na bane).
# Beat taaza ho to watchdog KABHI haath nahi lagata;
# user-quit / Live band / saaf-band (alive=False) par
# hamesha khamosh rehta hai.
WD_HB_FILE = BASE / "shared" / "talker-hb.json"
WD_STATE_FILE = BASE / "shared" / "watchdog-state.json"
WD_LOG_FILE = BASE / "shared" / "live-mode-log.txt"
WD_STALE_SEC = 30.0
WD_MAX_REVIVES = 3
WD_WINDOW_SEC = 3600.0


def _wd_log(msg):
    line = ("TALKER WATCHDOG [" +
            time.strftime("%Y-%m-%d %H:%M:%S") + "]: " +
            msg)
    try:
        print(line)
    except Exception:
        pass
    try:
        with open(WD_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def _wd_state_load():
    try:
        d = json.loads(WD_STATE_FILE.read_text(
            encoding="utf-8"))
        if isinstance(d, dict):
            return d
    except Exception:
        pass
    return {"revivals": [], "tripped_at": None}


def _wd_state_save(d):
    try:
        tmp = WD_STATE_FILE.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(d), encoding="utf-8")
        tmp.replace(WD_STATE_FILE)
    except Exception:
        pass


def _wd_hb_age():
    """(age_sec, alive) lautata hai. File na mile ya
    parhi na jaye to (None, None) - watchdog khamosh."""
    try:
        d = json.loads(WD_HB_FILE.read_text(
            encoding="utf-8"))
        ts = float(d.get("ts") or 0)
        alive = d.get("alive")
        if ts <= 0:
            ts = WD_HB_FILE.stat().st_mtime
        return time.time() - ts, alive
    except Exception:
        return None, None


def _wd_full_relaunch():
    """Poora saaf relaunch - detached PowerShell helper
    se, kyunke is amal me ye process khud band hota hai.
    Helper: saare Margus proc band, Margus ke yatim
    WebView2 saaf, phir Margus.exe dobara."""
    try:
        exe = str(Path(sys.executable).resolve())
    except Exception:
        exe = str(BASE / "Margus.exe")
    logp = str(WD_LOG_FILE)
    ps = (
        "Start-Sleep -Seconds 3; "
        "try { Add-Content -Path '" + logp + "' -Value '"
        "TALKER WATCHDOG: full relaunch helper chala' "
        "-Encoding UTF8 } catch {}; "
        "Get-Process Margus -ErrorAction SilentlyContinue"
        " | Stop-Process -Force; "
        "Start-Sleep -Seconds 2; "
        "Get-CimInstance Win32_Process -Filter "
        "\"Name='msedgewebview2.exe'\" | Where-Object { "
        "$_.CommandLine -match 'Margus' } | ForEach-Object "
        "{ Stop-Process -Id $_.ProcessId -Force "
        "-ErrorAction SilentlyContinue }; "
        "Start-Sleep -Seconds 1; "
        "Start-Process '" + exe + "' -WorkingDirectory '" +
        str(BASE) + "'"
    )
    try:
        subprocess.Popen(
            ["powershell", "-NoProfile", "-WindowStyle",
             "Hidden", "-Command", ps],
            cwd=str(BASE))
        _wd_log("full relaunch ka hukum de diya (detached "
                "helper) - ye process ab band hoga")
    except Exception as e:
        _wd_log("full relaunch helper bhi fail: " + str(e))


def _talker_watchdog():
    time.sleep(45)
    _wd_log("nigrani shuru (heartbeat hadd " +
            str(int(WD_STALE_SEC)) + "s, revival hadd " +
            str(WD_MAX_REVIVES) + "/ghanta)")
    while True:
        try:
            if USER_QUIT_FILE.exists() or \
                    not LIVE.get("active"):
                time.sleep(10)
                continue
            age, alive = _wd_hb_age()
            if age is None or alive is False:
                time.sleep(10)
                continue
            if age <= WD_STALE_SEC:
                time.sleep(10)
                continue
            # --- Khamosh maut pakri gayi ---
            st = _wd_state_load()
            now = time.time()
            revs = [t for t in st.get("revivals", [])
                    if now - float(t) < WD_WINDOW_SEC]
            st["revivals"] = revs
            if len(revs) >= WD_MAX_REVIVES:
                if not st.get("tripped_at"):
                    st["tripped_at"] = now
                    _wd_state_save(st)
                    _wd_log(
                        "GUARD: 1 ghante me " +
                        str(WD_MAX_REVIVES) +
                        " revival ho chuke - ab khud nahi "
                        "uthaun ga. Haath se dekho. "
                        "(watchdog-state.json me nishan)")
                time.sleep(30)
                continue
            _wd_log(
                "talker ki heartbeat band hai (aakhri beat " +
                str(int(age)) + "s pehle) - khamosh maut. "
                "Zinda kar raha hun (revival " +
                str(len(revs) + 1) + "/" +
                str(WD_MAX_REVIVES) + ")")
            revs.append(now)
            st["revivals"] = revs
            st["tripped_at"] = None
            _wd_state_save(st)
            # Rung 1 (naram): --live proc band karo - app
            # ka apna _live_launch loop use dobara
            # uthayega (Live active hi rehta hai).
            _lp = LIVE.get("proc")
            if _lp is not None:
                try:
                    _lp.terminate()
                    _wd_log("--live proc band kiya; app ka "
                            "loop dobara uthayega")
                except Exception as e:
                    _wd_log("--live terminate fail: " +
                            str(e))
            else:
                _wd_log("--live proc handle nahi mila - "
                        "beat ka intezar, warna full "
                        "relaunch")
            # Beat wapas aya? (zyada se zyada ~75s)
            revived = False
            for _ in range(15):
                time.sleep(5)
                a2, al2 = _wd_hb_age()
                if a2 is not None and al2 is not False \
                        and a2 <= 15:
                    revived = True
                    break
            if revived:
                _wd_log("talker ZINDA ho gaya (naram "
                        "revival kamyab)")
            else:
                # Rung 2 (sakht): poora saaf relaunch
                _wd_log("naram revival se beat nahi aya - "
                        "poora saaf relaunch kar raha hun")
                _wd_full_relaunch()
                return
        except Exception:
            pass
        time.sleep(10)


# BUILD 2.15 STARTUP SAFAAI (User ka hukm 2026-10-28):
# - Pichhli run ka user-quit nishan saaf: nayi shuruaat
#   matlab user ne ON kiya hai.
# - Pichhla live-stop nishan saaf, warna Live foran
#   band ho jayega.
# - Camera DEFAULT BAND: off wali file pehle se bana
#   do - Margus khulte hi camera NAHI lega; sirf hukm
#   (camera on / photo) par khulega.
try:
    USER_QUIT_FILE.unlink(missing_ok=True)
except Exception:
    pass
try:
    LIVE_STOP_FILE.unlink(missing_ok=True)
except Exception:
    pass
try:
    # Fix Wave 2: purani arm/session kabhi na mile.
    (BASE / "shared" / "live-tools" / "armed.json").unlink(
        missing_ok=True)
    (BASE / "shared" / "live-tools" / "live-session.json"
     ).unlink(missing_ok=True)
except Exception:
    pass
try:
    CAM_OFF_FILE.write_text("off", encoding="utf-8")
except Exception:
    pass
# CAMERA FIX 2026-11-29: UI hamesha gesture OFF se khulta hai, lekin
# pichhli dafa ki gesture-on.txt reh jati thi - camera loop use dekh kar
# chup chaap ankh band rakhta tha aur camera_control jhoota OK deta tha.
try:
    (BASE / "shared" / "gesture-on.txt").unlink(missing_ok=True)
    (BASE / "shared" / "screen-on.txt").unlink(missing_ok=True)
except Exception:
    pass

def _open_when_ready():
    """2026-12-23 TEZ SHURUAT: pehle window 8 s ke fixed taimer par khulti thi. Ab jaise hi page dene wala
    server (8772) tayyar ho - zyada se zyada 6 s intezar."""
    import socket as _so
    _boot_mark("code loaded")
    end = time.time() + 6
    while time.time() < end:
        try:
            with _so.create_connection(("127.0.0.1", 8772), timeout=0.3):
                break
        except OSError:
            time.sleep(0.15)
    _open_orb()
    _boot_mark("window opening")


threading.Thread(target=_open_when_ready, daemon=True, name="open-window").start()
# 2026-12-23 HALKA: Hermes ab boot par nahi chalta (~250 MB RAM aur CPU bacha) - pehle kaam par
# _hermes_gateway_ensure khud chala deta hai, aur 15 minute khali rehne par band.
threading.Thread(target=_hermes_idle_stopper, daemon=True).start()
threading.Thread(target=_laptop_watch, daemon=True).start()
threading.Thread(target=_ui_supervisor, daemon=True).start()
threading.Thread(target=_talker_watchdog, daemon=True).start()

add_message("System", "Interface tayyar hai. Sunna khud shuru ho raha hai - bolo ya likho.")
pump_ui()
# 2026-12-10 MARGUS SHURUAT: laptop ke sath khula ya "khulte hi chalu" = awaaz chalu; warna Start ka intezar
try:
    _SU = _load_sibling("margus_startup")
    _AUTO_VOICE = _SU.should_autostart_voice(BASE)
except Exception:
    _AUTO_VOICE = True
if _AUTO_VOICE:
    start_listening()
else:
    _diary_add("SHURUAT: Start button ka intezar (User ki pasand)")
app.mainloop()
