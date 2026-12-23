"""MARGUS CHABI-GHAR (2026-12-10) - API keys Windows ke taale (DPAPI) me.

Key saade text file me ho to koi bhi program ya copy ki hui file use parh sakti hai - bill User (ya
kal ke customer) ke naam par. Windows DPAPI se band ki hui key SIRF isi Windows user ke account par
khulti hai; file kisi aur PC par le jao to bekaar.

  read(base, "gemini")  -> pehle <name>-key.dpapi (khol kar), na ho to <name>-key.txt. Kabhi crash nahi.
  seal(base, "gemini")  -> txt ki key taale me band (.dpapi). txt ko hatana alag qadam (remove_plain).
  status(base)          -> kaun si key kahan hai (value kabhi nahi - sirf aakhri 4 harf).
"""
import ctypes
import ctypes.wintypes as wt
from pathlib import Path

_ENTROPY = b"Margus-chabi-ghar-v1"


class _BLOB(ctypes.Structure):
    _fields_ = [("cbData", wt.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _blob(data):
    buf = ctypes.create_string_buffer(data, len(data))
    return _BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf


def _protect(data, unprotect=False):
    crypt = ctypes.windll.crypt32
    kernel = ctypes.windll.kernel32
    src, _k1 = _blob(data)
    ent, _k2 = _blob(_ENTROPY)
    out = _BLOB()
    fn = crypt.CryptUnprotectData if unprotect else crypt.CryptProtectData
    args = (ctypes.byref(src), None, ctypes.byref(ent), None, None, 0x01, ctypes.byref(out))
    if unprotect:
        ok = fn(*args)
    else:
        ok = fn(ctypes.byref(src), "Margus key", ctypes.byref(ent), None, None, 0x01, ctypes.byref(out))
    if not ok:
        raise OSError("DPAPI nakaam")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        kernel.LocalFree(out.pbData)


def _paths(base, name):
    b = Path(base)
    return b / f"{name}-key.dpapi", b / f"{name}-key.txt"


def read(base, name="gemini"):
    sealed, plain = _paths(base, name)
    try:
        if sealed.exists():
            k = _protect(sealed.read_bytes(), unprotect=True).decode("utf-8").strip()
            if k:
                return k
    except Exception:
        pass
    try:
        return plain.read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def seal(base, name="gemini"):
    """txt wali key taale me. Wapas True agar taala lag kar wohi key wapas khuli."""
    sealed, plain = _paths(base, name)
    try:
        k = plain.read_text(encoding="utf-8").strip()
        if not k:
            return False
        sealed.write_bytes(_protect(k.encode("utf-8")))
        return read(base, name) == k
    except Exception:
        return False


def write(base, name, key):
    """Nayi key (settings se): taale me + txt bhi (Hermes waghera abhi txt parhte hain)."""
    sealed, plain = _paths(base, name)
    key = (key or "").strip()
    plain.write_text(key, encoding="utf-8")
    try:
        sealed.write_bytes(_protect(key.encode("utf-8")))
    except Exception:
        pass


def remove_plain(base, name="gemini"):
    """Sirf tab jab taala wali key sahi khulti ho - txt hatao (User ki haan ke baad)."""
    sealed, plain = _paths(base, name)
    if sealed.exists() and read(base, name) and plain.exists():
        k = read(base, name)
        if k == plain.read_text(encoding="utf-8").strip():
            plain.unlink()
            return True
    return False


def machine_id(base):
    """Is PC ki PAKKI pehchan (license ke liye). Windows ka MachineGuid (USB/card lagne se nahi badalta),
    hash kar ke - asal GUID kahin nahi jata. Ek dafa bani to shared/machine-id.json me; phir wahi."""
    import hashlib
    import json
    import winreg
    f = Path(base) / "shared" / "machine-id.json"
    try:
        v = json.loads(f.read_text(encoding="utf-8")).get("id", "")
        if len(v) == 32:
            return v
    except Exception:
        pass
    guid = ""
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                            winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
            guid = winreg.QueryValueEx(k, "MachineGuid")[0]
    except Exception:
        pass
    if not guid:
        return ""                          # bharose ki pehchan na mile to cache nahi (agli dafa phir koshish)
    mid = hashlib.sha256(("margus|" + guid).encode()).hexdigest()[:32]
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"id": mid}), encoding="utf-8")
    except Exception:
        pass
    return mid


def status(base):
    out = {}
    for n in ("gemini", "anthropic", "openai", "openrouter"):
        sealed, plain = _paths(base, n)
        if sealed.exists() or plain.exists():
            k = read(base, n)
            out[n] = {"taala": sealed.exists(), "saada_file": plain.exists(), "aakhri4": k[-4:] if k else ""}
    return out


if __name__ == "__main__":
    import tempfile
    d = Path(tempfile.mkdtemp())
    (d / "gemini-key.txt").write_text("AIzaTEST-1234567890-abcd", encoding="utf-8")
    print("seal:", seal(d), "| read:", read(d)[-4:], "| status:", status(d))
    print("remove_plain:", remove_plain(d), "| read baad:", read(d)[-4:], "| status:", status(d))
    print("taala file me saada key?", b"abcd" in (d / "gemini-key.dpapi").read_bytes())
