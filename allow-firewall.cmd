@echo off
REM One-time: lets your phone reach AirGrab on this PC.
REM Right-click this file -> "Run as administrator".
setlocal
echo Adding inbound firewall rules for AirGrab (TCP 8443 + 8080)...
netsh advfirewall firewall delete rule name="AirGrab HTTPS" >nul 2>&1
netsh advfirewall firewall delete rule name="AirGrab HTTP" >nul 2>&1
netsh advfirewall firewall add rule name="AirGrab HTTPS" dir=in action=allow protocol=TCP localport=8443 profile=private,domain
netsh advfirewall firewall add rule name="AirGrab HTTP" dir=in action=allow protocol=TCP localport=8080 profile=private,domain
echo.
echo Done. Your phone can now open the AirGrab URL while on the same Wi-Fi.
pause
