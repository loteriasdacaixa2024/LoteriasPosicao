# -*- coding: utf-8 -*-
"""Análise e geração por sequências numéricas consecutivas (runs).

Dupla…Sétima = grupos máximos de dezenas vizinhas (ex.: 01-02-03).
Não confundir com o Nº da sequência do Panorama (posição no padrão de dígitos).
"""
from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

# Modo "maior sequência" fica atrás de flag no 1º entregável.
MODO_MAIOR_HABILITADO = False

NOMES_POSSIVEIS: Dict[int, str] = {
    2: "Duplas",
    3: "Trincas",
    4: "Quadras",
    5: "Quinas",
    6: "Senas",
    7: "Heptetos",
}

# Teto de tamanho no painel "Sequências possíveis" (mesmo com K maior, ex. Lotofácil 15).
TETO_TAMANHO_POSSIVEL = 7


def tamanhos_possiveis_modalidade(
    *,
    sorteadas: int,
    dezena_min: int,
    dezena_max: int,
    teto: int = TETO_TAMANHO_POSSIVEL,
) -> List[int]:
    """Tamanhos de sequência válidos na modalidade (2..min(teto, K, universo))."""
    n_universo = int(dezena_max) - int(dezena_min) + 1
    max_tam = min(int(teto), int(sorteadas), int(n_universo))
    if max_tam < 2:
        return []
    return list(range(2, max_tam + 1))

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


def _comb(n: int, k: int) -> int:
    if k < 0 or n < 0 or k > n:
        return 0
    return int(math.comb(n, k))


def _janelas_no_run(run: Sequence[int], k: int) -> List[Tuple[int, ...]]:
    """Subsequências contidas de tamanho k dentro de um run máximo."""
    m = len(run)
    if k < 2 or k > m:
        return []
    return [tuple(int(x) for x in run[i : i + k]) for i in range(m - k + 1)]


def _eh_borda(chave: Tuple[int, ...], dmin: int, dmax: int) -> bool:
    if not chave:
        return False
    return int(chave[0]) == int(dmin) or int(chave[-1]) == int(dmax)


def probabilidade_teorica(
    k: int,
    *,
    modo: str,
    borda: bool,
    n_universo: int,
    k_sorteio: int,
) -> Optional[float]:
    """P da sequência de tamanho k no modo ativo (N universo, K sorteadas)."""
    n = int(n_universo)
    kk = int(k_sorteio)
    tam = int(k)
    if tam < 2 or kk < tam:
        return None
    den = _comb(n, kk)
    if den <= 0:
        return None
    resto = kk - tam
    if modo == "contida":
        num = _comb(n - tam, resto)
    elif modo == "exata":
        if borda:
            num = _comb(n - tam - 1, resto)
        else:
            num = _comb(n - tam - 2, resto)
    else:
        return None
    return float(num) / float(den)


def _atrasos_de_lista(
    ocorrencias_idx: Sequence[int],
    total: int,
) -> Dict[str, Any]:
    """Atrasos a partir de índices cronológicos 0..total-1 das aparições."""
    if total <= 0:
        return {
            "atraso_atual": 0,
            "atraso_medio": None,
            "atraso_max": None,
        }
    idxs = sorted(int(i) for i in ocorrencias_idx)
    if not idxs:
        return {
            "atraso_atual": total,
            "atraso_medio": None,
            "atraso_max": total,
        }
    gaps: List[int] = []
    prev = -1
    for i in idxs:
        gaps.append(i - prev - 1)
        prev = i
    atraso_atual = (total - 1) - idxs[-1]
    atraso_max = max(gaps + [atraso_atual]) if gaps else atraso_atual
    atraso_medio = round(sum(gaps) / float(len(gaps)), 2) if gaps else None
    return {
        "atraso_atual": int(atraso_atual),
        "atraso_medio": atraso_medio,
        "atraso_max": int(atraso_max),
    }


