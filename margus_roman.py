"""ROMAN (2026-12-08, User: "chat me jo bolta hun wo theek likha ho - ya pure
Urdu ya Roman, koi doosri zubaan nahi").

Gemini ki transcription kabhi Hindi (Devanagari), Bengali, Gurmukhi ya Gujarati
script me likh deti hai. Ye sab ek hi tarteeb (ISCII) wale blocks hain, to sab ko
Devanagari par la kar Roman Urdu me badalte hain. Urdu (Arabic) script waisi hi
rehti hai - User ne pure Urdu ko theek kaha hai.
"""
import re

_BLOCKS = (0x0900, 0x0980, 0x0A00, 0x0A80)   # Devanagari, Bengali, Gurmukhi, Gujarati

_CONS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n", "च": "ch", "छ": "chh",
    "ज": "j", "झ": "jh", "ञ": "n", "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh",
    "ण": "n", "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n", "ऩ": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r",
    "ऱ": "r", "ल": "l", "ळ": "l", "व": "w", "श": "sh", "ष": "sh", "स": "s",
    "ह": "h", "क़": "q", "ख़": "kh", "ग़": "gh", "ज़": "z", "ड़": "r", "ढ़": "rh",
    "फ़": "f", "य़": "y",
}
_NUKTA = {"क": "q", "ख": "kh", "ग": "gh", "ज": "z", "ड": "r", "ढ": "rh", "फ": "f"}
_VOW = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo", "ऋ": "ri",
    "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऑ": "o", "ऍ": "e", "ऎ": "e", "ऒ": "o",
}
_MATRA = {
    "ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo", "ृ": "ri", "े": "e",
    "ै": "ai", "ो": "o", "ौ": "au", "ॉ": "o", "ॅ": "e", "ॆ": "e", "ॊ": "o",
}
_VIRAMA, _NUK = "्", "़"
_NASAL = {"ं": "n", "ँ": "n", "ः": "h", "॰": "n"}   # + Gurmukhi tippi
_DIGITS = {chr(0x0966 + i): str(i) for i in range(10)}
_SPECIAL = {"ৎ": "t", "।": ".", "॥": "."}     # Bengali khanda-ta, danda


def _to_deva(ch):
    cp = ord(ch)
    for b in _BLOCKS[1:]:
        if b <= cp < b + 0x80:
            return chr(cp - b + 0x0900)
    return ch


def _is_indic(ch):
    cp = ord(ch)
    return any(b <= cp < b + 0x80 for b in _BLOCKS)


def _word(w):
    """Ek Indic lafz -> Roman. Syllables: [consonant, vowel, inherent?]."""
    w = "".join(_SPECIAL.get(c, _to_deva(c)) for c in w)
    syl = []          # each: [cons, vowel, inherent]
    i = 0
    while i < len(w):
        c = w[i]
        nxt = w[i + 1] if i + 1 < len(w) else ""
        if c in _CONS:
            cons = _CONS[c]
            if nxt == _NUK:
                cons = _NUKTA.get(c, cons)
                i += 1
                nxt = w[i + 1] if i + 1 < len(w) else ""
            if nxt == _VIRAMA:
                syl.append([cons, "", False])
                i += 2
                continue
            if nxt in _MATRA:
                syl.append([cons, _MATRA[nxt], False])
                i += 2
                continue
            syl.append([cons, "a", True])
        elif c in _VOW:
            syl.append(["", _VOW[c], False])
        elif c in _MATRA:                  # akela matra
            syl.append(["", _MATRA[c], False])
        elif c in _NASAL:
            if syl:
                syl[-1].append(_NASAL[c])
            else:
                syl.append(["", "", False, _NASAL[c]])
        elif c in _DIGITS:
            syl.append([_DIGITS[c], "", False])
        elif c in (_NUK, _VIRAMA, "ॱ"):          # ॱ = Gurmukhi addak
            pass
        else:
            syl.append([c, "", False])
        i += 1
    n = len(syl)
    # schwa hatao: aakhri inherent 'a' (lafz ek harf se lamba ho), phir beech wale
    if n > 1 and syl[-1][2] and len(syl[-1]) == 3:
        syl[-1][1] = ""
    for k in range(1, n - 1):
        if syl[k][2] and len(syl[k]) == 3 and syl[k - 1][1] and syl[k + 1][1] \
                and syl[k + 1][0]:
            syl[k][1] = ""
    out = []
    for k, s in enumerate(syl):
        nas = s[3] if len(s) > 3 else ""
        if nas == "n" and k + 1 < n and syl[k + 1][0][:1] in ("p", "b", "m"):
            nas = "m"
        out.append(s[0] + s[1] + nas)
    r = "".join(out)
    # Roman Urdu ki aam shakal: aakhir me aa->a, ee->i, oo->u ; een->in, oon->un
    r = re.sub(r"ph$", "f", r)                      # sirph -> sirf, saaph -> saaf
    r = re.sub(r"aa$", "a", r)
    r = re.sub(r"ee(n?)$", r"i\1", r)
    r = re.sub(r"oo(n?)$", r"u\1", r)
    return r


