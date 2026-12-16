# Conferir resultados — Dupla Sena (porta 5158).
# central -> modalidade -> Concursos -> último disponível -> Processar -> Análise de Variância.
# A central (8083) e Dupla Sena (5158) precisam já estar no ar.
$ErrorActionPreference = 'Stop'

if ([Threading.Thread]::CurrentThread.GetApartmentState() -ne 'STA') {
    $hostPath = (Get-Process -Id $PID).Path
    $filho = Start-Process -FilePath $hostPath -ArgumentList @('-NoProfile', '-STA', '-File', $PSCommandPath) -Wait -PassThru
    exit $filho.ExitCode
}

$Conf = @{
    Nome       = 'Dupla Sena'
    DataId     = 'duplasena'
    PortaApp   = 5158
    PortaCdp   = 9340
    PerfilSlug = 'duplasena'
    BuscaTexto = @('dupla sena', 'duplasena')
}

. (Join-Path $PSScriptRoot 'ConferirResultados_Core.ps1')