def _metricas_sequencia(
    concursos_aparicoes: Sequence[Dict[str, Any]],
    ordem_concursos: Sequence[int],
    mapa_idx: Dict[int, int],
    total: int,
    esperado_p: Optional[float],
) -> Dict[str, Any]:
    idxs = []
    for item in concursos_aparicoes:
        c = int(item.get("concurso") or 0)
        if c in mapa_idx:
            idxs.append(mapa_idx[c])
    atr = _atrasos_de_lista(idxs, total)
    vezes = len(concursos_aparicoes)
    ultimo = concursos_aparicoes[-1] if concursos_aparicoes else None
    freq_obs = (float(vezes) / float(total)) if total else 0.0
    esperado = float(esperado_p or 0.0)
    esperado_vezes = round(esperado * total, 2) if total else 0.0
    if esperado > 0:
        diff_pct = round(100.0 * (freq_obs - esperado) / esperado, 1)
    else:
        diff_pct = None
    def _tend(janela: int) -> Dict[str, Any]:
        if total <= 0:
            return {"janela": janela, "vezes": 0, "taxa": 0.0, "taxa_hist": freq_obs}
        ini = max(0, total - janela)
        vezes_j = sum(1 for i in idxs if i >= ini)
        taxa = float(vezes_j) / float(min(janela, total))
        return {
            "janela": janela,
            "vezes": int(vezes_j),
            "taxa": round(taxa, 6),
            "taxa_hist": round(freq_obs, 6),
            "vs_hist_pct": round(100.0 * (taxa - freq_obs) / freq_obs, 1) if freq_obs > 0 else None,
        }
    return {
        "vezes": int(vezes),
        "nunca": vezes == 0,
        "ultimo_concurso": (ultimo or {}).get("concurso"),
        "ultimo_data": (ultimo or {}).get("data") or "",
        "atraso_atual": atr["atraso_atual"],
        "atraso_medio": atr["atraso_medio"],
        "atraso_max": atr["atraso_max"],
        "freq_obs": round(freq_obs, 6),
        "esperado_p": round(esperado, 8) if esperado_p is not None else None,
        "esperado_vezes": esperado_vezes,
        "diff_pct": diff_pct,
        "tendencia_50": _tend(50),
        "tendencia_100": _tend(100),
        "prob_teorica_nunca": (
            round((1.0 - esperado) ** total, 8) if esperado_p is not None and total else None
        ),
    }


