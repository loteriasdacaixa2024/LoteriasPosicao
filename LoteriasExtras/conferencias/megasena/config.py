# Configurações Mega-Sena
import os

# Parâmetros da Modalidade
MEGA_MIN = 1
MEGA_MAX = 60
MEGA_DRAWS = 6
MEGA_MIN_HITS_TO_WIN = 4

# Flask Config
FLASK_PORT = 5558
DEBUG_MODE = True

# Database
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'data', 'megasena.db')

# Cores Mega-Sena
CORES = {
    "primary": "#1B9A67",
    "primary_dark": "#136c49",
    "primary_light": "#26d991"
}

# Premiações Default (Valores ilustrativos caso a API falhe em algum campo)
DEFAULT_PRIZES = {
    6: 5000000.0,
    5: 45000.0,
    4: 900.0
}

USE_MOCK_DATA = False
