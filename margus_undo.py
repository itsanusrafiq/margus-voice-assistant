"""UNDO (2026-12-09, User ke saath Muse ka nizam parh kar: Margus User ke ASLI laptop par kaam
karta hai - alag VM nahi - is liye har file-kaam wapas ho sakna chahiye).

Har file-kaam se PEHLE haalat note hoti hai (before), kamyabi ke BAAD record (commit).
undo(n) aakhri n kaam ulat deta hai. Qayde:
  * kuch bhi PAKKA nahi mitta - hatana ho to Recycle Bin (Windows ka apna tareeqa)
  * file par likha (overwrite) ho to purana matn undo-store me backup, undo par wapas
  * jo kaam ulta nahi ho sakta (jagah par ab koi aur file) - saaf batao, zabardasti nahi
Files: shared/undo-journal.jsonl , shared/undo-store/
"""
import json
import shutil
import subprocess
import time
import uuid
from pathlib import Path

TRACKED = {"move_file", "copy_file", "rename_file", "create_folder", "write_text_file",
           "zip_folder", "unzip_file"}


def _dir(base):
    d = Path(base) / "shared"
    (d / "undo-store").mkdir(parents=True, exist_ok=True)
    return d


def _journal(base):
    return _dir(base) / "undo-journal.jsonl"


def recycle(path):
    """Recycle Bin me (pakka delete nahi). Wapas: True agar ab maujood nahi."""
    p = Path(path)
    if not p.exists():
        return True
    fn = "DeleteDirectory" if p.is_dir() else "DeleteFile"
    esc = str(p).replace("'", "''")
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    "Add-Type -AssemblyName Microsoft.VisualBasic; "
                    f"[Microsoft.VisualBasic.FileIO.FileSystem]::{fn}('{esc}','OnlyErrorDialogs','SendToRecycleBin')"],
                   capture_output=True, timeout=30, creationflags=0x08000000)
    return not p.exists()


def before(base, tool, args, resolve):
    """Kaam se pehle: kya hone wala hai aur pehle kya tha. resolve(raw)->Path|None (app ka raasta-checker)."""
    if tool not in TRACKED:
        return None
    try:
        e = {"id": uuid.uuid4().hex[:10], "tool": tool, "at": time.time()}
        if tool in ("move_file", "copy_file"):
            s, d = resolve(args.get("source") or ""), resolve(args.get("destination") or "")
            if not s or not d:
                return None
            final = d / s.name if d.is_dir() else d
            e.update(src=str(s), dst=str(final), existed=final.exists())
            if tool == "copy_file" and final.exists() and final.is_file():
                bk = _dir(base) / "undo-store" / (e["id"] + "-" + final.name)
                shutil.copy2(final, bk)
                e["backup"] = str(bk)
        elif tool == "rename_file":
            p = resolve(args.get("path") or "")
            nn = str(args.get("new_name") or "").strip()
            if not p or not nn:
                return None
            e.update(src=str(p), dst=str(p.parent / nn))
        elif tool == "create_folder":
            p = resolve(args.get("path") or "")
            if not p:
                return None
            e.update(dst=str(p), existed=p.exists())
        elif tool == "write_text_file":
            p = resolve(args.get("path") or "")
            if not p:
                return None
            e.update(dst=str(p), existed=p.exists())
            if p.exists() and p.is_file():
                bk = _dir(base) / "undo-store" / (e["id"] + "-" + p.name)
                shutil.copy2(p, bk)
                e["backup"] = str(bk)
        elif tool == "zip_folder":
            p = resolve(args.get("path") or "")
            if not p:
                return None
            out = p.parent / (p.name + ".zip")
            e.update(dst=str(out), existed=out.exists())
        elif tool == "unzip_file":
            p = resolve(args.get("path") or "")
            if not p:
                return None
            out = p.with_name(p.stem + "_extracted")
            e.update(dst=str(out), existed=out.exists())
        return e
    except Exception:
        return None


