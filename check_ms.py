import sys
sys.path.insert(0, r'.\_shared')
sys.path.insert(0, r'AnalisePorPosicao--DiaDeSorte-Only')
from services.caixa_api.ultimo_concurso import buscar_status_caixa

st = buscar_status_caixa('megasena', timeout=30)
print('Status da Mega-Sena:')
for k, v in st.items():
    if k != 'especiais':
        print(k, v)
print()
print('Especiais:', st['especiais'])