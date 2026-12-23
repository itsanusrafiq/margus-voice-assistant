# -*- coding: utf-8 -*-
"""margus_google.py - Margus ka APNA Google connection (Build 2.15 DRAFT).

Gmail + Google Calendar, seedha Google APIs se, OAuth2 desktop flow.
Bech me Muse NAHI hai - ye User ka hukm hai (2026-10-28): email aur
calendar Margus khud karega.

Sirf stdlib: urllib, http.server, webbrowser, hashlib (PKCE), ctypes
(Windows DPAPI - refresh token encrypt karke rakhne ke liye).
Koi nayi library NAHI - codebase ka maujooda urllib pattern hi hai.

Files (BASE = app folder, live_mode.py wala pattern):
  google-client.json : Cloud Console se download (client_id/secret)
  google-token.json  : access token + DPAPI-encrypted refresh token

STATUS: DRAFT - masters me NAHI lagaya gaya. Deploy Build 2.15 me
User ke go-ahead ke baad hoga.
"""
import base64
import ctypes
import ctypes.wintypes as wt
import hashlib
import json
import os
import secrets
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

if getattr(sys, "frozen", False):
    BASE = Path(sys.executable).resolve().parent
else:
    BASE = Path(__file__).resolve().parent

CLIENT_FILE = BASE / "google-client.json"
TOKEN_FILE = BASE / "google-token.json"
LOG = BASE / "shared" / "live-mode-log.txt"

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
GMAIL = "https://gmail.googleapis.com/gmail/v1/users/me"
CAL = "https://www.googleapis.com/calendar/v3"

# Jitne kam scopes, utna behtar. gmail.readonly RESTRICTED hai -
# DESIGN.md Section 8 me is ka poora risk likha hai.
SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/calendar.events",
]

_LOCK = threading.Lock()
_LAST_LIST = {}   # number (1,2,3...) -> message id, read_email ke liye


def log(msg):
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write("[google] " + str(msg) + "\n")
    except Exception:
        pass


class GoogleError(Exception):
    """User ko sunane ke qabil saaf ghalti (Roman Urdu)."""


# ---------------------------------------------------------------- DPAPI
class _BLOB(ctypes.Structure):
    _fields_ = [("cbData", wt.DWORD),
                ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi_encrypt(text):
    """Windows DPAPI - sirf isi Windows user ke andar khulta hai."""
    data = text.encode("utf-8")
    buf = ctypes.create_string_buffer(data, len(data))
    bin_ = _BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(
        ctypes.c_char)))
    out = _BLOB()
    if not ctypes.windll.crypt32.CryptProtectData(
            ctypes.byref(bin_), None, None, None, None, 0,
            ctypes.byref(out)):
        raise GoogleError("Token encrypt nahi ho saka (DPAPI fail).")
    try:
        raw = ctypes.string_at(out.pbData, out.cbData)
        return base64.b64encode(raw).decode("ascii")
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


def _dpapi_decrypt(b64):
    raw = base64.b64decode(b64.encode("ascii"))
    buf = ctypes.create_string_buffer(raw, len(raw))
    bin_ = _BLOB(len(raw), ctypes.cast(buf, ctypes.POINTER(
        ctypes.c_char)))
    out = _BLOB()
    if not ctypes.windll.crypt32.CryptUnprotectData(
            ctypes.byref(bin_), None, None, None, None, 0,
            ctypes.byref(out)):
        raise GoogleError(
            "Saved Google token khul nahi saka - dobara connect "
            "karna hoga (google_connect).")
    try:
        return ctypes.string_at(
            out.pbData, out.cbData).decode("utf-8")
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


# ---------------------------------------------------------------- files
def _client():
    if not CLIENT_FILE.exists():
        raise GoogleError(
            "Google client file (google-client.json) app folder me "
            "nahi hai. Pehle ek dafa Google ka setup karna hoga "
            "(Google Cloud se client file). User ko saaf batao ke ye setup abhi baqi hai.")
    try:
        d = json.loads(CLIENT_FILE.read_text(encoding="utf-8"))
        c = d.get("installed") or d.get("web") or {}
        return c["client_id"], c["client_secret"]
    except Exception:
        raise GoogleError("google-client.json parhi nahi ja saki.")


def _load_token():
    if not TOKEN_FILE.exists():
        return None
    try:
        return json.loads(TOKEN_FILE.read_text(encoding="utf-8"))
    except Exception:
        return None


