# Um navegador, 9 abas: só abre a Geração por padrão de cada modalidade e encerra.
# Não espera você gerar/enviar — depois você decide em cada aba.
# A central já precisa estar no ar (iniciar_lp / CriarApostas.bat).
# Não rode os CA-*.exe em sequência. Use este script/EXE.
$ErrorActionPreference = 'Stop'

if ([Threading.Thread]::CurrentThread.GetApartmentState() -ne 'STA') {
    $hostPath = (Get-Process -Id $PID).Path
    $filho = Start-Process -FilePath $hostPath -ArgumentList @(
        '-NoProfile', '-ExecutionPolicy', 'Bypass', '-STA', '-File', $PSCommandPath
    ) -Wait -PassThru
    exit $filho.ExitCode
}

$Porta = 9333
$Central = 'http://localhost:8083/'
$Modalidades = @(
    @{ Nome = 'Lotofácil';    Url = 'http://localhost:5152/desdobramento/?aba=geracao' },
    @{ Nome = 'Dia de Sorte'; Url = 'http://localhost:5153/desdobramento/?aba=geracao' },
    @{ Nome = 'Lotomania';    Url = 'http://localhost:5154/desdobramento/?aba=geracao' },
    @{ Nome = 'Quina';        Url = 'http://localhost:5155/desdobramento/?aba=geracao' },
    @{ Nome = 'Mega-Sena';    Url = 'http://localhost:5156/desdobramento/?aba=geracao' },
    @{ Nome = '+Milionária';  Url = 'http://localhost:5157/desdobramento/?aba=geracao' },
    @{ Nome = 'Dupla Sena';   Url = 'http://localhost:5158/desdobramento/?aba=geracao' },
    @{ Nome = 'Timemania';    Url = 'http://localhost:5159/desdobramento/?aba=geracao' },
    @{ Nome = 'Super Sete';   Url = 'http://localhost:5160/desdobramento/?aba=geracao' }
)
$Perfil = Join-Path $env:LOCALAPPDATA 'CriarApostas\edge'
$script:CdpId = 0
$script:Ws = $null
$script:Cts = $null

function Get-Navegador {
    $candidatos = @(
        "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe",
        "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
        "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
        "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe"
    )
    foreach ($caminho in $candidatos) {
        if ($caminho -and (Test-Path -LiteralPath $caminho)) { return $caminho }
    }
    throw 'Não encontrei o Microsoft Edge nem o Google Chrome neste computador.'
}

function Test-PortaAberta {
    param([int]$Numero)
    $cliente = New-Object System.Net.Sockets.TcpClient
    try {
        $espera = $cliente.BeginConnect('127.0.0.1', $Numero, $null, $null)
        $abriu = $espera.AsyncWaitHandle.WaitOne(400)
        return $abriu -and $cliente.Connected
    } catch {
        return $false
    } finally {
        $cliente.Close()
    }
}

function Wait-Depuracao {
    param([int]$Segundos)
    $limite = (Get-Date).AddSeconds($Segundos)
    while ((Get-Date) -lt $limite) {
        try {
            Invoke-RestMethod -Uri "http://127.0.0.1:$Porta/json/version" -TimeoutSec 2 | Out-Null
            return
        } catch {
            Start-Sleep -Milliseconds 400
        }
    }
    throw 'O navegador não abriu a porta de automação. Feche uma janela antiga do Criar Apostas e rode de novo.'
}

