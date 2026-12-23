"""MARGUS UPDATE (2026-12-10) - mehfooz, tukdon me update.

  manifest(dir)         - har file ka size + sha256 (shared/ aur user ki files kabhi shamil nahi)
  check(base)           - naya version mila? kitni files badlengi, kya naya hai
  stage(base)           - sirf badli files _update/stage me copy, har ek ka hash pakka
  apply_script(base)    - PowerShell script jo: Margus band hone ka intezar, purani files _update/rollback me,
                          nayi files jagah par, har file ka hash dobara, kuch bhi ghalat = sab purana wapas,
                          natija shared/update-result.json, phir Margus dobara khol de.
  rollback_script(base) - pichhla version wapas (rollback folder se)

Source: shared/update-source.txt me folder (default: Margus ka apna build folder). Baad me URL/zip.
Kuch bhi User ki "Restart and update" click ke baghair nahi lagta.
"""
import hashlib
import json
import os
import shutil
import time
from pathlib import Path

MANIFEST = "margus-manifest.json"
# Ye kabhi update se na badlein, na mitein (user ka data / raaz / pasand)
NEVER = {"gemini-key.txt", "gemini-key.dpapi", "contacts.json", "laptop-memory.json", "live-lang.txt",
         "live-voice.txt", "live-model.txt", MANIFEST}
SKIP_DIRS = {"shared", "_update", "__pycache__"}
DEFAULT_SOURCE = r"C:\Margus\softbuild\dist\Margus"   # sirf developer ke PC par
RELEASES_URL = "https://github.com/itsanusrafiq/margus-voice-assistant/releases/latest"
# 2026-12-23 public: har release ke saath version.json (version, sha256, size, changes) aur MargusSetup.exe
GH_DOWNLOAD = RELEASES_URL + "/download/"
PERSONAL_MARK = "personal-build.txt"     # -Personal build me hoti hai: is PC ka update sirf local build se


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _walk(root):
    root = Path(root)
    for dp, dns, fns in os.walk(root):
        rel_dir = Path(dp).relative_to(root)
        if rel_dir.parts and rel_dir.parts[0] in SKIP_DIRS:
            dns[:] = []
            continue
        dns[:] = [d for d in dns if not (not rel_dir.parts and d in SKIP_DIRS) and d != "__pycache__"]
        for fn in fns:
            rel = (rel_dir / fn).as_posix()
            if rel in NEVER or fn.endswith(".pyc"):
                continue
            yield rel, Path(dp) / fn


def manifest(root, version="", items=None, cache=None):
    """cache = purana manifest: size+mtime same ho to hash dobara nahi."""
    files = {}
    old = (cache or {}).get("files", {})
    for rel, p in _walk(root):
        st = p.stat()
        o = old.get(rel)
        if o and o[0] == st.st_size and abs(o[2] - st.st_mtime) < 1:
            files[rel] = o
        else:
            files[rel] = [st.st_size, _sha(p), st.st_mtime]
    return {"version": version, "items": items or [], "made": time.time(), "files": files}


