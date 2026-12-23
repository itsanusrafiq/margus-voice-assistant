"""TALKER v1.1 (2026-11-08) - split pipeline + MOONH pipeline fix.

Fused Live session ki jagah teen alag hisse:
  KAAN   : ek Live session sirf transcription ke liye
           (mic -> gate -> inputTranscription).
  DIMAGH : Gemini text model, streaming. Faisla (naam/
           window) CODE me hota hai, audio banne se pehle -
           is liye koi jawab "roka" nahi jata.
  MOONH  : ek GARAM Live session, performer prompt ke sath.
           Dimagh ka har mukammal jumla F1 format me jata
           hai (Direction + quoted line) aur bola jata hai.
           v1.1: jumle PIPELINE hote hain - agla jumla tab
           bhejta hai jab pichle ki awaaz shuru ho jaye,
           turnComplete ka intezar nahi (jumlon ke beech
           2-3s khamoshi ka hal - atak fix 2026-11-08).

live_mode.py ke saare proven hisse reuse hote hain: Player,
_Gate, naam ki fehristein, persona/memory builders, tools ki
file wali hand-off (app waisa hi serve karta hai).

Switch: live_mode ke __main__ me hai - shared\\talker-on.txt
ho to ye engine chalta hai, warna purana fused Live.
"""

import asyncio
import base64
import json
import os
import re
import threading
import time
import urllib.request
from pathlib import Path

import live_mode as L

try:
    import margus_memory as MM
except Exception:
    MM = None

log = L.log
BASE = L.BASE
SHARED = BASE / "shared"
TALKTEST = SHARED / "talker-test.txt"

# LATENCY FIX (2026-11-12): dimagh sirf EK model - koi
# fallback NAHI. gemini-3.1-flash-lite naap me 35.4s TTFT
# de raha tha (jaal). Primary sust ho ya error de to WOHI
# model dobara azmao (bounded), dusra model kabhi nahi.
BRAIN_MODEL = "gemini-3.5-flash-lite"
BRAIN_ATTEMPTS = 2
BRAIN_TTFT_LIMIT = 15.0
WS_URL = ("wss://generativelanguage.googleapis.com/ws/"
          "google.ai.generativelanguage.v1beta."
          "GenerativeService.BidiGenerateContent")

MOUTH_MODEL = "gemini-2.5-flash-native-audio-preview-12-2025"

PERFORMER = (
    "You are a professional voice performer. You are NOT a "
    "conversational assistant. In each user message you will "
    "receive a direction sentence followed by a line in double "
    "quotes. Speak ONLY the quoted line, word for word, with "
    "the emotion from the direction. Never speak the "
    "direction. Never speak the quotation marks. Never answer "
    "questions. Never add or repeat any words.")

TALKER_EXTRA = """

[TALKER MODE - TEXT DIMAGH]
Tum ab bolne wale session me NAHI ho. Tum TEXT me jawab
likhte ho. Tumhara likha jawab screen par lafz-ba-lafz
jayega aur har mukammal jumla foran awaaz ban kar bolega.
Is liye:
- Pehla jumla CHHOTA rakho (5-12 alfaaz) taake awaaz jaldi
  shuru ho. Baqi tafseel baad wale jumlon me.
- Koi markdown, heading, bullet, table ya emoji NAHI -
  ye boli jane wali baat hai.
- Numbers, waqt aur tareekh hamesha alfaaz me likho.
- Har jumla mukammal rakho; adhoora jumla kabhi mat chhodo.
- Agar baat asal me tum se NAHI hai (TV, doston ki aapas ki
  guftagu, media ki awaaz) to jawab me SIRF ye likho:
  [[KHAMOSH]] - aur kuch nahi. Ye nishan kabhi aam jawab
  me mat likho.
- Jumle ki SHURUAAT me us ke ehsaas ka ek chhota tag
  brackets me TAB likho jab lehja asal me badalna ho,
  jaise [khushi se], [naram lehje me], [hairani se],
  [mazak me], [gusse me, daba kar], [aahista, sanjeeda],
  [tez, purjosh], [hans kar], [kahani sunane ke lehje me].
  Tag mood, awaaz ki bulandi aur raftaar ko mila kar bhi
  ban sakta hai. Ye tag sirf acting ki hidayat hai -
  jumle ka hissa nahi. Aam seedhi baat par tag ki zaroorat
  NAHI - baghair tag wala jumla natural lehje me bolega.
"""

_SLEEP_PHRASES = ("so jao", "band ho jao", "band karo",
                  "band kar do", "stop", "allah hafiz",
                  "khuda hafiz", "chup", "so jayo")


def _squash(text):
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def _named(text):
    low = (text or "").lower()
    sq = _squash(text)
    for n in L.Session._WAKE_NAMES:
        if not n:
            continue
        if n in low:
            return True
        ns = _squash(n)
        if ns and len(ns) >= 4 and ns in sq:
            return True
    return False


def _char_call(text):
    """Chhoti baat me kisi AUR character ka naam sab se pehle
    aye to usi ko bulaya gaya hai (fused wali mantaq)."""
    low = (text or "").lower()
    words = low.split()
    if len(words) > 6:
        return None
    cur = {"Charon": "Jarvis", "Iapetus": "Margus", "Algieba": "Margus",
           "Orus": "Margus", "Kore": "Anadia",
           "Aoede": "Anadia"}.get(L._voice_name())
    for ch, forms in L.Session._CHAR_FORMS.items():
        if ch == cur:
            continue
        for f in forms:
            if f in low:
                return ch
    return None


_VOICE_OF_CHAR = {"Jarvis": "Charon", "Margus": "Algieba",
                  "Anadia": "Aoede"}


