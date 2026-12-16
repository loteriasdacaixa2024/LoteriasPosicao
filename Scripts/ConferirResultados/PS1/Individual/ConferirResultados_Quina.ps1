# Conferir resultados — Quina (porta 5155).
# central -> modalidade -> Concursos -> último disponível -> Processar -> Análise de Variância.
# A central (8083) e Quina (5155) precisam já estar no ar.
$ErrorActionPreference = 'Stop'

if ([Threading.Thread]::CurrentThread.GetApartmentState() -ne 'STA') {
    $hostPath = (Get-Process -Id $PID).Path
    $filho = Start-Process -FilePath $hostPath -ArgumentList @('-NoProfile', '-STA', '-File', $PSCommandPath) -Wait -PassThru
    exit $filho.ExitCode
}

$Conf = @{
    Nome       = 'Quina'
    DataId     = 'quina'
    PortaApp   = 5155
    PortaCdp   = 9337
    PerfilSlug = 'quina'
    BuscaTexto = @('quina')
}

. (Join-Path $PSScriptRoot 'ConferirResultados_Core.ps1')