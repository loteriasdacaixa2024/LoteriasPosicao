# Configurações do Projeto LotoCheck - Super Sete
# Versão: 1.0.0
# Descrição: Aplicação de conferência de apostas da Super Sete

# Configurações do Flask
FLASK_HOST = '0.0.0.0'
FLASK_PORT = 5563
FLASK_DEBUG = False

# Configurações da Super Sete
SUPER7_MIN = 0
SUPER7_MAX = 9
SUPER7_COLUMNS = 7
SUPER7_MIN_HITS_TO_WIN = 3

# Valores padrão de prêmios (em reais) - Super Sete (Valores aproximados)
DEFAULT_PRIZES = {
    3: 5.00,  # Valor fixo
    4: 70.00,
    5: 1000.00,
    6: 15000.00,
    7: 5000000.00
}

# Configurações de cache
CACHE_FILE = 'data/sorteios_cache.json'
CACHE_DURATION_HOURS = 24

# Configurações de API
API_URL = "https://servicebus3.caixa.gov.br/portaldeloterias/api/supersete"

USE_MOCK_DATA = False
