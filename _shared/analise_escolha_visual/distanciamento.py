# -*- coding: utf-8 -*-
"""Fingerprint e score de distanciamento — mesmas regras do Resumo dos Resultados."""
from __future__ import annotations

from collections import Counter
from typing import Any, Dict, List, Optional, Sequence, Tuple

from analise_escolha_visual import distanciamento_config as cfg
from analise_escolha_visual.sequencias_consecutivas import (
    grupos_consecutivos,
    perfil_combinacao,
)


def _lista_int(vals: Sequence[Any]) -> List[int]:
    out: List[int] = []
    for v in vals or []:
        try:
            out.append(int(v))
        except (TypeError, ValueError):
            continue
    return out


def _gaps_chave(vals: Sequence[Any]) -> str:
    if not vals:
        return ""
    if isinstance(vals, str):
        return " ".join(str(vals).split())
    return " ".join(str(int(x)) for x in vals)


def _qtd_de_linha(txt: Any) -> int:
    """Extrai a quantidade de 'NN | …' ou conta tokens numéricos."""
    s = str(txt or "").strip()
    if not s or s == "—":
        return 0
    if "|" in s:
        head = s.split("|", 1)[0].strip()
        try:
            return int(head)
        except ValueError:
            pass
    return len([t for t in s.replace(",", " ").split() if t.lstrip("-").isdigit()])


def _ocupacao_linhas(dezenas: Sequence[int]) -> Dict[str, int]:
    c: Counter = Counter()
    for n in dezenas:
        c[f"L{int(n) // 10 + 1}"] += 1
    return dict(c)


def _geo_nums(ind: Dict[str, Any]) -> Dict[str, float]:
    conc = ind.get("concentracao") or {}
    faixas = conc.get("faixas") or {}
    disp = ind.get("dispersao") or {}
    dist = ind.get("distancias") or {}
    centro = ind.get("centro") or {}
    return {
        "indice": float(disp.get("indice") or 0),
        "desvio_linha": float(disp.get("desvio_linha") or 0),
        "desvio_coluna": float(disp.get("desvio_coluna") or 0),
        "dist_media": float(dist.get("media") or 0),
        "dist_maior": float(dist.get("maior") or 0),
        "faixa_e": float(faixas.get("esquerda") or 0),
        "faixa_c": float(faixas.get("centro") or 0),
        "faixa_d": float(faixas.get("direita") or 0),
        "linhas_ocup": float(ind.get("linhas_ocupadas") or len(ind.get("linhas_fmt") or "") or 0),
        "centro_linha": float(centro.get("linha") or 0),
        "centro_coluna": float(centro.get("coluna") or 0),
    }


def _regua_deslocs(posicoes: Sequence[Dict[str, Any]]) -> Tuple[int, ...]:
    out = []
    for p in posicoes or []:
        try:
            out.append(int(p.get("deslocamento")))
        except (TypeError, ValueError):
            continue
    return tuple(out)


