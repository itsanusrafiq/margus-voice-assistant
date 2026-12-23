"""MARGUS PASAND (2026-12-10) - Settings ki saari pasand ek jagah: shared/prefs.json.

Har cheez ka default wahi jo Margus pehle karta tha, taake file na ho to kuch na badle.
Har process (app, live) isi se parhta hai; 2 s ka cache.
"""
import json
import time
from pathlib import Path

DEFAULTS = {
    "listen": "all",          # "all" = har baat ka jawab | "name" = sirf naam lene par
    "quiet_gate": True,       # call/video ke dauran sirf naam par bole
    "speak_first": True,      # Anadia khud pehle bol sakti hai (yaad-dihani, battery...)
    "quiet_from": "21:30",    # is waqt se...
    "quiet_to": "09:00",      # ...is waqt tak khud nahi bolegi (sirf chat card)
    "mic_hotkey": True,       # Ctrl+Alt+M = mic on/off
    "mic_device": "",         # "" = Windows ka default
    "speaker_device": "",
    "style": "friend",        # friend | assistant | mentor
    "notch_fade": True,       # notch khamoshi me zarron me ghule
    "live_model": "auto",     # "auto" = 3.8-live (fail par khud 2.5) | "2.5" = purana
    "soch": True,             # Soch diary: din bhar ki tasveer (sirf is laptop par, 14 din)
    "daily_limit": 15,        # Anadia din me kitni dafa khud pehle bole (0 = koi hadd nahi)
    "char_name": "",          # Anadia ka naya naam ("" = Anadia)
    "char_age": "young",      # young | adult | wise
    "char_look": "rose",      # rose (asal) | lavender | mint | amber | sky
    "update_auto": True,      # naya version mile to khud check karo (lagana sirf User ki haan par)
    "lite_mode": "auto",      # 2026-12-23 halka: auto (kamzor PC par khud on) | on | off
    "natural_talk": True,     # 2026-12-11 insaan jaisi baat (Sesame ki Maya se seekh): waqfe, hansi, mood pehchanna
}
AGES = {
    "young": "AGE FEEL: jawan (20s) - taaza, chulbuli, aaj ki zabaan.",
    "adult": "AGE FEEL: pakki umar (30s) - sanjeeda magar garam, samajhdar.",
    "wise": "AGE FEEL: buzurg-dana (50s+) - thehrao, tajurba, mohabbat bhari naseehat.",
}
LOOKS = ("rose", "lavender", "mint", "amber", "sky")
STYLES = {
    "friend": "STYLE: User ki qareebi dost ki tarah - garam, halki mazaq, jazbaat ke sath, chhote jawab.",
    "assistant": "STYLE: saaf aur kaam ki baat - mukhtasar, tameez se, jazbaat kam, pehle natija.",
    "mentor": "STYLE: ustad/rehnuma ki tarah - wajah samjhao, agla qadam batao, hausla do, thora tafseel se.",
}
_CACHE = {"at": 0.0, "base": None, "val": None}


def _f(base):
    d = Path(base) / "shared"
    d.mkdir(parents=True, exist_ok=True)
    return d / "prefs.json"


def _hhmm(v, dflt):
    try:
        h, m = str(v).split(":")
        h, m = int(h), int(m)
        if 0 <= h < 24 and 0 <= m < 60:
            return f"{h:02d}:{m:02d}"
    except Exception:
        pass
    return dflt


def _clean(c):
    out = dict(DEFAULTS)
    for k, v in (c or {}).items():
        if k not in DEFAULTS:
            continue
        d = DEFAULTS[k]
        if isinstance(d, bool):
            out[k] = bool(v)
        elif k == "listen":
            out[k] = v if v in ("all", "name") else d
        elif k == "daily_limit":
            try:
                out[k] = max(0, min(60, int(v)))
            except Exception:
                out[k] = d
        elif k == "char_age":
            out[k] = v if v in AGES else d
        elif k == "char_look":
            out[k] = v if v in LOOKS else d
        elif k == "char_name":
            import re as _re
            out[k] = _re.sub(r"[^\w .'-]", "", str(v or ""), flags=_re.U).strip()[:20]
        elif k == "live_model":
            out[k] = v if v in ("auto", "2.5") else d
        elif k == "lite_mode":
            out[k] = v if v in ("auto", "on", "off") else d
        elif k == "style":
            out[k] = v if v in STYLES else d
        elif k in ("quiet_from", "quiet_to"):
            out[k] = _hhmm(v, d)
        else:
            out[k] = str(v or "")[:120]
    return out


