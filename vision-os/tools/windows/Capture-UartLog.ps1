<#
  PWK Vision OS - capture the UART boot log, LISTEN ONLY (approvals A-001/A-002, see docs/APPROVALS.md).

  Wiring (power OFF while connecting):
    adapter GND -> board G
    adapter RX  -> board TX (the pad identified by voltage measurement)
    adapter TX  -> NOT CONNECTED
    adapter VCC -> NOT CONNECTED
  Set the USB-TTL adapter to the logic level you measured (3.3 V or 1.8 V). Never 5 V.

  Usage (Windows PowerShell 5.1 = powershell.exe; PowerShell 7 lacks System.IO.Ports):
    powershell -ExecutionPolicy Bypass -File .\Capture-UartLog.ps1            # lists COM ports
    powershell -ExecutionPolicy Bypass -File .\Capture-UartLog.ps1 -Port COM5 -Baud 115200 -Seconds 120
  Start the script FIRST, then plug in the device's 12 V power.

  Event markers (PC-side only, never sent to the device): while capturing press
    I = USB stick inserted   R = USB stick removed   M = generic mark
  Each key writes "### PWKVOS-MARK <label> <elapsed s> ###" into uart_log.txt and marks.csv.
  For test U-2 (approval A-002) use -Seconds 300.

  This script only reads. It never calls Write() on the port, keeps DTR/RTS off,
  and with adapter TX unconnected nothing can reach the device anyway.
#>
param(
  [string]$Port = "",
  [int]$Baud = 115200,
  [int]$Seconds = 120,
  [string]$EvidenceDir = ""
)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System

$ports = [System.IO.Ports.SerialPort]::GetPortNames()
if (-not $Port) {
  Write-Host "Available COM ports: $($ports -join ', ')"
  Write-Host "Re-run with -Port COMx (check Device Manager > Ports for the USB-TTL adapter)."
  exit 0
}
if ($ports -notcontains $Port) { throw "Port $Port not found. Available: $($ports -join ', ')" }

if (-not $EvidenceDir) { $EvidenceDir = Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) "evidence" }
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$out = Join-Path $EvidenceDir "${stamp}_uart_${Baud}"
New-Item -ItemType Directory -Force -Path $out | Out-Null
$rawPath = Join-Path $out "uart_raw.bin"
$txtPath = Join-Path $out "uart_log.txt"

$sp = New-Object System.IO.Ports.SerialPort $Port, $Baud, ([System.IO.Ports.Parity]::None), 8, ([System.IO.Ports.StopBits]::One)
$sp.Handshake = [System.IO.Ports.Handshake]::None
$sp.DtrEnable = $false
$sp.RtsEnable = $false
$sp.ReadTimeout = 500
$raw = [System.IO.File]::Open($rawPath, [System.IO.FileMode]::CreateNew)
$total = 0
$latin = [System.Text.Encoding]::GetEncoding(28591)
$text = New-Object System.Text.StringBuilder
$marks = New-Object System.Collections.Generic.List[string]
$marks.Add("elapsed_s,label,byte_offset")
$started = Get-Date
$labels = @{ "I" = "USB_INSERTED"; "R" = "USB_REMOVED"; "M" = "MARK" }
try {
  $sp.Open()
  Write-Host "Listening on $Port @ $Baud 8N1 for $Seconds s. Power on the device now." -ForegroundColor Cyan
  $end = (Get-Date).AddSeconds($Seconds)
  $buf = New-Object byte[] 4096
  while ((Get-Date) -lt $end) {
    $n = $sp.BytesToRead
    if ($n -gt 0) {
      $got = $sp.Read($buf, 0, [Math]::Min($n, $buf.Length))
      $raw.Write($buf, 0, $got)
      $total += $got
      $chunk = $latin.GetString($buf, 0, $got)
      [void]$text.Append($chunk)
      Write-Host -NoNewline $chunk
    } else {
      Start-Sleep -Milliseconds 50
    }
    while ([Console]::KeyAvailable) {
      $key = [Console]::ReadKey($true).KeyChar.ToString().ToUpper()
      if ($labels.ContainsKey($key)) {
        $el = [Math]::Round(((Get-Date) - $started).TotalSeconds, 1)
        $line = "`r`n### PWKVOS-MARK $($labels[$key]) t=${el}s ###`r`n"
        [void]$text.Append($line)
        $marks.Add("$el,$($labels[$key]),$total")
        Write-Host $line -ForegroundColor Magenta
      }
    }
  }
} finally {
  if ($sp.IsOpen) { $sp.Close() }
  $raw.Close()
}

$bytes = [System.IO.File]::ReadAllBytes($rawPath)
[System.IO.File]::WriteAllText($txtPath, $text.ToString(), $latin)
$marks | Set-Content -Encoding ASCII (Join-Path $out "marks.csv")
$printable = ($bytes | Where-Object { ($_ -ge 32 -and $_ -le 126) -or $_ -eq 9 -or $_ -eq 10 -or $_ -eq 13 }).Count
$ratio = if ($bytes.Length) { [Math]::Round($printable / $bytes.Length, 3) } else { 0 }
@{ port = $Port; baud = $Baud; seconds = $Seconds; bytes = $total; printable_ratio = $ratio;
   mode = "listen-only (RX+GND); no bytes sent"; captured = (Get-Date -Format o) } |
  ConvertTo-Json | Set-Content -Encoding UTF8 (Join-Path $out "meta.json")
Get-ChildItem $out -File | Get-FileHash -Algorithm SHA256 |
  ForEach-Object { "{0}  {1}" -f $_.Hash.ToLower(), (Split-Path -Leaf $_.Path) } |
  Set-Content -Encoding ASCII (Join-Path $out "SHA256SUMS")

Write-Host "`n`nSaved $total bytes to $out (printable ratio $ratio)" -ForegroundColor Green
if ($total -eq 0) {
  Write-Host "No data: check GND, try the other pad (T/R), confirm the device was powered on during capture." -ForegroundColor Yellow
} elseif ($ratio -lt 0.85) {
  Write-Host "Text looks garbled: re-run with -Baud 57600, 38400, 9600 or 921600." -ForegroundColor Yellow
} else {
  Write-Host "Next: cd ..; python -m pwkvos bootlog `"$txtPath`""
}
