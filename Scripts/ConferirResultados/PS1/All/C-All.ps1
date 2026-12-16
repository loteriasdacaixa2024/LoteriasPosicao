# Um navegador, 9 abas: abre Concursos, marca o último disponível e processa.
$ErrorActionPreference = 'Stop'

if ([Threading.Thread]::CurrentThread.GetApartmentState() -ne 'STA') {
    $hostPath = (Get-Process -Id $PID).Path
    $filho = Start-Process -FilePath $hostPath -ArgumentList @(
        '-NoProfile', '-ExecutionPolicy', 'Bypass', '-STA', '-File', $PSCommandPath
    ) -Wait -PassThru
    exit $filho.ExitCode
}

$PortaCdp = 9350
$Perfil = Join-Path $env:LOCALAPPDATA 'ConferirResultados\edge-all'
$script:CdpId = 0
$script:Ws = $null
$script:Cts = $null

$Modalidades = @(
    @{ Nome = 'Lotofácil';    Porta = 5152 },
    @{ Nome = 'Dia de Sorte'; Porta = 5153 },
    @{ Nome = 'Lotomania';    Porta = 5154 },
    @{ Nome = 'Quina';        Porta = 5155 },
    @{ Nome = 'Mega-Sena';    Porta = 5156 },
    @{ Nome = '+Milionária';  Porta = 5157 },
    @{ Nome = 'Dupla Sena';  Porta = 5158 },
    @{ Nome = 'Timemania';    Porta = 5159 },
    @{ Nome = 'Super Sete';   Porta = 5160 }
)

$ExprPainelConcursos = @'
(function () {
  var painel = document.getElementById("panel-concursos");
  var lista = document.getElementById("cdLista");
  var loading = document.getElementById("cdLoading");
  var vazio = document.getElementById("cdEmpty");
  var erro = document.getElementById("cdErrorState");
  var visivel = !!(painel && painel.style.display !== "none");
  var carregando = !!(loading && loading.style.display !== "none");
  var temLista = !!(lista && lista.style.display !== "none");
  var temCards = document.querySelectorAll(".cd-checkbox").length > 0;
  var pronto = visivel && !carregando && (temLista || temCards || (vazio && vazio.style.display !== "none") || (erro && erro.style.display !== "none"));
  return { pronto: pronto, temCards: temCards, href: location.href || "" };
})()
'@

$ExprAbrirConcursos = @'
(function () {
  if (typeof setConfTab === "function") {
    setConfTab("concursos", true);
    return { ok: true, via: "setConfTab" };
  }
  var links = Array.prototype.slice.call(document.querySelectorAll("a[href]"));
  var alvo = links.find(function (a) {
    return String(a.href || "").indexOf("/central-conferencias/#concursos") >= 0
      || String(a.getAttribute("href") || "").indexOf("#concursos") >= 0
      || String(a.getAttribute("data-tab") || "") === "concursos";
  });
  if (alvo) { alvo.click(); return { ok: true, via: "click" }; }
  location.hash = "concursos";
  return { ok: true, via: "hash" };
})()
'@

$ExprSelecionarDisponivel = @'
(function () {
  function habilitados() {
    return Array.prototype.slice.call(document.querySelectorAll(".cd-checkbox:not(:disabled)"));
  }
  function marcar(cb) {
    cb.checked = true;
    cb.dispatchEvent(new Event("change", { bubbles: true }));
    return parseInt(cb.value, 10);
  }
  var cbs = habilitados();
  if (cbs.length) {
    return { ok: true, concurso: marcar(cbs[0]), modo: "lista-atual" };
  }
  var escopo = document.getElementById("cdEscopo");
  var btnPesq = document.getElementById("cdBtnPesquisarEscopo");
  if (escopo && escopo.value !== "todos") {
    escopo.value = "todos";
    escopo.dispatchEvent(new Event("change", { bubbles: true }));
    if (btnPesq) btnPesq.click();
    return { ok: false, aguardando: true, motivo: "Pesquisando todos os concursos." };
  }
  cbs = habilitados();
  if (!cbs.length) {
    return { ok: false, motivo: "Nenhum concurso disponível para processar." };
  }
  return { ok: true, concurso: marcar(cbs[0]), modo: "todos" };
})()
'@

$ExprProcessar = @'
(function () {
  var btn = document.getElementById("cdBtnProcessar") || document.getElementById("cdBtnProcessarTopo");
  if (!btn) return { ok: false, motivo: "Botão Processar Selecionados não encontrado." };
  if (btn.disabled) return { ok: false, motivo: "Processar Selecionados está desativado." };
  btn.click();
  return { ok: true };
})()
'@