_RUN = re.compile(r"[ऀ-૿]+")

# 2026-12-09 (User: "chat me Roman sahi nahi"): Hindi script se bane lafz -> aam Roman Urdu /
# asal angrezi lafz. Sirf Indic se bane lafzon par lagta hai - User ka angrezi text waisa hi.
_POST = {
    "men": "mein", "main": "main", "a": "aa", "aaega": "aayega", "jaaega": "jaayega", "jaaenge": "jaayenge",
    "aaenge": "aayenge", "kiya": "kiya", "lie": "liye", "chaahie": "chahiye", "chaahiye": "chahiye",
    "waalaa": "wala", "waalee": "wali", "waale": "wale", "waala": "wala", "waali": "wali", "aawaaz": "awaaz",
    "aawaj": "awaaz", "aawaaj": "awaaz", "saaree": "saari", "saare": "saare", "kyon": "kyun", "kyoon": "kyun",
    "naheen": "nahi", "nahin": "nahi", "nahee": "nahi", "haan": "haan", "theek": "theek", "achchha": "acha",
    "achchhaa": "acha", "achchhee": "achi", "achchhe": "ache", "bahut": "bohat", "bahot": "bohat", "yah": "ye",
    "vah": "woh", "wah": "woh", "ve": "woh", "kaam": "kaam", "maamla": "maamla", "baakee": "baqi", "baaki": "baqi",
    "sekand": "second", "sekind": "second", "riekshan": "reaction", "riekshn": "reaction", "rieekshan": "reaction",
    "jemini": "Gemini", "jemeenee": "Gemini", "jemaini": "Gemini", "bildaap": "buildup", "bild": "build",
    "faail": "file", "faal": "file", "fail": "file", "folder": "folder", "deesk": "desk", "deskatop": "desktop",
    "desktop": "desktop", "laipatop": "laptop", "laiptop": "laptop", "lapatop": "laptop", "kampyootar": "computer",
    "kampyutar": "computer", "mobaail": "mobile", "fon": "phone", "phon": "phone", "eep": "app", "aip": "app",
    "aipp": "app", "skreen": "screen", "sakreen": "screen", "isakreen": "screen", "iskreen": "screen",
    "vaatsaip": "WhatsApp", "vhaatsaip": "WhatsApp", "whaatsaip": "WhatsApp", "yootyoob": "YouTube",
    "yootyub": "YouTube", "gugal": "Google", "googal": "Google", "mesej": "message", "maisej": "message",
    "meseg": "message", "vaaees": "voice", "vois": "voice", "voice": "voice", "imoshans": "emotions",
    "imoshan": "emotion", "imoshns": "emotions", "letensee": "latency", "leitensee": "latency",
    "speed": "speed", "speed": "speed", "speed": "speed", "spid": "speed", "chait": "chat", "chaat": "chat",
    "romn": "Roman", "roman": "Roman", "eyaai": "AI", "eaai": "AI", "aaee": "AI", "saivar": "server",
    "sarvar": "server", "intarnet": "internet", "baitaree": "battery", "baitree": "battery", "chaarjar": "charger",
    "taim": "time", "minat": "minute", "ghanta": "ghanta", "test": "test", "testing": "testing", "taisting": "testing",
    "apadet": "update", "apdet": "update", "daunalod": "download", "daaunalod": "download", "aplod": "upload",
    "aapalod": "upload", "setting": "setting", "setings": "settings", "seting": "setting", "prablam": "problem",
    "problam": "problem", "sistam": "system", "sistem": "system", "modal": "model", "kairaktar": "character",
    "kairektar": "character", "deveilapament": "development", "teem": "team", "projekt": "project",
    "praujekt": "project", "chainal": "channel", "veediyo": "video", "vidiyo": "video", "phoTo": "photo",
    "foto": "photo", "lingk": "link", "link": "link", "iemel": "email", "eemel": "email", "notification": "notification",
    "ok": "OK", "oke": "OK", "okay": "OK", "sorry": "sorry", "thainks": "thanks", "thaiks": "thanks",
}


