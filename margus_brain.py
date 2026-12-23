# -*- coding: utf-8 -*-
"""
margus_brain.py -- Jarvis ka LOCAL dimagh. Ek file, library ki tarah import hoti hai.
Sirf stdlib (+ optional rapidfuzz). Koi server/port nahi. onnxruntime/ctranslate2 nahi.
Ollama sirf HTTP (urllib) se: planner = qwen2.5:3b, embeddings = nomic-embed-text.

Pipeline:  cache -> Tier-0 (normaliser+lexicon+rules) -> Tier-1 (embeddings) -> Tier-2 (qwen planner) -> executor

Interface (assistant_app.py ke liye):
    import margus_brain as jb
    jb.configure(apps=[...], contacts={...}, folders={...}, browsers=[...], profiles=[...])
    jb.warmup()                                  # background thread, startup par ek dafa
    if jb.is_emergency_stop(text): ...           # plan() se PEHLE, har waqt
    steps = jb.plan(text, context)               # list[{"skill","args","risk"[, "missing"]}] ya None
    res = jb.execute(text, steps, run_skill, confirm=..., ask=..., stop_requested=...)
    jb.learn(text, final_plan)                   # correction milne par
    context = jb.context_from_plan(steps, text)  # agli baar plan(text2, context) ko do
"""
from __future__ import annotations

import copy
import difflib
import hashlib
import json
import math
import os
import re
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

try:  # rapidfuzz optional hai
    from rapidfuzz import fuzz as _rfz, process as _rfp
except Exception:  # pragma: no cover
    _rfz = _rfp = None

# ----------------------------------------------------------------------------
# CONFIG (R4: sab kuch config / environment se; laptop-locked kuch nahi)
# ----------------------------------------------------------------------------
CONFIG = {
    "ollama_url": os.environ.get("JARVIS_OLLAMA_URL", "http://localhost:11434"),
    "planner_model": os.environ.get("JARVIS_PLANNER_MODEL", "qwen2.5:3b"),
    "embed_model": os.environ.get("JARVIS_EMBED_MODEL", "nomic-embed-text"),
    "data_dir": os.environ.get("JARVIS_BRAIN_DIR", os.path.join(os.path.expanduser("~"), ".margus_brain")),
    "use_embeddings": True,       # Tier-1
    "use_llm": True,              # Tier-2
    "t1_threshold": 0.80,         # cosine; apni machine par selftest se tune karo
    "t1_margin": 0.03,            # top1 aur top2 skill ka farq
    "planner_timeout": 60,        # sec (pehli dafa model load hota hai)
    "embed_timeout": 20,
    "num_ctx": 2048,              # HAMESHA same rakho, warna Ollama model reload karta hai
    "num_predict": 160,
    "keep_alive": 0,
    "max_steps": 4,
    "top_k_skills": 6,
    "self_confirming": {"whatsapp_message"},   # jin skills ka apna confirm hai (double na poochein)
    "protected_apps": {"explorer", "file explorer", "task manager", "jarvis", "python", "assistant"},
    "debug": False,
}


def _log(*a):
    if CONFIG["debug"]:
        print("[brain]", *a)


# ----------------------------------------------------------------------------
# Chhote helpers
# ----------------------------------------------------------------------------
def _ratio(a, b):
    """do strings ki 0-100 similarity"""
    if _rfz:
        return _rfz.ratio(a, b)
    return 100.0 * difflib.SequenceMatcher(None, a, b).ratio()


def _best(key, choices, cutoff):
    """choices me se sab se qareebi -> (choice, score) ya None"""
    if not choices:
        return None
    if _rfp:
        r = _rfp.extractOne(key, choices, scorer=_rfz.ratio, score_cutoff=cutoff)
        return (r[0], r[1]) if r else None
    best = None
    for c in choices:
        if abs(len(c) - len(key)) > 3 or c[0] != key[0]:
            continue
        s = _ratio(key, c)
        if s >= cutoff and (best is None or s > best[1]):
            best = (c, s)
    return best


def _jload(path, default):
    """json file parho, na mile to default"""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _jsave(path, obj):
    """json file atomic likho"""
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception as e:
        _log("save fail", path, e)


# ----------------------------------------------------------------------------
# Script -> Roman (Devanagari / Nastaliq / Latin) aur phonetic key
# ----------------------------------------------------------------------------
_DEV_C = {'क': 'k', 'ख': 'kh', 'ग': 'g', 'घ': 'gh', 'ङ': 'n', 'च': 'ch', 'छ': 'chh', 'ज': 'j', 'झ': 'jh',
          'ञ': 'n', 'ट': 't', 'ठ': 'th', 'ड': 'd', 'ढ': 'dh', 'ण': 'n', 'त': 't', 'थ': 'th', 'द': 'd',
          'ध': 'dh', 'न': 'n', 'प': 'p', 'फ': 'ph', 'ब': 'b', 'भ': 'bh', 'म': 'm', 'य': 'y', 'र': 'r',
          'ल': 'l', 'व': 'v', 'श': 'sh', 'ष': 'sh', 'स': 's', 'ह': 'h', 'ळ': 'l'}
_DEV_NUK = {'क': 'q', 'ख': 'kh', 'ग': 'gh', 'ज': 'z', 'ड': 'r', 'ढ': 'rh', 'फ': 'f'}
_DEV_IV = {'अ': 'a', 'आ': 'aa', 'इ': 'i', 'ई': 'ee', 'उ': 'u', 'ऊ': 'oo', 'ऋ': 'ri', 'ए': 'e', 'ऐ': 'ai',
           'ऑ': 'o', 'ओ': 'o', 'औ': 'au', 'ऍ': 'e'}
_DEV_M = {'ा': 'aa', 'ि': 'i', 'ी': 'ee', 'ु': 'u', 'ू': 'oo', 'ृ': 'ri', 'े': 'e', 'ै': 'ai', 'ॉ': 'o',
          'ो': 'o', 'ौ': 'au', 'ॅ': 'e'}
_AR = {'ب': 'b', 'پ': 'p', 'ت': 't', 'ٹ': 't', 'ث': 's', 'ج': 'j', 'چ': 'ch', 'ح': 'h', 'خ': 'kh', 'د': 'd',
       'ڈ': 'd', 'ذ': 'z', 'ر': 'r', 'ڑ': 'r', 'ز': 'z', 'ژ': 'zh', 'س': 's', 'ش': 'sh', 'ص': 's', 'ض': 'z',
       'ط': 't', 'ظ': 'z', 'ع': 'a', 'غ': 'gh', 'ف': 'f', 'ق': 'q', 'ک': 'k', 'ك': 'k', 'گ': 'g', 'ل': 'l',
       'م': 'm', 'ن': 'n', 'ں': 'n', 'ہ': 'h', 'ھ': 'h', 'ه': 'h', 'ۃ': 'h', 'ء': '', 'ی': 'i', 'ي': 'i',
       'ې': 'e', 'ے': 'e', 'ئ': 'i', 'ؤ': 'o', 'أ': 'a', 'إ': 'a', 'آ': 'aa'}


def _dev_to_roman(s):
    """Devanagari -> Roman (har lafz ka aakhri inherent 'a' hazf)"""
    out, i, n = [], 0, len(s)
    while i < n:
        ch = s[i]
        if ch in _DEV_C:
            b = _DEV_C[ch]
            if i + 1 < n and s[i + 1] == '\u093c':
                b = _DEV_NUK.get(ch, b)
                i += 1
            nx = s[i + 1] if i + 1 < n else ''
            if nx in _DEV_M:
                out.append(b + _DEV_M[nx]); i += 2
            elif nx == '\u094d':
                out.append(b); i += 2
            elif nx == '':
                out.append(b); i += 1
            else:
                out.append(b + 'a'); i += 1
        elif ch in _DEV_IV:
            out.append(_DEV_IV[ch]); i += 1
        elif ch in 'ंँ':
            out.append('n'); i += 1
        elif ch == 'ः':
            out.append('h'); i += 1
        else:
            i += 1
    return ''.join(out)


def _ar_to_roman(s):
    """Urdu/Arabic script -> Roman (zer zabar nahi hote, isliye vowels adhoori)"""
    out, n = [], len(s)
    for i, ch in enumerate(s):
        o = ord(ch)
        if 0x064B <= o <= 0x0652 or o in (0x0670, 0x0640, 0x200C, 0x200D):
            continue
        if ch == 'ا':
            out.append('a' if i == 0 else 'aa')
        elif ch == 'و':
            out.append('v' if (i == 0 and i + 1 < n and s[i + 1] == 'ا') else 'o')
        elif ch in _AR:
            out.append(_AR[ch])
    return ''.join(out)


def _script(ch):
    o = ord(ch)
    if 0x0900 <= o <= 0x097F:
        return 'dev'
    if 0x0600 <= o <= 0x06FF or 0x0750 <= o <= 0x077F or 0xFB50 <= o <= 0xFDFF or 0xFE70 <= o <= 0xFEFF:
        return 'ar'
    return 'lat'


def _to_roman(chunk):
    """kisi bhi script ka lafz -> lowercase Roman"""
    if chunk.isascii():
        return chunk.lower()
    parts, run, cur = [], '', None
    for ch in chunk:
        sc = _script(ch)
        if sc != cur and run:
            parts.append((cur, run)); run = ''
        cur = sc
        run += ch
    if run:
        parts.append((cur, run))
    out = []
    for sc, r in parts:
        if sc == 'dev':
            out.append(_dev_to_roman(r))
        elif sc == 'ar':
            out.append(_ar_to_roman(r))
        else:
            r = unicodedata.normalize('NFKD', r)
            out.append(''.join(c for c in r if not unicodedata.combining(c)).lower())
    return ''.join(out)


def _digits(text):
    """Urdu/Hindi digits -> ASCII digits"""
    return ''.join(str(unicodedata.digit(c, c)) if (c.isdigit() and not c.isascii()) else c for c in text)


