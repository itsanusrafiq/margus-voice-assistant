"""Urdu-script spellings -> Roman (2026-12-23).

User ki asal baatein (live log) dekh kar: Gemini English lafz Urdu script me likhta hai ("اسکرین",
"کلاؤڈ", "رائٹ سائیڈ") aur harf-ba-harf Roman me wo bigar jate the ("askreen", "kalaaod", "raat
saaeed"). Yahan har aam lafz ki aam spellings -> sahi Roman. margus_roman._UR_WORDS me jurta hai.
"""

# English lafz jo Urdu likhai me aate hain: roman -> spellings
_EN = {
    "screen": "اسکرین سکرین اسکرين", "full": "فل فُل", "check": "چیک چيک", "card": "کارڈ کاڑڈ",
    "Claude": "کلاؤڈ کلاڈ کلاوڈ کلوڈ کلاد", "computer": "کمپیوٹر کمپیوٹرز کمپيوٹر", "use": "یوز یوس",
    "right": "رائٹ رایٹ", "left": "لیفٹ", "side": "سائیڈ سایڈ سائڈ", "mic": "مائک مائیک مایک",
    "mini": "منی", "mode": "موڈ", "avatar": "اواٹار ایواٹار اوتار", "hello": "ہیلو ہیلّو", "hi": "ہائے",
    "bye": "بائے", "OK": "اوکے اوکی", "okay": "اوکے", "sorry": "سوری", "thanks": "تھینکس", "please": "پلیز",
    "window": "ونڈو ونڈوز", "windows": "ونڈوز", "button": "بٹن", "mouse": "ماؤس ماوس", "keyboard": "کی_بورڈ کیبورڈ",
    "click": "کلک", "type": "ٹائپ", "copy": "کاپی", "paste": "پیسٹ", "delete": "ڈیلیٹ", "save": "سیو",
    "file": "فائل", "files": "فائلز", "folder": "فولڈر", "desktop": "ڈیسک_ٹاپ ڈیسکٹاپ", "laptop": "لیپ_ٹاپ لیپٹاپ",
    "app": "ایپ ایپّ", "apps": "ایپس", "software": "سافٹ_ویئر سافٹویئر", "setting": "سیٹنگ", "settings": "سیٹنگز سیٹنگس",
    "update": "اپڈیٹ اپ_ڈیٹ", "download": "ڈاؤنلوڈ ڈاؤن_لوڈ ڈاونلوڈ", "upload": "اپلوڈ اپ_لوڈ",
    "install": "انسٹال", "open": "اوپن", "close": "کلوز", "start": "اسٹارٹ سٹارٹ", "stop": "اسٹاپ سٹاپ",
    "play": "پلے", "pause": "پاز", "next": "نیکسٹ", "back": "بیک", "volume": "والیوم", "sound": "ساؤنڈ",
    "video": "ویڈیو وڈیو", "photo": "فوٹو", "picture": "پکچر", "camera": "کیمرہ کیمرا", "battery": "بیٹری",
    "charger": "چارجر", "charging": "چارجنگ", "internet": "انٹرنیٹ", "wifi": "وائی_فائی وائیفائی", "Bluetooth": "بلوٹوتھ",
    "phone": "فون", "mobile": "موبائل", "message": "میسج میسیج", "messages": "میسجز", "call": "کال", "email": "ای_میل ایمیل",
    "WhatsApp": "واٹس_ایپ واٹساپ وٹس_ایپ واٹس_اپ", "YouTube": "یوٹیوب یو_ٹیوب", "Google": "گوگل",
    "Chrome": "کروم", "browser": "براؤزر براوزر", "link": "لنک", "website": "ویب_سائٹ ویبسائٹ", "online": "آن_لائن",
    "offline": "آف_لائن", "channel": "چینل", "post": "پوسٹ", "comment": "کمنٹ", "like": "لائک", "share": "شیئر",
    "project": "پروجیکٹ پراجیکٹ", "code": "کوڈ", "coding": "کوڈنگ", "test": "ٹیسٹ", "testing": "ٹیسٹنگ",
    "problem": "پرابلم", "issue": "ایشو", "error": "ایرر", "bug": "بگ", "system": "سسٹم", "model": "ماڈل",
    "voice": "وائس", "character": "کریکٹر کیریکٹر", "mute": "میوٹ", "unmute": "ان_میوٹ",
    "tab": "ٹیب", "page": "پیج", "home": "ہوم", "chat": "چیٹ", "note": "نوٹ", "notes": "نوٹس", "list": "لسٹ",
    "reminder": "ریمائنڈر", "alarm": "الارم", "timer": "ٹائمر", "minute": "منٹ", "minutes": "منٹس", "second": "سیکنڈ",
    "hour": "آور", "time": "ٹائم", "date": "ڈیٹ", "today": "ٹوڈے", "plan": "پلان", "task": "ٹاسک", "job": "جاب",
    "jobs": "جابز", "agent": "ایجنٹ", "AI": "اے_آئی", "Gemini": "جیمنی جیمینی", "server": "سرور",
    "password": "پاس_ورڈ پاسورڈ", "login": "لاگ_ان لاگن", "account": "اکاؤنٹ", "PC": "پی_سی", "USB": "یو_ایس_بی",
    "speaker": "اسپیکر سپیکر", "headphone": "ہیڈفون ہیڈ_فون", "brightness": "برائٹنس", "shutdown": "شٹ_ڈاؤن",
    "restart": "ری_اسٹارٹ ری_سٹارٹ", "lock": "لاک", "sleep": "سلیپ", "control": "کنٹرول", "plot": "پلاٹ",
    "report": "رپورٹ", "feature": "فیچر", "features": "فیچرز", "option": "آپشن", "options": "آپشنز",
    "version": "ورژن", "release": "ریلیز", "logo": "لوگو", "icon": "آئیکن آئیکون", "taskbar": "ٹاسک_بار",
    "shortcut": "شارٹ_کٹ", "GitHub": "گٹ_ہب گیٹ_ہب", "free": "فری", "public": "پبلک", "user": "یوزر", "users": "یوزرز",
    "baby": "بے_بی", "point": "پوائنٹ", "music": "میوزک", "song": "سانگ", "game": "گیم", "movie": "مووی",
    "drama": "ڈرامہ",
    "profile": "پروفائل پروفائیل", "profiles": "پروفائلز پروفائلیں", "contributor": "کنٹریبیوٹر کانٹریبیوٹر کونٹریبیوٹر",
    "remove": "ریموو ریمو", "installer": "انسٹالر", "change": "چینج", "changes": "چینجز چینجیز", "text": "ٹیکسٹ",
    "Margus": "مارکس مارگس مارگز", "next time": "نیکسٹ_ٹائم", "full screen": "فل_سکرین فل_اسکرین", "code": "کوڈ",
    "Claude Code": "کلاڈ_کوڈ کلاؤڈ_کوڈ", "repo": "ریپو", "commit": "کمٹ", "push": "پش", "draft": "ڈرافٹ", "episode": "ایپیسوڈ", "zoom": "زوم", "scroll": "اسکرول سکرول", "search": "سرچ",
}

