import pandas as pd
import numpy as np
import sqlite3
import os
from config import DB_PATH, MILIONARIA_MIN, MILIONARIA_MAX, MILIONARIA_DRAWS, TREVO_MIN, TREVO_MAX, TREVO_DRAWS, DEFAULT_PRIZES

class DataProcessor:
    def __init__(self):
        self.df_sorteios = None
        self.load_data()

    def load_data(self):
        if not os.path.exists(DB_PATH):
            return
        conn = sqlite3.connect(DB_PATH)
        # concurso, data, bola1-6, ordem1-6, trevo1-2
        self.df_sorteios = pd.read_sql_query("SELECT * FROM sorteios ORDER BY concurso DESC", conn)
        conn.close()

    def conferir_aposta(self, numeros_aposta, trevos_aposta):
        if self.df_sorteios is None or self.df_sorteios.empty:
            return {"erro": "Banco de dados vazio. Execute a sincronização."}

        num_set = set(numeros_aposta)
        trevo_set = set(trevos_aposta)
        
        results = []
        total_ganho = 0.0
        
        # Estatísticas
        dist_acertos = {f"{h}+{t}": 0 for h in range(7) for t in range(3)}
        recorrencias = {}

        for _, row in self.df_sorteios.iterrows():
            dezenas_sorteadas = [row[f'bola{i}'] for i in range(1, 7)]
            trevos_sorteados = [row[f'trevo{i}'] for i in range(1, 3)]
            
            acertos_num = len(num_set.intersection(set(dezenas_sorteadas)))
            acertos_trevo = len(trevo_set.intersection(set(trevos_sorteados)))
            
            faixa = self._get_faixa(acertos_num, acertos_trevo)
            premio = DEFAULT_PRIZES.get(faixa, 0.0) if faixa else 0.0
            
            key = f"{acertos_num}+{acertos_trevo}"
            dist_acertos[key] += 1
            
            if premio > 0:
                total_ganho += premio
                results.append({
                    "concurso": int(row['concurso']),
                    "data": row['data_apuracao'],
                    "dezenas_sorteadas": dezenas_sorteadas,
                    "trevos_sorteados": trevos_sorteados,
                    "acertos": acertos_num,
                    "trevos": acertos_trevo,
                    "faixa": faixa if faixa else f"{acertos_num}+{acertos_trevo}",
                    "premio": premio
                })
                
                # Para cálculo de intervalos
                if key not in recorrencias: recorrencias[key] = []
                recorrencias[key].append(int(row['concurso']))

        # Calcular intervalos para as faixas principais
        intervalos_stats = self._calc_intervalos(recorrencias)

        return {
            "estatisticas": {
                "total_sorteios": len(self.df_sorteios),
                "total_premiacoes": len(results),
                "total_ganho": total_ganho,
                "percentual_premiacao": (len(results) / len(self.df_sorteios)) * 100 if not self.df_sorteios.empty else 0,
                "distribuicao_acertos": dist_acertos,
                "intervalos": intervalos_stats
            },
            "premiacoes": results[:500] # Limite para UI
        }

    def _get_faixa(self, n, t):
        if n == 6 and t == 2: return "6+2"
        if n == 6 and (t == 1 or t == 0): return "6+1"
        if n == 5 and t == 2: return "5+2"
        if n == 5 and (t == 1 or t == 0): return "5+1"
        if n == 4 and t == 2: return "4+2"
        if n == 4 and (t == 1 or t == 0): return "4+1"
        if n == 3 and t == 2: return "3+2"
        if n == 3 and t == 1: return "3+1"
        if n == 2 and t == 2: return "2+2"
        if n == 2 and t == 1: return "2+1"
        return None

    def _calc_intervalos(self, recorrencias):
        all_concursos = sorted(recorrencias.get("2+1", []) + recorrencias.get("2+2", []) + recorrencias.get("3+1", []), reverse=True)
        if not all_concursos: return {"media": 0, "top_3": []}
        
        diffs = []
        for i in range(len(all_concursos)-1):
            diffs.append(all_concursos[i] - all_concursos[i+1])
            
        if not diffs: return {"media": 0, "top_3": []}
        
        media = int(np.mean(diffs))
        counts = pd.Series(diffs).value_counts().head(3)
        top_3 = [{"intervalo": int(k), "vezes": int(v)} for k, v in counts.items()]
        
        last_concurso = all_concursos[0]
        proximo = last_concurso + media
        atraso = int(self.df_sorteios['concurso'].max()) - last_concurso
        
        return {
            "minimo": int(np.min(diffs)),
            "media": media,
            "maximo": int(np.max(diffs)),
            "top_3": top_3,
            "alvo": {
                "proximo": proximo,
                "restantes": max(0, media - atraso),
                "em_atraso": atraso > media
            }
        }
