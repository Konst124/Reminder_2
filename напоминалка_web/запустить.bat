@echo off
cd /d "%~dp0"
powershell -NoProfile -Command "Start-Sleep -Seconds 2; Start-Process 'http://localhost:8000'"
python -m http.server 8000
