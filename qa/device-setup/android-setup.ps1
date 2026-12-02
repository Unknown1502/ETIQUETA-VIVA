<#
Android device setup and connectivity check (PowerShell). Read-mostly: it lists devices, reports what it finds, and (only if a device is
authorised) sets up adb reverse so the phone's http://localhost:4173 and :8081 reach this PC. It never changes the phone's settings.
  .\android-setup.ps1                 check adb and list devices; if one is ready, print its details and set up adb reverse
  .\android-setup.ps1 -Open           additionally open http://localhost:4173/ in Chrome on the phone
  .\android-setup.ps1 -Cleanup        remove all adb reverse/forward rules and stop the adb server
Exit codes: 0 device ready, 3 BLOCKED (no device), 4 BLOCKED (device not authorised / offline), 5 adb missing.
#>
param([switch]$Open, [switch]$Cleanup)
$adb = Join-Path $env:LOCALAPPDATA 'Android\Sdk\platform-tools\adb.exe'
if (-not (Test-Path $adb)) { Write-Host 'BLOCKED: adb.exe not found. Install the official Android SDK Platform-Tools (see README.md).'; exit 5 }
if ($Cleanup) { & $adb reverse --remove-all; & $adb forward --remove-all; & $adb kill-server; Write-Host 'adb reverse/forward rules removed and adb server stopped.'; exit 0 }
& $adb version | Select-Object -First 2
Write-Host '--- adb devices -l'
$lines = (& $adb devices -l) | Select-Object -Skip 1 | Where-Object { $_.Trim() -ne '' }
$lines | ForEach-Object { Write-Host $_ }
if (-not $lines) { Write-Host 'BLOCKED: no Android device is attached. Plug in a physical phone with USB debugging enabled (Settings > Developer options), unlock it and accept the "Allow USB debugging?" prompt, then run this again.'; exit 3 }
$ready = $lines | Where-Object { $_ -match '\sdevice\s' }
if (-not $ready) { Write-Host 'BLOCKED: a device is listed but not usable (unauthorized or offline). Unlock the phone and accept the RSA fingerprint prompt; re-plug the cable if it does not appear.'; exit 4 }
$serial = ($ready | Select-Object -First 1).Split(' ')[0]
function Prop($name) { (& $adb -s $serial shell getprop $name).Trim() }
Write-Host "--- device $serial"
Write-Host ("model: {0} {1} | Android {2} (SDK {3}) | build {4}" -f (Prop 'ro.product.manufacturer'), (Prop 'ro.product.model'), (Prop 'ro.build.version.release'), (Prop 'ro.build.version.sdk'), (Prop 'ro.build.display.id'))
Write-Host ('physical device check (qemu flag; empty or 0 = real hardware): "{0}" / "{1}"' -f (Prop 'ro.kernel.qemu'), (Prop 'ro.boot.qemu'))
foreach ($pkg in 'com.android.chrome', 'host.exp.exponent') {
  $v = (& $adb -s $serial shell "dumpsys package $pkg" | Select-String 'versionName=' | Select-Object -First 1)
  Write-Host ("{0}: {1}" -f $pkg, $(if ($v) { $v.ToString().Trim() } else { 'NOT INSTALLED' }))
}
& $adb -s $serial reverse tcp:4173 tcp:4173 | Out-Null
& $adb -s $serial reverse tcp:8081 tcp:8081 | Out-Null
Write-Host '--- adb reverse --list'; & $adb -s $serial reverse --list
Write-Host 'READY. On the phone the app is at http://localhost:4173/ once the preview is running on this PC (npx vite preview --host 127.0.0.1 --port 4173 --outDir dist, in app/).'
if ($Open) { & $adb -s $serial shell am start -a android.intent.action.VIEW -d 'http://localhost:4173/' com.android.chrome | Out-Null; Write-Host 'Chrome was asked to open http://localhost:4173/' }
exit 0
