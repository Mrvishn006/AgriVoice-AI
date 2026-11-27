@echo off
title AgriVoice AI Backend Server
cd /d "%~dp0"
powershell -ExecutionPolicy Bypass -File "%~dp0start_backend.ps1"
pause
