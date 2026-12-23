# -*- coding: utf-8 -*-
"""Margus ke tool natijon ke TAG — Fix Wave 2 (W2-1a).

Har tool ka natija host code ek tag ke sath deta hai:
    [[OK]] ...            branch ne kamyabi ka dawa kiya
    [[VERIFIED]] ...      host ne khud jaanch bhi ki
    [[FAIL: wajah]] ...   nakami, wajah chhote alfaaz me
Tag NA hona = UNKNOWN — kamyabi KABHI farz nahi hoti.

Ye module teeno taraf istemal hota hai (host assistant_app,
live_mode ka watchdog, margus_agent ka verify) — tag ki
zubaan ek hi jagah band hai taake naap aur rok nah jhagre.
Pure stdlib, halka — margus_danger.py ki tarah.
"""

import re

_TAG_RE = re.compile(
    r"^\s*\[\[(OK|VERIFIED|FAIL)(?::\s*([^\]]{0,120}))?\]\]\s*")


def parse_tag(result):
    """Natije se tag parho -> (state, wajah, saaf_text).

    state: "ok" | "verified" | "fail" | "unknown".
    Tag sirf string ke AAGHAZ me qabool hai (pehle whitespace
    ke baad). Beech me ayi tag-jaisi shakal (model ne dohrayi
    ho, ya kisi file ke matan me ho) tag NAHI mani jati.
    """
    if not result:
        return ("unknown", "", result or "")
    m = _TAG_RE.match(str(result))
    if not m:
        return ("unknown", "", str(result))
    kind, wajah = m.group(1), (m.group(2) or "").strip()
    saaf = str(result)[m.end():]
    if kind == "OK":
        return ("ok", "", saaf)
    if kind == "VERIFIED":
        return ("verified", wajah, saaf)
    return ("fail", wajah, saaf)


def tag_ok(text):
    return "[[OK]] " + str(text)


def tag_verified(text):
    return "[[VERIFIED]] " + str(text)


def tag_fail(text, wajah):
    w = (str(wajah or "fail") or "fail")[:120]
    return "[[FAIL: " + w + "]] " + str(text)


# ---- Dawa (claim) ki fehrist — W2-3 watchdog ke liye ----
# Boli hue takmeel ke dawe: ye alfaaz kisi BHI tool ke
# kamyab natije ke baghair ayen to shak banta hai. Fehrist
# jaan bojh kar zara sakht hai; jhooti pakar ki saza sirf
# correction + log hai, jawab rokna nahi.
CLAIM_WORDS = [
    "ho gaya", "ho gayi", "ho gaye", "ho chuka", "ho chuki",
    "kar diya", "kar di", "kar diye",
    "bhej diya", "bhej di", "bheja gaya",
    "laga diya", "laga di", "laga gaya",
    "khol diya", "khol di", "khol diya hai",
    "band kar diya", "band ho gaya",
    "delete kar diya", "delete ho gaya",
    "save kar diya", "save ho gaya",
    "bana diya", "bana di", "ban gaya", "ban gayi",
    "install ho gaya", "download ho gaya", "download kar diya",
    "upload ho gaya", "set kar diya", "set ho gaya",
    "done", "sent", "deleted", "saved", "installed",
    "removed", "completed", "created", "opened",
    "chal gaya", "bhej di", "bhej diya hai",
    "pehle se ho gaya",
    # Devanagari shakal (transcription aksar isi me ata hai)
    "हो गया", "हो गई", "हो चुका", "कर दिया", "कर दी",
    "भेज दिया", "भेज दी", "खोल दिया", "लगा दिया",
    "डिलीट कर दिया", "बना दिया", "बन गया", "सेट कर दिया",
    "सेव कर दिया", "बंद कर दिया", "हट गया", "मिट गया",
]

# Dawa wale jumle me ye alfaaz hon to dawa NAHI mana jata
# (sawal, mashwara, mustaqbil, kahani ki bandishen).
_CLAIM_NEG = [
    "ho jayega", "ho jaye ga", "kar dunga", "kar dun ga",
    "kar sakta", "kar sakti", "chahiye", "kar dun?",
    "karun?", "karoon?", "kya main", "agar ", "to ho",
    "nahi hua", "nahi ho saka", "nahi ho paya", "nahi hoga",
    "na ho saka", "could not", "failed", "not done",
    "karne wala", "karne wali",
]


def _squash(text):
    """Chhote haroof + script ke nishan saaf + whitespace ek."""
    t = str(text or "").lower()
    # Sirf aam punctuation hatao - Devanagari/Urdu ke combining
    # nishan (matra waghera) \w me nahi ate, unhe kaatna lafz
    # tor deta hai ("हो" -> "ह "). Is liye fehrist band hai.
    for ch in ".,!?;:\"'()[]{}<>|/\\-_=+*#@~`":
        t = t.replace(ch, " ")
    return re.sub(r"\s+", " ", t).strip()


def has_claim(text):
    """Text me takmeel ka dawa hai? (watchdog ka naap)"""
    t = " " + _squash(text) + " "
    for neg in _CLAIM_NEG:
        if (" " + neg) in t or (neg + " ") in t:
            # inkaar/mustaqbil wale jumle dawa nahi
            if any((" " + w + " ") in t or (" " + w) in t
                   for w in CLAIM_WORDS):
                return False
    for w in CLAIM_WORDS:
        if (" " + w + " ") in t or (" " + w) in t or (w + " ") in t:
            return True
    return False