function Open-Navegador {
    if (Test-PortaAberta -Numero $Porta) {
        try {
            Invoke-RestMethod -Uri "http://127.0.0.1:$Porta/json/version" -TimeoutSec 2 | Out-Null
            Write-Host 'Reutilizando o navegador que este script já deixou aberto.'
            return
        } catch {
            throw "A porta $Porta já está em uso por outro programa. Feche esse programa e rode de novo."
        }
    }
    New-Item -ItemType Directory -Force -Path $Perfil | Out-Null
    $exe = Get-Navegador
    Write-Host "Abrindo $exe"
    Start-Process -FilePath $exe -ArgumentList @(
        "--remote-debugging-port=$Porta",
        '--remote-debugging-address=127.0.0.1',
        "--user-data-dir=`"$Perfil`"",
        '--remote-allow-origins=*',
        '--no-first-run',
        '--no-default-browser-check',
        '--disable-session-crashed-bubble',
        '--start-maximized',
        'about:blank'
    ) | Out-Null
    Wait-Depuracao -Segundos 25
}

function New-AbaEmBranco {
    # NÃO passar URL com # no /json/new — o hash vira fragmento da requisição CDP.
    foreach ($metodo in @('Put', 'Get')) {
        try {
            $criada = Invoke-RestMethod -Method $metodo -Uri "http://127.0.0.1:$Porta/json/new?about:blank" -TimeoutSec 10
            if ($criada -and $criada.webSocketDebuggerUrl) { return $criada }
        } catch {}
    }
    foreach ($metodo in @('Put', 'Get')) {
        try {
            $criada = Invoke-RestMethod -Method $metodo -Uri "http://127.0.0.1:$Porta/json/new" -TimeoutSec 10
            if ($criada -and $criada.webSocketDebuggerUrl) { return $criada }
        } catch {}
    }
    $lista = Invoke-RestMethod -Uri "http://127.0.0.1:$Porta/json/list" -TimeoutSec 5
    $pagina = @($lista | Where-Object { $_.type -eq 'page' -and $_.webSocketDebuggerUrl }) | Select-Object -First 1
    if ($pagina) { return $pagina }
    throw 'Não foi possível abrir uma aba no navegador.'
}

function Disconnect-Aba {
    if ($script:Ws) { try { $script:Ws.Dispose() } catch {}; $script:Ws = $null }
    if ($script:Cts) { try { $script:Cts.Dispose() } catch {}; $script:Cts = $null }
}

function Connect-Aba {
    param($Aba)
    Disconnect-Aba
    $endereco = [string]$Aba.webSocketDebuggerUrl
    if (-not $endereco) { throw 'A aba não informou o canal de automação.' }
    $script:Ws = [System.Net.WebSockets.ClientWebSocket]::new()
    $script:Cts = [System.Threading.CancellationTokenSource]::new()
    $script:Ws.ConnectAsync([Uri]$endereco, $script:Cts.Token).GetAwaiter().GetResult()
}

function Receive-Cdp {
    $ms = New-Object System.IO.MemoryStream
    $buf = New-Object byte[] 65536
    do {
        $segmento = [ArraySegment[byte]]::new($buf)
        $tarefa = $script:Ws.ReceiveAsync($segmento, $script:Cts.Token)
        if (-not $tarefa.Wait(60000)) { throw 'O navegador demorou para responder.' }
        $recebido = $tarefa.Result
        if ($recebido.MessageType -eq [System.Net.WebSockets.WebSocketMessageType]::Close) {
            throw 'O navegador fechou a automação.'
        }
        $ms.Write($buf, 0, $recebido.Count)
    } while (-not $recebido.EndOfMessage)
    return [Text.Encoding]::UTF8.GetString($ms.ToArray())
}

function Invoke-Cdp {
    param([string]$Method, $Params, [int]$TimeoutMs = 20000)
    $script:CdpId++
    $id = $script:CdpId
    $payload = @{ id = $id; method = $Method }
    if ($null -ne $Params) { $payload.params = $Params }
    $json = $payload | ConvertTo-Json -Compress -Depth 12
    $bytes = [Text.Encoding]::UTF8.GetBytes($json)
    $segmento = [ArraySegment[byte]]::new($bytes)
    $script:Ws.SendAsync(
        $segmento,
        [System.Net.WebSockets.WebSocketMessageType]::Text,
        $true,
        $script:Cts.Token
    ).GetAwaiter().GetResult()
    $limite = [DateTime]::UtcNow.AddMilliseconds($TimeoutMs)
    while ([DateTime]::UtcNow -lt $limite) {
        $texto = Receive-Cdp
        if (-not $texto) { continue }
        $msg = $texto | ConvertFrom-Json
        if ($msg.id -ne $id) { continue }
        if ($msg.error) { throw "$Method falhou: $($msg.error.message)" }
        return $msg
    }
    throw "Sem resposta de $Method."
}

function Invoke-Js {
    param([string]$Expr)
    $resposta = Invoke-Cdp -Method 'Runtime.evaluate' -Params @{
        expression    = $Expr
        returnByValue = $true
        awaitPromise  = $true
    }
    $detalhe = $resposta.result.exceptionDetails
    if ($detalhe) {
        $texto = [string]$detalhe.text
        if (-not $texto) { $texto = [string]$detalhe.exception.description }
        throw "A página recusou o comando: $texto"
    }
    return $resposta.result.result.value
}

function Open-Url {
    param([string]$Url)
    Invoke-Cdp -Method 'Page.bringToFront' | Out-Null
    Invoke-Cdp -Method 'Page.navigate' -Params @{ url = $Url } | Out-Null
}

function Wait-Js {
    param([string]$Expr, [int]$Segundos, [string]$Espera)
    $limite = (Get-Date).AddSeconds($Segundos)
    $ultimo = $null
    $aviso = (Get-Date).AddSeconds(8)
    while ((Get-Date) -lt $limite) {
        try {
            $ultimo = Invoke-Js $Expr
            if ($ultimo -and $ultimo.pronto) { return $ultimo }
        } catch {
            $ultimo = $null
        }
        if ((Get-Date) -gt $aviso) {
            Write-Host $Espera
            $aviso = (Get-Date).AddSeconds(12)
        }
        Start-Sleep -Milliseconds 700
    }
    return $ultimo
}

function Assert-Central {
    try {
        $resp = Invoke-WebRequest -Uri $Central -UseBasicParsing -TimeoutSec 20
        if ($resp.StatusCode -ne 200) { throw "HTTP $($resp.StatusCode)" }
    } catch {
        throw "Não consegui abrir $Central. Suba a central (iniciar_lp / CriarApostas.bat) e rode de novo. $($_.Exception.Message)"
    }
}

function Get-PortaDaUrl {
    param([string]$Url)
    try {
        return ([Uri]$Url).Port
    } catch {
        return 0
    }
}

function Test-ModalidadeNoAr {
    param($Mod)
    # Só testa a porta TCP. Baixar /desdobramento/?aba=geracao é pesado e
    # estourava timeout em Quina/Mega/+Milionária — o script pulava a aba.
    $portaApp = Get-PortaDaUrl $Mod.Url
    if ($portaApp -le 0) { return $true }
    return (Test-PortaAberta -Numero $portaApp)
}

$ExprGeracao = @'
(function () {
  var href = location.href || "";
  var raiz = document.getElementById("dl-aba-geracao");
  var gerar = document.getElementById("gpGerar");
  var concurso = document.getElementById("gpConcurso");
  var linhas = document.querySelectorAll("#gpLinhas tr").length;
  var texto = concurso ? String(concurso.textContent || "").trim() : "";
  var naGeracao = href.indexOf("desdobramento") >= 0 || href.indexOf("aba=geracao") >= 0;
  var ui = !!(gerar || (raiz && !raiz.hidden));
  var pronto = document.readyState === "complete" && naGeracao && (ui || linhas > 0);
  return {
    pronto: pronto,
    linhas: linhas,
    concurso: texto || "",
    ui: ui
  };
})()
'@

function Invoke-AbrirModalidade {
    param($Mod)
    Write-Host ""
    Write-Host "=== $($Mod.Nome) ==="
    $portaApp = Get-PortaDaUrl $Mod.Url
    if ($portaApp -gt 0 -and -not (Test-ModalidadeNoAr $Mod)) {
        Write-Host "  AVISO: porta $portaApp fechada — abrindo a aba mesmo assim."
    }

    $aba = New-AbaEmBranco
    Connect-Aba $aba
    Invoke-Cdp -Method 'Page.enable' | Out-Null
    Invoke-Cdp -Method 'Runtime.enable' | Out-Null
    Write-Host "  Abrindo $($Mod.Url)"
    Open-Url $Mod.Url
    # Só confirma que a página de Geração apareceu; não exige padrões na tabela.
    $pagina = Wait-Js -Expr $ExprGeracao -Segundos 45 -Espera '  Aguardando Geração por padrão carregar...'
    if (-not ($pagina -and $pagina.pronto)) {
        Write-Host "  AVISO: $($Mod.Nome) ainda carregando (aba ficou aberta)."
        return 'ok'
    }
    $extra = if ($pagina.linhas) { " · $($pagina.linhas) padrão(ões)" } else { '' }
    $conc = if ($pagina.concurso) { " · concurso $($pagina.concurso)" } else { '' }
    Write-Host "  OK aberta$conc$extra"
    return 'ok'
}

try {
    Write-Host 'CriarApostas_Todos: 1 navegador · 9 abas · só abrir Geração (sem esperar Gerar)'
    Assert-Central
    Open-Navegador

    $ok = 0
    $falha = 0
    $pulou = 0
    foreach ($mod in $Modalidades) {
        try {
            $resultado = Invoke-AbrirModalidade $mod
            switch ($resultado) {
                'ok' { $ok++ }
                'falha' { $falha++ }
                default { $pulou++ }
            }
        } catch {
            Write-Host "  ERRO $($mod.Nome): $($_.Exception.Message)"
            $falha++
        } finally {
            Disconnect-Aba
        }
    }

    Write-Host ""
    Write-Host "Concluído: $ok aberta(s), $falha falha(s), $pulou pulada(s)."
    Write-Host 'Navegador permanece aberto com as abas. Gere/envie só nas que quiser.'
    if (($ok + $falha) -eq 0) {
        Write-Host 'ERRO: nenhuma aba foi criada.'
        exit 1
    }
    exit 0
} catch {
    Write-Host "ERRO: $($_.Exception.Message)"
    exit 1
} finally {
    Disconnect-Aba
}
