# Encerra o LP e o LotoCheck abertos por iniciar-localhost.ps1.
# Nao mexe em servico do Windows. So processa python desta pasta.

$ErrorActionPreference = "Stop"
$Raiz = "D:\Loterias\LP-LoteriasPosicao"
$Portas = @(8083, 8081, 5555, 5556, 5557, 5558, 5559, 5560, 5561, 5562, 5563)

function Get-PortaPid([int]$Porta) {
    $linha = netstat -ano | Select-String -Pattern (":$Porta\s+") | Select-String "LISTENING" | Select-Object -First 1
    if (-not $linha) { return 0 }
    $partes = ($linha.ToString() -split "\s+") | Where-Object { $_ }
    return [int]$partes[-1]
}

$vistos = @{}
foreach ($porta in $Portas) {
    $procId = Get-PortaPid $porta
    if ($procId -le 0) {
        Write-Host ("[LIVRE] porta {0}" -f $porta)
        continue
    }
    if ($vistos.ContainsKey($procId)) { continue }
    $vistos[$procId] = $true
    $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$procId"
    $exe = ""
    if ($proc) { $exe = [string]$proc.ExecutablePath }
    if ($exe -and ($exe.StartsWith($Raiz, [System.StringComparison]::OrdinalIgnoreCase))) {
        Stop-Process -Id $procId -Force
        Write-Host ("[PARADO] porta {0}  pid {1}" -f $porta, $procId)
    }
    else {
        Write-Host ("[MANTIDO] porta {0}  pid {1}  nao e processo desta pasta" -f $porta, $procId)
    }
}
