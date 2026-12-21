@echo off
title LotoCheck - Checar servicos NSSM
color 07
cd /d "%~dp0"

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0nssm-lotocheck.ps1" -Acao Status
echo.
pause