$ExprProcessamentoPronto = @'
(function () {
  var area = document.getElementById("cdAreaResultados");
  var conteudo = document.getElementById("cdConteudoResultados");
  var prog = document.getElementById("cdCardProgresso");
  var pct = document.getElementById("cdProgPct");
  var bar = document.getElementById("cdProgBar");
  var btnVar = document.querySelector('[id^="btn-visao-variancia-"]');
  var areaOk = !!(area && area.style.display !== "none" && conteudo && conteudo.style.display !== "none");
  var textoPct = pct ? String(pct.textContent || "").trim() : "";
  var fimPct = textoPct === "100%";
  var largura = bar ? String(bar.style.width || "") : "";
  var fimBar = largura === "100%";
  var progVisivel = !!(prog && prog.style.display !== "none");
  var pronto = !!(btnVar && (areaOk || fimPct || fimBar || !progVisivel));
  return { pronto: pronto, temBotao: !!btnVar, pct: textoPct };
})()
'@

$ExprClicarVariancia = @'
(function () {
  var botoes = Array.prototype.slice.call(document.querySelectorAll('[id^="btn-visao-variancia-"]'));
  if (!botoes.length) {
    botoes = Array.prototype.slice.call(document.querySelectorAll("button")).filter(function (b) {
      return (b.textContent || "").toLowerCase().indexOf("vari") >= 0;
    });
  }
  if (!botoes.length) return { ok: false, motivo: "Análise de Variância não apareceu." };
  botoes[0].click();
  return { ok: true };
})()
'@

function Show-Erro {
    param([string]$Texto)
    Write-Host $Texto
    try {
        Add-Type -AssemblyName System.Windows.Forms
        [System.Windows.Forms.MessageBox]::Show(
            $Texto, 'C-All — Conferir resultados',
            [System.Windows.Forms.MessageBoxButtons]::OK,
            [System.Windows.Forms.MessageBoxIcon]::Error
        ) | Out-Null
    } catch {}
}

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
    throw 'Não encontrei Microsoft Edge nem Google Chrome.'
}

function Test-PortaAberta {
    param([int]$Numero)
    $cliente = New-Object System.Net.Sockets.TcpClient
    try {
        $espera = $cliente.BeginConnect('127.0.0.1', $Numero, $null, $null)
        return ($espera.AsyncWaitHandle.WaitOne(400) -and $cliente.Connected)
    } catch { return $false } finally { $cliente.Close() }
}

function Wait-Depuracao {
    param([int]$Segundos = 30)
    $limite = (Get-Date).AddSeconds($Segundos)
    while ((Get-Date) -lt $limite) {
        try {
            Invoke-RestMethod -Uri "http://127.0.0.1:$PortaCdp/json/version" -TimeoutSec 2 | Out-Null
            return
        } catch { Start-Sleep -Milliseconds 400 }
    }
    throw 'O navegador não abriu a porta de automação a tempo.'
}

