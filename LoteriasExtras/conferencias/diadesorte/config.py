# Configurações do Projeto LotoCheck - Dia de Sorte
# Versão: 2.0.0
# Descrição: Aplicação de conferência de apostas do Dia de Sorte

# Configurações do Flask
FLASK_HOST = '0.0.0.0'
FLASK_PORT = 5556
FLASK_DEBUG = True

# Configurações do Dia de Sorte
DIADESORTE_MIN = 1
DIADESORTE_MAX = 31
DIADESORTE_DRAWS = 7
DIADESORTE_MIN_SELECT = 7
DIADESORTE_MAX_SELECT = 15
DIADESORTE_MIN_HITS_TO_WIN = 4

# Valores padrão de prêmios (em reais) 
DEFAULT_PRIZES = {
    'mes': 2.50, # Mês da Sorte
    4: 5.00,
    5: 25.00,
    6: 2500.00,
    7: 1500000.00
}

# Configurações de cache e DB
DB_PATH = 'data/diadesorte.db'
CACHE_FILE = 'data/diadesorte_cache.json'
CACHE_DURATION_HOURS = 24

# API Caixa
API_URL = "https://servicebus2.caixa.gov.br/portaldeloterias/api/diadesorte"

USE_MOCK_DATA = False # Usar API Real 