_PH = [('wh', 'v'), ('w', 'v'), ('ph', 'f'), ('kh', 'k'), ('gh', 'g'), ('th', 't'), ('dh', 'd'), ('bh', 'b'),
       ('jh', 'j'), ('sh', 'S'), ('chh', 'C'), ('ch', 'C'), ('ck', 'k'), ('q', 'k'), ('x', 'ks'), ('z', 'j'),
       ('c', 'k')]


def _phon(s):
    """Roman spelling ka canonical phonetic key (spelling ke farq mit jate hain)"""
    s = re.sub(r'[^a-z0-9]', '', s.lower())
    s = re.sub(r'c(?=[eiy])', 's', s)
    for a, b in _PH:
        s = s.replace(a, b)
    s = s.replace('e', 'i').replace('o', 'u')
    return re.sub(r'(.)\1+', r'\1', s)


def _skel(key):
    """phonetic key ka consonant dhancha (Urdu script ke liye)"""
    return re.sub(r'[aiuhvy]', '', key)


@dataclass
class Tok:
    raw: str      # jaisa suna gaya (message me yehi jata hai)
    roman: str    # Roman roop
    key: str      # phonetic key
    skel: str
    script: str   # lat / dev / ar


_STRIP = ".,;:!?\"'()[]{}<>«»“”‘’،۔؟।…-–—"
_SPLIT = re.compile(r'[\s,،;]+')
_URL_RE = re.compile(r'^(https?://)?([a-z0-9-]+\.)+(com|org|net|pk|io|co|in|edu|gov|app|tv|me|ai)(/\S*)?$', re.I)


def normalize(text):
    """text -> list[Tok]; teen scripts ka mix ek canonical Roman form me"""
    text = _digits(unicodedata.normalize('NFC', text or ''))
    toks = []
    for chunk in _SPLIT.split(text):
        raw = chunk.strip(_STRIP)
        if not raw:
            continue
        roman = _to_roman(raw)
        key = _phon(roman)
        if not key:
            continue
        sc = 'ar' if any(_script(c) == 'ar' for c in raw) else ('dev' if any(_script(c) == 'dev' for c in raw) else 'lat')
        toks.append(Tok(raw, roman, key, _skel(key), sc))
    return toks


# ----------------------------------------------------------------------------
# Lexicon (concept -> bolne ke mukhtalif roop). Corrections se barhta hai.
# ----------------------------------------------------------------------------
LEX_SEED = {
    "OPEN": "khol kholo kholna kholiye kholein kholdo open launch start chalao chalana chala chalu shuru dikhao dikha "
            "खोल खोलो खोलना खोलिए खोलें चलाओ दिखाओ کھول کھولو کھولنا کھولیں چلاؤ اوپن",
    "CLOSE": "band bandh close kill exit quit khatam bund बंद बन्द क्लोज़ بند کلوز",
    "LISTEN": "sun suno sunna listen listening सुनो सुनना سنو سننا",
    "STOP": "ruk ruko rukjao stop bas enough रुको रुक رکو رک اسٹاپ",
    "NEG": "mat मत مت",
    "SEND": "bhej bhejo bhejna bhejdo bhijwa send message msg mesej keh kaho भेज भेजो भेजना मैसेज कहो "
            "میسج بھیج بھیجو بھیجنا پیغام کہو",
    "TELL": "bolo bol batao bata tell ask pucho poocho pooch बोलो बताओ पूछो بولو بتاؤ پوچھو",
    "TYPE": "likho likh likhna type typ taip likhdo लिखो लिख लिखना टाइप لکھو لکھ لکھنا ٹائپ",
    "PRESS": "dabao daba press dabana दबाओ दबा प्रेस دباؤ دبا پریس",
    "SEARCH": "search serch dhundo dhoondo dhundh dhoond talash khojo khoj find सर्च ढूंढो ढूँढो खोजो तलाश "
              "سرچ ڈھونڈو تلاش کھوجو",
    "VOLUME": "volume vol awaz aavaz avaz awaaz sound आवाज़ आवाज वॉल्यूम آواز والیوم ساؤنڈ",
    "UP": "badha badhao barha barhao barhana badhana zyada ziyada tez increase up louder unchi बढ़ाओ बढ़ा ज़्यादा "
          "तेज़ بڑھاؤ بڑھا زیادہ تیز",
    "DOWN": "kam ghata ghatao down decrease lower halka dheema dheemi neeche कम घटाओ हल्का धीमा کم گھٹاؤ ہلکا",
    "MUTE": "mute khamosh silent म्यूट میوٹ",
    "UNMUTE": "unmute unmut अनम्यूट",
    "PLAY": "play bajao baja resume प्ले बजाओ پلے بجاؤ",
    "PAUSE": "pause paus thehro theher पॉज़ پاز",
    "NEXT": "next agla agle agli skip अगला نیکسٹ اگلا اگلے",
    "PREV": "previous prev pichla pichle पिछला پچھلا پچھلے",
    "MEDIA": "music gana gaana gaane song songs video track gane म्यूज़िक गाना میوزک گانا گانے",
    "TIME": "time waqt vaqt samay baje bajay kitnebaje taim टाइम समय वक़्त बजे ٹائم وقت بجے",
    "DATE": "date dait tareekh tarikh taarikh tareeq डेट तारीख़ तारीख ڈیٹ تاریخ",
    "BATTERY": "battery batri charge charging bijli बैटरी بیٹری چارج",
    "SCREENSHOT": "screenshot screenshots skreenshot screenshaat skrinshat snip स्क्रीनशॉट سکرین‌شاٹ سکرینشاٹ",
    "LOCK": "lock taala tala लॉक لاک تالا",
    "SLOW": "slow sust susti hang atak atka atakna lag lagging स्लो सुस्त سلو سست",
    "WHY": "kyun kyon kiun kyu kyunki why wajah क्यों क्यूँ क्यो کیوں وجہ",
    "PC": "pc computer laptop system kampyutar कंप्यूटर لیپ‌ٹاپ کمپیوٹر",
    "MUSE": "muse myooz मयूज़ म्यूज़ میوز موز",
    "THAT": "usko isko usse isse wahi wohi vohi us is wo woh voh उसको इसको वही اسکو",
    "AGAIN": "dobara dubara dobarah phirse firse wapas repeat again दोबारा वापस دوبارہ واپس",
    "THEN": "phir fir then tab uskebaad baadmein फिर پھر",
    "AND": "aur and और اور",
    "PROFILE": "profile profil प्रोफाइल پروفائل",
    "FOLDER": "folder directory fodar फ़ोल्डर फोल्डर فولڈر",
}

_CANON_WORD = {
    "OPEN": "kholo", "CLOSE": "band", "LISTEN": "sunna", "STOP": "stop", "NEG": "mat", "SEND": "bhejo",
    "TELL": "bolo", "TYPE": "likho", "PRESS": "dabao", "SEARCH": "search", "VOLUME": "awaz", "UP": "barhao",
    "DOWN": "kam", "MUTE": "mute", "UNMUTE": "unmute", "PLAY": "play", "PAUSE": "pause", "NEXT": "next",
    "PREV": "previous", "MEDIA": "gana", "TIME": "time", "DATE": "date", "BATTERY": "battery",
    "SCREENSHOT": "screenshot", "LOCK": "lock", "SLOW": "slow", "WHY": "kyun", "PC": "pc", "MUSE": "muse",
    "THAT": "usko", "AGAIN": "dobara", "THEN": "phir", "AND": "aur", "PROFILE": "profile", "FOLDER": "folder",
}

_ACTION_CONCEPTS = {"OPEN", "CLOSE", "PLAY", "PAUSE", "NEXT", "PREV", "LOCK", "SCREENSHOT", "TIME", "DATE",
                    "BATTERY", "VOLUME", "MUTE", "UNMUTE", "STOP", "SLOW"}

_NUMWORDS = {"paanch": 5, "panch": 5, "five": 5, "das": 10, "ten": 10, "pandrah": 15, "fifteen": 15, "bees": 20,
             "twenty": 20, "panchees": 25, "tees": 30, "thirty": 30, "paintees": 35, "chalis": 40, "chaalis": 40,
             "forty": 40, "paintalis": 45, "pachas": 50, "pachaas": 50, "fifty": 50, "half": 50, "aadha": 50,
             "sixty": 60, "sattar": 70, "seventy": 70, "pachattar": 75, "assi": 80, "eighty": 80, "nabbe": 90,
             "ninety": 90, "sau": 100, "hundred": 100, "दस": 10, "बीस": 20, "तीस": 30, "चालीस": 40, "पचास": 50,
             "साठ": 60, "सत्तर": 70, "अस्सी": 80, "नब्बे": 90, "सौ": 100, "دس": 10, "بیس": 20, "تیس": 30,
             "چالیس": 40, "پچاس": 50, "ساٹھ": 60, "ستر": 70, "اسی": 80, "نوے": 90, "سو": 100}
_NUMKEY = {_phon(_to_roman(k)): v for k, v in _NUMWORDS.items()}

_FILL = {_phon(_to_roman(w)) for w in (
    "do de dena karo kar kardo karna kijiye kijie karen karein please plz pls jarvis ji zara mujhe ab jaldi "
    "bhai yaar yar par pe per me mein se ko ka ki ke hai hain hi na to toh "
    "پر پہ ہے ہیں کر کرو کریں دو دیں کو کا کی کے سے میں تو "
    "है हैं पर पे में से को का की के कर करो दो दे").split()}
_KO = _phon("ko")

