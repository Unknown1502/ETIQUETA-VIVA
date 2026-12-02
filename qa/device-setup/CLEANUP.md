# Cleanup after device testing

## iPhone (the phone owner; see IOS-CERTIFICATE-STEPS.md section 4)
Remove the profile `EV QA TEMPORARY test CA …`, confirm the trust switch is gone, remove any Home Screen web app and Expo Go project data you do not want to keep.

## Android phone
Chrome: Settings > Site settings > All sites > `localhost` > Clear & reset (removes IndexedDB and cache for the test origin). Remove the installed web app if you added it. Settings > Developer options > *Revoke USB debugging authorizations* if you do not want this PC to stay trusted. Turn USB debugging off.

## PC (PowerShell)
```powershell
cd qa\device-setup
.\android-setup.ps1 -Cleanup                       # adb reverse/forward removed, adb server stopped
# stop serve-https.mjs, serve-ca.mjs, vite preview, expo start (Ctrl+C in their windows)
Remove-Item -Recurse -Force "$env:USERPROFILE\.etiqueta-viva-qa-tls"   # deletes the test CA and server PRIVATE keys
Remove-Item qa\device-setup\public\ev-qa-*.crt, qa\device-setup\public\ev-qa-*.pem, qa\device-setup\public\fingerprints.txt   # public files of the finished test
```
Optional: remove `%LOCALAPPDATA%\Android\Sdk\platform-tools` from the user `Path` (Settings > System > About > Advanced system settings > Environment Variables) and delete the folder if you no longer need adb. Delete `qa/` when device testing is over.