def _read(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8-sig"))
    except Exception:
        return None


def _vt(v):
    try:
        return tuple(int(x) for x in str(v).split("."))
    except Exception:
        return (0,)


def source(base):
    f = Path(base) / "shared" / "update-source.txt"
    try:
        s = f.read_text(encoding="utf-8").strip()
        if s:
            return Path(s)
    except Exception:
        pass
    return Path(DEFAULT_SOURCE)


def write_build_manifest(dist, version, items):
    m = manifest(dist, version, items)
    (Path(dist) / MANIFEST).write_text(json.dumps(m), encoding="utf-8")
    return m


def _installed(base, version, wanted=()):
    """Is install ki files ka haal - SIRF wo files jo build ki fehrist me hain (ya pichhle build ne lagayi thin).
    Install folder ki apni chalti files (browser profile, logs) kabhi nahi chhooi jatin."""
    base = Path(base)
    p = base / MANIFEST
    m = _read(p) or {}
    old = m.get("files", {}) if m.get("from_build") else {}
    files = {}
    for rel in set(wanted) | set(old):
        f = base / rel
        try:
            st = f.stat()
        except OSError:
            continue
        o = (m.get("files") or {}).get(rel)
        if o and o[0] == st.st_size and abs(o[2] - st.st_mtime) < 1:
            files[rel] = o
        else:
            try:
                files[rel] = [st.st_size, _sha(f), st.st_mtime]
            except OSError:
                continue
    out = {"version": version or m.get("version", ""), "items": m.get("items") or [], "files": files,
           "from_build": bool(m.get("from_build"))}
    if not m.get("from_build"):
        p.write_text(json.dumps(out), encoding="utf-8")     # sirf hash ka cache; asal fehrist update ke baad
    return out


def _size(n):
    return f"{n / 1048576:.1f} MB" if n >= 1048576 else f"{max(1, n // 1024)} KB"


def check(base, cur_version=""):
    base = Path(base)
    out = {"version": cur_version, "available": False}
    rb = _read(base / "_update" / "rollback" / "info.json")
    out["rollback_version"] = (rb or {}).get("version", "")
    src = source(base)
    nm = _read(src / MANIFEST)
    if not nm:
        if not src.exists() and not (base / PERSONAL_MARK).exists():
            out.update(github_check(cur_version))      # aam user: naya version GitHub se
            return out
        out["error"] = ("This PC uses a personal build. Update it with build-prod-run.ps1 -Personal."
                        if (base / PERSONAL_MARK).exists() else "The new build has no file list (manifest).")
        out["url"] = RELEASES_URL
        return out
    im = _installed(base, cur_version, nm["files"])
    changed = [r for r, v in nm["files"].items() if im["files"].get(r, [None, None])[1] != v[1]]
    removed = [r for r in im["files"] if r not in nm["files"]] if im.get("from_build") else []
    newer = _vt(nm.get("version")) >= _vt(cur_version)
    out.update({"new_version": nm.get("version") or "?", "files": len(changed), "removed": len(removed),
                "size": _size(sum(nm["files"][r][0] for r in changed)), "items": nm.get("items") or [],
                "available": bool(changed or removed) and newer, "source": str(src)})
    return out


def stage(base, cur_version=""):
    """Badli files _update/stage me, hash pakka. Wapas: plan dict."""
    base = Path(base)
    src = source(base)
    nm = _read(src / MANIFEST)
    im = _installed(base, cur_version, nm["files"])
    changed = [r for r, v in nm["files"].items() if im["files"].get(r, [None, None])[1] != v[1]]
    removed = [r for r in im["files"] if r not in nm["files"]] if im.get("from_build") else []
    st = base / "_update" / "stage"
    shutil.rmtree(st, ignore_errors=True)
    for r in changed:
        d = st / r
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / r, d)
        if _sha(d) != nm["files"][r][1]:
            raise RuntimeError(f"copy kharab: {r}")
    plan = {"from": cur_version or im.get("version") or "", "to": nm.get("version"), "changed": changed, "removed": removed,
            "hashes": {r: nm["files"][r][1] for r in changed}, "made": time.time()}
    (base / "_update" / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
    nm2 = dict(nm)
    nm2["from_build"] = True
    (base / "_update" / "new-manifest.json").write_text(json.dumps(nm2), encoding="utf-8")
    return plan


_PS = r'''
$ErrorActionPreference = 'Stop'
$base = '__BASE__'
try { Start-Transcript -Path (Join-Path $base '_update\last.log') -Force | Out-Null } catch {}
$mode = '__MODE__'
$proc = '__PROC__'
$u = Join-Path $base '_update'
$res = Join-Path $base 'shared\update-result.json'
function Done($ok, $msg, $ver) {
  @{ ok = $ok; msg = $msg; version = $ver; mode = $mode; at = (Get-Date).ToString('s') } | ConvertTo-Json | Set-Content -Path $res -Encoding UTF8
  Remove-Item (Join-Path $base 'shared\user-quit.txt') -ErrorAction SilentlyContinue
  $exe = Join-Path $base 'Margus.exe'
  if ($proc -eq 'Margus' -and (Test-Path $exe)) { Start-Process $exe }
  exit 0
}
# 1) Margus band hone ka intezar (60 s), phir zabardasti
$t = 0
while ((Get-Process $proc -ErrorAction SilentlyContinue) -and $t -lt 60) { Start-Sleep 1; $t++ }
Get-Process $proc -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 2
# FIX 2026-12-11: band hone ke baad bhi Windows kuch second Margus.exe pakde rehta tha
# ("user-mapped section open") - copy fail, restore bhi fail, Margus khula hi nahi.
function CopyRetry($from, $to) {
  for ($i = 0; $i -lt 30; $i++) {
    try { Copy-Item -LiteralPath $from $to -Force -ErrorAction Stop; return } catch {
      if ($i -eq 29) { throw }; Get-Process $proc -ErrorAction SilentlyContinue | Stop-Process -Force; Start-Sleep -Milliseconds 700 }
  }
}
if ($mode -eq 'apply') {
  $plan = Get-Content (Join-Path $u 'plan.json') -Raw -Encoding UTF8 | ConvertFrom-Json
  $rb = Join-Path $u 'rollback.new'
  if (Test-Path $rb) { Remove-Item $rb -Recurse -Force }
  New-Item -ItemType Directory -Force $rb | Out-Null
  $added = @()
  try {
    # 2) purani files mehfooz
    foreach ($r in @($plan.changed) + @($plan.removed)) {
      $src = Join-Path $base $r
      if (Test-Path -LiteralPath $src) { $d = Join-Path $rb $r; New-Item -ItemType Directory -Force (Split-Path $d) | Out-Null; Copy-Item -LiteralPath $src $d -Force }
      elseif ($plan.changed -contains $r) { $added += $r }
    }
    # 3) nayi files jagah par + hash
    foreach ($r in $plan.changed) {
      $d = Join-Path $base $r; New-Item -ItemType Directory -Force (Split-Path $d) | Out-Null
      CopyRetry (Join-Path (Join-Path $u 'stage') $r) $d
      $h = (Get-FileHash -LiteralPath $d -Algorithm SHA256).Hash.ToLower()
      if ($h -ne $plan.hashes.$r) { throw "hash ghalat: $r" }
    }
    foreach ($r in $plan.removed) { Remove-Item -LiteralPath (Join-Path $base $r) -Force -ErrorAction SilentlyContinue }
    @{ version = $plan.from; added = $added; removed = @($plan.removed); changed = @($plan.changed) } | ConvertTo-Json -Depth 4 | Set-Content (Join-Path $rb 'info.json') -Encoding UTF8
    $old = Join-Path $u 'rollback'
    if (Test-Path $old) { Remove-Item $old -Recurse -Force }
    Rename-Item $rb 'rollback'
    Copy-Item (Join-Path $u 'new-manifest.json') (Join-Path $base 'margus-manifest.json') -Force
    Remove-Item (Join-Path $u 'stage') -Recurse -Force -ErrorAction SilentlyContinue
    Done $true ("Margus " + $plan.to + " lag gaya (" + @($plan.changed).Count + " files)") $plan.to
  } catch {
    # 4) kuch bhi ghalat: purani files wapas
    $err = $_.Exception.Message
    Get-ChildItem $rb -Recurse -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -ne 'info.json' } | ForEach-Object {
      $rel = $_.FullName.Substring($rb.Length + 1); try { CopyRetry $_.FullName (Join-Path $base $rel) } catch {} }
    foreach ($r in $added) { Remove-Item -LiteralPath (Join-Path $base $r) -Force -ErrorAction SilentlyContinue }
    Done $false ("Update nahi laga, purana Margus wapas: " + $err) $plan.from
  }
} else {
  $rb = Join-Path $u 'rollback'
  $info = Get-Content (Join-Path $rb 'info.json') -Raw -Encoding UTF8 | ConvertFrom-Json
  try {
    Get-ChildItem $rb -Recurse -File | Where-Object { $_.Name -ne 'info.json' } | ForEach-Object {
      $rel = $_.FullName.Substring($rb.Length + 1); $d = Join-Path $base $rel
      New-Item -ItemType Directory -Force (Split-Path $d) | Out-Null; Copy-Item -LiteralPath $_.FullName $d -Force }
    foreach ($r in @($info.added)) { Remove-Item -LiteralPath (Join-Path $base $r) -Force -ErrorAction SilentlyContinue }
    Remove-Item (Join-Path $base 'margus-manifest.json') -Force -ErrorAction SilentlyContinue
    Remove-Item $rb -Recurse -Force
    Done $true ("Margus " + $info.version + " wapas aa gaya") $info.version
  } catch { Done $false ("Wapas jaane me masla: " + $_.Exception.Message) "" }
}
'''


def _script(base, mode, proc="Margus"):
    base = Path(base)
    d = base / "_update"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{mode}.ps1"
    p.write_text(_PS.replace("__BASE__", str(base).replace("'", "''")).replace("__MODE__", mode).replace("__PROC__", proc), encoding="utf-8-sig")
    return p


def launch(base, mode):
    """Script ko alag, chhupa process bana kar chalao (Margus band hone ke baad bhi chalta rahe)."""
    import subprocess
    p = _script(base, mode)
    flags = 0x08000000 | 0x00000200      # NO_WINDOW | NEW_GROUP (DETACHED par PowerShell chalta hi nahi)
    subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden",
                      "-File", str(p)], creationflags=flags, close_fds=True, cwd=str(Path(base).parent))
    return str(p)