def analisar_possiveis(
    modality_key: str,
    *,
    base_estatistica: str = "geral",
    incluir_maior: bool = False,
) -> Dict[str, Any]:
    """Sequências possíveis da modalidade (N/K próprios) com métricas Contida / Exata."""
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
    dmin = int(cfg["dezena_min"])
    dmax = int(cfg["dezena_max"])
    n_universo = dmax - dmin + 1
    k_sorteio = int(cfg["sorteadas"])
    tamanhos = tamanhos_possiveis_modalidade(
        sorteadas=k_sorteio,
        dezena_min=dmin,
        dezena_max=dmax,
    )
    if not tamanhos:
        return {
            "sucesso": False,
            "erro": "Esta modalidade não tem sequências consecutivas possíveis no volante.",
        }
    max_tam = max(tamanhos)
    lista = AnaliseEscolhaVisualService.listar_sorteios(
        modality_key,
        ordem="asc",
        limite=0,
        base_estatistica=base_estatistica,
    )
    if not lista.get("sucesso"):
        return lista

    sorteios = list(lista.get("sorteios") or [])
    total = len(sorteios)
    ordem_concursos = [int(s.get("concurso") or 0) for s in sorteios]
    mapa_idx = {c: i for i, c in enumerate(ordem_concursos)}

    catalogo: Dict[Tuple[int, ...], Dict[str, Any]] = {}
    for tam in tamanhos:
        for chave in _todas_sequencias_possiveis(tam, dmin, dmax):
            catalogo[chave] = {
                "nums": list(chave),
                "texto": " ".join(_fmt(n, pad) for n in chave),
                "tamanho": tam,
                "nome": NOMES_POSSIVEIS.get(tam, TAMANHOS.get(tam, str(tam))),
                "borda": _eh_borda(chave, dmin, dmax),
                "contida": {"concursos": []},
                "exata": {"concursos": []},
                "maior": {"concursos": []},
            }

    resumo_modos: Dict[str, Dict[int, Dict[str, Any]]] = {
        "contida": {},
        "exata": {},
        "maior": {},
    }
    for modo in resumo_modos:
        for tam in tamanhos:
            resumo_modos[modo][tam] = {
                "tamanho": tam,
                "nome": NOMES_POSSIVEIS.get(tam, str(tam)),
                "concursos_com": 0,
                "ocorrencias": 0,
            }

    dist_maior: Counter = Counter()
    dist_pares: Counter = Counter()

    for s in sorteios:
        nums = [int(x) for x in (s.get("numeros_ordenados") or s.get("numeros") or [])]
        conc = int(s.get("concurso") or 0)
        data = s.get("data") or ""
        runs = grupos_consecutivos(nums)
        ref = {"concurso": conc, "data": data}

        maior_tam = max((len(r) for r in runs), default=0)
        dist_maior[maior_tam] += 1
        dist_pares[sum(max(0, len(r) - 1) for r in runs)] += 1

        vistos_contida: Dict[int, Set[Tuple[int, ...]]] = defaultdict(set)
        vistos_exata: Dict[int, Set[Tuple[int, ...]]] = defaultdict(set)

        for run in runs:
            m = len(run)
            if m < 2:
                continue
            chave_exata = tuple(int(x) for x in run)
            # Exata: só o bloco completo, e só se o tamanho existe no catálogo da modalidade
            if chave_exata in catalogo and m in resumo_modos["exata"]:
                catalogo[chave_exata]["exata"]["concursos"].append(dict(ref))
                vistos_exata[m].add(chave_exata)
                resumo_modos["exata"][m]["ocorrencias"] += 1

            # Contida: janelas até o teto da modalidade (ex.: run de 9 na Lotofácil → só k≤7)
            for k in range(2, min(m, max_tam) + 1):
                if k not in resumo_modos["contida"]:
                    continue
                for chave in _janelas_no_run(run, k):
                    if chave not in catalogo:
                        continue
                    catalogo[chave]["contida"]["concursos"].append(dict(ref))
                    vistos_contida[k].add(chave)
                    resumo_modos["contida"][k]["ocorrencias"] += 1

            if (
                incluir_maior
                and MODO_MAIOR_HABILITADO
                and m == maior_tam
                and chave_exata in catalogo
                and m in resumo_modos["maior"]
            ):
                catalogo[chave_exata]["maior"]["concursos"].append(dict(ref))
                resumo_modos["maior"][m]["ocorrencias"] += 1

        for tam, chaves in vistos_contida.items():
            if chaves and tam in resumo_modos["contida"]:
                resumo_modos["contida"][tam]["concursos_com"] += 1
        for tam, chaves in vistos_exata.items():
            if chaves and tam in resumo_modos["exata"]:
                resumo_modos["exata"][tam]["concursos_com"] += 1
        if (
            incluir_maior
            and MODO_MAIOR_HABILITADO
            and maior_tam in resumo_modos["maior"]
        ):
            resumo_modos["maior"][maior_tam]["concursos_com"] += 1

    modos_out: Dict[str, Any] = {}
    for modo in ("contida", "exata"):
        seqs = []
        for chave, base in catalogo.items():
            aparicoes = base[modo]["concursos"]
            p = probabilidade_teorica(
                base["tamanho"],
                modo=modo,
                borda=bool(base["borda"]),
                n_universo=n_universo,
                k_sorteio=k_sorteio,
            )
            met = _metricas_sequencia(aparicoes, ordem_concursos, mapa_idx, total, p)
            seqs.append({
                "nums": base["nums"],
                "texto": base["texto"],
                "tamanho": base["tamanho"],
                "nome": base["nome"],
                "borda": base["borda"],
                "concursos": aparicoes,
                **met,
            })
        seqs.sort(key=lambda r: (int(r["tamanho"]), tuple(r["nums"])))
        resumo = []
        for tam in tamanhos:
            bloco = resumo_modos[modo][tam]
            resumo.append({
                "tamanho": tam,
                "nome": bloco["nome"],
                "ocorrencias": bloco["ocorrencias"],
                "concursos_com": bloco["concursos_com"],
                "percentual_concursos": _pct(bloco["concursos_com"], total),
                "qtd_possiveis": len(_todas_sequencias_possiveis(tam, dmin, dmax)),
            })
        modos_out[modo] = {
            "sequencias": seqs,
            "resumo": resumo,
        }

    return {
        "sucesso": True,
        "modality_key": modality_key,
        "modality_nome": cfg["nome"],
        "pad_width": pad,
        "dezena_min": dmin,
        "dezena_max": dmax,
        "sorteadas": k_sorteio,
        "universo": n_universo,
        "tamanhos": tamanhos,
        "nomes_tamanho": {str(t): NOMES_POSSIVEIS.get(t, str(t)) for t in tamanhos},
        "base": base_estatistica,
        "total_concursos": total,
        "total_sequencias": len(catalogo),
        "primeiro_concurso": ordem_concursos[0] if ordem_concursos else None,
        "ultimo_concurso": ordem_concursos[-1] if ordem_concursos else None,
        "modos_disponiveis": ["contida", "exata"] + (
            ["maior"] if (incluir_maior and MODO_MAIOR_HABILITADO) else []
        ),
        "aviso": (
            "Os sorteios são aleatórios. Estas estatísticas descrevem o histórico "
            "e não aumentam a chance de acerto."
        ),
        "modos": modos_out,
        "distribuicao_maior": [
            {"tamanho": int(t), "concursos": int(q)}
            for t, q in sorted(dist_maior.items())
        ],
        "distribuicao_pares": [
            {"pares": int(p), "concursos": int(q)}
            for p, q in sorted(dist_pares.items())
        ],
    }


