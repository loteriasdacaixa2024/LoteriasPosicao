# Abre um gerador por vez. Nao grava arquivo.
# Enter abre a proxima rota. Digite fim para parar.
$ErrorActionPreference = 'Stop'
$base = 'http://127.0.0.1:5153'
$rotas = @(
    @{ nome = 'Comportamento'; path = '/geradores-elite/comportamento-apostas/' }
    @{ nome = 'Repetição'; path = '/geradores-elite/repeticao-apostas/' }
    @{ nome = 'Sniper'; path = '/geradores-elite/apostas-inteligentes/' }
    @{ nome = 'Ciclo'; path = '/geradores-elite/ciclo-apostas/' }
    @{ nome = 'Estatísticas'; path = '/geradores-elite/estatisticas-ciclo/' }
    @{ nome = 'Estatísticas 2a1'; path = '/geradores-elite/estatisticas-ciclo/?aba=2a1' }
    @{ nome = 'Gaps e Régua'; path = '/geradores-elite/gaps-ciclo-apostas/' }
    @{ nome = 'Resumo Geral'; path = '/geradores-elite/resumo-geral-apostas/' }
    @{ nome = 'Por Posição'; path = '/geradores-elite/gerador-por-posicao/' }
    @{ nome = 'Concentração'; path = '/geradores-elite/gerador-concentracao/' }
    @{ nome = 'Escolha/Tubular'; path = '/geradores-elite/escolha-tubular-apostas/' }
    @{ nome = 'Engine Final'; path = '/geradores-elite/engine-final/' }
    @{ nome = 'Pro / GC'; path = '/geradores-elite/gerador-gc/' }
    @{ nome = 'Elite'; path = '/geradores-elite/gerador-elite/' }
    @{ nome = 'Dígitos'; path = '/geradores-elite/gerador-digitos-inteligente/' }
    @{ nome = 'Construtor'; path = '/geradores-elite/construtor-construcoes/' }
)

for ($i = 0; $i -lt $rotas.Count; $i++) {
    $rota = $rotas[$i]
    $url = $base + $rota.path
    Write-Host ("{0}/{1}  {2}" -f ($i + 1), $rotas.Count, $rota.nome)
    Write-Host $url
    Start-Process $url
    if ($i -lt ($rotas.Count - 1)) {
        $resp = Read-Host 'Enter abre a proxima. fim para parar'
        if ($resp -eq 'fim') { break }
    }
}
Write-Host 'Fim.'