def take_result(base):
    p = Path(base) / "shared" / "update-result.json"
    r = _read(p)
    if r is not None:
        try:
            p.unlink()
        except Exception:
            pass
    return r


if __name__ == "__main__":
    import sys
    import tempfile
    if len(sys.argv) > 2 and sys.argv[1] == "build":          # build ke aakhir me: python margus_update.py build <dist>
        sys.path.insert(0, str(Path(__file__).parent))
        import margus_onboard as ob
        items = (ob.CHANGELOG.get(ob.VERSION) or [])
        m = write_build_manifest(sys.argv[2], ob.VERSION, items)
        print("MANIFEST", ob.VERSION, len(m["files"]), "files")
        sys.exit(0)
    # khud-test: nakli install + naya build
    t = Path(tempfile.mkdtemp())
    inst, new = t / "inst", t / "new"
    for d in (inst, new):
        (d / "_internal").mkdir(parents=True)
        (d / "shared").mkdir()
        (d / "a.py").write_text("v1", encoding="utf-8")
        (d / "_internal" / "lib.dll").write_bytes(b"same")
        (d / "gemini-key.txt").write_text("SECRET-" + d.name, encoding="utf-8")
    (new / "a.py").write_text("v2", encoding="utf-8")
    (new / "b.py").write_text("naya", encoding="utf-8")
    write_build_manifest(new, "2.1.0", ["kuch naya"])
    (inst / "shared" / "update-source.txt").write_text(str(new), encoding="utf-8")
    c = check(inst, "2.0.0")
    assert c["available"] and c["files"] == 2 and c["new_version"] == "2.1.0", c
    pl = stage(inst)
    assert sorted(pl["changed"]) == ["a.py", "b.py"] and "gemini-key.txt" not in json.dumps(pl), pl
    print("update OK", c["files"], "files,", c["size"], "| script:", Path(_script(inst, "apply")).name)


