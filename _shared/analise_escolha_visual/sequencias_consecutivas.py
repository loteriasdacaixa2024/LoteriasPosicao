# -*- coding: utf-8 -*-
"""Análise e geração por sequências numéricas consecutivas (runs).

Dupla…Sétima = grupos máximos de dezenas vizinhas (ex.: 01-02-03).
Não confundir com o Nº da sequência do Panorama (posição no padrão de dígitos).
"""
from __future__ import annotations

import random
from collections import Counter
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

TAMANHOS: Dict[int, str] = {
    2: "Dupla",
    3: "Trinca",
    4: "Quadra",
    5: "Quina",
    6: "Sexta",
    7: "Sétima",
}
TAMANHOS_PLURAL: Dict[int, str] = {
    2: "Duplas",
    3: "Trincas",
    4: "Quadras",
    5: "Quinas",
    6: "Sextas",
    7: "Sétimas",
}
TAMANHO_POR_CHAVE: Dict[str, int] = {
    "dupla": 2,
    "trinca": 3,
    "quadra": 4,
    "quina": 5,
    "sexta": 6,
    "setima": 7,
    "sétima": 7,
}
CHAVE_POR_TAMANHO: Dict[int, str] = {
    2: "dupla",
    3: "trinca",
    4: "quadra",
    5: "quina",
    6: "sexta",
    7: "setima",
}


def grupos_consecutivos(dezenas: Sequence[int]) -> List[List[int]]:
    """Grupos máximos de números consecutivos (mesma lógica de `_grupos_seq`)."""
    ordered = sorted(int(x) for x in dezenas)
    grupos: List[List[int]] = []
    i = 0
    while i < len(ordered):
        j = i
        while j + 1 < len(ordered) and ordered[j + 1] - ordered[j] == 1:
            j += 1
        if j > i:
            grupos.append(ordered[i : j + 1])
        i = j + 1
    return grupos


def _fmt(n: int, pad: int = 2) -> str:
    return f"{int(n):0{pad}d}"


def _chave_seq(nums: Sequence[int]) -> Tuple[int, ...]:
    return tuple(sorted(int(x) for x in nums))


def _pct(n: int, total: int, nd: int = 2) -> float:
    if not total:
        return 0.0
    return round(100.0 * float(n) / float(total), nd)


def _todas_sequencias_possiveis(tamanho: int, dmin: int, dmax: int) -> List[Tuple[int, ...]]:
    out: List[Tuple[int, ...]] = []
    for inicio in range(dmin, dmax - tamanho + 2):
        out.append(tuple(range(inicio, inicio + tamanho)))
    return out


def _jaccard(a: Set[int], b: Set[int]) -> float:
    if not a and not b:
        return 1.0
    u = a | b
    if not u:
        return 0.0
    return len(a & b) / float(len(u))


def perfil_combinacao(grupos: Sequence[Sequence[int]]) -> Dict[str, Any]:
    """Classifica o conjunto de runs do mesmo concurso (ex.: Dupla + Trinca)."""
    if not grupos:
        return {
            "chave": "nenhuma",
            "rotulo": "Sem sequência",
            "qtd_grupos": 0,
            "multipla": False,
            "contagem": {},
            "tamanhos": [],
        }
    contagem = Counter(len(g) for g in grupos)
    tamanhos = sorted(contagem.keys())
    partes_chave = []
    partes_rotulo = []
    for tam in tamanhos:
        qtd = int(contagem[tam])
        partes_chave.append(f"{qtd}x{tam}" if qtd > 1 else str(tam))
        nome = TAMANHOS.get(tam, str(tam))
        nome_pl = TAMANHOS_PLURAL.get(tam, nome + "s")
        if qtd == 1:
            partes_rotulo.append(f"1 {nome}")
        else:
            partes_rotulo.append(f"{qtd} {nome_pl}")
    return {
        "chave": "+".join(partes_chave),
        "rotulo": " + ".join(partes_rotulo),
        "qtd_grupos": len(grupos),
        "multipla": len(grupos) >= 2,
        "contagem": {str(t): int(contagem[t]) for t in tamanhos},
        "tamanhos": tamanhos,
    }


