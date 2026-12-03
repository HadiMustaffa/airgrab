@echo off
REM Internet mode: relay on this laptop + Cloudflare quick tunnel.
REM The phone can be on any network (mobile data, guest Wi-Fi), no same-Wi-Fi needed.
title AirGrab - internet mode
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start-tunnel.ps1"
pause
