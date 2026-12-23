# -*- coding: utf-8 -*-
"""MARGUS SHELL & PATH POLICY (Phase 2).

Universal laptop execution (run_powershell, run_python) aur multi-drive
file safety policy. Stdlib only.

3 risk levels for shell/python:
  - blocked : OS/disk tabahi (format, diskpart, bcdedit, reg delete HKLM)
  - write   : koi bhi badlav/execution (file write/delete/move, install,
              process kill, git push, network download, CLI agents) ->
              User ki voice confirmation + armed.json ('system') lazmi.
  - read    : sirf parhna / dekhna / hisab -> foran chalta hai.
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

_BLOCKED_SYSTEM_DIRS = (
    r"c:\windows",
    r"c:\program files",
    r"c:\program files (x86)",
    r"c:\programdata",
    r"c:\recovery",
    r"c:\$recycle.bin",
    r"c:\system volume information",
    r"c:\boot",
    r"c:\efi",
)

# Catastrophic commands that must NEVER run even with confirm=True.
_HARD_BLOCK_RE = re.compile(
    r"(?i)"
    r"(\bformat-volume\b|\bdiskpart\b|\bbcdedit\b|\bvssadmin\s+delete\b"
    r"|\bcipher\s+/w|\breg\s+delete\s+hklm\b|\bclear-disk\b"
    r"|\bremove-partition\b|\bformat\s+[a-z]:"
    r"|\btakeown\b.*\\windows\b|\bicacls\b.*\\windows\b"
    r"|rm\s+-rf\s+[/\\]|shutil\.rmtree\s*\(\s*['\"][a-z]:[/\\]{1,2}['\"])"
)

# Mutating / side-effect patterns in PowerShell.
_PS_WRITE_RE = re.compile(
    r"(?i)"
    r"(\bremove-item\b|\brm\b|\bdel\b|\berase\b|\brmdir\b|\brd\b"
    r"|\bmove-item\b|\bmv\b|\brename-item\b|\bren\b|\bnew-item\b|\bmkdir\b"
    r"|\bcopy-item\b|\bcp\b|\bset-content\b|\badd-content\b|\bout-file\b"
    r"|\bstop-process\b|\btaskkill\b|\bkill\b|\bstart-process\b"
    r"|\bstop-service\b|\bstart-service\b|\brestart-service\b"
    r"|\bset-itemproperty\b|\bnew-itemproperty\b|\bremove-itemproperty\b"
    r"|\breg\s+(add|delete|import)\b|\bschtasks\b|\bsc\.exe\b"
    r"|\bwinget\s+(install|uninstall|upgrade)\b|\bchoco\b"
    r"|\bpip\s+(install|uninstall)\b|\bnpm\s+(install|uninstall|run)\b"
    r"|\bpnpm\s+(add|install|remove|update)\b"
    r"|\b(invoke-webrequest|iwr|curl|wget)\b.*(-outfile|-o\b|-method\s+(post|put|delete))"
    r"|\b(invoke-expression|iex)\b|\bnetsh\b|\bpowercfg\b"
    r"|\bshutdown\b|\brestart-computer\b|\bstop-computer\b"
    r"|\bgit\s+(commit|push|pull|reset|clean|checkout|merge|rebase|stash)\b"
    r"|\b(claude|codex|ffmpeg|yt-dlp)\b"
    r"|>>|(?<![\d&])>(?!&\d)|\btee-object\b)"
)

# Mutating / side-effect patterns in Python.
_PY_WRITE_RE = re.compile(
    r"(?i)"
    r"(\bos\.(remove|unlink|rmdir|removedirs|rename|replace|makedirs|mkdir|system|popen|exec\w*|spawn\w*)\b"
    r"|\bshutil\.(rmtree|move|copy|copy2|copytree|make_archive|unpack_archive)\b"
    r"|\bsubprocess\.(run|popen|call|check_call|check_output)\b"
    r"|\.(write_text|write_bytes|unlink|rmdir|mkdir|rename|replace)\s*\("
    r"|\bopen\s*\([^)]*,\s*['\"][wax+]"
    r"|\burllib\.request\.urlretrieve\b|\bwinreg\.(setvalue|delete\w*|createkey)\b"
    r"|\bctypes\.windll\b)"
)


def _norm_win(p):
    return str(p).rstrip("\\/").lower()


def check_file_path(raw, base_dir, known_folder_fn=None):
    """Multi-drive safe path resolver.

    Allows user libraries, base_dir, safe C:\\ folders, and other drives
    (D:\\, E:\\, ...). Blocks OS directories and AppData outside base_dir.
    Returns resolved Path or None.
    """
    try:
        raw_s = (raw or "").strip().strip('"')
        if not raw_s:
            return None
        p = Path(raw_s).expanduser()
        if not p.is_absolute():
            desktop = (known_folder_fn("Desktop") if known_folder_fn
                       else (Path.home() / "Desktop"))
            p = desktop / p
        p = p.resolve()
        low = _norm_win(p)
        base_low = _norm_win(Path(base_dir).resolve())

        for blk in _BLOCKED_SYSTEM_DIRS:
            if low == blk or low.startswith(blk + "\\"):
                return None

        appdata = _norm_win(Path(os.environ.get(
            "LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))).parent)
        if (low == appdata or low.startswith(appdata + "\\")) and not (
                low == base_low or low.startswith(base_low + "\\")):
            return None

        return p
    except Exception:
        return None


def is_drive_root(path):
    """True if path is a drive root like C:\\ or D:\\."""
    try:
        p = Path(path).resolve()
        return p == p.parent
    except Exception:
        return True


def classify_powershell(script, mode="auto"):
    """Return ('read'|'write'|'blocked', reason)."""
    s = (script or "").strip()
    if not s:
        return "blocked", "khaali command"
    if _HARD_BLOCK_RE.search(s):
        return "blocked", "ye command OS ya disk ko nuqsan pohancha sakta hai"
    m = (mode or "auto").strip().lower()
    if m == "write" or _PS_WRITE_RE.search(s):
        return "write", "system/file badlav wala command"
    return "read", "read-only"


def classify_python(code, mode="auto"):
    """Return ('read'|'write'|'blocked', reason)."""
    c = (code or "").strip()
    if not c:
        return "blocked", "khaali code"
    if _HARD_BLOCK_RE.search(c):
        return "blocked", "ye code OS ya disk ko nuqsan pohancha sakta hai"
    m = (mode or "auto").strip().lower()
    if m == "write" or _PY_WRITE_RE.search(c):
        return "write", "file/process badlav wala Python code"
    return "read", "read-only"


def _find_python_exe():
    if not getattr(sys, "frozen", False):
        return sys.executable
    for cand in ("python", "python3"):
        hit = shutil.which(cand)
        if hit and "WindowsApps" not in hit:
            return hit
    roots = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Python",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Python",
    ]
    for r in roots:
        if r.exists():
            for exe in sorted(r.rglob("python.exe"), reverse=True):
                if "venv" not in str(exe).lower():
                    return str(exe)
    return None


# ===== MARGUS COMMAND RUNNER (2026-12-10) =====
# Purana tareeqa: subprocess.run(capture_output) + `powershell -Command <script>`. Teen asal masle:
#   1. Script ne koi GUI app kholi (notepad, explorer, chrome) -> wo app pipes ki varis ban kar unhein
#      khula rakhti -> Margus "timeout" kehta halanke kaam ho chuka tha.
#   2. Timeout par sirf powershell marta tha; andar ke bache (child) chalte rehte.
#   3. Script command-line se jati thi -> quotes/`$` toot-te, Urdu output ulta-pulta.
# Margus ka hal:
#   * Output PIPE ki jagah FILE me (stdout/stderr temp files). Ab GUI app kuch bhi pakde, Margus sirf
#     asal process ke khatam hone ka intezar karta hai.
#   * Script ek .ps1 (UTF-8 BOM) se `-File` -> koi quoting nahi; output UTF-8.
#   * -NonInteractive: koi "Press Y" prompt kabhi latak na sake.
#   * Timeout par `taskkill /T /F` - poora khandan band.
#   * Cmd ki zabaan (&&, %VAR%, mklink, dir /s) pehchan kar cmd.exe me; ya PowerShell parse/samajh
#     na paye aur kuch chala hi na ho to wahi command cmd.exe me (dobara chalana be-zarar).
import tempfile as _tempfile
import time as _time
import uuid as _uuid

_RUN_DIR = Path(_tempfile.gettempdir()) / "margus-run"
_PS_PRELUDE = ("$ProgressPreference='SilentlyContinue'\r\n"
               "try { [Console]::OutputEncoding=[Text.UTF8Encoding]::new($false) } catch {}\r\n"
               "$OutputEncoding=[Text.UTF8Encoding]::new($false)\r\n")
_CMD_HINT = re.compile(r"(&&|\|\||%[A-Za-z_][A-Za-z0-9_]*%|^\s*(?:mklink|dir\s+/|copy\s+/|xcopy|robocopy|del\s+/|rd\s+/|rmdir\s+/|md\s|"
                       r"sc\s+(?:query|start|stop)|net\s+(?:use|user|start|stop)|start\s+\"\"|set\s+\w+=|ren\s|attrib\s|type\s+\S+\.\w+\s*$))",
                       re.IGNORECASE | re.MULTILINE)
_PS_NOT_UNDERSTOOD = re.compile(r"ParserError|is not recognized as the name of a cmdlet|"
                                r"Unexpected token|The token '&&' is not a valid|MissingEndCurlyBrace", re.IGNORECASE)


def _decode(raw):
    for enc in ("utf-8", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def _kill_tree(pid):
    try:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True, timeout=15,
                       creationflags=_NO_WINDOW)
    except Exception:
        pass


def _run_files(cmd, cwd=None, timeout=60):
    """Output files me; sirf asal process ke EXIT ka intezar; timeout par poora tree band.
    Wapas (rc, stdout, stderr). Timeout par subprocess.TimeoutExpired (purane bulane wale isi ko pakarte hain)."""
    timeout = max(5, min(140, int(timeout or 60)))
    _RUN_DIR.mkdir(parents=True, exist_ok=True)
    tag = _uuid.uuid4().hex[:10]
    out_p, err_p = _RUN_DIR / f"{tag}.out", _RUN_DIR / f"{tag}.err"
    kw = {"stdin": subprocess.DEVNULL}
    if cwd and Path(cwd).is_dir():
        kw["cwd"] = str(cwd)
    if _NO_WINDOW:
        kw["creationflags"] = _NO_WINDOW
    try:
        with open(out_p, "wb") as fo, open(err_p, "wb") as fe:
            proc = subprocess.Popen(cmd, stdout=fo, stderr=fe, **kw)
            try:
                rc = proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                _kill_tree(proc.pid)
                raise
        out = _decode(out_p.read_bytes()).strip()
        err = _decode(err_p.read_bytes()).strip()
        return rc, out, err
    finally:
        for f in (out_p, err_p):
            try:
                f.unlink()
            except Exception:
                pass


def _run_proc(cmd, cwd=None, timeout=60):
    return _run_files(cmd, cwd=cwd, timeout=timeout)


def _run_cmd(script, cwd=None, timeout=60):
    return _run_files(["cmd.exe", "/d", "/s", "/c", script], cwd=cwd, timeout=timeout)


def run_powershell(script, cwd=None, timeout=60):
    """Margus ka PowerShell: .ps1 file se, UTF-8, bina prompt; cmd ki zabaan ho to cmd.exe.
    Wapas (rc, stdout, stderr)."""
    script = str(script or "")
    first = script.strip().splitlines()[0] if script.strip() else ""
    if _CMD_HINT.search(script) and not re.search(r"\$\w|Get-|Set-|New-|\|\s*(?:Select|Where|ForEach)", script):
        return _run_cmd(script.replace("\r\n", " & ").replace("\n", " & "), cwd=cwd, timeout=timeout)
    _RUN_DIR.mkdir(parents=True, exist_ok=True)
    ps1 = _RUN_DIR / f"m{_uuid.uuid4().hex[:10]}.ps1"
    ps1.write_text(_PS_PRELUDE + script, encoding="utf-8-sig")
    t0 = _time.time()
    try:
        rc, out, err = _run_files(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                                   "-File", str(ps1)], cwd=cwd, timeout=timeout)
    finally:
        try:
            ps1.unlink()
        except Exception:
            pass
    # -File wali PowerShell ghalti par bhi 0 deti hai: sirf ghalti aur koi output nahi = nakaam
    if rc == 0 and err and not out:
        rc = 1
    # PowerShell samajh hi na saka aur kuch chala nahi -> cmd.exe me (sirf ek-line commands)
    if rc != 0 and not out and _PS_NOT_UNDERSTOOD.search(err) and "\n" not in script.strip():
        left = max(5, int(timeout - (_time.time() - t0)))
        rc2, out2, err2 = _run_cmd(first, cwd=cwd, timeout=left)
        if rc2 == 0 or out2:
            return rc2, out2, err2
    return rc, out, err


def run_python(code, cwd=None, timeout=60):
    """Run Python snippet in a clean subprocess and return (rc, stdout, stderr)."""
    exe = _find_python_exe()
    if not exe:
        return 127, "", "System me Python executable nahi mila."
    env_code = "import sys\ntry:\n    sys.stdout.reconfigure(encoding='utf-8')\n    sys.stderr.reconfigure(encoding='utf-8')\nexcept Exception:\n    pass\n" + str(code or "")
    return _run_files([exe, "-X", "utf8", "-c", env_code], cwd=cwd, timeout=timeout)


def format_exec_output(rc, out, err, limit=4500):
    parts = []
    if out:
        parts.append(out[:limit])
    if err:
        parts.append("ERR: " + err[:1200])
    if not parts:
        parts.append("(koi output nahi)")
    body = "\n".join(parts)
    if rc == 0:
        return body
    return f"Exit code {rc}:\n{body}"
