# Sobe LP e LotoCheck neste PC, sem servico do Windows.
# Servicos ficam Manual e parados. So escuta em localhost.
# powershell -NoProfile -ExecutionPolicy Bypass -File .\iniciar-localhost.ps1

$ErrorActionPreference = "Stop"
$Raiz = "D:\Loterias\LP-LoteriasPosicao"
$Base = Join-Path $Raiz "LoteriasExtras\conferencias"
$PythonLc = Join-Path $Base "venv-modalidades\Scripts\python.exe"
$PythonLp = Join-Path $Raiz "LP_venv\Scripts\python.exe"

$Apps = @(
    @{ Nome = "LP central";          Python = $PythonLp; Dir = Join-Path $Raiz "AnalisePorPosicao-Central"; Args = @("LP.py"); Porta = 8083; Env = $null }
    @{ Nome = "LotoCheck central";   Python = $PythonLc; Dir = Join-Path $Base "AnalisePorPosicao-Central"; Args = @("-u", "app.py"); Porta = 8081; Env = "LOTOCHECK_SKIP_CHILDREN=1" }
    @{ Nome = "LotoCheck Lotofacil"; Python = $PythonLc; Dir = Join-Path $Base "lotofacil";                   Args = @("-u", "app.py"); Porta = 5555; Env = $null }
    @{ Nome = "LotoCheck DiaDeSorte"; Python = $PythonLc; Dir = Join-Path $Base "diadesorte";                 Args = @("-u", "app.py"); Porta = 5556; Env = $null }
    @{ Nome = "LotoCheck Quina";     Python = $PythonLc; Dir = Join-Path $Base "quina";                      Args = @("-u", "app.py"); Porta = 5557; Env = $null }
    @{ Nome = "LotoCheck MegaSena";  Python = $PythonLc; Dir = Join-Path $Base "megasena";                   Args = @("-u", "app.py"); Porta = 5558; Env = $null }
    @{ Nome = "LotoCheck Lotomania"; Python = $PythonLc; Dir = Join-Path $Base "lotomania";                  Args = @("-u", "app.py"); Porta = 5559; Env = $null }
    @{ Nome = "LotoCheck Timemania"; Python = $PythonLc; Dir = Join-Path $Base "timemania";                  Args = @("-u", "app.py"); Porta = 5560; Env = $null }
    @{ Nome = "LotoCheck DuplaSena"; Python = $PythonLc; Dir = Join-Path $Base "duplasena";                  Args = @("-u", "app.py"); Porta = 5561; Env = $null }
    @{ Nome = "LotoCheck MaisMilionaria"; Python = $PythonLc; Dir = Join-Path $Base "maismilionaria";        Args = @("-u", "app.py"); Porta = 5562; Env = $null }
    @{ Nome = "LotoCheck SuperSete"; Python = $PythonLc; Dir = Join-Path $Base "super7";                     Args = @("-u", "app.py"); Porta = 5563; Env = $null }
)

function Get-PortaPid([int]$Porta) {
    $linha = netstat -ano | Select-String -Pattern (":$Porta\s+") | Select-String "LISTENING" | Select-Object -First 1
    if (-not $linha) { return 0 }
    $partes = ($linha.ToString() -split "\s+") | Where-Object { $_ }
    return [int]$partes[-1]
}

foreach ($app in $Apps) {
    if (-not (Test-Path -LiteralPath $app.Python)) {
        Write-Host ("[ERRO] {0}: python nao encontrado" -f $app.Nome)
        continue
    }
    if (-not (Test-Path -LiteralPath $app.Dir)) {
        Write-Host ("[ERRO] {0}: pasta nao encontrada" -f $app.Nome)
        continue
    }
    $pidOcupado = Get-PortaPid $app.Porta
    if ($pidOcupado -gt 0) {
        Write-Host ("[JA NO AR] {0}  http://127.0.0.1:{1}/  pid {2}" -f $app.Nome, $app.Porta, $pidOcupado)
        continue
    }
    if ($app.Env) {
        $nome, $valor = $app.Env.Split("=", 2)
        Set-Item -Path "Env:$nome" -Value $valor
    }
    Start-Process -FilePath $app.Python -ArgumentList $app.Args -WorkingDirectory $app.Dir -WindowStyle Minimized
    if ($app.Env) {
        $nome = $app.Env.Split("=", 2)[0]
        Remove-Item -Path "Env:$nome" -ErrorAction SilentlyContinue
    }
    Write-Host ("[OK] {0}  http://127.0.0.1:{1}/" -f $app.Nome, $app.Porta)
}

Write-Host ""
Write-Host "Local apenas. O publico continua no jsi11hh."
Write-Host "LP:        http://127.0.0.1:8083/"
Write-Host "LotoCheck: http://127.0.0.1:8081/"
