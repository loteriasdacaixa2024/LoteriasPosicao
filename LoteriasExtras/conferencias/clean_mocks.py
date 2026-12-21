import os
import sqlite3
import sys

base_dir = r"d:\LoteriasExtras\conferencias"
modalidades = {
    "lotofacil": {"db": "lotofacil.db", "keys": [14, 15]},
    "quina": {"db": "quina.db", "keys": [4, 5]},
    "diadesorte": {"db": "diadesorte.db", "keys": [6, 7]},
    "megasena": {"db": "megasena.db", "keys": [5, 6]},
    "lotomania": {"db": "lotomania.db", "keys": [19, 20, 0]},
    "duplasena": {"db": "duplasena.db", "keys": [5, 6]},
    "super7": {"db": "super7.db", "keys": [6, 7]},
    "maismilionaria": {"db": "maismilionaria.db", "keys": []}, # Might be complex to generalize
    "timemania": {"db": "timemania.db", "keys": [6, 7]}
}

for mod, info in modalidades.items():
    mod_path = os.path.join(base_dir, mod)
    if not os.path.exists(mod_path):
        continue
    
    sys.path.insert(0, mod_path)
    try:
        from data_processor import processor
    except ImportError:
        sys.path.pop(0)
        continue
    
    db_path = os.path.join(mod_path, 'data', info["db"])
    if not os.path.exists(db_path):
        sys.path.pop(0)
        continue
        
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Check if vencedoras exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='vencedoras'")
        if not cursor.fetchone():
            conn.close()
            sys.path.pop(0)
            continue
            
        cursor.execute("SELECT * FROM vencedoras")
        rows = cursor.fetchall()
        
        sorteios = processor.load_draws()
        
        to_delete = []
        for row in rows:
            numeros_str = row['numeros']
            if mod == "super7":
                # Super7 is list of lists
                try:
                    import json
                    numeros = json.loads(numeros_str)
                except:
                    numeros = [[int(x)] for x in numeros_str.split(',')]
            else:
                numeros = [int(n) for n in numeros_str.split(',')]
            
            # evaluate
            try:
                if mod == "diadesorte":
                    res = processor.check_bet(numeros, "Janeiro", sorteios)
                elif mod == "maismilionaria":
                    # skip maismilionaria for now if complex
                    continue
                else:
                    res = processor.check_bet(numeros, sorteios)
                
                is_real_elite = False
                distr = res['estatisticas']['distribuicao_acertos']
                
                for k in info["keys"]:
                    if distr.get(k, 0) > 0 or distr.get(str(k), 0) > 0:
                        is_real_elite = True
                        break
                        
                if not is_real_elite:
                    to_delete.append(row['id'])
            except Exception as e:
                print(f"Erro analisando aposta {numeros} em {mod}: {e}")
                to_delete.append(row['id']) # invalid bet
                
        if to_delete:
            cursor.executemany("DELETE FROM vencedoras WHERE id = ?", [(idx,) for idx in to_delete])
            conn.commit()
            print(f"✅ {mod.upper()}: Removidas {len(to_delete)} apostas falsas do Elite!")
        else:
            print(f"✔️ {mod.upper()}: Nenhuma aposta falsa encontrada.")
            
        conn.close()
    except Exception as e:
        print(f"Erro processando {mod}: {e}")
    finally:
        sys.path.pop(0)