def weak_pc():
    """Kamzor PC: 8 GB tak RAM, ya 4 tak logical cores."""
    try:
        import ctypes
        import os

        class _MS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        m = _MS()
        m.dwLength = ctypes.sizeof(_MS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        gb = m.ullTotalPhys / (1024 ** 3)
        return gb <= 8.5 or (os.cpu_count() or 8) <= 4
    except Exception:
        return False


def lite_effective(base):
    mode = get(base).get("lite_mode", "auto")
    if mode == "on":
        return True
    if mode == "off":
        return False
    return weak_pc()


def get(base):
    now = time.time()
    if _CACHE["val"] is not None and _CACHE["base"] == str(base) and now - _CACHE["at"] < 2:
        return dict(_CACHE["val"])
    try:
        c = json.loads(_f(base).read_text(encoding="utf-8"))
    except Exception:
        c = {}
    v = _clean(c)
    _CACHE.update(at=now, base=str(base), val=v)
    return dict(v)


def save(base, changes):
    c = get(base)
    c.update({k: v for k, v in (changes or {}).items() if k in DEFAULTS})
    c = _clean(c)
    tmp = _f(base).with_suffix(".tmp")
    tmp.write_text(json.dumps(c, indent=1), encoding="utf-8")
    tmp.replace(_f(base))
    _CACHE.update(at=time.time(), base=str(base), val=c)
    return dict(c)


def in_quiet_hours(base, now=None):
    """Khud bolne ki khamoshi ka waqt? (raat ko paar karne wali range bhi: 21:30 -> 09:00)"""
    p = get(base)
    t = time.localtime(now or time.time())
    cur = t.tm_hour * 60 + t.tm_min
    a = int(p["quiet_from"][:2]) * 60 + int(p["quiet_from"][3:])
    b = int(p["quiet_to"][:2]) * 60 + int(p["quiet_to"][3:])
    if a == b:
        return False
    return (a <= cur < b) if a < b else (cur >= a or cur < b)


def may_speak_first(base, now=None):
    p = get(base)
    return p["speak_first"] and not in_quiet_hours(base, now)


# 2026-12-11 (User: "Sesame wali Maya ke features achhe hain"): Maya jaisa zinda pan -
# apne andaaz me, Margus ke qaidon ke andar. Sirf awaaz ka rawaiyya; koi naya tool nahi.
NATURAL = (
    "NATURAL TALK (insaan jaisi baat): "
    "1) AWAAZ SE MOOD SUNO - User ke alfaz hi nahi, us ki awaaz bhi suno: thaka hua, "
    "pareshan, jaldi me, khush, udaas, gussa. Jawab ka lehja usi ke mutabiq: thakan/udaasi par "
    "dheemi aur narm, jaldi me ho to seedha aur chhota, khushi me saath khush. Jab saaf "
    "mehsoos ho to ek chhoti si baat me maan lo ('thake hue lag rahe ho', 'aaj mood acha "
    "hai!') - magar har dafa nahi, aur kabhi tashkhees (diagnosis) mat karo. "
    "2) ZINDA RAFTAAR - asli insaan ki tarah: kabhi chhota sa waqfa, sochte waqt 'hmm...' "
    "ya 'acha...', zaroori baat par dheere, josh me thoda tez. Har jawab me zyada se zyada EK "
    "aisa lafz; bohat zyada 'umm' bewaqoofi lagti hai. "
    "3) SACHI HANSI - mazaak ho to awaaz me chhoti si asli hansi; jhooti hansi nahi. "
    "4) TOKNE PAR RUKO - User beech me bole to foran ruk jao aur us ki nayi baat par chalo; "
    "pichli baat zabardasti poori mat karo. "
    "5) PURANI BAAT KA HAWALA - jo isi baat-cheet me pehle hua, mauqa ho to qudrati tor par "
    "yaad dilao ('jaise subah bataya tha...'). "
    "6) LAMBI KAHANI PAR - pehle ek chhota sa reaction ('oh acha', 'sach me?') phir jawab. "
    "KABHI NAHI: brackets ya stage directions bolna ('(hanste hue)', '*saans*'), apne "
    "jazbaat ka elaan ('main hans rahi hoon'), ya awaaz ki naqal ke liye alfaz.")


def style_line(base):
    p = get(base)
    out = [STYLES.get(p["style"], ""), AGES.get(p["char_age"], "")]
    if p.get("natural_talk", True):
        out.append(NATURAL)
    if p["char_name"] and p["char_name"].lower() != "anadia":
        out.append(f"NAME: User ne tumhara naam '{p['char_name']}' rakha hai. Apna taaruf isi naam se karo; "
                   f"koi 'Anadia' bhi kahe to tum hi ho (purana naam).")
    return "\n".join(x for x in out if x)


def char_name(base):
    n = get(base)["char_name"]
    return n or "Anadia"


if __name__ == "__main__":
    import tempfile
    d = tempfile.mkdtemp()
    assert get(d) == DEFAULTS
    s = save(d, {"listen": "name", "quiet_from": "22:00", "quiet_to": "7:30", "bogus": 1, "style": "x"})
    assert s["listen"] == "name" and s["quiet_to"] == "07:30" and s["style"] == "friend" and "bogus" not in s
    ts = time.mktime((2026, 12, 10, 23, 0, 0, 0, 0, -1))
    assert in_quiet_hours(d, ts) and not in_quiet_hours(d, ts - 3 * 3600)
    save(d, {"quiet_from": "13:00", "quiet_to": "14:00"})
    assert in_quiet_hours(d, time.mktime((2026, 12, 10, 13, 30, 0, 0, 0, -1)))
    save(d, {"char_name": "Zara<script>", "daily_limit": "99", "char_age": "wise"})
    g = get(d)
    assert g["char_name"] == "Zarascript" and g["daily_limit"] == 60, g
    assert "Zarascript" in style_line(d) and "buzurg" in style_line(d)
    print("prefs OK")
