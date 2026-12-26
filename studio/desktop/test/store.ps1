# Puts the Store package on this computer from its folder, which needs no signature, and starts the engine by the name that assistants use.
param([string]$Package)
$ErrorActionPreference = "Stop"
$key = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock"
New-Item -Path $key -Force | Out-Null
New-ItemProperty -Path $key -Name AllowDevelopmentWithoutDevLicense -PropertyType DWORD -Value 1 -Force | Out-Null
$folder = Join-Path $env:RUNNER_TEMP "store"
Copy-Item $Package "$folder.zip"
Expand-Archive "$folder.zip" $folder
Remove-Item "$folder\AppxBlockMap.xml", "$folder\[[]Content_Types[]].xml", "$folder\AppxSignature.p7x" -ErrorAction SilentlyContinue
Add-AppxPackage -Register "$folder\AppxManifest.xml"
Get-AppxPackage -Name MelihUnsal.nightskill | Format-List Name, Version, PackageFamilyName, InstallLocation
$alias = Join-Path $env:LOCALAPPDATA "Microsoft\WindowsApps\nightskill-engine.exe"
if (-not (Test-Path $alias)) { throw "the name nightskill-engine.exe is not there" }
$said = '{"id":1,"do":"hello"}' | & $alias serve
if (-not ($said -join "`n").Contains('"ok": true')) { throw "the engine said: $said" }
Write-Host "the engine answers by its name"
