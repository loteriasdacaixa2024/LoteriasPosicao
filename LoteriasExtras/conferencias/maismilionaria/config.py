"""
Configurações da Mais Milionária
"""
import os

# Configurações do Flask
FLASK_PORT = 5562
DEBUG = True

# Caminhos
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'data', 'maismilionaria.db')

# Regras do Jogo
MILIONARIA_MIN = 1
MILIONARIA_MAX = 50
MILIONARIA_DRAWS = 6

TREVO_MIN = 1
TREVO_MAX = 6
TREVO_DRAWS = 2

# Cores (Mais Milionária - Azul Histórico)
COLOR_PRIMARY = "#31357C"
COLOR_SECONDARY = "#3A3F92"
COLOR_ACCENT = "#dbdcf0"

# Valores Médios de Premiação (Fallback)
DEFAULT_PRIZES = {
    "6+2": 10000000.0,
    "6+1": 500000.0,
    "5+2": 10000.0,
    "5+1": 2000.0,
    "4+2": 1000.0,
    "4+1": 150.0,
    "3+2": 50.0,
    "3+1": 24.0,
    "2+2": 12.0,
    "2+1": 6.0
}
