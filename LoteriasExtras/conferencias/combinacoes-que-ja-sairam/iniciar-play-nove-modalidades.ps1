# Abre as 9 modalidades do LotoCheck, grava o intervalo de 2 segundos e dispara o PLAY.
# O ciclo vive na pagina: esta janela do Edge precisa permanecer aberta.
# Uma falha nao interrompe as demais modalidades.

$ErrorActionPreference = "Stop"
$origem = $MyInvocation.MyCommand.Path
if (-not $origem) { $origem = $PSCommandPath }
if (-not $origem) { $origem = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName }
$Pasta = Split-Path -Parent $origem
$PastaLog = Join-Path $Pasta "logs"
$PastaPerfil = Join-Path $Pasta "_edge-play"
$PortaDebug = 9232
$Intervalo = 2
$EsperaEdge = 90
$EsperaPagina = 90
$Edge = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
$ArquivoPid = Join-Path $Pasta "play-edge.pid"

$Modalidades = @(
    @{ Slug = "lotofacil";       Meta = "lotofacil";       Porta = 5555 }
    @{ Slug = "dia-de-sorte";    Meta = "dia-de-sorte";    Porta = 5556 }
    @{ Slug = "quina";           Meta = "quina";           Porta = 5557 }
    @{ Slug = "megasena";        Meta = "megasena";        Porta = 5558 }
    @{ Slug = "lotomania";       Meta = "lotomania";       Porta = 5559 }
    @{ Slug = "timemania";       Meta = "timemania";       Porta = 5560 }
    @{ Slug = "duplasena";       Meta = "duplasena";       Porta = 5561 }
    @{ Slug = "mais-milionaria"; Meta = "mais-milionaria"; Porta = 5562 }
    @{ Slug = "supersete";       Meta = "supersete";       Porta = 5563 }
)

function Write-Log {
    param([string]$Mensagem, [string]$Nivel = "INFO")
    $linha = "{0} [{1}] {2}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Nivel, $Mensagem
    Add-Content -Path $script:ArquivoLog -Value $linha -Encoding UTF8
    Write-Host $linha
}

function Test-Porta {
    param([int]$Porta)
    try {
        $cliente = New-Object System.Net.Sockets.TcpClient
        $ok = $cliente.ConnectAsync("127.0.0.1", $Porta).Wait(4000)
        $cliente.Close()
        return [bool]$ok
    } catch {
        return $false
    }
}

