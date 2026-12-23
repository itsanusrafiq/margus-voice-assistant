# -*- coding: utf-8 -*-
"""MARGUS NOTES STORE (Build 15, User ka hukm 2026-11-12 ~18:02).

Graph ke notes AB ek asal store me rehte hain (notes.json,
app ke BASE folder me) - sirf tasveer nahi. Margus ko har note
ka poora access hai: konsa note kahan hai (cluster/portion),
us ke andar kya hai (content), note kholna, badalna, naya
note jorna - aur naya note graph me node ban kar khud aa
jata hai (bina rebuild/restart).

Har note: {id, title, content, cluster, size, links,
created, updated}. Cluster = graph ke portion ka id
(cdra / margus / novel / pc / youtube waghera). 'yaad'
cluster memory facts ka hai - wahan notes nahi bante,
facts apne purane raste (margus_memory) se chalte hain.

Ye module assistant_app ke tool dispatch se bhi chalta hai
(open_note / list_notes / add_note / update_note) aur UI ke
ws messages se bhi (note_add / note_save / note_delete).
Dono raste EK hi store par hain - jo UI se badla, wahi
boli se mile ga, aur jo boli se jura, wahi graph me dikhe ga.
"""
import json
import re
import threading
import time
import unicodedata
from pathlib import Path


def _base():
    import sys
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


BASE = _base()
STORE = BASE / "notes.json"
_LOCK = threading.Lock()
_STATE = {"loaded": False, "data": None}


def _empty():
    return {"version": 1, "seeded": False, "notes": []}


def _load():
    if _STATE["loaded"]:
        return _STATE["data"]
    d = None
    try:
        if STORE.exists():
            d = json.loads(STORE.read_text(encoding="utf-8"))
            if not (isinstance(d, dict)
                    and isinstance(d.get("notes"), list)):
                d = None
    except Exception:
        d = None
    if d is None:
        d = _empty()
    _STATE["data"] = d
    _STATE["loaded"] = True
    return d


def _save():
    d = _STATE["data"]
    try:
        tmp = STORE.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        tmp.replace(STORE)
    except Exception:
        pass


def _new_id():
    return "n" + str(int(time.time() * 1000)) \
        + str(int(time.time() * 1000000) % 997)


def _norm(s):
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return " ".join(re.sub(r"[^a-z0-9 ]", " ",
                           s.lower()).split())


def clusters_known():
    """Graph ke clusters (id + label) graph.json se - sirf
    parhne ke liye. 'yaad' bhi mile ga; note wahan nahi
    banta (facts ka cluster hai)."""
    out = []
    try:
        p = BASE / "graph.json"
        if p.exists():
            d = json.loads(p.read_text(encoding="utf-8"))
            for cl in d.get("clusters", []):
                out.append({"id": cl.get("id"),
                            "l": cl.get("l") or cl.get("id")})
    except Exception:
        pass
    return out


def resolve_cluster(query):
    """Cluster ka naam/id mile to usi cluster ka id do.
    Na mile to None (caller default tay kare ga)."""
    q = _norm(query)
    if not q:
        return None
    for cl in clusters_known():
        if cl["id"] == "yaad":
            continue
        if _norm(cl["id"]) == q or _norm(cl["l"]) == q:
            return cl["id"]
    for cl in clusters_known():
        if cl["id"] == "yaad":
            continue
        if q in _norm(cl["l"]) or _norm(cl["l"]) in q:
            return cl["id"]
    return None


def ensure_seeded(clusters):
    """Pehli dafa: maujooda graph ke items (jo User ki asal
    likhi hui cheezein hain) notes ban jate hain. Sirf EK
    dafa hota hai - 'seeded' nishan store me rehta hai.
    'yaad' cluster skip (wo facts se khud banta hai)."""
    with _LOCK:
        d = _load()
        if d.get("seeded"):
            return False
        notes = []
        for cl in clusters or []:
            cid = cl.get("id")
            if not cid or cid == "yaad":
                continue
            for it in cl.get("items") or []:
                try:
                    title = str(it[0])
                    size = int(it[1]) if len(it) > 1 else 2
                    content = str(it[2]) if len(it) > 2 else ""
                except Exception:
                    continue
                notes.append({
                    "id": _new_id() + str(len(notes)),
                    "title": title, "content": content,
                    "cluster": cid,
                    "size": max(1, min(3, size)),
                    "links": [],
                    "created": int(time.time()),
                    "updated": int(time.time())})
        d["notes"] = notes
        d["seeded"] = True
        _save()
        return True


def list_notes(cluster=None):
    with _LOCK:
        d = _load()
        out = [dict(n) for n in d["notes"]
               if cluster is None or n.get("cluster") == cluster]
        return out


def count_notes():
    with _LOCK:
        return len(_load()["notes"])


def get_note(nid):
    with _LOCK:
        for n in _load()["notes"]:
            if n.get("id") == nid:
                return dict(n)
    return None


def find_note(query):
    """Boli hui baat se note dhoondho: pehle exact title,
    phir title me hissa, phir lafz-ba-lafz match (title ko
    zyada wazan). Ek se zyada barabar hon to pehla mazboot
    match; kuch na mile to None."""
    q = _norm(query)
    if not q:
        return None
    with _LOCK:
        notes = [dict(n) for n in _load()["notes"]]
    for n in notes:
        if _norm(n.get("title")) == q:
            return n
    for n in notes:
        if q in _norm(n.get("title")):
            return n
    qt = set(q.split())
    best, best_score = None, 0
    for n in notes:
        tt = set(_norm(n.get("title")).split())
        ct = set(_norm(n.get("content")).split())
        score = 3 * len(qt & tt) + len(qt & ct)
        if score > best_score:
            best, best_score = n, score
    return best if best_score >= 3 else None