_KEYVARIANTS = {
    "ctrl": "ctrl control kantrol कंट्रोल کنٹرول", "alt": "alt ऑल्ट", "shift": "shift शिफ्ट شفٹ",
    "win": "win windows vindoz विंडोज़", "tab": "tab टैब", "enter": "enter एंटर", "esc": "esc escape",
    "space": "space स्पेस", "delete": "delete del", "backspace": "backspace",
}
_KEYMAP = {_phon(_to_roman(v)): k for k, vs in _KEYVARIANTS.items() for v in vs.split()}

SAFE_HOTKEYS = {"ctrl+c", "ctrl+v", "ctrl+x", "ctrl+z", "ctrl+y", "ctrl+a", "ctrl+s", "ctrl+f", "ctrl+t",
                "ctrl+n", "ctrl+tab", "alt+tab", "win+d", "win+tab", "esc", "tab", "space", "f5"}

_SENT = {"zzapp": "app", "zzbrowser": "browser", "zzprofile": "profile", "zzsite": "website",
         "zzfolder": "folder", "zzcontact": "contact", "zznumber": "number", "zztext": "text"}
_KIND_WORD = {"app": "app", "browser": "browser", "profile": "profile", "site": "website", "folder": "folder",
              "contact": "contact"}


class Lexicon:
    """concept -> lafzon ki phonetic dictionary"""

    def __init__(self, seed, learned):
        self.exact = {}
        self.fz = []
        for src in (seed, learned):
            for concept, variants in src.items():
                vs = variants.split() if isinstance(variants, str) else variants
                for v in vs:
                    self.add(concept, v)

    def add(self, concept, variant):
        k = _phon(_to_roman(_digits(variant)))
        if k and k not in self.exact:
            self.exact[k] = concept
            if len(k) >= 5:
                self.fz.append(k)

    def find(self, key, L=1):
        c = self.exact.get(key)
        if c:
            return c
        if L == 1 and len(key) >= 5:
            cut = 88
        elif L > 1 and len(key) >= 7:
            cut = 92
        else:
            return None
        b = _best(key, self.fz, cut)
        return self.exact[b[0]] if b else None


# ----------------------------------------------------------------------------
# Skill registry (asal functions assistant me hain; yahan sirf naam + schema)
# ----------------------------------------------------------------------------
@dataclass
class Skill:
    name: str
    desc: str
    concepts: tuple = ()
    slots: dict = field(default_factory=dict)      # slot -> kind (app/browser/profile/site/folder/contact/text/int/keys/enum:a|b)
    required: tuple = ()
    risk: str = "safe"                              # safe | confirm
    post: str = ""                                  # postcondition ka khayal (documentation)
    examples: tuple = ()                            # {app} {browser} {profile} {site} {folder} {contact} {number} {text}
    shot: tuple = ()                                # planner prompt ke liye (utterance, args)


_SKILL_LIST = [
    Skill("open_app", "installed program kholo", ("OPEN",), {"name": "app"}, ("name",), "safe",
          "us app ki process/window maujood ho",
          ("{app} kholo", "{app} open karo", "mujhe {app} chahiye", "{app} chalao", "{app} ko start karo",
           "{app} khol do jaldi", "open {app}", "launch {app} please", "{app} shuru karo"),
          ("chrome kholo", {"name": "chrome"})),
    Skill("close_app", "program band karo", ("CLOSE",), {"name": "app"}, ("name",), "safe",
          "us app ki process khatam ho",
          ("{app} band karo", "{app} close kar do", "close {app}", "{app} ko band kar do", "{app} khatam karo"),
          ("paint band karo", {"name": "paint"})),
    Skill("open_browser", "Chrome/Brave kholo (profile ke saath)", ("OPEN",),
          {"browser": "browser", "profile": "profile"}, ("browser",), "safe", "browser window khuli ho",
          ("{browser} kholo", "{browser} {profile} kholo", "{browser} ka {profile} profile kholo",
           "open {browser} with {profile}"),
          ("brave profile 3 kholo", {"browser": "brave", "profile": "3"})),
    Skill("open_url", "website kholo", ("OPEN",), {"url": "site", "browser": "browser"}, ("url",), "safe",
          "browser me page khula ho",
          ("{site} kholo", "{site} par jao", "open {site}", "{browser} me {site} kholo", "{site} dikhao"),
          ("youtube kholo", {"url": "youtube"})),
    Skill("web_search", "Google par search", ("SEARCH",), {"query": "text"}, ("query",), "safe",
          "browser me search results khule hon",
          ("{text} search karo", "google par {text} dhundo", "{text} ke baare me google karo",
           "search for {text}", "{text} kya hai google par dekho"),
          ("pakistan ka weather google karo", {"query": "pakistan ka weather"})),
    Skill("whatsapp_message", "WhatsApp DESKTOP par message", ("SEND",), {"contact": "contact", "message": "text"},
          ("contact", "message"), "confirm", "chat khuli aur message bheja gaya",
          ("{contact} ko whatsapp par message bhejo {text}", "whatsapp par {contact} ko {text} bhej do",
           "{contact} ko {text} bhej do", "send {text} to {contact} on whatsapp", "{contact} ko keh do {text}",
           "usko bhej do {text}"),
          ("ammi ko whatsapp par bhejo main late aaunga", {"contact": "ammi", "message": "main late aaunga"})),
    Skill("volume", "awaz kam/zyada/mute/set", ("VOLUME", "MUTE"),
          {"action": "enum:up|down|mute|unmute|set", "amount": "int"}, ("action",), "safe", "volume badal gaya",
          ("awaz barha do", "volume kam karo", "volume zznumber kar do", "awaz zyada karo", "mute karo",
           "unmute karo", "sound down", "volume badhao", "awaz band karo"),
          ("awaz kam karo", {"action": "down"})),
    Skill("media_key", "play/pause/next/previous", ("PLAY", "PAUSE", "NEXT", "PREV"),
          {"key": "enum:playpause|next|prev|stop"}, ("key",), "safe", "media key bheji gayi",
          ("gana chalao", "music pause karo", "agla gana lagao", "next song", "pichla gana", "play pause",
           "video roko"),
          ("agla gana", {"key": "next"})),
    Skill("tell_time", "waqt batao", ("TIME",), {}, (), "safe", "",
          ("kitne baje hain", "time kya hua hai", "waqt batao", "abhi time kya hai", "what time is it")),
    Skill("tell_date", "tareekh batao", ("DATE",), {}, (), "safe", "",
          ("aaj ki tareekh kya hai", "date batao", "aaj kaunsa din hai", "what is todays date")),
    Skill("battery", "battery status", ("BATTERY",), {}, (), "safe", "",
          ("battery kitni hai", "battery kitni bachi hai", "charge kitna hai", "battery status")),
    Skill("pc_slow_reason", "PC slow kyun hai", ("SLOW",), {}, (), "safe", "",
          ("pc slow kyun hai", "computer sust kyun chal raha hai", "laptop hang kyun ho raha hai",
           "system slow kyu hai")),
    Skill("take_screenshot", "screenshot lo", ("SCREENSHOT",), {}, (), "safe", "screenshot file ban gayi",
          ("screenshot lo", "screen ka screenshot le lo", "screenshot le do", "take a screenshot")),
    Skill("open_folder", "folder kholo", ("OPEN", "FOLDER"), {"name": "folder"}, ("name",), "safe",
          "folder window khuli ho",
          ("{folder} folder kholo", "downloads folder dikhao", "{folder} kholo"),
          ("downloads folder kholo", {"name": "downloads"})),
    Skill("lock_pc", "PC lock karo", ("LOCK",), {}, (), "safe", "",
          ("pc lock karo", "laptop lock kar do", "lock the computer", "screen lock karo")),
    Skill("type_text", "focused window me text likho", ("TYPE",), {"text": "text"}, ("text",), "safe", "",
          ("likho {text}", "type karo {text}", "ye likh do {text}"),
          ("likho kal milte hain", {"text": "kal milte hain"})),
    Skill("press_hotkey", "keyboard shortcut", ("PRESS",), {"keys": "keys"}, ("keys",), "safe", "",
          ("ctrl c dabao", "alt tab karo", "press ctrl s"),
          ("ctrl s dabao", {"keys": "ctrl+s"})),
    Skill("relay_to_claude", "Muse (cloud) ko kaam do -- sirf jab user 'Muse' kahe", ("MUSE",), {"text": "text"},
          ("text",), "safe", "",
          ("muse ko bolo {text}", "tell muse {text}", "muse se pucho {text}"),
          ("muse ko bolo ye check kar", {"text": "ye check kar"})),
    Skill("stop_listening", "sunna band karo", ("STOP", "LISTEN"), {}, (), "safe", "",
          ("ab sunna band karo", "stop listening", "bas karo sunna band", "mat suno")),
]
SKILLS = {s.name: s for s in _SKILL_LIST}


def register_skill(skill):
    """naya skill (Stage B/C) -- sirf naam+schema; asal function assistant me"""
    SKILLS[skill.name] = skill


_ENTITY_SLOT_KINDS = {"app", "browser", "profile", "site", "folder", "contact"}

DEFAULT_SITES = {
    "youtube": (["youtube", "utub", "yutub", "you tube", "यूट्यूब", "یوٹیوب"], "https://www.youtube.com",
                "https://www.youtube.com/results?search_query={q}"),
    "google": (["google", "gugal", "गूगल", "گوگل"], "https://www.google.com", None),
    "gmail": (["gmail", "jimail", "जीमेल", "جی میل"], "https://mail.google.com", None),
    "facebook": (["facebook", "fb", "फेसबुक", "فیس بک"], "https://www.facebook.com", None),
    "instagram": (["instagram", "insta", "इंस्टाग्राम", "انسٹاگرام"], "https://www.instagram.com", None),
    "github": (["github", "गिटहब", "گٹ ہب"], "https://github.com", None),
}
DEFAULT_FOLDERS = {
    "downloads": ["downloads", "download", "डाउनलोड", "ڈاؤنلوڈ"],
    "documents": ["documents", "document", "डॉक्यूमेंट", "ڈاکومنٹ"],
    "desktop": ["desktop", "डेस्कटॉप", "ڈیسک ٹاپ"],
    "pictures": ["pictures", "photos", "tasveerein", "तस्वीरें", "تصویریں"],
    "videos": ["videos", "वीडियो", "ویڈیوز"],
    "music": ["music", "gaane", "गाने", "گانے"],
}
DEFAULT_BROWSERS = {
    "chrome": ["chrome", "google chrome", "क्रोम", "کروم"],
    "brave": ["brave", "ब्रेव", "بریو"],
}
_GENERIC = {"microsoft", "windows", "google", "adobe", "app", "desktop", "studio", "pro", "player", "media",
            "office", "free", "edition", "version", "launcher", "client", "for", "the", "and", "new"}
