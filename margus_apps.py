"""APP INDEX (2026-12-09, User: "Margus ko itna to pata ho kaun si app install hai, kahan padi
hai" - ek Chinese-naam wali app baar baar nahi khuli: list me naam Chinese tha, aur PowerShell ka
output purani encoding me Chinese harf kha jata tha).

Har app ke KAI naam: Start Menu/Desktop ka naam, exe ka naam, exe ke FOLDER ka naam
(jaise wechat-desktop -> 'wechat'), aur mashhoor Chinese apps ke angrezi/pinyin naam.
build(base) -> shared/apps-index.json ;  find(base, query) -> [ {name, open, exe, why} ]
"""
import difflib
import json
import re
import subprocess
import time
from pathlib import Path

# Chinese naam -> angrezi / pinyin (User jis naam se bulata hai)
CN_ALIAS = {
    "微信": ["wechat", "weixin", "we chat"],
    "百度网盘": ["baidu netdisk", "baidu wangpan", "baidu pan", "baidu drive", "baidu"],
    "智能播放器": ["baidu player", "smart player", "zhineng bofangqi"],
    "卸载百度网盘": [],
    "微信": ["wechat", "weixin"],
    "抖音": ["douyin", "chinese tiktok"],
    "剪映": ["jianying", "capcut china"],
    "腾讯视频": ["tencent video"],
    "爱奇艺": ["iqiyi"],
    "优酷": ["youku"],
    "钉钉": ["dingtalk"],
    "飞书": ["feishu", "lark"],
    "QQ音乐": ["qq music"],
    "网易云音乐": ["netease music", "netease cloud music"],
}
_GENERIC = {"bin", "app", "apps", "application", "programs", "program files", "program files (x86)",
            "current", "local", "roaming", "appdata", "desktop", "x64", "x86", "win64", "client", "launcher"}


def _norm(s):
    return re.sub(r"[\s\-_.()\[\]]+", "", str(s or "").lower())


def _path(base):
    return Path(base) / "shared" / "apps-index.json"


_PS = r"""
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$out = @()
$sh = New-Object -ComObject Shell.Application
try { $sh.NameSpace('shell:AppsFolder').Items() | ForEach-Object { $out += [pscustomobject]@{k='apps'; name=$_.Name; open='appid:' + $_.Path; exe=''} } } catch {}
$dirs = @("$env:APPDATA\Microsoft\Windows\Start Menu", "$env:ProgramData\Microsoft\Windows\Start Menu",
          [Environment]::GetFolderPath('Desktop'), "$env:PUBLIC\Desktop")
foreach ($d in $dirs) {
  if (-not (Test-Path $d)) { continue }
  Get-ChildItem $d -Recurse -Include *.lnk,*.url -ErrorAction SilentlyContinue | ForEach-Object {
    $exe = ''
    try { $f = $sh.NameSpace($_.DirectoryName).ParseName($_.Name); if ($f -and $f.IsLink) { $exe = $f.GetLink.Path } } catch {}
    $out += [pscustomobject]@{k='lnk'; name=$_.BaseName; open=$_.FullName; exe=$exe}
  }
}
$keys = 'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*','HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*','HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*'
Get-ItemProperty $keys -ErrorAction SilentlyContinue | Where-Object { $_.DisplayName } | ForEach-Object {
  $ico = "$($_.DisplayIcon)" -replace ',\s*-?\d+$','' -replace '"',''
  if ($ico -match '\.exe$' -and (Test-Path $ico)) { $out += [pscustomobject]@{k='reg'; name=$_.DisplayName; open=$ico; exe=$ico} }
}
$out | ConvertTo-Json -Compress
"""


