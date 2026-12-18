<#
  PWK Vision OS - run the read-only survey steps 1-4 from Windows 11.

  Usage (PowerShell, inside vision-os\tools\windows):
    powershell -ExecutionPolicy Bypass -File .\Run-SafeSurvey.ps1 -Target 192.168.1.18
    powershell -ExecutionPolicy Bypass -File .\Run-SafeSurvey.ps1 -Target 192.168.1.18 -User admin

  Safety: every step is read-only (GET / DESCRIBE / Get* / TCP connect).
  Nothing is submitted, uploaded, flashed, reset or rebooted.
  The password (if any) is asked once and kept only in this process.
#>
param(
  [Parameter(Mandatory = $true)][string]$Target,
  [string]$User = "",
  [switch]$SkipOnvif
)
$ErrorActionPreference = "Stop"
$tools = Split-Path -Parent $PSScriptRoot
Set-Location $tools

$usePyLauncher = [bool](Get-Command py -ErrorAction SilentlyContinue)
function Invoke-Py([string[]]$a) { if ($usePyLauncher) { & py -3 @a } else { & python @a } }
Invoke-Py @("--version")
if ($LASTEXITCODE -ne 0) { Write-Error "Python 3.9+ is required (https://www.python.org/downloads/windows/)" }

if ($User) {
  $sec = Read-Host -AsSecureString "Password for $User (not stored)"
  $env:PWKVOS_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
    [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
  $userArgs = @("--user", $User)
} else { $userArgs = @() }

function Step($name, $argsList) {
  Write-Host "`n==== $name ====" -ForegroundColor Cyan
  Invoke-Py (@("-m", "pwkvos") + $argsList)
}

try {
  Step "1 ports" @("ports", "--target", $Target)
  Step "2 http"  (@("http", "--target", $Target) + $userArgs)
  Step "3 rtsp"  (@("rtsp", "--target", $Target, "--ffprobe") + $userArgs)
  if (-not $SkipOnvif) { Step "4 onvif" (@("onvif", "--target", $Target) + $userArgs) }
  Step "report" @("report")
} finally {
  Remove-Item Env:\PWKVOS_PASSWORD -ErrorAction SilentlyContinue
}
Write-Host "`nDone. Send the folder vision-os\evidence (zip) for analysis. It contains no password." -ForegroundColor Green
