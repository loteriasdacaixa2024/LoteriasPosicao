import requests
import sqlite3
import os
import json
import time
from config import DB_PATH, MEGA_MIN, MEGA_MAX, MEGA_DRAWS

# URL Oficial da API da Caixa para Mega-Sena
API_URL = "https://servicebus2.caixa.gov.br/portaldeloterias/api/megasena"

# Desabilitar avisos de SSL (opcional, dependendo do ambiente)
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def init_db():
    if not os.path.exists(os.path.dirname(DB_PATH)):
        os.makedirs(os.path.dirname(DB_PATH))
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Criar tabela de sorteios para Mega-Sena (6 bolas crescentes + 6 ordem sorteio)
    cols = ["concurso INTEGER PRIMARY KEY", "data_apuracao TEXT"]
    for i in range(1, 7):
        cols.append(f"bola{i} INTEGER")
    for i in range(1, 7):
        cols.append(f"ordem{i} INTEGER")
    
    cursor.execute(f"CREATE TABLE IF NOT EXISTS sorteios ({', '.join(cols)})")
    conn.commit()
    conn.close()

def fetch_contest(number=""):
    url = f"{API_URL}/{number}"
    try:
        response = requests.get(url, verify=False, timeout=10)
        if response.status_code == 200:
            return response.json()
        return None
    except Exception as e:
        print(f"Erro ao buscar concurso {number}: {e}")
        return None

def sync():
    init_db()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Pegar o último concurso salvo
    cursor.execute("SELECT MAX(concurso) FROM sorteios")
    last_saved = cursor.fetchone()[0] or 0
    
    # Pegar o concurso atual na API
    current_data = fetch_contest()
    if not current_data:
        print("Não foi possível conectar à API da Caixa.")
        return
    
    latest_contest = current_data['numero']
    print(f"Sincronizando Mega-Sena: Último salvo: {last_saved} | Atual na API: {latest_contest}")
    
    if last_saved >= latest_contest:
        print("Banco de dados já está atualizado.")
        return

    # Sincronizar em massa
    for contest_num in range(last_saved + 1, latest_contest + 1):
        data = fetch_contest(contest_num)
        if not data:
            print(f"Falha ao obter concurso {contest_num}. Tentando novamente em 1s...")
            time.sleep(1)
            continue
        
        concurso = data['numero']
        data_fmt = data['dataApuracao']
        dezenas_crescente = [int(d) for d in data['listaDezenas']]
        dezenas_sorteio = [int(d) for d in data['dezenasSorteadasOrdemSorteio']]
        
        # Inserção
        placeholders = ", ".join(["?"] * (2 + 6 + 6))
        row = [concurso, data_fmt]
        row.extend(dezenas_crescente)
        row.extend(dezenas_sorteio)
        
        cursor.execute(f"INSERT OR REPLACE INTO sorteios VALUES ({placeholders})", row)
        
        if contest_num % 50 == 0:
            conn.commit()
            print(f"Progresso: {contest_num}/{latest_contest}...")
            
    conn.commit()
    conn.close()
    print("Sincronização Mega-Sena concluída!")

if __name__ == "__main__":
    sync()
