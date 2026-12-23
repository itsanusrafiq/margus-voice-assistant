"""MARGUS SAAF BAAT (2026-12-10) - technical ghaltiyon ka aasaan Roman Urdu bayan.

`explain(text)` -> (qism, ek line jo User/customer ko dikhe) ya (None, "") agar pehchani na jaye.
Har line batati hai: kya hua + kya karna hai. Key ki value kabhi line me nahi aati.
"""
import re

_RULES = [
    ("muft_hadd_din", r"(?i)(resource_exhausted|quota).{0,120}(per.?day|daily|requests per day|perday)",
     "Gemini ki aaj ki muft hadd khatam ho gayi. Pakistan waqt dopahar ~1 baje khud khul jayegi - "
     "ya Google AI Studio me key ki billing on kar dein."),
    ("muft_hadd_minute", r"(?i)(429|resource_exhausted|rate.?limit|too many requests|quota)",
     "Gemini thori der ke liye ruka hai (ek minute me bohat sawal). Ek minute me khud theek ho jayega."),
    ("ghalat_key", r"(?i)(api.?key.{0,20}(not valid|invalid|expired)|API_KEY_INVALID|permission_denied.{0,60}key)",
     "Gemini key ghalat ya band hai. Google AI Studio se nayi key bana kar Settings me daal dein."),
    ("jagah", r"(?i)(user location is not supported|not available in your (country|region)|FAILED_PRECONDITION.{0,80}location)",
     "Google ne is jagah se Gemini rok diya. VPN on ho to band kar ke dobara koshish karein."),
    ("billing", r"(?i)(billing|prepay|credit balance|insufficient.?funds|no balance)",
     "Key wale account me balance/billing ka masla hai. Google AI Studio (Billing) me dekh lein."),
    ("model_nahi", r"(?i)(model.{0,40}(not found|not supported|is not available)|unsupported model|404.{0,40}models/)",
     "Ye Gemini model is key par nahi mil raha. Margus purane model par chala jayega."),
    ("google_masroof", r"(?i)(503|unavailable|overloaded|internal error|1011)",
     "Google ki taraf masroofi hai. Margus khud dobara jor raha hai - kuch second."),
    ("internet", r"(?i)(getaddrinfo|name resolution|no route|network is unreachable|connection (refused|reset)|timed? ?out|winerror 1006[05])",
     "Internet nahi mil raha (ya bohat dheema). Wi-Fi dekh lein - Margus khud dobara jorega."),
    ("firewall", r"(?i)(1006|handshake|ssl|certificate|proxy)",
     "Gemini tak rasta ruk raha hai - antivirus/firewall/proxy ya VPN dekh lein."),
]
_RX = [(k, re.compile(rx), msg) for k, rx, msg in _RULES]


def explain(text):
    t = str(text or "")
    for kind, rx, msg in _RX:
        if rx.search(t):
            return kind, msg
    return None, ""


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    for s in ["received 1011 (internal error) keepalive ping timeout",
              "429 RESOURCE_EXHAUSTED: Quota exceeded for metric generate_content_free_tier_requests, limit: 20 per day",
              "429 Too Many Requests", "400 API key not valid. Please pass a valid API key.",
              "FAILED_PRECONDITION: User location is not supported for the API use.",
              "[Errno 11001] getaddrinfo failed", "kuch aur"]:
        print(explain(s))
