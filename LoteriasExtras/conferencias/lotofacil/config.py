# Configurações do Projeto LotoCheck
# Versão: 1.0.0
# Descrição: Aplicação de conferência de apostas da Lotofácil

# Configurações do Flask
FLASK_HOST = '0.0.0.0'
FLASK_PORT = 5555
FLASK_DEBUG = False

# Configurações da Lotofácil
LOTOFACIL_MIN = 1
LOTOFACIL_MAX = 25
LOTOFACIL_DRAWS = 15
LOTOFACIL_MIN_HITS_TO_WIN = 11

# Valores padrão de prêmios (em reais) - Lotofácil (Valores fixos atuais)
DEFAULT_PRIZES = {
    11: 6.00,
    12: 12.00,
    13: 30.00,
    14: 1500.00, # Valor variável, aproximado
    15: 2000000.00 # Valor variável, aproximado
}

# Configurações de cache
CACHE_FILE = 'data/sorteios_cache.json'
CACHE_DURATION_HOURS = 24

# Configurações de API
# Você pode usar diferentes fontes de dados:
# - API oficial da Caixa (quando disponível)
# - Arquivos locais (Padrões-Lotofacil.txt, Campos-Lotofácil.txt)
# - Dados mockados para teste

USE_MOCK_DATA = False  # Mude para False quando tiver os arquivos reais
