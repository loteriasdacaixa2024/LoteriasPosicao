# -*- coding: utf-8 -*-
"""Retrato de um concurso, na ordem do Resumo dos Resultados.

Reusa 2a, 2a1, gaps, régua, faixas e geometria. Não recalcula essas regras.
Cada modalidade entra com o próprio volante: dezenas, mês, trevos, time ou 2º sorteio.
"""
from __future__ import annotations

import time
from collections import Counter
from typing import Any, Dict, List, Optional, Sequence

_CACHE: Dict[str, Dict[str, Any]] = {}
_CACHE_S = 45.0
_AMOSTRA_POS = 14
_NOME_POS = (
    "Primeira posição",
    "Segunda posição",
    "Terceira posição",
    "Quarta posição",
    "Quinta posição",
    "Sexta posição",
    "Sétima posição",
)


def _fmt(n: int, pad: int = 2) -> str:
    return f"{int(n):0{int(pad)}d}"


def _juntar(nums: Sequence[int], sep: str = " ", pad: int = 2) -> str:
    return sep.join(_fmt(n, pad) for n in nums)


def _qtd_linha(qtd: int, nums: Sequence[int], pad: int = 2) -> str:
    lista = _juntar(nums, pad=pad)
    n = f"{max(0, int(qtd)):02d}"
    return f"{n} | {lista}" if lista else n


