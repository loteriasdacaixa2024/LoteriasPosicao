# Núcleo compartilhado da Conferir resultados.
# Não execute sozinho: use ConferirResultados_<Modalidade>.ps1, que define $Conf e importa este arquivo.
# Fluxo: central -> modalidade -> Concursos -> último disponível -> Processar -> Análise de Variância.
# $Conf obrigatório: Nome, DataId, PortaApp, PortaCdp, PerfilSlug, BuscaTexto (string[])
$ErrorActionPreference = 'Stop'

if (-not $Conf -or -not $Conf.Nome -or -not $Conf.DataId -or -not $Conf.PortaApp) {
    throw 'ConferirResultados_Core.ps1 precisa de $Conf (Nome, DataId, PortaApp). Use um ConferirResultados_*.ps1.'
}

$Porta = [int]$Conf.PortaCdp
$PortaApp = [int]$Conf.PortaApp
$NomeMod = [string]$Conf.Nome
$DataId = [string]$Conf.DataId
$BuscaTexto = @($Conf.BuscaTexto | ForEach-Object { [string]$_ })
$Central = 'http://127.0.0.1:8083/'
$Modalidade = "http://127.0.0.1:$PortaApp/"
$Concursos = "http://127.0.0.1:$PortaApp/central-conferencias/#concursos"
$PerfilSlug = if ($Conf.PerfilSlug) { [string]$Conf.PerfilSlug } else { $DataId }
$Perfil = Join-Path $env:LOCALAPPDATA "ConferirResultados\edge-$PerfilSlug"
$script:CdpId = 0
$script:Ws = $null
$script:Cts = $null

function Show-Aviso {
    param([string]$Texto, [string]$Titulo = 'Conferir resultados')
    Add-Type -AssemblyName System.Windows.Forms
    [System.Windows.Forms.MessageBox]::Show(
        $Texto,
        $Titulo,
        [System.Windows.Forms.MessageBoxButtons]::OK,
        [System.Windows.Forms.MessageBoxIcon]::Information
    ) | Out-Null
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
    throw 'O navegador não abriu a porta de automação. Feche uma janela antiga de Conferir resultados e rode de novo.'
}

