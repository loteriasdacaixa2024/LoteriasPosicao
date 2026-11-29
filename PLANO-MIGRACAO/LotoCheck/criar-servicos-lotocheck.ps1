# Cria os servicos LotoCheck-* (Automatic) e inicia.
# Rodar no PC de producao, como Administrador:
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\criar-servicos-lotocheck.ps1
# Neste PC (DESKTOP-V9OCCLC) nao use este script. Use iniciar-localhost.ps1

$eu = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $eu.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "Solicitando privilegios de Administrador..."
    Start-Process -FilePath "powershell.exe" -Verb RunAs -ArgumentList @(
        "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $PSCommandPath
    )
    exit
}

& (Join-Path $PSScriptRoot "nssm-lotocheck.ps1") -Acao Criar
Write-Host ""
Read-Host "Enter para fechar"