def _save_token(tok):
    # Wave 4: access token bhi DPAPI-encrypted mehfooz ho
    # (pehle saaf para rehta tha); write ATOMIC (tmp+replace)
    # - beech me crash par file kharab na ho.
    t = dict(tok)
    if t.get("access"):
        t["access_enc"] = _dpapi_encrypt(t.pop("access"))
    tmp = TOKEN_FILE.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(t, ensure_ascii=False, indent=1),
        encoding="utf-8")
    os.replace(tmp, TOKEN_FILE)


def connected():
    t = _load_token()
    return bool(t and t.get("refresh_enc"))



# ---------------------------------------------------------------- HTTP
def _post_form(url, data):
    body = urllib.parse.urlencode(data).encode("utf-8")
    req = urllib.request.Request(
        url, data=body, method="POST",
        headers={"Content-Type":
                 "application/x-www-form-urlencoded"})
    try:
        # NOTE: _urlopen2 (unverified-SSL fallback) yahan NAHI -
        # Google calls hamesha verified SSL par hongi.
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(
                e.read().decode("utf-8")).get("error", "")
        except Exception:
            err = ""
        if err == "invalid_grant":
            raise GoogleError(
                "Google ka connection khatam ho gaya hai - dobara "
                "connect karna hoga. Mujhe bolo: Google connect karo.")
        raise GoogleError("Google ne jawab nahi diya (HTTP "
                          + str(e.code) + "). Thodi der baad "
                          "dobara koshish karo.")
    except urllib.error.URLError:
        raise GoogleError(
            "Internet nahi chal raha - Google tak baat nahi "
            "pohanchi. WiFi check karo.")


def _refresh(tok):
    cid, secret = _client()
    refresh = _dpapi_decrypt(tok["refresh_enc"])
    d = _post_form(TOKEN_URL, {
        "client_id": cid, "client_secret": secret,
        "refresh_token": refresh, "grant_type": "refresh_token"})
    tok["access"] = d["access_token"]
    tok["expires_at"] = time.time() + int(d.get("expires_in", 3600))
    # Wave 4: Google naya refresh_token de to purana phenkna
    # band - naya re-encrypt karke mehfooz karo.
    if d.get("refresh_token"):
        tok["refresh_enc"] = _dpapi_encrypt(d["refresh_token"])
    _save_token(tok)
    return tok["access"]


def access_token():
    """Valid access token do - zaroorat par khud refresh karke."""
    with _LOCK:
        tok = _load_token()
        if not tok or not tok.get("refresh_enc"):
            raise GoogleError(
                "Google abhi connect nahi hai. Pehle connect karna "
                "hoga - mujhe bolo: Google connect karo.")
        if tok.get("expires_at", 0) - time.time() > 300:
            # Wave 4: mehfooz access token access_enc me hai.
            if tok.get("access_enc"):
                return _dpapi_decrypt(tok["access_enc"])
            if tok.get("access"):
                return tok["access"]
        return _refresh(tok)