def analisar(
    modality_key: str,
    *,
    base_estatistica: str = "geral",
) -> Dict[str, Any]:
    """Varre todo o histórico e agrega runs consecutivos por tamanho."""
    from analise_escolha_visual.service import AnaliseEscolhaVisualService
    from analise_estudos.specs import get_estudos_config, tem_analise_estudos

    if not tem_analise_estudos(modality_key):
        return {"sucesso": False, "erro": "Modalidade não suportada."}
    if modality_key == "supersete":
        return {
            "sucesso": False,
            "erro": "Sequências consecutivas não se aplicam ao Super Sete (colunas).",
        }

    cfg = get_estudos_config(modality_key)
    pad = int(cfg.get("pad_width") or 2)
    lista = AnaliseEscolhaVisualService.listar_sorteios(
        modality_key,
        ordem="asc",
        limite=0,
        base_estatistica=base_estatistica,
    )
    if not lista.get("sucesso"):
        return lista

    sorteios = list(lista.get("sorteios") or [])
    total_concursos = len(sorteios)

    # por tamanho: ocorrências, concursos com ao menos uma, mapa seq -> concursos
    por_tam: Dict[int, Dict[str, Any]] = {
        t: {
            "tamanho": t,
            "nome": TAMANHOS[t],
            "ocorrencias": 0,
            "concursos_com": 0,
            "percentual_concursos": 0.0,
            "sequencias": {},  # chave -> {seq, ocorrencias, concursos[]}
            "concursos": [],  # concursos onde houve ao menos uma deste tamanho
        }
        for t in TAMANHOS
    }
    concursos_com_qualquer = 0
    concursos_multiplas = 0
    linhas: List[Dict[str, Any]] = []
    # chave combinação → agregados
    por_combinacao: Dict[str, Dict[str, Any]] = {}

    for s in sorteios:
        nums = [int(x) for x in (s.get("numeros_ordenados") or s.get("numeros") or [])]
        grupos = grupos_consecutivos(nums)
        conc = int(s.get("concurso") or 0)
        data = s.get("data") or ""
        perfil = perfil_combinacao(grupos)
        if grupos:
            concursos_com_qualquer += 1
        if perfil["multipla"]:
            concursos_multiplas += 1

        vistos_tam: Set[int] = set()
        grupos_fmt = []
        for g in grupos:
            tam = len(g)
            chave = _chave_seq(g)
            texto = " ".join(_fmt(n, pad) for n in chave)
            grupos_fmt.append({
                "tamanho": tam,
                "nome": TAMANHOS.get(tam, f"{tam}"),
                "sequencia": texto,
                "texto": texto,
                "nums": list(chave),
            })
            if tam not in por_tam:
                continue
            bloco = por_tam[tam]
            bloco["ocorrencias"] += 1
            if tam not in vistos_tam:
                bloco["concursos_com"] += 1
                bloco["concursos"].append(conc)
                vistos_tam.add(tam)
            acc = bloco["sequencias"].get(chave)
            if acc is None:
                acc = {
                    "nums": list(chave),
                    "texto": texto,
                    "ocorrencias": 0,
                    "concursos": [],
                }
                bloco["sequencias"][chave] = acc
            acc["ocorrencias"] += 1
            acc["concursos"].append(conc)

        dez_fmt = [_fmt(n, pad) for n in nums]
        linhas.append({
            "concurso": conc,
            "data": data,
            "dezenas": dez_fmt,
            "dezenas_nums": nums,
            "grupos": grupos_fmt,
            "qtd_grupos": len(grupos),
            "combinacao": perfil["chave"],
            "combinacao_rotulo": perfil["rotulo"],
            "multipla": perfil["multipla"],
        })

        ck = perfil["chave"]
        comb = por_combinacao.get(ck)
        if comb is None:
            comb = {
                "chave": ck,
                "rotulo": perfil["rotulo"],
                "qtd_grupos": perfil["qtd_grupos"],
                "multipla": perfil["multipla"],
                "contagem": dict(perfil["contagem"]),
                "ocorrencias": 0,
                "concursos": [],
                "exemplos": [],
            }
            por_combinacao[ck] = comb
        comb["ocorrencias"] += 1
        comb["concursos"].append(conc)
        if len(comb["exemplos"]) < 5:
            comb["exemplos"].append({
                "concurso": conc,
                "dezenas": " ".join(dez_fmt),
                "sequencias": " · ".join(g["texto"] for g in grupos_fmt) or "—",
            })

    resumo_tamanhos: List[Dict[str, Any]] = []
    detalhe: Dict[str, Any] = {}
    for tam in sorted(TAMANHOS):
        bloco = por_tam[tam]
        seqs = sorted(
            bloco["sequencias"].values(),
            key=lambda r: (-int(r["ocorrencias"]), r["nums"]),
        )
        for item in seqs:
            item["percentual_ocorrencias"] = _pct(int(item["ocorrencias"]), int(bloco["ocorrencias"]) or 1)
            item["percentual_concursos"] = _pct(len(item["concursos"]), total_concursos)
        bloco["percentual_concursos"] = _pct(int(bloco["concursos_com"]), total_concursos)
        bloco["sequencias_lista"] = seqs
        bloco["sequencias_distintas"] = len(seqs)
        del bloco["sequencias"]
        resumo_tamanhos.append({
            "tamanho": tam,
            "nome": bloco["nome"],
            "chave": CHAVE_POR_TAMANHO[tam],
            "ocorrencias": bloco["ocorrencias"],
            "concursos_com": bloco["concursos_com"],
            "percentual_concursos": bloco["percentual_concursos"],
            "sequencias_distintas": bloco["sequencias_distintas"],
        })
        detalhe[str(tam)] = bloco

    panorama = []
    for comb in por_combinacao.values():
        if comb["chave"] == "nenhuma":
            continue
        comb["percentual_concursos"] = _pct(int(comb["ocorrencias"]), total_concursos)
        comb["percentual_com_sequencia"] = _pct(
            int(comb["ocorrencias"]), concursos_com_qualquer or 1,
        )
        panorama.append(comb)
    panorama.sort(
        key=lambda r: (
            -int(r["ocorrencias"]),
            -int(r["qtd_grupos"]),
            str(r["rotulo"]),
        )
    )

    return {
        "sucesso": True,
        "modality_key": modality_key,
        "modality_nome": cfg["nome"],
        "pad_width": pad,
        "dezena_min": int(cfg["dezena_min"]),
        "dezena_max": int(cfg["dezena_max"]),
        "sorteadas": int(cfg["sorteadas"]),
        "base": base_estatistica,
        "total_concursos": total_concursos,
        "concursos_com_sequencia": concursos_com_qualquer,
        "percentual_com_sequencia": _pct(concursos_com_qualquer, total_concursos),
        "concursos_multiplas": concursos_multiplas,
        "percentual_multiplas": _pct(concursos_multiplas, total_concursos),
        "percentual_multiplas_entre_com_seq": _pct(
            concursos_multiplas, concursos_com_qualquer or 1,
        ),
        "resumo": resumo_tamanhos,
        "por_tamanho": detalhe,
        "panorama_combinacoes": panorama,
        "linhas": linhas,
        "primeiro_concurso": sorteios[0]["concurso"] if sorteios else None,
        "ultimo_concurso": sorteios[-1]["concurso"] if sorteios else None,
    }