_POST.update({"helo": "hello", "hailo": "hello", "bebee": "baby", "mainne": "maine", "profaail": "profile",
              "pleez": "please", "thaink": "thank", "skrin": "screen", "skreen": "screen", "whaatsaaip": "WhatsApp", "vhaatsaaip": "WhatsApp",
              "whaatsaip": "WhatsApp", "vaatsaaip": "WhatsApp", "aip": "app", "laip": "lap"})


def _post(w):
    core = w.rstrip(".,?!;:")
    tail = w[len(core):]
    return _POST.get(core.lower(), core) + tail


def romanize(text):
    """Text me jahan bhi Indic script ho use Roman Urdu kar do; baqi waisa hi."""
    if not text or not _RUN.search(text):
        return text
    out = _RUN.sub(lambda m: _post(_word(m.group(0))), text)
    for rx, nm in _NAMES:
        out = rx.sub(nm, out)
    return out


_NAMES = ((re.compile(r"\b(?:a?naa?di?ya|anaadia|a?naa?deea?h?)\b", re.I), "Anadia"),
          (re.compile(r"\bmaa?rg[au]s\b", re.I), "Margus"),
          (re.compile(r"\banaas\b", re.I), "User"))


# ---------------- Urdu (Arabic) script -> Roman (2026-12-08) ----------------
# User ki ek hi baat me Hindi + Urdu script mil jati thi. Sab Roman: pehle lughat
# (aam lafz), warna harf-ba-harf andaza.
_UR_WORDS = {
    "ہے": "hai", "ہے۔": "hai.", "ہیں": "hain", "ہیں۔": "hain.", "میں": "main", "یہ": "ye",
    "وہ": "woh", "نا": "na", "نہ": "na", "کر": "kar", "نے": "ne", "تو": "to", "پہ": "pe",
    "کو": "ko", "جو": "jo", "سے": "se", "کے": "ke", "کی": "ki", "کا": "ka", "نہیں": "nahi",
    "اس": "is", "ان": "un", "اور": "aur", "تم": "tum", "کہ": "ke", "ایک": "ek", "ہوں": "hun",
    "اب": "ab", "جان": "jaan", "کیا": "kya", "رہا": "raha", "رہی": "rahi", "رہے": "rahe",
    "بھی": "bhi", "یا": "ya", "ہی": "hi", "دوست": "dost", "پر": "par", "جی": "ji", "تھا": "tha",
    "تھی": "thi", "تھے": "the", "ہو": "ho", "ہم": "hum", "خود": "khud", "دیکھ": "dekh",
    "پڑھ": "parh", "یہاں": "yahan", "وہاں": "wahan", "ہاں": "haan", "بول": "bol", "دیا": "diya",
    "دی": "di", "مجھے": "mujhe", "تجھے": "tujhe", "لو": "lo", "ہوا": "hua", "ہوئی": "hui",
    "دو": "do", "کوئی": "koi", "یار": "yaar", "میرا": "mera", "میری": "meri", "میرے": "mere",
    "گا": "ga", "گی": "gi", "گے": "ge", "بنا": "bana", "کام": "kaam", "والا": "wala",
    "والے": "wale", "والی": "wali", "اسے": "use", "کہا": "kaha", "ٹھیک": "theek", "جس": "jis",
    "اپنی": "apni", "اپنے": "apne", "اپنا": "apna", "ارے": "arre", "ہوتا": "hota",
    "بات": "baat", "کرتا": "karta", "کرتی": "karti", "کرتے": "karte", "کچھ": "kuch",
    "کرو": "karo", "کرو۔": "karo.", "نام": "naam", "بار": "baar", "نظر": "nazar",
    "بھائی": "bhai", "کرے": "kare", "کہیں": "kahin", "کل": "kal", "یعنی": "yani", "جب": "jab",
    "دل": "dil", "گیا": "gaya", "گئی": "gayi", "گئے": "gaye", "نیا": "naya", "نئی": "nayi",
    "کرنا": "karna", "کرنے": "karne", "دوبارہ": "dobara", "چیک": "check", "اوپن": "open",
    "بتا": "bata", "بتاؤ": "batao", "پھر": "phir", "شروع": "shuru", "سکرین": "screen",
    "فیل": "fail", "لیے": "liye", "لئے": "liye", "تیرے": "tere", "تیرا": "tera", "ہر": "har",
    "ملا": "mila", "سنا": "suna", "وعلیکم": "walaikum", "السلام": "assalam", "ہاتھ": "haath",
    "طرف": "taraf", "کیوں": "kyun", "بند": "band", "کھول": "khol", "کھولو": "kholo",
    "دنوں": "dinon", "مبارک": "mubarak", "جانی": "jaani", "ساری": "saari", "زندگی": "zindagi",
    "انتظار": "intezaar", "ہمیں": "hamein", "کہاں": "kahan", "کھلا": "khula", "جاؤ": "jao",
    "بھیج": "bhej", "بھیجو": "bhejo", "بھیجا": "bheja", "کس": "kis", "کون": "kaun",
    "ذرا": "zara", "لیکن": "lekin", "بڑا": "bara", "پتہ": "pata", "تاکہ": "taake",
    "نمبر": "number", "وجہ": "wajah", "چار": "chaar", "ٹائم": "time", "لیپ": "lap",
    "ٹاپ": "top", "لیپٹاپ": "laptop", "سکتا": "sakta", "سکتی": "sakti", "سکتے": "sakte",
    "اچھا": "acha", "اچھی": "achi", "چلو": "chalo", "چل": "chal", "لگا": "laga", "لگ": "lag",
    "مسئلہ": "masla", "آپ": "aap", "آج": "aaj", "آ": "aa", "آؤ": "aao", "اگر": "agar",
    "مگر": "magar", "سب": "sab", "بس": "bas", "ابھی": "abhi", "کبھی": "kabhi", "سہی": "sahi",
    "غلط": "ghalat", "شکریہ": "shukriya", "مارگس": "Margus", "انادیا": "Anadia",
    "نادیہ": "Anadia", "انس": "Anas", "ناديه": "Anadia", "سنو": "suno", "دیکھو": "dekho",
    "بولو": "bolo", "لکھو": "likho", "لکھ": "likh", "جیسے": "jaise", "ویسے": "waise",
    "کیسے": "kaise", "کیسا": "kaisa", "کیسی": "kaisi", "پاس": "paas", "ساتھ": "saath",
    "بعد": "baad", "پہلے": "pehle", "زیادہ": "zyada", "تھوڑا": "thora", "بہت": "bohat",
    "بہُت": "bohat", "وقت": "waqt", "دن": "din", "رات": "raat", "صبح": "subah", "شام": "shaam",
    "ہوگا": "hoga", "ہوگی": "hogi", "رکھو": "rakho", "دیکھا": "dekha", "سمجھ": "samajh",
}
# 2026-12-23: badi lughat (English lafz Urdu likhai me + aam bol-chaal) - margus_roman_lex.py
try:
    import margus_roman_lex as _lex
    for _k, _v in _lex.words().items():
        if " " not in _k:
            _UR_WORDS.setdefault(_k, _v)
    _UR_PHRASES = _lex.phrases()