# ---------------------------------------------------------------------------
# Gerador: padrões dos N últimos concursos + universo "não saíram" + distanciamento
# ---------------------------------------------------------------------------


def _contagem_de_perfil(perfil: Dict[str, Any]) -> Counter:
    cont: Counter = Counter()
    raw = perfil.get("contagem") or {}
    for k, v in raw.items():
        try:
            cont[int(k)] = int(v)
        except (TypeError, ValueError):
            continue
    if cont:
        return cont
    for tam in perfil.get("tamanhos") or []:
        cont[int(tam)] += 1
    return cont


def _blocos_no_pool(
    pool: Sequence[int],
    tamanho: int,
    usados: Set[int],
) -> List[Tuple[int, ...]]:
    """Blocos consecutivos de `tamanho` contidos no pool e sem colar em usados."""
    disponivel = sorted(set(int(x) for x in pool) - set(usados))
    if tamanho < 2 or len(disponivel) < tamanho:
        return []
    out: List[Tuple[int, ...]] = []
    for i in range(len(disponivel) - tamanho + 1):
        bloco = tuple(disponivel[i : i + tamanho])
        if any(bloco[j + 1] - bloco[j] != 1 for j in range(tamanho - 1)):
            continue
        # não colar em dezena já usada (evita fundir runs)
        if (bloco[0] - 1) in usados or (bloco[-1] + 1) in usados:
            continue
        out.append(bloco)
    return out


def _isoladas_seguras(pool: Sequence[int], usados: Set[int]) -> List[int]:
    """Candidatas que não formam sequência com o que já está na aposta."""
    out = []
    for n in sorted(set(int(x) for x in pool) - set(usados)):
        if (n - 1) in usados or (n + 1) in usados:
            continue
        out.append(n)
    return out


def _perfil_bate(combo: Sequence[int], alvo: Counter) -> bool:
    grupos = grupos_consecutivos(combo)
    got = Counter(len(g) for g in grupos)
    return got == Counter({k: v for k, v in alvo.items() if v > 0})


