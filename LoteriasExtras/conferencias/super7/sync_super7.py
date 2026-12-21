import requests
import sqlite3
import os
import sys
import time

# Desabilitar avisos de SSL não verificado
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

DB_PATH = os.path.join('data', 'super7.db')
API_URLS = [
    "https://servicebus3.caixa.gov.br/portaldeloterias/api/supersete",
    "https://servicebus2.caixa.gov.br/portaldeloterias/api/supersete",
]

def init_db():
    if not os.path.exists('data'):
        os.makedirs('data')
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Tabela de sorteios
    # No Super Sete, a listaDezenas tem 7 números (um por coluna)
    columns = [
        "concurso INTEGER PRIMARY KEY",
        "data_apuracao TEXT"
    ]
    
    # Adicionar colunas para as 7 colunas (dezenas)
    for i in range(1, 8):
        columns.append(f"col{i} INTEGER")
        
    cursor.execute(f"CREATE TABLE IF NOT EXISTS sorteios ({', '.join(columns)})")
    
    # Tabela de vencedoras (para salvar apostas de elite)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS vencedoras (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numeros TEXT NOT NULL,
            acertos_6 INTEGER DEFAULT 0,
            acertos_7 INTEGER DEFAULT 0,
            total_ganho REAL DEFAULT 0,
            data_registro DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    conn.commit()
    conn.close()

def fetch_contest(concurso=None):
    last_error = None
    for base in API_URLS:
        url = base if concurso is None else f"{base}/{concurso}"
        for tentativa in range(1, 6):
            try:
                response = requests.get(url, verify=False, timeout=15)
                if response.status_code == 200:
                    return response.json()
                print(f"API Super Sete {url} status={response.status_code} tentativa={tentativa}")
                last_error = f"status {response.status_code}"
                if response.status_code == 429:
                    espera = min(30, 2 ** tentativa)
                    print(f"Limite da API; aguardando {espera}s")
                    time.sleep(espera)
                    continue
                break
            except Exception as e:
                last_error = e
                print(f"\nErro ao buscar concurso {concurso} em {url}: {e}")
                time.sleep(2)
    if last_error:
        print(f"Falha final ao buscar concurso {concurso}: {last_error}")
    return None

def get_existing_contests():
    if not os.path.exists(DB_PATH):
        return set()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT concurso FROM sorteios")
        results = {row[0] for row in cursor.fetchall()}
    except:
        results = set()
    conn.close()
    return results

def sync():
    init_db()
    
    print("Iniciando sincronização Super Sete...")
    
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
        
        # Super Sete: listaDezenas tem os números das 7 colunas
        dezenas = [int(d) for d in data['listaDezenas']]
        
        row = [concurso, data_fmt]
        row.extend(dezenas)
        
        placeholders = ",".join(["?"] * len(row))
        cursor.execute(f"INSERT OR REPLACE INTO sorteios VALUES ({placeholders})", row)
        
        count += 1
        sys.stdout.write(f"\rInserindo concurso: {concurso} / {last_num} [{data_fmt}]")
        sys.stdout.flush()
        time.sleep(0.4)

        if count % 50 == 0:
            conn.commit()

    conn.commit()
    conn.close()
    print(f"\nSincronização concluída! {count} novos concursos inseridos.")

if __name__ == "__main__":
    sync()
