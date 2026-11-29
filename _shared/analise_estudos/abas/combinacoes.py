# -*- coding: utf-8 -*-
"""Aba — combinações históricas (dupla até o resultado completo)."""
from __future__ import annotations

from typing import Any, Dict, List, Type

from analise_estudos.base_service import AnaliseEstudosBase
from analise_estudos.core.combinacoes import JANELAS, MOTIVO_FAIXA, TOP, auditar_combinacoes
from analise_estudos.service_factory import make_estudos_base
from analise_estudos.specs import BASES_LABEL, get_estudos_config

_CACHE: Dict[tuple, Dict[str, Any]] = {}


class CombinacoesAba:
    @classmethod
    def _base_cls(cls, modality_key: str) -> Type[AnaliseEstudosBase]:
        return make_estudos_base(modality_key)

    @classmethod
    def analisar(
        cls,
        modality_key: str,
        janela: int = 0,
        base_estatistica: str = "geral",
    ) -> Dict[str, Any]:
        # A auditoria usa o histórico inteiro da base escolhida.
        # A janela da página não corta estas contas.
        del janela
        cfg = get_estudos_config(modality_key)
        if modality_key == "supersete":
            return {
                "sucesso": False,
                "erro": "Super Sete não é um volante de dezenas distintas. Esta aba não se aplica.",
            }

        Base = cls._base_cls(modality_key)
        base = Base._normalizar_base(base_estatistica)
        sorteios = Base.carregar_sorteios_asc(base, 0)
        if not sorteios:
            return {"sucesso": False, "erro": f"Nenhum sorteio na base «{base}»."}

        primeiro = int(sorteios[0].concurso)
        ultimo = int(sorteios[-1].concurso)
        chave = (modality_key, base, len(sorteios), primeiro, ultimo)
        bruto = _CACHE.get(chave)
        if bruto is None:
            registros = [
                {
                    "concurso": int(s.concurso),
                    "data": getattr(s, "data", "") or "",
                    "dezenas": list(Base.dezenas_ordem(s)),
                }
                for s in sorteios
            ]
            numeros = [int(s.concurso) for s in sorteios]
            bruto = auditar_combinacoes(
                registros,
                concursos_da_base=numeros,
                dezena_min=int(cfg["dezena_min"]),
                dezena_max=int(cfg["dezena_max"]),
                sorteadas=int(cfg["sorteadas"]),
                modality_key=modality_key,
            )
            _CACHE[chave] = bruto

        total = bruto["total_validos"]
        hept = bruto["heptetos_repetidos"]
        cats = bruto["categorias"]
        sorteadas = int(cfg["sorteadas"])
        universo = int(cfg["dezena_max"]) - int(cfg["dezena_min"]) + 1
        faixa = next(iter(cats), None)
        completo = next((c for c in cats if c["k"] == sorteadas), None)
        nome_completo = (completo or {}).get("nome") or "Resultado"
        plural_completo = (completo or {}).get("plural") or "Resultados"
        top_dupla = (bruto["rankings"].get("2") or {}).get("mais") or []
        lider = top_dupla[0] if top_dupla else None
        fora = _extra_fora(modality_key, cfg)

        nomes_faixa = ", ".join(c["nome"].lower() for c in cats)
        insights = [
            (
                f"Histórico válido: **{total}** concursos, "
                f"do **#{bruto['primeiro_concurso']}** ({bruto['primeira_data'] or '—'}) "
                f"ao **#{bruto['ultimo_concurso']}** ({bruto['ultima_data'] or '—'})."
            ),
            (
                f"Faixas deste volante: {nomes_faixa}. "
                f"Cada concurso cobre C({sorteadas}, k) combinações da faixa. "
                "A combinação conta quando essas dezenas saíram juntas, "
                "não importa as outras."
            ),
        ]
        if faixa:
            trecho_completo = ""
            if completo and completo is not faixa:
                trecho_completo = (
                    f" {plural_completo} observados: **{completo['observadas']}** "
                    f"de {completo['possiveis']}."
                )
            insights.append(
                f"Do universo de {faixa['plural'].lower()}, **{faixa['pct_universo']}%** já apareceu "
                f"({faixa['observadas']} de {faixa['possiveis']})."
                + trecho_completo
            )
        if hept["resultados_repetidos"] == 0:
            insights.append(
                f"Nenhum resultado completo de {sorteadas} dezenas se repetiu. "
                f"Cada {nome_completo.lower()} válido apareceu uma única vez."
            )
        else:
            insights.append(
                f"**{hept['resultados_repetidos']}** resultados de {sorteadas} dezenas "
                f"apareceram mais de uma vez"
                + (
                    f", dos quais **{hept['tres_ou_mais']}** três vezes ou mais."
                    if hept["tres_ou_mais"]
                    else "."
                )
            )
        if lider and faixa and faixa["k"] == 2:
            insights.append(
                f"Dupla mais frequente: **{lider['combinacao']}**, "
                f"{lider['ocorrencias']} vezes ({lider['pct_concursos']}% dos concursos). "
                "Frequência observada não é previsão do próximo sorteio."
            )
        inv = bruto["integridade"]["invalidos"]
        if inv:
            insights.append(f"**{inv}** registro(s) ficaram de fora por dezenas inválidas.")
        aus = bruto["integridade"]["concursos_ausentes"]
        if aus:
            insights.append(
                f"Há **{aus}** número(s) de concurso ausente(s) entre o primeiro e o último da base."
            )

        return {
            "sucesso": True,
            "aba_id": "combinacoes",
            "base_estatistica": base,
            "base_label": BASES_LABEL.get(base, base),
            "janela": 0,
            "janela_label": "Histórico completo da base",
            "janelas_recentes": list(JANELAS),
            "ranking_limite": TOP,
            "total_concursos": total,
            "primeiro_concurso": bruto["primeiro_concurso"],
            "ultimo_concurso": bruto["ultimo_concurso"],
            "primeira_data": bruto["primeira_data"],
            "ultima_data": bruto["ultima_data"],
            "integridade": bruto["integridade"],
            "categorias": cats,
            "rankings": bruto["rankings"],
            "histogramas": bruto["histogramas"],
            "heptetos_repetidos": hept,
            "sorteadas": sorteadas,
            "universo": universo,
            "dezena_min": int(cfg["dezena_min"]),
            "dezena_max": int(cfg["dezena_max"]),
            "resultado_nome": nome_completo,
            "resultado_plural": plural_completo,
            "modalidade_nome": cfg["nome"],
            "extra_fora": fora,
            "formulas": [
                f"C(n, k) = n! / (k! (n-k)!). Universo: C({universo}, k).",
                f"Por concurso saem C({sorteadas}, k) combinações daquela categoria.",
                f"Frequência esperada de uma combinação fixa: N × C({universo}−k, {sorteadas}−k) / C({universo}, {sorteadas}).",
                "Percentual de concursos = ocorrências / concursos válidos. Cada combinação entra no máximo uma vez por concurso.",
                "Intervalo = diferença do número do concurso entre duas ocorrências seguidas. Não se aplica quando a combinação saiu uma vez só, ou nunca.",
                "Concursos desde a última = último concurso válido − concurso da última ocorrência. Zero significa que saiu no concurso mais recente.",
                "Ausência histórica (nunca saiu) e atraso (já saiu e está parado) são listas separadas.",
            ],
            "insights": insights,
            "kpis": [
                {"label": "Concursos válidos", "valor": total},
                {"label": "Primeiro", "valor": f"#{bruto['primeiro_concurso']}"},
                {"label": "Último", "valor": f"#{bruto['ultimo_concurso']}"},
                {
                    "label": f"{plural_completo} repetidos",
                    "valor": hept["resultados_repetidos"],
                },
            ],
            "aviso": (
                "Esta aba lê o histórico inteiro da base selecionada "
                "(Geral, Vencedores ou Acumulados). Os botões de janela não reduzem a conta. "
                "As colunas 10, 20, 50, 100 e 200 são recortes dentro desse histórico. "
                + ((" " + MOTIVO_FAIXA[modality_key]) if modality_key in MOTIVO_FAIXA else "")
                + ((" " + fora) if fora else "")
            ),
        }


def _extra_fora(modality_key: str, cfg: Dict[str, Any]) -> str:
    partes: List[str] = []
    if cfg.get("extra_mes"):
        partes.append("O Mês da Sorte não entra nas combinações.")
    if cfg.get("extra_time"):
        partes.append("O Time do Coração não entra nas combinações.")
    if cfg.get("extra_trevo"):
        partes.append("Os trevos não entram nas combinações.")
    if modality_key == "duplasena":
        partes.append("Vale o 1º sorteio. O 2º sorteio não entra nestas contas.")
    return " ".join(partes)
