"""MARGUS BRAIN (2026-12-08) - sochne wala dimagh, provider se azad.

Awaaz (Gemini Live) alag hai; ye sirf kaam karne wale dimagh (Doer - screen
control waghera) ke liye hai. Doer ek hi zubaan bolta hai (neutral history);
har provider ka adapter use apne API format me badalta hai. Is tarah baad me
Gemini -> Claude / OpenAI sirf setting badalne se ho jayega.

Setting: shared/brain.json  {"provider": "gemini", "model": ""}
Keys:    gemini-key.txt (abhi), baad me anthropic-key.txt / openai-key.txt

Neutral history (list of dicts):
  {"role": "user",  "text": str, "images": [b64jpeg, ...]}
  {"role": "model", "text": str, "calls": [{"id","name","args"}], "raw": <provider ka asal jawab>}
  {"role": "tool",  "results": [{"id","name","result"}], "text": str, "images": [...]}
Tool spec: {"name","description","params": {naam: "STRING"|"INTEGER"|"NUMBER"|"BOOLEAN"}, "required": [...]}
step() -> {"text": str, "calls": [{"id","name","args"}], "raw": ...}
"""
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

PROVIDERS = {
    # provider: (label, default model, key file, tayyar hai?)
    # 2026-12-08 naap (free key): 3.5/3.6/3.7/3.8-flash 429 ya 30s+ atakte the; lite models 1-2s.
    "gemini": ("Google Gemini", "gemini-3.5-flash-lite", "gemini-key.txt", True),
    # Baad me (User ka faisla 2026-12-08: testing tak Gemini). Claude ke liye
    # official `anthropic` SDK lagana hoga (download = User ki ijazat). Yaad rahe:
    # claude-opus-5-5 / claude-sonnet-5-5 par tool_choice any/tool 400 deta hai -
    # wahan "auto" + prompt me hidayat.
    "claude": ("Anthropic Claude", "claude-opus-5-5", "anthropic-key.txt", False),
    "openai": ("OpenAI ChatGPT", "", "openai-key.txt", False),
}

GEMINI_FALLBACK = ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-lite-latest",
                   "gemini-3-flash-preview", "gemini-3.5-flash")


def _cfg_path(base):
    return Path(base) / "shared" / "brain.json"


def load_cfg(base):
    try:
        c = json.loads(_cfg_path(base).read_text(encoding="utf-8"))
        if isinstance(c, dict) and c.get("provider") in PROVIDERS:
            return {"provider": c["provider"], "model": str(c.get("model") or "")}
    except Exception:
        pass
    return {"provider": "gemini", "model": ""}


def save_cfg(base, provider, model=""):
    if provider not in PROVIDERS:
        raise ValueError("unknown provider")
    p = _cfg_path(base)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"provider": provider, "model": model or ""}), encoding="utf-8")


def _key(base, provider):
    # 2026-12-10 Margus chabi-ghar: pehle Windows taale (DPAPI) wali key
    try:
        import margus_keys
        k = margus_keys.read(base, provider)
        if k:
            return k
    except Exception:
        pass
    try:
        return (Path(base) / PROVIDERS[provider][2]).read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def status(base):
    """UI ke liye: kaun sa dimagh chal raha hai + har provider ki halat (key ki value kabhi nahi)."""
    c = load_cfg(base)
    out = []
    for pid, (label, dm, _kf, ready) in PROVIDERS.items():
        out.append({"id": pid, "label": label, "default_model": dm, "ready": ready,
                    "has_key": len(_key(base, pid)) > 10})
    return {"provider": c["provider"], "model": c["model"] or PROVIDERS[c["provider"]][1],
            "providers": out}


