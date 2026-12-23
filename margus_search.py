"""GOOGLE ANSWER (2026-12-08) - taaza maloomat Google Search se.

Kyun alag: Live session me functions + googleSearch EK SATH hon to har
function call par Gemini 1011 "Internal error" deta hai (test 6/6: awaaz
aur likhi baat dono). Isliye asal session me sirf functions; search ka
kaam ye chhota alag Live session karta hai (sirf googleSearch - ye jorr
chalta hai, aur free key par REST wali search ka quota hai hi nahi).

answer(base, question) -> "[[OK]] ..." / "[[FAIL: ...]] ..."
"""
import asyncio
import json
import threading
import time
from pathlib import Path

MODEL = "gemini-2.5-flash-native-audio-preview-12-2025"
URL = ("wss://generativelanguage.googleapis.com/ws/"
       "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent")


def _sys_text():
    return ("You are a research helper. ALWAYS use Google Search for the question. "
            "Then answer in ONE short factual sentence (max 25 words) in Roman Urdu with exact "
            "numbers, names and the date of the information. No greetings. "
            "Today is " + time.strftime("%A %d %B %Y, %I:%M %p") + " in Pakistan.")


async def _ask(key, question, timeout):
    import websockets
    async with websockets.connect(URL + "?key=" + key, max_size=None,
                                  open_timeout=15) as ws:
        await ws.send(json.dumps({"setup": {
            "model": f"models/{MODEL}",
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "thinkingConfig": {"thinkingBudget": 0}},
            "systemInstruction": {"parts": [{"text": _sys_text()}]},
            "tools": [{"googleSearch": {}}],
            "outputAudioTranscription": {}}}))
        await asyncio.wait_for(ws.recv(), 15)
        await ws.send(json.dumps({"realtimeInput": {"text": question}}))
        txt = ""
        end = time.time() + timeout
        while time.time() < end:
            m = json.loads(await asyncio.wait_for(ws.recv(), max(1.0, end - time.time())))
            sc = m.get("serverContent") or {}
            if sc.get("outputTranscription"):
                txt += sc["outputTranscription"].get("text", "")
            # generationComplete par poori baat aa chuki - baqi sirf awaaz ka bahao
            if sc.get("generationComplete") or sc.get("turnComplete"):
                break
        return txt.strip()


def answer(base, question, timeout=35.0):
    q = str(question or "").strip()
    if not q:
        return "[[FAIL: khaali]] Sawal khaali tha."
    try:
        key = __import__("margus_keys").read(base, "gemini") or (Path(base) / "gemini-key.txt").read_text(encoding="utf-8").strip()
    except Exception:
        key = ""
    if not key:
        return "[[FAIL: key]] gemini-key.txt nahi mili."
    out = {}

    def _run():                      # apna event loop - bulane wale ke loop se azad
        try:
            out["t"] = asyncio.run(_ask(key, q, timeout))
        except Exception as e:
            out["e"] = f"{type(e).__name__}: {e}"[:200]

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    t.join(timeout + 20)
    if out.get("t"):
        return "[[OK]] Google se: " + out["t"]
    return ("[[FAIL: search]] Google se jawab nahi mila (" + (out.get("e") or "der ho gayi")
            + "). User ko saaf batao ke abhi pata nahi chal saka - andaza mat lagao.")


if __name__ == "__main__":
    import sys
    print(answer(Path(__file__).parent, " ".join(sys.argv[1:]) or "Aaj Lahore ka mausam?"))