_BLOCKED_URL = ("web.whatsapp.com", "whatsapp.com")   # R1: WhatsApp = sirf desktop app


def _blocked_url(u):
    u = (u or "").lower()
    return any(b in u for b in _BLOCKED_URL)


# ----------------------------------------------------------------------------
# Entity registry (apps/contacts/folders/browsers/profiles/sites + unke bolne ke roop)
# ----------------------------------------------------------------------------
_KIND_PRI = {"profile": 0, "browser": 1, "site": 2, "folder": 3, "contact": 4, "app": 5}


@dataclass
class EntityHit:
    kind: str
    canon: str
    s: int
    e: int
    score: float


class Entities:
    """naamon ka ek registry: har naam ke saare roop ek jagah"""

    def __init__(self):
        self.d = {k: {} for k in _KIND_PRI}
        self._idx = None

    def add(self, kind, canon, aliases=(), meta=None):
        e = self.d[kind].setdefault(canon, {"aliases": set(), "meta": {}})
        e["aliases"].add(canon)
        e["aliases"].update(a for a in aliases if a)
        if meta:
            e["meta"].update(meta)
        self._idx = None

    def has(self, kind, canon):
        return canon in self.d.get(kind, {})

    def meta(self, kind, canon):
        return self.d.get(kind, {}).get(canon, {}).get("meta", {})

    def _build(self):
        idx = {}
        for kind, ents in self.d.items():
            exact, skel = {}, {}
            for canon, e in ents.items():
                for a in e["aliases"]:
                    k = _phon(_to_roman(_digits(a)))
                    if len(k) < 2:
                        continue
                    exact.setdefault(k, canon)
                    sk = _skel(k)
                    if len(sk) >= 3:
                        skel.setdefault(sk, []).append((canon, k))
            idx[kind] = (exact, skel, list(exact.keys()))
        self._idx = idx

    def _score(self, kind, key, sk, ar):
        exact, skel, keys = self._idx[kind]
        if key in exact:
            return 100, exact[key]
        best = (0, None)
        if len(key) >= 4:
            b = _best(key, keys, 87)
            if b:
                best = (b[1], exact[b[0]])
        if len(sk) >= 3 and len(key) >= 4 and sk in skel:
            cands = skel[sk]
            if len({c for c, _ in cands}) == 1 and (ar or key[0] == cands[0][1][0]) and best[0] < 92:
                best = (92, cands[0][0])
        return best

    def resolve(self, kind, name):
        """ek naam (jaise model ne likha) -> canonical ya None"""
        if self._idx is None:
            self._build()
        toks = normalize(str(name))
        if not toks:
            return None
        key = ''.join(t.key for t in toks)
        sc, c = self._score(kind, key, _skel(key), any(t.script == 'ar' for t in toks))
        return c if (c and sc >= 87) else None

    def find_all(self, toks, lex_exact):
        """text me jitne bhi entities hain (non-overlapping, behtareen pehle)"""
        if self._idx is None:
            self._build()
        n, cand = len(toks), []
        for i in range(n):
            for L in (3, 2, 1):
                if i + L > n:
                    continue
                span = toks[i:i + L]
                key = ''.join(t.key for t in span)
                if len(key) < 2:
                    continue
                sk = _skel(key)
                ar = any(t.script == 'ar' for t in span)
                for kind in _KIND_PRI:
                    sc, canon = self._score(kind, key, sk, ar)
                    if canon and sc >= 87:
                        if sc < 100 and any(t.key in lex_exact or t.key in _FILL for t in span):
                            continue   # fuzzy match concept/filler lafzon ko na khaye
                        cand.append((sc, L, _KIND_PRI[kind], i, kind, canon))
        cand.sort(key=lambda c: (-c[0], -c[1], c[2], c[3]))
        taken, hits = set(), []
        for sc, L, _, i, kind, canon in cand:
            rng = set(range(i, i + L))
            if rng & taken:
                continue
            taken |= rng
            hits.append(EntityHit(kind, canon, i, i + L, sc))
        hits.sort(key=lambda h: h.s)
        return hits


@dataclass
class Parsed:
    toks: list
    ents: list = field(default_factory=list)
    conc: dict = field(default_factory=dict)    # token idx -> concept
    nums: dict = field(default_factory=dict)    # token idx -> int
    used: set = field(default_factory=set)      # entity ne khaaye hue tokens

    def has(self, *names):
        vals = set(self.conc.values())
        return any(n in vals for n in names)

    def pos(self, name):
        return [i for i, c in self.conc.items() if c == name]

    def ent(self, kind):
        for h in self.ents:
            if h.kind == kind:
                return h
        return None


# ----------------------------------------------------------------------------
# Ollama (sirf HTTP; sirf apni machine / apna PC)
# ----------------------------------------------------------------------------
_STATE = {"down_until": 0.0}


def _is_local_url(u):
    host = (urllib.parse.urlparse(u).hostname or "").lower()
    return host in ("localhost", "127.0.0.1", "::1") or os.environ.get("JARVIS_ALLOW_REMOTE_OLLAMA") == "1"