def commit(base, e, result):
    """Sirf kamyab kaam journal me."""
    if not e or not str(result).startswith(("[[OK]]", "[[VERIFIED]]")):
        return
    with open(_journal(base), "a", encoding="utf-8") as f:
        f.write(json.dumps(e, ensure_ascii=False) + "\n")


def _load(base):
    rows = []
    try:
        for line in _journal(base).read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
    except Exception:
        pass
    return rows


def _save(base, rows):
    _journal(base).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def _label(e):
    t = time.strftime("%d %b %I:%M %p", time.localtime(e.get("at", 0)))
    nm = Path(e.get("dst") or e.get("src") or "").name
    return f"{t} - {e['tool']}: {nm}" + (" (ulta ho chuka)" if e.get("undone") else "")


def recent(base, n=10):
    """Aakhri kaam (naya pehle) - dikhane ke liye."""
    rows = _load(base)
    return [(_label(r), r) for r in reversed(rows[-n:])]


def _undo_one(e):
    t = e["tool"]
    src, dst = Path(e.get("src") or "."), Path(e.get("dst") or ".")
    if t == "move_file":
        if not dst.exists():
            return False, f"'{dst.name}' nayi jagah par ab nahi hai - wapas nahi la sakta"
        if src.exists():
            return False, f"purani jagah par ab '{src.name}' naam ki doosri cheez hai - zabardasti nahi kiya"
        src.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(dst), str(src))
        return src.exists(), f"'{src.name}' wapas {src.parent} me"
    if t == "rename_file":
        if not dst.exists() or src.exists():
            return False, f"'{dst.name}' ka naam wapas nahi badal sakta (ya to hai nahi, ya purana naam le liya gaya)"
        dst.rename(src)
        return src.exists(), f"naam wapas '{src.name}'"
    if t == "copy_file":
        if e.get("backup"):
            shutil.copy2(e["backup"], dst)
            return True, f"'{dst.name}' ka purana matn wapas"
        if e.get("existed"):
            return False, "copy se pehle wahan file thi magar backup nahi - chhor diya"
        return recycle(dst), f"copy '{dst.name}' Recycle Bin me"
    if t == "create_folder":
        if e.get("existed"):
            return True, "folder pehle se tha - kuch nahi kiya"
        if dst.exists() and any(dst.iterdir()):
            return False, f"folder '{dst.name}' me ab cheezein hain - nahi hataya (pehle andar dekhein)"
        return recycle(dst), f"khaali folder '{dst.name}' Recycle Bin me"
    if t == "write_text_file":
        if e.get("backup"):
            shutil.copy2(e["backup"], dst)
            return True, f"'{dst.name}' ka purana matn wapas"
        return recycle(dst), f"nayi file '{dst.name}' Recycle Bin me"
    if t in ("zip_folder", "unzip_file"):
        if e.get("existed"):
            return False, f"'{dst.name}' pehle se tha - nahi chheda"
        return recycle(dst), f"'{dst.name}' Recycle Bin me"
    return False, "ye kaam ulta nahi hota"


def undo(base, n=1, entry_id=""):
    """Aakhri n (ya ek khaas id) kaam ulto. Wapas: (kamyab_count, [lines])."""
    rows = _load(base)
    todo = [r for r in reversed(rows) if not r.get("undone")]
    if entry_id:
        todo = [r for r in todo if r.get("id") == entry_id]
    todo = todo[:max(1, int(n or 1))]
    if not todo:
        return 0, ["Ulatne ke liye koi file-kaam nahi mila."]
    ok, lines = 0, []
    for e in todo:
        try:
            good, msg = _undo_one(e)
        except Exception as ex:
            good, msg = False, f"galti: {ex}"
        if good:
            e["undone"] = time.time()
            ok += 1
        lines.append(("✔ " if good else "✖ ") + _label(e) + " -> " + msg)
    _save(base, rows)
    return ok, lines
