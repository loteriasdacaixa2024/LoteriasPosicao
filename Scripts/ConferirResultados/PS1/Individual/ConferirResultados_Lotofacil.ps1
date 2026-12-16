# Conferir resultados — Lotofácil (porta 5152).
# central -> modalidade -> Concursos -> último disponível -> Processar -> Análise de Variância.
# A central (8083) e Lotofácil (5152) precisam já estar no ar.
$ErrorActionPreference = 'Stop'

if ([Threading.Thread]::CurrentThread.GetApartmentState() -ne 'STA') {
    $hostPath = (Get-Process -Id $PID).Path
    $filho = Start-Process -FilePath $hostPath -ArgumentList @('-NoProfile', '-STA', '-File', $PSCommandPath) -Wait -PassThru
    exit $filho.ExitCode
}

$Conf = @{
    Nome       = 'Lotofácil'
    DataId     = 'lotofacil'
    PortaApp   = 5152
    PortaCdp   = 9335
    PerfilSlug = 'lotofacil'
    BuscaTexto = @('lotofácil', 'lotofacil')
}

. (Join-Path $PSScriptRoot 'ConferirResultados_Core.ps1')