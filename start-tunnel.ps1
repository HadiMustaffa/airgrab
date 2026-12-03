# AirGrab internet mode: serve the relay from this laptop and publish it with a
# Cloudflare quick tunnel, so the phone works from any network (no same Wi-Fi,
# no NAT, no port forwarding, and a real certificate so no browser warning).
$ErrorActionPreference = 'Continue'
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $dir

$cf = "C:\Program Files (x86)\cloudflared\cloudflared.exe"
if (-not (Test-Path $cf)) {
  $alt = Get-Command cloudflared -ErrorAction SilentlyContinue
  if ($alt) { $cf = $alt.Source } else { Write-Host "cloudflared not found. Install: winget install Cloudflare.cloudflared"; exit 1 }
}

# certificate (self-signed, only used between cloudflared and the local server)
if (-not (Test-Path "cert.pem")) {
  $ip = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.InterfaceAlias -like '*Wi-Fi*' } | Select-Object -First 1).IPAddress
  if (-not $ip) { $ip = "127.0.0.1" }
  Write-Host "Creating certificate for $ip ..."
  & openssl req -x509 -newkey rsa:2048 -nodes -keyout key.pem -out cert.pem -days 825 `
      -subj "/CN=airgrab" -addext "subjectAltName=DNS:airgrab.local,DNS:localhost,IP:127.0.0.1,IP:$ip"
}

# relay
$relay = Start-Process python -ArgumentList "server.py" -PassThru -WindowStyle Minimized
Start-Sleep -Seconds 2

# tunnel
$log = Join-Path $env:TEMP "airgrab-tunnel.log"
if (Test-Path $log) { Remove-Item $log -Force }
$tun = Start-Process $cf -ArgumentList 'tunnel','--url','https://localhost:8443','--no-tls-verify' `
        -RedirectStandardError $log -RedirectStandardOutput "$log.out" -PassThru -WindowStyle Minimized

$url = $null
for ($i = 0; $i -lt 40 -and -not $url; $i++) {
  Start-Sleep -Seconds 1
  foreach ($f in @($log, "$log.out")) {
    if (Test-Path $f) {
      $m = Select-String -Path $f -Pattern 'https://[a-z0-9-]+\.trycloudflare\.com' -AllMatches -ErrorAction SilentlyContinue
      if ($m) { $url = $m.Matches[0].Value; break }
    }
  }
}

if (-not $url) {
  Write-Host "Tunnel did not come up. Check $log"
  exit 1
}

Write-Host ""
Write-Host "  LAPTOP : $url/l"
Write-Host "  PHONE  : scan the QR on that page (or $url/p)"
Write-Host "  Works from any network. Ctrl+C / close this window to stop."
Write-Host ""
Start-Process "$url/l"

Write-Host "Keep this window open. Press Enter to stop the tunnel and the relay."
Read-Host | Out-Null
try { Stop-Process -Id $tun.Id -Force -ErrorAction SilentlyContinue } catch {}
try { Stop-Process -Id $relay.Id -Force -ErrorAction SilentlyContinue } catch {}
