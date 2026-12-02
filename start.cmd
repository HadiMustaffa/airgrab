@echo off
title AirGrab
cd /d "%~dp0"

if not exist cert.pem (
  echo Creating a self-signed certificate for this PC...
  for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do set IP=%%a
  set IP=%IP: =%
  if "%IP%"=="" set IP=127.0.0.1
  openssl req -x509 -newkey rsa:2048 -nodes -keyout key.pem -out cert.pem -days 825 ^
    -subj "/CN=airgrab" -addext "subjectAltName=DNS:airgrab.local,DNS:localhost,IP:127.0.0.1,IP:%IP%"
)

echo.
echo Starting AirGrab. Leave this window open. Ctrl+C to stop.
timeout /t 2 >nul
start "" https://localhost:8443/l
python server.py
pause