def _montar_formacao(
    contagem: Counter,
    qtd: int,
    pool_pref: Sequence[int],
    pool_extra: Sequence[int],
    rng: random.Random,
    *,
    tentativas: int = 80,
) -> Optional[Dict[str, Any]]:
    """Tenta montar aposta com a formação exata. Prioriza pool_pref; completa com extra."""
    alvo = Counter({k: int(v) for k, v in contagem.items() if int(v) > 0})
    precisao_slots = sum(tam * q for tam, q in alvo.items())
    if precisao_slots > qtd:
        return None
    isoladas_need = qtd - precisao_slots

    for nivel in (1, 2):
        # 1 = só universo preferencial; 2 = universo + atrasadas
        pools_run = list(pool_pref) if nivel == 1 else list(dict.fromkeys(list(pool_pref) + list(pool_extra)))
        for _ in range(max(1, int(tentativas))):
            usados: Set[int] = set()
            blocos: List[Tuple[int, ...]] = []
            ok = True
            for tam in sorted(alvo.keys(), reverse=True):
                for _n in range(int(alvo[tam])):
                    opcoes = _blocos_no_pool(pools_run, tam, usados)
                    if not opcoes:
                        ok = False
                        break
                    bloco = rng.choice(opcoes)
                    usados.update(bloco)
                    blocos.append(bloco)
                if not ok:
                    break
            if not ok:
                continue

            # isoladas
            for _i in range(isoladas_need):
                cand = _isoladas_seguras(pools_run, usados)
                if nivel == 1:
                    # manter 100% no universo se possível
                    cand = [n for n in cand if n in set(pool_pref)]
                if not cand:
                    ok = False
                    break
                escolhido = rng.choice(cand)
                usados.add(escolhido)
            if not ok or len(usados) != qtd:
                continue
            combo = sorted(usados)
            if not _perfil_bate(combo, alvo):
                continue
            do_universo = [n for n in combo if n in set(pool_pref)]
            complemento = [n for n in combo if n not in set(pool_pref)]
            return {
                "dezenas": combo,
                "nivel": nivel,
                "do_universo": do_universo,
                "complemento": complemento,
                "blocos": blocos,
            }
    return None


