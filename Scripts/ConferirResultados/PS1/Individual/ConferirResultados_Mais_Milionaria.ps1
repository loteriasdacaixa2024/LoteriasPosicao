# Conferir resultados — +Milionária (porta 5157).
# central -> modalidade -> Concursos -> último disponível -> Processar -> Análise de Variância.
# A central (8083) e +Milionária (5157) precisam já estar no ar.
$ErrorActionPreference = 'Stop'

if ([Threading.Thread]::CurrentThread.GetApartmentState() -ne 'STA') {
    $hostPath = (Get-Process -Id $PID).Path
    $filho = Start-Process -FilePath $hostPath -ArgumentList @('-NoProfile', '-STA', '-File', $PSCommandPath) -Wait -PassThru
    exit $filho.ExitCode
}

$Conf = @{
    Nome       = '+Milionária'
    DataId     = 'maismilionaria'
    PortaApp   = 5157
    PortaCdp   = 9339
    PerfilSlug = 'maismilionaria'
    BuscaTexto = @('+milionária', 'milionária', 'maismilionaria', 'mais milionaria')
}

. (Join-Path $PSScriptRoot 'ConferirResultados_Core.ps1')