function Open-Navegador {
    if (Test-PortaAberta $PortaCdp) {
        try {
            Invoke-RestMethod -Uri "http://127.0.0.1:$PortaCdp/json/version" -TimeoutSec 2 | Out-Null
            Write-Host "Reusando navegador na porta $PortaCdp."
            return
        } catch {
            throw "A porta $PortaCdp está ocupada. Feche o navegador antigo e rode de novo."
        }
    }
    New-Item -ItemType Directory -Force -Path $Perfil | Out-Null
    $exe = Get-Navegador
    Write-Host "Abrindo navegador: $exe"
    Start-Process -FilePath $exe -ArgumentList @(
        "--remote-debugging-port=$PortaCdp",
        '--remote-debugging-address=127.0.0.1',
        "--user-data-dir=`"$Perfil`"",
        '--remote-allow-origins=*',
        '--disable-popup-blocking',
        '--no-first-run',
        '--no-default-browser-check',
        '--disable-session-crashed-bubble',
        '--start-maximized',
        'about:blank'
    ) | Out-Null
    Wait-Depuracao
}

function New-AbaEmBranco {
    # NÃO passar URL com # no /json/new — o hash vira fragmento da requisição CDP e a aba falha.
    foreach ($metodo in @('Put', 'Get')) {
        try {
            $criada = Invoke-RestMethod -Method $metodo -Uri "http://127.0.0.1:$PortaCdp/json/new?about:blank" -TimeoutSec 10
            if ($criada -and $criada.webSocketDebuggerUrl) { return $criada }
        } catch {}
    }
    foreach ($metodo in @('Put', 'Get')) {
        try {
            $criada = Invoke-RestMethod -Method $metodo -Uri "http://127.0.0.1:$PortaCdp/json/new" -TimeoutSec 10
            if ($criada -and $criada.webSocketDebuggerUrl) { return $criada }
        } catch {}
    }
    throw 'Não abri uma aba em branco no navegador.'
}

function Disconnect-Aba {
    if ($script:Ws) { try { $script:Ws.Dispose() } catch {}; $script:Ws = $null }
    if ($script:Cts) { try { $script:Cts.Dispose() } catch {}; $script:Cts = $null }
}

function Connect-Aba {
    param($Aba)
    Disconnect-Aba
    $endereco = [string]$Aba.webSocketDebuggerUrl
    if (-not $endereco) { throw 'Aba sem canal CDP.' }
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
        if (-not $tarefa.Wait(60000)) { throw 'Timeout CDP.' }
        $recebido = $tarefa.Result
        if ($recebido.MessageType -eq [System.Net.WebSockets.WebSocketMessageType]::Close) {
            throw 'CDP fechou.'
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
    $script:Ws.SendAsync(
        [ArraySegment[byte]]::new($bytes),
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
    if ($resposta.result.exceptionDetails) {
        throw "JS falhou: $($resposta.result.exceptionDetails.text)"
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
    $aviso = (Get-Date).AddSeconds(8)
    $ultimo = $null
    while ((Get-Date) -lt $limite) {
        try {
            $ultimo = Invoke-Js $Expr
            if ($ultimo -and $ultimo.pronto) { return $ultimo }
        } catch { $ultimo = $null }
        if ((Get-Date) -gt $aviso) {
            Write-Host "  $Espera"
            $aviso = (Get-Date).AddSeconds(12)
        }
        Start-Sleep -Milliseconds 700
    }
    return $ultimo
}

function Invoke-ConferirModalidade {
    param($Mod)
    $urlBase = "http://127.0.0.1:$($Mod.Porta)/central-conferencias/"
    $url = "$urlBase#concursos"
    Write-Host ""
    Write-Host "=== $($Mod.Nome) ($($Mod.Porta)) ==="

    try {
        $resp = Invoke-WebRequest -Uri "http://127.0.0.1:$($Mod.Porta)/" -UseBasicParsing -TimeoutSec 8
        if ($resp.StatusCode -ne 200) { throw "HTTP $($resp.StatusCode)" }
    } catch {
        Write-Host "  PULOU: servidor fora do ar. $($_.Exception.Message)"
        return $false
    }

    $aba = New-AbaEmBranco
    Connect-Aba $aba
    Invoke-Cdp -Method 'Page.enable' | Out-Null
    Invoke-Cdp -Method 'Runtime.enable' | Out-Null
    Open-Url $url
    Start-Sleep -Seconds 2

    # Garante a aba Concursos (hash + setConfTab)
    Invoke-Js $ExprAbrirConcursos | Out-Null
    $painel = Wait-Js -Expr $ExprPainelConcursos -Segundos 90 -Espera 'Aguardando painel Concursos...'
    if (-not ($painel -and $painel.pronto)) {
        Open-Url $urlBase
        Start-Sleep -Seconds 2
        Invoke-Js $ExprAbrirConcursos | Out-Null
        $painel = Wait-Js -Expr $ExprPainelConcursos -Segundos 60 -Espera 'Aguardando painel Concursos (2ª tentativa)...'
    }
    if (-not ($painel -and $painel.pronto)) {
        Write-Host '  FALHOU: painel Concursos não ficou pronto.'
        return $false
    }
    Write-Host "  Concursos ok ($($painel.href))"

    $sel = $null
    $limiteSel = (Get-Date).AddSeconds(90)
    while ((Get-Date) -lt $limiteSel) {
        $sel = Invoke-Js $ExprSelecionarDisponivel
        if ($sel -and $sel.ok) { break }
        if ($sel -and $sel.motivo -and -not $sel.aguardando) {
            Write-Host "  FALHOU: $($sel.motivo)"
            return $false
        }
        Write-Host '  Aguardando concurso disponível...'
        Start-Sleep -Milliseconds 1200
    }
    if (-not ($sel -and $sel.ok)) {
        Write-Host '  FALHOU: não selecionei o último concurso.'
        return $false
    }
    Write-Host "  Último concurso marcado: $($sel.concurso)"

    $proc = Invoke-Js $ExprProcessar
    if (-not ($proc -and $proc.ok)) {
        Write-Host "  FALHOU ao processar: $($proc.motivo)"
        return $false
    }
    Write-Host '  Processar clicado. Aguardando...'

    $fim = Wait-Js -Expr $ExprProcessamentoPronto -Segundos 300 -Espera 'Processamento em andamento...'
    if (-not ($fim -and $fim.pronto)) {
        Write-Host '  FALHOU: processamento não terminou a tempo.'
        return $false
    }

    $var = Invoke-Js $ExprClicarVariancia
    if ($var -and $var.ok) {
        Write-Host '  Análise de Variância aberta.'
    } else {
        Write-Host '  Processou, mas Variância não clicou.'
    }
    Write-Host "  OK $($Mod.Nome) concurso $($sel.concurso)"
    return $true
}

try {
    Write-Host 'C-All: 1 navegador · 9 abas · Concursos · último concurso · processar'
    Open-Navegador

    $ok = 0
    $falha = 0
    foreach ($mod in $Modalidades) {
        try {
            if (Invoke-ConferirModalidade $mod) { $ok++ } else { $falha++ }
        } catch {
            Write-Host "  ERRO $($mod.Nome): $($_.Exception.Message)"
            $falha++
        } finally {
            Disconnect-Aba
        }
    }

    Write-Host ""
    Write-Host "Concluído: $ok ok, $falha falha(s). Navegador permanece aberto."
    if ($ok -eq 0) {
        Show-Erro 'Nenhuma modalidade foi conferida. Confira se os servidores estão no ar.'
        exit 1
    }
    exit 0
} catch {
    Show-Erro $_.Exception.Message
    exit 1
} finally {
    Disconnect-Aba
}
