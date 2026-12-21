"""
Módulo de processamento de dados da Lotofácil
Responsável por carregar, processar e manipular dados dos sorteios
"""

import json
import os
from datetime import datetime
from typing import List, Dict, Any, Optional
import config


import sqlite3

class LotofacilDataProcessor:
    """Classe para processar dados dos sorteios da Lotofácil"""

    def __init__(self):
        self.db_path = os.path.join('data', 'lotofacil.db')
        self.sorteios = []

    def load_draws(self) -> List[Dict[str, Any]]:
        """
        Carrega os dados dos sorteios a partir do SQLite
        """
        if config.USE_MOCK_DATA:
            return self._generate_mock_data()
        
        if not os.path.exists(self.db_path):
            return []

        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            # Verificar se a tabela existe
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='sorteios'")
            if not cursor.fetchone():
                conn.close()
                return []

            cursor.execute("SELECT * FROM sorteios ORDER BY concurso ASC")
            rows = cursor.fetchall()
            
            sorteios = []
            for row in rows:
                # Reconstruir lista de dezenas (usamos as colunas bola1-bola15 que são as ordenadas)
                # O processador espera a lista ordenada para conferência eficiente
                dezenas = [row[f'bola{i}'] for i in range(1, 16)]
                
                sorteios.append({
                    'concurso': row['concurso'],
                    'data': row['data_apuracao'],
                    'dezenas': dezenas,
                    # Como não salvamos prêmios detalhados no DB ainda, o check_bet usará os padrões do config
                    'premios': {} 
                })
            
            conn.close()
            return sorteios
        except Exception as e:
            print(f"Erro ao carregar sorteios do banco: {e}")
            return []

    def _generate_mock_data(self) -> List[Dict[str, Any]]:
        """Fallback para mock se solicitado no config"""
        import random
        random.seed(42)
        sorteios = []
        for i in range(1, 100):
            drawn = sorted(random.sample(range(1, 26), 15))
            sorteios.append({
                'concurso': i,
                'data': f'2024-01-01',
                'dezenas': drawn,
                'premios': {}
            })
        return sorteios

    def check_bet(self, bet_numbers: List[int], sorteios: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Verifica uma aposta contra todos os sorteios

        Args:
            bet_numbers: Lista de 15 números apostados
            sorteios: Lista de sorteios carregados

        Returns:
            Dicionário com resultados da conferência
        """
        bet_set = set(bet_numbers)
        resultados = []

        # Estatísticas
        hits_distribution = {11: 0, 12: 0, 13: 0, 14: 0, 15: 0}
        total_winnings = 0.0

        # Processar cada sorteio em ordem cronológica (do primeiro ao mais recente)
        for sorteio in sorted(sorteios, key=lambda x: x['concurso']):
            drawn_set = set(sorteio['dezenas'])
            hits = len(bet_set.intersection(drawn_set))

            # Verificar se houve premiação (mínimo 11 acertos)
            if hits >= config.LOTOFACIL_MIN_HITS_TO_WIN:
                # Calcular prêmio
                prize = self._calculate_prize(hits, sorteio)
                total_winnings += prize
                hits_distribution[hits] += 1

                # Calcular distância do prêmio anterior
                last_concurso = resultados[-1]['concurso'] if resultados else 0
                distancia = (sorteio['concurso'] - last_concurso) if last_concurso > 0 else 0

                resultados.append({
                    'concurso': sorteio['concurso'],
                    'data': sorteio['data'],
                    'dezenas_sorteadas': sorteio['dezenas'],
                    'acertos': hits,
                    'premio': prize,
                    'faixa': self._get_prize_label(hits),
                    'distancia': distancia # Novo campo solicitado
                })

        # Calcular intervalos entre premiações e sua recorrência
        intervals = []
        recurrence = {} # Dicionário para contar quantas vezes cada intervalo ocorreu
        
        if len(resultados) > 1:
            for i in range(1, len(resultados)):
                gap = resultados[i]['concurso'] - resultados[i-1]['concurso']
                intervals.append(gap)
                recurrence[gap] = recurrence.get(gap, 0) + 1

        # Calcular estatísticas finais
        total_sorteios = len(sorteios)
        total_premiacoes = len(resultados)
        avg_interval = (sum(intervals) / len(intervals)) if intervals else 0
        max_interval = max(intervals) if intervals else 0
        min_interval = min(intervals) if intervals else 0

        # Ordenar recorrência por intervalo (chave)
        sorted_recurrence = dict(sorted(recurrence.items()))
        
        # Identificar TODOS os intervalos para o front-end
        all_intervals_formatted = [{"intervalo": k, "vezes": v} for k, v in sorted_recurrence.items()]
        
        # Top 3 permanece para o destaque inicial
        top_3_intervals = sorted(recurrence.items(), key=lambda x: x[1], reverse=True)[:3]
        top_3_formatted = [{"intervalo": k, "vezes": v} for k, v in top_3_intervals]

        # Calcular "Gap Atual" e "Próximo Alvo"
        last_total_concurso = sorteios[-1]['concurso'] if sorteios else 0
        last_win_concurso = resultados[-1]['concurso'] if resultados else 0
        current_gap = last_total_concurso - last_win_concurso
        
        # Sugestão baseada na média ou no intervalo mais frequente
        target_interval = round(avg_interval)
        proximo_concurso_alvo = last_win_concurso + target_interval
        concursos_restantes = proximo_concurso_alvo - last_total_concurso

        # Gerar insights básicos baseados nos dados
        insights = [
            f"Sua aposta costuma premiar, em média, a cada {round(avg_interval, 1)} concursos.",
            f"O maior período sem prêmios foi de {max_interval} concursos.",
            f"O intervalo mais comum de vitória é de {top_3_intervals[0][0] if top_3_intervals else 0} concurso(s)."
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

    def _calculate_prize(self, hits: int, sorteio: Dict[str, Any]) -> float:
        """
        Calcula o prêmio para determinado número de acertos
        """
        if 'premios' in sorteio and hits in sorteio['premios']:
            return sorteio['premios'][hits]

        # Usar valores padrão se não houver dados específicos
        return config.DEFAULT_PRIZES.get(hits, 0.0)

    def _get_prize_label(self, hits: int) -> str:
        """Retorna o nome da faixa de prêmio"""
        labels = {
            11: '11 Pontos',
            12: '12 Pontos',
            13: '13 Pontos',
            14: '14 Pontos',
            15: '15 Pontos - LOTOFÁCIL!'
        }
        return labels.get(hits, f'{hits} Pontos')

    def get_draws_for_api(self) -> List[Dict[str, Any]]:
        """
        Retorna dados formatados para API
        """
        return self.load_draws()


# Instância global do processador
processor = LotofacilDataProcessor()
