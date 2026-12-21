import requests
import sqlite3
import os
import sys

# Desabilitar avisos de SSL não verificado
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

DB_PATH = os.path.join('data', 'quina.db')
API_URL = "https://servicebus2.caixa.gov.br/portaldeloterias/api/quina"

def init_db():
    if not os.path.exists('data'):
        os.makedirs('data')
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Criar tabela com colunas para cada posição (1-5 para Quina)
    columns = [
        "concurso INTEGER PRIMARY KEY",
        "data_apuracao TEXT"
    ]
    
    # Adicionar colunas para dezenas (crescente)
    for i in range(1, 6):
        columns.append(f"bola{i} INTEGER")
        
    # Adicionar colunas para ordem de sorteio
    for i in range(1, 6):
        columns.append(f"ordem{i} INTEGER")
        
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
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT concurso FROM sorteios")
    results = {row[0] for row in cursor.fetchall()}
    conn.close()
    return results

def sync():
    init_db()
    
    print("Iniciando sincronização da Quina com a API da Caixa...")
    
    latest_api_data = fetch_contest()
    if not latest_api_data:
        print("Não foi possível acessar a API.")
        return
    
    last_num = latest_api_data['numero']
    existing = get_existing_contests()
    
    print(f"Último concurso na API: {last_num}")
    print(f"Total no banco: {len(existing)}")
    
    to_fetch = [n for n in range(1, last_num + 1) if n not in existing]
    
    if not to_fetch:
        print("Banco de dados já está atualizado.")
        return

    print(f"Faltam {len(to_fetch)} concursos para sincronizar.")

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    count = 0
    for n in to_fetch:
        data = fetch_contest(n)
        if not data:
            print(f"\nFalha ao obter concurso {n}. Pulando...")
            continue
            
        concurso = data['numero']
        data_fmt = data['dataApuracao']
        dezenas_crescente = [int(d) for d in data['listaDezenas']]
        dezenas_sorteio = [int(d) for d in data['dezenasSorteadasOrdemSorteio']]
        
        row = [concurso, data_fmt]
        row.extend(dezenas_crescente)
        row.extend(dezenas_sorteio)
        
        placeholders = ",".join(["?"] * len(row))
        cursor.execute(f"INSERT OR REPLACE INTO sorteios VALUES ({placeholders})", row)
        
        count += 1
        sys.stdout.write(f"\rInserindo concurso: {concurso} / {last_num} [{data_fmt}]")
        sys.stdout.flush()
        
        if count % 50 == 0:
            conn.commit()

    conn.commit()
    conn.close()
    print(f"\nSincronização concluída! {count} novos concursos inseridos.")

if __name__ == "__main__":
    sync()
