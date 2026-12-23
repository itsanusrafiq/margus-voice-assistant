"""YAAD 2.0 (2026-12-09, Muse ke people-files + memory_explain ka laptop wala roop).

* explain(c, query): koi yaad KAB, KAHAN SE aayi (source, saboot, tareekh) aur kis purani baat ki jagah li
  (supersede ka silsila). Margus andaza nahi lagata - record dikhata hai.
* people(c, base): har shakhs ki alag file shared/people/<naam>.md + INDEX.md (qurb ke hisaab se: kitni
  dafa zikr, aakhri dafa kab). Phone number / password / paise ki tafseel files me KABHI nahi.
c = margus-memory.db ka sqlite connection (caller lock sambhale).
"""
import json
import re
import time
from pathlib import Path

_SECRET = re.compile(r"(\+\d[\d\s\-]{9,}\d|\b0?3\d{2}[\s\-]?\d{7}\b|\b\d{11,16}\b|password|passwd|api[_ ]?key"
                     r"|\bpin\b|card\s*no|cvv|iban)", re.I)


def _clean(s):
    return _SECRET.sub("[chhupa]", str(s or ""))


def _when(ts):
    try:
        t = float(ts)
        return time.strftime("%d %b %Y", time.localtime(t))
    except Exception:
        return str(ts or "")[:10] or "?"


def explain(c, query, k=6):
    q = "%" + str(query or "").strip().lower() + "%"
    if len(q) < 4:
        return "Kis yaad ke baare me? Naam ya lafz batao."
    rows = c.execute(
        "SELECT id,key,value,source,evidence,ts,COALESCE(status,'active'),superseded_by,valid_to,trust "
        "FROM facts WHERE lower(key) LIKE ? OR lower(value) LIKE ? "
        "ORDER BY (COALESCE(status,'active')='active') DESC, ts DESC LIMIT ?", (q, q, k * 2)).fetchall()
    if not rows:
        return f"'{query}' ke baare me koi pakki yaad nahi mili."
    out = []
    for (fid, key, val, src, ev, ts, st, sup, vto, tr) in rows[:k]:
        src_txt = {"legacy": "purana record", "reflection": "raat ke khulase se", "voice": "User ki baat se",
                   "claude-build": "setup ke waqt", "hermes": "Hermes se"}.get(str(src or ""), str(src or "?"))
        line = f"- {key}: {_clean(val)[:160]}\n  kahan se: {src_txt}; kab: {_when(ts)}"
        if ev:
            line += f"; saboot: {_clean(ev)[:120]}"
        if st != "active":
            line += f"\n  HAALAT: {st}"
            if sup:
                nx = c.execute("SELECT key,value FROM facts WHERE id=?", (sup,)).fetchone()
                if nx:
                    line += f" -> nayi baat: {_clean(nx[1])[:120]}"
        out.append(line)
    return "YAAD KA RECORD:\n" + "\n".join(out)


def _slug(name):
    return re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")[:40] or "x"


def people(c, base, days=60):
    """People files dobara banao. Wapas: [(naam, zikr)] qurb ke hisaab se."""
    base = Path(base)
    d = base / "shared" / "people"
    d.mkdir(parents=True, exist_ok=True)
    facts = c.execute("SELECT key,value,source,ts FROM facts WHERE key LIKE 'person:%' "
                      "AND COALESCE(status,'active')='active'").fetchall()
    since = time.time() - days * 86400
    turns = c.execute("SELECT ts,speaker,text FROM turns WHERE ts>=? ORDER BY ts", (since,)).fetchall()
    sends = []
    try:
        for l in (base / "shared" / "tool-journal.jsonl").read_text(encoding="utf-8").splitlines()[-20000:]:
            if '"whatsapp_' in l or '"send_email"' in l:
                try:
                    j = json.loads(l)
                    sends.append((j["t"], str(j.get("args", {}).get("name") or j.get("args", {}).get("to") or ""),
                                  j.get("tag", "")))
                except Exception:
                    pass
    except Exception:
        pass
    ranked = []
    for key, val, src, ts in facts:
        nm = key.split(":", 1)[1].replace("-", " ").strip()
        if not nm:
            continue
        words = [w for w in nm.lower().split() if len(w) > 2] or [nm.lower()]
        hits = [(t, sp, tx) for t, sp, tx in turns if all(w in str(tx or "").lower() for w in words)]
        sd = [s for s in sends if nm.lower() in s[1].lower()]
        last = max([h[0] for h in hits] + [s[0] for s in sd] + [0])
        body = [f"# {nm.title()}", "", f"**Kon:** {_clean(val)}", f"(yaad ka zariya: {src or '?'}, {_when(ts)})", ""]
        body.append(f"**Pichhle {days} din:** {len(hits)} dafa baaton me zikr, {len(sd)} dafa paigham/file bheji gayi"
                    + (f"; aakhri dafa {_when(last)}" if last else "") + ".")
        if hits:
            body += ["", "**Haaliya zikr:**"]
            for t, sp, tx in hits[-3:]:
                body.append(f"- {_when(t)} ({'User' if sp == 'user' else 'Margus'}): {_clean(' '.join(str(tx).split()))[:160]}")
        (d / f"{_slug(nm)}.md").write_text("\n".join(body) + "\n", encoding="utf-8")
        ranked.append((nm.title(), len(hits) + 2 * len(sd), last))
    ranked.sort(key=lambda r: (r[1], r[2]), reverse=True)
    idx = ["# Log - qurb ke hisaab se", ""] + [
        f"- [{n}]({_slug(n)}.md) - {z} zikr" + (f", aakhri {_when(l)}" if l else "") for n, z, l in ranked]
    (d / "INDEX.md").write_text("\n".join(idx) + "\n", encoding="utf-8")
    return [(n, z) for n, z, _l in ranked]


def person(base, name):
    d = Path(base) / "shared" / "people"
    f = d / f"{_slug(name)}.md"
    if not f.exists():
        cands = [p for p in d.glob("*.md") if p.name != "INDEX.md" and _slug(name) in p.stem]
        if not cands:
            return ""
        f = cands[0]
    return f.read_text(encoding="utf-8")
