"""MARGUS AUDIO (2026-12-10) - mic/speaker chunna aur asal device ka test.

Fehrist sirf Windows ke default host API (jis par Margus awaaz kholta hai) ki - har device ek dafa.
Naam se device dhoondo; na mile to None = Windows ka default (kabhi atke nahi).
"""
import math
import time

import sounddevice as sd


def _api():
    try:
        i = sd.default.device[0]
        if i is None or i < 0:
            i = sd.query_devices(kind="input")["index"]
        return sd.query_devices(i)["hostapi"]
    except Exception:
        return 0


def devices():
    api = _api()
    mics, spk, seen_i, seen_o = [], [], set(), set()
    for d in sd.query_devices():
        if d["hostapi"] != api:
            continue
        n = d["name"].strip()
        low = n.lower()
        if "mapper" in low or "primary sound" in low:
            continue
        if d["max_input_channels"] > 0 and n not in seen_i:
            seen_i.add(n)
            mics.append(n)
        if d["max_output_channels"] > 0 and n not in seen_o:
            seen_o.add(n)
            spk.append(n)
    try:
        di = sd.query_devices(kind="input")["name"].strip()
        do = sd.query_devices(kind="output")["name"].strip()
    except Exception:
        di = do = ""
    return {"mics": mics, "speakers": spk, "default_mic": di, "default_speaker": do}


def resolve(name, kind):
    """kind = 'input' | 'output'. None = default."""
    if not name:
        return None
    api = _api()
    key = "max_input_channels" if kind == "input" else "max_output_channels"
    for d in sd.query_devices():
        if d["hostapi"] == api and d[key] > 0 and d["name"].strip() == name:
            return d["index"]
    return None


def test_mic(name="", secs=2.5):
    """Asal mic se suno; 0-100 level wapas (aawaz ki unchai)."""
    idx = resolve(name, "input")
    peak = [0.0]

    def cb(data, frames, t, status):
        a = memoryview(data).cast("h")
        if len(a):
            peak[0] = max(peak[0], max(abs(x) for x in a[::8]))

    with sd.RawInputStream(samplerate=16000, channels=1, dtype="int16", blocksize=1600,
                           device=idx, callback=cb):
        time.sleep(secs)
    lvl = 0 if peak[0] < 30 else min(100, int(20 * math.log10(peak[0] / 30.0) * 2.2))
    return lvl


def test_speaker(name=""):
    """Asal speaker par chhoti si do-suri ghanti."""
    idx = resolve(name, "output")
    sr = 24000
    buf = bytearray()
    for f, dur in ((660, 0.16), (990, 0.26)):
        n = int(sr * dur)
        for i in range(n):
            env = min(1.0, i / 400) * (1 - i / n) ** 1.6
            v = int(9000 * env * math.sin(2 * math.pi * f * i / sr))
            buf += int.to_bytes(v & 0xFFFF, 2, "little")
    with sd.RawOutputStream(samplerate=sr, channels=1, dtype="int16", device=idx) as st:
        st.write(bytes(buf) + bytes(sr // 5))
    return True


if __name__ == "__main__":
    d = devices()
    print(len(d["mics"]), "mics,", len(d["speakers"]), "speakers; default:", d["default_mic"][:30], "/", d["default_speaker"][:30])
    print("resolve default ->", resolve(d["default_mic"], "input"), "| missing ->", resolve("nahi-hai", "input"))
