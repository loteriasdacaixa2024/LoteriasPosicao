import pandas as pd
import numpy as np
import sqlite3
import os
from config import DB_PATH, DEFAULT_PRIZES

class DataProcessor:
    def __init__(self):
        self.df_sorteios = None
        self.load_data()

    def load_data(self):
        if not os.path.exists(DB_PATH): return
        conn = sqlite3.connect(DB_PATH)
        # Verifica se a tabela sorteios existe antes de ler
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='sorteios'")
        if cursor.fetchone():
            self.df_sorteios = pd.read_sql_query("SELECT * FROM sorteios ORDER BY concurso DESC", conn)
        conn.close()

    def conferir_aposta(self, numeros_aposta, time_aposta):
        if self.df_sorteios is None or self.df_sorteios.empty:
            return {"erro": "Sincronize os dados primeiro."}

        num_set = set(numeros_aposta)
        results = []
        total_ganho = 0.0
        
        dist_acertos = {str(h): 0 for h in range(8)}
        dist_acertos["TIME"] = 0
        
        recorrencias = {str(h): [] for h in range(3, 8)}

        for _, row in self.df_sorteios.iterrows():
            dezenas_sorteadas = [row[f'bola{i}'] for i in range(1, 8)]
            time_sorteado = str(row['time_coracao']).strip().upper()
            
            hits = len(num_set.intersection(set(dezenas_sorteadas)))
            hit_team = (time_aposta.strip().upper() in time_sorteado)
            
            faixa_premio = 0.0
            if hits >= 3:
                faixa_premio += DEFAULT_PRIZES.get(str(hits), 0.0)
                dist_acertos[str(hits)] += 1
                recorrencias[str(hits)].append(int(row['concurso']))
            
            if hit_team:
                faixa_premio += DEFAULT_PRIZES.get("TIME", 0.0)
                dist_acertos["TIME"] += 1

            if faixa_premio > 0:
                total_ganho += faixa_premio
                results.append({
                    "concurso": int(row['concurso']),
                    "data": row['data_apuracao'],
                    "dezenas": dezenas_sorteadas,
                    "time": time_sorteado,
                    "hits": hits,
                    "hit_team": hit_team,
                    "premio": faixa_premio
                })

        stats = {
            "total_sorteios": len(self.df_sorteios),
            "total_premiacoes": len(results),
            "total_ganho": total_ganho,
            "distribuicao": dist_acertos,
            "intervalos": self._calc_intervalos(recorrencias)
        }

        return {"estatisticas": stats, "premiacoes": results[:300]}

    def _calc_intervalos(self, recorrencias):
        # Baseado em 3 ou 4 acertos para ter dados suficientes
        base = recorrencias.get("3", []) + recorrencias.get("4", [])
        base.sort(reverse=True)
        
        if len(base) < 2: return {"media": 0, "alvo": 0}
        
        diffs = [base[i] - base[i+1] for i in range(len(base)-1)]
        media = int(np.mean(diffs))
        last = base[0]
        atraso = int(self.df_sorteios['concurso'].max()) - last
        
        return {
            "min": int(np.min(diffs)),
            "media": media,
            "max": int(np.max(diffs)),
            "atraso": atraso,
            "proximo": last + media
        }
