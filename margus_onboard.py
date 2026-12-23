"""MARGUS PEHLI MULAQAT (2026-12-10) - profile, version aur "is update me kya naya".

  profile.json : {name, call_me, city, work, onboarded_at}. Shehar se mausam sahi (pehle khaali
                 profile ki wajah se Karachi bataya tha - Margus pehle hi pooch leta hai).
  VERSION      : Margus ka apna number. Update ke baad pehli dafa: Anadia khud batati hai kya naya seekha.
"""
import json
import time
from pathlib import Path

VERSION = "3.3.5"
CHANGELOG = {
    "3.3.5": [
        "I hear you better: soft words and the quiet end of a sentence are no longer cut off, and what you say shows up correctly in chat (screen, Claude, full screen, WhatsApp and hundreds more words were coming out garbled).",
        "Fixed tools: asking about big jobs no longer stops for approval, reading the buttons on screen no longer fails, \"voice call\" works for WhatsApp calls, and PCs without a battery get a normal answer.",
        "An old WhatsApp draft no longer blocks a new message after 3 minutes.",
    ],
    "3.3.4": [
        "New Margus logo everywhere: the app icon, taskbar, Start menu, shortcuts, the installer and inside the app.",
        "If you open Margus again while I am already running (for example in the small notch), my full window now comes to the front instead of nothing happening.",
    ],
    "3.3.3": [
        "Setup now checks your Gemini key with Google right away and tells you plainly if it is wrong. When setup is done, I start listening by myself.",
        "Uninstalling now closes me first, removes my start-with-Windows entry, and asks whether to delete your data (the default keeps it).",
        "My skills no longer assume you live in Pakistan: times, prices and audiences follow your own city and country.",
    ],
    "3.3.2": [
        "I start faster: my window opens as soon as I am ready (no fixed 8 second wait), and my voice starts right after.",
        "Fixed: when I asked \"Send kar dun?\" and you said \"kar do\", I sometimes refused. Your yes now works for a message I already typed in the app.",
        "Fixed: during a screen share I sometimes ignored your answer to my own question. I now listen for 25-40 seconds after I speak.",
        "Fixed: I no longer say or show hidden tags like <no speech> or {pause}.",
    ],
    "3.3.1": [
        "Lighter and faster: I now use much less memory and CPU, and nothing heavy runs when my window is hidden.",
        "New Light mode for slower PCs (Settings > Look). It turns on by itself on PCs with 8 GB of memory or less.",
        "Fixed: asking me to close File Explorer could make the Windows taskbar disappear. Now only the folder windows close.",
    ],
    "3.3.0": [
        "Margus is now public and free: Margus - Voice Assistant & AI Agent.",
        "First start now helps you add your own free Gemini key, in English.",
        "The Deadlines screen is gone. Sections whose helper programs are not installed now stay hidden.",
    ],
    "3.2.0": [
        "Margus ab bohat halka: 3D character ki tasveerein 4 guna chhoti, aur Margus 1 minute chhupa ya minimize rahe to character memory chhor deta hai - wapas aate hi aa jata hai.",
        "WhatsApp: message box nazar na aaye to main ab sach batati hoon (pehle bina dekhe tayyar keh deti thi), aur cancel karte waqt kisi aur app me kabhi Ctrl+A/Backspace nahi dabta.",
        "Naya Channels hissa (Jobs page): aap ke YouTube/Facebook/Insta/TikTok/Reddit/X channels, un ka andaaz, aur har channel ke liye Auto-post ki ijazat.",
    ],
    "3.1.5": [
        "Safai: Muse ke bache hisse (page, browser, files), purana worker aur purani bekaar files hata di - sab backup me mehfooz.",
        "Notch ab bilkul chhoti (460x64 se 250x40): sirf naam, ek lafz ki halat (Ready, Listening, Screen live, Working) aur mic - faltu kuch nahi.",
    ],
    "3.1.4": [
        "Purani 'Muse Voice' khidki ab kabhi nahi khulti - Margus ka andar ka hissa ab poori tarah chhupa rehta hai.",
    ],
    "3.1.3": [
        "Upar se Ready tak jhilmilati khadi patti ki asal wajah theek ki - 3D character ab apne stage ke andar banta hai.",
    ],
    "3.1.2": [
        "Character aur chat ke darmiyan jhilmilati safed patti theek kar di.",
    ],
    "3.1.1": [
        "Phone wali ntfy notifications hata di - ek bekaar background kaam kam hua. (Code mehfooz hai; phone app aane par asal notifications usi se aayengi.)",
    ],
    "3.1.0": [
        "Margus ko training mil gayi: YouTube production, social media (Facebook, Instagram, TikTok, Reddit, X), video editing, websites, software, research, files aur aap ke drama business ki pakki playbooks - har kaam se pehle wo inhein parhta hai.",
        "Meri aur Margus ki yaad bhar di - aap ka kaam, channels, apps, dost, pasand-napasand aur qaide; Margus kaam karte waqt yaad parhta bhi hai aur nayi pakki baatein likhta bhi hai.",
        "Nayi skills: Margus ko kaam dena, us ki ijazat ka jawab, har roz/hafte ke kaam, YouTube channels aur social media.",
    ],
    "3.0.1": [
        "Screenshot ab Pictures > Margus Screenshots me jata hai, aur main aap ko us ka poora raasta batati hoon.",
        "Main apne har page ko jaanti hoon - Neural web, Jobs, Today waghera ke baare me poochhein to seedha mashwara dungi.",
        "Margus ki hifazat aur pakki: apne folder se bahar kuch bhi mitane, browser me Post/Send/Buy dabane, ya password ke khaane me likhne se pehle wo hamesha rukta hai.",
    ],
    "3.0.0": [
        "Margus ka naya dimaag: Claude Opus 5.5 - bade kaam khud: software aur websites banana, research, YouTube aur social media ka content, files ka bada kaam.",
        "Naya Jobs page: har kaam ki halat, kharch, har qadam, aur jahan Margus ko aap ki haan chahiye. Har roz ya har hafte chalne wale kaam bhi.",
        "Main ab halki aur tez hoon - chhote kaam main khud, bade kaam Margus ko. Interface ab kam bijli aur kam RAM leta hai.",
        "Margus bhejne, post karne, kharidne, login ya apne folder se bahar kuch mitane se pehle hamesha poochhta hai, aur har kaam ki kharch ki hadd hai.",
    ],
    "2.3.1": [
        "WhatsApp: pehle se koi adhoora message khada ho to naya message ab us me mil kar nahi likha jata.",
        "Interface ka connection ab kisi ajeeb paigham par nahi toot-ta.",
        "Camera, Share screen aur Desktop control ke button ab screen reader par apne naam se pehchane jate hain.",
    ],
    "2.3.0": [
        "Ab main sirf aap ke alfaz nahi, aap ki awaaz bhi sunti hoon - thake hon, jaldi me hon ya khush, main usi hisaab se baat karti hoon.",
        "Meri baat ab aur insaan jaisi - qudrati waqfe, sachi hansi, aur aap beech me bolein to foran ruk jati hoon.",
        "Settings > Voice me 'Talk like a person' se ise on ya off kar sakte hain.",
    ],
    "2.2.2": [
        "Ab main aap ko behtar sunti hoon - peeche ka shor baat nahi banta, aur jumle ke beech ruk kar sochne par main aap ki baat nahi kaat-ti.",
        "Settings me jo awaaz chunein, wahi rehti hai - Margus se wapas aane par bhi.",
    ],
    "2.2.1": [
        "Home ab saaf aur khula - mera apna stage, badi chat, aur sirf kaam ki cheezein: Margus ka kaam, Reminders aur System.",
        "Ab main khari khari nahi rehti - idhar udhar dekhti hoon, angrai leti hoon, baal theek karti hoon, aur baat ke hisaab se haath hilati, sochti, samjhati aur jashn manati hoon.",
        "Jo bolta hai wahi saamne aata hai - Margus ki awaaz ho to Margus khud stage par.",
    ],
    "2.2.0": [
        "Ab main aur Margus poore jism ke sath, 3D me, Home screen par khare hain - saans lete, aankh jhapkate, bolte waqt hont hilate.",
        "Mere teen libaas: Rose, Lavender aur Sky. Settings > Character me badlein, aur jagah bhi chunein: right, left, center ya corner.",
        "Margus kaam karte waqt sar jhuka kar type karta hai, aur mujhe click karein to main jawab deti hoon.",
    ],
    "2.1.0": [
        "Settings ab poori nayi hain - har cheez ek jagah, talash ke sath, aur har tabdeeli ke baad Undo.",
        "Aap chun sakte hain main kab jaagun: Start dabane par, Margus khulte hi, ya laptop on hote hi.",
        "Mujhe apna bana lijiye - mera naam, umar ka andaaz, rang aur awaaz Settings me Character se.",
        "Today page - din bhar aap kis cheez par rahe, aur main kab chup rahi ya khud boli.",
        "Ctrl+Alt+M se kahin se bhi mic band ya on.",
        "Updates ab mehfooz - sirf badli files aati hain, har file jaanchi jati hai, aur masla ho to purana Margus khud wapas.",
    ],
    "2.0.0": [
        "Ab main sirf tab bolti hoon jab baat mujh se ho - aap kisi aur se baat karein, call par hon ya video chal rahi ho to chup rehti hoon. Naam lein to foran haazir.",
        "Mera dimagh naya hai (Gemini 3.8) - tez bhi, aur tools par ghalti bhi kam.",
        "Aap ke raaz (password, OTP, PIN, card) ab meri yaad me kabhi nahi likhe jate.",
        "Jo baat pakki yaad nahi, woh main 'shayad' keh kar batati hoon - gharti nahi.",
        "Har roz meri yaad ka backup banta hai.",
        "Kuch ghalat ho (internet, Gemini ki hadd, VPN) to main saaf bataati hoon kya karna hai.",
    ],
}


