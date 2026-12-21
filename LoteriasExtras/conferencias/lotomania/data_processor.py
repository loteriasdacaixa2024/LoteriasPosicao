import sqlite3
import pandas as pd
import numpy as np
import os
from config import DB_PATH, LOTOMANIA_MIN, LOTOMANIA_MAX, LOTOMANIA_DRAWS, DEFAULT_PRIZES

class DataProcessor:
    def __init__(self):
        self.db_path = DB_PATH
        self._ensure_db_exists()

    def _ensure_db_exists(self):
        if not os.path.exists(os.path.dirname(self.db_path)):
            os.makedirs(os.path.dirname(self.db_path))

    def load_draws(self):
        conn = sqlite3.connect(self.db_path)
        try:
            query = "SELECT * FROM sorteios ORDER BY concurso DESC"
            df = pd.read_sql_query(query, conn)
            
            if df.empty:
                return []
            
            draws = []
            for _, row in df.iterrows():
                dezenas = [int(row[f'bola{i}']) for i in range(1, 21)]
                draws.append({
                    'concurso': int(row['concurso']),
                    'data': row['data_apuracao'],
                    'dezenas': dezenas,
                    'premios': self._get_contest_prizes(row)
                })
            return draws
        except Exception as e:
            print(f"Erro ao carregar sorteios: {e}")
            return []
        finally:
            conn.close()

    def _get_contest_prizes(self, row):
        return DEFAULT_PRIZES

    def check_bet(self, bet_numbers):
        """
        Confere uma aposta (50 números) contra todos os concursos (20 sorteados)
        bet_numbers: list[int]
        """
        draws = self.load_draws()
        if not draws:
            return None

        bet_set = set(bet_numbers)
        results = []
        # Faixas 0, 15, 16, 17, 18, 19, 20
        all_hits = list(range(0, 21))
        stats = {
            'total_sorteios': len(draws),
            'total_premiacoes': 0,
            'total_ganho': 0.0,
            'distribuicao_acertos': {h: 0 for h in all_hits},
            'intervalos': {
                'minimo': 0, 'media': 0, 'maximo': 0,
                'recorrencia': {}, 'top_3': []
            },
            'alvo': {
                'proximo': 0, 'restantes': 0, 'gap_atual': 0, 'em_atraso': False
            }
        }

        last_win_contest = None
        intervals = []

        # Faixas de prêmio reais na Lotomania: 20, 19, 18, 17, 16, 15, 0.
        win_hits = [20, 19, 18, 17, 16, 15, 0]

        for draw in reversed(draws):
            hits_count = len(bet_set.intersection(set(draw['dezenas'])))
            stats['distribuicao_acertos'][hits_count] += 1
            
            if hits_count in win_hits:
                stats['total_premiacoes'] += 1
                premio_valor = self._calculate_prize(hits_count)
                stats['total_ganho'] += premio_valor
                
                if last_win_contest is not None:
                    gap = draw['concurso'] - last_win_contest
                    intervals.append(gap)
                    stats['intervalos']['recorrencia'][gap] = stats['intervalos']['recorrencia'].get(gap, 0) + 1
                
                last_win_contest = draw['concurso']

                results.append({
                    'concurso': draw['concurso'],
                    'data': draw['data'],
                    'acertos': hits_count,
                    'dezenas_sorteadas': draw['dezenas'],
                    'premio': premio_valor,
                    'faixa': self._get_prize_label(hits_count),
                    'distancia': intervals[-1] if intervals else 0
                })

        # Estatísticas finais
        if intervals:
            stats['intervalos']['minimo'] = min(intervals)
            stats['intervalos']['maximo'] = max(intervals)
            stats['intervalos']['media'] = round(np.mean(intervals), 1)
            sorted_rec = sorted(stats['intervalos']['recorrencia'].items(), key=lambda x: x[1], reverse=True)
            stats['intervalos']['top_3'] = [{"intervalo": k, "vezes": v} for k, v in sorted_rec[:3]]

        latest_contest = draws[0]['concurso'] if draws else 0
        if last_win_contest:
            gap_atual = latest_contest - last_win_contest
            stats['alvo']['gap_atual'] = gap_atual
            avg = stats['intervalos']['media']
            if avg > 0:
                stats['alvo']['proximo'] = int(last_win_contest + avg)
                if gap_atual > avg:
                    stats['alvo']['em_atraso'] = True
                else:
                    stats['alvo']['restantes'] = int(avg - gap_atual)

        stats['percentual_premiacao'] = (stats['total_premiacoes'] / len(draws) * 100) if draws else 0
        
        return {
            'estatisticas': stats,
            'premiacoes': sorted(results, key=lambda x: x['concurso'], reverse=True)
        }

    def _calculate_prize(self, hits):
        return DEFAULT_PRIZES.get(hits, 0.0)

    def _get_prize_label(self, hits):
        labels = {
            20: "20 Pontos", 19: "19 Pontos", 18: "18 Pontos",
            17: "17 Pontos", 16: "16 Pontos", 15: "15 Pontos",
            0: "Zero Pontos"
        }
        return labels.get(hits, f"{hits} Pontos")
