# Conferir resultados — Timemania (porta 5159).
# central -> modalidade -> Concursos -> último disponível -> Processar -> Análise de Variância.
# A central (8083) e Timemania (5159) precisam já estar no ar.
$ErrorActionPreference = 'Stop'

if ([Threading.Thread]::CurrentThread.GetApartmentState() -ne 'STA') {
    $hostPath = (Get-Process -Id $PID).Path
    $filho = Start-Process -FilePath $hostPath -ArgumentList @('-NoProfile', '-STA', '-File', $PSCommandPath) -Wait -PassThru
    exit $filho.ExitCode
}

$Conf = @{
    Nome       = 'Timemania'
    DataId     = 'timemania'
    PortaApp   = 5159
    PortaCdp   = 9341
    PerfilSlug = 'timemania'
    BuscaTexto = @('timemania')
}

. (Join-Path $PSScriptRoot 'ConferirResultados_Core.ps1')