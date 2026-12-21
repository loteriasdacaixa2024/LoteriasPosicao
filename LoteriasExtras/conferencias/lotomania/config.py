# Configurações Lotomania
import os

# Parâmetros da Modalidade (00 a 99)
LOTOMANIA_MIN = 0
LOTOMANIA_MAX = 99
LOTOMANIA_DRAWS = 20 # Dezenas sorteadas
LOTOMANIA_BET_SIZE = 50 # Dezenas por aposta

# Flask Config
FLASK_PORT = 5559
DEBUG_MODE = True

# Database
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'data', 'lotomania.db')

# Cores Lotomania
CORES = {
    "primary": "#E68527",
    "primary_dark": "#894d10",
    "primary_light": "#f4cca4"
}

# Faixas de premiação
PRIZE_RANGES = [20, 19, 18, 17, 16, 15, 0]

# Premiações Default (Simuladas)
DEFAULT_PRIZES = {
    20: 1000000.0,
    19: 50000.0,
    18: 2000.0,
    17: 200.0,
    16: 40.0,
    15: 10.0,
    0: 100000.0
}

USE_MOCK_DATA = False
