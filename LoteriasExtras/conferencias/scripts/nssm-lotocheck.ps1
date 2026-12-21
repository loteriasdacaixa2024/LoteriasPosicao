# NSSM — cria / inicia / para / remove os servicos LotoCheck-* (conferencias).
# Cada modalidade tem o seu proprio servico. A Central (8081) nao sobe as filhas.
# Executar como Administrador (os .bat desta pasta ja pedem elevacao).

param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("Criar", "Iniciar", "Parar", "Remover", "Status")]
    [string]$Acao
)

$ErrorActionPreference = "Stop"
$Nssm = "D:\Nssm-2.24_\win64\nssm.exe"
$Base = "D:\Loterias\LP-LoteriasPosicao\LoteriasExtras\conferencias"
$Python = Join-Path $Base "venv-modalidades\Scripts\python.exe"

$Servicos = @(
    @{
        Name         = "LotoCheck-Lotofacil"
        DisplayName  = "LotoCheck-Lotofacil"
        Pasta        = "lotofacil"
        Porta        = 5555
        Description  = "LotoCheck Lotofacil — http://localhost:5555/"
        Environment  = $null
        OldNames     = @()
    }
    @{
        Name         = "LotoCheck-DiaDeSorte"
        DisplayName  = "LotoCheck-DiaDeSorte"
        Pasta        = "diadesorte"
        Porta        = 5556
        Description  = "LotoCheck Dia de Sorte — http://localhost:5556/"
        Environment  = $null
        OldNames     = @()
    }
    @{
        Name         = "LotoCheck-Quina"
        DisplayName  = "LotoCheck-Quina"
        Pasta        = "quina"
        Porta        = 5557
        Description  = "LotoCheck Quina — http://localhost:5557/"
        Environment  = $null
        OldNames     = @()
    }
    @{
        Name         = "LotoCheck-MegaSena"
        DisplayName  = "LotoCheck-MegaSena"
        Pasta        = "megasena"
        Porta        = 5558
        Description  = "LotoCheck Mega-Sena — http://localhost:5558/"
        Environment  = $null
        OldNames     = @()
    }
    @{
        Name         = "LotoCheck-Lotomania"
        DisplayName  = "LotoCheck-Lotomania"
        Pasta        = "lotomania"
        Porta        = 5559
        Description  = "LotoCheck Lotomania — http://localhost:5559/"
        Environment  = $null
        OldNames     = @()
    }
    @{
        Name         = "LotoCheck-Timemania"
        DisplayName  = "LotoCheck-Timemania"
        Pasta        = "timemania"
        Porta        = 5560
        Description  = "LotoCheck Timemania — http://localhost:5560/"
        Environment  = $null
        OldNames     = @()
    }
    @{
        Name         = "LotoCheck-DuplaSena"
        DisplayName  = "LotoCheck-DuplaSena"
        Pasta        = "duplasena"
        Porta        = 5561
        Description  = "LotoCheck Dupla Sena — http://localhost:5561/"
        Environment  = $null
        OldNames     = @()
    }
    @{
        Name         = "LotoCheck-MaisMilionaria"
        DisplayName  = "LotoCheck-MaisMilionaria"
        Pasta        = "maismilionaria"
        Porta        = 5562
        Description  = "LotoCheck Mais Milionaria — http://localhost:5562/"
        Environment  = $null
        OldNames     = @()
    }
    @{
        Name         = "LotoCheck-SuperSete"
        DisplayName  = "LotoCheck-SuperSete"
        Pasta        = "super7"
        Porta        = 5563
        Description  = "LotoCheck Super Sete — http://localhost:5563/"
        Environment  = $null
        OldNames     = @()
    }
    @{
        Name         = "LotoCheck-Central"
        DisplayName  = "LotoCheck-Central"
        Pasta        = "AnalisePorPosicao-Central"
        Porta        = 8081
        Description  = "LotoCheck Central (dashboard 8081; modalidades em LotoCheck-*)"
        Environment  = "LOTOCHECK_SKIP_CHILDREN=1"
        OldNames     = @("Loterias_Extras_Conf", "LotoExtrasConferencias")
    }
)

