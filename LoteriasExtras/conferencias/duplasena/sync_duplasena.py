import requests
import sqlite3
import os
import sys
import time

# Desabilitar avisos de SSL
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

from config import DB_PATH

API_URL = "https://servicebus2.caixa.gov.br/portaldeloterias/api/duplasena"

def init_db():
    if not os.path.exists(os.path.dirname(DB_PATH)):
        os.makedirs(os.path.dirname(DB_PATH))
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Armazenamos os 2 sorteios + ordem de sorteio
    # sorteio1_bola1..6, sorteio1_ordem1..6
    # sorteio2_bola1..6, sorteio2_ordem1..6
    cols = [
        "concurso INTEGER PRIMARY KEY",
        "data_apuracao TEXT"
    ]
    
    # 1º Sorteio
    for i in range(1, 7): cols.append(f"s1_bola{i} INTEGER")
    for i in range(1, 7): cols.append(f"s1_ordem{i} INTEGER")
    
    # 2º Sorteio
    for i in range(1, 7): cols.append(f"s2_bola{i} INTEGER")
    for i in range(1, 7): cols.append(f"s2_ordem{i} INTEGER")
    
    cursor.execute(f"CREATE TABLE IF NOT EXISTS sorteios ({', '.join(cols)})")
    conn.commit()
    conn.close()

def fetch_contest(concurso=None, retries=3):
    url = API_URL if concurso is None else f"{API_URL}/{concurso}"
    for attempt in range(retries):
        try:
            response = requests.get(url, verify=False, timeout=30)
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 404:
                return None
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(2) # Espera 2 segundos antes de tentar de novo
                continue
            print(f"\nErro fatal concurso {concurso} após {retries} tentativas: {e}")
    return None

def sync():
    init_db()
    latest = fetch_contest()
    if not latest: return
    
    last_num = latest['numero']
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT concurso FROM sorteios")
    existing = {row[0] for row in cursor.fetchall()}
    
    to_fetch = [n for n in range(1, last_num + 1) if n not in existing]
    
    if not to_fetch:
        print("Dupla Sena já está atualizada.")
        conn.close()
        return

    print(f"Sincronizando {len(to_fetch)} concursos da Dupla Sena...")
    
    for n in to_fetch:
        data = fetch_contest(n)
        if not data: continue
        
        # Primeiro Sorteio (listaDezenas)
        s1_crescente = [int(x) for x in data.get('listaDezenas', [])]
        s1_ordem = [int(x) for x in data.get('dezenasSorteadasOrdemSorteio', [])[:6]]
        
        # Segundo Sorteio (listaDezenasSegundoSorteio)
        s2_crescente = [int(x) for x in data.get('listaDezenasSegundoSorteio', [])]
        s2_ordem = [int(x) for x in data.get('dezenasSorteadasOrdemSorteio', [])[6:12]]
        
        if not s1_crescente or not s2_crescente: continue
        
        row = [data['numero'], data['dataApuracao']]
        row.extend(s1_crescente[:6])
        row.extend(s1_ordem[:6])
        row.extend(s2_crescente[:6])
        row.extend(s2_ordem[:6])
        
        placeholders = ",".join(["?"] * len(row))
        cursor.execute(f"INSERT OR REPLACE INTO sorteios VALUES ({placeholders})", row)
        
        if n % 50 == 0: 
            conn.commit()
            sys.stdout.write(f"\rProgresso: {n}/{last_num}")
            sys.stdout.flush()

    conn.commit()
    conn.close()
    print(f"\nSincronização concluída: {last_num} concursos.")

if __name__ == "__main__":
    sync()
