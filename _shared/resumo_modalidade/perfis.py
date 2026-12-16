# -*- coding: utf-8 -*-
"""Gerador por perfis — lê o DNA do Resumo Geral, sem recalcular o costume."""
from __future__ import annotations

import random
from typing import Any, Dict, List, Sequence, Set

from analise_gaps_ciclo.core import analisar_regua_combinacoes, gaps_de, gaps_sequencia
from resumo_modalidade.service import (
    ResumoModalidadeService,
    _carregar_sorteios,
    _sequencias,
    _sequencias_coluna,
)
from resumo_modalidade.specs import ResumoSpec, faixa_de, get_resumo_spec

PERFIS: List[Dict[str, str]] = [
    {
        "id": "repeticao",
        "titulo": "A · Repetição",
        "texto": "1 ou 2 dezenas do concurso anterior, final igual e paridade da moda.",
    },
    {
        "id": "distribuicao",
        "titulo": "B · Distribuição",
        "texto": "Faixas B/M/A, soma, amplitude e paridade da moda.",
    },
    {
        "id": "gaps",
        "titulo": "C · Gaps",
        "texto": "Média dos gaps na faixa habitual, sequência e régua das posições.",
    },
    {
        "id": "finais",
        "titulo": "D · Finais",
        "texto": "Pelo menos um final igual e quantidade de finais distinta da moda.",
    },
    {
        "id": "historico",
        "titulo": "E · Histórico",
        "texto": "Prefere dezenas que mais aparecem no histórico da modalidade.",
    },
]

# Super Sete é posicional: 7 colunas, um número de 0 a 9 por coluna, sem final de dezena.
PERFIS_COLUNAS: List[Dict[str, str]] = [
    {
        "id": "repeticao",
        "titulo": "A · Repetição",
        "texto": "Colunas com o mesmo número do concurso anterior e paridade da moda.",
    },
    {
        "id": "distribuicao",
        "titulo": "B · Distribuição",
        "texto": "Soma, amplitude e paridade da moda.",
    },
    {
        "id": "gaps",
        "titulo": "C · Gaps",
        "texto": "Média dos saltos entre colunas vizinhas, sequência e régua de cada coluna.",
    },
    {
        "id": "historico",
        "titulo": "D · Histórico",
        "texto": "Prefere os números que mais aparecem no histórico da modalidade.",
    },
]

_IDS = {p["id"] for p in PERFIS} | {p["id"] for p in PERFIS_COLUNAS}


def perfis_para(modality_key: str) -> List[Dict[str, str]]:
    return PERFIS_COLUNAS if (modality_key or "").strip().lower() == "supersete" else PERFIS


def _chave(dz: Sequence[int], motor: str):
    nums = [int(x) for x in dz]
    if motor == "colunas":
        return tuple(nums)
    return frozenset(nums)


def _ja_sorteada(dz: Sequence[int], historico: Set, motor: str) -> bool:
    return _chave(dz, motor) in historico


def _fmt(n: int, colunas: bool = False) -> str:
    return str(int(n)) if colunas else f"{int(n):02d}"


