"""MARGUS APNI FILES ME DHOONDNA (Batch 2, 2026-12-05).

User ki files (Desktop, Documents, Downloads, OneDrive, Pictures ke
documents) ka text index - SQLite FTS5, sirf stdlib. "Wo file jisme
us deal ka contract tha" jaisi baat par file + us ka hissa milta hai.
  * txt/md/csv/json/log/code - seedha
  * docx/pptx/xlsx - zip ke andar ka XML (stdlib)
  * pdf - sirf agar pypdf install ho (warna sirf naam se milti hai)
Index shared/files-index.db me; har chakkar me sirf nayi/badli files.
Koi bhi ghalti raise nahi hoti.
"""
import os
import re
import sqlite3
import threading
import time
import zipfile
from pathlib import Path

TEXT_EXT = {".txt", ".md", ".csv", ".json", ".log", ".py", ".js", ".ts", ".html", ".css",
            ".ps1", ".bat", ".ini", ".yaml", ".yml", ".xml", ".srt", ".rtf"}
ZIP_EXT = {".docx", ".pptx", ".xlsx"}
PDF_EXT = {".pdf"}
SKIP_DIRS = {"node_modules", ".git", "__pycache__", "venv", ".venv", "site-packages", "appdata",
             "$recycle.bin", "softbuild", "_backups", "dist", "build", ".cache", "cache"}
MAX_BYTES = 25 * 1024 * 1024
MAX_FILES = 8000
CHUNK = 900
_lock = threading.Lock()


def roots():
    h = Path(os.environ.get("USERPROFILE", str(Path.home())))
    out = []
    for n in ("Desktop", "Documents", "Downloads", "OneDrive", "Pictures"):
        p = h / n
        if p.exists():
            out.append(p)
    for od in h.glob("OneDrive*"):
        for n in ("Desktop", "Documents"):
            if (od / n).exists():
                out.append(od / n)
    for d in ("D:\\", "E:\\"):          # doosri drives ka sirf upar wala hissa
        if Path(d).exists():
            out.append(Path(d))
    seen, res = set(), []
    for p in out:
        k = str(p).lower()
        if k not in seen:
            seen.add(k)
            res.append(p)
    return res


def _db(base):
    p = Path(base) / "shared" / "files-index.db"
    p.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(p), check_same_thread=False, timeout=10)
    c.execute("PRAGMA journal_mode=WAL")
    c.executescript("""
        CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY, mtime REAL, size INTEGER,
                                         ok INTEGER, seen REAL);
        CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(path UNINDEXED, name, part UNINDEXED, body,
                                         tokenize='unicode61 remove_diacritics 2');
    """)
    return c


def _pdf_text(p):
    try:
        import pypdf
    except Exception:
        return None
    try:
        r = pypdf.PdfReader(str(p))
        return [(f"page {i + 1}", (pg.extract_text() or "")) for i, pg in enumerate(r.pages[:300])]
    except Exception:
        return None


def _zip_text(p):
    ext = p.suffix.lower()
    out = []
    with zipfile.ZipFile(p) as z:
        names = z.namelist()
        if ext == ".docx":
            parts = [n for n in names if n.startswith("word/") and n.endswith(".xml")
                     and ("document" in n or "footnotes" in n)]
        elif ext == ".pptx":
            parts = sorted([n for n in names if re.match(r"ppt/slides/slide\d+\.xml$", n)],
                           key=lambda s: int(re.findall(r"\d+", s)[-1]))
        else:
            parts = ["xl/sharedStrings.xml"] if "xl/sharedStrings.xml" in names else []
        for n in parts[:400]:
            x = z.read(n).decode("utf-8", "replace")
            x = re.sub(r"</w:p>|</a:p>|</si>", "\n", x)
            t = re.sub(r"<[^>]+>", " ", x)
            t = re.sub(r"&amp;", "&", re.sub(r"&lt;", "<", re.sub(r"&gt;", ">", t)))
            label = ("slide " + re.findall(r"\d+", n)[-1]) if ext == ".pptx" else ""
            out.append((label, t))
    return out


def _extract(p):
    """[(part_label, text)] ya None (sirf naam index hoga)."""
    ext = p.suffix.lower()
    if ext in TEXT_EXT:
        b = p.read_bytes()[:4_000_000]
        for enc in ("utf-8", "utf-16", "cp1252"):
            try:
                return [("", b.decode(enc))]
            except Exception:
                continue
        return None
    if ext in ZIP_EXT:
        return _zip_text(p)
    if ext in PDF_EXT:
        return _pdf_text(p)
    return None


