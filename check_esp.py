import sys
sys.path.insert(0, r'D:\Loterias\LP-LoteriasPosicao\_shared')
from services.caixa_api.ultimo_concurso import buscar_status_caixa

st = buscar_status_caixa('megasena', timeout=30)
print('Type of especiais:', type(st['especiais']))
print('Especiais:', st['especiais'])
for esp in st['especiais']:
    print(esp)