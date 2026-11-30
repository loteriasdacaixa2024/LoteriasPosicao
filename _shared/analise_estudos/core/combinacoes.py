# -*- coding: utf-8 -*-
"""Frequência histórica de combinações.

Cada concurso entra como um conjunto de dezenas sorteadas. Uma dupla (ou
trinca, quadra, …) ocorreu quando essas dezenas estavam juntas no mesmo
resultado, qualquer que seja o restante do sorteio.

Mês da Sorte, Time do Coração e trevos não entram na combinação.

Frequência esperada de uma combinação fixa de k dezenas, se cada sorteio
de S dezenas em U fosse igualmente provável:

    E = N * C(U - k, S - k) / C(U, S)

Atraso é só a distância, em número de concurso, desde a última vez que a
combinação apareceu. Não é probabilidade de sair no próximo sorteio.
"""
from __future__ import annotations

from itertools import combinations
from math import comb
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

TOP = 80
JANELAS = (10, 20, 50, 100, 200)
# Acima disto, C(sorteadas, k) por concurso deixa a conta pesada demais.
LIMITE_POR_CONCURSO = 1500

NOMES_K: Dict[int, Tuple[str, str]] = {
    2: ("Dupla", "Duplas"),
    3: ("Trinca", "Trincas"),
    4: ("Quadra", "Quadras"),
    5: ("Quina", "Quinas"),
    6: ("Sena", "Senas"),
    7: ("Hepteto (septeto)", "Heptetos"),
}

# Faixa que ainda separa o histórico, e que C(sorteadas, k) aguenta calcular.
# Lotofácil: dupla (~35% dos concursos) e trinca (~20%) não separam.
# 11 e 12 pontos estouram a conta por concurso.
# Lotomania: o jogo se decide no alto do volante. Dupla e trinca não descrevem
# isso, e 15–17 pontos estouram a conta.
FAIXAS_POR_JOGO: Dict[str, Tuple[int, ...]] = {
    "diadesorte": (2, 3, 4, 5, 6, 7),
    "timemania": (2, 3, 4, 5, 6, 7),
    "quina": (2, 3, 4, 5),
    "megasena": (2, 3, 4, 5, 6),
    "maismilionaria": (2, 3, 4, 5, 6),
    "duplasena": (2, 3, 4, 5, 6),
    "lotofacil": (13, 14, 15),
    "lotomania": (18, 19, 20),
}

MOTIVO_FAIXA: Dict[str, str] = {
    "lotofacil": (
        "Na Lotofácil saem 15 dezenas de 25. Uma dupla específica aparece em cerca de "
        "35% dos concursos e uma trinca em cerca de 20%: a lista não separa. "
        "A medição fica em 13, 14 e 15 pontos. "
        "Dupla, trinca e quadra não separam, e 11 e 12 pontos geram combinações demais por concurso."
    ),
    "lotomania": (
        "A Lotomania sorteia 20 dezenas em 100. Dupla e trinca não descrevem este jogo. "
        "A medição fica em 18, 19 e 20 pontos, na faixa em que o volante se decide. "
        "15, 16 e 17 pontos geram combinações demais por concurso."
    ),
}

# Padrão Dia de Sorte — outros jogos passam os próprios limites.
UNIVERSO = tuple(range(1, 32))
SORTEADAS = 7
CATEGORIAS: Tuple[Tuple[int, str, str], ...] = tuple(
    (k, *NOMES_K[k]) for k in range(2, 8)
)

Combo = Tuple[int, ...]


def _fmt(combo: Sequence[int]) -> str:
    return "-".join(f"{n:02d}" for n in combo)


def _novo() -> List[int]:
    # count, last_idx, last_concurso, gap_sum, gap_n, gap_max, last_gap,
    # pares consecutivos, streak atual, maior streak, freq janelas...
    return [0, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]