def _parse_pares(moda: str, k: int) -> int:
    try:
        left = str(moda or "").replace(" ", "").split("/")[0]
        return int(left.replace("P", ""))
    except (ValueError, IndexError):
        return max(0, k // 2)


def _faixa_p(series: Sequence[float]) -> tuple:
    if not series:
        return 0, 0
    ss = sorted(series)
    n = len(ss)
    return ss[int(0.20 * (n - 1))], ss[int(0.80 * (n - 1))]


def _alvos(spec: ResumoSpec, sorteios: List[Dict[str, Any]], analise: Dict[str, Any]) -> Dict[str, Any]:
    colunas = spec.motor == "colunas"
    draws = []
    for s in sorteios:
        bruto = [int(x) for x in s["dezenas"]][: spec.sorteadas]
        dz = bruto if colunas else sorted(bruto)
        if len(dz) == spec.sorteadas:
            draws.append(dz)
    ultimo = draws[-1] if draws else []
    gap_medios = []
    amps = []
    for dz in draws:
        gs = [abs(g) for g in gaps_sequencia(dz)] if colunas else gaps_de(dz)
        if gs:
            gap_medios.append(sum(gs) / len(gs))
        amps.append(max(dz) - min(dz))
    glo, ghi = _faixa_p(gap_medios)
    alo, ahi = _faixa_p(amps)
    regua = analisar_regua_combinacoes(list(reversed(draws)), limite_linhas=0)
    refs = [
        int(r["referencia"])
        for r in (regua.get("referencias") or [])
        if r.get("referencia") is not None
    ]
    soma = analise.get("soma") or {}
    seq = analise.get("sequencias") or {}
    fin = analise.get("finais") or {}
    rep = analise.get("repeticao") or {}
    top = ((analise.get("faixas") or {}).get("top3") or [None])[0] or {}
    freq = {
        int(r["dezena"]): int(r["qtd"])
        for r in ((analise.get("dezenas") or {}).get("stats") or [])
    }
    return {
        "colunas": colunas,
        "prev": list(ultimo) if colunas else set(ultimo),
        "historico": {_chave(dz, spec.motor) for dz in draws},
        "pares": _parse_pares((analise.get("par_impar") or {}).get("moda"), spec.sorteadas),
        "rep_lo": 1,
        "rep_hi": 2,
        # Super Sete: só exige repetição por coluna quando ela é a maioria dos concursos.
        "rep_obrig": (not colunas) or float(rep.get("pct_1_ou_2") or 0) >= 55,
        "rep_moda": int(rep.get("moda") or 1),
        "exige_final": (not colunas) and float(fin.get("pct_pelo_menos_um") or 0) >= 55,
        "soma_lo": int(soma.get("p20") or 0),
        "soma_hi": int(soma.get("p80") or 0),
        "seq_qtd": int(seq.get("qtd_mais_freq") or 1),
        "exige_seq": float(seq.get("pct_com_pelo_menos_uma") or 0) >= 55,
        "bma": list(top.get("counts") or []),
        "gap_lo": glo,
        "gap_hi": ghi,
        "amp_lo": alo,
        "amp_hi": ahi,
        "refs": refs,
        "freq": freq,
    }


def _finais_ok(dz: Sequence[int]) -> bool:
    fins: Dict[int, int] = {}
    for d in dz:
        fins[d % 10] = fins.get(d % 10, 0) + 1
    return any(v >= 2 for v in fins.values())


def _du_distintos(dz: Sequence[int]) -> int:
    return len({d % 10 for d in dz})


def _n_repetidas(dz: Sequence[int], alvos: Dict[str, Any]) -> int:
    """Dezenas repetidas do anterior; no Super Sete, colunas com o mesmo número."""
    if not alvos["prev"]:
        return 0
    if alvos.get("colunas"):
        return sum(1 for a, b in zip(dz, alvos["prev"]) if int(a) == int(b))
    return len(set(dz) & alvos["prev"])


def _obrigatorio(dz: Sequence[int], ativos: Set[str], alvos: Dict[str, Any], spec: ResumoSpec) -> bool:
    if "repeticao" in ativos and alvos["prev"] and alvos.get("rep_obrig", True):
        nrep = _n_repetidas(dz, alvos)
        if not (alvos["rep_lo"] <= nrep <= alvos["rep_hi"]):
            return False
    if ("repeticao" in ativos or "finais" in ativos) and alvos["exige_final"]:
        if not _finais_ok(dz):
            return False
    if "repeticao" in ativos or "distribuicao" in ativos:
        pares = sum(1 for d in dz if d % 2 == 0)
        if pares != alvos["pares"]:
            return False
    return True


def _pontos(dz: Sequence[int], ativos: Set[str], alvos: Dict[str, Any], spec: ResumoSpec) -> Dict[str, Any]:
    notas: List[str] = []
    pts = 0
    colunas = bool(alvos.get("colunas"))
    nrep = _n_repetidas(dz, alvos)
    if "repeticao" in ativos and alvos["rep_lo"] <= nrep <= alvos["rep_hi"]:
        pts += 10
        notas.append(f"+10 {'colunas repetidas' if colunas else 'repetidas'} {nrep}")
    if ("repeticao" in ativos or "finais" in ativos) and not colunas and _finais_ok(dz):
        pts += 10
        notas.append("+10 final igual")
    pares = sum(1 for d in dz if d % 2 == 0)
    if ("repeticao" in ativos or "distribuicao" in ativos) and pares == alvos["pares"]:
        pts += 8
        notas.append(f"+8 paridade {pares}P")
    sm = sum(dz)
    if "distribuicao" in ativos and alvos["soma_lo"] <= sm <= alvos["soma_hi"]:
        pts += 8
        notas.append("+8 soma na faixa")
    gs = [abs(g) for g in gaps_sequencia(dz)] if colunas else gaps_de(dz)
    if gs and "gaps" in ativos:
        media = sum(gs) / len(gs)
        if alvos["gap_lo"] <= media <= alvos["gap_hi"]:
            pts += 7
            notas.append("+7 gaps na faixa")
    if "distribuicao" in ativos and alvos["bma"] and not colunas:
        bag: Dict[str, int] = {}
        for d in dz:
            c = faixa_de(d, spec)
            if c:
                bag[c] = bag.get(c, 0) + 1
        counts = [bag.get(codigo, 0) for codigo, _a, _b, _c in spec.faixas]
        if counts == list(alvos["bma"]):
            pts += 7
            notas.append("+7 faixas da moda")
    amp = max(dz) - min(dz)
    if "distribuicao" in ativos and alvos["amp_lo"] <= amp <= alvos["amp_hi"]:
        pts += 5
        notas.append("+5 amplitude")
    nseq = len(_sequencias_coluna(dz) if colunas else _sequencias(dz))
    if "gaps" in ativos:
        if nseq == alvos["seq_qtd"] or (alvos["exige_seq"] and nseq >= 1):
            pts += 5
            notas.append(f"+5 sequências {nseq}")
    if "gaps" in ativos and alvos["refs"] and len(alvos["refs"]) == len(dz):
        perto = sum(1 for d, r in zip(dz, alvos["refs"]) if abs(d - r) <= 3)
        if perto >= max(1, len(dz) // 2):
            pts += 5
            notas.append(f"+5 régua {perto}/{len(dz)}")
    if "finais" in ativos and not colunas:
        pts += 4
        notas.append(f"+4 finais distintos {_du_distintos(dz)}")
    if "historico" in ativos and alvos["freq"]:
        rank = sorted(alvos["freq"], key=lambda d: -alvos["freq"][d])
        quentes = set(rank[: 5 if colunas else max(8, spec.sorteadas)])
        # Super Sete: conta as colunas cujo número está entre os mais frequentes.
        q = sum(1 for d in dz if d in quentes) if colunas else len(set(dz) & quentes)
        if q >= spec.sorteadas // 2:
            pts += 5
            notas.append(f"+5 frequência {q}")
    return {"pontos": pts, "notas": notas, "soma": sm, "pares": pares, "repetidas": nrep}


def forma_do_ultimo(spec: ResumoSpec, ultimo: Sequence[int], draws: Sequence[Sequence[int]]) -> Dict[str, Any]:
    """O que a aposta do Dia de Sorte não pode copiar do último sorteio.

    Padrão inicial fica de fora: ele é escolha manual e esta rota não o define.
    """
    from resumo_modalidade.concurso import _texto_diagonais

    diag_fn = None
    try:
        from analise_inteligentes_diadesorte.diagonais_volante import diagonais_na_aposta
        diag_fn = diagonais_na_aposta
    except Exception:
        diag_fn = None

    def texto(dz: Sequence[int]) -> str:
        if diag_fn is None or not dz:
            return "—"
        try:
            grupos = diag_fn(list(dz), dmin=spec.dezena_min, dmax=spec.dezena_max) or []
        except Exception:
            return "—"
        return _texto_diagonais(grupos)

    com = 0
    total = 0
    if diag_fn is not None:
        for dz in draws:
            total += 1
            if texto(dz) != "—":
                com += 1
    pct = (100.0 * com / total) if total else 0.0
    return {
        "padrao_final": " ".join(str(int(n) % 10) for n in ultimo),
        "diagonal": texto(ultimo) if ultimo else "—",
        "exige_diagonal": pct >= 55,
        "texto_diag": texto,
    }


def passa_forma(dz: Sequence[int], forma: Dict[str, Any]) -> bool:
    """Padrão final e diagonal não repetem o último sorteio. O resto da lógica fica."""
    if not forma:
        return True
    nums = sorted(int(x) for x in dz)
    if " ".join(str(n % 10) for n in nums) == forma.get("padrao_final"):
        return False
    texto = forma["texto_diag"](nums)
    if forma.get("exige_diagonal") and texto == "—":
        return False
    ultimo = forma.get("diagonal") or "—"
    if ultimo != "—" and texto == ultimo:
        return False
    return True


def _amostra(spec: ResumoSpec, n: int, rng: random.Random) -> List[int]:
    uni = list(range(spec.dezena_min, spec.dezena_max + 1))
    if spec.motor == "colunas":
        return [rng.randrange(spec.dezena_min, spec.dezena_max + 1) for _ in range(spec.sorteadas)]
    n = max(1, min(int(n), len(uni)))
    return sorted(rng.sample(uni, n))


def _contexto_regras(spec: ResumoSpec, analise: Dict[str, Any], sorteios: List[Dict[str, Any]], draws: Sequence[Sequence[int]]):
    """As regras operacionais do resumo. O checklist fica só como leitura."""
    from resumo_modalidade.gerador_menu import _ctx, _preparar_grupos

    ctx = _ctx(spec, analise, sorteios)
    regras = [r for r in (analise.get("regras") or []) if r.get("tipo") == "frequente"]
    _preparar_grupos(ctx, regras, draws)
    return ctx, regras


def _bonus_regras(dz: Sequence[int], ctx: Dict[str, Any], regras: Sequence[Dict[str, Any]]) -> tuple:
    """Cada regra frequente cumprida vale mais que um ponto do perfil."""
    from resumo_modalidade.gerador_menu import _avalia

    pts = 0
    notas: List[str] = []
    for regra in regras:
        nome = str(regra.get("criterio") or "")
        if not nome:
            continue
        if _avalia(nome, dz, ctx) is True:
            pts += 12
            notas.append(f"+12 regra {nome}")
    return pts, notas


def _diversos(
    ranked: List[Dict[str, Any]], quantidade: int, k: int, colunas: bool = False,
) -> List[Dict[str, Any]]:
    escolhidos: List[Dict[str, Any]] = []
    limite = max(2, k - 3)

    def _em_comum(a: Sequence[int], b: Sequence[int]) -> int:
        # Super Sete: o que vale é a mesma coluna com o mesmo número.
        if colunas:
            return sum(1 for x, y in zip(a, b) if int(x) == int(y))
        return len(set(a) & set(b))

    for row in ranked:
        if any(_em_comum(row["nums"], o["nums"]) > limite for o in escolhidos):
            continue
        escolhidos.append(row)
        if len(escolhidos) >= quantidade:
            break
    if len(escolhidos) < quantidade:
        vistos = {tuple(r["nums"]) for r in escolhidos}
        for row in ranked:
            if tuple(row["nums"]) in vistos:
                continue
            escolhidos.append(row)
            if len(escolhidos) >= quantidade:
                break
    return escolhidos


def gerar_por_perfis(
    modality_key: str,
    perfis: Sequence[str],
    quantidade: int = 10,
) -> Dict[str, Any]:
    ativos = [p for p in perfis if p in _IDS]
    if not ativos:
        return {"sucesso": False, "erro": "Escolha pelo menos um perfil."}
    spec = get_resumo_spec(modality_key)
    sorteios = _carregar_sorteios(spec)
    if not sorteios:
        return {"sucesso": False, "erro": "Sem sorteios no banco."}
    analise = ResumoModalidadeService._analisar(spec, sorteios)
    alvos = _alvos(spec, sorteios, analise)
    forma = None
    ctx_regras = None
    regras_freq: List[Dict[str, Any]] = []
    if spec.modality_key == "diadesorte":
        draws = []
        for s in sorteios:
            dz = sorted(int(x) for x in s["dezenas"])[: spec.sorteadas]
            if len(dz) == spec.sorteadas:
                draws.append(dz)
        if draws:
            forma = forma_do_ultimo(spec, draws[-1], draws)
            try:
                ctx_regras, regras_freq = _contexto_regras(spec, analise, sorteios, draws)
            except Exception:
                ctx_regras = None
                regras_freq = []
    ativo_set = set(ativos)
    rng = random.Random()
    vistos: Set[tuple] = set()
    ranked: List[Dict[str, Any]] = []
    tentativas = 25000 if spec.sorteadas <= 7 else 12000
    for _ in range(tentativas):
        dz = _amostra(spec, spec.sorteadas, rng)
        if _ja_sorteada(dz, alvos["historico"], spec.motor):
            continue
        key = _chave(dz, spec.motor)
        if key in vistos:
            continue
        if not _obrigatorio(dz, ativo_set, alvos, spec):
            continue
        if forma is not None and not passa_forma(dz, forma):
            continue
        vistos.add(key)
        det = _pontos(dz, ativo_set, alvos, spec)
        if ctx_regras is not None and regras_freq:
            extra, notas_r = _bonus_regras(dz, ctx_regras, regras_freq)
            det["pontos"] += extra
            det["notas"].extend(notas_r)
        ranked.append({"nums": dz, **det})
        if len(ranked) >= 4000:
            break
    ranked.sort(key=lambda r: -r["pontos"])
    ranked = [r for r in ranked if not _ja_sorteada(r["nums"], alvos["historico"], spec.motor)]
    qtd = max(1, min(int(quantidade or 10), 30))
    top = _diversos(ranked, qtd, spec.sorteadas, spec.motor == "colunas")
    top = [r for r in top if not _ja_sorteada(r["nums"], alvos["historico"], spec.motor)]
    if not top:
        return {
            "sucesso": False,
            "erro": "Nenhuma combinação passou nos obrigatórios destes perfis. Tire um perfil e tente de novo.",
            "perfis": ativos,
        }
    return {
        "sucesso": True,
        "perfis": ativos,
        "quantidade": len(top),
        "examinadas": len(ranked),
        "obrigatorios": _rotulos_obrigatorios(ativo_set, alvos),
        "apostas": [
            {
                "ordem": i,
                "dezenas": [_fmt(d, spec.motor == "colunas") for d in row["nums"]],
                "pontos": row["pontos"],
                "soma": row["soma"],
                "pares": row["pares"],
                "repetidas": row["repetidas"],
                "notas": row["notas"],
            }
            for i, row in enumerate(top, start=1)
        ],
    }


def _rotulos_obrigatorios(ativos: Set[str], alvos: Dict[str, Any]) -> List[str]:
    out = ["Nenhum perfil devolve combinação já sorteada."]
    if "repeticao" in ativos and alvos.get("rep_obrig", True):
        if alvos.get("colunas"):
            out.append(
                f"Colunas com o mesmo número do anterior entre {alvos['rep_lo']} e {alvos['rep_hi']}."
            )
        else:
            out.append(f"Repetidas do anterior entre {alvos['rep_lo']} e {alvos['rep_hi']}.")
    if ("repeticao" in ativos or "finais" in ativos) and alvos["exige_final"]:
        out.append("Pelo menos um par com o mesmo final.")
    if "repeticao" in ativos or "distribuicao" in ativos:
        out.append(f"Paridade da moda: {alvos['pares']} pares.")
    return out
