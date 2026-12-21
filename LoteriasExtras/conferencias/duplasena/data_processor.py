import pandas as pd
import sqlite3
import os
import numpy as np
from config import DB_PATH, DEFAULT_PRIZES

class DataProcessor:
    def __init__(self):
        self.df = None
        self.load_data()

    def load_data(self):
        if not os.path.exists(DB_PATH): return
        conn = sqlite3.connect(DB_PATH)
        # Verifica se a tabela existe
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='sorteios'")
        if cursor.fetchone():
            self.df = pd.read_sql_query("SELECT * FROM sorteios ORDER BY concurso DESC", conn)
        conn.close()

    def check_bets(self, numeros, sorteio_idx=1):
        """
        Confeere aposta no sorteio especificado (1 ou 2)
        """
        if self.df is None or self.df.empty:
            return {"erro": "Banco de dados vazio. Sincronize antes."}

        nums_set = set(numeros)
        prefix = f"s{sorteio_idx}_bola"
        
        results = []
        total_ganho = 0.0
        distribuicao = {str(i): 0 for i in range(7)}
        
        # Para análise de intervalos, usamos acertos de 3 ou mais
        recorrencias = []

        for _, row in self.df.iterrows():
            dezenas_sorteadas = [row[f"{prefix}{i}"] for i in range(1, 7)]
            hits = len(nums_set.intersection(set(dezenas_sorteadas)))
            
            distribuicao[str(hits)] += 1
            
            premio_key = f"{sorteio_idx}_{hits}"
            premio_valor = DEFAULT_PRIZES.get(premio_key, 0.0)
            
            if hits >= 3:
                recorrencias.append(int(row['concurso']))
            
            if hits >= 3: # Mostramos apenas acima de 3 acertos
                total_ganho += premio_valor
                results.append({
                    "concurso": int(row['concurso']),
                    "data": row['data_apuracao'],
                    "dezenas": dezenas_sorteadas,
                    "hits": hits,
                    "premio": premio_valor,
                    "distancia": 0 # Calculado depois
                })

        # Calcular distancias entre acertos
        recorrencias.sort() # Ordem crescente para calcular gaps
        gap_stats = self._calculate_gaps(recorrencias)

        stats = {
            "total_sorteios": len(self.df),
            "total_premiacoes": len(results),
            "total_ganho": total_ganho,
            "percentual": (len(results) / len(self.df) * 100) if len(self.df)>0 else 0,
            "distribuicao": distribuicao,
            "intervalos": gap_stats
        }

        return {"estatisticas": stats, "premiacoes": results[:500]}

    def _calculate_gaps(self, concursos):
        if len(concursos) < 2:
            return {"min": 0, "media": 0, "max": 0, "top_3": []}
        
        gaps = [concursos[i+1] - concursos[i] for i in range(len(concursos)-1)]
        
        # Calcular frequencia de cada gap
        unique, counts = np.unique(gaps, return_counts=True)
        top_indices = np.argsort(counts)[-3:][::-1]
        top_3 = [{"intervalo": int(unique[i]), "vezes": int(counts[i])} for i in top_indices]
        
        last_concurso = int(self.df['concurso'].max())
        atraso = last_concurso - concursos[-1]
        media = int(np.mean(gaps))
        
        return {
            "min": int(np.min(gaps)),
            "media": media,
            "max": int(np.max(gaps)),
            "atraso": atraso,
            "proximo": concursos[-1] + media,
            "top_3": top_3
        }