def _tocar(rec: List[int], idx: int, concurso: int, cortes: Sequence[int]) -> None:
    if rec[0] == 0:
        rec[8] = 1
        rec[9] = 1
    else:
        delta = int(concurso) - int(rec[2])
        rec[3] += delta
        rec[4] += 1
        if delta > rec[5]:
            rec[5] = delta
        rec[6] = delta
        if idx == rec[1] + 1:
            rec[7] += 1
            rec[8] += 1
        else:
            rec[8] = 1
        if rec[8] > rec[9]:
            rec[9] = rec[8]
    rec[0] += 1
    rec[1] = idx
    rec[2] = int(concurso)
    for j, corte in enumerate(cortes):
        if idx >= corte:
            rec[10 + j] += 1


def _linha(
    combo: Combo,
    rec: List[int],
    ultimo_concurso: int,
    datas: Dict[int, str],
    total: int,
) -> Dict[str, Any]:
    gap_n = rec[4]
    return {
        "combinacao": _fmt(combo),
        "dezenas": list(combo),
        "ocorrencias": rec[0],
        "pct_concursos": round(rec[0] / total * 100, 2) if total else 0,
        "ultimo_concurso": rec[2] or None,
        "ultima_data": datas.get(rec[2], "") if rec[2] else "",
        "concursos_desde": (ultimo_concurso - rec[2]) if rec[0] else None,
        "intervalo_medio": round(rec[3] / gap_n, 2) if gap_n else None,
        "maior_intervalo": rec[5] if gap_n else None,
        "ultimo_intervalo": rec[6] if gap_n else None,
        "freq_10": rec[10],
        "freq_20": rec[11],
        "freq_50": rec[12],
        "freq_100": rec[13],
        "freq_200": rec[14],
        "pares_consecutivos": rec[7],
        "maior_sequencia": rec[9] if rec[0] else None,
    }


def _nunca(combo: Combo) -> Dict[str, Any]:
    return {
        "combinacao": _fmt(combo),
        "dezenas": list(combo),
        "ocorrencias": 0,
        "pct_concursos": 0,
        "ultimo_concurso": None,
        "ultima_data": "",
        "concursos_desde": None,
        "intervalo_medio": None,
        "maior_intervalo": None,
        "ultimo_intervalo": None,
        "freq_10": 0,
        "freq_20": 0,
        "freq_50": 0,
        "freq_100": 0,
        "freq_200": 0,
        "pares_consecutivos": 0,
        "maior_sequencia": None,
    }


def nome_faixa(k: int, sorteadas: int) -> Tuple[str, str]:
    if k in NOMES_K and k <= 7:
        return NOMES_K[k]
    if k == int(sorteadas):
        return (f"Resultado ({k} pontos)", "Resultados")
    return (f"{k} pontos", f"{k} pontos")


def categorias_da_modalidade(
    modality_key: str,
    sorteadas: int,
) -> Tuple[Tuple[int, str, str], ...]:
    """Só as faixas que cabem neste volante."""
    ks = FAIXAS_POR_JOGO.get(modality_key)
    if not ks:
        ks = tuple(
            k for k in range(2, int(sorteadas) + 1)
            if (k in NOMES_K and comb(int(sorteadas), k) <= LIMITE_POR_CONCURSO)
            or k == int(sorteadas)
        )
    saida: List[Tuple[int, str, str]] = []
    for k in ks:
        if k < 2 or k > int(sorteadas):
            continue
        if comb(int(sorteadas), k) > LIMITE_POR_CONCURSO and k != int(sorteadas):
            continue
        nome, plural = nome_faixa(k, int(sorteadas))
        saida.append((k, nome, plural))
    return tuple(saida)


def validar_dezenas(
    brutas: Iterable[int],
    *,
    sorteadas: int = SORTEADAS,
    dezena_min: int = 1,
    dezena_max: int = 31,
) -> Tuple[Optional[Combo], str]:
    try:
        nums = [int(n) for n in brutas]
    except (TypeError, ValueError):
        return None, "dezena não numérica"
    if len(nums) != sorteadas:
        return None, f"{len(nums)} dezenas"
    if len(set(nums)) != sorteadas:
        return None, "dezenas repetidas no mesmo concurso"
    if any(n < dezena_min or n > dezena_max for n in nums):
        return None, f"dezena fora de {dezena_min:02d}–{dezena_max:02d}"
    return tuple(sorted(nums)), ""


