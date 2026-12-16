# Conferir resultados — Super Sete (porta 5160).
# central -> modalidade -> Concursos -> último disponível -> Processar -> Análise de Variância.
# A central (8083) e Super Sete (5160) precisam já estar no ar.
$ErrorActionPreference = 'Stop'

if ([Threading.Thread]::CurrentThread.GetApartmentState() -ne 'STA') {
    $hostPath = (Get-Process -Id $PID).Path
    $filho = Start-Process -FilePath $hostPath -ArgumentList @('-NoProfile', '-STA', '-File', $PSCommandPath) -Wait -PassThru
    exit $filho.ExitCode
}

$Conf = @{
    Nome       = 'Super Sete'
    DataId     = 'supersete'
    PortaApp   = 5160
    PortaCdp   = 9342
    PerfilSlug = 'supersete'
    BuscaTexto = @('super sete', 'supersete')
}

. (Join-Path $PSScriptRoot 'ConferirResultados_Core.ps1')