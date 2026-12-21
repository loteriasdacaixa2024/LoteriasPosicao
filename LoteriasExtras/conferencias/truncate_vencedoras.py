import os
import sqlite3

base_dir = r"d:\LoteriasExtras\conferencias"
modalidades = {
    "lotofacil": "lotofacil.db",
    "quina": "quina.db",
    "diadesorte": "diadesorte.db",
    "megasena": "megasena.db",
    "lotomania": "lotomania.db",
    "duplasena": "duplasena.db",
    "super7": "super7.db",
    "maismilionaria": "maismilionaria.db",
    "timemania": "timemania.db"
}

for mod, db_name in modalidades.items():
    db_path = os.path.join(base_dir, mod, 'data', db_name)
    if os.path.exists(db_path):
        try:
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            # verify table exists
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='vencedoras'")
            if cursor.fetchone():
                cursor.execute("DELETE FROM vencedoras")
                conn.commit()
                print(f"Limpou vencedoras de {mod}")
            else:
                print(f"Tabela vencedoras nao encontrada em {mod}")
            
            conn.close()
        except Exception as e:
            print(f"Erro ao limpar {mod}: {e}")