$Total = $Servicos.Count

function Complete-Servico($s) {
    $dir = Join-Path $Base $s.Pasta
    $s.Python = $Python
    $s.AppDirectory = $dir
    $s.Arguments = "-u app.py"
    $s.Stdout = Join-Path $dir "logs\stdout.log"
    $s.Stderr = Join-Path $dir "logs\stderr.log"
    $s.Url = "http://localhost:$($s.Porta)/"
    $s.Portas = @($s.Porta)
    return $s
}

$Servicos = @($Servicos | ForEach-Object { Complete-Servico $_ })

function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $p = New-Object Security.Principal.WindowsPrincipal($id)
    return $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Invoke-Nssm {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$NssmArgs)
    & $Nssm @NssmArgs
    return $LASTEXITCODE
}

function Test-ServicoExiste([string]$Nome) {
    return [bool](Get-Service -Name $Nome -ErrorAction SilentlyContinue)
}

function Get-NomesRelacionados($s) {
    $nomes = @($s.Name)
    if ($s.OldNames) { $nomes += $s.OldNames }
    return $nomes
}

function Remove-ServicoSeExiste([string]$Nome) {
    if (-not (Test-ServicoExiste $Nome)) { return }
    Write-Host ("  Removendo servico antigo: {0}" -f $Nome)
    [void](Invoke-Nssm stop $Nome)
    Start-Sleep -Milliseconds 400
    [void](Invoke-Nssm remove $Nome confirm)
}

function Get-PortaEmUso([int]$Porta) {
    $linha = netstat -ano | Select-String -Pattern (":$Porta\s+") | Select-String "LISTENING"
    return [bool]$linha
}

function Get-HttpCode([string]$Url) {
    try {
        $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 4 -MaximumRedirection 2
        return [int]$resp.StatusCode
    } catch {
        $r = $_.Exception.Response
        if ($r -and $r.StatusCode) { return [int]$r.StatusCode }
        return 0
    }
}

function Get-CorSemaforo([string]$Estado, [int]$Http) {
    if ($Estado -eq "Running") { return "Green" }
    if ($Estado -like "*Pending*") { return "Yellow" }
    return "Red"
}

function Show-Status {
    Write-Host ""
    Write-Host "------------------------------------------------------------"
    Write-Host " Status LotoCheck (servico / porta / HTTP / URL)"
    Write-Host -NoNewline " "
    Write-Host -NoNewline "amarelo" -ForegroundColor Yellow
    Write-Host -NoNewline " = checar    "
    Write-Host -NoNewline "verde" -ForegroundColor Green
    Write-Host -NoNewline " = rodando    "
    Write-Host -NoNewline "vermelho" -ForegroundColor Red
    Write-Host " = parar"
    Write-Host "------------------------------------------------------------"
    foreach ($s in $Servicos) {
        $svc = Get-Service -Name $s.Name -ErrorAction SilentlyContinue
        $estado = if ($svc) { $svc.Status.ToString() } else { "NAO INSTALADO" }
        $http = Get-HttpCode $s.Url
        $httpTxt = if ($http -gt 0) { "$http" } else { "offline" }
        $cor = Get-CorSemaforo $estado $http
        Write-Host ("  {0}" -f $s.DisplayName) -ForegroundColor $cor
        Write-Host ("      {0,-14} porta {1}   HTTP {2}   {3}" -f $estado, $s.Porta, $httpTxt, $s.Url) -ForegroundColor $cor
    }
    Write-Host ""
}

if ($Acao -ne "Status" -and -not (Test-Admin)) {
    Write-Host "[ERRO] Execute como Administrador (use o .bat desta pasta)."
    exit 1
}

if (-not (Test-Path -LiteralPath $Nssm)) {
    Write-Host "[ERRO] NSSM nao encontrado: $Nssm"
    exit 1
}