def _ollama(path, payload, timeout):
    """Ollama ko POST; kisi bhi ghalti par None (kabhi raise nahi); 30 sec ka backoff"""
    if time.time() < _STATE["down_until"] or not _is_local_url(CONFIG["ollama_url"]):
        return None
    try:
        req = urllib.request.Request(CONFIG["ollama_url"].rstrip("/") + path,
                                     data=json.dumps(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as e:
        _log("ollama fail", path, e)
        _STATE["down_until"] = time.time() + 30
        return None


def _unit(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


class _Embedder:
    """nomic-embed-text ke vectors (disk par cache, taaki startup tez rahe)"""

    def __init__(self, path):
        self.path = path
        self.cache = _jload(path, {})

    def _k(self, t):
        return hashlib.sha1((CONFIG["embed_model"] + "|" + t).encode("utf-8")).hexdigest()

    def _remote(self, texts):
        r = _ollama("/api/embed", {"model": CONFIG["embed_model"], "input": texts, "keep_alive": CONFIG["keep_alive"]},
                    CONFIG["embed_timeout"])
        if r and r.get("embeddings") and len(r["embeddings"]) == len(texts):
            return r["embeddings"]
        out = []
        for t in texts:  # purane Ollama ke liye
            r = _ollama("/api/embeddings", {"model": CONFIG["embed_model"], "prompt": t}, CONFIG["embed_timeout"])
            if not r or not r.get("embedding"):
                return None
            out.append(r["embedding"])
        return out

    def embed(self, texts):
        out, need = [None] * len(texts), []
        for i, t in enumerate(texts):
            v = self.cache.get(self._k(t))
            if v is not None:
                out[i] = v
            else:
                need.append(i)
        for a in range(0, len(need), 48):
            part = need[a:a + 48]
            vecs = self._remote(["classification: " + texts[i] for i in part])
            if vecs is None:
                return None
            for i, v in zip(part, vecs):
                v = _unit(v)
                out[i] = v
                self.cache[self._k(texts[i])] = [round(x, 5) for x in v]
        if need:
            _jsave(self.path, self.cache)
        return out


# ----------------------------------------------------------------------------
# Risk (HAMESHA code se tay hota hai; model ke kehne se kam nahi hota)
# ----------------------------------------------------------------------------
def _norm_hotkey(k):
    return "+".join(p.strip().lower() for p in str(k).split("+") if p.strip())


def risk_of(skill, args):
    """step ka risk: safe | confirm"""
    sk = SKILLS.get(skill)
    base = sk.risk if sk else "confirm"
    if skill == "press_hotkey":
        return "safe" if _norm_hotkey(args.get("keys", "")) in SAFE_HOTKEYS else "confirm"
    if skill == "close_app":
        nm = str(args.get("name", "")).lower()
        if any(p in nm for p in CONFIG["protected_apps"]):
            return "confirm"
    return base


def describe_step(st):
    """confirm ke liye Roman Urdu jumla"""
    a, n = st.get("args", {}), st.get("skill")
    if n == "whatsapp_message":
        return "%s ko WhatsApp par message bhejun: %s?" % (a.get("contact"), a.get("message"))
    if n == "press_hotkey":
        return "%s dabaun?" % a.get("keys")
    if n == "close_app":
        return "%s band karun?" % a.get("name")
    return "%s %s chalaun?" % (n, json.dumps(a, ensure_ascii=False))


def context_from_plan(plan, text=""):
    """plan() ke baad context banao taaki 'us ko bhej do' jaisi baat jur sake"""
    if not plan:
        return {}
    last = plan[-1]
    la = dict(last.get("args", {}))
    for st in plan:  # pichla contact/app yaad rahe
        for k in ("contact", "name", "browser"):
            if st.get("args", {}).get(k):
                la.setdefault(k, st["args"][k])
    return {"last_skill": last.get("skill"), "last_args": la, "last_plan": copy.deepcopy(plan), "last_text": text}


# ----------------------------------------------------------------------------
# Brain
# ----------------------------------------------------------------------------
def _as_dict(x):
    if not x:
        return {}
    if isinstance(x, dict):
        return {k: (list(v) if isinstance(v, (list, tuple, set)) else ([v] if isinstance(v, str) else []))
                for k, v in x.items()}
    return {k: [] for k in x}


class Brain:
    def __init__(self, data_dir=None):
        self.dir = data_dir or CONFIG["data_dir"]
        os.makedirs(self.dir, exist_ok=True)
        self.lock = threading.RLock()
        self.ent = Entities()
        for nm, (al, url, srch) in DEFAULT_SITES.items():
            self.ent.add("site", nm, al, {"url": url, "search": srch})
        for nm, al in DEFAULT_FOLDERS.items():
            self.ent.add("folder", nm, al)
        for nm, al in DEFAULT_BROWSERS.items():
            self.ent.add("browser", nm, al)
        self.lex_learned = _jload(self._p("lexicon.json"), {})
        self.lex = Lexicon(LEX_SEED, self.lex_learned)
        self.cache = _jload(self._p("plan_cache.json"), {})
        self.learned_ex = _jload(self._p("learned_examples.json"), [])
        self.learned_alias = _jload(self._p("entities.json"), {})
        self.emb = _Embedder(self._p("embed_cache.json"))
        self.postchecks = {}
        self._ex = []
        self._warm = None
        self._retry_at = 0.0
        self.info = {}
        self._apply_learned()

    def _p(self, name):
        return os.path.join(self.dir, name)

    # ---- configuration -------------------------------------------------
    def configure(self, apps=None, contacts=None, folders=None, browsers=None, profiles=None, sites=None):
        """registry bharo. apps/contacts/folders/browsers/profiles: list[str] ya {naam:[bolne ke roop]}.
        sites: {naam: url} ya {naam: {"aliases":[...], "url":..., "search":...}}"""
        with self.lock:
            ad = _as_dict(apps)
            lower_names = {k.lower() for k in ad}
            for canon, al in ad.items():
                auto = []
                parts = [p for p in re.split(r'[^A-Za-z0-9]+', canon) if p]
                for i, p in enumerate(parts):
                    pl = p.lower()
                    if pl in _GENERIC or pl in lower_names or pl == canon.lower():
                        continue
                    if len(p) >= 4 or (i == 0 and len(p) >= 3):
                        auto.append(p)
                self.ent.add("app", canon, al + auto)
            for canon, al in _as_dict(contacts).items():
                self.ent.add("contact", canon, al)
            for canon, al in _as_dict(folders).items():
                self.ent.add("folder", canon, al)
            for canon, al in _as_dict(browsers).items():
                self.ent.add("browser", canon, al)
            for canon, al in _as_dict(profiles).items():
                self.ent.add("profile", canon, al)
            for canon, v in (sites or {}).items():
                if isinstance(v, str):
                    self.ent.add("site", canon, [], {"url": v})
                elif isinstance(v, dict):
                    self.ent.add("site", canon, v.get("aliases", []), {"url": v.get("url"), "search": v.get("search")})
            self._apply_learned()

    def set_postcondition(self, skill, fn):
        """fn(args, observation) -> bool ; executor har step ke baad check karta hai"""
        self.postchecks[skill] = fn

    def _apply_learned(self):
        for kind, m in self.learned_alias.items():
            for canon, al in m.items():
                if self.ent.has(kind, canon):
                    self.ent.add(kind, canon, al)

    # ---- parse ---------------------------------------------------------
    def parse(self, text):
        return self._parse_tokens(normalize(text))

    def _parse_tokens(self, toks, entities=True):
        P = Parsed(toks=toks)
        if entities and toks:
            P.ents = self.ent.find_all(toks, self.lex.exact)
            for h in P.ents:
                P.used.update(range(h.s, h.e))
        for i, t in enumerate(toks):
            if i in P.used:
                continue
            if t.raw.isdigit() and len(t.raw) <= 4:
                P.nums[i] = int(t.raw)
            elif t.key in _NUMKEY and t.key not in self.lex.exact:
                P.nums[i] = _NUMKEY[t.key]
        n, i = len(toks), 0
        while i < n:   # concept scan: 3-gram, 2-gram, 1-gram
            if i in P.used or i in P.nums:
                i += 1
                continue
            hit = None
            for L in (3, 2, 1):
                if i + L > n or any((i + j) in P.used or (i + j) in P.nums for j in range(L)):
                    continue
                c = self.lex.find(''.join(t.key for t in toks[i:i + L]), L)
                if c:
                    hit = (c, L)
                    break
            if hit:
                for j in range(hit[1]):
                    P.conc[i + j] = hit[0]
                i += hit[1]
            else:
                i += 1
        return P

    def _cache_key(self, P):
        return " ".join(sorted(t.key for t in P.toks if t.key not in _FILL))

    # ---- helpers -------------------------------------------------------
    def _direct_url(self, P):
        for t in P.toks:
            if _URL_RE.match(t.raw):
                return t.raw if t.raw.lower().startswith("http") else "https://" + t.raw
        return None

    def _span(self, P, cmd):
        """command ke lafz hata kar baqi (asal) text; cmd = token idx ka set"""
        n = len(P.toks)
        fil = lambda i: P.toks[i].key in _FILL
        l = 0
        while l < n and (l in cmd or fil(l)):
            l += 1
        lead_has = any(i in cmd for i in range(l))
        r = n
        while r > l and (r - 1 in cmd or fil(r - 1)):
            r -= 1
        trail_has = any(i in cmd for i in range(r, n))
        if not lead_has:
            l = 0
        if not trail_has:
            r = n
        return " ".join(P.toks[i].raw for i in range(l, max(l, r)))

    def _cmd_idx(self, P, concepts=(), kinds=()):
        s = {i for i, c in P.conc.items() if c in concepts}
        for h in P.ents:
            if h.kind in kinds:
                s.update(range(h.s, h.e))
        return s

    def _hotkey(self, P):
        mods, main = [], None
        for t in P.toks:
            k = _KEYMAP.get(t.key)
            if k in ("ctrl", "alt", "shift", "win"):
                if k not in mods:
                    mods.append(k)
            elif k:
                main = k
            elif len(t.raw) == 1 and t.raw.isascii() and t.raw.isalnum() and mods:
                main = t.raw.lower()
            elif re.fullmatch(r'[fF]\d{1,2}', t.raw):
                main = t.raw.lower()
        if main and (mods or re.fullmatch(r'f\d{1,2}', main)):
            return "+".join(mods + [main])
        return None

    def _guess_contact(self, P):
        for i, t in enumerate(P.toks):
            if t.key == _KO and i > 0 and (i - 1) not in P.used and (i - 1) not in P.conc \
                    and P.toks[i - 1].key not in _FILL:
                return i - 1, P.toks[i - 1].raw
        return None, None

    # ---- argument extraction (Tier-0 aur Tier-1 dono yehi istemal karte hain) ----
    def _extract(self, name, P, ctx):
        a, miss = {}, []
        last = (ctx or {}).get("last_args") or {}
        deictic = P.has("THAT", "AGAIN")

        def need(slot, val):
            if val in (None, ""):
                miss.append(slot)
            else:
                a[slot] = val

        if name in ("open_app", "close_app"):
            h = P.ent("app") or P.ent("browser")
            need("name", h.canon if h else (last.get("name") if deictic else None))
        elif name == "open_browser":
            b = P.ent("browser")
            need("browser", b.canon if b else (last.get("browser") if deictic else None))
            pr = P.ent("profile")
            if pr:
                a["profile"] = pr.canon
            else:
                for i in P.pos("PROFILE"):
                    for j in (i + 1, i - 1):
                        if j in P.nums:
                            a["profile"] = str(P.nums[j])
                            break
                    if "profile" in a:
                        break
        elif name == "open_url":
            site, url = P.ent("site"), self._direct_url(P)
            need("url", url or (self.ent.meta("site", site.canon).get("url") if site else None))
            b = P.ent("browser")
            if b:
                a["browser"] = b.canon
        elif name == "web_search":
            cmd = self._cmd_idx(P, ("SEARCH", "OPEN"), ("site", "browser", "profile"))
            need("query", self._span(P, cmd))
        elif name == "whatsapp_message":
            ch = P.ent("contact")
            cmd = self._cmd_idx(P, ("SEND", "TELL", "THAT"), ("contact", "app"))
            if ch:
                a["contact"] = ch.canon
            else:
                gi, g = self._guess_contact(P)
                if g:
                    a["contact"] = g
                    cmd.add(gi)
                elif deictic and last.get("contact"):
                    a["contact"] = last["contact"]
                else:
                    miss.append("contact")
            need("message", self._span(P, cmd))
        elif name == "volume":
            act = None
            if P.has("UNMUTE"):
                act = "unmute"
            elif P.has("MUTE") or (P.has("CLOSE") and P.has("VOLUME")):
                act = "mute"
            elif P.has("UP"):
                act = "up"
            elif P.has("DOWN"):
                act = "down"
            elif P.nums:
                act = "set"
            need("action", act)
            if P.nums and act in ("up", "down", "set"):
                v = list(P.nums.values())[0]
                if 0 <= v <= 100:
                    a["amount"] = v
        elif name == "media_key":
            k = "next" if P.has("NEXT") else ("prev" if P.has("PREV") else "playpause")
            a["key"] = k
        elif name == "open_folder":
            f = P.ent("folder")
            need("name", f.canon if f else None)
        elif name == "type_text":
            need("text", self._span(P, self._cmd_idx(P, ("TYPE", "PRESS"))))
        elif name == "press_hotkey":
            need("keys", self._hotkey(P))
        elif name == "relay_to_claude":
            need("text", self._span(P, self._cmd_idx(P, ("MUSE", "TELL", "SEND"))))
        return a, miss

    def _mk(self, name, P, ctx):
        args, miss = self._extract(name, P, ctx)
        st = {"skill": name, "args": args}
        if miss:
            st["missing"] = miss
        return st

    # ---- Tier-0: concept rules (word order se bay-niyaz) ----------------
    def _split_clauses(self, P):
        if P.has("SEND", "TYPE", "MUSE"):
            return None
        n = len(P.toks)
        seps = sorted(i for i, c in P.conc.items() if c == "THEN" or (c == "AND" and not P.has("SEARCH")))
        if not seps:
            return None

        def has_action(a, b):
            return any(P.conc.get(i) in _ACTION_CONCEPTS for i in range(a, b))

        cuts, last = [], -1
        for k, s in enumerate(seps):
            nxt = seps[k + 1] if k + 1 < len(seps) else n
            if P.conc[s] == "THEN" or (has_action(last + 1, s) and has_action(s + 1, nxt)):
                cuts.append(s)
                last = s
        if not cuts:
            return None
        bounds = [-1] + cuts + [n]
        parts = [(bounds[i] + 1, bounds[i + 1]) for i in range(len(bounds) - 1)]
        parts = [(a, b) for a, b in parts if b > a]
        return parts if len(parts) > 1 else None

    def _tier0(self, P, ctx):
        parts = self._split_clauses(P)
        if parts:
            steps, c = [], dict(ctx or {})
            for a, b in parts:
                sub = self._parse_tokens(P.toks[a:b])
                got = self._t0_single(sub, c)
                if not got:
                    return None
                steps += got
                c = context_from_plan(got)
            return steps
        return self._t0_single(P, ctx)

    def _t0_single(self, P, ctx):
        h = P.has
        last = (ctx or {}).get("last_args") or {}
        app, br, site = P.ent("app"), P.ent("browser"), P.ent("site")
        fol, con, prof = P.ent("folder"), P.ent("contact"), P.ent("profile")
        url = self._direct_url(P)
        target = bool(app or br or site or fol or url)
        nonfill = [t for t in P.toks if t.key not in _FILL]
        mk = lambda n: [self._mk(n, P, ctx)]

        if h("SEND") and (con or (app and "whatsapp" in app.canon.lower()) or h("THAT")) and not (h("MUSE") and not con):
            return mk("whatsapp_message")
        if h("MUSE"):
            return mk("relay_to_claude")
        if (h("LISTEN") and (h("CLOSE") or h("STOP") or h("NEG"))) or \
                (h("STOP") and not (target or h("MEDIA") or h("VOLUME")) and len(nonfill) <= 3):
            return mk("stop_listening")
        if h("SCREENSHOT"):
            return mk("take_screenshot")
        if h("LOCK") and not h("OPEN"):
            return mk("lock_pc")
        if h("BATTERY"):
            return mk("battery")
        if h("DATE") or h("TIME"):
            pos = sorted([(i, "tell_date") for i in P.pos("DATE")][:1] + [(i, "tell_time") for i in P.pos("TIME")][:1])
            return [self._mk(n, P, ctx) for _, n in pos]
        if h("SLOW") and (h("WHY") or h("PC") or not target):
            return mk("pc_slow_reason")
        if (h("VOLUME") and (h("UP", "DOWN", "MUTE", "UNMUTE", "CLOSE") or P.nums)) or h("MUTE", "UNMUTE"):
            return mk("volume")
        if (h("PAUSE", "NEXT", "PREV", "PLAY") or (h("STOP") and h("MEDIA")) or (h("MEDIA") and h("OPEN"))) \
                and not (app or br or fol or url or (site and not h("MEDIA"))):
            return mk("media_key")
        hk = self._hotkey(P)
        if hk and (h("PRESS") or len(nonfill) <= 4):
            return mk("press_hotkey")
        if h("TYPE") and not h("OPEN"):
            return mk("type_text")
        if h("SEARCH") or (site and site.canon == "google" and not h("OPEN") and len(nonfill) >= 3):
            q = self._extract("web_search", P, ctx)[0].get("query")
            tpl = self.ent.meta("site", site.canon).get("search") if site else None
            if q and tpl:
                st = {"skill": "open_url", "args": {"url": tpl.replace("{q}", urllib.parse.quote_plus(q))}}
                if br:
                    st["args"]["browser"] = br.canon
                return [st]
            return mk("web_search")
        bare = (not P.conc) and len(nonfill) <= 2 and target
        if h("OPEN") or bare:
            if fol:
                return mk("open_folder")
            if br and not site and not url:
                return mk("open_browser")
            if site or url:
                return mk("open_url")
            if app:
                return mk("open_app")
            if prof:
                return mk("open_browser")
            if h("THAT", "AGAIN") and last.get("name"):
                return mk("open_app")
        if h("CLOSE") and (app or br or (h("THAT", "AGAIN") and last.get("name"))):
            return mk("close_app")
        if h("AGAIN") and (ctx or {}).get("last_plan") and len(nonfill) <= 2:
            return copy.deepcopy(ctx["last_plan"])
        return None

    # ---- Tier-1: embeddings ------------------------------------------------
    def _frame(self, P):
        """text ka dhancha: entity->kind, number->number, anjaan lafz->'text', concept->canonical lafz"""
        ent_at = {}
        for h in P.ents:
            for j in range(h.s, h.e):
                ent_at[j] = _KIND_WORD[h.kind] if j == h.s else None
        out, pending = [], False
        for i, t in enumerate(P.toks):
            w = _SENT.get(t.raw.lower())
            if w:
                if w == "text":
                    if not pending:
                        out.append("text")
                    pending = True
                else:
                    out.append(w)
                    pending = False
                continue
            if i in ent_at:
                if ent_at[i]:
                    out.append(ent_at[i])
                pending = False
            elif i in P.nums:
                out.append("number")
                pending = False
            elif i in P.conc:
                cw = _CANON_WORD.get(P.conc[i])
                if cw and (not out or out[-1] != cw):
                    out.append(cw)
                pending = False
            elif t.key in _FILL:
                out.append(t.roman)
                pending = False
            elif not pending:
                out.append("text")
                pending = True
        return " ".join(out)

    def _example_frames(self):
        res = []
        for sk in SKILLS.values():
            for ex in sk.examples:
                s = ex
                for ph, sent in (("{app}", "zzapp"), ("{browser}", "zzbrowser"), ("{profile}", "zzprofile"),
                                 ("{site}", "zzsite"), ("{folder}", "zzfolder"), ("{contact}", "zzcontact"),
                                 ("{number}", "zznumber"), ("{text}", "zztext")):
                    s = s.replace(ph, sent)
                res.append((sk.name, self._frame(self._parse_tokens(normalize(s), entities=False))))
        for le in self.learned_ex:
            res.append((le["skill"], le["frame"]))
        return res

    def warmup(self, block=False):
        """background me: example embeddings + planner model RAM me load"""
        if not CONFIG["use_embeddings"] and not CONFIG["use_llm"]:
            return None
        with self.lock:
            if self._warm == "running":
                return None
            self._warm = "running"

        def run():
            ok = True
            try:
                if CONFIG["use_embeddings"]:
                    pairs = self._example_frames()
                    vecs = self.emb.embed([f for _, f in pairs])
                    if vecs is None:
                        ok = False
                    else:
                        self._ex = [(s, v) for (s, _), v in zip(pairs, vecs)]
                # 2026-12-23 HALKA: keep_alive=0 par model load karke foran utar jata tha - har startup par
                # ~2 GB RAM ka faltu jhatka. Model ab sirf asal zaroorat par load hota hai.
                if CONFIG["use_llm"] and ok and CONFIG["keep_alive"] not in (0, "0"):
                    _ollama("/api/generate", {"model": CONFIG["planner_model"], "prompt": "",
                                              "keep_alive": CONFIG["keep_alive"],
                                              "options": {"num_ctx": CONFIG["num_ctx"]}}, 180)
            except Exception as e:
                _log("warmup", e)
                ok = False
            self._warm = "ready" if ok else "failed"
            self._retry_at = time.time() + 60

        th = threading.Thread(target=run, daemon=True)
        th.start()
        if block:
            th.join()
        return th

    def _ensure_warm(self):
        if self._warm is None or (self._warm == "failed" and time.time() > self._retry_at):
            self.warmup()

    def _tier1(self, P, ctx):
        if not CONFIG["use_embeddings"]:
            return None
        self._ensure_warm()
        if not self._ex:
            return None
        q = self.emb.embed([self._frame(P)])
        if not q:
            return None
        sc = {}
        for sk, v in self._ex:
            s = _dot(q[0], v)
            if s > sc.get(sk, -1):
                sc[sk] = s
        rank = sorted(sc.items(), key=lambda kv: -kv[1])
        if not rank:
            return None
        top = rank[0]
        second = rank[1][1] if len(rank) > 1 else 0.0
        _log("tier1", rank[:3])
        if top[1] < CONFIG["t1_threshold"] or top[1] - second < CONFIG["t1_margin"]:
            return None
        if top[0] == "relay_to_claude" and not P.has("MUSE"):
            return None
        st = self._mk(top[0], P, ctx)
        sk = SKILLS[top[0]]
        if any(sk.slots.get(m) in _ENTITY_SLOT_KINDS for m in st.get("missing", [])) or \
                any(m in ("action", "keys") for m in st.get("missing", [])):
            return None
        return [st]

    # ---- Tier-2: qwen planner (constrained JSON) ----------------------------
    _SYS = ("You are the command parser of a Windows voice assistant. The user speaks mixed Urdu/Hindi/English, "
            "already romanised. Choose skills and fill args. Rules: use ONLY the listed skills; copy app/contact "
            "names as the user said them; copy message/query text verbatim; at most 4 steps; if the command is "
            "unclear or no skill fits, return {\"steps\":[]}. WhatsApp always means the desktop app.\nSkills:\n")

    def _candidates(self, P):
        names = []
        for sk in SKILLS.values():
            if sk.name == "relay_to_claude" and not P.has("MUSE"):
                continue
            if set(sk.concepts) & set(P.conc.values()) or any(
                    sk.slots.get(s) == "app" and P.ent("app") for s in sk.slots):
                names.append(sk.name)
        if self._ex:
            q = self.emb.embed([self._frame(P)])
            if q:
                sc = {}
                for s, v in self._ex:
                    d = _dot(q[0], v)
                    if d > sc.get(s, -1):
                        sc[s] = d
                for s, _ in sorted(sc.items(), key=lambda kv: -kv[1]):
                    if s not in names and not (s == "relay_to_claude" and not P.has("MUSE")):
                        names.append(s)
        for s in ("open_app", "open_url", "web_search", "volume", "whatsapp_message"):
            if s not in names:
                names.append(s)
        return names[:max(CONFIG["top_k_skills"], 3)]

    def _schema(self, names):
        alts = []
        for n in names:
            sk, props, req = SKILLS[n], {}, []
            for slot, kind in sk.slots.items():
                if kind.startswith("enum:"):
                    props[slot] = {"type": "string", "enum": kind[5:].split("|")}
                elif kind == "int":
                    props[slot] = {"type": "integer"}
                else:
                    props[slot] = {"type": "string"}
                if slot in sk.required:
                    req.append(slot)
            alts.append({"type": "object",
                         "properties": {"skill": {"enum": [n]},
                                        "args": {"type": "object", "properties": props, "required": req,
                                                 "additionalProperties": False}},
                         "required": ["skill", "args"], "additionalProperties": False})
        return {"type": "object",
                "properties": {"steps": {"type": "array", "maxItems": CONFIG["max_steps"], "items": {"anyOf": alts}}},
                "required": ["steps"], "additionalProperties": False}

    def _fewshots(self, P):
        keys = {t.key for t in P.toks}
        scored = []
        for c in self.cache.values():
            ck = set(c.get("keys", []))
            if ck and c.get("src") == "correction":
                scored.append((len(keys & ck) / max(1, len(keys | ck)), c))
        scored.sort(key=lambda x: -x[0])
        return [c for s, c in scored[:3] if s >= 0.34]

    def _tier2(self, P, text, ctx, failure=None):
        if not CONFIG["use_llm"]:
            return None
        names = self._candidates(P)
        lines, shots = [], []
        for n in names:
            sk = SKILLS[n]
            lines.append("- %s(%s): %s" % (n, ", ".join(sk.slots), sk.desc))
            if sk.shot:
                shots.append('"%s" -> %s' % (sk.shot[0], json.dumps({"steps": [{"skill": n, "args": sk.shot[1]}]},
                                                                      ensure_ascii=False)))
        system = self._SYS + "\n".join(lines) + "\nExamples:\n" + "\n".join(shots[:4])
        hints = []
        if P.conc:
            hints.append("concepts: " + ", ".join(sorted(set(P.conc.values()))))
        if P.ents:
            hints.append("entities: " + ", ".join("%s=%s" % (h.kind, h.canon) for h in P.ents))
        la = (ctx or {}).get("last_skill")
        if la:
            hints.append("previous action: %s %s" % (la, json.dumps((ctx or {}).get("last_args", {}),
                                                                    ensure_ascii=False)))
        if failure:
            hints.append("FAILED before: " + failure)
        user = 'Command: "%s"\nRomanised: "%s"\nHints: %s' % (
            text, " ".join(t.roman for t in P.toks), "; ".join(hints) or "none")
        msgs = [{"role": "system", "content": system}]
        for c in self._fewshots(P):
            msgs.append({"role": "user", "content": 'Command: "%s"' % c.get("text", "")})
            msgs.append({"role": "assistant", "content": json.dumps({"steps": [
                {"skill": s["skill"], "args": s.get("args", {})} for s in c["plan"]]}, ensure_ascii=False)})
        msgs.append({"role": "user", "content": user})
        r = _ollama("/api/chat", {"model": CONFIG["planner_model"], "messages": msgs, "stream": False,
                                  "format": self._schema(names), "keep_alive": CONFIG["keep_alive"],
                                  "options": {"temperature": 0, "num_predict": CONFIG["num_predict"],
                                              "num_ctx": CONFIG["num_ctx"], "top_k": 20}},
                    CONFIG["planner_timeout"])
        if not r:
            return None
        try:
            raw = json.loads(r["message"]["content"]).get("steps", [])
        except Exception:
            return None
        steps = []
        for s in raw:
            st = self._validate_llm_step(s, P)
            if st is None:
                return None     # kisi ek step par shak ho to poora plan radd (galat kaam se behtar 'samajh nahi aya')
            steps.append(st)
        return steps or None

    def _validate_llm_step(self, s, P):
        sk = SKILLS.get(s.get("skill"))
        if not sk:
            return None
        args = {}
        for slot, kind in sk.slots.items():
            v = (s.get("args") or {}).get(slot)
            if v in (None, ""):
                continue
            if kind in _ENTITY_SLOT_KINDS:
                c = self.ent.resolve(kind, v) if kind != "site" else (
                    self.ent.resolve("site", v) or (v if _URL_RE.match(str(v)) else None))
                if kind == "site" and c and self.ent.has("site", c):
                    c = self.ent.meta("site", c).get("url") or c
                if kind == "site" and c and not str(c).startswith("http"):
                    c = "https://" + c
                if c is None and kind == "contact":
                    c = str(v)     # whatsapp skill khud contacts.json se parakhega
                if c is None:
                    return None
                args[slot] = c
            elif kind == "int":
                try:
                    args[slot] = int(v)
                except Exception:
                    pass
            elif kind.startswith("enum:"):
                if str(v) in kind[5:].split("|"):
                    args[slot] = str(v)
            else:
                args[slot] = str(v)
        miss = [m for m in sk.required if m not in args]
        st = {"skill": sk.name, "args": args}
        if miss:
            st["missing"] = miss
        return st

    # ---- finalize / plan ------------------------------------------------------
    def _finalize(self, steps, P):
        out = []
        for st in steps or []:
            sk = SKILLS.get(st.get("skill"))
            if not sk or (sk.name == "relay_to_claude" and not P.has("MUSE")):
                continue
            args = {k: v for k, v in (st.get("args") or {}).items() if k in sk.slots and v not in (None, "")}
            if sk.name == "open_url" and _blocked_url(args.get("url")):
                continue
            step = {"skill": sk.name, "args": args, "risk": risk_of(sk.name, args)}
            miss = [m for m in sk.required if m not in args]
            if miss:
                step["missing"] = miss
            out.append(step)
            if len(out) >= CONFIG["max_steps"]:
                break
        return out

    def plan(self, text, context=None):
        """text -> [{"skill","args","risk"[,"missing"]}] ya None. Kabhi raise nahi karta."""
        t0 = time.time()
        try:
            P = self.parse(text)
            if not P.toks:
                return None
            tier, steps = None, None
            ck = self._cache_key(P)
            c = self.cache.get(ck)
            if c and not P.has("THAT", "AGAIN"):
                steps, tier = copy.deepcopy(c["plan"]), "cache"
                c["hits"] = c.get("hits", 0) + 1
            if steps is None:
                steps, tier = self._tier0(P, context), 0
            if steps is None:
                steps, tier = self._tier1(P, context), 1
            if steps is None:
                steps, tier = self._tier2(P, text, context), 2
            out = self._finalize(steps, P)
            self.info = {"tier": tier if out else None, "ms": int((time.time() - t0) * 1000),
                         "concepts": sorted(set(P.conc.values())), "text": text}
            return out or None
        except Exception as e:  # dimagh kabhi assistant ko crash na kare
            _log("plan error", repr(e))
            self.info = {"tier": None, "error": repr(e)}
            return None

    # ---- learning ----------------------------------------------------------------
    def learn(self, text, final_plan, source="correction"):
        """text ka sahi plan yaad rakho (correction ya kamyabi). Durable: disk par."""
        with self.lock:
            try:
                P = self.parse(text)
                steps = [{"skill": s["skill"], "args": dict(s.get("args", {})), "risk": s.get("risk") or
                          risk_of(s["skill"], s.get("args", {}))} for s in (final_plan or []) if s.get("skill") in SKILLS]
                if not steps or not P.toks:
                    return False
                if not P.has("THAT", "AGAIN"):
                    self.cache[self._cache_key(P)] = {"plan": steps, "src": source, "ts": int(time.time()), "hits": 0,
                                                      "text": text, "keys": [t.key for t in P.toks if t.key not in _FILL]}
                    _jsave(self._p("plan_cache.json"), self.cache)
                if len(steps) == 1:
                    fr = self._frame(P)
                    if not any(e["frame"] == fr and e["skill"] == steps[0]["skill"] for e in self.learned_ex):
                        self.learned_ex.append({"frame": fr, "skill": steps[0]["skill"]})
                        _jsave(self._p("learned_examples.json"), self.learned_ex)
                        if self._ex:
                            v = self.emb.embed([fr])
                            if v:
                                self._ex.append((steps[0]["skill"], v[0]))
                self._learn_tokens(P, steps)
                return True
            except Exception as e:
                _log("learn error", repr(e))
                return False

    def _unexplained(self, P):
        return [t for i, t in enumerate(P.toks)
                if i not in P.used and i not in P.conc and i not in P.nums and t.key not in _FILL]

    def _learn_tokens(self, P, steps):
        changed = False
        for st in steps:
            sk = SKILLS[st["skill"]]
            for slot, kind in sk.slots.items():
                v = st["args"].get(slot)
                if kind in ("app", "browser", "folder", "contact", "profile") and v and self.ent.has(kind, v) \
                        and not any(h.kind == kind and h.canon == v for h in P.ents):
                    un = self._unexplained(P)
                    if 1 <= len(un) <= 2:
                        alias = " ".join(t.raw for t in un)
                        self.learned_alias.setdefault(kind, {}).setdefault(v, [])
                        if alias not in self.learned_alias[kind][v]:
                            self.learned_alias[kind][v].append(alias)
                            self.ent.add(kind, v, [alias])
                            changed = True
        if len(steps) == 1 and SKILLS[steps[0]["skill"]].concepts:
            sk = SKILLS[steps[0]["skill"]]
            if not (set(sk.concepts) & set(P.conc.values())):
                un = self._unexplained(P)
                texty = {str(x).lower() for x in steps[0]["args"].values()}
                un = [t for t in un if t.raw.lower() not in texty]
                if len(un) == 1:
                    self.lex.add(sk.concepts[0], un[0].raw)
                    self.lex_learned.setdefault(sk.concepts[0], []).append(un[0].raw)
                    _jsave(self._p("lexicon.json"), self.lex_learned)
        if changed:
            _jsave(self._p("entities.json"), self.learned_alias)

    def forget(self, text):
        """ghalat seekha hua plan mitao"""
        with self.lock:
            k = self._cache_key(self.parse(text))
            if self.cache.pop(k, None) is not None:
                _jsave(self._p("plan_cache.json"), self.cache)
                return True
            return False

    # ---- emergency stop --------------------------------------------------------------
    def is_emergency_stop(self, text):
        """'ruk jao' / 'stop' jaise chhote jumle (kisi bhi script me)"""
        toks = normalize(text)
        if not toks or len(toks) > 4:
            return False
        P = self._parse_tokens(toks, entities=False)
        return P.has("STOP") and not P.has("MEDIA", "LISTEN", "VOLUME")

    # ---- executor ------------------------------------------------------------------------
    @staticmethod
    def _norm_result(r):
        if r is None:
            # Fix Wave 2 (W2-1c): khaali natija kamyabi NAHI
            # hai. (Parakh 2026-10-29: tamam brain skills
            # (bool, obs) tuple deti hain - koi asal kamyabi
            # par None nahi deti, is liye ye tabdeeli mehfooz.)
            return False, ("UNVERIFIED: natija None aya - "
                           "parakh nahi ho saki")
        if isinstance(r, bool):
            return r, None
        if isinstance(r, tuple) and r and isinstance(r[0], bool):
            return r[0], (r[1] if len(r) > 1 else None)
        if isinstance(r, dict) and "ok" in r:
            return bool(r["ok"]), r.get("observation", r.get("obs"))
        return True, r

    def execute(self, text, plan, run_skill, confirm=None, ask=None, stop_requested=None, context=None,
                allow_replan=True, remember=True):
        """plan chalao. run_skill(name,args)->bool|(bool,obs)|dict|None. confirm(prompt)->bool. ask(question)->str|None.
        Return: {"ok","done","failed","observation","aborted"}"""
        res = {"ok": True, "done": [], "failed": None, "observation": None, "aborted": None}
        steps, i, replanned = list(plan or []), 0, False
        while i < len(steps):
            st = steps[i]
            name, args = st["skill"], dict(st.get("args", {}))
            if stop_requested and stop_requested():
                res.update(ok=False, aborted="stop")
                break
            for slot in list(st.get("missing", [])):
                ans = ask("%s kya hai?" % slot) if ask else None
                if not ans:
                    res.update(ok=False, aborted="missing:" + slot, failed=st)
                    return res
                args[slot] = ans
            st = dict(st, args=args)
            st.pop("missing", None)
            risk = risk_of(name, args)
            if risk == "confirm" and name not in CONFIG["self_confirming"]:
                if not (confirm and confirm(describe_step(st))):
                    res.update(ok=False, aborted="declined", failed=st)
                    break
            tries = 1 if risk == "confirm" else 2    # message/delete jaisi cheezein dobara nahi chalti
            ok, obs = False, None
            for k in range(tries):
                try:
                    ok, obs = self._norm_result(run_skill(name, args))
                    chk = self.postchecks.get(name)
                    if ok and chk:
                        try:
                            ok = bool(chk(args, obs))
                        except Exception as e:
                            # Fix Wave 2: checker ka marna
                            # kamyabi NAHI hai.
                            ok, obs = False, (
                                f"postcondition crash: {e}")
                except Exception as e:
                    ok, obs = False, repr(e)
                if ok:
                    break
                time.sleep(0.6)
            if ok:
                res["done"].append(st)
                i += 1
                continue
            res.update(ok=False, failed=st, observation=obs)
            if allow_replan and not replanned and risk != "confirm" and text:
                replanned = True
                P = self.parse(text)
                new = self._finalize(self._tier2(P, text, context,
                                                 failure="%s %s failed: %s" % (name, args, obs)), P)
                if new:
                    steps[i:] = new
                    res.update(ok=True, failed=None, observation=None)
                    continue
            break
        if res["ok"] and remember and text and res["done"]:
            try:
                P = self.parse(text)
                if self._cache_key(P) not in self.cache and (self.info.get("tier") in (1, 2) or replanned):
                    self.learn(text, res["done"], source="success")
            except Exception:
                pass
        return res


# ----------------------------------------------------------------------------
# Module-level interface (singleton)
# ----------------------------------------------------------------------------
_BRAIN = None
_BLOCK = threading.Lock()


def get_brain():
    global _BRAIN
    with _BLOCK:
        if _BRAIN is None:
            _BRAIN = Brain()
        return _BRAIN


def configure(**kw):
    return get_brain().configure(**kw)


def plan(text, context=None):
    return get_brain().plan(text, context)


def learn(original_text, final_plan, source="correction"):
    return get_brain().learn(original_text, final_plan, source)


def forget(text):
    return get_brain().forget(text)


def warmup(block=False):
    return get_brain().warmup(block)


def execute(text, plan_steps, run_skill, **kw):
    return get_brain().execute(text, plan_steps, run_skill, **kw)


def is_emergency_stop(text):
    return get_brain().is_emergency_stop(text)


def set_postcondition(skill, fn):
    return get_brain().set_postcondition(skill, fn)


def last_info():
    return get_brain().info


# ----------------------------------------------------------------------------
# Selftest: python margus_brain.py   (Ollama ke baghair, sirf Tier-0 + normaliser)
# python margus_brain.py --llm  : Tier-1/2 bhi (Ollama chalta hona chahiye)
# ----------------------------------------------------------------------------
def _selftest(use_llm=False):
    import tempfile
    CONFIG["use_llm"] = use_llm
    CONFIG["use_embeddings"] = use_llm
    b = Brain(tempfile.mkdtemp(prefix="jbrain_"))
    b.configure(apps=["WhatsApp", "Google Chrome", "Brave", "Notepad", "Calculator", "Microsoft Word", "Spotify",
                      "VLC media player", "Settings", "Paint"],
                contacts={"Ammi": ["ammi", "mummy", "amma", "अम्मी", "امی"], "Anas": ["anas", "अनस", "انس"]},
                profiles={"Profile 3": ["profile 3"], "Personal": ["personal"]})
    if use_llm:
        b.warmup(block=True)
    cases = [
        ("chrome kholo", ["open_browser"]), ("WhatsApp khol do", ["open_app"]),
        ("वॉट्सऐप खोलो", ["open_app"]), ("واٹس ایپ کھولو", ["open_app"]),
        ("kholo notepad", ["open_app"]), ("calculator band karo", ["close_app"]),
        ("brave profile 3 kholo", ["open_browser"]), ("youtube kholo", ["open_url"]),
        ("ammi ko whatsapp par bhej do main late aaunga", ["whatsapp_message"]),
        ("main late aaunga ammi ko bhej do", ["whatsapp_message"]),
        ("volume pachaas karo", ["volume"]), ("awaz kam karo", ["volume"]), ("आवाज़ बढ़ाओ", ["volume"]),
        ("yaar gana roko", ["media_key"]), ("agla gana lagao", ["media_key"]),
        ("PC slow kyun hai", ["pc_slow_reason"]), ("kitne baje hain", ["tell_time"]),
        ("aaj ki date aur time batao", ["tell_date", "tell_time"]),
        ("chrome kholo phir youtube kholo", ["open_browser", "open_url"]),
        ("downloads folder kholo", ["open_folder"]), ("muse ko bolo ke ye report check kar", ["relay_to_claude"]),
        ("screenshot lo", ["take_screenshot"]), ("pc lock karo", ["lock_pc"]),
        ("ab sunna band karo", ["stop_listening"]), ("google par pakistan weather search karo", ["web_search"]),
        ("youtube par tahir shah songs dhundo", ["open_url"]), ("ctrl s dabao", ["press_hotkey"]),
        ("likho ki kal milte hain", ["type_text"]), ("battery kitni hai", ["battery"]),
        ("shutdown kar do", None), ("kal ka mausam kaisa rahega", None),
    ]
    bad = 0
    for txt, exp in cases:
        out = b.plan(txt)
        got = [s["skill"] for s in out] if out else None
        ok = got == exp
        bad += 0 if ok else 1
        print("%s %-52s -> %s  %s" % ("OK " if ok else "BAD", txt, json.dumps(out, ensure_ascii=False) if out else None,
                                       "" if ok else "(expected %s)" % exp))
    ctx = context_from_plan(b.plan("ammi ko whatsapp par bhej do hello"))
    out = b.plan("usko bhej do kal milte hain", ctx)
    print("followup:", json.dumps(out, ensure_ascii=False))
    print("emergency:", b.is_emergency_stop("ruk jao"), b.is_emergency_stop("jarvis ruko"), b.is_emergency_stop("chrome kholo"))
    print("FAILED: %d / %d" % (bad, len(cases)))
    return bad


if __name__ == "__main__":
    import sys
    CONFIG["debug"] = "--debug" in sys.argv
    raise SystemExit(1 if _selftest("--llm" in sys.argv) else 0)