def _pool_historico(analise: Dict[str, Any], tamanho: int) -> List[Tuple[int, ...]]:
    bloco = (analise.get("por_tamanho") or {}).get(str(tamanho)) or {}
    lista = []
    for item in bloco.get("sequencias_lista") or []:
        nums = tuple(int(x) for x in (item.get("nums") or []))
        if len(nums) == tamanho:
            peso = max(1, int(item.get("ocorrencias") or 1))
            lista.extend([nums] * peso)
    return lista


def _escolher_seq(
    tamanho: int,
    dmin: int,
    dmax: int,
    usados: Set[int],
    pool_hist: Sequence[Tuple[int, ...]],
    rng: random.Random,
) -> Optional[Tuple[int, ...]]:
    candidatos = [s for s in pool_hist if not (set(s) & usados)]
    if not candidatos:
        candidatos = [
            s for s in _todas_sequencias_possiveis(tamanho, dmin, dmax)
            if not (set(s) & usados)
        ]
    if not candidatos:
        return None
    return rng.choice(list(candidatos))


def _completar(
    base: Set[int],
    qtd: int,
    dmin: int,
    dmax: int,
    rng: random.Random,
) -> Optional[List[int]]:
    if len(base) > qtd:
        return None
    if len(base) == qtd:
        return sorted(base)
    disponiveis = [n for n in range(dmin, dmax + 1) if n not in base]
    falta = qtd - len(base)
    if falta > len(disponiveis):
        return None
    extra = rng.sample(disponiveis, falta)
    return sorted(base | set(extra))