def _linhas_dezenas(nums: Sequence[int], pad: int = 2) -> List[Dict[str, str]]:
    """Agrupa o que não saiu pela dezena inicial: L1=00–09 ou 01–09, e assim por diante."""
    grupos: Dict[int, List[int]] = {}
    for n in sorted(int(x) for x in nums):
        grupos.setdefault(n // 10, []).append(n)
    return [
        {
            "rotulo": f"L{faixa + 1}",
            "dezenas": f"{len(grupos[faixa]):02d} | {_juntar(grupos[faixa], pad=pad)}",
        }
        for faixa in sorted(grupos)
    ]


def _mes_curto(nome: str) -> str:
    abrev = {
        "janeiro": "Jan", "fevereiro": "Fev", "março": "Mar", "marco": "Mar",
        "abril": "Abr", "maio": "Mai", "junho": "Jun", "julho": "Jul",
        "agosto": "Ago", "setembro": "Set", "outubro": "Out",
        "novembro": "Nov", "dezembro": "Dez",
        "jan": "Jan", "fev": "Fev", "mar": "Mar", "abr": "Abr",
        "mai": "Mai", "jun": "Jun", "jul": "Jul", "ago": "Ago",
        "set": "Set", "out": "Out", "nov": "Nov", "dez": "Dez",
    }
    bruto = (nome or "").strip()
    if not bruto:
        return "—"
    return abrev.get(bruto.lower(), bruto[:3])


def _mes_cheio(nome: str) -> str:
    cheio = {
        "jan": "Janeiro", "janeiro": "Janeiro",
        "fev": "Fevereiro", "fevereiro": "Fevereiro",
        "mar": "Março", "março": "Março", "marco": "Março",
        "abr": "Abril", "abril": "Abril",
        "mai": "Maio", "maio": "Maio",
        "jun": "Junho", "junho": "Junho",
        "jul": "Julho", "julho": "Julho",
        "ago": "Agosto", "agosto": "Agosto",
        "set": "Setembro", "setembro": "Setembro",
        "out": "Outubro", "outubro": "Outubro",
        "nov": "Novembro", "novembro": "Novembro",
        "dez": "Dezembro", "dezembro": "Dezembro",
    }
    bruto = (nome or "").strip()
    return cheio.get(bruto.lower(), bruto)


def _linhas_sorteio(modality_key: str) -> List[Dict[str, Any]]:
    agora = time.time()
    guardado = _CACHE.get(modality_key)
    if guardado and agora - float(guardado["t"]) < _CACHE_S:
        return guardado["rows"]
    from analise_escolha_visual.service import AnaliseEscolhaVisualService

    lista = AnaliseEscolhaVisualService.listar_sorteios(
        modality_key, ordem="asc", limite=0, base_estatistica="geral",
    )
    if not lista.get("sucesso"):
        raise RuntimeError(lista.get("erro") or "Sem sorteios.")
    rows = list(lista.get("sorteios") or [])
    _CACHE[modality_key] = {"t": agora, "rows": rows}
    return rows


def _texto_sequencias(grupos: Sequence[Sequence[int]], pad: int = 2) -> str:
    partes = [" ".join(_fmt(n, pad) for n in g) for g in grupos if len(g) >= 2]
    return " · ".join(partes) if partes else "—"


def _texto_finais(grupos: Sequence[Sequence[int]], pad: int = 2) -> str:
    partes = [",".join(_fmt(n, pad) for n in g) for g in grupos if len(g) >= 2]
    return " · ".join(partes) if partes else "—"


def _com_conta(qtd: int, corpo: str) -> str:
    n = f"{max(0, int(qtd)):02d}"
    texto = (corpo or "").strip()
    if not texto or texto == "—":
        return n
    return f"{n} | {texto}"


def _qtd_em_grupos(grupos: Sequence[Sequence[int]]) -> int:
    return sum(len(g) for g in grupos if len(g) >= 2)


def _qtd_diagonais(grupos: Sequence[Dict[str, Any]]) -> int:
    vistos = []
    for g in grupos:
        for n in g.get("nums") or []:
            if n not in vistos and len(g.get("nums") or []) >= 2:
                vistos.append(n)
    return len(vistos)


def _texto_diagonais(grupos: Sequence[Dict[str, Any]], pad: int = 2) -> str:
    partes = []
    for g in grupos:
        nums = list(g.get("nums") or [])
        if len(nums) < 2:
            continue
        if (g.get("dir_sym") or "") == "↗" or g.get("dir") == "up":
            nums = list(reversed(nums))
        corpo = "-".join(_fmt(n, pad) for n in nums)
        sim = g.get("dir_sym") or ""
        partes.append(f"{sim} | {corpo}" if sim else corpo)
    return " · ".join(partes) if partes else "—"


def _texto_regua(posicoes: Sequence[Dict[str, Any]], pad: int = 2) -> str:
    if not posicoes:
        return "—"
    return " · ".join(
        f"P{p['posicao']} {_fmt(p['dezena'], pad)} {int(p['deslocamento']):+d}"
        for p in posicoes
        if p.get("dezena") is not None and p.get("deslocamento") is not None
    ) or "—"


def _texto_geometria(ind: Dict[str, Any], pad: int = 2) -> str:
    conc = ind.get("concentracao") or {}
    faixas = conc.get("faixas") or {}
    linhas_mais = " · ".join(str(x) for x in (conc.get("linhas_mais") or [])) or "—"
    disp = ind.get("dispersao") or {}
    dist = ind.get("distancias") or {}
    par = " – ".join(_fmt(n, pad) for n in (dist.get("par_maior") or []))
    maior = f"{dist.get('maior')}"
    if par:
        maior = f"{maior} ({par})"
    return (
        f"linhas {ind.get('linhas_fmt') or '—'} · "
        f"centro {(ind.get('centro') or {}).get('rotulo') or '—'} · "
        f"linhas {linhas_mais} · faixa {conc.get('faixa_mais') or '—'} "
        f"(esquerda {faixas.get('esquerda', 0)}, centro {faixas.get('centro', 0)}, "
        f"direita {faixas.get('direita', 0)}) · "
        f"índice {disp.get('indice', '—')} · "
        f"desvio linha {disp.get('desvio_linha', '—')} · "
        f"desvio coluna {disp.get('desvio_coluna', '—')} · "
        f"distância média {dist.get('media', '—')} · maior {maior}"
    )


def _posicoes_amostra(
    rows: Sequence[Dict[str, Any]],
    idx: int,
    dmin: int,
    dmax: int,
    npos: int,
    *,
    pad: int = 2,
    leitura: str = "na ordem de sorteio",
) -> Optional[Dict[str, Any]]:
    """O que não saiu em cada posição da ordem de sorteio.

    A amostra são os concursos anteriores ao retrato, no máximo 14.
    """
    ini = max(0, idx - _AMOSTRA_POS)
    amostra = list(rows[ini:idx])
    if not amostra or npos < 1:
        return None
    universo = set(range(int(dmin), int(dmax) + 1))
    itens = []
    for p in range(int(npos)):
        seq = []
        for s in amostra:
            nums = s.get("numeros") or []
            if len(nums) > p:
                seq.append(int(nums[p]))
        cont = Counter(seq)
        ausentes = sorted(universo - set(cont))
        vezes = max(cont.values()) if cont else 0
        repetidas = sorted(n for n, k in cont.items() if vezes > 1 and k == vezes)
        itens.append({
            "posicao": p + 1,
            "nome": _NOME_POS[p] if p < len(_NOME_POS) else f"Posição {p + 1}",
            "ausentes": len(ausentes),
            "dezenas": [_fmt(n, pad) for n in ausentes],
            "repetidas": [_fmt(n, pad) for n in repetidas],
        })
    return {
        "quantidade": len(amostra),
        "de": int(amostra[0]["concurso"]),
        "ate": int(amostra[-1]["concurso"]),
        "leitura": leitura,
        "itens": itens,
    }


def _padrao_inicial_de(sorteio: Dict[str, Any]) -> str:
    nums = sorteio.get("numeros_ordenados") or sorted(int(x) for x in (sorteio.get("numeros") or []))
    if not nums:
        return ""
    return "-".join(str(int(n) // 10) for n in nums)


def _texto_situacao(rows: Sequence[Dict[str, Any]], idx: int) -> str:
    """Mesma leitura da coluna Situação do Histórico cronológico, com a média de repetição."""
    atual = _padrao_inicial_de(rows[idx])
    if not atual:
        return "—"
    if idx == 0:
        sit = "Início"
    else:
        sit = "Mudou" if atual != _padrao_inicial_de(rows[idx - 1]) else "Mantido"
    saidas = []
    for sorteio in rows[: idx + 1]:
        if _padrao_inicial_de(sorteio) != atual:
            continue
        try:
            saidas.append(int(sorteio["concurso"]))
        except (TypeError, ValueError):
            continue
    media = None
    if len(saidas) >= 2:
        gaps = [saidas[i] - saidas[i - 1] for i in range(1, len(saidas)) if saidas[i] > saidas[i - 1]]
        if gaps:
            media = int(sum(gaps) / len(gaps) + 0.5)
    if media:
        return f"{sit} — o padrão demora em média {media} concursos para se repetir"
    return f"{sit} — este padrão ainda não repetiu"


def _inteiro_ou_nada(valor: Any) -> Optional[int]:
    if valor is None or valor == "":
        return None
    try:
        return int(valor)
    except (TypeError, ValueError):
        return None


def _sequencia_sorteada_do_concurso(modality_key: str, concurso: int) -> Dict[str, Optional[int]]:
    """Nº, Jogos e Sequência da seção Sequência sorteada em cada concurso.

    Reusa o cálculo já cacheado do Panorama. Não altera essa seção.
    """
    vazio = {"numero_padrao": None, "jogos_padrao": None, "sequencia_n": None}
    try:
        from analise_inteligentes_diadesorte.service import make_inteligentes_service

        payload = make_inteligentes_service(modality_key).sequencias_sorteadas(base="geral")
    except Exception:
        return vazio
    if not payload.get("sucesso"):
        return vazio
    alvo = int(concurso)
    row = None
    for item in payload.get("linhas") or []:
        if _inteiro_ou_nada(item.get("concurso")) == alvo:
            row = item
            break
    if not row:
        return vazio
    return {
        "numero_padrao": _inteiro_ou_nada(row.get("n_padrao")),
        "jogos_padrao": _inteiro_ou_nada(row.get("jogos_possiveis")),
        "sequencia_n": _inteiro_ou_nada(row.get("sequencia_n")),
    }


def retrato_concurso(modality_key: str, concurso: Optional[int] = None) -> Dict[str, Any]:
    """Um concurso. A lista `itens` já sai na ordem em que a página mostra."""
    key = (modality_key or "").strip().lower()
    try:
        rows = _linhas_sorteio(key)
    except Exception as exc:
        return {"sucesso": False, "erro": str(exc)}
    if not rows:
        return {"sucesso": False, "erro": "Sem concursos."}

    idx = len(rows) - 1
    if concurso is not None:
        achou = None
        for i, s in enumerate(rows):
            if int(s["concurso"]) == int(concurso):
                achou = i
                break
        if achou is None:
            return {"sucesso": False, "erro": f"Concurso {concurso} não encontrado."}
        idx = achou

    alvo = rows[idx]
    anterior = rows[idx - 1]["numeros"] if idx else []
    numeros = [int(x) for x in (alvo.get("numeros") or [])]
    crescente = [int(x) for x in (alvo.get("numeros_ordenados") or sorted(numeros))]

    from analise_escolha_visual.enriquecimento.motor import conjuntos_concurso
    from analise_escolha_visual.enriquecimento.regras_2a1 import montar_linha_2a1
    from analise_estudos.specs import get_estudos_config
    from analise_gaps_ciclo.core import (
        analisar_regua_combinacoes,
        gaps_de,
        gaps_sequencia,
        padrao_gaps,
    )
    from analise_gaps_ciclo.geometria import indicadores_de, layout_de

    cfg = get_estudos_config(key)
    dmin = int(cfg["dezena_min"])
    dmax = int(cfg["dezena_max"])
    cols = int(cfg.get("volante_cols") or 10)
    pad = 1 if int(cfg.get("pad_width") or 2) < 2 else 2
    colunas = key == "supersete"
    det = conjuntos_concurso(
        numeros,
        anterior,
        com_cruzamentos=False,
        com_diagonais=True,
        dmin=dmin,
        dmax=dmax,
        cols=cols,
    )
    fora = montar_linha_2a1(numeros, anterior, dmin=dmin, dmax=dmax, cols=cols)
    basicos = det.get("basicos") or {}

    classificado = padrao_gaps(gaps_de(numeros)) or "—"
    ordem_gaps = padrao_gaps(gaps_sequencia(numeros)) or "—"

    ordenados = [list(s.get("numeros_ordenados") or []) for s in rows]
    combos = [crescente] + ordenados[:idx] + ordenados[idx + 1:]
    regua = analisar_regua_combinacoes(combos, limite_linhas=1)
    reg_txt = _texto_regua(((regua.get("ultimo") or {}).get("posicoes") or []), pad)

    pares = (basicos.get("pares") or {}).get("dezenas") or []
    impares = (basicos.get("impares") or {}).get("dezenas") or []
    digitos = det.get("digitos_unicos") or []
    if colunas:
        padrao = "-".join(_fmt(n, pad) for n in numeros) or "—"
        padrao_final = ""
    else:
        from analise_inteligentes_diadesorte.service import padrao_final as _padrao_final

        padrao = " ".join(str(int(n) // 10) for n in crescente) or "—"
        padrao_final = _padrao_final(crescente) or "—"
    geo = _texto_geometria(indicadores_de(numeros if colunas else crescente, layout_de(key)), pad)

    nome_mes = (alvo.get("mes_nome") or "").strip()
    extra = None
    trevos = [int(x) for x in (alvo.get("trevos_ordem") or [])]
    if trevos:
        extra = {"rotulo": "Trevos:", "valor": _juntar(trevos, pad=pad)}
    time_nome = str(alvo.get("time_nome") or "").strip()
    if time_nome and extra is None:
        extra = {"rotulo": "Time:", "valor": time_nome}
    nums2 = [int(x) for x in (alvo.get("numeros2") or [])]
    cres2 = [int(x) for x in (alvo.get("numeros2_ordenados") or sorted(nums2))]
    mes_cor = ""
    if key == "diadesorte" and nome_mes:
        from diadesorte.meses_cores import cor_do_mes

        mes_cor = cor_do_mes(mes_nome=nome_mes)
    saida = {
        "sucesso": True,
        "concurso": int(alvo["concurso"]),
        "concursos": [int(s["concurso"]) for s in rows],
        "pad": pad,
        "modo": "colunas" if colunas else "dezenas",
        "resultado_ordem": _juntar(numeros, pad=pad),
        "resultado_crescente": _juntar(crescente, pad=pad),
        "resultado2_ordem": _juntar(nums2, pad=pad) if nums2 else "",
        "resultado2_crescente": _juntar(cres2, pad=pad) if cres2 else "",
        "tem_mes": bool(nome_mes),
        "mes": _mes_curto(nome_mes),
        "mes_cor": mes_cor,
        "extra": extra,
        "nao_sairam": [
            _qtd_linha(len(fora.get("pares") or []), fora.get("pares") or [], pad),
            _qtd_linha(len(fora.get("impares") or []), fora.get("impares") or [], pad),
        ],
        "nao_sairam_linhas": _linhas_dezenas(
            list(fora.get("pares") or []) + list(fora.get("impares") or []),
            pad,
        ),
        "pares": _qtd_linha(len(pares), pares, pad),
        "impares": _qtd_linha(len(impares), impares, pad),
        "repetido": _qtd_linha(len(fora.get("repetidos") or []), fora.get("repetidos") or [], pad),
        "sequencia": _com_conta(
            _qtd_em_grupos(fora.get("sequencias") or []),
            _texto_sequencias(fora.get("sequencias") or [], pad),
        ),
        "finais": _com_conta(
            _qtd_em_grupos(fora.get("finais") or []),
            _texto_finais(fora.get("finais") or [], pad),
        ),
        "diagonais": _com_conta(
            _qtd_diagonais(fora.get("diagonais") or []),
            _texto_diagonais(fora.get("diagonais") or [], pad),
        ),
        "gaps_classificado": classificado.split() if classificado and classificado != "—" else [],
        "gaps_ordem": ordem_gaps.split() if ordem_gaps and ordem_gaps != "—" else [],
        "soma": str(det.get("soma") if det.get("soma") is not None else "—"),
        "padrao": padrao,
        "padrao_final": padrao_final,
        "situacao": "" if colunas else _texto_situacao(rows, idx),
        "digitos": (
            f"{len(digitos):02d} | {' '.join(str(d) for d in digitos)}"
            if digitos else "—"
        ),
        "geometria": geo,
        "regua": reg_txt,
        "posicoes": _posicoes_amostra(
            rows, idx, dmin, dmax, len(numeros),
            pad=pad,
            leitura="coluna a coluna" if colunas else "na ordem de sorteio",
        ),
    }
    if key == "diadesorte":
        saida["tem_sequencia_sorteada"] = True
        saida.update(_sequencia_sorteada_do_concurso(key, int(alvo["concurso"])))
    return saida


def retrato_dezenas(
    modality_key: str,
    numeros: Sequence[int],
    anterior: Optional[Sequence[int]] = None,
    mes_nome: str = "",
) -> Dict[str, Any]:
    """O mesmo retrato do resumo, calculado sobre um conjunto de dezenas."""
    key = (modality_key or "").strip().lower()
    from analise_escolha_visual.enriquecimento.motor import conjuntos_concurso
    from analise_escolha_visual.enriquecimento.regras_2a1 import montar_linha_2a1
    from analise_estudos.specs import get_estudos_config
    from analise_gaps_ciclo.core import gaps_de, gaps_sequencia, padrao_gaps

    cfg = get_estudos_config(key)
    dmin = int(cfg["dezena_min"])
    dmax = int(cfg["dezena_max"])
    cols = int(cfg.get("volante_cols") or 10)
    pad = 1 if int(cfg.get("pad_width") or 2) < 2 else 2
    nums = []
    for n in numeros or []:
        try:
            v = int(n)
        except (TypeError, ValueError):
            continue
        if dmin <= v <= dmax and v not in nums:
            nums.append(v)
    ant = []
    for n in anterior or []:
        try:
            ant.append(int(n))
        except (TypeError, ValueError):
            continue
    crescente = sorted(nums)
    det = conjuntos_concurso(
        nums, ant, com_cruzamentos=False, com_diagonais=True,
        dmin=dmin, dmax=dmax, cols=cols,
    )
    fora = montar_linha_2a1(nums, ant, dmin=dmin, dmax=dmax, cols=cols)
    basicos = det.get("basicos") or {}
    classificado = padrao_gaps(gaps_de(nums)) or "—"
    ordem_gaps = padrao_gaps(gaps_sequencia(nums)) or "—"
    pares = (basicos.get("pares") or {}).get("dezenas") or []
    impares = (basicos.get("impares") or {}).get("dezenas") or []
    digitos = det.get("digitos_unicos") or []
    if key == "supersete":
        padrao = "-".join(_fmt(n, pad) for n in nums) or "—"
        padrao_final = ""
    else:
        from analise_inteligentes_diadesorte.service import padrao_final as _padrao_final

        padrao = " ".join(str(int(n) // 10) for n in crescente) or "—"
        padrao_final = _padrao_final(crescente) or "—"
    nome_mes = _mes_cheio(mes_nome)
    mes_cor = ""
    if key == "diadesorte" and nome_mes:
        from diadesorte.meses_cores import cor_do_mes

        mes_cor = cor_do_mes(mes_nome=nome_mes)
    return {
        "sucesso": True,
        "pad": pad,
        "modo": "colunas" if key == "supersete" else "dezenas",
        "resultado_ordem": _juntar(nums, pad=pad),
        "resultado_crescente": _juntar(crescente, pad=pad),
        "tem_mes": bool(nome_mes),
        "mes": _mes_curto(nome_mes),
        "mes_cor": mes_cor,
        "nao_sairam": [
            _qtd_linha(len(fora.get("pares") or []), fora.get("pares") or [], pad),
            _qtd_linha(len(fora.get("impares") or []), fora.get("impares") or [], pad),
        ],
        "nao_sairam_linhas": _linhas_dezenas(
            list(fora.get("pares") or []) + list(fora.get("impares") or []),
            pad,
        ),
        "pares": _qtd_linha(len(pares), pares, pad),
        "impares": _qtd_linha(len(impares), impares, pad),
        "repetido": _qtd_linha(len(fora.get("repetidos") or []), fora.get("repetidos") or [], pad),
        "sequencia": _com_conta(
            _qtd_em_grupos(fora.get("sequencias") or []),
            _texto_sequencias(fora.get("sequencias") or [], pad),
        ),
        "finais": _com_conta(
            _qtd_em_grupos(fora.get("finais") or []),
            _texto_finais(fora.get("finais") or [], pad),
        ),
        "diagonais": _com_conta(
            _qtd_diagonais(fora.get("diagonais") or []),
            _texto_diagonais(fora.get("diagonais") or [], pad),
        ),
        "gaps_classificado": classificado.split() if classificado and classificado != "—" else [],
        "gaps_ordem": ordem_gaps.split() if ordem_gaps and ordem_gaps != "—" else [],
        "soma": str(det.get("soma") if det.get("soma") is not None else "—"),
        "padrao": padrao,
        "padrao_final": padrao_final,
        "situacao": "",
        "digitos": (
            f"{len(digitos):02d} | {' '.join(str(d) for d in digitos)}"
            if digitos else "—"
        ),
    }


def retratos_apostas(
    modality_key: str,
    concurso_anterior: int,
    apostas: Sequence[Dict[str, Any]],
) -> Dict[str, Any]:
    """Um retrato por aposta, e outro do conjunto, contra o concurso de referência."""
    rows = _linhas_sorteio(modality_key)
    anterior: List[int] = []
    for sorteio in rows:
        try:
            numero = int(sorteio["concurso"])
        except (TypeError, ValueError, KeyError):
            continue
        if numero == int(concurso_anterior):
            anterior = [int(x) for x in (sorteio.get("numeros") or [])]
            break
    itens = []
    todas: List[int] = []
    meses: List[str] = []
    for ap in apostas or []:
        dezenas = ap.get("dezenas") if isinstance(ap, dict) else ap
        mes = ""
        if isinstance(ap, dict):
            mes = str(ap.get("mes_nome") or ap.get("mes") or "").strip()
        itens.append(retrato_dezenas(modality_key, dezenas or [], anterior, mes))
        for n in dezenas or []:
            try:
                todas.append(int(n))
            except (TypeError, ValueError):
                continue
        if mes:
            meses.append(mes)
    mes_conjunto = meses[0] if meses and all(m == meses[0] for m in meses) else ""
    return {
        "sucesso": True,
        "itens": itens,
        "conjunto": retrato_dezenas(modality_key, todas, anterior, mes_conjunto),
    }
