import requests
import sqlite3
import os
import sys
import time

# Desabilitar avisos de SSL não verificado
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

from config import DB_PATH, TIMEMANIA_MIN, TIMEMANIA_MAX, TIMEMANIA_DRAWS

API_URL = "https://servicebus2.caixa.gov.br/portaldeloterias/api/timemania"

def init_db():
    if not os.path.exists('data'):
        os.makedirs('data')
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # concurso, data, 7 dezenas crescentes, 7 dezenas sorteio, time do coração
    columns = [
        "concurso INTEGER PRIMARY KEY",
        "data_apuracao TEXT"
    ]
    
    for i in range(1, 8):
        columns.append(f"bola{i} INTEGER")
    for i in range(1, 8):
        columns.append(f"ordem{i} INTEGER")
    
    columns.append("time_coracao TEXT")
    
    cursor.execute(f"CREATE TABLE IF NOT EXISTS sorteios ({', '.join(columns)})")
    conn.commit()
    conn.close()

def fetch_contest(concurso=None):
    url = API_URL if concurso is None else f"{API_URL}/{concurso}"
    try:
        response = requests.get(url, verify=False, timeout=15)
        if response.status_code == 200:
            return response.json()
    except Exception as e:
        print(f"\nErro ao buscar concurso {concurso}: {e}")
    return None

def get_existing_contests():
    if not os.path.exists(DB_PATH): return set()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT concurso FROM sorteios")
    results = {row[0] for row in cursor.fetchall()}
    conn.close()
    return results

def sync():
    init_db()
    
    latest_api_data = fetch_contest()
    if not latest_api_data:
        print("API fora do ar.")
        return
    
    last_num = latest_api_data['numero']
    existing = get_existing_contests()
    
    to_fetch = [n for n in range(1, last_num + 1) if n not in existing]
    if not to_fetch:
        print("Timemania atualizada.")
        return

    print(f"Sincronizando {len(to_fetch)} concursos da Timemania...")
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    count = 0
    for n in to_fetch:
        data = fetch_contest(n)
        if not data: continue
            
        concurso = data['numero']
        data_fmt = data['dataApuracao']
        
        dezenas_crescente = [int(d) for d in data['listaDezenas']]
        dezenas_sorteio = [int(d) for d in data['dezenasSorteadasOrdemSorteio']]
        
        # Garante que temos 7 dezenas (API as vezes retorna inconsistente)
        if len(dezenas_crescente) < 7: continue
        
        time_coracao = data.get('nomeTimeCoracaoMesSorte', '').strip()
        
        row = [concurso, data_fmt]
        row.extend(dezenas_crescente[:7])
        row.extend(dezenas_sorteio[:7])
        row.append(time_coracao)
        
        placeholders = ",".join(["?"] * len(row))
        cursor.execute(f"INSERT OR REPLACE INTO sorteios VALUES ({placeholders})", row)
        
        count += 1
        sys.stdout.write(f"\rProcessando: {concurso}/{last_num} [{time_coracao}]")
        sys.stdout.flush()
        
        if count % 50 == 0: conn.commit()

    conn.commit()
    conn.close()
    print(f"\nFinalizado! {count} concursos inseridos.")

if __name__ == "__main__":
    sync()
