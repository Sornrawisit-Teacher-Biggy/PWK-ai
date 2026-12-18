<#
  No-Python fallback: TCP connect check of the handover port list (§8.1).
  Usage: powershell -ExecutionPolicy Bypass -File .\Quick-PortCheck.ps1 -Target 192.168.1.18
  Read-only: opens and closes TCP connections only.
#>
param([Parameter(Mandatory = $true)][string]$Target, [int]$TimeoutMs = 1500)
$ip = [System.Net.IPAddress]::Parse($Target)
$b = $ip.GetAddressBytes()
$private = ($b[0] -eq 10) -or ($b[0] -eq 192 -and $b[1] -eq 168) -or ($b[0] -eq 172 -and $b[1] -ge 16 -and $b[1] -le 31) -or ($b[0] -eq 169 -and $b[1] -eq 254)
if (-not $private) { throw "Refusing non-private target $Target (lab network only)" }

$ports = 21,22,23,80,90,443,554,8000,8080,8899,34567,9527,37777
"Ping: " + (Test-Connection -ComputerName $Target -Count 1 -Quiet)
foreach ($p in $ports) {
  $c = New-Object System.Net.Sockets.TcpClient
  $r = $c.BeginConnect($Target, $p, $null, $null)
  $ok = $r.AsyncWaitHandle.WaitOne($TimeoutMs) -and $c.Connected
  "{0,6}  {1}" -f $p, ($(if ($ok) { "OPEN" } else { "closed/filtered" }))
  $c.Close()
}
