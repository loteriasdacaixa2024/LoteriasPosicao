# Conferir resultados — Mega-Sena (porta 5156).
# central -> modalidade -> Concursos -> último disponível -> Processar -> Análise de Variância.
# A central (8083) e Mega-Sena (5156) precisam já estar no ar.
$ErrorActionPreference = 'Stop'

if ([Threading.Thread]::CurrentThread.GetApartmentState() -ne 'STA') {
    $hostPath = (Get-Process -Id $PID).Path
    $filho = Start-Process -FilePath $hostPath -ArgumentList @('-NoProfile', '-STA', '-File', $PSCommandPath) -Wait -PassThru
    exit $filho.ExitCode
}

$Conf = @{
    Nome       = 'Mega-Sena'
    DataId     = 'megasena'
    PortaApp   = 5156
    PortaCdp   = 9338
    PerfilSlug = 'megasena'
    BuscaTexto = @('mega-sena', 'megasena', 'mega sena')
}

. (Join-Path $PSScriptRoot 'ConferirResultados_Core.ps1')