def _chunks(text):
    t = re.sub(r"[ \t\r\f\v]+", " ", text)
    t = re.sub(r"\n\s*\n+", "\n", t).strip()
    for i in range(0, len(t), CHUNK):
        yield t[max(0, i - 100):i + CHUNK]


def _walk(limit=MAX_FILES):
    n = 0
    for root in roots():
        top_drive = len(root.parts) == 1
        for dp, dns, fns in os.walk(root):
            depth = len(Path(dp).parts) - len(root.parts)
            dns[:] = [d for d in dns if d.lower() not in SKIP_DIRS and not d.startswith(".")
                      and not (top_drive and depth >= 3)]
            for fn in fns:
                ext = os.path.splitext(fn)[1].lower()
                if ext in TEXT_EXT or ext in ZIP_EXT or ext in PDF_EXT:
                    yield Path(dp) / fn
                    n += 1
                    if n >= limit:
                        return


def index(base, budget_s=240):
    """Nayi/badli files index karo. Wapas: (nayi, kul, waqt)."""
    t0 = time.time()
    added = 0
    with _lock:
        c = _db(base)
        known = {p: (m, s) for p, m, s in c.execute("SELECT path,mtime,size FROM files")}
        now = time.time()
        seen = set()
        for p in _walk():
            sp = str(p)
            seen.add(sp)
            try:
                st = p.stat()
            except Exception:
                continue
            if st.st_size > MAX_BYTES:
                continue
            k = known.get(sp)
            if k and abs(k[0] - st.st_mtime) < 1 and k[1] == st.st_size:
                continue
            if time.time() - t0 > budget_s:
                break
            try:
                parts = _extract(p)
            except Exception:
                parts = None
            c.execute("DELETE FROM chunks WHERE path=?", (sp,))
            c.execute("INSERT INTO chunks(path,name,part,body) VALUES(?,?,?,?)",
                      (sp, p.stem.replace("_", " ").replace("-", " "), "", ""))
            for label, text in (parts or []):
                for ch in _chunks(text or ""):
                    if ch.strip():
                        c.execute("INSERT INTO chunks(path,name,part,body) VALUES(?,?,?,?)",
                                  (sp, p.stem, label, ch))
            c.execute("INSERT OR REPLACE INTO files VALUES(?,?,?,?,?)",
                      (sp, st.st_mtime, st.st_size, 1 if parts else 0, now))
            added += 1
            if added % 50 == 0:
                c.commit()
        # jo files mit gayin un ka index bhi saaf (sirf jab poora chakkar hua)
        if time.time() - t0 <= budget_s:
            gone = [p for p in known if p not in seen]
            for p in gone:
                c.execute("DELETE FROM chunks WHERE path=?", (p,))
                c.execute("DELETE FROM files WHERE path=?", (p,))
        c.commit()
        total = c.execute("SELECT count(*) FROM files").fetchone()[0]
        c.close()
    return added, total, round(time.time() - t0, 1)


def _fts_query(q):
    words = [w for w in re.findall(r"\w+", q.lower()) if len(w) > 1][:8]
    if not words:
        return None
    return " OR ".join(f'"{w}"*' for w in words)


def search(base, query, limit=6):
    fq = _fts_query(query)
    if not fq:
        return []
    if True:                      # WAL: indexing ke dauran bhi search chale
        c = _db(base)
        try:
            rows = c.execute(
                "SELECT path, part, snippet(chunks, 3, '[', ']', ' ... ', 18), "
                "bm25(chunks, 0, 4.0, 0, 1.0) AS r FROM chunks WHERE chunks MATCH ? "
                "ORDER BY r LIMIT 60", (fq,)).fetchall()
        except sqlite3.OperationalError:
            rows = []
        c.close()
    best = {}
    for path, part, snip, r in rows:
        if path not in best or r < best[path][2]:
            best[path] = (part, snip, r)
    out = []
    for path, (part, snip, r) in sorted(best.items(), key=lambda kv: kv[1][2])[:limit]:
        try:
            st = os.stat(path)
            when = time.strftime("%d %b %Y", time.localtime(st.st_mtime))
        except Exception:
            continue                       # file ab nahi rahi
        out.append({"path": path, "part": part, "snippet": " ".join((snip or "").split())[:240],
                    "date": when})
    return out


def stats(base):
    if True:
        c = _db(base)
        n, ok = c.execute("SELECT count(*), sum(ok) FROM files").fetchone()
        c.close()
    try:
        import pypdf  # noqa
        pdf = True
    except Exception:
        pdf = False
    return {"files": n or 0, "with_text": ok or 0, "pdf": pdf}