def _aposta_diversa(cand: Set[int], anteriores: Sequence[Set[int]], limiar: float = 0.72) -> bool:
    for ant in anteriores:
        if _jaccard(cand, ant) >= limiar:
            return False
    return True


def _mes_para_aposta(modality_key: str, idx: int) -> Dict[str, Any]:
    if modality_key != "diadesorte":
        return {}
    try:
        from diadesorte.meses_indicados import carregar_meses_indicados, extra_mes_ciclo
        from geradores_elite.modality_config import MESES_ABREV
        from models.sorteio_diadesorte import SorteioDiaDeSorte

        analise = carregar_meses_indicados(SorteioDiaDeSorte)
        extra = extra_mes_ciclo(analise, idx) or {}
        if not extra:
            return {}
        return {
            "mes_num": extra.get("mes_num"),
            "mes_nome": extra.get("mes_nome"),
            "mes_abrev": extra.get("mes_abrev") or MESES_ABREV.get(int(extra.get("mes_num") or 0), ""),
        }
    except Exception:
        return {}


def gerar(
    modality_key: str,
    *,
    quantidades: Dict[str, int],
    qtd_dezenas: int,
    permitir_multiplas: bool = True,
    base_estatistica: str = "geral",
    seed: Optional[int] = None,
) -> Dict[str, Any]:
    """Gera apostas ancoradas em sequências consecutivas históricas."""
    from analise_estudos.specs import get_estudos_config, tem_analise_estudos
    from geradores_elite.modality_config import MODALITIES

    if not tem_analise_estudos(modality_key) or modality_key == "supersete":
        return {"sucesso": False, "erro": "Modalidade não suportada para este gerador."}

    mod = MODALITIES.get(modality_key) or {}
    pick_min = int(mod.get("pick_min") or get_estudos_config(modality_key)["sorteadas"])
    pick_max = int(mod.get("pick_max") or pick_min)
    qtd = int(qtd_dezenas)
    if qtd < pick_min or qtd > pick_max:
        return {
            "sucesso": False,
            "erro": f"Quantidade de dezenas deve estar entre {pick_min} e {pick_max}.",
        }

    pedidos: List[Tuple[int, int]] = []
    for chave, n in (quantidades or {}).items():
        chave_n = str(chave or "").strip().lower()
        tam = TAMANHO_POR_CHAVE.get(chave_n)
        if tam is None:
            continue
        q = int(n or 0)
        if q <= 0:
            continue
        if tam > qtd:
            return {
                "sucesso": False,
                "erro": f"{TAMANHOS[tam]} exige pelo menos {tam} dezenas na aposta.",
            }
        pedidos.append((tam, q))

    if not pedidos:
        return {"sucesso": False, "erro": "Informe a quantidade de apostas por tipo de sequência."}

    analise = analisar(modality_key, base_estatistica=base_estatistica)
    if not analise.get("sucesso"):
        return analise

    dmin = int(analise["dezena_min"])
    dmax = int(analise["dezena_max"])
    pad = int(analise["pad_width"])
    rng = random.Random(seed)
    pools = {t: _pool_historico(analise, t) for t in TAMANHOS}

    apostas: List[Dict[str, Any]] = []
    vistas: Set[frozenset] = set()
    anteriores: List[Set[int]] = []
    avisos: List[str] = []

    for tam, qtd_tipo in pedidos:
        geradas_tipo = 0
        tentativas = 0
        limite = max(80, qtd_tipo * 40)
        while geradas_tipo < qtd_tipo and tentativas < limite:
            tentativas += 1
            usados: Set[int] = set()
            seqs_na_aposta: List[Tuple[int, ...]] = []
            seed_seq = _escolher_seq(tam, dmin, dmax, usados, pools[tam], rng)
            if not seed_seq:
                avisos.append(f"Sem espaço para {TAMANHOS[tam]} com {qtd} dezenas.")
                break
            usados.update(seed_seq)
            seqs_na_aposta.append(seed_seq)

            if permitir_multiplas and len(usados) + 2 <= qtd:
                # tenta encaixar outra sequência (dupla+) sem sobrepor
                outros = [t for t in range(2, min(7, qtd - len(usados)) + 1)]
                rng.shuffle(outros)
                for t2 in outros:
                    if len(usados) + t2 > qtd:
                        continue
                    extra = _escolher_seq(t2, dmin, dmax, usados, pools[t2], rng)
                    if extra:
                        usados.update(extra)
                        seqs_na_aposta.append(extra)
                        break

            combo = _completar(usados, qtd, dmin, dmax, rng)
            if not combo:
                continue
            chave = frozenset(combo)
            if chave in vistas:
                continue
            if not _aposta_diversa(set(combo), anteriores):
                continue

            # garante que o tamanho pedido ainda existe após o complemento
            grupos = grupos_consecutivos(combo)
            if not any(len(g) == tam for g in grupos):
                # complemento pode ter “engolido” o run — rejeita
                continue

            vistas.add(chave)
            anteriores.append(set(combo))
            mes = _mes_para_aposta(modality_key, len(apostas))
            texto_dez = " ".join(_fmt(n, pad) for n in combo)
            texto = texto_dez
            if mes.get("mes_abrev"):
                texto = f"{texto_dez} {mes['mes_abrev']}"
            apostas.append({
                "numero": len(apostas) + 1,
                "dezenas": combo,
                "texto": texto,
                "tipo_pedido": TAMANHOS[tam],
                "tamanho_pedido": tam,
                "sequencias": [
                    {
                        "tamanho": len(s),
                        "nome": TAMANHOS.get(len(s), str(len(s))),
                        "nums": list(s),
                        "texto": " ".join(_fmt(n, pad) for n in s),
                    }
                    for s in seqs_na_aposta
                ],
                "grupos_detectados": [
                    {
                        "tamanho": len(g),
                        "nome": TAMANHOS.get(len(g), str(len(g))),
                        "texto": " ".join(_fmt(n, pad) for n in g),
                    }
                    for g in grupos
                ],
                **mes,
            })
            geradas_tipo += 1

        if geradas_tipo < qtd_tipo:
            avisos.append(
                f"{TAMANHOS[tam]}: pedidas {qtd_tipo}, geradas {geradas_tipo}."
            )

    resultado: Dict[str, Any] = {
        "sucesso": True,
        "modality_key": modality_key,
        "qtd_dezenas": qtd,
        "quantidade": len(apostas),
        "apostas": apostas,
        "avisos": avisos,
        "pedidos": [
            {"tamanho": t, "nome": TAMANHOS[t], "quantidade": n}
            for t, n in pedidos
        ],
    }

    try:
        from geradores_elite.validacao.validador_global import ValidadorGeradoresElite

        resultado = ValidadorGeradoresElite.aplicar(
            resultado,
            origem="escolha_visual_seq_consec",
            modality_key=modality_key,
            campo="apostas",
            campo_dezenas="dezenas",
            renumerar=True,
            checar_historico=True,
            checar_memoria=True,
            registrar_aprovadas=True,
        )
    except Exception as exc:
        avisos.append(f"Validação histórica indisponível: {exc}")
        resultado["avisos"] = avisos

    return resultado