def fingerprint_dezenas(
    modality_key: str,
    dezenas: Sequence[int],
    *,
    anterior: Optional[Sequence[int]] = None,
    mes_nome: str = "",
    refs_regua: Optional[Sequence[Optional[int]]] = None,
) -> Dict[str, Any]:
    """Perfil comparável ao Resumo, para uma aposta ou um concurso."""
    from analise_escolha_visual.enriquecimento.motor import conjuntos_concurso
    from analise_escolha_visual.enriquecimento.regras_2a1 import montar_linha_2a1
    from analise_estudos.specs import get_estudos_config
    from analise_gaps_ciclo.core import gaps_de, gaps_sequencia, padrao_gaps
    from analise_gaps_ciclo.geometria import indicadores_de, layout_de
    from analise_inteligentes_diadesorte.service import (
        jogos_possiveis_padrao,
        padrao_final as _padrao_final,
    )
    from resumo_modalidade.concurso import (
        _com_conta,
        _linhas_dezenas,
        _qtd_diagonais,
        _qtd_em_grupos,
        _qtd_linha,
        _texto_diagonais,
        _texto_finais,
        _texto_geometria,
        _texto_sequencias,
    )

    key = (modality_key or "").strip().lower()
    est = get_estudos_config(key)
    dmin = int(est["dezena_min"])
    dmax = int(est["dezena_max"])
    cols = int(est.get("volante_cols") or 10)
    pad = 1 if int(est.get("pad_width") or 2) < 2 else 2

    nums = []
    for n in dezenas or []:
        try:
            v = int(n)
        except (TypeError, ValueError):
            continue
        if dmin <= v <= dmax and v not in nums:
            nums.append(v)
    crescente = sorted(nums)
    ant = _lista_int(anterior or [])

    det = conjuntos_concurso(
        nums, ant, com_cruzamentos=False, com_diagonais=True,
        dmin=dmin, dmax=dmax, cols=cols,
    )
    fora = montar_linha_2a1(nums, ant, dmin=dmin, dmax=dmax, cols=cols)
    basicos = det.get("basicos") or {}
    pares = (basicos.get("pares") or {}).get("dezenas") or []
    impares = (basicos.get("impares") or {}).get("dezenas") or []
    digitos = det.get("digitos_unicos") or []

    gaps_c = padrao_gaps(gaps_de(nums)) or ""
    gaps_o = padrao_gaps(gaps_sequencia(nums)) or ""
    padrao = " ".join(str(int(n) // 10) for n in crescente) if crescente else ""
    padrao_final = _padrao_final(crescente) if crescente else ""

    grupos = grupos_consecutivos(crescente)
    perfil = perfil_combinacao(grupos)
    ind = indicadores_de(crescente, layout_de(key))
    geo_txt = _texto_geometria(ind, pad)
    geo_n = _geo_nums(ind)

    regua_deslocs: Tuple[int, ...] = ()
    regua_txt = "—"
    if refs_regua is not None and crescente:
        from resumo_modalidade.concurso import _texto_regua

        pos = []
        for i, n in enumerate(crescente):
            ref = refs_regua[i] if i < len(refs_regua) else None
            if ref is None:
                continue
            pos.append({
                "posicao": i + 1,
                "dezena": n,
                "deslocamento": int(n) - int(ref),
            })
        regua_deslocs = _regua_deslocs(pos)
        regua_txt = _texto_regua(pos, pad)

    jogos = 0
    if padrao:
        try:
            jogos = int(jogos_possiveis_padrao(padrao, min_dezena=dmin, max_dezena=dmax) or 0)
        except Exception:
            jogos = 0

    mes_abrev = ""
    if mes_nome:
        from resumo_modalidade.concurso import _mes_curto
        mes_abrev = _mes_curto(mes_nome)

    return {
        "dezenas": crescente,
        "padrao": padrao,
        "padrao_final": padrao_final,
        "gaps_classificado": _gaps_chave(gaps_c.split() if gaps_c else []),
        "gaps_ordem": _gaps_chave(gaps_o.split() if gaps_o else []),
        "soma": str(int(det.get("soma") or sum(crescente))),
        "pares_qtd": len(pares),
        "impares_qtd": len(impares),
        "pares_txt": _qtd_linha(len(pares), pares, pad),
        "impares_txt": _qtd_linha(len(impares), impares, pad),
        "linhas_l": _ocupacao_linhas(crescente),
        "repetido_qtd": len(fora.get("repetidos") or []),
        "sequencia_chave": perfil.get("chave") or "nenhuma",
        "sequencia_rotulo": perfil.get("rotulo") or "Sem sequência",
        "sequencia_txt": _com_conta(
            _qtd_em_grupos(fora.get("sequencias") or []),
            _texto_sequencias(fora.get("sequencias") or [], pad),
        ),
        "finais_qtd": _qtd_em_grupos(fora.get("finais") or []),
        "diagonais_qtd": _qtd_diagonais(fora.get("diagonais") or []),
        "diagonais_txt": _texto_diagonais(fora.get("diagonais") or [], pad),
        "finais_txt": _texto_finais(fora.get("finais") or [], pad),
        "digitos_qtd": len(digitos),
        "mes": mes_abrev,
        "jogos": jogos,
        "regua": regua_txt,
        "regua_deslocs": regua_deslocs,
        "geometria": geo_txt,
        "geometria_nums": geo_n,
        "nao_sairam_linhas": _linhas_dezenas(
            list(fora.get("pares") or []) + list(fora.get("impares") or []),
            pad,
        ),
    }


def fingerprint_concurso(modality_key: str, concurso: Optional[int] = None) -> Dict[str, Any]:
    """Perfil do concurso (padrão: último), alinhado ao Resumo."""
    from resumo_modalidade.concurso import retrato_concurso

    retrato = retrato_concurso(modality_key, concurso)
    if not retrato.get("sucesso"):
        return {"sucesso": False, "erro": retrato.get("erro") or "Sem retrato."}

    dezenas = []
    for tok in str(retrato.get("resultado_crescente") or "").split():
        if tok.isdigit():
            dezenas.append(int(tok))

    from resumo_modalidade.concurso import _linhas_sorteio

    rows = _linhas_sorteio(modality_key)
    alvo = int(retrato["concurso"])
    idx = next(
        (i for i, s in enumerate(rows) if int(s["concurso"]) == alvo),
        len(rows) - 1,
    )
    anterior = [int(x) for x in (rows[idx - 1].get("numeros") or [])] if idx > 0 else []

    refs = None
    try:
        from analise_gaps_ciclo.core import analisar_regua_combinacoes

        ordenados = [list(s.get("numeros_ordenados") or []) for s in rows]
        crescente = sorted(dezenas)
        combos = [crescente] + ordenados[:idx] + ordenados[idx + 1:]
        regua = analisar_regua_combinacoes(combos, limite_linhas=1)
        refs = [p.get("referencia") for p in (regua.get("referencias") or [])]
    except Exception:
        refs = None

    mes = str(retrato.get("mes") or "")
    fp = fingerprint_dezenas(
        modality_key, dezenas, anterior=anterior, mes_nome=mes, refs_regua=refs,
    )
    fp["sucesso"] = True
    fp["concurso"] = alvo
    fp["numero_padrao"] = retrato.get("numero_padrao")  # contexto
    fp["jogos_padrao"] = retrato.get("jogos_padrao")
    fp["sequencia_n"] = retrato.get("sequencia_n")
    fp["situacao"] = retrato.get("situacao")
    # Preferir jogos do catálogo do Resumo quando disponível
    if retrato.get("jogos_padrao") is not None:
        try:
            fp["jogos"] = int(retrato["jogos_padrao"])
        except (TypeError, ValueError):
            pass
    # Alinhar hard keys ao texto exibido no Resumo
    fp["padrao"] = str(retrato.get("padrao") or fp["padrao"])
    fp["padrao_final"] = str(retrato.get("padrao_final") or fp["padrao_final"])
    fp["soma"] = str(retrato.get("soma") or fp["soma"])
    fp["gaps_classificado"] = _gaps_chave(retrato.get("gaps_classificado") or [])
    fp["gaps_ordem"] = _gaps_chave(retrato.get("gaps_ordem") or [])
    return fp


def referencias_hard(
    modality_key: str,
    k: int = cfg.K_PADRAO,
) -> List[Dict[str, Any]]:
    """Últimos K concursos (mais recente primeiro) para regra rígida."""
    from resumo_modalidade.concurso import _linhas_sorteio

    rows = _linhas_sorteio(modality_key)
    if not rows:
        return []
    k = max(cfg.K_MIN, min(cfg.K_MAX, int(k or 1)))
    alvos = list(reversed(rows[-k:]))
    out = []
    for s in alvos:
        fp = fingerprint_concurso(modality_key, int(s["concurso"]))
        if fp.get("sucesso") is False:
            continue
        out.append(fp)
    return out


def passa_hard(fp: Dict[str, Any], refs: Sequence[Dict[str, Any]]) -> bool:
    """True se a aposta não repete PI / PF / gaps classificados / soma de nenhuma ref."""
    for ref in refs or []:
        if fp.get("padrao") and fp.get("padrao") == ref.get("padrao"):
            return False
        if fp.get("padrao_final") and fp.get("padrao_final") == ref.get("padrao_final"):
            return False
        if fp.get("gaps_classificado") and fp.get("gaps_classificado") == ref.get("gaps_classificado"):
            return False
        if fp.get("soma") and fp.get("soma") == ref.get("soma"):
            return False
    return True


def _dist_igual(a: Any, b: Any) -> float:
    return 1.0 if a != b else 0.0


def _dist_num(a: float, b: float, escala: float) -> float:
    if escala <= 0:
        return _dist_igual(a, b)
    return min(1.0, abs(float(a) - float(b)) / float(escala))


def _dist_counter(a: Dict[str, int], b: Dict[str, int]) -> float:
    keys = set(a or {}) | set(b or {})
    if not keys:
        return 0.0
    dif = sum(abs(int((a or {}).get(k, 0)) - int((b or {}).get(k, 0))) for k in keys)
    tot = sum(int((a or {}).get(k, 0)) for k in keys) + sum(int((b or {}).get(k, 0)) for k in keys)
    if tot <= 0:
        return 0.0
    return min(1.0, dif / float(tot))


def score_soft(
    fp: Dict[str, Any],
    ref: Dict[str, Any],
    pesos: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """Score 0–100 (maior = mais distante) + detalhe por métrica."""
    pesos = dict(pesos or cfg.PESOS_SOFT)
    detalhes: Dict[str, Dict[str, Any]] = {}

    def add(chave: str, dist: float, igual: bool, nota: str = "") -> None:
        detalhes[chave] = {
            "dist": round(float(dist), 4),
            "igual": bool(igual),
            "peso": float(pesos.get(chave, 0)),
            "nota": nota,
        }

    add("pares", _dist_num(fp.get("pares_qtd") or 0, ref.get("pares_qtd") or 0, 7),
        (fp.get("pares_qtd") or 0) == (ref.get("pares_qtd") or 0))
    add("impares", _dist_num(fp.get("impares_qtd") or 0, ref.get("impares_qtd") or 0, 7),
        (fp.get("impares_qtd") or 0) == (ref.get("impares_qtd") or 0))
    add("linhas_l", _dist_counter(fp.get("linhas_l") or {}, ref.get("linhas_l") or {}),
        (fp.get("linhas_l") or {}) == (ref.get("linhas_l") or {}))
    add("repetido", _dist_num(fp.get("repetido_qtd") or 0, ref.get("repetido_qtd") or 0, 7),
        (fp.get("repetido_qtd") or 0) == (ref.get("repetido_qtd") or 0))
    add("sequencia",
        _dist_igual(fp.get("sequencia_chave"), ref.get("sequencia_chave")),
        fp.get("sequencia_chave") == ref.get("sequencia_chave"),
        f"{fp.get('sequencia_rotulo')} × {ref.get('sequencia_rotulo')}")
    add("finais", _dist_num(fp.get("finais_qtd") or 0, ref.get("finais_qtd") or 0, 7),
        (fp.get("finais_qtd") or 0) == (ref.get("finais_qtd") or 0))
    add("diagonais", _dist_num(fp.get("diagonais_qtd") or 0, ref.get("diagonais_qtd") or 0, 7),
        (fp.get("diagonais_qtd") or 0) == (ref.get("diagonais_qtd") or 0))
    add("digitos", _dist_num(fp.get("digitos_qtd") or 0, ref.get("digitos_qtd") or 0, 10),
        (fp.get("digitos_qtd") or 0) == (ref.get("digitos_qtd") or 0))
    add("mes", _dist_igual(fp.get("mes") or "", ref.get("mes") or ""),
        (fp.get("mes") or "") == (ref.get("mes") or ""))
    add("jogos", _dist_num(fp.get("jogos") or 0, ref.get("jogos") or 0, max(1, ref.get("jogos") or 1)),
        (fp.get("jogos") or 0) == (ref.get("jogos") or 0))
    add("gaps_ordem",
        _dist_igual(fp.get("gaps_ordem"), ref.get("gaps_ordem")),
        fp.get("gaps_ordem") == ref.get("gaps_ordem"))

    ra, rb = fp.get("regua_deslocs") or (), ref.get("regua_deslocs") or ()
    if ra and rb and len(ra) == len(rb):
        escala = max(1.0, float(max(abs(x) for x in ra + rb) or 1))
        d_reg = sum(_dist_num(a, b, escala) for a, b in zip(ra, rb)) / float(len(ra))
        add("regua", d_reg, ra == rb)
    else:
        add("regua", _dist_igual(fp.get("regua"), ref.get("regua")),
            fp.get("regua") == ref.get("regua"))

    ga, gb = fp.get("geometria_nums") or {}, ref.get("geometria_nums") or {}
    keys_g = set(ga) | set(gb)
    if keys_g:
        dists = []
        for k in keys_g:
            escala = max(1.0, abs(float(gb.get(k) or 0)) * 2 or 1.0)
            dists.append(_dist_num(float(ga.get(k) or 0), float(gb.get(k) or 0), escala))
        d_geo = sum(dists) / len(dists)
        add("geometria", d_geo, d_geo < 0.05)
    else:
        add("geometria", _dist_igual(fp.get("geometria"), ref.get("geometria")),
            fp.get("geometria") == ref.get("geometria"))

    num = den = 0.0
    for chave, info in detalhes.items():
        w = float(info["peso"])
        if w <= 0:
            continue
        num += w * float(info["dist"])
        den += w
    score = round(100.0 * (num / den), 1) if den else 0.0
    return {"score": score, "detalhes": detalhes}


def universo_nao_sairam(modality_key: str) -> Dict[str, Any]:
    """Mesma lista do Resumo (último concurso)."""
    from analise_escolha_visual.enriquecimento.regras_2a1 import montar_linha_2a1
    from analise_estudos.specs import get_estudos_config
    from resumo_modalidade.concurso import _linhas_dezenas, _linhas_sorteio

    rows = _linhas_sorteio(modality_key)
    if not rows:
        return {"sucesso": False, "erro": "Sem concursos.", "dezenas": []}
    ultimo = rows[-1]
    nums = [int(x) for x in (ultimo.get("numeros") or [])]
    ant = [int(x) for x in (rows[-2].get("numeros") or [])] if len(rows) > 1 else []
    est = get_estudos_config(modality_key)
    dmin = int(est["dezena_min"])
    dmax = int(est["dezena_max"])
    cols = int(est.get("volante_cols") or 10)
    fora = montar_linha_2a1(nums, ant, dmin=dmin, dmax=dmax, cols=cols)
    dezenas = sorted(set(list(fora.get("pares") or []) + list(fora.get("impares") or [])))
    pad = 1 if int(est.get("pad_width") or 2) < 2 else 2
    return {
        "sucesso": True,
        "concurso": int(ultimo["concurso"]),
        "dezenas": dezenas,
        "linhas": _linhas_dezenas(dezenas, pad),
        "resultado": sorted(nums),
        "dmin": dmin,
        "dmax": dmax,
    }


def ranking_atraso(
    modality_key: str,
    excluir: Sequence[int],
) -> List[int]:
    """Dezenas fora do universo, da mais atrasada para a menos."""
    from analise_estudos.specs import get_estudos_config
    from resumo_modalidade.concurso import _linhas_sorteio

    rows = _linhas_sorteio(modality_key)
    est = get_estudos_config(modality_key)
    dmin = int(est["dezena_min"])
    dmax = int(est["dezena_max"])
    ban = {int(x) for x in excluir}
    ultimo_idx: Dict[int, int] = {n: -1 for n in range(dmin, dmax + 1)}
    for i, s in enumerate(rows):
        for n in s.get("numeros") or []:
            ultimo_idx[int(n)] = i
    total = len(rows)
    cand = []
    for n in range(dmin, dmax + 1):
        if n in ban:
            continue
        atr = (total - 1) - int(ultimo_idx.get(n, -1))
        cand.append((-atr, n))
    cand.sort()
    return [n for _a, n in cand]