function Get-EdgePlayProcesses {
    $marca = [regex]::Escape($PastaPerfil)
    return @(Get-CimInstance Win32_Process -Filter "Name = 'msedge.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -and $_.CommandLine -match $marca })
}

function Stop-EdgePlay {
    $procs = Get-EdgePlayProcesses
    foreach ($proc in $procs) {
        try { Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue } catch {}
    }
    if (Test-Path $ArquivoPid) {
        Remove-Item -Path $ArquivoPid -Force -ErrorAction SilentlyContinue
    }
    $limite = (Get-Date).AddSeconds(15)
    while ((Get-Date) -lt $limite) {
        if (-not (Test-Porta -Porta $PortaDebug) -and -not (Get-EdgePlayProcesses)) { return }
        Start-Sleep -Milliseconds 400
    }
}

function Get-DebugVersion {
    try {
        return Invoke-RestMethod -Uri "http://127.0.0.1:$PortaDebug/json/version" -TimeoutSec 3
    } catch {
        return $null
    }
}

function Get-EdgePath {
    if (Test-Path $Edge) { return $Edge }
    $alt = "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe"
    if (Test-Path $alt) { return $alt }
    throw "Microsoft Edge nao encontrado."
}

function Wait-Debug {
    param([int]$Porta, [int]$Segundos = 90)
    $limite = (Get-Date).AddSeconds($Segundos)
    while ((Get-Date) -lt $limite) {
        try {
            return Invoke-RestMethod -Uri "http://127.0.0.1:$Porta/json/version" -TimeoutSec 3
        } catch {
            Start-Sleep -Milliseconds 400
        }
    }
    throw "Edge nao abriu a porta de depuracao $Porta."
}

function Connect-Cdp {
    param([string]$WsUrl)
    $ws = [System.Net.WebSockets.ClientWebSocket]::new()
    $tarefa = $ws.ConnectAsync([Uri]$WsUrl, [Threading.CancellationToken]::None)
    [void]$tarefa.GetAwaiter().GetResult()
    return ,$ws
}

function Send-Cdp {
    param($Ws, [int]$Id, [string]$Metodo, $Params)
    $payload = @{ id = $Id; method = $Metodo }
    if ($null -ne $Params) { $payload.params = $Params }
    $json = $payload | ConvertTo-Json -Compress -Depth 20
    $bytes = [Text.Encoding]::UTF8.GetBytes($json)
    $segmento = [ArraySegment[byte]]::new($bytes)
    $envio = $Ws.SendAsync($segmento, [System.Net.WebSockets.WebSocketMessageType]::Text, $true, [Threading.CancellationToken]::None)
    [void]$envio.GetAwaiter().GetResult()

    $buffer = New-Object byte[] 1048576
    $texto = New-Object System.Text.StringBuilder
    while ($true) {
        $segmentoRx = [ArraySegment[byte]]::new($buffer)
        $resultado = $Ws.ReceiveAsync($segmentoRx, [Threading.CancellationToken]::None).GetAwaiter().GetResult()
        [void]$texto.Append([Text.Encoding]::UTF8.GetString($buffer, 0, $resultado.Count))
        if (-not $resultado.EndOfMessage) { continue }
        $obj = $texto.ToString() | ConvertFrom-Json
        $texto.Clear() | Out-Null
        if ($obj.id -eq $Id) {
            if ($obj.error) { throw ("CDP {0}: {1}" -f $Metodo, $obj.error.message) }
            return $obj.result
        }
    }
}

function Invoke-Js {
    param($Ws, [ref]$Id, [string]$Expressao)
    $Id.Value++
    $res = Send-Cdp -Ws $Ws -Id $Id.Value -Metodo "Runtime.evaluate" -Params @{
        expression = $Expressao
        returnByValue = $true
        awaitPromise = $true
    }
    if ($res.exceptionDetails) {
        $desc = $res.exceptionDetails.exception.description
        if (-not $desc) { $desc = $res.exceptionDetails.text }
        throw ("JS: {0}" -f $desc)
    }
    return $res.result.value
}

function Wait-Js {
    param($Ws, [ref]$Id, [string]$Expressao, [int]$Segundos = 90)
    $limite = (Get-Date).AddSeconds($Segundos)
    while ((Get-Date) -lt $limite) {
        $valor = Invoke-Js -Ws $Ws -Id $Id -Expressao $Expressao
        if ($valor) { return $valor }
        Start-Sleep -Milliseconds 400
    }
    throw "Tempo esgotado esperando a pagina."
}

New-Item -ItemType Directory -Force -Path $PastaLog | Out-Null
$script:ArquivoLog = Join-Path $PastaLog ("play-{0}.log" -f (Get-Date -Format "yyyyMMdd-HHmmss"))
$resumo = @()
$edgeProc = $null
$browserWs = $null
$deixarAberto = $false

try {
    if (-not (Test-Path $Edge)) { $Edge = Get-EdgePath }
    Write-Log "Inicio do PLAY das nove modalidades. Intervalo=$Intervalo s."
    Write-Log "As paginas usam http://127.0.0.1, o mesmo endereco da central."
    Write-Log "Edge: $Edge"

    $versao = $null
    $reusando = $false
    if (Test-Porta -Porta $PortaDebug) {
        $versao = Get-DebugVersion
        if ($versao -and $versao.webSocketDebuggerUrl) {
            $reusando = $true
            Write-Log "Porta $PortaDebug ja estava aberta. Reusando o Edge do PLAY."
        } else {
            Write-Log "Porta $PortaDebug ocupada sem controle do PLAY. Fechando o Edge antigo." "AVISO"
            Stop-EdgePlay
        }
    } elseif (Get-EdgePlayProcesses) {
        Write-Log "Havia Edge do PLAY sem a porta $PortaDebug. Fechando para abrir de novo." "AVISO"
        Stop-EdgePlay
    }

    if (-not $reusando) {
        New-Item -ItemType Directory -Force -Path $PastaPerfil | Out-Null
        $edgeProc = Start-Process -FilePath $Edge -ArgumentList @(
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-session-crashed-bubble",
            "--remote-debugging-port=$PortaDebug",
            "--user-data-dir=$PastaPerfil",
            "about:blank"
        ) -PassThru
        try {
            $versao = Wait-Debug -Porta $PortaDebug -Segundos $EsperaEdge
        } catch {
            Stop-EdgePlay
            throw
        }
        Set-Content -Path $ArquivoPid -Value $edgeProc.Id -Encoding ASCII
        Write-Log "Edge aberto para manter as paginas. PID $($edgeProc.Id)."
    }

    $browserWs = Connect-Cdp -WsUrl $versao.webSocketDebuggerUrl
    $idBrowser = 0
    $deixarAberto = $true
    if ($reusando) {
        Write-Log "Edge reaproveitado para manter as paginas."
    }

    foreach ($mod in $Modalidades) {
        $url = "http://127.0.0.1:$($mod.Porta)/"
        $pageWs = $null
        try {
            Write-Log ("{0}: abrindo {1}" -f $mod.Slug, $url)
            if (-not (Test-Porta -Porta $mod.Porta)) {
                throw "Porta $($mod.Porta) fechada."
            }

            $idBrowser++
            $alvo = Send-Cdp -Ws $browserWs -Id $idBrowser -Metodo "Target.createTarget" -Params @{ url = $url }
            Start-Sleep -Milliseconds 2000
            $paginas = Invoke-RestMethod -Uri "http://127.0.0.1:$PortaDebug/json/list" -TimeoutSec 5
            $pagina = $paginas | Where-Object { $_.id -eq $alvo.targetId } | Select-Object -First 1
            if (-not $pagina) { throw "A aba da modalidade nao apareceu." }

            $pageWs = Connect-Cdp -WsUrl $pagina.webSocketDebuggerUrl
            $idPagina = 0
            $idRef = [ref]$idPagina
            [void](Send-Cdp -Ws $pageWs -Id 1 -Metodo "Runtime.enable" -Params @{})
            $idPagina = 1

            $pronto = Wait-Js -Ws $pageWs -Id $idRef -Segundos $EsperaPagina -Expressao @"
(() => {
  const meta = document.querySelector('meta[name="lotocheck-modalidade"]');
  const intervalo = document.getElementById('autoInterval');
  const play = document.getElementById('btnPlay');
  const pronto = !!(meta && intervalo && play && window.LotoCheckToolbar && typeof window.LotoCheckToolbar.play === 'function');
  return pronto ? { meta: meta.getAttribute('content'), intervalo: intervalo.value, playing: document.body.classList.contains('auto-playing') } : null;
})()
"@
            if ([string]$pronto.meta -ne $mod.Meta) {
                throw ("Meta da pagina e '{0}', esperado '{1}'." -f $pronto.meta, $mod.Meta)
            }

            if ($pronto.playing) {
                Write-Log ("{0}: ja estava em PLAY. Intervalo atual={1}." -f $mod.Slug, $pronto.intervalo) "AVISO"
                $resumo += [pscustomobject]@{ Modalidade = $mod.Slug; Status = "JA_ATIVO"; Intervalo = $pronto.intervalo; Detalhe = "PLAY ja estava em execucao" }
                continue
            }

            $cfg = Invoke-Js -Ws $pageWs -Id $idRef -Expressao @"
(() => {
  const el = document.getElementById('autoInterval');
  if (!el) return { ok: false, motivo: 'campo de intervalo ausente' };
  if (el.disabled) return { ok: false, motivo: 'intervalo bloqueado', valor: el.value };
  el.value = '$Intervalo';
  el.dispatchEvent(new Event('change', { bubbles: true }));
  const target = document.getElementById('autoTarget');
  return { ok: String(el.value) === '$Intervalo', valor: el.value, meta: target ? target.value : '' };
})()
"@
            if (-not $cfg.ok) {
                throw ("Nao gravou o intervalo de {0}s. Valor atual={1}. {2}" -f $Intervalo, $cfg.valor, $cfg.motivo)
            }

            $inicio = Invoke-Js -Ws $pageWs -Id $idRef -Expressao @"
(() => {
  window.LotoCheckToolbar.play();
  const intervalo = document.getElementById('autoInterval');
  return {
    playing: document.body.classList.contains('auto-playing'),
    intervalo: intervalo ? intervalo.value : '',
    playDesabilitado: !!(document.getElementById('btnPlay') && document.getElementById('btnPlay').disabled)
  };
})()
"@
            Start-Sleep -Seconds 3
            $depois = Invoke-Js -Ws $pageWs -Id $idRef -Expressao @"
(() => {
  const feitos = document.getElementById('kpiDone');
  return {
    playing: document.body.classList.contains('auto-playing'),
    intervalo: (document.getElementById('autoInterval') || {}).value || '',
    processados: feitos ? feitos.textContent : ''
  };
})()
"@
            if (-not $depois.playing) {
                throw "PLAY nao permaneceu em execucao."
            }
            if ([string]$depois.intervalo -ne [string]$Intervalo) {
                throw ("Intervalo ficou {0}, esperado {1}." -f $depois.intervalo, $Intervalo)
            }

            Write-Log ("{0}: PLAY iniciado. Intervalo={1}s. Processados={2}. Segue ate STOP ou fechamento da pagina." -f $mod.Slug, $depois.intervalo, $depois.processados)
            $resumo += [pscustomobject]@{ Modalidade = $mod.Slug; Status = "OK"; Intervalo = $depois.intervalo; Detalhe = ("Processados {0}" -f $depois.processados) }
        } catch {
            Write-Log ("{0}: FALHA {1}" -f $mod.Slug, $_.Exception.Message) "ERRO"
            $resumo += [pscustomobject]@{ Modalidade = $mod.Slug; Status = "FALHA"; Intervalo = ""; Detalhe = $_.Exception.Message }
        } finally {
            if ($pageWs) { try { $pageWs.Dispose() } catch {} }
        }
    }
} catch {
    Write-Log $_.Exception.Message "ERRO"
    $resumo += [pscustomobject]@{ Modalidade = "geral"; Status = "FALHA"; Intervalo = ""; Detalhe = $_.Exception.Message }
    $deixarAberto = $false
} finally {
    if ($browserWs) { try { $browserWs.Dispose() } catch {} }
    if (-not $deixarAberto) {
        Stop-EdgePlay
        if ($edgeProc -and -not $edgeProc.HasExited) {
            try { Stop-Process -Id $edgeProc.Id -Force -ErrorAction SilentlyContinue } catch {}
        }
    }
}

Write-Log "Resumo:"
$resumo | ForEach-Object { Write-Log ("  {0}: {1} intervalo={2} {3}" -f $_.Modalidade, $_.Status, $_.Intervalo, $_.Detalhe) }
$falhas = @($resumo | Where-Object { $_.Status -eq "FALHA" }).Count
$oks = @($resumo | Where-Object { $_.Status -eq "OK" -or $_.Status -eq "JA_ATIVO" }).Count
Write-Log ("Fim. Iniciadas={0}. Falhas={1}. Mantenha o Edge aberto. Log: {2}" -f $oks, $falhas, $script:ArquivoLog)
if ($falhas -gt 0) { exit 1 } else { exit 0 }
