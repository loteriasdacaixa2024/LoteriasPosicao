"""
Configurações da Dupla Sena
"""
import os

# Configurações do Flask
FLASK_PORT = 5561
DEBUG = True

# Caminhos
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'data', 'duplasena.db')

# Regras do Jogo
# Na Dupla Sena, o jogador escolhe de 6 a 15 números entre 1 e 50.
# Cada concurso tem dois sorteios independentes de 6 dezenas.
DUPLA_MIN = 1
DUPLA_MAX = 50
DUPLA_DRAWS = 6

# Cores (Dupla Sena - Vinho/Borgonha)
# Principal: #BA184A
COLOR_PRIMARY = "#BA184A"
COLOR_PRIMARY_DARK = "#871237"
COLOR_SECONDARY = "#f3a5be"
COLOR_ACCENT = "#fce8ef"

# Valores de Premiação (Média histórico aproximada por faixa)
# Dupla Sena premia 3, 4, 5 e 6 acertos em ambos os sorteios.
DEFAULT_PRIZES = {
    "1_6": 5000000.0,
    "1_5": 5000.0,
    "1_4": 150.0,
    "1_3": 3.00,
    "2_6": 200000.0,
    "2_5": 4000.0,
    "2_4": 120.0,
    "2_3": 2.50
}