def _api(method, url, body=None, _retry=True):
    token = access_token()
    data = None
    headers = {"Authorization": "Bearer " + token}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(
        url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        if e.code == 401 and _retry:
            tok = _load_token()
            tok["expires_at"] = 0
            _save_token(tok)
            return _api(method, url, body, _retry=False)
        if e.code == 403:
            raise GoogleError(
                "Google ne ye kaam rok diya (403) - quota ya "
                "permission ka masla ho sakta hai.")
        raise GoogleError("Google API ghalti (HTTP "
                          + str(e.code) + ").")
    except urllib.error.URLError:
        raise GoogleError(
            "Internet nahi chal raha - Google tak baat nahi "
            "pohanchi. WiFi check karo.")


# ---------------------------------------------------------------- OAuth
def connect():
    """Pehli dafa ka consent flow. Browser User ke samne khulega -
    sign-in aur Allow SIRF User karega. Natija string wapas."""
    cid, secret = _client()
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode("ascii")).digest()
    ).rstrip(b"=").decode("ascii")
    state = secrets.token_urlsafe(16)
    got = {}

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(
                urllib.parse.urlparse(self.path).query)
            got.update({k: v[0] for k, v in q.items()})
            msg = ("Margus: Google connect ho gaya. Ye tab band "
                   "kar sakte hain.").encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; "
                             "charset=utf-8")
            self.send_header("Content-Length", str(len(msg)))
            self.end_headers()
            self.wfile.write(msg)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    port = srv.server_address[1]
    redirect = "http://127.0.0.1:" + str(port) + "/"
    params = {
        "client_id": cid, "redirect_uri": redirect,
        "response_type": "code", "scope": " ".join(SCOPES),
        "access_type": "offline", "prompt": "consent",
        "state": state, "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    webbrowser.open(AUTH_URL + "?" + urllib.parse.urlencode(params))
    srv.timeout = 300
    deadline = time.time() + 300
    while time.time() < deadline and "code" not in got \
            and "error" not in got:
        srv.handle_request()
    srv.server_close()
    if got.get("state") != state or "code" not in got:
        return ("Google connect nahi ho saka - consent pura nahi "
                "hua. Dobara koshish karne ke liye bolo: Google "
                "connect karo.")
    d = _post_form(TOKEN_URL, {
        "client_id": cid, "client_secret": secret,
        "code": got["code"], "grant_type": "authorization_code",
        "redirect_uri": redirect, "code_verifier": verifier})
    if "refresh_token" not in d:
        return ("Access token mil gaya lekin refresh token nahi "
                "mila - dobara connect karna hoga.")
    tok = {"refresh_enc": _dpapi_encrypt(d["refresh_token"]),
           "access": d["access_token"],
           "expires_at": time.time() + int(d.get("expires_in", 3600)),
           "scope": d.get("scope", "")}
    _save_token(tok)
    log("Google connected.")
    try:
        prof = _api("GET", GMAIL + "/profile")
        mail = prof.get("emailAddress", "")
    except Exception:
        mail = ""
    return ("Google connect ho gaya hai"
            + ((" - account: " + mail) if mail else "")
            + ". Ab email aur calendar main khud kar sakta hun.")


def status():
    if not connected():
        return ("Google abhi connect NAHI hai. Connect karne ke "
                "liye bolo: Google connect karo.")
    try:
        prof = _api("GET", GMAIL + "/profile")
        return ("Google connected hai - account: "
                + prof.get("emailAddress", "?")
                + ", kul emails: "
                + str(prof.get("messagesTotal", "?")) + ".")
    except GoogleError as e:
        return str(e)



# ---------------------------------------------------------------- Gmail
def send_email(to, subject, body):
    to = (to or "").strip()
    if not to or "@" not in to:
        return "Email ka sahi pata (to) nahi mila."
    msg = EmailMessage()
    msg["To"] = to
    msg["Subject"] = (subject or "").strip()
    msg.set_content(body or "")
    raw = base64.urlsafe_b64encode(
        msg.as_bytes()).decode("ascii")
    _api("POST", GMAIL + "/messages/send", {"raw": raw})
    log("Email sent to " + to)
    return ("Email bhej di gayi hai - " + to + " ko"
            + ((", subject: " + subject.strip())
               if (subject or "").strip() else "") + ".")


def _headers(payload):
    out = {}
    for h in (payload or {}).get("headers", []):
        out[h.get("name", "").lower()] = h.get("value", "")
    return out


def list_email(query="", max_results=8):
    q = urllib.parse.urlencode(
        {"q": query or "", "maxResults": max(1, min(20,
                                                    max_results))})
    d = _api("GET", GMAIL + "/messages?" + q)
    msgs = d.get("messages", [])
    if not msgs:
        return ("Koi email nahi mili"
                + ((" is search par: " + query) if query else "")
                + ".")
    _LAST_LIST.clear()
    lines = [str(len(msgs)) + " email mili hain:"]
    for i, m in enumerate(msgs, 1):
        _LAST_LIST[i] = m["id"]
        try:
            full = _api("GET", GMAIL + "/messages/" + m["id"]
                        + "?format=metadata&metadataHeaders=From"
                          "&metadataHeaders=Subject"
                          "&metadataHeaders=Date")
            h = _headers(full.get("payload"))
            frm = h.get("from", "?").split("<")[0].strip() or "?"
            lines.append(str(i) + ". " + frm + " - "
                         + (h.get("subject") or "(no subject)"))
        except Exception:
            lines.append(str(i) + ". (details nahi milen)")
    lines.append("Parhne ke liye number bolo, jaise: email "
                 "number 2 parho.")
    return "\n".join(lines)


def _body_text(payload):
    """payload se text/plain hissa nikalo (na mile to html saaf)."""
    if not payload:
        return ""
    mime = payload.get("mimeType", "")
    body = payload.get("body", {})
    if mime == "text/plain" and body.get("data"):
        return _b64(body["data"])
    for part in payload.get("parts", []) or []:
        t = _body_text(part)
        if t:
            return t
    if mime == "text/html" and body.get("data"):
        import re
        html = _b64(body["data"])
        return re.sub(r"<[^>]+>", " ",
                      html).replace("  ", " ").strip()
    return ""


def _b64(data):
    data += "=" * (-len(data) % 4)
    try:
        return base64.urlsafe_b64decode(
            data.encode("ascii")).decode("utf-8", "replace")
    except Exception:
        return ""


def read_email(which):
    """which = list wala number (1,2..) ya seedha message id."""
    mid = None
    s = str(which or "").strip()
    if s.isdigit() and int(s) in _LAST_LIST:
        mid = _LAST_LIST[int(s)]
    elif s:
        mid = s
    if not mid:
        return ("Kaun si email parhun? Pehle email list dekho, "
                "phir number bolo.")
    d = _api("GET", GMAIL + "/messages/" + mid + "?format=full")
    h = _headers(d.get("payload"))
    txt = _body_text(d.get("payload")) or d.get("snippet", "")
    if len(txt) > 3000:
        txt = txt[:3000] + "\n... (email lambi hai, baqi hissa "
        "nahi parha)"
    return ("Email - bhejne wala: " + h.get("from", "?")
            + "\nSubject: " + (h.get("subject") or "(no subject)")
            + "\nTareekh: " + h.get("date", "?")
            + "\n\n" + txt)


# ---------------------------------------------------------------- Calendar
def _fmt_when(ev):
    st = ev.get("start", {})
    if st.get("dateTime"):
        try:
            dt = datetime.fromisoformat(
                st["dateTime"].replace("Z", "+00:00"))
            return dt.astimezone().strftime("%a %d %b, %I:%M %p")
        except Exception:
            return st["dateTime"]
    if st.get("date"):
        try:
            dt = datetime.fromisoformat(st["date"])
            return dt.strftime("%a %d %b (poora din)")
        except Exception:
            return st["date"]
    return "?"


def list_events(days=7, max_results=10):
    now = datetime.now(timezone.utc)
    q = urllib.parse.urlencode({
        "timeMin": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "timeMax": (now + timedelta(days=max(1, days))).strftime(
            "%Y-%m-%dT%H:%M:%SZ"),
        "singleEvents": "true", "orderBy": "startTime",
        "maxResults": max(1, min(50, max_results))})
    d = _api("GET", CAL + "/calendars/primary/events?" + q)
    items = d.get("items", [])
    if not items:
        return ("Agle " + str(days) + " din me calendar par koi "
                "event nahi hai.")
    lines = ["Agle " + str(days) + " din ke events:"]
    for i, ev in enumerate(items, 1):
        line = (str(i) + ". " + _fmt_when(ev) + " - "
                + (ev.get("summary") or "(bina naam)"))
        if ev.get("location"):
            line += " (" + ev["location"] + ")"
        lines.append(line)
    return "\n".join(lines)


def create_event(summary, start_iso, end_iso,
                 description="", location=""):
    summary = (summary or "").strip()
    if not summary:
        return "Event ka naam/title nahi mila."

    def _parse(s):
        dt = datetime.fromisoformat(
            (s or "").strip().replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(
                tzinfo=datetime.now().astimezone().tzinfo)
        return dt

    try:
        st = _parse(start_iso)
        en = _parse(end_iso)
    except Exception:
        return ("Event ka waqt samajh nahi aya. ISO format me do, "
                "jaise 2026-10-29T15:00:00.")
    if en <= st:
        en = st + timedelta(hours=1)
    body = {"summary": summary,
            "start": {"dateTime": st.isoformat()},
            "end": {"dateTime": en.isoformat()}}
    if description:
        body["description"] = description
    if location:
        body["location"] = location
    ev = _api("POST", CAL + "/calendars/primary/events", body)
    log("Calendar event created: " + summary)
    return ("Calendar event ban gaya hai: '" + summary + "' - "
            + _fmt_when(ev) + ".")