except Exception:
    _UR_PHRASES = []

_UR_CH = {
    "ا": "a", "آ": "aa", "أ": "a", "ب": "b", "پ": "p", "ت": "t", "ٹ": "t", "ث": "s", "ج": "j",
    "چ": "ch", "ح": "h", "خ": "kh", "د": "d", "ڈ": "d", "ذ": "z", "ر": "r", "ڑ": "r", "ز": "z",
    "ژ": "zh", "س": "s", "ش": "sh", "ص": "s", "ض": "z", "ط": "t", "ظ": "z", "ع": "", "غ": "gh",
    "ف": "f", "ق": "q", "ک": "k", "ك": "k", "گ": "g", "ل": "l", "م": "m", "ن": "n", "ں": "n",
    "و": "o", "ہ": "h", "ه": "h", "ۃ": "t", "ھ": "h", "ی": "i", "ي": "i", "ى": "i", "ے": "e",
    "ۓ": "e", "ئ": "", "ؤ": "o", "ء": "", "ة": "t",
}
_UR_VOW = set("اآأویيىےۓؤ")
_UR_PUNCT = {"۔": ".", "،": ",", "؟": "?", "؛": ";"}
_UR_DIACRITIC = re.compile("[\u064B-\u065F\u0670]")


def _ur_word(w):
    tail = ""
    while w and w[-1] in _UR_PUNCT:
        tail = _UR_PUNCT[w[-1]] + tail
        w = w[:-1]
    w = _UR_DIACRITIC.sub("", w)
    if not w:
        return tail
    if w in _UR_WORDS:
        return _UR_WORDS[w] + tail
    out = []
    n = len(w)
    for i, c in enumerate(w):
        prev, nxt = (w[i - 1] if i else ""), (w[i + 1] if i + 1 < n else "")
        if c == "ھ":                                   # aspirate: bh, ph, kh ...
            out.append("h")
            continue
        if c == "و":
            out.append("w" if i == 0 or nxt in _UR_VOW else ("o" if i == n - 1 else "o"))
            continue
        if c in "یيى":
            if i > 0 and nxt == "ں" and i + 2 == n:          # baatein, cheezein, hain
                out.append("ei")
                continue
            out.append("y" if i == 0 else ("i" if i == n - 1 else "ee"))
            continue
        if c in "ہه" and i == n - 1 and i > 0:       # aakhri choti he = 'a'
            out.append("a")
            continue
        if c == "ا" and i > 0:
            out.append("a" if i == n - 1 else "aa")
            continue
        r = _UR_CH.get(c, "")
        out.append(r)
        # short vowel ka andaza: lafz ke shuru wale do consonants ke beech 'a'
        if r and c not in _UR_VOW and nxt and nxt not in _UR_VOW and nxt != "ھ" \
                and (i == 0) and nxt not in "ںہ":
            out.append("a")
    return "".join(out) + tail


