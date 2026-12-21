# Baixa as combinacoes de "Ja sairam" das 9 modalidades do LotoCheck.
# Usa a mesma montagem de TXT do botao da tela. Uma falha nao interrompe as demais.
# Nova execucao atualiza os mesmos arquivos nesta pasta.

$ErrorActionPreference = "Stop"
$origem = $MyInvocation.MyCommand.Path
if (-not $origem) { $origem = $PSCommandPath }
if (-not $origem) { $origem = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName }
$Pasta = Split-Path -Parent $origem
$PastaLog = Join-Path $Pasta "logs"
$PastaPerfil = Join-Path $Pasta "_edge-download"
$PortaDebug = 9231
$Edge = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"

$Modalidades = @(
    @{ Slug = "lotofacil";       Meta = "lotofacil";       Porta = 5555; Historico = "/api/historico_vencedoras"; Arquivo = "combinacoes-ja-sairam_lotofacil.txt" }
    @{ Slug = "dia-de-sorte";    Meta = "dia-de-sorte";    Porta = 5556; Historico = "/api/historico_vencedoras"; Arquivo = "combinacoes-ja-sairam_dia-de-sorte.txt" }
    @{ Slug = "quina";           Meta = "quina";           Porta = 5557; Historico = "/api/historico_vencedoras"; Arquivo = "combinacoes-ja-sairam_quina.txt" }
    @{ Slug = "megasena";        Meta = "megasena";        Porta = 5558; Historico = "/api/historico_vencedoras"; Arquivo = "combinacoes-ja-sairam_megasena.txt" }
    @{ Slug = "lotomania";       Meta = "lotomania";       Porta = 5559; Historico = "/api/historico_vencedoras"; Arquivo = "combinacoes-ja-sairam_lotomania.txt" }
    @{ Slug = "timemania";       Meta = "timemania";       Porta = 5560; Historico = "/api/historico_elite"; Arquivo = "combinacoes-ja-sairam_timemania.txt" }
    @{ Slug = "duplasena";       Meta = "duplasena";       Porta = 5561; Historico = "/api/elite/historico"; Arquivo = "combinacoes-ja-sairam_duplasena.txt" }
    @{ Slug = "mais-milionaria"; Meta = "mais-milionaria"; Porta = 5562; Historico = "/api/historico_elite"; Arquivo = "combinacoes-ja-sairam_mais-milionaria.txt" }
    @{ Slug = "supersete";       Meta = "supersete";       Porta = 5563; Historico = "/api/historico_vencedoras"; Arquivo = "combinacoes-ja-sairam_supersete.txt" }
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
        $ok = $cliente.ConnectAsync("127.0.0.1", $Porta).Wait(1500)
        $cliente.Close()
        return [bool]$ok
    } catch {
        return $false
    }
}

function Get-EdgePath {
    if (Test-Path $Edge) { return $Edge }
    $alt = "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe"
    if (Test-Path $alt) { return $alt }
    throw "Microsoft Edge nao encontrado."
}