class GeminiBrain:
    name = "gemini"

    def __init__(self, key, model="", log=print):
        self.key, self.log = key, log
        first = model or GEMINI_FALLBACK[0]
        self.models = [first] + [m for m in GEMINI_FALLBACK if m != first]
        self.mi = 0
        self.label = "Gemini " + first

    @staticmethod
    def _tools(tools):
        decl = []
        for t in tools:
            d = {"name": t["name"], "description": t["description"]}
            if t.get("params"):
                d["parameters"] = {"type": "OBJECT",
                                   "properties": {k: {"type": v} for k, v in t["params"].items()}}
                if t.get("required"):
                    d["parameters"]["required"] = list(t["required"])
            decl.append(d)
        return [{"functionDeclarations": decl}]

    @staticmethod
    def _img(b):
        return {"inlineData": {"mimeType": "image/jpeg", "data": b}}

    def _contents(self, history):
        out = []
        for h in history:
            r = h["role"]
            if r == "user":
                parts = [{"text": h.get("text") or "..."}] + [self._img(b) for b in h.get("images") or []]
                out.append({"role": "user", "parts": parts})
            elif r == "model":
                raw = h.get("raw")
                if isinstance(raw, list) and raw and h.get("raw_by") == self.name:
                    parts = raw            # Gemini 3 ke thoughtSignature mehfooz rehte hain
                else:
                    parts = ([{"text": h["text"]}] if h.get("text") else []) + \
                            [{"functionCall": {"name": c["name"], "args": c.get("args") or {}}}
                             for c in h.get("calls") or []]
                out.append({"role": "model", "parts": parts or [{"text": "..."}]})
            elif r == "tool":
                parts = [{"functionResponse": {"name": x["name"], "response": {"result": x["result"]}}}
                         for x in h.get("results") or []]
                if h.get("text"):
                    parts.append({"text": h["text"]})
                parts += [self._img(b) for b in h.get("images") or []]
                out.append({"role": "user", "parts": parts or [{"text": "..."}]})
        return out

    def step(self, system, history, tools, attempts=6):
        body = {"systemInstruction": {"parts": [{"text": system}]},
                "contents": self._contents(history),
                "tools": self._tools(tools),
                "toolConfig": {"functionCallingConfig": {"mode": "ANY"}},
                # Gemini 3: default "high" soch bohat dheemi (in-app 90s+ timeout dekha 2026-12-08);
                # "low" = kam der. Temperature Gemini 3 par default hi rakho.
                "generationConfig": {"thinkingConfig": {"thinkingLevel": "low"}}}
        data = json.dumps(body).encode("utf-8")
        no_think = False
        t0 = time.time()
        for attempt in range(attempts):
            model = self.models[min(self.mi, len(self.models) - 1)]
            self.log(f"BRAIN: {model} ko bheja ({len(data) // 1024} KB, koshish {attempt + 1})")
            req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                data=data, headers={"Content-Type": "application/json", "x-goog-api-key": self.key},
                method="POST")
            try:
                with urllib.request.urlopen(req, timeout=getattr(self, "timeout", 25)) as r:
                    j = json.loads(r.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as e:
                self.log(f"BRAIN: HTTP {e.code} {model}")
                if e.code == 400 and not no_think:
                    no_think = True                   # kisi model ko thinkingLevel na bhaye
                    body["generationConfig"] = {}
                    data = json.dumps(body).encode("utf-8")
                    continue
                if e.code == 429 and self.mi < len(self.models) - 1:
                    self.mi += 1                      # doosre model ka alag quota
                    self.log(f"BRAIN: {model} quota khatam - {self.models[self.mi]} par")
                    continue
                if e.code in (500, 503) and self.mi < len(self.models) - 1:
                    self.mi += 1                      # bhara hua model - foran agla
                    continue
                if e.code in (429, 500, 503) and attempt < 5:
                    time.sleep(3 * (attempt + 1))
                    continue
                raise
            except (TimeoutError, OSError, urllib.error.URLError) as e:
                # der ho gayi / network - agle (halke) model par dobara
                self.log(f"BRAIN: {model} jawab nahi ({type(e).__name__}) - dobara")
                if self.mi < len(self.models) - 1:
                    self.mi += 1
                if attempt < 5:
                    time.sleep(0.3)
                    continue
                raise
        else:
            raise RuntimeError("Gemini ne jawab nahi diya")
        self.log(f"BRAIN: jawab aaya {time.time() - t0:.1f}s")
        cand = (j.get("candidates") or [{}])[0]
        parts = (cand.get("content") or {}).get("parts") or []
        text = " ".join(p["text"] for p in parts if isinstance(p.get("text"), str) and not p.get("thought"))
        calls = []
        for i, p in enumerate(parts):
            fc = p.get("functionCall")
            if fc:
                calls.append({"id": fc.get("id") or f"c{int(time.time()*1000)}_{i}",
                              "name": fc.get("name"), "args": fc.get("args") or {}})
        return {"text": text.strip(), "calls": calls, "raw": parts, "raw_by": self.name}


def _file_log(base, log):
    """Har dimaghi qadam shared/brain-log.txt me bhi (windowed app ka print kahin nahi jata)."""
    fp = Path(base) / "shared" / "brain-log.txt"

    def _l(msg):
        try:
            log(msg)
        except Exception:
            pass
        try:
            if fp.exists() and fp.stat().st_size > 512_000:
                fp.write_text("", encoding="utf-8")
            with open(fp, "a", encoding="utf-8") as f:
                f.write(time.strftime("%H:%M:%S ") + str(msg)[:500] + chr(10))
        except Exception:
            pass
    return _l


# 2026-12-09 (roadmap 2): kaam ke hisaab se dimagh. worker = har qadam (tez, lite);
# planner = mushkil goal ka shuru me plan (bara). brain.json me "planner": {"provider","model"}
# se badla ja sakta hai (Claude tayyar hone par wahi likhna hai).
PLANNER_DEFAULT = ("gemini-3-flash-preview", "gemini-3.5-flash", "gemini-3.5-flash-lite")


def get_planner(base, log=print):
    """Plan banane wala dimagh, ya None. Kabhi atakna nahi chahiye - kam koshishein."""
    log = _file_log(base, log)
    try:
        cfg = json.loads(_cfg_path(base).read_text(encoding="utf-8")).get("planner") or {}
    except Exception:
        cfg = {}
    pid = cfg.get("provider") or "gemini"
    if pid != "gemini" and not (PROVIDERS.get(pid, (0, 0, 0, False))[3] and len(_key(base, pid)) > 10):
        pid = "gemini"
    key = _key(base, "gemini")
    if not key:
        return None
    b = GeminiBrain(key, cfg.get("model") or PLANNER_DEFAULT[0], log=log)
    b.models = [m for m in ([cfg.get("model")] if cfg.get("model") else []) + list(PLANNER_DEFAULT) if m]
    b.label = "Planner " + b.models[0]
    return b


def get_brain(base, log=print):
    """Setting ke mutabiq dimagh. Jo provider abhi tayyar nahi / key nahi -> Gemini (log ke sath)."""
    log = _file_log(base, log)
    c = load_cfg(base)
    pid = c["provider"]
    if pid != "gemini":
        ready = PROVIDERS[pid][3]
        if not ready or len(_key(base, pid)) <= 10:
            log(f"BRAIN: {PROVIDERS[pid][0]} abhi tayyar nahi/key nahi - Gemini chala raha hun")
            pid, c = "gemini", {"provider": "gemini", "model": ""}
    key = _key(base, "gemini")
    if not key:
        raise RuntimeError("gemini-key.txt khaali hai")
    return GeminiBrain(key, c["model"] if c["provider"] == "gemini" else "", log=log)
