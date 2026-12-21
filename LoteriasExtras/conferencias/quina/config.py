# Configurações do Projeto LotoCheck - Quina
# Versão: 1.0.0
# Descrição: Aplicação de conferência de apostas da Quina

import os

# Diretório base
BASE_DIR = os.path.dirname(__file__)

# Configurações do Flask
FLASK_HOST = '0.0.0.0'
FLASK_PORT = 5557
FLASK_DEBUG = False

# Caminho do banco de dados (sorteios e elite no mesmo arquivo)
DB_PATH = os.path.join(BASE_DIR, 'data', 'quina.db')

# Configurações da Quina
QUINA_MIN = 1
QUINA_MAX = 80
QUINA_DRAWS = 5
QUINA_MIN_HITS_TO_WIN = 2

# Valores padrão de prêmios (em reais)
DEFAULT_PRIZES = {
    2: 5.63,      # Duque
    3: 150.32,    # Terno
    4: 14600.08,  # Quadra
    5: 2200000.00 # Quina
}

# Configurações de cache
CACHE_FILE = 'data/sorteios_cache.json'
CACHE_DURATION_HOURS = 24

# Configurações de API
USE_MOCK_DATA = False