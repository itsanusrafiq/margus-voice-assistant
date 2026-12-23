# Aam build SAAF hai: koi key, contacts, yaad ya zaati file nahi -> softbuild\public\Margus (installer isi se).
# -Personal: malik ke apne laptop ka build (personal\ folder bhi upar) -> softbuild\dist\Margus (updater isi se leta hai).
param([switch]$Personal, [string]$Src = $PSScriptRoot)
# Src = Margus ka source folder (default: jahan ye script hai; laptop par C:\Margus). GitHub Actions bhi isi se chalta hai.
if (-not $Src) { $Src = 'C:\Margus' }
$Src = (Resolve-Path $Src).Path
$py = if ($env:MARGUS_PY) { $env:MARGUS_PY } else { 'py -3.13' }
function Invoke-Py {
  # 2026-12-23 FIX: pehle @pre/@args splat se 'py -3.13' par version aur script dono gum ho jate the (khali Python khulta tha).
  $parts = @($py -split ' ' | Where-Object { $_ })
  $all = @()
  if ($parts.Count -gt 1) { $all += $parts[1..($parts.Count - 1)] }
  $all += $args
  & $parts[0] $all
}
# 2026-12-09: pehle tools ka dhaancha jaancho - masla ho to build NAHI
$env:PYTHONIOENCODING = 'utf-8'
Invoke-Py "$Src\tests\smoke_static.py"
if ($LASTEXITCODE -ne 0) { Write-Output 'SMOKE FAIL - build roka'; exit 1 }
Get-Process MargusTst -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 2
$out = if ($Personal) { "$Src\softbuild\dist" } else { "$Src\softbuild\public" }
Remove-Item $out -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item "$Src\softbuild\build" -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item "$Src\softbuild\installer\MargusSetup.exe" -Force -ErrorAction SilentlyContinue
$src = $Src
$sb  = "$Src\softbuild"
New-Item -ItemType Directory -Force $sb | Out-Null
Push-Location $sb
Invoke-Py -m PyInstaller --noconfirm --clean --onedir --windowed --name Margus --icon "$src\margus.ico" --distpath "$out" --workpath "$sb\work" --specpath "$sb" --paths "$src" --collect-all webview --collect-all sounddevice --collect-all customtkinter --collect-all claude_agent_sdk --hidden-import PIL.Image --hidden-import margus_roman --hidden-import margus_roman_lex "$src\margus_entry.py" *>&1 | Tee-Object -FilePath "$sb\build.log" | Out-Null
$dist = "$out\Margus"
foreach ($f in 'margus_ui.html','live_mode.py','talker.py','margus_memory.py','margus_notes.py','margus_agent.py','margus_danger.py','margus_tags.py','margus_shell.py','margus_watch.py','margus_reflect.py','margus_files.py','margus_mind.py','margus_doer.py','margus_llm.py','margus_search.py','edge_glow.py','margus_selftest.py','margus_audio_meter.py','margus_recipes.py','margus_playbook.py','margus_apps.py','margus_skills.py','margus_undo.py','margus_secrets.py','margus_keys.py','margus_startup.py','margus_prefs.py','margus_audio.py','margus_soch.py','margus_update.py','margus_brain3.py','margus_yaad.py','margus_presence.py','margus_errors.py','margus_onboard.py','margus_schedule.py','margus_perms.py','margus_learn.py','margus_edition.py','margus_people.py','margus_hermes.py','margus_browser.py','mind_seed.json','margus_radio.ps1','tool_timeouts.py','margus_briefing.py','margus_google.py','margus_reminders.py','margus_report.py','shot.ps1','zoom.ps1','margus.ico','THIRD_PARTY_NOTICES.md','README.md') {
  Copy-Item "$src\$f" "$dist\$f" -Force -ErrorAction SilentlyContinue
}
# 2026-12-09: pehle "skills" folder ke andar "skills" banta tha (24 tah tak). Ab sirf andar ki cheezein.
if (Test-Path "$src\skills") { New-Item -ItemType Directory -Force "$dist\skills" | Out-Null; Copy-Item "$src\skills\*" "$dist\skills" -Recurse -Force -Exclude "skills" }
if (Test-Path "$src\brain") { Copy-Item "$src\brain" "$dist\brain" -Recurse -Force }
# 2026-12-11: 3D characters (three.js + three-vrm, aur VRoid se bane .vrm)
New-Item -ItemType Directory -Force "$dist\brand" | Out-Null
foreach ($f in 'mark-96.png','mark-32.png','icon-64.png','margus-logo-512.png') { Copy-Item "$src\assets\logo\$f" "$dist\brand\$f" -Force }
foreach ($d in 'vendor3d','chars3d','playbooks') { if (Test-Path "$src\$d") { New-Item -ItemType Directory -Force "$dist\$d" | Out-Null; Copy-Item "$src\$d\*" "$dist\$d" -Recurse -Force } }
New-Item -ItemType Directory -Force "$dist\shared" | Out-Null
if ($Personal) { 'personal build - update only with build-prod-run.ps1 -Personal' | Set-Content "$dist\personal-build.txt" -Encoding UTF8
  if (Test-Path "$src\personal") { Copy-Item "$src\personal\*" "$dist" -Recurse -Force -Exclude 'docs','ui_redesign','laptop-memory.json','characters','margus-bug-report.md' } }
else {
  # aakhri taala: zaati cheez nazar aaye to build fail
  $bad = Get-ChildItem $dist -Recurse -File | Where-Object { $_.Name -match '^(gemini-key|anthropic-key|contacts\.json|laptop-memory|deadlines_seed|graph\.json|monthly_notes)|\.dpapi$' -or ($_.Extension -eq '.db') }
  if ($bad) { $bad.FullName; Write-Output 'ZAATI FILE MILI - build roka'; exit 1 }
}
# 2026-12-10 MARGUS UPDATE: har file ka hash (updater sirf badli files laye)
Invoke-Py "$src\margus_update.py" build "$dist"
if (-not (Test-Path "$dist\Margus.exe")) { Write-Output 'Margus.exe NAHI BANA - build fail'; exit 1 }
New-Item -ItemType Directory -Force "$Src\shared" | Out-Null
"PROD_BUILD_DONE exe=" + (Test-Path "$dist\Margus.exe") | Set-Content "$Src\shared\prod-build.txt" -Encoding UTF8
Pop-Location