function Wait-Debug {
    param([int]$Porta, [int]$Segundos = 20)
    $limite = (Get-Date).AddSeconds($Segundos)
    while ((Get-Date) -lt $limite) {
        try {
            return Invoke-RestMethod -Uri "http://127.0.0.1:$Porta/json/version" -TimeoutSec 2
        } catch {
            Start-Sleep -Milliseconds 300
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
    param($Ws, [ref]$Id, [string]$Expressao, [int]$Segundos = 25)
    $limite = (Get-Date).AddSeconds($Segundos)
    while ((Get-Date) -lt $limite) {
        $valor = Invoke-Js -Ws $Ws -Id $Id -Expressao $Expressao
        if ($valor) { return $valor }
        Start-Sleep -Milliseconds 400
    }
    throw "Tempo esgotado esperando a pagina."
}

function Test-Arquivo {
    param([string]$Caminho, [int]$LinhasEsperadas, [string]$NomeEsperado, [string]$Slug = "")
    if (-not (Test-Path $Caminho)) { throw "Arquivo nao foi gravado: $NomeEsperado" }
    $item = Get-Item $Caminho
    if ($item.Length -le 0) { throw "Arquivo vazio: $NomeEsperado" }
    $linhas = @(Get-Content -Path $Caminho | Where-Object { $_.Trim() -ne "" })
    if ($linhas.Count -ne $LinhasEsperadas) {
        throw ("Integridade: {0} tem {1} linhas e a tela informou {2}." -f $NomeEsperado, $linhas.Count, $LinhasEsperadas)
    }
    $padrao = if ($Slug -eq "supersete") { "^\d( \d){6}$" } else { "^\d{2}( \d{2})+( .+)?$" }
    foreach ($linha in $linhas) {
        if ($linha -notmatch $padrao) {
            throw ("Integridade: linha fora do formato em {0}: {1}" -f $NomeEsperado, $linha)
        }
    }
    return $linhas.Count
}

New-Item -ItemType Directory -Force -Path $PastaLog | Out-Null
$script:ArquivoLog = Join-Path $PastaLog ("download-{0}.log" -f (Get-Date -Format "yyyyMMdd-HHmmss"))
$resumo = @()
$edgeProc = $null
$browserWs = $null

try {
    if (-not (Test-Path $Edge)) { $Edge = Get-EdgePath }
    Write-Log "Inicio do download das combinacoes que ja sairam."
    Write-Log "Pasta de destino: $Pasta"

    if (Test-Porta -Porta $PortaDebug) {
        throw "A porta de depuracao $PortaDebug ja esta em uso. Feche a execucao anterior do download."
    }

    New-Item -ItemType Directory -Force -Path $PastaPerfil | Out-Null
    $edgeProc = Start-Process -FilePath $Edge -ArgumentList @(
        "--headless=new",
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        "--remote-debugging-port=$PortaDebug",
        "--user-data-dir=$PastaPerfil",
        "about:blank"
    ) -PassThru
    $versao = Wait-Debug -Porta $PortaDebug
    $browserWs = Connect-Cdp -WsUrl $versao.webSocketDebuggerUrl
    $idBrowser = 0
    Write-Log "Edge headless iniciado. PID $($edgeProc.Id)."

    foreach ($mod in $Modalidades) {
        $url = "http://127.0.0.1:$($mod.Porta)/"
        $destino = Join-Path $Pasta $mod.Arquivo
        $pageWs = $null
        try {
            Write-Log ("{0}: abrindo {1}" -f $mod.Slug, $url)
            if (-not (Test-Porta -Porta $mod.Porta)) {
                throw "Porta $($mod.Porta) fechada."
            }

            $idBrowser++
            $alvo = Send-Cdp -Ws $browserWs -Id $idBrowser -Metodo "Target.createTarget" -Params @{ url = $url }
            Start-Sleep -Milliseconds 800
            $paginas = Invoke-RestMethod -Uri "http://127.0.0.1:$PortaDebug/json/list" -TimeoutSec 5
            $pagina = $paginas | Where-Object { $_.id -eq $alvo.targetId } | Select-Object -First 1
            if (-not $pagina) { throw "A aba da modalidade nao apareceu." }

            $pageWs = Connect-Cdp -WsUrl $pagina.webSocketDebuggerUrl
            $idPagina = 0
            $idRef = [ref]$idPagina
            [void](Send-Cdp -Ws $pageWs -Id 1 -Metodo "Runtime.enable" -Params @{})
            $idPagina = 1

            $apiHist = $null
            $tentativa = 0
            while ($tentativa -lt 3) {
                try {
                    $apiHist = Invoke-RestMethod -Uri ("http://127.0.0.1:{0}{1}" -f $mod.Porta, $mod.Historico) -TimeoutSec 30
                    break
                } catch {
                    $tentativa++
                    if ($tentativa -ge 3) { throw }
                    Start-Sleep -Seconds 2
                }
            }
            if ($null -eq $apiHist) { $esperado = 0 }
            elseif ($apiHist -is [System.Array]) { $esperado = $apiHist.Count }
            else { $esperado = 1 }

            $pronto = Wait-Js -Ws $pageWs -Id $idRef -Segundos 40 -Expressao @"
(() => {
  const meta = document.querySelector('meta[name="lotocheck-modalidade"]');
  const hist = window.LotoCheckElite && window.LotoCheckElite.getHistory ? window.LotoCheckElite.getHistory() : null;
  const recurso = performance.getEntriesByType('resource').some(function (e) { return e.name.indexOf('$($mod.Historico)') >= 0; });
  const pronto = !!(window.LotoCheckToolbar && typeof window.LotoCheckToolbar.listedExport === 'function' && Array.isArray(hist) && recurso && hist.length >= $esperado);
  return pronto ? { meta: meta ? meta.getAttribute('content') : '', historico: hist.length } : null;
})()
"@
            if ([string]$pronto.meta -ne $mod.Meta) {
                throw ("Meta da pagina e '{0}', esperado '{1}'." -f $pronto.meta, $mod.Meta)
            }
            if ([int]$pronto.historico -lt $esperado) {
                throw ("Historico da pagina={0} e da API={1}." -f $pronto.historico, $esperado)
            }

            $exportado = Invoke-Js -Ws $pageWs -Id $idRef -Expressao "window.LotoCheckToolbar.listedExport()"
            if (-not $exportado) { throw "A pagina nao devolveu a exportacao." }
            if ([string]$exportado.nome -ne $mod.Arquivo) {
                throw ("Nome gerado '{0}' diferente do esperado '{1}'." -f $exportado.nome, $mod.Arquivo)
            }

            $linhas = [int]$exportado.linhas
            if ($linhas -le 0) {
                if ($esperado -gt 0) {
                    throw ("A pagina devolveu 0 linhas, mas a API tem {0}. O arquivo anterior foi preservado." -f $esperado)
                }
                $utf8 = New-Object System.Text.UTF8Encoding $false
                [IO.File]::WriteAllText($destino, "", $utf8)
                if (-not (Test-Path $destino)) { throw "Arquivo vazio nao foi gravado: $($mod.Arquivo)" }
                Write-Log ("{0}: arquivo gravado sem combinacoes. Historico={1}." -f $mod.Slug, $pronto.historico) "AVISO"
                $resumo += [pscustomobject]@{ Modalidade = $mod.Slug; Status = "VAZIO"; Linhas = 0; Arquivo = $mod.Arquivo; Detalhe = "Arquivo gravado sem combinacoes" }
            } else {
                $utf8 = New-Object System.Text.UTF8Encoding $false
                [IO.File]::WriteAllText($destino, [string]$exportado.texto, $utf8)
                $gravadas = Test-Arquivo -Caminho $destino -LinhasEsperadas $linhas -NomeEsperado $mod.Arquivo -Slug $mod.Slug
                Write-Log ("{0}: OK {1} linhas em {2}" -f $mod.Slug, $gravadas, $mod.Arquivo)
                $resumo += [pscustomobject]@{ Modalidade = $mod.Slug; Status = "OK"; Linhas = $gravadas; Arquivo = $mod.Arquivo; Detalhe = "Download integro" }
            }

            $idBrowser++
            [void](Send-Cdp -Ws $browserWs -Id $idBrowser -Metodo "Target.closeTarget" -Params @{ targetId = $alvo.targetId })
        } catch {
            Write-Log ("{0}: FALHA {1}" -f $mod.Slug, $_.Exception.Message) "ERRO"
            $resumo += [pscustomobject]@{ Modalidade = $mod.Slug; Status = "FALHA"; Linhas = 0; Arquivo = $mod.Arquivo; Detalhe = $_.Exception.Message }
        } finally {
            if ($pageWs) { try { $pageWs.Dispose() } catch {} }
        }
    }
} catch {
    Write-Log $_.Exception.Message "ERRO"
    $resumo += [pscustomobject]@{ Modalidade = "geral"; Status = "FALHA"; Linhas = 0; Arquivo = ""; Detalhe = $_.Exception.Message }
} finally {
    if ($browserWs) { try { $browserWs.Dispose() } catch {} }
    if ($edgeProc -and -not $edgeProc.HasExited) {
        try { Stop-Process -Id $edgeProc.Id -Force -ErrorAction SilentlyContinue } catch {}
    }
}

Write-Log "Resumo:"
$resumo | ForEach-Object { Write-Log ("  {0}: {1} linhas={2} {3}" -f $_.Modalidade, $_.Status, $_.Linhas, $_.Detalhe) }
$falhas = @($resumo | Where-Object { $_.Status -eq "FALHA" }).Count
Write-Log ("Fim. Falhas={0}. Log: {1}" -f $falhas, $script:ArquivoLog)
if ($falhas -gt 0) { exit 1 } else { exit 0 }