class Talker:
    def __init__(self, key):
        self.key = key
        self.player = None
        self.mic_q = None
        self.brain_q = asyncio.Queue()
        self.mouth_q = asyncio.Queue()
        self.awake_until = time.time() + 90
        self.history = []
        self.shutdown = asyncio.Event()
        self.mouth_ws = None
        self.mouth_voice = None
        self.mouth_busy = False
        self.epoch = 0
        self.mouth_born = 0.0
        self._mouth_cur = None  # pipeline: chal raha turn
        self.talk = {"id": 0, "user": "", "text": "",
                     "done": True}
        self.ears_ws = None
        self._aec = None
        self._far16 = bytearray()
        self._far_carry = b""
        self._talk_at = 0.0
        self._turn_t = {}
        self._tool_seq = 0
        self._mouth_lock = None  # lazy - _mouth_ensure banata hai
        self._mouth_drop = False  # barge-in: purani awaaz roko

    # ---------------- SCREEN TEXT + BARGE-IN ----------------

    def _talk_write(self, force=False):
        now = time.time()
        if not force and now - self._talk_at < 0.2:
            return
        self._talk_at = now
        try:
            p = SHARED / "talker-live.json"
            tmp = SHARED / "talker-live.json.tmp"
            tmp.write_text(json.dumps(
                self.talk, ensure_ascii=False), encoding="utf-8")
            tmp.replace(p)
        except Exception:
            pass

    # ---------------- SELF-HEAL HEARTBEAT ----------------
    # (2026-11-12): asal dil ki dhadkan - har 5s me
    # talker-hb.json taaza hota hai, chahe kamre me
    # khamoshi ho. assistant_app ka TALKER WATCHDOG isi
    # ko parhta hai: beat band = talker khamosh mar gaya
    # (21:35 wali bimari - process zinda, andar sab band).
    # Saaf band hone par alive=False aakhri nishan banta
    # hai, taake watchdog saaf band ko maut na samjhe.

    def _hb_write(self, alive):
        try:
            p = SHARED / "talker-hb.json"
            tmp = SHARED / "talker-hb.json.tmp"
            tmp.write_text(json.dumps(
                {"ts": time.time(), "alive": bool(alive),
                 "pid": os.getpid()}), encoding="utf-8")
            tmp.replace(p)
        except Exception:
            pass

    async def _hb_loop(self):
        self._hb_write(True)
        while not self.shutdown.is_set():
            await asyncio.sleep(5)
            if self.shutdown.is_set():
                break
            self._hb_write(True)

    def _barge_in(self):
        self.epoch += 1
        try:
            if self.player is not None:
                self.player.clear()
        except Exception:
            pass
        while True:
            try:
                self.mouth_q.get_nowait()
            except Exception:
                break
        # LATENCY FIX (B2): moonh session band NAHI hota -
        # har rukawat par mehenga reconnect lagta tha. Awaaz
        # rokne ke liye player.clear() + epoch kaafi hai;
        # purane turn ki bachi awaaz receiver _mouth_drop se
        # rokta hai (us turn ke turnComplete/interrupted par
        # flag khud saaf ho jata hai).
        self._mouth_drop = True
        cur = self._mouth_cur
        self._mouth_cur = None
        if cur is not None:
            cur["first_audio"].set()
            cur["done"].set()
        log("TALKER BARGE-IN: purani baat kaat di - nayi baat "
            "suni jayegi (moonh session zinda rakha)")

    # ---------------- DIMAGH ----------------

    def _brain_system(self, user_text=""):
        try:
            # LATENCY 2026-11-29: packs sirf zaroorat ke (abhi ki baat +
            # pichhli 2 baatein, taake follow-up me bhi context rahe)
            recent = [user_text]
            try:
                for m in reversed(self.history):
                    if m.get("role") == "user":
                        recent.append(" ".join(
                            p.get("text", "") for p in m.get("parts", [])))
                        if len(recent) >= 3:
                            break
            except Exception:
                pass
            return (L.SYSTEM + L._lehja_rule() + L._memory_rule()
                    + L._claude_rule() + L._google_rule()
                    + L._wake_rule() + L._tools_rule()
                    + L._persona_rule() + L._lang_rule()
                    + L._memory_context() + L._prev_context()
                    + L._expert_context_for(" ".join(recent))
                    + TALKER_EXTRA)
        except Exception as e:
            log("TALKER: brain system banane me masla: " + str(e))
            return L.SYSTEM + TALKER_EXTRA

    def _sse_stream(self, model, body, evq):
        """urllib SSE ek thread me; events evq (asyncio.Queue)
        ko loop-safe bheje jate hain."""
        loop = asyncio.get_running_loop()

        def push(ev):
            loop.call_soon_threadsafe(evq.put_nowait, ev)

        def run():
            url = ("https://generativelanguage.googleapis.com"
                   f"/v1beta/models/{model}:streamGenerateContent"
                   "?alt=sse")
            req = urllib.request.Request(
                url, data=json.dumps(body).encode("utf-8"),
                headers={"Content-Type": "application/json",
                         "x-goog-api-key": self.key},
                method="POST")
            try:
                with urllib.request.urlopen(req, timeout=90) as r:
                    for raw in r:
                        line = raw.decode("utf-8", "replace").strip()
                        if line.startswith("data:"):
                            try:
                                push(("data", json.loads(line[5:])))
                            except Exception:
                                pass
                push(("done", None))
            except Exception as e:
                push(("error", f"{type(e).__name__}: {e}"))

        threading.Thread(target=run, daemon=True).start()

    @staticmethod
    def _split_sentences(buf, first):
        """Mukammal jumle kaato. (jumle, bachi hui buf)."""
        out = []
        while True:
            m = re.search(r"[.!?…](\s|$)", buf)
            need = 8 if (first and not out) else 14
            if m and m.start() >= need - 1:
                cut = m.start() + 1
                out.append(buf[:cut].strip())
                buf = buf[cut:].strip()
                continue
            if len(buf) > 200:
                cut = buf.rfind(" ", 0, 200)
                if cut < 40:
                    cut = 200
                out.append(buf[:cut].strip())
                buf = buf[cut:].strip()
                continue
            break
        return out, buf

    @staticmethod
    def _strip_tag(sentence):
        m = re.match(r"^\s*\[([^\]]{2,40})\]\s*", sentence)
        if m:
            return sentence[m.end():].strip(), m.group(1).strip()
        return sentence.strip(), None

    async def _wait_tool(self, file_id, name):
        res_path = L.TOOLS_DIR / f"res-{file_id}.json"
        limit = 60
        try:
            tt = L._tt_mod()
            if tt:
                limit = tt.deadline(name)
        except Exception:
            pass
        deadline = time.time() + limit
        prog_at = time.time() + 20
        prog_done = False
        while time.time() < deadline:
            if res_path.exists():
                try:
                    data = json.loads(
                        res_path.read_text(encoding="utf-8"))
                    result = str(data.get("result", ""))
                except Exception as e:
                    result = f"Tool result parhne me masla: {e}"
                try:
                    res_path.unlink()
                except Exception:
                    pass
                try:
                    (L.TOOLS_DIR / f"progress-{file_id}.json").unlink()
                except Exception:
                    pass
                return result
            if not prog_done and time.time() >= prog_at:
                prog_done = True
                try:
                    (L.TOOLS_DIR / f"progress-{file_id}.json"
                     ).write_text(json.dumps(
                         {"name": name, "since": time.time()}),
                         encoding="utf-8")
                except Exception:
                    pass
            await asyncio.sleep(0.15)
        try:
            (L.TOOLS_DIR / f"progress-{file_id}.json").unlink()
        except Exception:
            pass
        return (f"[[FAIL: timeout]] Tool '{name}' ne {limit} "
                "second me jawab nahi diya.")

    async def _run_tool(self, name, args):
        self._tool_seq += 1
        file_id = f"tk-{int(time.time() * 1000)}-{self._tool_seq}"
        log(f"TALKER TOOLCALL: {name} args="
            + json.dumps(args, ensure_ascii=False)[:150])
        if name == "end_live_session":
            try:
                L.STOP.write_text("end", encoding="utf-8")
            except Exception:
                pass
            return ("Live session band ho raha hai. Purana "
                    "MARGUS wapas aa jayega.")
        L.TOOLS_DIR.mkdir(parents=True, exist_ok=True)
        (L.TOOLS_DIR / f"req-{file_id}.json").write_text(
            json.dumps({"id": file_id, "name": name,
                        "args": args, "sent_at": time.time()},
                       ensure_ascii=False), encoding="utf-8")
        result = await self._wait_tool(file_id, name)
        log("TALKER TOOLRESULT " + name + ": " + result[:150])
        return result

    async def brain_turn(self, user_text, system_note=None):
        t0 = time.time()
        # LATENCY FIX (B1): moonh session dimagh ke SATH
        # parallel garam karo - pehla jumla tayyar hone tak
        # session pehle se jura ho, us ke baad na jude.
        asyncio.create_task(self._mouth_prewarm())
        my_epoch = self.epoch
        contents = list(self.history)
        if system_note:
            contents.append({"role": "user", "parts": [
                {"text": system_note + "\n\nUser: " + user_text}]})
        else:
            contents.append({"role": "user", "parts": [
                {"text": user_text}]})
        decls = []
        try:
            decls = L.TOOLS[0].get("functionDeclarations") or []
        except Exception:
            pass
        spoken_any = False
        for round_no in range(4):
            body = {
                "systemInstruction": {"parts": [
                    {"text": self._brain_system(user_text)}]},
                "contents": contents,
                "generationConfig": {"temperature": 0.7,
                                     "maxOutputTokens": 900},
            }
            if decls:
                body["tools"] = [{"functionDeclarations": decls}]
            text_all = ""
            buf = ""
            calls = []
            call_sigs = {}
            first_tok_at = None
            brain_ok = False
            for attempt in range(BRAIN_ATTEMPTS):
                # Har koshish ki apni queue: sust thread ke
                # purane events nayi koshish ko kharab na karen.
                evq = asyncio.Queue()
                self._sse_stream(BRAIN_MODEL, body, evq)
                err = None
                sust = False
                attempt_t0 = time.time()
                while True:
                    if first_tok_at is None:
                        # Pehle token ki hadd: sust dimagh par
                        # atakne ki bajaye wahi model dobara.
                        wait = BRAIN_TTFT_LIMIT - (
                            time.time() - attempt_t0)
                        if wait <= 0:
                            sust = True
                            break
                        try:
                            kind, payload = await asyncio.wait_for(
                                evq.get(), timeout=wait)
                        except asyncio.TimeoutError:
                            sust = True
                            break
                    else:
                        kind, payload = await evq.get()
                    if kind == "done":
                        break
                    if kind == "error":
                        err = payload
                        break
                    if first_tok_at is None:
                        first_tok_at = time.time()
                    cand = (payload.get("candidates") or [{}])[0]
                    parts = ((cand.get("content") or {})
                             .get("parts") or [])
                    if self.epoch != my_epoch:
                        log("TALKER BARGE: dimagh wala turn "
                            "chhod diya")
                        return
                    for part in parts:
                        if part.get("text"):
                            text_all += part["text"]
                            buf += part["text"]
                            sents, buf = self._split_sentences(
                                buf, not spoken_any)
                            for s in sents:
                                if s:
                                    spoken_any = True
                                    clean, drc = self._strip_tag(s)
                                    if clean:
                                        self.talk["text"] = (
                                            self.talk["text"]
                                            + " " + clean).strip()
                                        self._talk_write()
                                        await self.mouth_q.put(
                                            (clean, drc))
                        fc = part.get("functionCall")
                        if fc:
                            cname = fc.get("name") or ""
                            calls.append(
                                (cname, fc.get("args") or {}))
                            if part.get("thoughtSignature"):
                                call_sigs[cname] = \
                                    part["thoughtSignature"]
                if self.epoch != my_epoch:
                    log("TALKER BARGE: dimagh wala turn "
                        "chhod diya")
                    return
                if err is None and not sust:
                    brain_ok = True
                    break
                if sust:
                    log(f"TALKER BRAIN: {BRAIN_MODEL} ka pehla "
                        f"token {BRAIN_TTFT_LIMIT:.0f}s me na "
                        "aya - wahi model dobara azma raha hun")
                else:
                    log(f"TALKER BRAIN model {BRAIN_MODEL} "
                        f"masla: {err} - wahi model dobara "
                        "azma raha hun")
                text_all, buf, calls = "", "", []
                call_sigs = {}
                first_tok_at = None
            if not brain_ok:
                # Dono koshishen nakam - koi fallback model
                # NAHI (35s wala jaal band). Turn izzat se
                # chhod do; agli baat par phir koshish hogi.
                log("TALKER BRAIN: dimagh jawab na de saka "
                    "(bounded koshishen khatam) - turn chhod "
                    "diya, koi fallback nahi")
                self.talk["done"] = True
                self._talk_write(force=True)
                return
            if buf.strip():
                if buf.strip() != "[[KHAMOSH]]":
                    spoken_any = True
                    clean, drc = self._strip_tag(buf.strip())
                    if clean:
                        self.talk["text"] = (
                            self.talk["text"] + " " + clean).strip()
                        await self.mouth_q.put((clean, drc))
            reply = text_all.strip()
            if reply == "[[KHAMOSH]]" or reply.startswith("[[KHAMOSH]]"):
                log("TALKER FLOOR: baat hamare liye nahi - khamosh.")
                self.talk["done"] = True
                self._talk_write(force=True)
                return
            if first_tok_at:
                log(f"TALKER LATENCY: pehla token "
                    f"{first_tok_at - t0:.1f}s, kul dimagh "
                    f"{time.time() - t0:.1f}s")
            if not calls:
                self.talk["done"] = True
                self._talk_write(force=True)
                if user_text:
                    self.history.append({"role": "user", "parts": [
                        {"text": user_text}]})
                    self.history.append({"role": "model", "parts": [
                        {"text": self.talk["text"][:1500]}]})
                    self.history = self.history[-16:]
                return
            # tool round: natije de kar dobara stream.
            # thoughtSignature lazmi hai (Gemini 3.x qayda):
            # baghair is ke round-2 request 400 deti hai.
            mparts = []
            for n, a in calls:
                fp = {"functionCall": {"name": n, "args": a}}
                if call_sigs.get(n):
                    fp["thoughtSignature"] = call_sigs[n]
                mparts.append(fp)
            contents.append({"role": "model", "parts": mparts})
            resp_parts = []
            for n, a in calls:
                res = await self._run_tool(n, a)
                resp_parts.append({"functionResponse": {
                    "name": n, "response": {"result": res}}})
            contents.append({"role": "user", "parts": resp_parts})
        log("TALKER: tool rounds khatam (4) - ruk gaya.")

    # ---------------- MOONH ----------------

    async def _mouth_connect(self):
        import websockets
        voice = L._voice_name()
        ws = await websockets.connect(
            f"{WS_URL}?key={self.key}", max_size=32 * 1024 * 1024)
        setup = {"setup": {
            "model": f"models/{MOUTH_MODEL}",
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                # LATENCY 2026-11-29: bolne se pehle sochna band
                # (naap: pehli awaaz 1.9-2.4s -> 1.2-1.4s)
                "thinkingConfig": {"thinkingBudget": 0},
                "speechConfig": {"voiceConfig": {
                    "prebuiltVoiceConfig": {"voiceName": voice}}}},
            "systemInstruction": {"parts": [{"text": PERFORMER}]},
            "outputAudioTranscription": {},
        }}
        await ws.send(json.dumps(setup))
        ok = False
        for _ in range(12):
            msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=20))
            if "setupComplete" in msg:
                ok = True
                break
        if not ok:
            raise RuntimeError("mouth setup fail")
        self.mouth_ws = ws
        self.mouth_voice = voice
        self.mouth_born = time.time()
        log(f"TALKER MOONH tayyar (awaaz {voice})")
        return ws

    async def _mouth_ensure(self):
        """Garam moonh session tayyar rakho. Sender aur
        pre-connect dono isi lock se guzarte hain taake kabhi
        do session na ban jayen. Band sirf tab hota hai jab
        session ho hi na, awaaz badli ho, ya 480s rotation aa
        gaya ho - barge-in par NAHI (wo B2 wala naya qayda)."""
        if self._mouth_lock is None:
            self._mouth_lock = asyncio.Lock()
        async with self._mouth_lock:
            if (self.mouth_ws is not None
                    and self.mouth_voice == L._voice_name()
                    and time.time() - self.mouth_born <= 480):
                return self.mouth_ws
            if self.mouth_ws is not None:
                try:
                    await self.mouth_ws.close()
                except Exception:
                    pass
                self.mouth_ws = None
            return await self._mouth_connect()

    async def _mouth_prewarm(self):
        """B1: dimagh ke sochne ke dauran moonh pehle se jod
        do - pehla jumla ane par reconnect ka intezar na ho."""
        try:
            await self._mouth_ensure()
        except Exception as e:
            log(f"TALKER MOONH pre-connect masla: "
                f"{type(e).__name__}: {e}")

    async def mouth_sender(self):
        """Bhejne wala: jumle mouth_q se le kar foran Live turn
        bhejta hai. Agla jumla tab bhejta hai jab pichle jumle
        ki awaaz SHURU ho chuki ho (pehla audio chunk mil gaya)
        - turnComplete ka intezar NAHI karta. Is se jumlon ke
        beech 2-3s ki khamoshi khatam hoti hai: agle jumle ki
        awaaz pichle ki playback ke dauran hi banne lagti hai.
        Audio khud mouth_receiver tartib se player ko deta hai.
        """
        while not self.shutdown.is_set():
            try:
                sentence, drc = await asyncio.wait_for(
                    self.mouth_q.get(), timeout=0.5)
            except asyncio.TimeoutError:
                continue
            ep = self.epoch
            try:
                # Pichle turn ki awaaz shuru hone ka intezar
                # (barge-in ya turn khatam hone par event khul
                # jata hai; 10s sirf backstop hai).
                prev = self._mouth_cur
                if prev is not None and prev["ep"] == ep:
                    try:
                        await asyncio.wait_for(
                            prev["first_audio"].wait(), timeout=10)
                    except asyncio.TimeoutError:
                        log("TALKER MOONH: pichle jumle ki awaaz "
                            "10s me na ayi - agla bhej raha hun")
                if self.epoch != ep or self.shutdown.is_set():
                    continue
                ws = await self._mouth_ensure()
                clean = sentence.replace('"', "'").strip()
                if not clean:
                    continue
                direction = drc or ("natural, expressive, "
                                    "matching the emotion of "
                                    "the line")
                msg = (f"Direction: {direction}. Speak only the "
                       f"quoted line, word for word: \"{clean}\"")
                turn = {"ep": ep, "text": clean,
                        "t_send": time.time(),
                        "first_audio": asyncio.Event(),
                        "done": asyncio.Event()}
                self._mouth_cur = turn
                self.mouth_busy = True
                if self._mouth_drop:
                    # Purane turn ka turnComplete rah gaya ho
                    # to thora intezar, phir saaf - naya jumla
                    # rukna nahi chahiye.
                    for _ in range(30):
                        if not self._mouth_drop:
                            break
                        await asyncio.sleep(0.05)
                    self._mouth_drop = False
                await ws.send(json.dumps({"clientContent": {
                    "turns": [{"role": "user",
                               "parts": [{"text": msg}]}], 
                    "turnComplete": True}}))
            except Exception as e:
                self.mouth_busy = False
                self._mouth_cur = None
                log(f"TALKER MOONH masla: {type(e).__name__}: {e} - "
                    "jumla chhod kar naya session banega")
                _dead = self.mouth_ws
                self.mouth_ws = None
                try:
                    if _dead is not None:
                        await _dead.close()
                except Exception:
                    pass

    async def mouth_receiver(self):
        """Sunne wala: mouth_ws se audio chunks tartib se le kar
        player ko deta hai. Sender se alag task hai taake agla
        jumla bhejte waqt pichle ki awaaz rukey nahi."""
        while not self.shutdown.is_set():
            ws = self.mouth_ws
            if ws is None:
                await asyncio.sleep(0.1)
                continue
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=1.0)
            except asyncio.TimeoutError:
                continue
            except Exception:
                if self.mouth_ws is ws:
                    self.mouth_ws = None
                cur = self._mouth_cur
                if cur is not None:
                    cur["first_audio"].set()
                    cur["done"].set()
                await asyncio.sleep(0.1)
                continue
            try:
                m = json.loads(raw)
            except Exception:
                continue
            if "goAway" in m:
                log("TALKER MOONH: goAway - sentence ke "
                    "baad naya session banega")
                self._mouth_drop = False
                if self.mouth_ws is ws:
                    self.mouth_ws = None
                cur = self._mouth_cur
                if cur is not None:
                    cur["first_audio"].set()
                continue
            if (m.get("serverContent") or {}).get("interrupted"):
                # Server ne purana turn khud kaat diya -
                # bachi awaaz ka drop ab saaf.
                self._mouth_drop = False
                log("TALKER MOONH: purana turn server se "
                    "interrupted")
            sc = m.get("serverContent") or {}
            cur = self._mouth_cur
            for part in (sc.get("modelTurn") or {}).get("parts", []):
                data = (part.get("inlineData") or {}).get("data")
                if data:
                    if self._mouth_drop:
                        continue
                    if cur is not None and cur["ep"] != self.epoch:
                        continue
                    if cur is not None and not cur["first_audio"].is_set():
                        cur["first_audio"].set()
                        log(f"TALKER MOONH: pehli awaaz "
                            f"{time.time() - cur['t_send']:.1f}s me")
                    if self.player is not None and not L.MUTE.exists():
                        _pcm = base64.b64decode(data)
                        self.player.feed(_pcm)
                        self._far_note(_pcm)
            if sc.get("turnComplete"):
                self._mouth_drop = False
                if cur is not None:
                    cur["first_audio"].set()
                    cur["done"].set()
                    log(f"TALKER BOLA: {cur['text'][:70]}")
                    if self._mouth_cur is cur:
                        self._mouth_cur = None
                if self._mouth_cur is None and self.mouth_q.empty():
                    self.mouth_busy = False

    # ---------------- KAAN ----------------

    async def _ears_sender(self, ws, gate):
        while not self.shutdown.is_set():
            try:
                chunk = await asyncio.wait_for(
                    self.mic_q.get(), timeout=0.5)
            except asyncio.TimeoutError:
                if L.STOP.exists():
                    return
                if time.time() - getattr(
                        self, "_ears_last_send", 0) > 20:
                    self._ears_last_send = time.time()
                    try:
                        await ws.send(json.dumps(
                            {"realtimeInput": {"mediaChunks": [{
                                "mimeType": "audio/pcm;rate=16000",
                                "data": base64.b64encode(
                                    b"\x00" * 3200).decode(
                                        "ascii")}]}}))
                    except Exception:
                        return
                continue
            if L.MUTE.exists():
                continue
            fc = chunk
            try:
                if (self.player is not None
                        and len(self.player.buf) > 0
                        and L._Gate._rms(chunk) < 1600):
                    fc = b"\x00" * len(chunk)
            except Exception:
                pass
            if self._aec is not None and fc is chunk:
                fc = self._aec_apply(fc)
            try:
                for out_chunk in gate.feed(fc):
                    self._ears_last_send = time.time()
                    await ws.send(json.dumps({"realtimeInput": {
                        "mediaChunks": [{
                            "mimeType": "audio/pcm;rate=16000",
                            "data": base64.b64encode(
                                out_chunk).decode("ascii")}]}}))
            except Exception:
                return

    async def ears_loop(self):
        import websockets
        backoff = 2
        while not self.shutdown.is_set():
            ws = None
            try:
                ws = await websockets.connect(
                    f"{WS_URL}?key={self.key}",
                    max_size=32 * 1024 * 1024)
                setup = {"setup": {
                    "model": f"models/{L.MODEL}",
                    "generationConfig": {
                        "responseModalities": ["AUDIO"],
                        "thinkingConfig": {"thinkingBudget": 0},
                        "speechConfig": {"voiceConfig": {
                            "prebuiltVoiceConfig": {
                                "voiceName": "Aoede"}}}},
                    "systemInstruction": {"parts": [{"text":
                        "You are a transcription service. "
                        "Transcribe the user's speech exactly. "
                        "Do not reply."}]},
                    "inputAudioTranscription": {},
                    "realtimeInputConfig": {
                        "automaticActivityDetection": {
                            "disabled": False,
                            "startOfSpeechSensitivity":
                                "START_SENSITIVITY_HIGH",
                            "endOfSpeechSensitivity":
                                "END_SENSITIVITY_HIGH",
                            "prefixPaddingMs": 100,
                            "silenceDurationMs": 400}},
                    "contextWindowCompression": {
                        "triggerTokens": 100000,
                        "slidingWindow": {"targetTokens": 50000}},
                }}
                await ws.send(json.dumps(setup))
                got_setup = False
                for _ in range(12):
                    msg = json.loads(await asyncio.wait_for(
                        ws.recv(), timeout=20))
                    if "setupComplete" in msg:
                        got_setup = True
                        break
                if not got_setup:
                    raise RuntimeError("ears setup fail")
                log("TALKER KAAN tayyar - sun raha hun")
                self.ears_ws = ws
                backoff = 2
                gate = L._Gate()
                send_task = asyncio.create_task(
                    self._ears_sender(ws, gate))
                frags = []
                last_frag = 0.0
                try:
                    while not self.shutdown.is_set():
                        try:
                            raw = await asyncio.wait_for(
                                ws.recv(), timeout=1.0)
                        except asyncio.TimeoutError:
                            if frags and time.time() - last_frag > 1.2:
                                text = "".join(frags).strip()
                                frags = []
                                if text:
                                    await self._on_utterance(text)
                            if L.STOP.exists():
                                break
                            continue
                        m = json.loads(raw)
                        sc = m.get("serverContent") or {}
                        itx = sc.get("inputTranscription") or {}
                        if itx.get("text"):
                            frags.append(itx["text"])
                            last_frag = time.time()
                        if itx.get("finished"):
                            text = "".join(frags).strip()
                            frags = []
                            if text:
                                await self._on_utterance(text)
                finally:
                    send_task.cancel()
            except Exception as e:
                if self.shutdown.is_set():
                    break
                log(f"TALKER KAAN masla: {type(e).__name__}: {e} - "
                    f"{backoff}s baad dobara")
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 30)
            finally:
                if self.ears_ws is ws:
                    self.ears_ws = None
                if ws is not None:
                    try:
                        await ws.close()
                    except Exception:
                        pass

    # ---------------- CAMERA (BUILD 12) ----------------

    async def camera_loop(self):
        """Camera = talker ki ankh (BUILD 12). Flag file
        (live-camera-off.txt) MAUJOOD ho to camera band -
        default band hi hai. Flag na ho to frames KAAN wale
        session ko jate hain, taake model dekh kar bata sake.
        Gesture on ho to camera usi ka hai, ye peeche hat
        jata hai. cv2/camera na mile to sirf log - crash nahi."""
        try:
            import cv2
        except Exception:
            log("TALKER CAMERA: OpenCV nahi mila - ankh band.")
            return
        off_file = SHARED / "live-camera-off.txt"
        gesture_file = SHARED / "gesture-on.txt"
        cap = None
        try:
            while not self.shutdown.is_set():
                if off_file.exists() or gesture_file.exists():
                    if cap is not None:
                        try:
                            cap.release()
                        except Exception:
                            pass
                        cap = None
                        log("TALKER CAMERA OFF - ankh band "
                            "kar di.")
                    await asyncio.sleep(1)
                    continue
                ws = self.ears_ws
                if ws is None:
                    if cap is not None:
                        try:
                            cap.release()
                        except Exception:
                            pass
                        cap = None
                    await asyncio.sleep(1)
                    continue
                if cap is None:
                    cap = await asyncio.to_thread(
                        cv2.VideoCapture, 0, cv2.CAP_DSHOW)
                    if not cap.isOpened():
                        try:
                            cap.release()
                        except Exception:
                            pass
                        cap = None
                        await asyncio.sleep(2)
                        continue
                    log("TALKER CAMERA ON - ankh khul gayi hai.")
                ok, frame = await asyncio.to_thread(cap.read)
                if not ok or frame is None:
                    await asyncio.sleep(0.5)
                    continue
                h, w = frame.shape[:2]
                if w > 768:
                    frame = await asyncio.to_thread(
                        cv2.resize, frame,
                        (768, int(h * 768 / w)))
                ok2, buf = await asyncio.to_thread(
                    cv2.imencode, ".jpg", frame,
                    [cv2.IMWRITE_JPEG_QUALITY, 65])
                if not ok2:
                    continue
                payload = {"realtimeInput": {"mediaChunks": [{
                    "mimeType": "image/jpeg",
                    "data": base64.b64encode(
                        bytes(buf)).decode("ascii")}]}}
                try:
                    await ws.send(json.dumps(payload))
                except Exception:
                    await asyncio.sleep(1)
                await asyncio.sleep(1)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            log(f"TALKER CAMERA GHALTI: {type(e).__name__}: {e}")
        finally:
            if cap is not None:
                try:
                    cap.release()
                except Exception:
                    pass

    # ---------------- AEC / FAR REFERENCE (BUILD 12) ---------

    def _far_note(self, pcm24):
        """Moonh ki awaaz (24k) ko 16k bana kar far-reference
        buffer me rakho - AEC isi se goonj pehchanta hai."""
        try:
            import struct
            data = self._far_carry + pcm24
            n = (len(data) // 2 // 3) * 3
            if n <= 0:
                self._far_carry = data
                return
            self._far_carry = data[n * 2:]
            s = struct.unpack(f"<{n}h", data[:n * 2])
            out = bytearray()
            for i in range(0, n, 3):
                out += struct.pack(
                    "<hh", s[i], (s[i + 1] + s[i + 2]) // 2)
            self._far16 += out
            if len(self._far16) > 64000:
                del self._far16[:len(self._far16) - 64000]
        except Exception:
            pass

    def _aec_apply(self, chunk):
        """100ms mic chunk ko AEC se saaf karo. Far reference
        ~200ms peeche se liya jata hai (speaker/mic safar).
        Ghalti ho to chunk waisa hi wapas - kabhi crash nahi."""
        apm = self._aec
        if apm is None:
            return chunk
        try:
            need = len(chunk)
            back = need * 3  # maujooda chunk + 200ms peeche
            if len(self._far16) >= back:
                ref = bytes(self._far16[-back:-back + need])
            else:
                ref = b"\x00" * need
            out = bytearray()
            step = 320  # 10ms @16k s16
            for i in range(0, need, step):
                apm.process_reverse_stream(ref[i:i + step])
                r = apm.process_stream(chunk[i:i + step])
                out += r if r else chunk[i:i + step]
            return bytes(out)
        except Exception:
            self._aec = None
            log("TALKER AEC fail - baghair AEC chalega")
            return chunk

    # ---------------- FAISLA + BRAIN WORKER ----------------

    async def _on_utterance(self, text):
        log(f"TALKER SUNA: {text[:90]}")
        sw = _char_call(text)
        if sw:
            try:
                L.VOICE_FILE.write_text(
                    _VOICE_OF_CHAR[sw], encoding="utf-8")
                log(f"TALKER SWITCH: {sw} ko bulaya gaya")
            except Exception:
                pass
            self.awake_until = time.time() + 120
            if (self.mouth_busy or not self.mouth_q.empty()):
                self._barge_in()
            await self.brain_q.put((
                text,
                f"User ne tumhe naam le kar bulaya hai. Tum ab "
                f"{sw} ho. Apne andaaz me chhota sa salaam karo."))
            return
        named = _named(text)
        if named:
            self.awake_until = time.time() + 120
        addressed = (named or time.time() < self.awake_until
                     or time.time() - L._LAST_INJECT_AT[0] < 30)
        if not addressed:
            log("TALKER GATE: khamosh - naam nahi, window band.")
            return
        if (self.mouth_busy or not self.mouth_q.empty()
                or (self.player is not None
                    and len(self.player.buf) > 0)):
            self._barge_in()
        low = text.lower()
        if any(p in low for p in _SLEEP_PHRASES) and named:
            await self.brain_q.put((text, None))
            # jawab ke baad band: brain turn ke baad stop
            asyncio.get_running_loop().call_later(
                20, self._write_stop)
            return
        await self.brain_q.put((text, None))

    def _write_stop(self):
        try:
            L.STOP.write_text("end", encoding="utf-8")
        except Exception:
            pass

    async def brain_worker(self):
        while not self.shutdown.is_set():
            try:
                text, note = await asyncio.wait_for(
                    self.brain_q.get(), timeout=0.5)
            except asyncio.TimeoutError:
                continue
            self.talk = {"id": self.talk["id"] + 1,
                         "user": text or "", "text": "",
                         "done": False}
            self._talk_write(force=True)
            try:
                await self.brain_turn(text, note)
            except Exception as e:
                log(f"TALKER BRAIN masla: {type(e).__name__}: {e}")
            self._log_turns(text)
            if text and note is None:
                # Memory pass sirf ASAL user turn par (BUILD 9):
                # inject/relay wala text User ke apne alfaaz nahi
                # hote - un se fact banana hi test-fact wali
                # ghalti thi.
                asyncio.create_task(self._memory_pass(
                    text, self.talk.get("text") or ""))

    # ---------------- MEMORY (BUILD 8 + 9) ----------------

    @staticmethod
    def _fold_text(s):
        return re.sub(r"\s+", " ", (s or "").lower()).strip()

    def _existing_facts(self):
        facts = {}
        try:
            ctx = MM.build_context(6000)
            for line in ctx.splitlines():
                m = re.match(
                    r"- ([a-z0-9_]+(?::[a-z0-9_]+)+): (.*)$",
                    line)
                if m:
                    facts[m.group(1)] = m.group(2)
        except Exception:
            pass
        return facts

    def _conflict_note(self, key, old, new, evidence):
        try:
            rec = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"),
                   "key": key, "old": old, "new": new,
                   "evidence": evidence}
            with open(SHARED / "memory-conflicts.jsonl", "a",
                      encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except Exception:
            pass

    async def _memory_pass(self, user_text, reply_text):
        """Har asal guftagu ke baad ek sasta dimagh sirf memory
        ke liye: nayi/badli maloomat khud nikaal kar save. User
        ko 'yaad rakho' kehne ki zaroorat nahi. BUILD 9: model
        ab ACTIONS deta hai (CREATE/UPDATE/RETRACT/CONFLICT),
        aur har action pehle ek code VALIDATOR se guzarta hai -
        evidence User ke alfaaz ka asal hissa lazmi, key ka
        andaaz pakka, CONFLICT kabhi auto-save nahi."""
        if MM is None or not user_text:
            return
        try:
            ctx = ""
            try:
                ctx = MM.build_context()[:3000]
            except Exception:
                pass
            prompt = (
                "MAUJOODA YAAD (facts):\n" + ctx
                + "\n\nABHI KI GUFTAGU:\nUser: " + user_text
                + "\nMargus: " + (reply_text or "")
                + "\n\nIs guftagu se sirf wo maloomat nikalo jo "
                "aayenda yaad rakhne ke qabil hai: kisi cheez ki "
                "halat badli ho, koi faisla, waqt/tareekh, naya "
                "bandobast, logon ke bare me nayi baat.\n\n"
                "QAYDE:\n"
                "1. Key hamesha maujooda andaaz me ho: "
                "<domain>:<naam>, masalan kaam:website, "
                "user:schedule, person:ali. Badli hui baat ho "
                "to MAUJOODA key hi dobara istemal karo, nayi "
                "milti-julti key kabhi mat banao.\n"
                "2. Har action ke sath \"evidence\" lazmi hai - "
                "User ke apne alfaaz ka asal hissa, is hi turn "
                "se. Evidence na ho to action mat do.\n"
                "3. Sirf User ki baat se fact banao. Margus ki "
                "apni baat, mazaq, farzi misaal ya test wali baat "
                "se kabhi fact mat banao.\n"
                "4. Agar nayi baat maujooda fact se TAKRATI hai "
                "to use chup-chap overwrite mat karo - action "
                "CONFLICT do, nayi value \"conflict_value\" me "
                "do. Lekin agar User saaf taur par pehli baat ki "
                "ISLAAH kar raha ho (pehle ghalat thi, ab ye hai) "
                "to UPDATE do. Faisla User karega.\n"
                "5. Jo baat khatam ya ghalat ho gayi ho, us par "
                "RETRACT do.\n"
                "6. Jo baat pehle se bilkul waisi hi maujood ho, "
                "us par koi action mat do.\n\n"
                "Value chhota aur saaf rakho, tareekh ke sath "
                "jahan waqt ki baat ho. Jawab SIRF ye JSON array "
                "ho, aur kuch nahi: "
                "[{\"action\": \"CREATE|UPDATE|RETRACT|"
                "CONFLICT\", \"key\": \"...\", \"value\": "
                "\"...\", \"evidence\": \"...\", "
                "\"conflict_value\": \"...\"}] "
                "Kuch na ho to []. \"value\" CREATE/UPDATE me "
                "poori nayi value ho; \"conflict_value\" sirf "
                "CONFLICT me do.")
            body = {
                "systemInstruction": {"parts": [{"text":
                    "Tum Margus ke memory keeper ho. Sirf JSON "
                    "array jawab dete ho, aur kuch nahi."}]},
                "contents": [{"role": "user",
                              "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.1,
                                     "maxOutputTokens": 800},
            }
            evq = asyncio.Queue()
            self._sse_stream(BRAIN_MODEL, body, evq)
            text = ""
            while True:
                kind, payload = await asyncio.wait_for(
                    evq.get(), timeout=40)
                if kind == "done":
                    break
                if kind == "error":
                    log("TALKER MEMORY pass masla: " + str(payload))
                    return
                cand = (payload.get("candidates") or [{}])[0]
                for part in ((cand.get("content") or {})
                             .get("parts") or []):
                    if part.get("text"):
                        text += part["text"]
            m = re.search(r"\[.*\]", text, re.S)
            if not m:
                return
            items = json.loads(m.group(0))
            facts = self._existing_facts()
            folded_user = self._fold_text(user_text)
            for it in items[:5]:
                if not isinstance(it, dict):
                    continue
                act = str(it.get("action") or "").strip().upper()
                k = str(it.get("key") or "").strip().lower()
                v = str(it.get("value") or "").strip()
                ev = str(it.get("evidence") or "").strip()
                cv = str(it.get("conflict_value") or "").strip()
                # ---- VALIDATOR (BUILD 9): save se pehle ----
                if act not in ("CREATE", "UPDATE", "RETRACT",
                               "CONFLICT"):
                    log("TALKER MEMORY DROP: action na-maalom '"
                        + act + "'")
                    continue
                if not re.fullmatch(
                        r"[a-z0-9_]+(:[a-z0-9_]+)+", k):
                    log("TALKER MEMORY DROP: key format ghalat '"
                        + k + "'")
                    continue
                if not ev or self._fold_text(ev) not in folded_user:
                    log("TALKER MEMORY DROP: evidence User ke "
                        "alfaaz me nahi '" + k + "'")
                    continue
                if act == "CREATE":
                    if k in facts:
                        log("TALKER MEMORY DROP: CREATE par key "
                            "pehle se hai '" + k + "'")
                        continue
                    if not v:
                        continue
                    MM.remember(k, v, evidence=ev[:300],
                                source="talker-auto")
                    facts[k] = v
                    log(f"TALKER MEMORY: fact save '{k}' = "
                        + v[:60])
                elif act == "UPDATE":
                    if k not in facts:
                        log("TALKER MEMORY DROP: UPDATE par key "
                            "nahi mili '" + k + "'")
                        continue
                    if not v:
                        continue
                    MM.remember(k, v, evidence=ev[:300],
                                source="talker-auto")
                    facts[k] = v
                    log(f"TALKER MEMORY: fact update '{k}' = "
                        + v[:60])
                elif act == "RETRACT":
                    if k not in facts:
                        continue
                    MM.forget(k)
                    del facts[k]
                    log(f"TALKER MEMORY: fact retract '{k}'")
                elif act == "CONFLICT":
                    if k not in facts:
                        continue
                    newv = cv or v
                    self._conflict_note(k, facts.get(k, ""),
                                        newv, ev)
                    log(f"TALKER MEMORY CONFLICT: '{k}' nayi "
                        "baat=" + newv[:60]
                        + " - faisla User karega")
        except Exception as e:
            log(f"TALKER MEMORY pass fail: {type(e).__name__}: {e}")

    def _log_turns(self, user_text):
        if MM is None:
            return
        try:
            ch = L.CHAR_OF_VOICE.get(L._voice_name(), "")
            if user_text:
                MM.log_turn("user", user_text, character=ch)
            spoken = (self.talk.get("text") or "").strip()
            if spoken:
                MM.log_turn("assistant", spoken, character=ch)
        except Exception:
            pass

    # ---------------- INJECT / TEST / STOP ----------------

    async def inject_worker(self):
        while not self.shutdown.is_set():
            try:
                for path, tag in ((L.INJECT, "INJECT"),
                                  (L.INJECT_QUEUE, "QUEUE")):
                    if path.exists():
                        text = path.read_text(
                            encoding="utf-8",
                            errors="replace").strip()
                        if text:
                            L._LAST_INJECT_AT[0] = time.time()
                            self.awake_until = time.time() + 120
                            await self.brain_q.put((
                                text,
                                "Ye peeche se aya hua natija/khabar "
                                "hai. Ise apne andaaz me User ko "
                                "batao."))
                            log(f"TALKER {tag} dimagh ko diya")
                        try:
                            path.unlink()
                        except Exception:
                            pass
                if TALKTEST.exists():
                    text = TALKTEST.read_text(
                        encoding="utf-8", errors="replace").strip()
                    try:
                        TALKTEST.unlink()
                    except Exception:
                        pass
                    if text:
                        log("TALKER TEST utterance: " + text[:60])
                        await self._on_utterance(text)
            except Exception:
                pass
            await asyncio.sleep(0.5)

    async def stop_worker(self):
        while not L.STOP.exists():
            await asyncio.sleep(0.5)
        log("TALKER: stop file mili - band ho raha hun")
        self.shutdown.set()

    # ---------------- MAIN ----------------

    async def run(self):
        import sounddevice as sd
        try:
            self.player = L.Player()
            self.player.start()
        except Exception as e:
            log(f"TALKER SPEAKER FAIL: {e}")
            self._hb_write(False)
            return
        self.mic_q = asyncio.Queue(maxsize=50)
        self._hb_write(True)
        loop = asyncio.get_running_loop()

        def cb(indata, frames, tinfo, status):
            try:
                loop.call_soon_threadsafe(
                    self.mic_q.put_nowait, bytes(indata))
            except Exception:
                pass

        mic = None
        try:
            mic = sd.RawInputStream(
                samplerate=16000, channels=1, dtype="int16",
                blocksize=1600, callback=cb)
            mic.start()
            log("TALKER MIC ON")
        except Exception as e:
            log(f"TALKER MIC FAIL: {e} - sirf inject chalega")
        if (SHARED / "aec-on.txt").exists():
            try:
                import aec_audio_processing as _aap
                _apm = _aap.AudioProcessor(
                    enable_aec=True, enable_ns=False,
                    enable_agc=False, enable_vad=False)
                _apm.set_stream_format(16000, 1)
                _apm.set_reverse_stream_format(16000, 1)
                try:
                    _apm.set_stream_delay(120)
                except Exception:
                    pass
                self._aec = _apm
                log("TALKER AEC ON - goonj saaf hogi (flag)")
            except Exception as e:
                log(f"TALKER AEC FAIL: {type(e).__name__}: {e} "
                    "- baghair AEC chalega")
        tasks = [
            asyncio.create_task(self.ears_loop()),
            asyncio.create_task(self.brain_worker()),
            asyncio.create_task(self.mouth_sender()),
            asyncio.create_task(self.mouth_receiver()),
            asyncio.create_task(self.inject_worker()),
            asyncio.create_task(self.stop_worker()),
            asyncio.create_task(self.camera_loop()),
            asyncio.create_task(self._hb_loop()),
        ]
        # Shuru ka salaam - poori chain ki pehli parakh bhi hai
        await self.brain_q.put((
            "",
            "Session abhi shuru hua hai. Apne character ke "
            "andaaz me EK chhota sa salaam karo - sirf ek jumla. "
            "Koi sawal mat poochho."))
        try:
            await self.shutdown.wait()
        finally:
            for t in tasks:
                t.cancel()
            self._hb_write(False)
            try:
                if mic is not None:
                    mic.stop()
                    mic.close()
            except Exception:
                pass
            try:
                self.player.stop()
            except Exception:
                pass
            if MM is not None:
                try:
                    MM.end_session(
                        "Talker session (BUILD 8)",
                        character=L.CHAR_OF_VOICE.get(
                            L._voice_name(), ""))
                except Exception:
                    pass
            log("TALKER BAND")


def main():
    key = L.KEY_FILE.read_text(encoding="utf-8").strip()
    if len(key) < 10:
        log("TALKER KEY MISSING")
        return
    log("TALKER v1 shuru - split pipeline (kaan/dimagh/moonh)")
    asyncio.run(Talker(key).run())