def auditar_combinacoes(
    registros: Sequence[Dict[str, Any]],
    *,
    concursos_da_base: Sequence[int],
    dezena_min: int = 1,
    dezena_max: int = 31,
    sorteadas: int = SORTEADAS,
    modality_key: str = "diadesorte",
) -> Dict[str, Any]:
    """registros: concurso, data, dezenas (ordem original ou não)."""
    universo = tuple(range(int(dezena_min), int(dezena_max) + 1))
    tamanho = len(universo)
    cats_def = categorias_da_modalidade(modality_key, int(sorteadas))
    invalidos: List[Dict[str, Any]] = []
    validos: List[Dict[str, Any]] = []
    vistos_num: List[int] = []

    for row in registros:
        concurso = int(row["concurso"])
        vistos_num.append(concurso)
        combo, motivo = validar_dezenas(
            row.get("dezenas") or [],
            sorteadas=int(sorteadas),
            dezena_min=int(dezena_min),
            dezena_max=int(dezena_max),
        )
        if combo is None:
            invalidos.append({
                "concurso": concurso,
                "data": row.get("data") or "",
                "motivo": motivo,
                "dezenas": list(row.get("dezenas") or []),
            })
            continue
        validos.append({
            "concurso": concurso,
            "data": row.get("data") or "",
            "dezenas": combo,
        })

    validos.sort(key=lambda r: r["concurso"])
    total = len(validos)
    datas = {r["concurso"]: r["data"] for r in validos}
    primeiro = validos[0]["concurso"] if validos else None
    ultimo = validos[-1]["concurso"] if validos else None
    cortes = [max(0, total - w) for w in JANELAS]

    por_k: Dict[int, Dict[Combo, List[int]]] = {k: {} for k, _, _ in cats_def}
    resultado_hits: Dict[Combo, List[Dict[str, Any]]] = {}

    for idx, row in enumerate(validos):
        dezenas = row["dezenas"]
        concurso = row["concurso"]
        resultado_hits.setdefault(dezenas, []).append({
            "concurso": concurso,
            "data": row["data"],
        })
        for k, _, _ in cats_def:
            mapa = por_k[k]
            for combo in combinations(dezenas, k):
                rec = mapa.get(combo)
                if rec is None:
                    rec = _novo()
                    mapa[combo] = rec
                _tocar(rec, idx, concurso, cortes)

    categorias = []
    rankings: Dict[str, Any] = {}
    histogramas: Dict[str, List[Dict[str, int]]] = {}

    for k, nome, plural in cats_def:
        possiveis = comb(tamanho, k)
        mapa = por_k[k]
        observadas = len(mapa)
        nao = possiveis - observadas
        internas = total * comb(int(sorteadas), k)
        esperado = (
            round(total * comb(tamanho - k, int(sorteadas) - k) / comb(tamanho, int(sorteadas)), 2)
            if total and tamanho >= int(sorteadas) else 0
        )
        itens = list(mapa.items())

        def linha_de(par: Tuple[Combo, List[int]]) -> Dict[str, Any]:
            return _linha(par[0], par[1], int(ultimo or 0), datas, total)

        mais = sorted(itens, key=lambda p: (-p[1][0], p[0]))[:TOP]
        menos = sorted(itens, key=lambda p: (p[1][0], p[0]))[:TOP]
        atraso = sorted(
            itens,
            key=lambda p: (-(int(ultimo or 0) - p[1][2]), p[1][0], p[0]),
        )[:TOP]
        recente = sorted(
            itens,
            key=lambda p: (-p[1][12], -p[1][11], -p[1][10], -p[1][0], p[0]),
        )[:TOP]
        corte_retorno = max(0, total - 100)
        retorno_pool = [
            p for p in itens
            if p[1][4] >= 1 and p[1][1] >= corte_retorno
        ]
        retorno = sorted(retorno_pool, key=lambda p: (-p[1][6], -p[1][5], p[0]))[:TOP]
        consecutivas = sorted(
            [p for p in itens if p[1][7] > 0],
            key=lambda p: (-p[1][7], -p[1][9], p[0]),
        )[:TOP]

        nunca: List[Dict[str, Any]] = []
        vistos = set(mapa)
        for combo in combinations(universo, k):
            if combo not in vistos:
                nunca.append(_nunca(combo))
                if len(nunca) >= TOP:
                    break

        hist: Dict[int, int] = {}
        max_freq = 0
        pares_consec = 0
        for rec in mapa.values():
            hist[rec[0]] = hist.get(rec[0], 0) + 1
            if rec[0] > max_freq:
                max_freq = rec[0]
            pares_consec += rec[7]

        categorias.append({
            "k": k,
            "nome": nome,
            "plural": plural,
            "possiveis": possiveis,
            "observadas": observadas,
            "nao_observadas": nao,
            "pct_universo": round(observadas / possiveis * 100, 4) if possiveis else 0,
            "ocorrencias_internas": internas,
            "por_concurso": comb(int(sorteadas), k),
            "esperado_medio": esperado,
            "freq_maxima": max_freq,
            "pares_consecutivos": pares_consec,
            "nunca_exibidas": len(nunca),
        })
        rankings[str(k)] = {
            "mais": [linha_de(p) for p in mais],
            "menos": [linha_de(p) for p in menos],
            "atraso": [linha_de(p) for p in atraso],
            "recente": [linha_de(p) for p in recente],
            "retorno": [linha_de(p) for p in retorno],
            "consecutivas": [linha_de(p) for p in consecutivas],
            "nunca": nunca,
        }
        histogramas[str(k)] = [
            {"vezes": vezes, "combinacoes": qtd}
            for vezes, qtd in sorted(hist.items())
        ]

    repetidos = []
    tres_ou_mais = 0
    for combo, hits in resultado_hits.items():
        if len(hits) < 2:
            continue
        hits_ord = sorted(hits, key=lambda h: h["concurso"])
        intervalos = [
            hits_ord[i]["concurso"] - hits_ord[i - 1]["concurso"]
            for i in range(1, len(hits_ord))
        ]
        consecutivos = sum(1 for d in intervalos if d == 1)
        if len(hits_ord) >= 3:
            tres_ou_mais += 1
        repetidos.append({
            "combinacao": _fmt(combo),
            "dezenas": list(combo),
            "vezes": len(hits_ord),
            "concursos": [h["concurso"] for h in hits_ord],
            "datas": [h["data"] for h in hits_ord],
            "intervalos": intervalos,
            "menor_intervalo": min(intervalos) if intervalos else None,
            "maior_intervalo": max(intervalos) if intervalos else None,
            "consecutivos": consecutivos,
        })
    repetidos.sort(key=lambda r: (-r["vezes"], r["concursos"][0]))

    base_nums = sorted({int(c) for c in concursos_da_base})
    ausentes: List[int] = []
    if base_nums:
        presente = set(base_nums)
        ausentes = [
            c for c in range(base_nums[0], base_nums[-1] + 1)
            if c not in presente
        ]
    duplicados_num = len(vistos_num) - len(set(vistos_num))

    return {
        "total_validos": total,
        "primeiro_concurso": primeiro,
        "ultimo_concurso": ultimo,
        "primeira_data": datas.get(primeiro, "") if primeiro else "",
        "ultima_data": datas.get(ultimo, "") if ultimo else "",
        "integridade": {
            "registros_lidos": len(registros),
            "validos": total,
            "invalidos": len(invalidos),
            "amostra_invalidos": invalidos[:30],
            "duplicados_numero_concurso": duplicados_num,
            "concursos_ausentes": len(ausentes),
            "amostra_ausentes": ausentes[:40],
            "faixa": [base_nums[0], base_nums[-1]] if base_nums else None,
        },
        "categorias": categorias,
        "rankings": rankings,
        "histogramas": histogramas,
        "heptetos_repetidos": {
            "resultados_unicos": len(resultado_hits),
            "resultados_repetidos": len(repetidos),
            "tres_ou_mais": tres_ou_mais,
            "lista": repetidos[:TOP],
            "lista_total": len(repetidos),
        },
    }
