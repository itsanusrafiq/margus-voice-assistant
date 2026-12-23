"""MARGUS SAAF BAAT (2026-12-10) - technical ghaltiyon ka aasaan bayan.

`explain(text, lang)` -> (qism, ek line jo User ko dikhe) ya (None, "") agar pehchani na jaye.
Har line batati hai: kya hua + kya karna hai. Key ki value kabhi line me nahi aati.
2026-12-23 public: teen zabanein (ur / en / hi - Settings wali), aur Gemini ki rozana muft hadd
kab khulegi wo User ke APNE waqt me (hadd US Pacific ki aadhi raat ko khulti hai).
"""
import re
import time
from datetime import datetime, timedelta, timezone


def _pacific_offset(utc_now):
    """US Pacific: PDT (-7) March ke doosre Itwar se November ke pehle Itwar tak, warna PST (-8)."""
    y = utc_now.year

    def nth_sunday(month, n):
        d = datetime(y, month, 1, tzinfo=timezone.utc)
        d += timedelta(days=(6 - d.weekday()) % 7)
        return d + timedelta(weeks=n - 1)
    dst_start = nth_sunday(3, 2) + timedelta(hours=10)     # 2:00 PST = 10:00 UTC
    dst_end = nth_sunday(11, 1) + timedelta(hours=9)       # 2:00 PDT = 09:00 UTC
    return -7 if dst_start <= utc_now < dst_end else -8


def reset_local_time(now_ts=None):
    """Gemini ki rozana hadd agli dafa kab khulegi - User ke local waqt me, jaise '1:00 PM'."""
    utc_now = datetime.fromtimestamp(now_ts or time.time(), timezone.utc)
    off = _pacific_offset(utc_now)
    pac = utc_now + timedelta(hours=off)
    nxt = datetime(pac.year, pac.month, pac.day, tzinfo=timezone.utc) + timedelta(days=1) - timedelta(hours=off)
    local = datetime.fromtimestamp(nxt.timestamp())
    return local.strftime("%I:%M %p").lstrip("0")


_MSG = {
    "muft_hadd_din": {
        "ur": "Gemini ki aaj ki muft hadd khatam ho gayi. Ye aap ke waqt ke mutabiq {reset} par khud khul jayegi. "
              "Jaldi chahiye to Google AI Studio me apni key ki billing on kar dein.",
        "en": "You have used today's free Gemini limit. It opens again by itself at {reset} your time. "
              "If you need it sooner, turn on billing for your key in Google AI Studio.",
        "hi": "Gemini ki aaj ki muft seema khatam ho gayi. Ye aapke samay ke anusaar {reset} par khud khul jayegi. "
              "Jaldi chahiye to Google AI Studio me apni key ki billing on kar dein."},
    "muft_hadd_minute": {
        "ur": "Gemini thori der ke liye ruka hai (ek minute me bohat sawal). Ek minute me khud theek ho jayega.",
        "en": "Gemini paused for a moment (too many requests in a minute). It will work again within a minute.",
        "hi": "Gemini thodi der ke liye ruka hai (ek minute me bahut sawal). Ek minute me khud theek ho jayega."},
    "ghalat_key": {
        "ur": "Gemini key ghalat ya band hai. Google AI Studio se nayi key bana kar Settings me daal dein.",
        "en": "The Gemini key is wrong or turned off. Make a new key in Google AI Studio and paste it in Settings.",
        "hi": "Gemini key galat ya band hai. Google AI Studio se nayi key bana kar Settings me daal dein."},
    "jagah": {
        "ur": "Google ne is jagah se Gemini rok diya. VPN on ho to band kar ke dobara koshish karein.",
        "en": "Google blocks Gemini from this location. If a VPN is on, turn it off and try again.",
        "hi": "Google ne is jagah se Gemini rok diya. VPN on ho to band karke dobara koshish karein."},
    "billing": {
        "ur": "Key wale account me balance ya billing ka masla hai. Google AI Studio (Billing) me dekh lein.",
        "en": "There is a balance or billing problem on the key's account. Check Billing in Google AI Studio.",
        "hi": "Key wale account me balance ya billing ki samasya hai. Google AI Studio (Billing) me dekh lein."},
    "model_nahi": {
        "ur": "Ye Gemini model is key par nahi mil raha. Margus purane model par chala jayega.",
        "en": "This Gemini model is not available for your key. Margus will switch to the older model.",
        "hi": "Ye Gemini model is key par nahi mil raha. Margus purane model par chala jayega."},
    "google_masroof": {
        "ur": "Google ki taraf masroofi hai. Margus khud dobara jor raha hai - kuch second.",
        "en": "Google is busy right now. Margus is reconnecting by itself - a few seconds.",
        "hi": "Google ki taraf vyastata hai. Margus khud dobara jod raha hai - kuch second."},
    "internet": {
        "ur": "Internet nahi mil raha (ya bohat dheema). Wi-Fi dekh lein - Margus khud dobara jorega.",
        "en": "No internet (or it is very slow). Check your Wi-Fi - Margus will reconnect by itself.",
        "hi": "Internet nahi mil raha (ya bahut dheema hai). Wi-Fi dekh lein - Margus khud dobara jodega."},
    "firewall": {
        "ur": "Gemini tak rasta ruk raha hai - antivirus, firewall, proxy ya VPN dekh lein.",
        "en": "Something is blocking the way to Gemini - check your antivirus, firewall, proxy or VPN.",
        "hi": "Gemini tak rasta ruk raha hai - antivirus, firewall, proxy ya VPN dekh lein."},
}

