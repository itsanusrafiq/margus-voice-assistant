"""MARGUS KHUD BOLE (Batch 1, 2026-12-05): peeche nazar rakhne wala watcher.

Har minute laptop ki halat dekhta hai (battery, disk, internet, deadlines)
aur zaroori baat ho to User ko khud batata hai - lekin ADAB se:
  * DARWAZA (gate): quiet mode / raat ke quiet hours / full-screen (game,
    video, presentation) me sirf URGENT baat; baqi ruk kar 'catch-up' me.
  * Ek hi baat baar baar nahi (har check ka apna cooldown).
  * Live session ke andar timing live_mode tay karta hai (User ke bolne ke
    40s baad tak nahi bolta).
Is file me sirf faisle hain - bolne ka kaam app (_proactive_push) karta hai.
Koi bhi ghalti kabhi raise nahi hoti; tick() hamesha list lautata hai.
"""
import ctypes
import json
import shutil
import socket
import time
from datetime import date, datetime
from pathlib import Path

CHECK_EVERY = 60
STALE_AFTER = 6 * 3600          # itni purani ruki baat phenk do
COOLDOWN = {"batt_low": 1800, "batt_crit": 600, "batt_full": 6 * 3600,
            "disk": 12 * 3600, "net_down": 1800, "net_up": 60}


# ---------------- probes (asal laptop) ----------------

def battery():
    """(percent, plugged) ya None - ctypes GetSystemPowerStatus."""
    class _SPS(ctypes.Structure):
        _fields_ = [("AC", ctypes.c_ubyte), ("Flag", ctypes.c_ubyte),
                    ("Pct", ctypes.c_ubyte), ("Saver", ctypes.c_ubyte),
                    ("Life", ctypes.c_ulong), ("Full", ctypes.c_ulong)]
    s = _SPS()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)):
        return None
    if s.Pct == 255 or s.Flag == 128:      # battery hi nahi
        return None
    return int(s.Pct), s.AC == 1


def disk_free_gb(drive="C:\\"):
    return shutil.disk_usage(drive).free / 1e9


def online():
    for host in (("1.1.1.1", 53), ("8.8.8.8", 53)):
        try:
            socket.create_connection(host, timeout=2).close()
            return True
        except OSError:
            continue
    return False


def busy_state():
    """Windows khud batata hai: full-screen game/video, presentation, ya
    Focus Assist. Wapas: '' (free) ya wajah."""
    st = ctypes.c_int(0)
    try:
        if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(st)) != 0:
            return ""
    except Exception:
        return ""
    return {2: "full-screen app", 3: "full-screen game/video", 4: "presentation",
            6: "Windows quiet time"}.get(st.value, "")


# ---------------- state ----------------

def _sfile(base):
    return Path(base) / "shared" / "watch-state.json"


