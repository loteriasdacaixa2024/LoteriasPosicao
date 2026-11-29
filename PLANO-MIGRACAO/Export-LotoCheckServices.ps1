# ---------------------------------------------------------
# Export-LotoCheckServices.ps1
# Gera um script PowerShell que recria as services LotoCheck-*
# ---------------------------------------------------------

# ==== CONFIGURAÇÕES ==================================================
# Caminho completo para o executável nssm.exe (ajuste se necessário)
$nssmPath = "D:\Nssm-2.24_\win64\nssm.exe"

# Padrão de nome das services a serem exportadas
$serviceFilter = "LotoCheck-*"

# Nome do arquivo que será gerado (pode mudar se quiser)
$outputFile = "Backup-LotoCheck-Services.ps1"
# =====================================================================

# ---------------------------------------------------------
# 1) Busca todas as services que casam com o filtro
# ---------------------------------------------------------
$services = Get-Service -Name $serviceFilter -ErrorAction SilentlyContinue

if (-not $services) {
    Write-Host "Nenhuma service com o padrão '$serviceFilter' foi encontrada."
    exit
}

# ---------------------------------------------------------
# 2) Prepara o conteúdo do script de backup
# ---------------------------------------------------------
$scriptLines = @()
$scriptLines += "# ---------------------------------------------------------"
$scriptLines += "# Script gerado automaticamente para recriar services LotoCheck-*"
$scriptLines += "# ---------------------------------------------------------`n"

foreach ($svc in $services) {
    $svcName = $svc.Name

    # Lê as propriedades via nssm.exe
    $exePath   = & $nssmPath get $svcName Application
    $exeArgs   = & $nssmPath get $svcName AppParameters
    $startMode = & $nssmPath get $svcName Start
    $desc      = & $nssmPath get $svcName Description

    # Monta o bloco de instalação
    $scriptLines += "`nWrite-Host 'Instalando service [$svcName]...'"
    $scriptLines += "& `"$nssmPath`" install `"$svcName`" `"$exePath`" $exeArgs"
    $scriptLines += "`n# Define o tipo de início (Automatic, Manual ou Disabled)"
    $scriptLines += "& `"$nssmPath`" set `"$svcName`" Start $startMode"
    $scriptLines += "`n# Atribui uma descrição curta"
    $scriptLines += "& `"$nssmPath`" set `"$svcName`" Description `"$desc`""
    $scriptLines += "`nStart-Service `"$svcName`""
    $scriptLines += "# ---------------------------------------------------------"
}

# ---------------------------------------------------------
# 3) Escreve o arquivo .ps1 de backup
# ---------------------------------------------------------
$scriptContent = $scriptLines -join "`r`n"
Set-Content -Path $outputFile -Value $scriptContent -Encoding UTF8

Write-Host "`nScript de backup gerado: $outputFile"
Write-Host "Copie esse arquivo para o outro PC e execute-o lá para recriar as services."