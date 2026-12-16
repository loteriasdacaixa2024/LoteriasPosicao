# Conferir resultados — Lotomania (porta 5154).
# central -> modalidade -> Concursos -> último disponível -> Processar -> Análise de Variância.
# A central (8083) e Lotomania (5154) precisam já estar no ar.
$ErrorActionPreference = 'Stop'

if ([Threading.Thread]::CurrentThread.GetApartmentState() -ne 'STA') {
    $hostPath = (Get-Process -Id $PID).Path
    $filho = Start-Process -FilePath $hostPath -ArgumentList @('-NoProfile', '-STA', '-File', $PSCommandPath) -Wait -PassThru
    exit $filho.ExitCode
}

$Conf = @{
    Nome       = 'Lotomania'
    DataId     = 'lotomania'
    PortaApp   = 5154
    PortaCdp   = 9336
    PerfilSlug = 'lotomania'
    BuscaTexto = @('lotomania')
}

. (Join-Path $PSScriptRoot 'ConferirResultados_Core.ps1')