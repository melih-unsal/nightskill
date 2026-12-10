# Starts the nightskill daemon on Windows, so nightskill can learn Windows apps through
# UI Automation. Works on a normal Windows machine, a VM, or inside Windows Sandbox
# (see nightskill-sandbox.wsb next to this file).
#
#   powershell -ExecutionPolicy Bypass -File scripts\windows\start-daemon.ps1 [-Port 7101]
param(
  [int]$Port = 7101,
  [string]$Token = $env:NIGHTSKILL_DAEMON_TOKEN
)
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)

if (-not (Get-Command py -ErrorAction SilentlyContinue) -and -not (Get-Command python -ErrorAction SilentlyContinue)) {
  Write-Host "Python 3.12 not found, installing it ..."
  $installer = Join-Path $env:TEMP "python-3.12-amd64.exe"
  Invoke-WebRequest "https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe" -OutFile $installer
  Start-Process $installer -ArgumentList "/quiet InstallAllUsers=1 PrependPath=1 Include_launcher=1" -Wait
  $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
}
$python = if (Get-Command py -ErrorAction SilentlyContinue) { "py -3.12" } else { "python" }

$venv = Join-Path $repo ".venv-daemon"
if (-not (Test-Path $venv)) { Invoke-Expression "$python -m venv `"$venv`"" }
& "$venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
& "$venv\Scripts\python.exe" -m pip install --quiet -e "$repo[windows]"

if (-not $Token) { $Token = -join ((48..57) + (97..122) | Get-Random -Count 24 | ForEach-Object { [char]$_ }) }
$env:NIGHTSKILL_DAEMON_TOKEN = $Token

# Let the nightskill worker (on another machine, or Docker on the host) reach the daemon.
try {
  New-NetFirewallRule -DisplayName "nightskill daemon $Port" -Direction Inbound -LocalPort $Port -Protocol TCP -Action Allow -ErrorAction Stop | Out-Null
} catch { Write-Host "Could not add a firewall rule (run as administrator if the worker cannot connect)." }

$ip = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" } | Select-Object -First 1).IPAddress
Write-Host ""
Write-Host "Add this to .env on the machine that runs docker compose, then restart api and worker:"
Write-Host "  NIGHTSKILL_EXTRA_SLOTS=win1=http://${ip}:$Port      (same machine: http://host.docker.internal:$Port)"
Write-Host "  NIGHTSKILL_DAEMON_TOKEN=$Token"
Write-Host ""
& "$venv\Scripts\nightskill.exe" daemon --host 0.0.0.0 --port $Port