_RULES = [
    ("muft_hadd_din", r"(?i)(resource_exhausted|quota).{0,120}(per.?day|daily|requests per day|perday)"),
    ("muft_hadd_minute", r"(?i)(429|resource_exhausted|rate.?limit|too many requests|quota)"),
    ("ghalat_key", r"(?i)(api.?key.{0,20}(not valid|invalid|expired)|API_KEY_INVALID|permission_denied.{0,60}key)"),
    ("jagah", r"(?i)(user location is not supported|not available in your (country|region)|FAILED_PRECONDITION.{0,80}location)"),
    ("billing", r"(?i)(billing|prepay|credit balance|insufficient.?funds|no balance)"),
    ("model_nahi", r"(?i)(model.{0,40}(not found|not supported|is not available)|unsupported model|404.{0,40}models/)"),
    ("google_masroof", r"(?i)(503|unavailable|overloaded|internal error|1011|high demand)"),
    ("internet", r"(?i)(getaddrinfo|name resolution|no route|network is unreachable|connection (refused|reset)|timed? ?out|winerror 1006[05])"),
    ("firewall", r"(?i)(1006|handshake|ssl|certificate|proxy)"),
]
_RX = [(k, re.compile(rx)) for k, rx in _RULES]


def explain(text, lang="ur"):
    t = str(text or "")
    lg = lang if lang in ("ur", "en", "hi") else "ur"
    for kind, rx in _RX:
        if rx.search(t):
            return kind, _MSG[kind][lg].replace("{reset}", reset_local_time())
    return None, ""


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    for s in ["received 1011 (internal error) keepalive ping timeout",
              "429 RESOURCE_EXHAUSTED: Quota exceeded for metric generate_content_free_tier_requests, limit: 20 per day",
              "429 Too Many Requests", "400 API key not valid. Please pass a valid API key.",
              "FAILED_PRECONDITION: User location is not supported for the API use.",
              "[Errno 11001] getaddrinfo failed", "kuch aur"]:
        print(explain(s, "en"))
    # DST checks: Jan (PST -8) and Jul (PDT -7)
    jan = datetime(2026, 1, 15, 12, tzinfo=timezone.utc); jul = datetime(2026, 7, 15, 12, tzinfo=timezone.utc)
    assert _pacific_offset(jan) == -8 and _pacific_offset(jul) == -7
    assert _pacific_offset(datetime(2026, 3, 8, 9, 59, tzinfo=timezone.utc)) == -8   # just before switch
    assert _pacific_offset(datetime(2026, 3, 8, 10, 0, tzinfo=timezone.utc)) == -7
    print("reset at:", reset_local_time(), "local | errors OK")