def validar_apostas(
    modality_key: str,
    apostas: Sequence[Dict[str, Any]],
) -> Dict[str, Any]:
    """Marca quais apostas já saíram no histórico oficial."""
    from analise_estudos.specs import tem_analise_estudos

    if not tem_analise_estudos(modality_key):
        return {"sucesso": False, "erro": "Modalidade não suportada."}
    try:
        from geradores_elite.validacao.apostas_ineditas import (
            aposta_ja_sorteada,
            carregar_combinacoes_historicas,
        )
        from analise_estudos.service_factory import make_estudos_base

        Base = make_estudos_base(modality_key)
        Model = Base.SorteioModel
        hist = carregar_combinacoes_historicas(
            Model,
            lambda s: list(Base.dezenas_ordem(s)),
            posicional=False,
        )
    except Exception as exc:
        return {"sucesso": False, "erro": f"Não foi possível carregar o histórico: {exc}"}

    out = []
    ja = 0
    for i, ap in enumerate(apostas or [], 1):
        dez = [int(x) for x in (ap.get("dezenas") or [])]
        marcada = aposta_ja_sorteada(dez, hist, posicional=False)
        if marcada:
            ja += 1
        out.append({
            "numero": ap.get("numero") or i,
            "dezenas": dez,
            "ja_sorteada": marcada,
            "texto": ap.get("texto") or "",
        })
    return {
        "sucesso": True,
        "total": len(out),
        "ja_sorteadas": ja,
        "ineditas": len(out) - ja,
        "apostas": out,
    }


