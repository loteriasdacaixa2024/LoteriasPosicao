# Abre a central, entra na Geração por padrão e aguarda você gerar e enviar na página.
# Na Timemania é obrigatório escolher o Time do Coração antes de Gerar;
# o TXT/JSON sai com Time:Nome e o apostas.json grava o campo time (10 dezenas).
# Depois de Gerar, se a página não tiver envio para conferência, o script encerra.
# Este arquivo é só da Timemania.
# A central já precisa estar aberta. Quem garante isso é CriarApostas.bat:
# ele executa iniciar_lp.bat, confirma que a página respondeu e só então chama este arquivo.
$ErrorActionPreference = 'Stop'

if ([Threading.Thread]::CurrentThread.GetApartmentState() -ne 'STA') {
    $hostPath = (Get-Process -Id $PID).Path
    $filho = Start-Process -FilePath $hostPath -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-STA', '-File', $PSCommandPath) -Wait -PassThru
    exit $filho.ExitCode
}

$Porta = 9333
$Central = 'http://localhost:8083/'
$Modalidades = @(
    @{ Nome = 'Timemania'; Url = 'http://localhost:5159/desdobramento/?aba=geracao' }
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
    # O caminho do perfil tem espaços. Sem aspas, o Edge ignora a porta.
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

function New-Aba {
    $urls = @(
        "http://127.0.0.1:$Porta/json/new?about:blank",
        "http://127.0.0.1:$Porta/json/new?http://localhost:8083/"
    )
    foreach ($url in $urls) {
        foreach ($metodo in @('Put', 'Get')) {
            try {
                return Invoke-RestMethod -Method $metodo -Uri $url -TimeoutSec 5
            } catch {
                continue
            }
        }
    }
    $lista = Invoke-RestMethod -Uri "http://127.0.0.1:$Porta/json/list" -TimeoutSec 5
    $pagina = @($lista | Where-Object { $_.type -eq 'page' -and $_.webSocketDebuggerUrl }) | Select-Object -First 1
    if ($pagina) { return $pagina }
    throw 'Não foi possível abrir uma aba no navegador.'
}

function Connect-Aba {
    param($Aba)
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
        expression = $Expr
        returnByValue = $true
        awaitPromise = $true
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

function Assert-Servicos {
    $urls = @($Central)
    foreach ($mod in $Modalidades) { $urls += $mod.Url }
    foreach ($url in $urls) {
        try {
            $resp = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 20
            if ($resp.StatusCode -ne 200) { throw "HTTP $($resp.StatusCode)" }
        } catch {
            throw "Não consegui abrir $url. A central precisa já estar no ar: execute CriarApostas.bat, que sobe iniciar_lp.bat e só continua depois que a página responde. $($_.Exception.Message)"
        }
    }
}

$ExprCarregou = @'
(function () {
  var href = location.href || "";
  return { pronto: document.readyState === "complete" && href.indexOf("about:blank") < 0 };
})()
'@

$ExprGeracao = @'
(function () {
  var raiz = document.getElementById("dl-aba-geracao");
  var gerar = document.getElementById("gpGerar");
  var concurso = document.getElementById("gpConcurso");
  var wrap = document.getElementById("gpTimeWrap");
  var sel = document.getElementById("gpTimeSel");
  var linhas = document.querySelectorAll("#gpLinhas tr").length;
  var texto = concurso ? String(concurso.textContent || "").trim() : "";
  var timeOk = !wrap || wrap.hidden || !!(sel && sel.value);
  var pronto = !!(raiz && !raiz.hidden && gerar && linhas > 0 && texto && texto !== "--" && timeOk);
  return {
    pronto: pronto,
    linhas: linhas,
    concurso: texto,
    time: sel && sel.value ? String((sel.options[sel.selectedIndex] || {}).text || sel.value) : "",
    gerarOff: !!(gerar && gerar.disabled),
    aba: !!(raiz && !raiz.hidden)
  };
})()
'@

$ExprClicar = @'
(function () {
  var botao = document.getElementById("gpGerar");
  if (!botao) return { ok: false, motivo: "O botão Gerar não está na página." };
  if (botao.disabled) return { ok: false, motivo: "O botão Gerar está desativado. Volte ao concurso atual." };
  botao.click();
  return { ok: true };
})()
'@

$ExprGerando = @'
(function () {
  var badge = document.getElementById("gpBadge");
  var botao = document.getElementById("gpConferencia");
  var avisos = document.getElementById("gpAvisos");
  var texto = badge ? String(badge.textContent || "").trim() : "";
  var gerando = texto.indexOf("Gerando") === 0;
  return {
    pronto: !gerando && texto !== "" && texto !== "Aguardando",
    enviavel: !!(botao && !botao.hidden && !botao.disabled),
    temBotao: !!botao,
    badge: texto,
    avisos: avisos ? String(avisos.textContent || "").trim() : ""
  };
})()
'@

$ExprEnvio = @'
(function () {
  var href = location.href || "";
  var naConferencia = href.indexOf("/central-conferencias/") >= 0;
  var botao = document.getElementById("gpConferencia");
  var clicou = !!(botao && !botao.hidden && botao.disabled);
  return { pronto: naConferencia || clicou };
})()
'@

function Wait-EnvioManual {
    Write-Host 'Aguardando o clique em Enviar apostas para conferência.'
    while ($true) {
        try {
            $estado = Invoke-Js $ExprEnvio
            if ($estado -and $estado.pronto) { return }
        } catch {}
        Start-Sleep -Milliseconds 700
    }
}

try {
    Assert-Servicos
    Open-Navegador
    $aba = New-Aba
    Connect-Aba $aba
    Invoke-Cdp -Method 'Page.enable' | Out-Null
    Invoke-Cdp -Method 'Runtime.enable' | Out-Null

    Write-Host "Abrindo $Central"
    Open-Url $Central
    $central = Wait-Js -Expr $ExprCarregou -Segundos 40 -Espera 'Aguardando a central carregar.'
    if (-not ($central -and $central.pronto)) { throw 'A central em http://localhost:8083/ não terminou de carregar.' }

    foreach ($mod in $Modalidades) {
        Write-Host "Abrindo $($mod.Nome): $($mod.Url)"
        Open-Url $mod.Url
        $pagina = Wait-Js -Expr $ExprGeracao -Segundos 120 -Espera 'Aguardando a Geração por padrão e os padrões da tabela.'
        if (-not ($pagina -and $pagina.pronto)) {
            throw "A página de $($mod.Nome) não ficou pronta. Confira se a aba Geração por padrão abriu e se os padrões apareceram."
        }
        Write-Host "Concurso de referência $($pagina.concurso)."
        if ($pagina.time) {
            Write-Host "Time do Coração marcado: $($pagina.time)."
        } else {
            Write-Host "Escolha o Time do Coração na página antes de Gerar."
        }
        Write-Host "Ajuste o time e o que mais precisar; depois clique em Gerar na página. O script não gera automaticamente."

        $fim = Wait-Js -Expr $ExprGerando -Segundos 3600 -Espera 'Aguardando você gerar as apostas na página.'
        if (-not ($fim -and $fim.pronto)) {
            throw 'A geração não terminou no tempo esperado. A página continua aberta.'
        }
        if (-not $fim.enviavel) {
            $detalhe = @($fim.badge, $fim.avisos) | Where-Object { $_ }
            $junto = ($detalhe -join ' ')
            if (-not $fim.temBotao) {
                Write-Host "Geração de $($mod.Nome) concluída. Esta página não envia para a conferência."
                continue
            }
            Write-Host "Geração sem envio: $junto"
            continue
        }
        if ($fim.avisos) { Write-Host $fim.avisos }
        Write-Host "Geração de $($mod.Nome) concluída. Aguardando envio para conferência."
        Wait-EnvioManual
        Write-Host "$($mod.Nome) concluído."
    }
    Write-Host 'Operação encerrada.'
    exit 0
} catch {
    $mensagem = $_.Exception.Message
    Write-Host "ERRO: $mensagem"
    exit 1
} finally {
    if ($script:Ws) {
        try { $script:Ws.Dispose() } catch {}
    }
    if ($script:Cts) {
        try { $script:Cts.Dispose() } catch {}
    }
}