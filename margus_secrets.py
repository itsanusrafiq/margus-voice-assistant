"""MARGUS RAAZ-CHOWKIDAR (2026-12-10).

Margus ki yaad (turns, facts, diary, logs) me koi RAAZ kabhi disk tak na pahunche: password, OTP,
PIN, card, CNIC, IBAN, API key. Har likhayi se PEHLE `guard()` chalta hai aur raaz ki jagah
"[chhupa: <qism>]" likh deta hai.

Usool (Margus ka apna):
  * SABOOT ke baghair kuch nahi chhupta. Sirf hindse dekh kar nahi: card ka Luhn hisaab, IBAN ka
    mod-97, CNIC ki pakki shakl, key ka pehchana hua prefix, ya bilkul paas "otp / pin / password /
    code" jaisa lafz (Roman, Urdu, Hindi, English).
  * Phone number, tareekh, qeemat, saal, order number = jaiz yaadein. Inhein chhupana bug hai.
  * Kabhi crash nahi, kabhi atakna nahi: har regex ki hadd hai; ghalti ho to text waisa hi wapas.
  * Nishan ki shakl "[chhupa: otp]" PAKKI hai - purani yaadon me yahi rahegi; naam kabhi na badlo.
"""
import re

MARK = "[chhupa: {}]"

# ---- raaz ke paas aane wale lafz (har zabaan) ----
_KW = {
    "otp": r"otp|o\.t\.p|one[\s-]?time|verification code|verify code|tasdeeqi code|کوڈ|او ٹی پی|ओटीपी|कोड",
    "pin": r"\bpin\b|pin code|atm pin|mpin|m-pin|پن|पिन",
    "password": r"password|passwrd|paswrd|pasword|passcode|pass code|\bpwd\b|پاسورڈ|पासवर्ड",
    "cvv": r"\bcvv\b|\bcvc\b|security code",
}
_FILLER = r"(?:\s|:|=|-|is|hai|he|ha|hain|mera|meri|my|the|wala|wali|ye|yeh|ka|ki|ko|number|no\.?){0,6}"
_NUM_AFTER = {k: re.compile(r"(?i)(?:" + v + r")" + _FILLER + r"\s*([0-9][0-9\s-]{1,10}[0-9])")
              for k, v in _KW.items() if k != "password"}
_NUM_BEFORE = {k: re.compile(r"(?i)\b([0-9]{4,8})\b(?:\s|,|-){0,3}(?:hai|he|is|wala|ye)?\s{0,3}(?:mera|meri|my)?\s{0,3}(?:" + v + r")")
               for k, v in _KW.items() if k in ("otp", "pin")}
_PWD_AFTER = re.compile(r"(?i)(?:" + _KW["password"] + r")" + _FILLER + r"\s*([^\s,.;]{4,40})")

# ---- pehchane hue key prefix ----
_API = re.compile(
    r"\b(AIza[0-9A-Za-z_\-]{30,40}"          # Google / Gemini
    r"|sk-(?:ant-|proj-|or-)?[0-9A-Za-z_\-]{20,120}"  # Anthropic / OpenAI / OpenRouter
    r"|gh[pousr]_[0-9A-Za-z]{30,60}|github_pat_[0-9A-Za-z_]{40,100}"
    r"|xox[abprs]-[0-9A-Za-z\-]{10,80}"
    r"|AKIA[0-9A-Z]{16}"
    r"|hf_[0-9A-Za-z]{30,50}"
    r"|gsk_[0-9A-Za-z]{30,60})\b")

# ---- shakal se pehchane jane wale ----
_CNIC = re.compile(r"\b\d{5}-\d{7}-\d\b")
_CNIC_LOOSE = re.compile(r"(?i)(?:cnic|shanakhti|shnakhti|id card|nic|شناختی|शिनाख्ती)" + _FILLER + r"\s*(\d{13})\b")
_CARD = re.compile(r"\b(?:\d[ -]?){12,18}\d\b")
_IBAN = re.compile(r"\b([A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){2,7}(?:\s?[A-Z0-9]{1,4})?)\b")
_PHONE = re.compile(r"^(?:\+?92|0)3\d{9}$")


def _luhn(digits):
    s, alt = 0, False
    for ch in reversed(digits):
        d = ord(ch) - 48
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        s += d
        alt = not alt
    return s % 10 == 0


def _iban_ok(raw):
    s = raw.replace(" ", "").upper()
    if not (15 <= len(s) <= 34):
        return False
    if s.startswith("PK") and len(s) != 24:
        return False
    r = s[4:] + s[:4]
    num = "".join(str(int(c, 36)) for c in r)
    try:
        return int(num) % 97 == 1
    except ValueError:
        return False


def guard(text):
    """(saaf_text, [qismein]). Kabhi exception nahi."""
    if not text or not isinstance(text, str):
        return text, []
    found = []
    try:
        t = text[:20000]

        def sub(rx, kind, t, group=0, check=None):
            def rep(m):
                val = m.group(group)
                if check and not check(val):
                    return m.group(0)
                found.append(kind)
                whole = m.group(0)
                return whole.replace(val, MARK.format(kind)) if group else MARK.format(kind)
            return rx.sub(rep, t)

        t = sub(_API, "api_key", t)
        t = sub(_CNIC, "cnic", t)
        t = sub(_CNIC_LOOSE, "cnic", t, 1)
        t = sub(_IBAN, "iban", t, 1, _iban_ok)

        def card_ok(v):
            d = re.sub(r"\D", "", v)
            return 13 <= len(d) <= 19 and not _PHONE.match(d) and len(set(d)) > 1 and _luhn(d)
        t = sub(_CARD, "card", t, 0, card_ok)
        for kind, rx in _NUM_AFTER.items():
            t = sub(rx, kind, t, 1, lambda v: 3 <= len(re.sub(r"\D", "", v)) <= 8 and not _PHONE.match(re.sub(r"\D", "", v)))
        for kind, rx in _NUM_BEFORE.items():
            t = sub(rx, kind, t, 1)
        t = sub(_PWD_AFTER, "password", t, 1,
                lambda v: "[chhupa" not in v and v.lower() not in ("bhool", "yaad", "change", "reset", "kya", "nahi"))
        return t + text[20000:], found
    except Exception:
        return text, []


def clean(text):
    """Sirf saaf text."""
    return guard(text)[0]


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    cases = [
        ("mera otp 482913 hai", True), ("OTP: 4829", True), ("482913 mera otp hai", True),
        ("jazzcash ka pin 5521 hai", True), ("mera password Lahore@123 hai", True),
        ("password bhool gaya", False), ("card 4111 1111 1111 1111 expiry 12/28", True),
        ("cnic 35202-1234567-1", True), ("iban PK36SCBL0000001123456702", True),
        ("key AIzaSyA1234567890abcdefghijklmnopqrstuv", True),
        ("Ali ka number 03001234567 hai", False), ("Rs 4500 ka bill 12 dec ko", False),
        ("order no 1234567890123", False), ("saal 2026 me 15000 views", False),
        ("cvv 123", True), ("پاسورڈ Ali786 ہے", True), ("मेरा ओटीपी 7788 है", True),
    ]
    bad = 0
    for s, want in cases:
        out, kinds = guard(s)
        got = bool(kinds)
        ok = got == want
        bad += not ok
        print(("OK  " if ok else "GALAT ") + f"{s!r} -> {out!r} {kinds}")
    print("galtiyan:", bad)