def load_state(base):
    try:
        return json.loads(_sfile(base).read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(base, st):
    try:
        p = _sfile(base)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(p)
    except Exception:
        pass


def quiet_until(base):
    return float(load_state(base).get("quiet_until", 0) or 0)


def set_quiet(base, minutes):
    st = load_state(base)
    st["quiet_until"] = time.time() + max(0, minutes) * 60 if minutes else 0
    save_state(base, st)
    return st["quiet_until"]


def set_enabled(base, on):
    st = load_state(base)
    st["off"] = not on
    save_state(base, st)


def _quiet_hours(now, base=None):
    """2026-12-10: Settings ke 'khamoshi ke ghante' (default 21:30-09:00) - sirf urgent."""
    if base is not None:
        try:
            import margus_prefs
            return margus_prefs.in_quiet_hours(base, now.timestamp())
        except Exception:
            pass
    h = now.hour
    return h >= 1 and h < 8


# ---------------- checks ----------------

def _due(st, key, now_ts, cd):
    return now_ts - float(st.setdefault("sent", {}).get(key, 0)) >= cd


def _mark(st, key, now_ts):
    st.setdefault("sent", {})[key] = now_ts


def checks(base, st, probes, now):
    """Abhi kya kehne layaq hai: [(key, text, urgent)]."""
    ts = now.timestamp()
    out = []
    # --- battery ---
    try:
        b = probes["battery"]()
    except Exception:
        b = None
    if b:
        pct, plugged = b
        if not plugged and pct <= 10 and _due(st, "batt_crit", ts, COOLDOWN["batt_crit"]):
            out.append(("batt_crit", f"Battery sirf {pct}% reh gayi hai aur charger nahi laga - "
                                     "abhi charger lagao warna laptop band ho jayega.", True))
        elif not plugged and pct <= 20 and _due(st, "batt_low", ts, COOLDOWN["batt_low"]):
            out.append(("batt_low", f"Battery {pct}% par aa gayi hai, charger laga lo.", False))
        if plugged and pct >= 100 and st.get("last_pct", 0) < 100 \
                and _due(st, "batt_full", ts, COOLDOWN["batt_full"]):
            out.append(("batt_full", "Battery poori 100% charge ho gayi hai.", False))
        if plugged:                       # charger lag gaya - agli dafa phir bata sake
            st.setdefault("sent", {}).pop("batt_low", None)
        st["last_pct"] = pct
    # --- disk ---
    try:
        free = probes["disk"]()
        if free < 5 and _due(st, "disk", ts, COOLDOWN["disk"]):
            out.append(("disk", f"C drive me sirf {free:.1f} GB jagah bachi hai - "
                                "kuch purani files saaf karni chahiye.", False))
    except Exception:
        pass
    # --- internet (2 baar lagataar band ho tab) ---
    try:
        up = probes["online"]()
        if not up:
            st["net_fail"] = int(st.get("net_fail", 0)) + 1
            if st["net_fail"] == 2 and _due(st, "net_down", ts, COOLDOWN["net_down"]):
                st["net_was_down"] = True
                out.append(("net_down", "Internet band ho gaya hai.", False))
        else:
            if st.get("net_was_down"):
                out.append(("net_up", "Internet wapas aa gaya hai.", False))
            st["net_fail"] = 0
            st["net_was_down"] = False
    except Exception:
        pass
    # --- deadlines (14/7/3/1/0 din par, din me ek dafa) ---
    try:
        _dl = probes.get("deadlines")
        for r in (_dl() if _dl else []):
            d = int(r.get("days", -1))
            if d not in (14, 7, 3, 1, 0):
                continue
            key = f"dl:{r.get('name')}:{r.get('expiry')}:{d}"
            if key in st.get("sent", {}):
                continue
            when = "aaj" if d == 0 else ("kal" if d == 1 else f"{d} din baad")
            out.append((key, f"Yaad-dihani: {r.get('name')} ki expiry {when} hai.", d <= 1))
    except Exception:
        pass
    return out


def tick(base, probes, now=None):
    """Ek chakkar. Wapas: (abhi_bolo: [text], ruki_hui_ginti, wajah).
    abhi_bolo me catch-up bhi shamil hota hai jab darwaza khule."""
    now = now or datetime.now()
    ts = now.timestamp()
    st = load_state(base)
    if st.get("off"):
        save_state(base, st)
        return [], 0, "band"
    found = checks(base, st, probes, now)
    reason = ""
    if float(st.get("quiet_until", 0) or 0) > ts:
        reason = "quiet mode"
    elif _quiet_hours(now, base):
        reason = "raat ke quiet hours"
    else:
        try:
            reason = probes["busy"]()
        except Exception:
            reason = ""
    pend = [p for p in st.get("pending", []) if ts - float(p.get("at", 0)) < STALE_AFTER]
    say = []
    for key, text, urgent in found:
        _mark(st, key, ts)
        if reason and not urgent:
            pend = [p for p in pend if p.get("key") != key] + [{"key": key, "text": text, "at": ts}]
        else:
            say.append(text)
    if not reason and pend:
        n = len(pend)
        say.append(("Jab aap masroof the, ye baatein ruki rahi: " if n > 1 else "Jab aap masroof the: ")
                   + " | ".join(p["text"] for p in pend))
        pend = []
    st["pending"] = pend
    st["last_tick"] = ts
    save_state(base, st)
    return say, len(pend), reason


def status_line(base):
    st = load_state(base)
    if st.get("off"):
        return "Khud bolna BAND hai (alerts off)."
    q = float(st.get("quiet_until", 0) or 0)
    parts = ["Khud bolna chalu hai (battery, disk, internet par nazar)."]
    if q > time.time():
        parts.append(f"Quiet mode {datetime.fromtimestamp(q).strftime('%I:%M %p')} tak.")
    pend = st.get("pending", [])
    if pend:
        parts.append(f"{len(pend)} baat(ein) ruki hui: " + " | ".join(p["text"] for p in pend))
    else:
        parts.append("Koi baat ruki hui nahi.")
    return " ".join(parts)


def default_probes(deadline_rows=None):
    p = {"battery": battery, "disk": disk_free_gb, "online": online, "busy": busy_state}
    if deadline_rows is not None:
        p["deadlines"] = deadline_rows
    return p
