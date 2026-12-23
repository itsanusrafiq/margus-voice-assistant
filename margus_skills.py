"""USER KI SKILLS (2026-12-09): C:\\Margus\\skills\\<naam>\\SKILL.md - User ke apne kaam ke qaide
(email, research, social, safar...). Doer ko kaam ke mutabiq poori skill
milti hai, taake wo User ke qaidon par chale. Hermes ke paas yahi skills 'margus' category me.

Malik (kaun karta hai) - router isi se chalta hai:
  doer   = screen/app/website par click wala kaam
  hermes = sochna/likhna/coding/research
  both   = pehle Hermes likhe, phir Doer lagaye
"""
import re
from pathlib import Path

# skill -> (malik, goal me aane wale alfaaz)
OWNERS = {
    "telegram-web": ("doer", ("telegram",)),
    "research-report": ("hermes", ("research", "report bana", "report likh", "compare", "companies dhoond")),
    "file-organize": ("margus", ("folder", "file", "zip", "rename", "naam badal")),
    "usb-transfer": ("margus", ("usb", "pendrive")),
    "email-send": ("margus", ("email", "gmail", "mail")),
    "kaam-ka-bantwara": ("all", ()),
    "sach-aur-tasdeeq": ("all", ()),
    "flights": ("both", ("flight", "jahaz", "air ticket", "airline")),
    "hotel-booking": ("both", ("hotel",)),
    "restaurant-and-tickets": ("both", ("table book", "reservation", "event ticket", "concert", "cinema ticket")),
    "trip-transport": ("both", ("train", "bus ticket", "rent a car", "car rental", "ferry", "airport transfer")),
    "food-ordering": ("both", ("khana order", "food order", "foodpanda", "pizza order", "biryani order")),
    "groceries": ("both", ("grocery", "groceries", "sauda", "sabzi", "ration")),
    "marketplaces": ("both", ("olx", "marketplace", "purani cheez bech", "used ", "second hand")),
    "social-publishing": ("doer", ("post karo", "post kar do", "schedule post", "facebook post", "instagram post", "tiktok post", "comments")),
    "trip-planning": ("hermes", ("trip plan", "safar ka plan", "itinerary", "tour plan")),
    "deep-research": ("hermes", ("deep research", "tehqeeq", "tahqeeq", "muqabla karo", "verify karo")),
    "shopping-research": ("hermes", ("kaunsa lun", "kaun sa lun", "best phone", "best laptop", "product compare", "khareedna hai", "kharidna hai")),
    "place-discovery": ("hermes", ("kahan khaye", "restaurant dhoond", "cafe", "park ", "jagah dhoond", "nearby")),
    "documents-creation": ("hermes", ("pdf", "excel", "spreadsheet", "presentation", "slides", "word file", "document bana", "docx")),
    "audio-transcribe-podcast": ("hermes", ("transcribe", "transcript", "podcast", "voice note ka text", "audio ka text")),
    "meeting-follow-up": ("hermes", ("meeting notes", "meeting ka", "recap", "action items")),
    "open-source-licence-audit": ("hermes", ("licence", "license", "open source", "open-source")),
    "new-service-connection": ("hermes", ("api connect", "service connect", "api key lagani", "integration")),
    "interface-design": ("hermes", ("interface", "panel bana", "software bana", "ui bana", "design bana")),
    "media-output-gate": ("hermes", ("dub check", "render check", "output check", "export check")),
    "health-and-fitness": ("hermes", ("sehat", "workout", "exercise", "neend", "sleep data", "doctor ke liye")),
    "financial-planning": ("hermes", ("budget", "qarz", "afford", "kharcha plan", "emi")),
    "business-hisaab-outreach": ("both", ("hisaab", "sales report", " ads ", "customers ko")),
    "home-search-mortgage": ("hermes", ("ghar kiraye", "mortgage", "plot", "makan", "rent par ghar")),
    "image-and-visual": ("hermes", ("tasveer dhoond", "image dhoond", "reference photo")),
    "product-photo-polish": ("hermes", ("product photo", "listing photo")),
    "messaging": ("margus", ("message",)),
    "email-management": ("margus", ("email", "inbox")),
    "scheduling-calendar": ("margus", ("calendar", "meeting rakh", "event bana")),
    "goals-and-tracking": ("margus", ("goal", "track", "deadline")),
    "music-discovery": ("margus", ("gaana", "song", "playlist", "music")),
    "home-control": ("margus", ("wifi", "bluetooth", "brightness", "light", "ac ")),
    "photo-library": ("margus", ("meri photo", "photos dhoond", "tasveerein")),
    "remember-products": ("margus", ("yaad rakho ye product", "save product")),
    "notes-and-files-organization": ("margus", ("organize", "tartib")),
    "file-sharing": ("margus", ("share", "link bana")),
    "apni-yaad": ("all", ()),
    "forget-and-privacy": ("margus", ("bhool jao", "forget", "hata do memory")),
    "proactive-help": ("all", ()),
    "proof-before-done": ("all", ()),
    "live-verification": ("all", ()),
}


def _root(base):
    return Path(base) / "skills"


def read(base, name):
    try:
        return (_root(base) / name / "SKILL.md").read_text(encoding="utf-8")
    except Exception:
        return ""


def owners(base=None):
    """Buniyadi skills + user ki apni (skills/owners.json, ho to)."""
    try:
        import json
        extra = json.loads((_root(base or Path(__file__).parent) / "owners.json").read_text(encoding="utf-8"))
        return {**{k: (v[0], tuple(v[1])) for k, v in extra.items()}, **OWNERS}
    except Exception:
        return OWNERS


def for_goal(base, goal, limit=2):
    """Goal se milti User ki skills (poora matn) - Doer ke context ke liye."""
    low = " " + str(goal or "").lower() + " "
    out = []
    for name, (_owner, keys) in owners(base).items():
        if _owner == "margus":            # Margus ke seedhe-tool wale qaide Doer ko nahi chahiye
            continue
        if keys and any(k in low for k in keys):
            t = read(base, name)
            if t:
                out.append((name, t))
        if len(out) >= limit:
            break
    jm = read(base, "jani-working-method")
    if jm:
        # sirf usool + kabhi-nahi (poori file har kaam me lambi hai)
        m = re.search(r"## Pakke usool.*?(?=## Tareeqa)", jm, re.S)
        k = re.search(r"## Kabhi nahi.*?(?=## Aakhri parakh)", jm, re.S)
        out.append(("jani-working-method (khulasa)", (m.group(0) if m else "") + (k.group(0) if k else "")))
    st = read(base, "sach-aur-tasdeeq")
    if st:
        m = re.search(r"## Pakke usool.*?(?=## Kabhi nahi)", st, re.S)
        out.append(("sach-aur-tasdeeq (khulasa)", m.group(0) if m else ""))
    return out


def owner_hint(goal):
    """Router ke liye: goal kis skill ke malik ki taraf ishara karta hai (ya None)."""
    low = " " + str(goal or "").lower() + " "
    for name, (owner, keys) in owners().items():
        if owner in ("margus", "all"):     # router sirf doer/hermes/both ka faisla karta hai
            continue
        if keys and any(k in low for k in keys):
            return owner, name
    return None, None
