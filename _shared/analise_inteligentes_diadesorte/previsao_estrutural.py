# -*- coding: utf-8 -*-
"""Previsão estrutural dos padrões iniciais.

A lista de partida é a probabilidade teórica (combinações do padrão / universo).
Os outros métodos só entram na lista do próximo concurso se, num teste para
frente, cobrirem o top 5 mais vezes do que essa lista. O teste de cada concurso
usa somente os sorteios anteriores.
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict, deque
from typing import Any, Dict, List, Optional, Sequence, Tuple

from analise_inteligentes_diadesorte.service import (
    _gerar_padroes_teoricos,
    descricao_bma_do_padrao,
    jogos_possiveis_padrao,
    padrao_inicial,
)

_CACHE: Dict[Tuple[Any, ...], Dict[str, Any]] = {}
_K_ENCOLHIMENTO = 200
_AQUECIMENTO = 100
_TOPOS = (1, 5, 10)

_METODOS: Tuple[Tuple[str, str], ...] = (
    ("teoria", "Probabilidade teórica"),
    ("encolhida", "Frequência encolhida"),
    ("transicao", "Transição da forma"),
    ("janela10", "Últimos 10"),
    ("janela20", "Últimos 20"),
    ("janela50", "Últimos 50"),
    ("janela100", "Últimos 100"),
    ("atraso", "Atraso contra a espera"),
)


def _norm(padrao: str) -> str:
    digs = [x for x in str(padrao or "").replace(",", " ").split() if x.strip().isdigit()]
    return " ".join(digs)


def _r(valor: float, casas: int = 2) -> float:
    return round(float(valor), casas)


def _pct(parte: int, total: int) -> float:
    if total <= 0:
        return 0.0
    return _r(100.0 * parte / total, 1)


def _txt_pct(valor: float) -> str:
    return f"{float(valor):.1f}".replace(".", ",")


def _txt_int(valor: int) -> str:
    return f"{int(valor):,}".replace(",", ".")


def _cronologia(linhas: Sequence[Dict[str, Any]]) -> List[str]:
    """listar_resultados vem do mais recente para o mais antigo."""
    out: List[str] = []
    for linha in reversed(list(linhas)):
        pad = _norm(str(linha.get("padrao_inicial") or ""))
        if not pad:
            dez = []
            for n in linha.get("dezenas") or []:
                try:
                    dez.append(int(n))
                except (TypeError, ValueError):
                    continue
            pad = padrao_inicial(sorted(dez)) if dez else ""
        if pad:
            out.append(pad)
    return out


def _ordenar(chaves: Sequence[str], score, p_teo: Dict[str, float]) -> List[str]:
    return sorted(chaves, key=lambda p: (-float(score(p)), -float(p_teo.get(p) or 0), p))


def _cobertura(ordem: Sequence[str], atual: str) -> Dict[int, int]:
    try:
        pos = ordem.index(atual)
    except ValueError:
        pos = 10 ** 9
    return {k: 1 if pos < k else 0 for k in _TOPOS}


def montar_previsao_estrutural(svc, *, base: str = "geral") -> Dict[str, Any]:
    t0 = time.perf_counter()
    lim = svc._limites()
    dmin = int(lim["min_dezena"])
    dmax = int(lim["max_dezena"])
    tamanho = int(lim["tamanho_jogo"])
    universo = math.comb(dmax - dmin + 1, tamanho)

    dados = svc.listar_resultados(janela=0, base=base)
    if not dados.get("sucesso"):
        return dados
    cron = _cronologia(dados.get("linhas") or [])
    n = len(cron)
    ultimo = dados.get("ultimo_concurso")
    chave = (
        getattr(svc, "modality_key", ""),
        str(base or "geral"),
        int(ultimo or 0),
        n,
        dmin,
        dmax,
        tamanho,
        _K_ENCOLHIMENTO,
        _AQUECIMENTO,
    )
    hit = _CACHE.get(chave)
    if hit:
        out = dict(hit)
        out["cache_hit"] = True
        out["elapsed_ms"] = int((time.perf_counter() - t0) * 1000)
        return out

    teoricos = _gerar_padroes_teoricos(tamanho, min_dezena=dmin, max_dezena=dmax)
    vistos = set(teoricos)
    extras = sorted({p for p in cron if p not in vistos})
    padroes = list(teoricos) + extras
    if not padroes or not cron or universo <= 0:
        return {"sucesso": False, "erro": "Sem padrões ou sem concursos para a previsão estrutural."}

    jogos = {
        p: int(jogos_possiveis_padrao(p, min_dezena=dmin, max_dezena=dmax))
        for p in padroes
    }
    p_teo = {p: (jogos[p] / float(universo)) for p in padroes}
    forma = {p: descricao_bma_do_padrao(p) for p in padroes}

    freq: Counter = Counter()
    ultimo_idx: Dict[str, int] = {}
    trans: Dict[str, Counter] = defaultdict(Counter)
    saidas_forma: Counter = Counter()
    janela: deque = deque()
    c10: Counter = Counter()
    c20: Counter = Counter()
    c50: Counter = Counter()
    c100: Counter = Counter()
    contagens = {"10": c10, "20": c20, "50": c50, "100": c100}

    acertos = {mid: {k: 0 for k in _TOPOS} for mid, _nome in _METODOS}
    testados = 0

    def empurrar(pad: str) -> None:
        janela.append(pad)
        for cont in contagens.values():
            cont[pad] += 1
        tamanho_janela = len(janela)
        if tamanho_janela > 10:
            c10[janela[-11]] -= 1
        if tamanho_janela > 20:
            c20[janela[-21]] -= 1
        if tamanho_janela > 50:
            c50[janela[-51]] -= 1
        if tamanho_janela > 100:
            antigo = janela.popleft()
            c100[antigo] -= 1

    def listas(t: int, anterior: str) -> Dict[str, List[str]]:
        k_enc = _K_ENCOLHIMENTO

        def s_teo(p: str) -> float:
            return p_teo[p]

        def s_enc(p: str) -> float:
            return (freq[p] + k_enc * p_teo[p]) / (t + k_enc)

        def s_janela(cont: Counter):
            def _s(p: str) -> float:
                return float(cont[p])
            return _s

        def s_atraso(p: str) -> float:
            peso = p_teo[p]
            if peso <= 0:
                return -1e18
            visto = ultimo_idx.get(p)
            atraso = t if visto is None else (t - 1 - visto)
            return atraso - (1.0 / peso)

        forma_ant = forma.get(anterior) or descricao_bma_do_padrao(anterior)
        total_forma = int(saidas_forma[forma_ant])

        def s_trans(p: str) -> float:
            if total_forma <= 0:
                return 0.0
            taxa = trans[forma_ant][forma[p]] / float(total_forma)
            return taxa * p_teo[p]

        return {
            "teoria": _ordenar(padroes, s_teo, p_teo),
            "encolhida": _ordenar(padroes, s_enc, p_teo),
            "transicao": _ordenar(padroes, s_trans, p_teo),
            "janela10": _ordenar(padroes, s_janela(c10), p_teo),
            "janela20": _ordenar(padroes, s_janela(c20), p_teo),
            "janela50": _ordenar(padroes, s_janela(c50), p_teo),
            "janela100": _ordenar(padroes, s_janela(c100), p_teo),
            "atraso": _ordenar(padroes, s_atraso, p_teo),
        }

    for t, pad in enumerate(cron):
        if t >= _AQUECIMENTO:
            anterior = cron[t - 1]
            for mid, ordem in listas(t, anterior).items():
                cob = _cobertura(ordem, pad)
                for topo, ponto in cob.items():
                    acertos[mid][topo] += ponto
            testados += 1
        if t > 0:
            origem = forma[cron[t - 1]]
            trans[origem][forma[pad]] += 1
            saidas_forma[origem] += 1
        freq[pad] += 1
        ultimo_idx[pad] = t
        empurrar(pad)

    ordem_teo = _ordenar(padroes, lambda p: p_teo[p], p_teo)
    pos_teo = {p: i + 1 for i, p in enumerate(ordem_teo)}

    def linha_back(mid: str, titulo: str, ordem_teste: int) -> Dict[str, Any]:
        return {
            "id": mid,
            "titulo": titulo,
            "ordem": ordem_teste,
            "testados": testados,
            "top1": acertos[mid][1],
            "top5": acertos[mid][5],
            "top10": acertos[mid][10],
            "pct1": _pct(acertos[mid][1], testados),
            "pct5": _pct(acertos[mid][5], testados),
            "pct10": _pct(acertos[mid][10], testados),
        }

    backtest = [
        linha_back(mid, titulo, i + 1)
        for i, (mid, titulo) in enumerate(_METODOS)
    ]
    por_id = {row["id"]: row for row in backtest}
    base_top5 = int(por_id["teoria"]["top5"])
    candidatos = [row for row in backtest if row["id"] != "teoria" and int(row["top5"]) > base_top5]
    if candidatos:
        escolhido = max(candidatos, key=lambda row: (int(row["top5"]), int(row["top10"]), int(row["top1"])))
        texto = (
            f"No teste para frente, {escolhido['titulo']} colocou o padrão seguinte "
            f"no top 5 em {_txt_pct(escolhido['pct5'])}% dos concursos "
            f"({_txt_int(escolhido['top5'])} de {_txt_int(testados)}). "
            f"A probabilidade teórica ficou em {_txt_pct(por_id['teoria']['pct5'])}%. "
            "A lista de candidatos usa esse método. O teste olha só concursos passados "
            "e não garante o próximo sorteio."
        )
        metodo_id = str(escolhido["id"])
    else:
        metodo_id = "teoria"
        texto = (
            f"Nenhum outro método cobriu o top 5 mais vezes do que a probabilidade teórica "
            f"({_txt_pct(por_id['teoria']['pct5'])}% · {_txt_int(por_id['teoria']['top5'])} de {_txt_int(testados)}). "
            "A lista para o próximo concurso é a teórica: os padrões com mais combinações."
        )

    listas_finais = listas(n, cron[-1])
    # Mesmo Nº da aba Padrões II: frequência, depois jogos, depois o texto do padrão.
    ordem_cat = sorted(
        padroes,
        key=lambda p: (-int(freq[p]), -int(jogos[p]), p),
    )
    n_catalogo = {p: i + 1 for i, p in enumerate(ordem_cat)}

    def item_top(mid: str, pos: int, pad: str) -> Dict[str, Any]:
        return {
            "pos": pos,
            "n_padrao": n_catalogo.get(pad),
            "padrao": pad,
            "forma": forma[pad],
            "jogos": jogos[pad],
            "p_teo_pct": _r(100.0 * p_teo[pad], 2),
            "vezes": int(freq[pad]),
        }

    proximos = {
        mid: [item_top(mid, i + 1, pad) for i, pad in enumerate(ordem[:10])]
        for mid, ordem in listas_finais.items()
    }

    linhas_tab: List[Dict[str, Any]] = []
    for pad in ordem_teo:
        peso = p_teo[pad]
        vezes = int(freq[pad])
        esperado = n * peso
        visto = ultimo_idx.get(pad)
        atraso = None if visto is None else (n - 1 - visto)
        espera = (1.0 / peso) if peso > 0 else None
        excesso = None if atraso is None or espera is None else (atraso - espera)
        linhas_tab.append({
            "pos": pos_teo[pad],
            "padrao": pad,
            "forma": forma[pad],
            "jogos": jogos[pad],
            "p_teo_pct": _r(100.0 * peso, 2),
            "vezes": vezes,
            "esperado": _r(esperado, 2),
            "diferenca": _r(vezes - esperado, 2),
            "atraso": atraso,
            "espera": None if espera is None else _r(espera, 1),
            "excesso": None if excesso is None else _r(excesso, 1),
            "j10": int(c10[pad]),
            "j20": int(c20[pad]),
            "j50": int(c50[pad]),
            "j100": int(c100[pad]),
        })

    forma_ultima = forma[cron[-1]]
    total_seguintes = int(saidas_forma[forma_ultima])
    transicoes = []
    if total_seguintes:
        for forma_seg, qtd in trans[forma_ultima].most_common():
            transicoes.append({
                "forma": forma_seg,
                "vezes": int(qtd),
                "pct": _pct(int(qtd), total_seguintes),
            })

    payload = {
        "sucesso": True,
        "base": base,
        "total_concursos": n,
        "total_padroes": len(padroes),
        "universo": int(universo),
        "soma_jogos": int(sum(jogos.values())),
        "k_encolhimento": _K_ENCOLHIMENTO,
        "aquecimento": _AQUECIMENTO,
        "testados": testados,
        "ultimo_concurso": int(ultimo) if ultimo is not None else None,
        "ultimo_padrao": cron[-1],
        "ultimo_forma": forma_ultima,
        "veredito": {
            "metodo": metodo_id,
            "titulo": por_id[metodo_id]["titulo"],
            "texto": texto,
        },
        "backtest": backtest,
        "proximos": proximos,
        "transicoes": transicoes,
        "transicoes_total": total_seguintes,
        "padroes": linhas_tab,
        "api": "/analise/api/inteligentes/previsao-estrutural",
    }
    _CACHE[chave] = payload
    if len(_CACHE) > 8:
        for old in list(_CACHE.keys())[:-4]:
            _CACHE.pop(old, None)
    out = dict(payload)
    out["cache_hit"] = False
    out["elapsed_ms"] = int((time.perf_counter() - t0) * 1000)
    return out
