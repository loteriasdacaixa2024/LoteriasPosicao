import os
import sqlite3
import sys

# Remove Unicode characters for Windows compatibility
def safe_print(msg):
    print(msg)

base_dir = r"d:\LoteriasExtras\conferencias"

def clean_lotofacil():
    mod_path = os.path.join(base_dir, 'lotofacil')
    sys.path.insert(0, mod_path)
    from data_processor import processor
    db_path = os.path.join(mod_path, 'data', 'lotofacil.db')
    
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM vencedoras")
    rows = cursor.fetchall()
    sorteios = processor.load_draws()
    
    to_delete = []
    for row in rows:
        numeros = [int(n) for n in row['numeros'].split(',')]
        res = processor.check_bet(numeros, sorteios)
        dist = res['estatisticas']['distribuicao_acertos']
        if dist.get(14, 0) == 0 and dist.get(15, 0) == 0:
            to_delete.append(row['id'])
            
    if to_delete:
        cursor.executemany("DELETE FROM vencedoras WHERE id = ?", [(idx,) for idx in to_delete])
        conn.commit()
    safe_print(f"Lotofacil: {len(to_delete)} removed")
    conn.close()

if __name__ == '__main__':
    clean_lotofacil()