# Aam Urdu/bol-chaal lafz jo harf-ba-harf ghalat bante the
_UR = {
    "teri": "تیری", "tera": "تیرا", "tere": "تیرے", "behan": "بہن", "aiwein": "ایویں ایوین", "aa": "ا آ",
    "aaya": "آیا ایا", "aayi": "آئی ائی", "aaye": "آئے ائے", "aao": "آؤ اؤ آو", "aate": "آتے",
    "aata": "آتا اتا", "aati": "آتی", "raha": "رہا", "rakho": "رکھو", "ruko": "رکو", "ruk": "رک", "pakori": "پکوڑی",
    "mere": "میرے", "kyun": "کیوں", "kab": "کب", "kitna": "کتنا", "kitni": "کتنی", "kitne": "کتنے", "batao": "بتاؤ",
    "dikhao": "دکھاؤ", "dikha": "دکھا", "lagao": "لگاؤ", "chalao": "چلاؤ", "chala": "چلا", "khulao": "کھلواؤ",
    "lagta": "لگتا", "lagti": "لگتی", "chahiye": "چاہیے چاہئے", "chahta": "چاہتا", "chahti": "چاہتی",
    "samjha": "سمجھا", "samjhi": "سمجھی", "suno": "سنو", "suna": "سنا", "suni": "سنی", "sun": "سن", "bolo": "بولو",
    "bola": "بولا", "boli": "بولی", "dekhna": "دیکھنا", "dekhta": "دیکھتا", "dekhti": "دیکھتی", "rahi": "رہی",
    "hamesha": "ہمیشہ", "shayad": "شاید", "zaroor": "ضرور", "bilkul": "بالکل", "achha": "اچھا",
    "pareshan": "پریشان", "khush": "خوش", "maaf": "معاف", "jaldi": "جلدی", "aahista": "آہستہ", "upar": "اوپر",
    "neeche": "نیچے", "andar": "اندر", "bahar": "باہر", "saamne": "سامنے", "peeche": "پیچھے", "wapas": "واپس",
    "dobara": "دوبارہ", "khatam": "ختم", "shuru": "شروع", "band": "بند", "khol": "کھول", "kholo": "کھولو",
    "bhejo": "بھیجو", "kardo": "کردو", "karo": "کرو", "karna": "کرنا", "kiya": "کیا",
    "kya": "کیا", "kaun": "کون", "kaise": "کیسے", "kahan": "کہاں", "yahan": "یہاں", "wahan": "وہاں", "abhi": "ابھی",
    "baad": "بعد", "pehle": "پہلے", "sab": "سب", "kuch": "کچھ", "koi": "کوئی", "zyada": "زیادہ", "kam": "کم",
    "bara": "بڑا", "bari": "بڑی", "chhota": "چھوٹا", "chhoti": "چھوٹی", "naya": "نیا", "purana": "پرانا",
    "purani": "پرانی", "awaaz": "آواز", "zabaan": "زبان", "matlab": "مطلب", "masla": "مسئلہ مسلہ", "wala": "والا",
    "galat": "غلط", "sahi": "صحیح سہی", "mushkil": "مشکل", "asaan": "آسان", "bhai": "بھائی", "yaar": "یار",
    "jaani": "جانی", "Allah": "اللہ", "inshallah": "ان_شاء_اللہ انشاءاللہ", "mashallah": "ماشاءاللہ",
    "salam": "سلام", "aap": "آپ", "aaj": "آج اج", "kal": "کل", "parson": "پرسوں",
    "subah": "صبح", "dopahar": "دوپہر", "shaam": "شام", "raat": "رات", "haan": "ہاں ہان", "nahi": "نہیں نہی",
    "mat": "مت", "na": "نا نہ",
    "behtar": "بہتر", "behtari": "بہتری", "likha": "لکھا", "likhi": "لکھی", "likhe": "لکھے", "wohi": "وہی", "yehi": "یہی",
    "poori": "پوری", "poora": "پورا", "poore": "پورے", "baatein": "باتیں", "aa rahi": "ارہی آرہی", "aa raha": "ارہا آرہا",
    "aa rahe": "ارہے آرہے", "poochhna": "پوچھنا", "poochho": "پوچھو", "poochh": "پوچھ", "poochha": "پوچھا", "logon": "لوگوں",
    "log": "لوگ", "cheez": "چیز", "cheezein": "چیزیں", "tareeqa": "طریقہ", "tareeqe": "طریقے", "hamein": "ہمیں",
    "tumhein": "تمہیں", "unhein": "انہیں", "usko": "اسکو", "jaise": "جیسے", "phir se": "پھر_سے",
}


def words():
    out = {}
    for rom, sp in list(_EN.items()) + list(_UR.items()):
        for s in sp.split():
            out.setdefault(s.replace("_", " "), rom)
    return out


def phrases():
    """Do-lafzi spellings (lambi pehle) - lafz-ba-lafz se pehle badlo."""
    return sorted(((k, v) for k, v in words().items() if " " in k), key=lambda kv: -len(kv[0]))
