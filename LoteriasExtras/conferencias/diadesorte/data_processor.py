"""
Módulo de processamento de dados do Dia de Sorte
Responsável por carregar, processar e manipular dados reais dos sorteios via API da Caixa.
Implementação OTIMIZADA para velocidade, buscando apenas novos concursos.
"""

import json
import os
import sqlite3
import requests
from datetime import datetime
from typing import List, Dict, Any, Optional
import config


class DiaDeSorteDataProcessor:
    """Classe para processar dados reais com foco em performance"""

    def __init__(self):
        self.sorteios = []
        self.MONTH_MAP = {
            "1": "Janeiro", "2": "Fevereiro", "3": "Março", "4": "Abril",
            "5": "Maio", "6": "Junho", "7": "Julho", "8": "Agosto",
            "9": "Setembro", "10": "Outubro", "11": "Novembro", "12": "Dezembro"
        }

    def load_draws(self) -> List[Dict[str, Any]]:
        """
        Carrega os dados dos sorteios de forma inteligente.
        Tenta RAM -> Disco -> Atualização Incremental API.
        """
        if self.sorteios:
            return self.sorteios

        # 1. SQLite é a fonte oficial; JSON completa prêmios e concursos ainda não sincronizados.
        sorteios_sqlite = self._load_sqlite()
        sorteios_json = self._load_history()
        sorteios_locais = self._merge_sqlite_json(sorteios_sqlite, sorteios_json)
        if not sorteios_locais:
            sorteios_locais = sorteios_json
        self.sorteios = self._normalize_sorteios(sorteios_locais)
        print(f"DiaDeSorte load: sqlite={len(sorteios_sqlite)} json={len(sorteios_json)} usados={len(self.sorteios)}")

        # 2. Sempre tenta atualizar se o cache estiver expirado ou se não houver dados
        if not self.sorteios or self._is_cache_expired():
            self.sorteios = self._fetch_incremental_api(self.sorteios)

        return self.sorteios

    def _is_cache_expired(self) -> bool:
        if not os.path.exists(config.CACHE_FILE):
            return True
        try:
            mtime = os.path.getmtime(config.CACHE_FILE)
            hours_passed = (datetime.now().timestamp() - mtime) / 3600
            return hours_passed > config.CACHE_DURATION_HOURS
        except:
            return True

    def _normalize_sorteios(self, sorteios: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        normalized = []
        if not sorteios:
            return []
        for s in sorteios:
            try:
                if not isinstance(s, dict): continue
                # FORÇAR CONVERSÃO PARA INT (O PONTO CRÍTICO)
                concurso_raw = s.get('concurso')
                if concurso_raw is None: continue
                s['concurso'] = int(concurso_raw)
                
                if 'dezenas' in s and s['dezenas']:
                    s['dezenas'] = [int(n) for n in s['dezenas']]
                else:
                    continue # Sorteio sem dezenas não serve
                
                normalized.append(s)
            except: continue
        
        # Ordenação segura sempre usando int
        return sorted(normalized, key=lambda x: int(x.get('concurso', 0)))

    def _fetch_incremental_api(self, sorteios_atuais: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Busca APENAS os concursos que faltam. Muito rápido."""
        try:
            # 1. Pegar info do último concurso via API (Request único e rápido)
            response = requests.get(config.API_URL, timeout=3)
            if response.status_code != 200:
                return sorteios_atuais
                
            last_draw_data = response.json()
            last_concurso_caixa = int(last_draw_data['numero'])
            
            # 2. Verificar o que temos (Garantindo que current_last seja int)
            current_last = 0
            if sorteios_atuais:
                try:
                    current_last = int(sorteios_atuais[-1]['concurso'])
                except:
                    # Se falhar, tenta pegar do último válido
                    for s in reversed(sorteios_atuais):
                        try:
                            current_last = int(s['concurso'])
                            break
                        except: continue
            
            # 3. Se já estamos atualizados, não faz nada
            if current_last >= last_concurso_caixa:
                return sorteios_atuais

            # 4. Sincronizar apenas a diferença
            novos = []
            # Sincroniza o que falta, mas com limite para não sobrecarregar
            start_sync = current_last + 1
            max_patience = 50 # Sincroniza até 50 por vez se estiver muito atrasado
            end_sync = min(last_concurso_caixa, start_sync + max_patience)
            
            for i in range(start_sync, end_sync + 1):
                draw = self._fetch_single_draw(i)
                if draw:
                    novos.append(draw)
            
            if not novos:
                return sorteios_atuais

            # Combinar e normalizar novamente para segurança
            full_list = sorteios_atuais + novos
            self.sorteios = self._normalize_sorteios(full_list)
            self._save_history(self.sorteios)
            self._save_cache(self.sorteios)
            for draw in novos:
                self._upsert_sqlite_draw(draw)
            print(f"DiaDeSorte incremental: gravados_sqlite={len(novos)} total={len(self.sorteios)}")
            return self.sorteios

        except Exception as e:
            print(f"Erro na atualização incremental: {e}")
            return sorteios_atuais

    def _fetch_single_draw(self, numero: int) -> Optional[Dict[str, Any]]:
        try:
            url = f"{config.API_URL}/{numero}"
            resp = requests.get(url, timeout=3)
            if resp.status_code == 200:
                d = resp.json()
                mapping = {1: 7, 2: 6, 3: 5, 4: 4, 5: 'mes'}
                prizes = {}
                for item in d.get('listaRateioPremio', []):
                    faixa = item.get('faixa')
                    if faixa in mapping:
                        prizes[str(mapping[faixa])] = float(item.get('valorPremio', 0))

                return {
                    'concurso': int(d['numero']),
                    'data': datetime.strptime(d['dataApuracao'], '%d/%m/%Y').strftime('%Y-%m-%d'),
                    'dezenas': [int(n) for n in d['listaDezenas']],
                    'mes_sorte': d.get('nomeTimeCoracaoMesSorte', d.get('mesSorte', 'N/A')),
                    'premios': prizes
                }
        except: pass
        return None

    def _norm_date(self, raw: Any) -> str:
        s = str(raw or "").strip()
        if "/" in s:
            partes = s.split("/")
            if len(partes) == 3:
                d, m, y = partes
                return f"{y}-{m.zfill(2)}-{d.zfill(2)}"
        return s

    def _load_sqlite(self) -> List[Dict[str, Any]]:
        db_path = config.DB_PATH
        if not os.path.exists(db_path):
            return []
        try:
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='sorteios'")
            if not cursor.fetchone():
                conn.close()
                return []
            cursor.execute("SELECT * FROM sorteios ORDER BY concurso ASC")
            rows = cursor.fetchall()
            conn.close()
        except Exception as e:
            print(f"Erro ao carregar SQLite do Dia de Sorte: {e}")
            return []

        sorteios = []
        for row in rows:
            try:
                dezenas = [int(row[f"bola{i}"]) for i in range(1, 8)]
                sorteios.append({
                    "concurso": int(row["concurso"]),
                    "data": self._norm_date(row["data_apuracao"]),
                    "dezenas": dezenas,
                    "mes_sorte": row["mes_sorte"] if "mes_sorte" in row.keys() else "",
                    "premios": {},
                })
            except Exception:
                continue
        return sorteios

    def _upsert_sqlite_draw(self, sorteio: Dict[str, Any]) -> None:
        db_path = config.DB_PATH
        try:
            os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
            conn = sqlite3.connect(db_path, timeout=5)
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='sorteios'")
            if not cursor.fetchone():
                conn.close()
                return
            dezenas = [int(n) for n in (sorteio.get("dezenas") or [])]
            if len(dezenas) < 7:
                conn.close()
                return
            data_fmt = str(sorteio.get("data") or "")
            if "-" in data_fmt and len(data_fmt) >= 10:
                y, m, d = data_fmt[:10].split("-")
                data_fmt = f"{d}/{m}/{y}"
            mes = str(sorteio.get("mes_sorte") or "")
            cursor.execute("SELECT concurso FROM sorteios WHERE concurso = ?", (int(sorteio["concurso"]),))
            exists = cursor.fetchone()
            if exists:
                conn.close()
                return
            cursor.execute(
                """INSERT INTO sorteios
                   (concurso, data_apuracao, bola1, bola2, bola3, bola4, bola5, bola6, bola7,
                    ordem1, ordem2, ordem3, ordem4, ordem5, ordem6, ordem7, mes_sorte)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [int(sorteio["concurso"]), data_fmt] + dezenas + dezenas + [mes],
            )
            conn.commit()
            conn.close()
            print(f"DiaDeSorte SQLite inseriu concurso {sorteio['concurso']}")
        except Exception as e:
            print(f"Erro ao gravar concurso {sorteio.get('concurso')} no SQLite do Dia de Sorte: {e}")

    def _merge_sqlite_json(self, sqlite_draws: List[Dict[str, Any]], json_draws: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        by_concurso = {}
        for item in sqlite_draws or []:
            by_concurso[int(item["concurso"])] = dict(item)
        for item in json_draws or []:
            try:
                concurso = int(item.get("concurso"))
            except Exception:
                continue
            if concurso in by_concurso:
                if item.get("premios"):
                    by_concurso[concurso]["premios"] = item.get("premios")
                if not by_concurso[concurso].get("mes_sorte") and item.get("mes_sorte"):
                    by_concurso[concurso]["mes_sorte"] = item.get("mes_sorte")
            else:
                by_concurso[concurso] = dict(item)
                self._upsert_sqlite_draw(item)
        return [by_concurso[k] for k in sorted(by_concurso)]

    def _load_history(self) -> List[Dict[str, Any]]:
        history_file = 'data/diadesorte_historico.json'
        # Se não existir o arquivo, vamos usar um arquivo base se disponível
        # ou buscar os últimos concursos.
        if os.path.exists(history_file):
            try:
                with open(history_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except: pass
        return []

    def _save_history(self, sorteios):
        try:
            os.makedirs('data', exist_ok=True)
            with open('data/diadesorte_historico.json', 'w', encoding='utf-8') as f:
                json.dump(sorteios, f, indent=4)
        except: pass

    def _save_cache(self, sorteios):
        try:
            cache_data = {'timestamp': datetime.now().isoformat(), 'sorteios': sorteios}
            os.makedirs(os.path.dirname(config.CACHE_FILE), exist_ok=True)
            with open(config.CACHE_FILE, 'w', encoding='utf-8') as f:
                json.dump(cache_data, f, indent=4)
        except: pass

    def check_bet(self, bet_numbers: List[int], selected_month: str, sorteios: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Calcula resultados da aposta (Espelhado no funcionamento da Lotofácil).
        """
        bet_set = set(int(n) for n in bet_numbers)
        resultados = []
        hits_distribution = {4: 0, 5: 0, 6: 0, 7: 0, 'mes': 0}
        total_winnings = 0.0

        # Processar cada sorteio (Espelhado no loop da Lotofácil)
        for sorteio in sorted(sorteios, key=lambda x: int(x['concurso'])):
            drawn_set = set(sorteio['dezenas'])
            hits = len(bet_set.intersection(drawn_set))
            
            # Lógica do Mês (Específica do Dia de Sorte - Trata índices e nomes)
            raw_mes = str(sorteio.get('mes_sorte', '')).strip()
            mes_sorteado_nome = self.MONTH_MAP.get(raw_mes, raw_mes).strip().lower()
            month_hit = (str(selected_month).strip().lower() == mes_sorteado_nome)

            # Verificar se houve premiação (hits >= 4 ou acerto do mês)
            if hits >= config.DIADESORTE_MIN_HITS_TO_WIN or month_hit:
                # Calcular prêmio usando a lógica robusta de fallback
                prize = self._calculate_prize_robust(hits, month_hit, sorteio)
                total_winnings += prize
                
                if hits >= 4: hits_distribution[hits] = hits_distribution.get(hits, 0) + 1
                if month_hit: hits_distribution['mes'] = hits_distribution.get('mes', 0) + 1

                # Calcular distância (Igual ao espelho da Lotofácil)
                last_concurso = resultados[-1]['concurso'] if resultados else 0
                distancia = (int(sorteio['concurso']) - int(last_concurso)) if last_concurso > 0 else 0

                resultados.append({
                    'concurso': int(sorteio['concurso']),
                    'data': sorteio['data'],
                    'dezenas_sorteadas': sorteio['dezenas'],
                    'mes_sorteado': sorteio.get('mes_sorte', 'N/A'),
                    'acertos': hits,
                    'mes_acerto': month_hit,
                    'premio': prize,
                    'faixa': self._get_prize_label(hits, month_hit),
                    'distancia': distancia
                })

        # Cálculo de intervalos e recorrência (ESPELHO EXATO DA LOTOFÁCIL)
        intervals = []
        recurrence = {}
        
        if len(resultados) > 1:
            for i in range(1, len(resultados)):
                gap = int(resultados[i]['concurso']) - int(resultados[i-1]['concurso'])
                intervals.append(gap)
                recurrence[gap] = recurrence.get(gap, 0) + 1

        # Estatísticas Finais (Espelhado na Lotofácil)
        total_sorteios = len(sorteios)
        total_premiacoes = len(resultados)
        avg_interval = (sum(intervals) / len(intervals)) if intervals else 0
        max_interval = max(intervals) if intervals else 0
        min_interval = min(intervals) if intervals else 0

        # ORDENAÇÃO E FORMATAÇÃO PARA JSON (Garantir chaves como strings)
        final_hits_distribution = {str(k): v for k, v in hits_distribution.items()}
        sorted_recurrence = dict(sorted(recurrence.items(), key=lambda x: int(x[0])))
        all_intervals_formatted = [{"intervalo": int(k), "vezes": int(v)} for k, v in sorted_recurrence.items()]
        
        # Top 3 (Espelhado na Lotofácil)
        top_3_intervals = sorted(recurrence.items(), key=lambda x: x[1], reverse=True)[:3]
        top_3_formatted = [{"intervalo": int(k), "vezes": int(v)} for k, v in top_3_intervals]

        # Target e Gaps (Espelhado na Lotofácil)
        last_total_concurso = int(sorteios[-1]['concurso']) if sorteios else 0
        last_win_concurso = int(resultados[-1]['concurso']) if resultados else 0
        current_gap = last_total_concurso - last_win_concurso
        
        target_interval = round(avg_interval)
        proximo_concurso_alvo = last_win_concurso + target_interval
        concursos_restantes = proximo_concurso_alvo - last_total_concurso

        # Insights (Espelhado na Lotofácil)
        insights = [
            f"Sua aposta costuma premiar, em média, a cada {round(avg_interval, 1)} concursos.",
            f"O maior período sem prêmios foi de {max_interval} concursos.",
            f"Análise baseada em {total_sorteios} sorteios oficiais."
        ]

        return {
            'estatisticas': {
                'total_sorteios': total_sorteios,
                'total_premiacoes': total_premiacoes,
                'percentual_premiacao': (total_premiacoes / total_sorteios * 100) if total_sorteios > 0 else 0,
                'total_ganho': total_winnings,
                'distribuicao_acertos': final_hits_distribution,
                'alvo': {
                    'proximo': int(proximo_concurso_alvo),
                    'restantes': max(0, int(concursos_restantes)),
                    'em_atraso': True if concursos_restantes <= 0 and total_premiacoes > 0 else False,
                    'gap_atual': int(current_gap)
                },
                'intervalos': {
                    'lista': intervals[-100:],
                    'recorrencia': {str(k): v for k, v in sorted_recurrence.items()},
                    'todos': all_intervals_formatted,
                    'top_3': top_3_formatted,
                    'media': round(avg_interval, 1),
                    'maximo': int(max_interval),
                    'minimo': int(min_interval)
                },
                'insights': insights
            },
            'premiacoes': resultados
        }

    def _calculate_prize_robust(self, hits: int, month_hit: bool, sorteio: Dict[str, Any]) -> float:
        """Lógica robusta de prêmios espelhada no padrão de fallback da Lotofácil"""
        prize_total = 0.0
        p = sorteio.get('premios', {})
        
        # Parte dos Números
        if hits >= 4:
            val = float(p.get(str(hits), 0.0))
            if val <= 0: # Fallback do config igual Lotofácil
                val = float(config.DEFAULT_PRIZES.get(hits, 5.0 if hits == 4 else 25.0))
            prize_total += val
            
        # Parte do Mês
        if month_hit:
            val_mes = float(p.get('mes', 0.0))
            if val_mes <= 0:
                val_mes = float(config.DEFAULT_PRIZES.get('mes', 2.50))
            prize_total += val_mes
            
        return prize_total

    def _get_prize_label(self, hits: int, month_hit: bool) -> str:
        labels = {4: '4 Pontos', 5: '5 Pontos', 6: '6 Pontos', 7: '7 Pontos - ELITE!'}
        base = labels.get(hits, '')
        if month_hit: return f"{base} + Mês" if base else "Mês de Sorte"
        return base or f"{hits} Pontos"


# Instância global
processor = DiaDeSorteDataProcessor()