# ---------------------------------------------------------------- GitHub releases (2026-12-23)
def _http(url, timeout=15):
    import urllib.request
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Margus-updater"}),
                                  timeout=timeout)


def github_check(cur_version):
    """Naya version GitHub par? Sirf dekhta hai - kuch download/install nahi karta."""
    out = {"source": "github", "url": RELEASES_URL, "available": False}
    try:
        with _http(GH_DOWNLOAD + "version.json", timeout=10) as r:
            info = json.loads(r.read(200000).decode("utf-8"))
    except Exception as e:
        out["error"] = "Could not reach GitHub to check for updates (" + type(e).__name__ + ")."
        return out
    v = str(info.get("version") or "")
    out.update({"new_version": v, "available": bool(v) and _vt(v) > _vt(cur_version),
                "size": _size(int(info.get("size") or 0)) if info.get("size") else "",
                "items": [str(x) for x in (info.get("changes") or [])][:8],
                "sha256": str(info.get("sha256") or "").lower(),
                "installer": str(info.get("installer") or "MargusSetup.exe")})
    return out


def github_download(base, info, progress=None):
    """Installer download karo aur sha256 milao. Wapas: installer ka rasta. Ghalat = Exception."""
    import re as _re
    name = info.get("installer") or "MargusSetup.exe"
    if not _re.fullmatch(r"[A-Za-z0-9._-]+\.exe", name):
        raise ValueError("unexpected installer name")
    want = str(info.get("sha256") or "").lower()
    if not _re.fullmatch(r"[0-9a-f]{64}", want):
        raise ValueError("release has no valid sha256")
    d = Path(base) / "_update"
    d.mkdir(parents=True, exist_ok=True)
    part, final = d / (name + ".part"), d / name
    h = hashlib.sha256()
    with _http(GH_DOWNLOAD + name, timeout=30) as r, open(part, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        got, last = 0, -1
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            h.update(chunk)
            got += len(chunk)
            pct = int(got * 100 / total) if total else -1
            if progress and pct // 10 != last // 10:
                last = pct
                try:
                    progress(pct, got)
                except Exception:
                    pass
    if h.hexdigest() != want:
        part.unlink(missing_ok=True)
        raise ValueError("download check failed (sha256 does not match) - nothing was installed")
    os.replace(part, final)
    return final


def github_launch(installer):
    """Installer ko alag process me chupke se chalao; Margus band hota hai, installer laga kar dobara kholta hai."""
    import subprocess
    subprocess.Popen([str(installer), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/RELAUNCH=1"],
                     creationflags=0x00000008 | 0x00000200, close_fds=True)   # DETACHED | NEW_GROUP
