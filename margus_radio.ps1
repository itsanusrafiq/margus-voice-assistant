param([string]$Kind = "Bluetooth", [string]$State = "Status")
# MARGUS RADIO (Phase 4): WiFi/Bluetooth radio aur Mobile Hotspot asal me on/off
# Output: ek line - "On" / "Off" / "ERR: ..."
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, [Type]$t) {
    $task = $asTask.MakeGenericMethod($t).Invoke($null, @($op))
    $task.Wait(15000) | Out-Null
    $task.Result
}
try {
    if ($Kind -eq "Hotspot") {
        [Windows.Networking.NetworkOperators.NetworkOperatorTetheringManager, Windows.Networking.NetworkOperators, ContentType = WindowsRuntime] | Out-Null
        [Windows.Networking.Connectivity.NetworkInformation, Windows.Networking.Connectivity, ContentType = WindowsRuntime] | Out-Null
        $p = [Windows.Networking.Connectivity.NetworkInformation]::GetInternetConnectionProfile()
        if (-not $p) { "ERR: internet connection nahi - hotspot nahi chal sakta"; exit }
        $m = [Windows.Networking.NetworkOperators.NetworkOperatorTetheringManager]::CreateFromConnectionProfile($p)
        $rt = [Windows.Networking.NetworkOperators.NetworkOperatorTetheringOperationResult]
        if ($State -eq "On" -and $m.TetheringOperationalState -ne "On") { Await ($m.StartTetheringAsync()) $rt | Out-Null }
        if ($State -eq "Off" -and $m.TetheringOperationalState -eq "On") { Await ($m.StopTetheringAsync()) $rt | Out-Null }
        Start-Sleep -Milliseconds 800
        "$($m.TetheringOperationalState)"
        exit
    }
    [Windows.Devices.Radios.Radio, Windows.System.Devices, ContentType = WindowsRuntime] | Out-Null
    Await ([Windows.Devices.Radios.Radio]::RequestAccessAsync()) ([Windows.Devices.Radios.RadioAccessStatus]) | Out-Null
    $radios = Await ([Windows.Devices.Radios.Radio]::GetRadiosAsync()) ([System.Collections.Generic.IReadOnlyList[Windows.Devices.Radios.Radio]])
    $r = $radios | Where-Object { $_.Kind -eq $Kind } | Select-Object -First 1
    if (-not $r) { "ERR: $Kind radio is laptop me nahi mila"; exit }
    if ($State -eq "On" -or $State -eq "Off") {
        $res = Await ($r.SetStateAsync($State)) ([Windows.Devices.Radios.RadioAccessStatus])
        if ("$res" -ne "Allowed") { "ERR: Windows ne ijazat nahi di ($res)"; exit }
        Start-Sleep -Milliseconds 700
    }
    "$($r.State)"
} catch { "ERR: $($_.Exception.Message)" }
