import json
import os
import sqlite3
from typing import List, Dict, Any, Optional
import config

class Super7DataProcessor:
    """Classe para processar dados dos sorteios da Super Sete"""

    def __init__(self):
        self.db_path = os.path.join('data', 'super7.db')

    def load_draws(self) -> List[Dict[str, Any]]:
        """Carrega os dados dos sorteios a partir do SQLite"""
        if not os.path.exists(self.db_path):
            return []

        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='sorteios'")
            if not cursor.fetchone():
                conn.close()
                return []

            cursor.execute("SELECT * FROM sorteios ORDER BY concurso ASC")
            rows = cursor.fetchall()
            
            sorteios = []
            for row in rows:
                # Dezenas do Super Sete (7 colunas)
                dezenas = [row[f'col{i}'] for i in range(1, 8)]
                
                sorteios.append({
                    'concurso': row['concurso'],
                    'data': row['data_apuracao'],
                    'dezenas': dezenas,
                    'premios': {} 
                })
            
            conn.close()
            return sorteios
        except Exception as e:
            print(f"Erro ao carregar sorteios: {e}")
            return []

    def check_bet(self, bet_columns: List[List[int]], sorteios: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Verifica uma aposta contra todos os sorteios
        
        Args:
            bet_columns: Lista de 7 listas (números por coluna)
            sorteios: Lista de sorteios carregados
        """
        resultados = []
        hits_distribution = {3: 0, 4: 0, 5: 0, 6: 0, 7: 0}
        total_winnings = 0.0

        for sorteio in sorted(sorteios, key=lambda x: x['concurso']):
            hits = 0
            drawn = sorteio['dezenas'] # [c1, c2, ..., c7]
            
            # Verificar cada coluna
            for i in range(7):
                if drawn[i] in bet_columns[i]:
                    hits += 1

            if hits >= config.SUPER7_MIN_HITS_TO_WIN:
                prize = config.DEFAULT_PRIZES.get(hits, 0.0)
                total_winnings += prize
                hits_distribution[hits] += 1

                last_concurso = resultados[-1]['concurso'] if resultados else 0
                distancia = (sorteio['concurso'] - last_concurso) if last_concurso > 0 else 0

                resultados.append({
                    'concurso': sorteio['concurso'],
                    'data': sorteio['data'],
                    'dezenas_sorteadas': drawn,
                    'acertos': hits,
                    'premio': prize,
                    'faixa': self._get_prize_label(hits),
                    'distancia': distancia
                })

        # Estatísticas de intervalos
        intervals = []
        recurrence = {}
        if len(resultados) > 1:
            for i in range(1, len(resultados)):
                gap = resultados[i]['concurso'] - resultados[i-1]['concurso']
                intervals.append(gap)
                recurrence[gap] = recurrence.get(gap, 0) + 1

        total_sorteios = len(sorteios)
        total_premiacoes = len(resultados)
        avg_interval = (sum(intervals) / len(intervals)) if intervals else 0
        max_interval = max(intervals) if intervals else 0
        min_interval = min(intervals) if intervals else 0
        
        sorted_recurrence = dict(sorted(recurrence.items()))
        all_intervals_formatted = [{"intervalo": k, "vezes": v} for k, v in sorted_recurrence.items()]
        top_3_intervals = sorted(recurrence.items(), key=lambda x: x[1], reverse=True)[:3]
        top_3_formatted = [{"intervalo": k, "vezes": v} for k, v in top_3_intervals]

        last_total_concurso = sorteios[-1]['concurso'] if sorteios else 0
        last_win_concurso = resultados[-1]['concurso'] if resultados else 0
        current_gap = last_total_concurso - last_win_concurso
        
        target_interval = round(avg_interval)
        proximo_concurso_alvo = last_win_concurso + target_interval
        concursos_restantes = proximo_concurso_alvo - last_total_concurso

        insights = [
            f"Frequência média de prêmio: a cada {round(avg_interval, 1)} sorteios.",
            f"Maior intervalo sem prêmios: {max_interval} concursos.",
            f"Intervalo de vitória mais frequente: {top_3_intervals[0][0] if top_3_intervals else 0} concurso(s)."
        ]

        return {
            'estatisticas': {
                'total_sorteios': total_sorteios,
                'total_premiacoes': total_premiacoes,
                'percentual_premiacao': (total_premiacoes / total_sorteios * 100) if total_sorteios > 0 else 0,
                'total_ganho': total_winnings,
                'distribuicao_acertos': hits_distribution,
                'alvo': {
                    'proximo': proximo_concurso_alvo,
                    'restantes': concursos_restantes if concursos_restantes > 0 else 0,
                    'em_atraso': True if concursos_restantes <= 0 else False,
                    'gap_atual': current_gap
                },
                'intervalos': {
                    'lista': intervals[-100:],
                    'recorrencia': sorted_recurrence,
                    'todos': all_intervals_formatted,
                    'top_3': top_3_formatted,
                    'media': round(avg_interval, 1),
                    'maximo': max_interval,
                    'minimo': min_interval
                },
                'insights': insights
            },
            'premiacoes': resultados
        }

    def _get_prize_label(self, hits: int) -> str:
        labels = {
            3: '3 Pontos (R$ 5,00)',
            4: '4 Pontos',
            5: '5 Pontos',
            6: '6 Pontos',
            7: '7 Pontos - SUPER SETE!'
        }
        return labels.get(hits, f'{hits} Pontos')

processor = Super7DataProcessor()