_UR_RUN = re.compile(r"[\u0600-\u06FF\u0750-\u077F]+")
# Na Roman, na Urdu, na Hindi - Chinese, Korean, Japanese, Malayalam, Sinhala, Hebrew...
_JUNK = re.compile(r"[\u0590-\u05FF\u0B00-\u0DFF\u3040-\u30FF\u3400-\u9FFF\uAC00-\uD7AF\u3000-\u303F"
                   r"\u0400-\u04FF\u0E00-\u0E7F\u1E00-\u1EFF\u0300-\u036F]+")   # + Cyrillic, Thai, Vietnamese (shor)


def to_roman(text):
    """Chat ke liye: har script Roman Urdu me; ajeeb scriptein hata do."""
    if not text:
        return text
    t = romanize(text)
    if _UR_RUN.search(t):
        t = _UR_DIACRITIC.sub("", t)
        for _ph, _ro in _UR_PHRASES:                  # "لیپ ٹاپ" -> laptop (lafz-ba-lafz se pehle)
            if _ph in t:
                t = re.sub(r"(?<![\u0600-\u06FF])" + re.escape(_ph) + r"(?![\u0600-\u06FF])", _ro, t)
        t = _UR_RUN.sub(lambda m: _ur_word(m.group(0)), t)
        for rx, nm in _NAMES:
            t = rx.sub(nm, t)
    # Roman Urdu me accent nahi hote - aise lafz shor ki ghalat zabaan (Vietnamese waghera) hain
    t = re.sub(r"\S*[À-ɏḀ-ỿ]\S*", "", t)
    t = _JUNK.sub("", t)
    return t


if __name__ == "__main__":
    for t in ("मैं ठीक हूँ, तुम कैसे हो?", "एकदम mast", "একদম ঠিক আছে", "करता हूँ",
              "क्या हाल है", "नहीं यार", "ज़रूर, कल मिलते हैं", "अनादिया", "मार्गस",
              "मुझे कैलकुलेटर खोल दो", "ਮੈਂ ਠੀਕ ਹਾਂ"):
        print(t, "->", to_roman(t))
    for t in ("ارے! میں ہوں مارگس, تمہارا جوشیلا دوست! انادیا جو ہے woh ek warm", "یہ اچھا ہے کہ تم نے کر دیا۔",
              "مسئلہ حل ہو گیا", "دوبارہ سکرین چیک کرو۔", "剧板 ok 거지 theek", "शुक्रिया नادیہ"):
        print(t, "->", to_roman(t))
