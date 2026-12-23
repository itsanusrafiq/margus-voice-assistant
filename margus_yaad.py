"""MARGUS YAAD-RAKHWALA (2026-12-10) - yaad ka bharosa.

Teen kaam, sab bina AI ke (tez, muft, laptop par):
  1. ASAL JUMLE KI TASDEEQ (quote gate): raat ka khulasa / Hermes / reflect jo naya fact banaye,
     us ke sath User ka asal jumla ho, aur wo jumla waqai User ki kisi baat me mile - spelling
     (acha/achha/accha), script (Hindi/Urdu/Roman) ya chhote lafz badal jayen to bhi. Na mile = radd.
     Margus kabhi "User ne kaha tha" gharh na sake.
  2. DO-ZABANI LUGHAT: ek cheez ke kai naam (tankhwa = salary = تنخواہ = तनख्वाह). Sawal me ek ho to
     baqi bhi dhoondo. Sirf ek-matlab lafz - do matlab wale lafz (hafta = week / Saturday) nahi.
  3. YAQEEN KI HALAT: sawal ke kaam ke lafz natije me kitne mile -> "pakka" / "shayad" / "nahi".
     Anadia "shayad" par kehti hai "shayad aap ne kaha tha…", gharti nahi.
  + Rozana backup (7 din / 4 hafte / 3 mahine) - yaad kabhi na khoye.
"""
import re
import shutil
import time
import unicodedata
from datetime import date
from pathlib import Path

# ---------------- lughat (har group = ek cheez) ----------------
_GROUPS = [
    "tankhwa tankhwah tankha salary pay تنخواہ तनख्वाह",
    "itwar itvaar sunday اتوار रविवार", "peer somwar monday پیر सोमवार", "mangal tuesday منگل मंगल",
    "budh wednesday بدھ बुध", "jumerat thursday جمعرات गुरुवार", "juma jummah friday جمعہ शुक्रवार",
    "dawai dawa medicine medicines tablet goli دوائی दवाई", "doctor daktar hakeem ڈاکٹر डॉक्टर",
    "hospital haspatal aspatal ہسپتال अस्पताल", "bijli light electricity بجلی बिजली",
    "paani pani water پانی पानी", "khana khaana food lunch dinner کھانا खाना",
    "chai tea چائے चाय", "ghar home house گھر घर", "daftar office دفتر दफ्तर",
    "dukaan dukan shop store دکان दुकान", "gari gaadi car گاڑی गाड़ी", "bike motorcycle moto بائیک",
    "kiraya rent کرایہ किराया", "bill bil بل", "qarz karz loan udhaar udhar قرض उधार",
    "paise paisay money raqam رقم पैसे", "bank account khata بینک", "fees fee feesein فیس फीस",
    "imtihan imtehan exam test paper امتحان परीक्षा", "school iskool اسکول स्कूल",
    "university uni college jamia یونیورسٹی", "shaadi shadi wedding marriage شادی शादी",
    "biwi wife begum بیوی पत्नी", "shohar husband شوہر पति", "beta son بیٹا बेटा", "beti daughter بیٹی बेटी",
    "ammi ami maa mother mom امی माँ", "abbu abu baba father dad ابو पापा", "bhai brother بھائی भाई",
    "behen behan sister بہن बहन", "dost yaar friend دوست दोस्त", "birthday salgirah saalgirah سالگرہ",
    "meeting mulaqat mulaqaat ملاقات मीटिंग", "call phone fone کال फ़ोन", "message msg paigham پیغام संदेश",
    "video vidyo ویڈیو वीडियो", "channel chanal چینل", "drama dramah ڈرامہ नाटक",
    "laptop computer pc لیپ ٹاپ", "password pasword paswrd پاسورڈ", "subah morning صبح सुबह",
    "shaam evening شام शाम", "raat night رات रात", "kal tomorrow yesterday کل कल",
    "bimar beemar sick ill بیمار बीमार", "bukhar fever بخار बुखार", "sar dard headache سر درد",
    "kaam work job کام काम", "chutti leave holiday چھٹی छुट्टी", "safar travel trip سفر सफ़र",
    "tayyari tyari preparation تیاری तैयारी", "yaad reminder یاد याद",
]
_LEX = {}
for g in _GROUPS:
    words = g.split()
    for w in words:
        _LEX.setdefault(w.lower(), set()).update(x.lower() for x in words)


def _norm(w):
    """Roman Urdu ki spelling ek shakal me: achha/accha/acha -> acha, nahin/nahi -> nahi."""
    w = unicodedata.normalize("NFKD", w.lower())
    w = "".join(ch for ch in w if not unicodedata.combining(ch))
    w = re.sub(r"(.)\1+", r"\1", w)                     # dohre harf
    w = w.replace("chh", "ch").replace("kh", "k").replace("aa", "a").replace("ee", "i").replace("oo", "u")
    w = re.sub(r"(?<=\w)h\b", "", w)                    # aakhir ka h (nahin/nahi)
    w = re.sub(r"n\b", "", w) if len(w) > 4 else w      # nahin -> nahi
    return w