def _p(base, n):
    d = Path(base) / "shared"
    d.mkdir(parents=True, exist_ok=True)
    return d / n


def profile(base):
    try:
        return json.loads(_p(base, "profile.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_profile(base, data):
    cur = profile(base)
    for k in ("name", "call_me", "city", "work"):
        v = str((data or {}).get(k) or "").strip()[:60]
        if v:
            cur[k] = v
    cur["onboarded_at"] = cur.get("onboarded_at") or time.time()
    _p(base, "profile.json").write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8")
    return cur


def onboarded(base):
    return bool(profile(base).get("onboarded_at"))


def context_line(base):
    """Live prompt ke liye (mausam, pukaarna)."""
    p = profile(base)
    bits = []
    if p.get("call_me"):
        bits.append(f"User ko '{p['call_me']}' keh kar bulao")
    if p.get("city"):
        bits.append(f"User ka shehar {p['city']} hai (mausam/waqt/qareebi cheezein isi shehar ki - kabhi aur shehar mat maano)")
    if p.get("work"):
        bits.append(f"kaam: {p['work']}")
    return ("PROFILE: " + "; ".join(bits) + ".") if bits else ""


def whats_new(base, mark=True):
    """Pichli dafa ke version ke baad ki tabdeeliyan (naye se purane). Pehli install par khaali."""
    f = _p(base, "last-version.txt")
    try:
        last = f.read_text(encoding="utf-8").strip()
    except Exception:
        last = ""
    if not last and any(_p(base, "x").parent.glob("diary-*.json")):
        last = "1.9.0"                     # versioning se pehle wala Margus (purane user ko bhi batao)
    lines = []
    if last and last != VERSION:
        for v, items in CHANGELOG.items():
            if tuple(map(int, v.split("."))) > tuple(map(int, last.split("."))):
                lines += items
    if mark:
        f.write_text(VERSION, encoding="utf-8")
    return lines


def all_changes():
    return [{"version": v, "items": items} for v, items in CHANGELOG.items()]
