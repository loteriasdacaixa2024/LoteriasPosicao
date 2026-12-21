@echo off
title LotoCheck - Remover servicos NSSM
color 07
cd /d "%~dp0"

net session >nul 2>&1
if %errorLevel% neq 0 (
    echo Solicitando privilegios de Administrador...
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0nssm-lotocheck.ps1" -Acao Remover
echo.
pause
