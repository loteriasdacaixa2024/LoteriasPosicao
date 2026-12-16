# Conferir resultados — Dia de Sorte (porta 5153).
# central -> modalidade -> Concursos -> último disponível -> Processar -> Análise de Variância.
# A central (8083) e Dia de Sorte (5153) precisam já estar no ar.
$ErrorActionPreference = 'Stop'

if ([Threading.Thread]::CurrentThread.GetApartmentState() -ne 'STA') {
    $hostPath = (Get-Process -Id $PID).Path
    $filho = Start-Process -FilePath $hostPath -ArgumentList @('-NoProfile', '-STA', '-File', $PSCommandPath) -Wait -PassThru
    exit $filho.ExitCode
}

$Conf = @{
    Nome       = 'Dia de Sorte'
    DataId     = 'diadesorte'
    PortaApp   = 5153
    PortaCdp   = 9334
    PerfilSlug = 'diadesorte'
    BuscaTexto = @('dia de sorte', 'diadesorte')
}

. (Join-Path $PSScriptRoot 'ConferirResultados_Core.ps1')