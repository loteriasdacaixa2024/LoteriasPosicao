import requests
import sqlite3
import os
import sys
import json
import time

# Desabilitar avisos de SSL não verificado
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

from config import DB_PATH, MILIONARIA_MIN, MILIONARIA_MAX, MILIONARIA_DRAWS, TREVO_MIN, TREVO_MAX, TREVO_DRAWS

API_URL = "https://servicebus2.caixa.gov.br/portaldeloterias/api/maismilionaria"

def init_db():
    if not os.path.exists('data'):
        os.makedirs('data')
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Colunas para sorteios: concurso, data, 6 bolas (crescente), 6 ordens, 2 trevos
    columns = [
        "concurso INTEGER PRIMARY KEY",
        "data_apuracao TEXT"
    ]
    
    # Dezenas crescentes (1-6)
    for i in range(1, 7):
        columns.append(f"bola{i} INTEGER")
    
    # Ordem de sorteio (1-6)
    for i in range(1, 7):
        columns.append(f"ordem{i} INTEGER")
        
    # Trevos (1-2)
    for i in range(1, 3):
        columns.append(f"trevo{i} INTEGER")
        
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
    print("Iniciando sincronização da Mais Milionária...")
    
    latest_api_data = fetch_contest()
    if not latest_api_data:
        print("Não foi possível acessar a API.")
        return
    
    last_num = latest_api_data['numero']
    existing = get_existing_contests()
    
    to_fetch = [n for n in range(1, last_num + 1) if n not in existing]
    if not to_fetch:
        print("Banco de dados atualizado.")
        return

    print(f"Sincronizando {len(to_fetch)} concursos...")
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    count = 0
    for n in to_fetch:
        data = fetch_contest(n)
        if not data: continue
            
        concurso = data['numero']
        data_fmt = data['dataApuracao']
        
        # 6 dezenas
        lista_dezenas = [int(d) for d in data['listaDezenas']]
        ordem_dezenas = [int(d) for d in data['dezenasSorteadasOrdemSorteio'][:6]]
        
        # 2 trevos
        trevos = [int(t) for t in data['trevosSorteados']]
        
        row = [concurso, data_fmt]
        row.extend(lista_dezenas)
        row.extend(ordem_dezenas)
        row.extend(trevos)
        
        placeholders = ",".join(["?"] * len(row))
        cursor.execute(f"INSERT OR REPLACE INTO sorteios VALUES ({placeholders})", row)
        
        count += 1
        sys.stdout.write(f"\rProcessando: {concurso}/{last_num}")
        sys.stdout.flush()
        
        if count % 20 == 0: conn.commit()

    conn.commit()
    conn.close()
    print(f"\nConcluído! {count} concursos inseridos.")

if __name__ == "__main__":
    sync()