function Initialize-PerfilSemBloqueioPopup {
    $defaultDir = Join-Path $Perfil 'Default'
    New-Item -ItemType Directory -Force -Path $defaultDir | Out-Null
    $prefsPath = Join-Path $defaultDir 'Preferences'
    $prefs = $null
    if (Test-Path -LiteralPath $prefsPath) {
        try {
            $prefs = Get-Content -LiteralPath $prefsPath -Raw -Encoding UTF8 | ConvertFrom-Json
        } catch {
            $prefs = $null
        }
    }
    if (-not $prefs) { $prefs = [pscustomobject]@{} }

    if (-not $prefs.PSObject.Properties['profile']) {
        $prefs | Add-Member -NotePropertyName profile -NotePropertyValue ([pscustomobject]@{}) -Force
    }
    $profile = $prefs.profile
    if (-not $profile.PSObject.Properties['default_content_setting_values']) {
        $profile | Add-Member -NotePropertyName default_content_setting_values -NotePropertyValue ([pscustomobject]@{}) -Force
    }
    $defaults = $profile.default_content_setting_values
    if ($defaults.PSObject.Properties['popups']) {
        $defaults.popups = 1
    } else {
        $defaults | Add-Member -NotePropertyName popups -NotePropertyValue 1 -Force
    }

    if (-not $profile.PSObject.Properties['content_settings']) {
        $profile | Add-Member -NotePropertyName content_settings -NotePropertyValue ([pscustomobject]@{}) -Force
    }
    $content = $profile.content_settings
    if (-not $content.PSObject.Properties['exceptions']) {
        $content | Add-Member -NotePropertyName exceptions -NotePropertyValue ([pscustomobject]@{}) -Force
    }
    $exceptions = $content.exceptions
    if (-not $exceptions.PSObject.Properties['popups']) {
        $exceptions | Add-Member -NotePropertyName popups -NotePropertyValue ([pscustomobject]@{}) -Force
    }
    $popups = $exceptions.popups
    foreach ($origem in @(
            'http://127.0.0.1:8083,*',
            'http://localhost:8083,*',
            "http://127.0.0.1:$PortaApp,*",
            "http://localhost:$PortaApp,*"
        )) {
        $entrada = [pscustomobject]@{
            last_modified = ([string]([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() * 1000))
            setting       = 1
        }
        if ($popups.PSObject.Properties[$origem]) {
            $popups.$origem = $entrada
        } else {
            $popups | Add-Member -NotePropertyName $origem -NotePropertyValue $entrada -Force
        }
    }

    $json = $prefs | ConvertTo-Json -Depth 20 -Compress
    [System.IO.File]::WriteAllText($prefsPath, $json, [Text.UTF8Encoding]::new($false))
    Write-Host "Perfil com pop-ups liberados para 127.0.0.1:8083 e :$PortaApp."
}

function Open-Navegador {
    if (Test-PortaAberta -Numero $Porta) {
        try {
            Invoke-RestMethod -Uri "http://127.0.0.1:$Porta/json/version" -TimeoutSec 2 | Out-Null
            Write-Host 'Reutilizando o navegador que este script já deixou aberto.'
            Write-Host 'Se algum card da central não abrir, permita pop-ups para 127.0.0.1 neste perfil.'
            return
        } catch {
            throw "A porta $Porta já está em uso por outro programa. Feche esse programa e rode de novo."
        }
    }
    New-Item -ItemType Directory -Force -Path $Perfil | Out-Null
    Initialize-PerfilSemBloqueioPopup
    $exe = Get-Navegador
    Write-Host "Abrindo $exe (bloqueador de pop-up desativado neste perfil)"
    Start-Process -FilePath $exe -ArgumentList @(
        "--remote-debugging-port=$Porta",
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
    Wait-Depuracao -Segundos 25
}

function New-Aba {
    $urls = @(
        "http://127.0.0.1:$Porta/json/new?about:blank",
        "http://127.0.0.1:$Porta/json/new?$Central"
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

function Disconnect-Aba {
    if ($script:Ws) {
        try { $script:Ws.Dispose() } catch {}
        $script:Ws = $null
    }
    if ($script:Cts) {
        try { $script:Cts.Dispose() } catch {}
        $script:Cts = $null
    }
}

function Connect-Aba {
    param($Aba)
    $endereco = [string]$Aba.webSocketDebuggerUrl
    if (-not $endereco) { throw 'A aba não informou o canal de automação.' }
    Disconnect-Aba
    $script:Ws = [System.Net.WebSockets.ClientWebSocket]::new()
    $script:Cts = [System.Threading.CancellationTokenSource]::new()
    $script:Ws.ConnectAsync([Uri]$endereco, $script:Cts.Token).GetAwaiter().GetResult()
}

function Find-AbaPorUrl {
    param([string]$Trecho, [int]$Segundos = 20)
    $limite = (Get-Date).AddSeconds($Segundos)
    while ((Get-Date) -lt $limite) {
        try {
            $lista = Invoke-RestMethod -Uri "http://127.0.0.1:$Porta/json/list" -TimeoutSec 5
            $paginas = @($lista | Where-Object {
                    $_.type -eq 'page' -and $_.webSocketDebuggerUrl -and ([string]$_.url) -match $Trecho
                })
            if ($paginas.Count -gt 0) { return $paginas[0] }
        } catch {}
        Start-Sleep -Milliseconds 500
    }
    return $null
}

function Connect-AbaModalidade {
    $atual = $null
    try { $atual = Invoke-Js '(location.href || "")' } catch { $atual = '' }
    if ([string]$atual -match ":$PortaApp") { return $true }

    Write-Host "Procurando aba de $NomeMod (caso o navegador tenha aberto em pop-up/nova aba)..."
    $abaMod = Find-AbaPorUrl -Trecho ":$PortaApp" -Segundos 12
    if ($abaMod) {
        Connect-Aba $abaMod
        Invoke-Cdp -Method 'Page.enable' | Out-Null
        Invoke-Cdp -Method 'Runtime.enable' | Out-Null
        Invoke-Cdp -Method 'Page.bringToFront' | Out-Null
        Write-Host "Anexado à aba da modalidade ($PortaApp)."
        return $true
    }
    return $false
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

function Assert-Servicos {
    $urls = @(
        @{ Nome = 'central (8083)'; Url = $Central },
        @{ Nome = "$NomeMod ($PortaApp)"; Url = $Modalidade }
    )
    foreach ($item in $urls) {
        try {
            $resp = Invoke-WebRequest -Uri $item.Url -UseBasicParsing -TimeoutSec 8
            if ($resp.StatusCode -ne 200) { throw "HTTP $($resp.StatusCode)" }
            Write-Host "OK: $($item.Nome)"
        } catch {
            throw @"
Não consegui carregar $($item.Nome) em $($item.Url).

Suba primeiro o servidor da app (central em 8083 e $NomeMod em $PortaApp) e só depois execute este script de novo.
$($_.Exception.Message)
"@
        }
    }
}

$buscaJson = ($BuscaTexto | ForEach-Object { ($_ -replace '\\', '\\\\' -replace '"', '\"').ToLowerInvariant() }) | ConvertTo-Json -Compress
if (-not $buscaJson) { $buscaJson = '[]' }

$ExprCarregou = @'
(function () {
  var href = location.href || "";
  return { pronto: document.readyState === "complete" && href.indexOf("about:blank") < 0, href: href };
})()
'@

$ExprClicarModalidade = @"
(function () {
  var dataId = "$DataId";
  var porta = "$PortaApp";
  var nome = "$($NomeMod -replace '"', '\"')";
  var buscas = $buscaJson;
  var links = Array.prototype.slice.call(document.querySelectorAll("a[href]"));
  var alvo = document.querySelector('a.card[data-id="' + dataId + '"], a[data-id="' + dataId + '"]');
  if (!alvo) {
    alvo = links.find(function (a) {
      var h = String(a.href || "").replace(/\/$/, "");
      return h === ("http://127.0.0.1:" + porta) || h === ("http://localhost:" + porta);
    });
  }
  if (!alvo) {
    alvo = links.find(function (a) {
      var h = String(a.href || "");
      return h.indexOf("127.0.0.1:" + porta) >= 0 || h.indexOf("localhost:" + porta) >= 0;
    });
  }
  if (!alvo && buscas && buscas.length) {
    alvo = links.find(function (a) {
      var t = ((a.textContent || "") + " " + (a.getAttribute("title") || "")).toLowerCase();
      return buscas.some(function (b) { return b && t.indexOf(b) >= 0; });
    });
  }
  if (!alvo) return { ok: false, motivo: "Link da modalidade " + nome + " não encontrado na central." };
  var href = String(alvo.href || "");
  alvo.removeAttribute("target");
  alvo.removeAttribute("rel");
  try {
    location.assign(href);
    return { ok: true, via: "same-tab", href: href };
  } catch (e) {
    alvo.click();
    return { ok: true, via: "click", href: href };
  }
})()
"@

$ExprNaModalidade = @"
(function () {
  var href = location.href || "";
  var ok = href.indexOf(":$PortaApp") >= 0 && document.readyState === "complete";
  return { pronto: ok, href: href };
})()
"@

$ExprAbrirConcursos = @'
(function () {
  var links = Array.prototype.slice.call(document.querySelectorAll("a[href]"));
  var alvo = links.find(function (a) {
    return String(a.href || "").indexOf("/central-conferencias/#concursos") >= 0
      || String(a.getAttribute("href") || "").indexOf("#concursos") >= 0;
  });
  if (alvo) {
    alvo.click();
    return { ok: true, via: "click", href: String(alvo.href || alvo.getAttribute("href") || "") };
  }
  location.assign("/central-conferencias/#concursos");
  return { ok: true, via: "assign" };
})()
'@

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
  return {
    pronto: pronto,
    visivel: visivel,
    carregando: carregando,
    temCards: temCards,
    href: location.href || ""
  };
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
    var num = marcar(cbs[0]);
    return { ok: true, concurso: num, modo: "lista-atual" };
  }

  var escopo = document.getElementById("cdEscopo");
  var btnPesq = document.getElementById("cdBtnPesquisarEscopo");
  if (escopo && escopo.value !== "todos") {
    escopo.value = "todos";
    escopo.dispatchEvent(new Event("change", { bubbles: true }));
    if (btnPesq) btnPesq.click();
    return { ok: false, aguardando: true, motivo: "Pesquisando todos os concursos para achar um disponível." };
  }

  cbs = habilitados();
  if (!cbs.length) {
    return { ok: false, motivo: "Nenhum concurso com resultado e apostas.json está disponível para processar." };
  }
  var n = marcar(cbs[0]);
  return { ok: true, concurso: n, modo: "todos" };
})()
'@

$ExprProcessar = @'
(function () {
  var btn = document.getElementById("cdBtnProcessar") || document.getElementById("cdBtnProcessarTopo");
  if (!btn) return { ok: false, motivo: "Botão Processar Selecionados não encontrado." };
  if (btn.disabled) return { ok: false, motivo: "Processar Selecionados está desativado. Selecione um concurso disponível." };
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
  return {
    pronto: pronto,
    temBotao: !!btnVar,
    areaOk: areaOk,
    pct: textoPct
  };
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
  if (!botoes.length) return { ok: false, motivo: "Botão Análise de Variância não apareceu." };
  var btn = botoes[0];
  btn.click();
  return { ok: true, id: String(btn.id || ""), texto: String(btn.textContent || "").trim() };
})()
'@

try {
    Write-Host "Checando se a central e $NomeMod estão no ar..."
    Assert-Servicos
    Open-Navegador
    $aba = New-Aba
    Connect-Aba $aba
    Invoke-Cdp -Method 'Page.enable' | Out-Null
    Invoke-Cdp -Method 'Runtime.enable' | Out-Null

    Write-Host "1) Abrindo $Central"
    Open-Url $Central
    $central = Wait-Js -Expr $ExprCarregou -Segundos 40 -Espera 'Aguardando a central carregar.'
    if (-not ($central -and $central.pronto)) {
        throw 'A central em http://127.0.0.1:8083/ não terminou de carregar. Suba o servidor e rode de novo.'
    }

    Write-Host "2) Abrindo modalidade $NomeMod ($PortaApp) — sem depender do bloqueador de pop-up"
    $cliqueMod = Invoke-Js $ExprClicarModalidade
    if (-not ($cliqueMod -and $cliqueMod.ok)) {
        Write-Host 'Link não achado na central; abrindo a modalidade direto na mesma aba.'
        Open-Url $Modalidade
    } else {
        Write-Host "Modalidade: $($cliqueMod.via) -> $($cliqueMod.href)"
    }

    $mod = Wait-Js -Expr $ExprNaModalidade -Segundos 12 -Espera "Aguardando $NomeMod na aba atual."
    if (-not ($mod -and $mod.pronto)) {
        if (Connect-AbaModalidade) {
            $mod = Wait-Js -Expr $ExprNaModalidade -Segundos 20 -Espera "Aguardando a aba de $NomeMod."
        }
    }
    if (-not ($mod -and $mod.pronto)) {
        Write-Host "Pop-up/aba nova não apareceu (bloqueador ou falha no clique). Abrindo $PortaApp na mesma aba."
        Open-Url $Modalidade
        $mod = Wait-Js -Expr $ExprNaModalidade -Segundos 40 -Espera "Aguardando $NomeMod abrir."
    }
    if (-not ($mod -and $mod.pronto)) {
        throw @"
Não abriu http://127.0.0.1:$PortaApp/.

Confira: (1) servidor de $NomeMod no ar; (2) se o Edge/Chrome bloquear pop-ups para 127.0.0.1, permita-os neste site ou feche o navegador deste script e rode de novo (ele sobe com --disable-popup-blocking).
"@
    }

    Write-Host '3) Abrindo Central de Conferências → Concursos'
    $abriu = Invoke-Js $ExprAbrirConcursos
    if (-not ($abriu -and $abriu.ok)) {
        Open-Url $Concursos
    }
    Start-Sleep -Milliseconds 800
    if ((Invoke-Js '(location.href || "")').ToString() -notmatch 'central-conferencias') {
        Open-Url $Concursos
    }
    $painel = Wait-Js -Expr $ExprPainelConcursos -Segundos 90 -Espera 'Aguardando a lista de concursos.'
    if (-not ($painel -and $painel.pronto)) {
        throw 'A aba Concursos não ficou pronta. Confira se a página carregou e se há pastas em conferencia_apostas.'
    }

    Write-Host '4) Selecionando o último concurso realmente disponível'
    $sel = $null
    $limiteSel = (Get-Date).AddSeconds(90)
    while ((Get-Date) -lt $limiteSel) {
        $sel = Invoke-Js $ExprSelecionarDisponivel
        if ($sel -and $sel.ok) { break }
        if ($sel -and $sel.motivo -and -not $sel.aguardando) {
            throw [string]$sel.motivo
        }
        Write-Host 'Aguardando concurso disponível na lista...'
        Start-Sleep -Milliseconds 1200
    }
    if (-not ($sel -and $sel.ok)) {
        throw 'Não foi possível selecionar um concurso disponível a tempo.'
    }
    Write-Host "Concurso selecionado: $($sel.concurso) ($($sel.modo))"

    Write-Host '5) Clicando em Processar Selecionados'
    $proc = Invoke-Js $ExprProcessar
    if (-not ($proc -and $proc.ok)) {
        $motivo = 'Não foi possível clicar em Processar Selecionados.'
        if ($proc -and $proc.motivo) { $motivo = [string]$proc.motivo }
        throw $motivo
    }

    Write-Host 'Aguardando o processamento terminar...'
    $fim = Wait-Js -Expr $ExprProcessamentoPronto -Segundos 600 -Espera 'Processamento ainda em andamento.'
    if (-not ($fim -and $fim.pronto -and $fim.temBotao)) {
        throw 'O processamento não terminou a tempo, ou o botão Análise de Variância não apareceu. A página continua aberta.'
    }

    Write-Host '6) Clicando em Análise de Variância'
    $var = Invoke-Js $ExprClicarVariancia
    if (-not ($var -and $var.ok)) {
        $motivo = 'Não foi possível clicar em Análise de Variância.'
        if ($var -and $var.motivo) { $motivo = [string]$var.motivo }
        throw $motivo
    }

    Write-Host "7) Pronto ($NomeMod). Mantendo a janela aberta — não feche o navegador se quiser continuar a análise."
    Write-Host "Conferir do concurso $($sel.concurso) concluído."
    exit 0
} catch {
    $mensagem = $_.Exception.Message
    Write-Host "ERRO: $mensagem"
    try { Show-Aviso $mensagem } catch {}
    exit 1
} finally {
    Disconnect-Aba
}
