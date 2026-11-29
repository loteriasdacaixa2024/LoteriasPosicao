# Para os servicos LotoCheck-*. Nao remove e nao muda o tipo de inicio.
# powershell -NoProfile -ExecutionPolicy Bypass -File .\parar-servicos-lotocheck.ps1

$eu = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $eu.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "Solicitando privilegios de Administrador..."
    Start-Process -FilePath "powershell.exe" -Verb RunAs -ArgumentList @(
        "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $PSCommandPath
    )
    exit
}

& (Join-Path $PSScriptRoot "nssm-lotocheck.ps1") -Acao Parar
Write-Host ""
Read-Host "Enter para fechar"