def add_note(title, content, cluster=None, size=2):
    title = (title or "").strip()[:80]
    if not title:
        return None
    cid = None
    if cluster:
        cid = resolve_cluster(cluster) or cluster
    if not cid or cid == "yaad":
        cid = "margus"
    note = {"id": _new_id(), "title": title,
            "content": (content or "").strip(),
            "cluster": cid,
            "size": max(1, min(3, int(size or 2))),
            "links": [], "created": int(time.time()),
            "updated": int(time.time())}
    with _LOCK:
        d = _load()
        d.setdefault("notes", []).append(note)
        _save()
    return dict(note)


def update_note(nid, title=None, content=None, cluster=None):
    with _LOCK:
        d = _load()
        for n in d["notes"]:
            if n.get("id") == nid:
                if title:
                    n["title"] = str(title).strip()[:80]
                if content is not None:
                    n["content"] = str(content).strip()
                if cluster:
                    cid = resolve_cluster(cluster) or cluster
                    if cid and cid != "yaad":
                        n["cluster"] = cid
                n["updated"] = int(time.time())
                _save()
                return dict(n)
    return None


def delete_note(nid):
    with _LOCK:
        d = _load()
        before = len(d["notes"])
        d["notes"] = [n for n in d["notes"]
                      if n.get("id") != nid]
        if len(d["notes"]) != before:
            _save()
            return True
    return False


def delete_cluster_notes(cid):
    with _LOCK:
        d = _load()
        before = len(d["notes"])
        d["notes"] = [n for n in d["notes"]
                      if n.get("cluster") != cid]
        gone = before - len(d["notes"])
        if gone:
            _save()
        return gone


def notes_payload():
    """UI (Settings > NOTES + graph) ke liye poori fehrist."""
    cls = [c for c in clusters_known() if c["id"] != "yaad"]
    return {"type": "notes", "items": list_notes(),
            "clusters": cls}


# ============ TOOL HANDLERS (boli wale raste ke liye) ====
# Har handler sirf TEXT wapas karta hai (bola jane wala
# natija). UI par note kholne ka push assistant_app khud
# karta hai (open_note ke baad find_note se).

def _h_open_note(args):
    q = str((args or {}).get("query")
            or (args or {}).get("title") or "").strip()
    if not q:
        return ("Konsa note kholun? Note ka naam bata dein.",
                None)
    n = find_note(q)
    if not n:
        return (f"'{q}' naam ka koi note nahi mila. "
                "list_notes se saare notes dekh sakte hain.",
                None)
    body = (n.get("content") or "").strip()
    text = (f"'{n['title']}' note khol diya hai "
            f"(cluster: {n.get('cluster')}). ")
    text += body[:700] if body else "Is note me abhi kuch likha nahi hai."
    return text, n


def _h_list_notes(args):
    ns = list_notes()
    if not ns:
        return "Abhi koi note nahi hai.", None
    by = {}
    for n in ns:
        by.setdefault(n.get("cluster"), []).append(n["title"])
    parts = []
    labels = {c["id"]: c["l"] for c in clusters_known()}
    for cid, titles in by.items():
        parts.append(f"{labels.get(cid, cid)}: "
                     + ", ".join(titles[:8])
                     + (f" ... (kul {len(titles)})"
                        if len(titles) > 8 else ""))
    return (f"Kul {len(ns)} notes hain. " + " | ".join(parts),
            None)


def _h_add_note(args):
    a = args or {}
    title = str(a.get("title") or "").strip()
    content = str(a.get("content") or "").strip()
    cluster = str(a.get("cluster") or "").strip()
    if not title:
        return ("Note ka title bata dein - kya naam rakhun?",
                None)
    n = add_note(title, content, cluster or None)
    if not n:
        return "Note nahi ban saka.", None
    labels = {c["id"]: c["l"] for c in clusters_known()}
    return (f"Naya note '{n['title']}' ban gaya hai "
            f"({labels.get(n['cluster'], n['cluster'])} cluster me) "
            "- graph me is ka node aa gaya hai.", n)


def _h_update_note(args):
    a = args or {}
    q = str(a.get("query") or a.get("title") or "").strip()
    n = find_note(q) if q else None
    if not n:
        return (f"'{q}' naam ka note nahi mila - pehle "
                "list_notes se naam pakka kar lein.", None)
    new_title = str(a.get("new_title") or "").strip() or None
    content = a.get("content")
    content = str(content) if content is not None else None
    cluster = str(a.get("cluster") or "").strip() or None
    upd = update_note(n["id"], title=new_title,
                      content=content, cluster=cluster)
    if not upd:
        return "Note update nahi ho saka.", None
    return (f"'{upd['title']}' note update ho gaya hai.", upd)


HANDLERS = {
    "open_note": lambda a: _h_open_note(a)[0],
    "list_notes": lambda a: _h_list_notes(a)[0],
    "add_note": lambda a: _h_add_note(a)[0],
    "update_note": lambda a: _h_update_note(a)[0],
}
