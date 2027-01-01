import json
with open('config_modalidades.json', 'r') as f:
    config = json.load(f)
md = config.get('megasena', {})
print('Config Mega-Sena:')
print('  preco_simples:', md.get('preco_simples'))
print('  atualizado_em:', md.get('atualizado_em'))
print('  preco_bolao:', md.get('preco_bolao'))