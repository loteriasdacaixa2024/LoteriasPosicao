# Sobe os servicos LotoCheck-* ja instalados. Nao muda o tipo de inicio.
# Producao: powershell -NoProfile -ExecutionPolicy Bypass -File .\iniciar-servicos-lotocheck.ps1

$eu = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $eu.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "Solicitando privilegios de Administrador..."
    Start-Process -FilePath "powershell.exe" -Verb RunAs -ArgumentList @(
        "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $PSCommandPath
    )
    exit
}

& (Join-Path $PSScriptRoot "nssm-lotocheck.ps1") -Acao Iniciar
Write-Host ""
Read-Host "Enter para fechar"