switch ($Acao) {
    "Status" {
        Show-Status
        exit 0
    }

    "Parar" {
        Write-Host "[PARAR] Encerrando os $Total servicos LotoCheck-..." -ForegroundColor Red
        foreach ($s in $Servicos) {
            $achou = $false
            foreach ($n in (Get-NomesRelacionados $s)) {
                if (-not (Test-ServicoExiste $n)) { continue }
                $achou = $true
                Write-Host ("  - {0}" -f $s.DisplayName) -ForegroundColor Red
                [void](Invoke-Nssm stop $n)
            }
            if (-not $achou) {
                Write-Host ("  - {0}: nao instalado" -f $s.DisplayName) -ForegroundColor Red
            }
        }
        Start-Sleep -Seconds 2
        Show-Status
        exit 0
    }

    "Iniciar" {
        Write-Host "[INICIAR] Subindo os $Total servicos LotoCheck-..." -ForegroundColor Green
        foreach ($s in $Servicos) {
            if (-not (Test-ServicoExiste $s.Name)) {
                Write-Host ("  - {0}: NAO INSTALADO (rode criar-servicos-lotocheck.bat)" -f $s.DisplayName) -ForegroundColor Red
                continue
            }
            $ocupadas = @($s.Portas | Where-Object { Get-PortaEmUso $_ })
            if ($ocupadas.Count -gt 0) {
                Write-Host ("  - {0}: porta(s) {1} ja em uso — tentando iniciar mesmo assim" -f $s.DisplayName, ($ocupadas -join ", ")) -ForegroundColor Yellow
            }
            Write-Host ("  - {0}  {1}" -f $s.DisplayName, $s.Url) -ForegroundColor Green
            $code = Invoke-Nssm start $s.Name
            if ($code -ne 0) {
                Write-Host ("      [AVISO] nssm start saiu com codigo {0}" -f $code)
            }
        }
        Start-Sleep -Seconds 2
        Show-Status
        exit 0
    }

    "Remover" {
        Write-Host "Isto REMOVE os $Total servicos LotoCheck-* (nao apaga os projetos)." -ForegroundColor Red
        foreach ($s in $Servicos) {
            Write-Host ("  {0}  (porta {1})" -f $s.DisplayName, $s.Porta) -ForegroundColor Red
        }
        $ok = Read-Host "Digite SIM para confirmar"
        if ($ok -ne "SIM") {
            Write-Host "Cancelado."
            exit 0
        }
        foreach ($s in $Servicos) {
            foreach ($n in (Get-NomesRelacionados $s)) {
                if (-not (Test-ServicoExiste $n)) { continue }
                Write-Host ("  - removendo {0} ({1})" -f $s.DisplayName, $n) -ForegroundColor Red
                [void](Invoke-Nssm stop $n)
                Start-Sleep -Milliseconds 400
                [void](Invoke-Nssm remove $n confirm)
            }
        }
        Show-Status
        exit 0
    }

    "Criar" {
        Write-Host "============================================================"
        Write-Host " Criar / atualizar os $Total servicos LotoCheck-*" -ForegroundColor Green
        Write-Host "============================================================"
        Write-Host ""
        Write-Host "Nao deixe o start_dashboard_*.bat aberto nas mesmas portas."
        Write-Host "O servico antigo Loterias_Extras_Conf / LotoExtrasConferencias"
        Write-Host "sera removido (ele subia todas as modalidades de uma vez)."
        Write-Host ""

        $falhas = 0
        $i = 0
        foreach ($s in $Servicos) {
            $i++
            Write-Host ("[{0}/{1}] {2}" -f $i, $Total, $s.DisplayName) -ForegroundColor Green
            Write-Host ("         {0}" -f $s.Url) -ForegroundColor Green

            if (-not (Test-Path -LiteralPath $s.Python)) {
                Write-Host ("  [ERRO] python.exe nao encontrado: {0}" -f $s.Python) -ForegroundColor Red
                $falhas++
                Write-Host ""
                continue
            }
            if (-not (Test-Path -LiteralPath $s.AppDirectory)) {
                Write-Host ("  [ERRO] pasta nao encontrada: {0}" -f $s.AppDirectory) -ForegroundColor Red
                $falhas++
                Write-Host ""
                continue
            }

            $logDir = Split-Path -Parent $s.Stdout
            New-Item -ItemType Directory -Force -Path $logDir | Out-Null

            foreach ($old in $s.OldNames) {
                if ($old -and ($old -ne $s.Name)) {
                    Remove-ServicoSeExiste $old
                }
            }

            $existe = Test-ServicoExiste $s.Name
            if ($existe) {
                Write-Host "  Servico ja existe — atualizando nome e configuracao..." -ForegroundColor Yellow
                [void](Invoke-Nssm stop $s.Name)
            }
            else {
                $code = Invoke-Nssm install $s.Name $s.Python $s.Arguments
                if ($code -ne 0) {
                    Write-Host ("  [ERRO] nssm install falhou (codigo {0})" -f $code) -ForegroundColor Red
                    $falhas++
                    Write-Host ""
                    continue
                }
            }

            [void](Invoke-Nssm set $s.Name Application $s.Python)
            [void](Invoke-Nssm set $s.Name AppDirectory $s.AppDirectory)
            [void](Invoke-Nssm set $s.Name AppParameters $s.Arguments)
            [void](Invoke-Nssm set $s.Name DisplayName $s.DisplayName)
            [void](Invoke-Nssm set $s.Name Description $s.Description)
            [void](Invoke-Nssm set $s.Name Start SERVICE_AUTO_START)
            [void](Invoke-Nssm set $s.Name AppStdout $s.Stdout)
            [void](Invoke-Nssm set $s.Name AppStderr $s.Stderr)
            [void](Invoke-Nssm set $s.Name AppRotateFiles 1)
            [void](Invoke-Nssm set $s.Name AppRotateBytes 1048576)
            [void](Invoke-Nssm set $s.Name AppExit Default Restart)
            if ($s.Environment) {
                [void](Invoke-Nssm set $s.Name AppEnvironmentExtra $s.Environment)
            }
            Write-Host "  [OK] configurado" -ForegroundColor Green
            Write-Host ""
        }

        Write-Host "------------------------------------------------------------"
        Write-Host " Iniciando servicos..." -ForegroundColor Green
        Write-Host "------------------------------------------------------------"
        Write-Host "Se alguma porta ja estiver aberta (abas do Windows Terminal),"
        Write-Host "pare esses processos antes — o NSSM nao consegue usar a mesma porta."
        Write-Host ""

        foreach ($s in $Servicos) {
            if (-not (Test-ServicoExiste $s.Name)) { continue }
            $ocupadas = @($s.Portas | Where-Object { Get-PortaEmUso $_ })
            if ($ocupadas.Count -gt 0) {
                Write-Host ("  [AVISO] {0}: porta(s) {1} em uso" -f $s.DisplayName, ($ocupadas -join ", ")) -ForegroundColor Yellow
            }
            $code = Invoke-Nssm start $s.Name
            if ($code -ne 0) {
                Write-Host ("  [AVISO] {0}: nssm start codigo {1}" -f $s.DisplayName, $code) -ForegroundColor Yellow
            }
            else {
                Write-Host ("  [OK] {0}  {1}" -f $s.DisplayName, $s.Url) -ForegroundColor Green
            }
        }

        Show-Status
        if ($falhas -gt 0) {
            Write-Host ("[CONCLUIDO COM AVISOS] {0} servico(s) nao puderam ser criados." -f $falhas) -ForegroundColor Yellow
            exit 1
        }
        Write-Host "[CONCLUIDO] Os $Total servicos LotoCheck-* foram criados (Automatic)." -ForegroundColor Green
        exit 0
    }
}