def build(base):
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", _PS], capture_output=True,
                           timeout=120, creationflags=0x08000000)
        raw = json.loads((r.stdout or b"").decode("utf-8", "replace") or "[]")
    except Exception:
        raw = []
    if isinstance(raw, dict):
        raw = [raw]
    apps = {}
    for it in raw:
        name = str(it.get("name") or "").strip()
        if not name or "uninstall" in name.lower() or name.startswith("卸载"):
            continue
        clean = re.sub(r"\s+\d+(\.\d+)+$", "", name)              # '微信 1.0.6' -> '微信'
        e = apps.setdefault(clean.lower(), {"name": clean, "open": "", "exe": "", "aliases": set()})
        op, exe = str(it.get("open") or ""), str(it.get("exe") or "")
        # uninstaller/setup/updater KABHI khulne ka raasta nahi (CapCut ka icon uninst.exe tha)
        _bad = re.compile(r"(unins|uninstall|setup|update|updater|crashpad|helper)[^\\/]*\.exe$", re.I)
        if _bad.search(exe):
            exe = ""
        if _bad.search(op):
            continue
        # khulne ka sab se pakka raasta: exe > shortcut > appid
        rank = {"reg": 3, "lnk": 2, "apps": 1}.get(it.get("k"), 0)
        if rank >= e.get("_rank", 0) and op:
            e["open"], e["_rank"] = (exe if exe.lower().endswith(".exe") else op), rank
        if exe.lower().endswith(".exe"):
            e["exe"] = exe
    for e in apps.values():
        al = {e["name"]}
        al.update(CN_ALIAS.get(e["name"], []))
        if e["exe"]:
            p = Path(e["exe"])
            al.add(p.stem)
            for part in (p.parent.name, p.parent.parent.name):
                if part and part.lower() not in _GENERIC:
                    al.add(part)
                    al.add(re.sub(r"[-_ ](desktop|app|client|launcher|setup)$", "", part, flags=re.I))
        e["aliases"] = sorted({a for a in al if a})
        e.pop("_rank", None)
    out = sorted(apps.values(), key=lambda x: x["name"].lower())
    p = _path(base)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"at": time.time(), "apps": out}, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


_BUILDING = [False]


def _bg_build(base):
    if _BUILDING[0]:
        return
    _BUILDING[0] = True

    def _w():
        try:
            build(base)
        finally:
            _BUILDING[0] = False
    import threading
    threading.Thread(target=_w, daemon=True, name="apps-index-rebuild").start()


def load(base, max_age=6 * 3600):
    """Purana index foran (talaash kabhi 30s na atke); purana ho to naya PEECHE banta hai."""
    try:
        d = json.loads(_path(base).read_text(encoding="utf-8"))
        if d.get("apps"):
            if time.time() - d.get("at", 0) > max_age:
                _bg_build(base)
            return d["apps"]
    except Exception:
        pass
    return build(base)                 # bilkul pehli dafa - koi index hai hi nahi


def find(base, query, limit=5):
    """Naam (kisi bhi zubaan/spelling) se app. Behtareen pehle."""
    q = _norm(query)
    if not q:
        return []
    scored = []
    for e in load(base):
        best, why = 0.0, ""
        for a in e["aliases"]:
            na = _norm(a)
            if not na:
                continue
            if na == q:
                s = 3.0
            elif len(q) >= 3 and (q in na or na in q):
                s = 2.0 + min(len(q), len(na)) / max(len(q), len(na))
            else:
                s = difflib.SequenceMatcher(None, q, na).ratio()
                s = s * 1.5 if s >= 0.8 else 0
            if s > best:
                best, why = s, a
        if best > 0:
            scored.append((best, {"name": e["name"], "open": e["open"], "exe": e["exe"], "why": why}))
    scored.sort(key=lambda x: -x[0])
    return [x[1] for x in scored[:limit]]


if __name__ == "__main__":
    import sys
    b = sys.argv[1] if len(sys.argv) > 1 else "."
    apps = build(b)
    print("apps:", len(apps))
    for q in sys.argv[2:]:
        print(q, "->", [(h["name"], h["why"], h["open"][-60:]) for h in find(b, q)])