def gerar_por_ultimos_padroes(
    modality_key: str,
    *,
    quantidade: int,
    qtd_dezenas: int = 7,
    base_estatistica: str = "geral",
    seed: Optional[int] = None,
    distanciamento: bool = True,
    k_dist: int = 1,
    limite_min: int = 60,
    overlap_max: int = 4,
    candidatas: int = 1000,
) -> Dict[str, Any]:
    """Gera N apostas espelhando a Situação dos N últimos concursos + distanciamento."""
    from analise_escolha_visual import distanciamento as dist
    from analise_escolha_visual import distanciamento_config as dcfg
    from analise_estudos.specs import get_estudos_config, tem_analise_estudos
    from geradores_elite.modality_config import MODALITIES

    if not tem_analise_estudos(modality_key) or modality_key == "supersete":
        return {"sucesso": False, "erro": "Modalidade não suportada para este gerador."}

    n = max(0, int(quantidade or 0))
    if n <= 0:
        return {"sucesso": False, "erro": "Informe a quantidade de apostas (N) > 0."}

    mod = MODALITIES.get(modality_key) or {}
    pick_min = int(mod.get("pick_min") or get_estudos_config(modality_key)["sorteadas"])
    pick_max = int(mod.get("pick_max") or pick_min)
    qtd = int(qtd_dezenas or pick_min)
    if qtd < pick_min or qtd > pick_max:
        return {
            "sucesso": False,
            "erro": f"Quantidade de dezenas deve estar entre {pick_min} e {pick_max}.",
        }

    analise = analisar(modality_key, base_estatistica=base_estatistica)
    if not analise.get("sucesso"):
        return analise

    linhas = list(analise.get("linhas") or [])
    if not linhas:
        return {"sucesso": False, "erro": "Sem concursos no histórico."}
    # analisar() varre em ordem cronológica → último = mais recente
    recentes = list(reversed(linhas))

    univ = dist.universo_nao_sairam(modality_key)
    if not univ.get("sucesso"):
        return univ
    pool_univ = list(univ["dezenas"])
    pool_atraso = dist.ranking_atraso(modality_key, pool_univ)
    ultimo_nums = list(univ.get("resultado") or [])

    refs_hard = dist.referencias_hard(modality_key, k=k_dist) if distanciamento else []
    ref_soft = refs_hard[0] if refs_hard else None

    refs_regua = None
    if distanciamento and ref_soft is not None:
        refs_regua = ref_soft.get("regua_deslocs") and None
        # refs reais para régua da candidata: mesmas referências do último
        try:
            from analise_gaps_ciclo.core import analisar_regua_combinacoes
            from resumo_modalidade.concurso import _linhas_sorteio

            rows = _linhas_sorteio(modality_key)
            ordenados = [list(s.get("numeros_ordenados") or []) for s in rows]
            combos = [ordenados[-1]] + ordenados[:-1]
            regua = analisar_regua_combinacoes(combos, limite_linhas=1)
            refs_regua = [p.get("referencia") for p in (regua.get("referencias") or [])]
        except Exception:
            refs_regua = None

    rng = random.Random(seed)
    avisos: List[str] = []
    ciclou = n > len(recentes)
    if ciclou:
        avisos.append(
            f"N={n} supera o histórico ({len(recentes)}). "
            "As configurações ciclam do mais recente ao mais antigo."
        )

    apostas: List[Dict[str, Any]] = []
    vistas: Set[frozenset] = set()
    anteriores: List[Set[int]] = []
    limite = max(dcfg.LIMITE_RELAX_PISO, int(limite_min if limite_min is not None else dcfg.LIMITE_MIN_PADRAO))
    n_cand = max(50, int(candidatas or dcfg.CANDIDATAS_POR_APOSTA))
    overlap = max(0, int(overlap_max if overlap_max is not None else dcfg.OVERLAP_MAX_PADRAO))

    for i in range(n):
        fonte = recentes[i % len(recentes)]
        nums_fonte = [int(x) for x in (fonte.get("dezenas_nums") or [])]
        if not nums_fonte:
            for g in fonte.get("grupos") or []:
                nums_fonte.extend(int(x) for x in (g.get("nums") or []))
        perfil = perfil_combinacao(grupos_consecutivos(nums_fonte))
        contagem = _contagem_de_perfil(perfil)
        rotulo = perfil.get("rotulo") or fonte.get("combinacao_rotulo") or "Sem sequência"
        conc_fonte = int(fonte.get("concurso") or 0)

        conflito_seq = bool(
            distanciamento
            and ref_soft
            and (perfil.get("chave") or "nenhuma") == (ref_soft.get("sequencia_chave") or "nenhuma")
            and i % len(recentes) == 0
        )

        melhores: List[Dict[str, Any]] = []
        limite_uso = limite
        relax_avisado = False

        while limite_uso >= dcfg.LIMITE_RELAX_PISO:
            melhores = []
            for _t in range(n_cand):
                montada = _montar_formacao(
                    contagem, qtd, pool_univ, pool_atraso, rng,
                    tentativas=dcfg.TENTATIVAS_MONTAGEM,
                )
                if not montada:
                    continue
                combo = montada["dezenas"]
                chave = frozenset(combo)
                if chave in vistas:
                    continue
                # diversidade
                if any(len(chave & ant) > overlap for ant in anteriores):
                    continue

                mes = _mes_para_aposta(modality_key, len(apostas))
                fp = dist.fingerprint_dezenas(
                    modality_key,
                    combo,
                    anterior=ultimo_nums,
                    mes_nome=mes.get("mes_nome") or "",
                    refs_regua=refs_regua,
                )
                if distanciamento and refs_hard and not dist.passa_hard(fp, refs_hard):
                    continue
                sc = {"score": 100.0, "detalhes": {}}
                if distanciamento and ref_soft:
                    sc = dist.score_soft(fp, ref_soft)
                    if float(sc["score"]) < float(limite_uso):
                        continue
                melhores.append({
                    "montada": montada,
                    "fp": fp,
                    "score": sc,
                    "mes": mes,
                })
            if melhores:
                break
            if distanciamento:
                novo = limite_uso - dcfg.LIMITE_RELAX_PASSO
                if novo < dcfg.LIMITE_RELAX_PISO:
                    break
                limite_uso = novo
                relax_avisado = True
            else:
                break

        if not melhores:
            # prioridade 3: não inventar — registrar falha
            avisos.append(
                f"Aposta #{len(apostas) + 1}: não foi possível montar "
                f"«{rotulo}» (padrão do {conc_fonte}) com o universo e o distanciamento."
            )
            continue

        if relax_avisado:
            avisos.append(
                f"Aposta #{len(apostas) + 1}: limite de distanciamento relaxado para {limite_uso}."
            )

        melhores.sort(key=lambda x: -float(x["score"]["score"]))
        # sorteia entre o top 10%
        corte = max(1, len(melhores) // 10)
        escolha = rng.choice(melhores[:corte])
        montada = escolha["montada"]
        combo = montada["dezenas"]
        mes = escolha["mes"]
        vistas.add(frozenset(combo))
        anteriores.append(set(combo))

        nivel = int(montada["nivel"])
        nivel_txt = (
            "100% universo «não saíram»" if nivel == 1 and not montada["complemento"]
            else "configuração exata com complemento"
        )
        pad = int(analise.get("pad_width") or 2)
        texto_dez = " ".join(_fmt(n, pad) for n in combo)
        texto = texto_dez
        if mes.get("mes_abrev"):
            texto = f"{texto_dez} {mes['mes_abrev']}"

        item = {
            "numero": len(apostas) + 1,
            "dezenas": combo,
            "texto": texto,
            "tipo_pedido": rotulo,
            "padrao_rotulo": rotulo,
            "padrao_concurso": conc_fonte,
            "padrao_origem": f"padrão do {conc_fonte}",
            "universo_qtd": len(montada["do_universo"]),
            "universo_dezenas": montada["do_universo"],
            "complemento_dezenas": montada["complemento"],
            "nivel_universo": nivel,
            "nivel_txt": nivel_txt,
            "distanciamento_ativo": bool(distanciamento),
            "distanciamento_score": escolha["score"]["score"] if distanciamento else None,
            "distanciamento_detalhes": escolha["score"].get("detalhes") if distanciamento else None,
            "conflito_sequencia": conflito_seq,
            "sequencias": [
                {
                    "tamanho": len(b),
                    "nome": TAMANHOS.get(len(b), str(len(b))),
                    "nums": list(b),
                    "texto": " ".join(_fmt(n, pad) for n in b),
                }
                for b in montada["blocos"]
            ],
            "grupos_detectados": [
                {
                    "tamanho": len(g),
                    "nome": TAMANHOS.get(len(g), str(len(g))),
                    "texto": " ".join(_fmt(n, pad) for n in g),
                }
                for g in grupos_consecutivos(combo)
            ],
            **mes,
        }
        if conflito_seq:
            item["aviso_conflito"] = (
                "Formação do último concurso coincide com a Sequência do perfil; "
                "o distanciamento soft cede nesse eixo."
            )
        apostas.append(item)

    if not apostas:
        return {
            "sucesso": False,
            "erro": "Nenhuma aposta pôde ser montada com os critérios pedidos.",
            "avisos": avisos,
        }

    resultado: Dict[str, Any] = {
        "sucesso": True,
        "criterio": "ultimos_padroes",
        "modality_key": modality_key,
        "qtd_dezenas": qtd,
        "quantidade": len(apostas),
        "quantidade_pedida": n,
        "apostas": apostas,
        "avisos": avisos,
        "ciclou_padroes": ciclou,
        "universo_concurso": univ.get("concurso"),
        "universo_dezenas": pool_univ,
        "distanciamento": {
            "ativo": bool(distanciamento),
            "k": int(k_dist),
            "limite_min": int(limite),
            "refs": [
                {
                    "concurso": r.get("concurso"),
                    "padrao": r.get("padrao"),
                    "padrao_final": r.get("padrao_final"),
                    "soma": r.get("soma"),
                    "gaps_classificado": r.get("gaps_classificado"),
                }
                for r in (refs_hard or [])
            ],
        },
        "aviso_legal": (
            "Os sorteios são aleatórios e independentes. "
            "Este critério organiza as apostas pelo histórico e não aumenta a chance de acerto."
        ),
    }

    try:
        from geradores_elite.validacao.validador_global import ValidadorGeradoresElite

        resultado = ValidadorGeradoresElite.aplicar(
            resultado,
            origem="escolha_visual_ultimos_padroes",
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