def conferir_ultimo(
    modality_key: str,
    apostas: Sequence[Dict[str, Any]],
) -> Dict[str, Any]:
    """Confere acertos contra o último concurso do banco."""
    from analise_escolha_visual.service import AnaliseEscolhaVisualService

    lista = AnaliseEscolhaVisualService.listar_sorteios(
        modality_key, ordem="desc", limite=1, base_estatistica="geral",
    )
    if not lista.get("sucesso") or not lista.get("sorteios"):
        return {"sucesso": False, "erro": "Sem sorteio para conferir."}
    ult = lista["sorteios"][0]
    oficiais = set(int(x) for x in (ult.get("numeros") or []))
    pad = int(lista.get("pad_width") or 2)
    resultados = []
    for i, ap in enumerate(apostas or [], 1):
        dez = [int(x) for x in (ap.get("dezenas") or [])]
        acertos = sorted(set(dez) & oficiais)
        resultados.append({
            "numero": ap.get("numero") or i,
            "dezenas": dez,
            "acertos": len(acertos),
            "acertos_nums": acertos,
            "acertos_fmt": " ".join(_fmt(n, pad) for n in acertos),
        })
    return {
        "sucesso": True,
        "concurso": ult.get("concurso"),
        "data": ult.get("data") or "",
        "oficial": sorted(oficiais),
        "oficial_fmt": " ".join(_fmt(n, pad) for n in sorted(oficiais)),
        "apostas": resultados,
    }