def expand(words):
    """Sawal ke lafz + lughat ke saathi (asal tarteeb pehle)."""
    out = list(words)
    for w in words:
        for s in sorted(_LEX.get(w.lower(), ())):
            if s not in out:
                out.append(s)
    return out[:24]


def _tokens(text):
    try:
        import margus_roman
        text = margus_roman.to_roman(str(text or ""))
    except Exception:
        text = str(text or "")
    return [_norm(w) for w in re.findall(r"[^\W_]+", text.lower()) if len(w) > 1]


_SMALL = {"ka", "ki", "ke", "ko", "se", "me", "mai", "hai", "ha", "he", "to", "na", "ye", "wo", "is", "us",
          "aur", "the", "a", "an", "of", "and", "or", "kya", "bhi", "par", "pe", "tha", "thi"}


def quote_found(quote, texts, need=0.75):
    """Ye jumla (ya us ka 75% kaam ka hissa) kisi EK baat me hai? Wapas (ok, behtareen_milaan)."""
    q = [t for t in _tokens(quote) if t not in _SMALL]
    if len(q) < 2:
        return False, 0.0
    best = 0.0
    for tx in texts:
        have = set(_tokens(tx))
        if not have:
            continue
        got = sum(1 for t in q if t in have) / len(q)
        best = max(best, got)
        if best >= need:
            return True, best
    return False, best


def gate_facts(facts, user_texts):
    """Raat ke khulase ke facts -> (manzoor, radd). Har fact {key, value, quote}."""
    ok, bad = [], []
    for f in facts or []:
        if not isinstance(f, dict):
            continue
        good, score = quote_found(f.get("quote", ""), user_texts)
        (ok if good else bad).append(dict(f, _milaan=round(score, 2)))
    return ok, bad


_ASK = {"kab", "kya", "kyaa", "kahan", "kaha", "kaun", "kon", "kitna", "kitni", "kitne", "kaise", "kesay", "kyun",
        "kyon", "when", "what", "where", "who", "how", "why", "which", "batao", "bataiye", "yaad", "pata", "tha", "thi"}


def certainty(query_words, found_texts):
    """'pakka' / 'shayad' / 'nahi' - sawal ke kaam ke lafz natije me kitne mile."""
    qw = [_norm(w) for w in query_words if len(w) > 2 and w.lower() not in _ASK]
    if not qw or not found_texts:
        return "nahi"
    have = set()
    for t in found_texts:
        have.update(_tokens(t))
    hit = 0
    for w in qw:
        alts = {_norm(x) for x in _LEX.get(w, ())} | {w}
        if alts & have:
            hit += 1
    share = hit / len(qw)
    return "pakka" if share >= 0.6 else ("shayad" if share > 0 else "nahi")


def backup(db_path, base_dir):
    """Rozana / hafta-war / mahana copy (7 / 4 / 3). Wapas: bani hui copy ka raasta ya ''."""
    try:
        db = Path(db_path)
        if not db.exists():
            return ""
        d = Path(base_dir) / "shared" / "memory-backups"
        d.mkdir(parents=True, exist_ok=True)
        today = date.today()
        name = f"daily-{today.isoformat()}.db"
        dst = d / name
        if not dst.exists():
            import sqlite3
            src = sqlite3.connect(str(db))
            out = sqlite3.connect(str(dst))
            with out:
                src.backup(out)          # chalti DB ki saaf copy (WAL ke sath bhi)
            src.close()
            out.close()
            if today.weekday() == 6:
                shutil.copy2(dst, d / f"weekly-{today.isoformat()}.db")
            if today.day == 1:
                shutil.copy2(dst, d / f"monthly-{today.isoformat()}.db")
        for kind, keep in (("daily", 7), ("weekly", 4), ("monthly", 3)):
            olds = sorted(d.glob(f"{kind}-*.db"))
            for p in olds[:-keep]:
                p.unlink()
        return str(dst)
    except Exception:
        return ""


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    texts = ["Anadia meri tankhwah har mahine 5 tareekh ko aati hai", "achha suno, mujhe chai bohat pasand hai"]
    for q, want in [("tankhwa har mahine 5 tarikh ko aati hai", True), ("mujhe acha chai pasand hai", True),
                    ("mujhe coffee pasand hai", False), ("User ki biwi ka naam Sara hai", False)]:
        print(q, "->", quote_found(q, texts), "chahiye", want)
    print(expand(["tankhwa", "itwar"]))
    print(certainty(["salary", "kab"], ["user:tankhwa - har mahine 5 tareekh"]),
          certainty(["salary", "bonus", "kab", "milta"], ["user:tankhwa 5 tareekh"]),
          certainty(["gari"], ["person:ali - dost"]))
