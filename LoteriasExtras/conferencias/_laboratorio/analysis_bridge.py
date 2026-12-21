# -*- coding: utf-8 -*-
"""Consome análises prontas do LoteriasPosicao. Não inventa fórmula."""
from __future__ import annotations

import os
import random
import sys
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

_LAB = os.path.dirname(os.path.abspath(__file__))
_CONF = os.path.dirname(_LAB)
_EXTRAS = os.path.dirname(_CONF)
POS_ROOT = os.path.dirname(_EXTRAS)
SHARED = os.path.join(POS_ROOT, "_shared")

FOLDER_TO_KEY = {
    "lotofacil": "lotofacil",
    "diadesorte": "diadesorte",
    "quina": "quina",
    "megasena": "megasena",
    "lotomania": "lotomania",
    "timemania": "timemania",
    "duplasena": "duplasena",
    "maismilionaria": "maismilionaria",
    "super7": "supersete",
    "supersete": "supersete",
}

_DNA_APPS: Dict[str, Any] = {}


def _ensure_paths(app_dir: Optional[str] = None) -> None:
    for p in (SHARED, POS_ROOT):
        if p not in sys.path:
            sys.path.insert(0, p)
    if app_dir and app_dir not in sys.path:
        sys.path.insert(0, app_dir)


def key_from_app(app) -> str:
    folder = os.path.basename(os.path.abspath(getattr(app, "root_path", "") or ""))
    return FOLDER_TO_KEY.get(folder, folder)


def _spec(key: str):
    _ensure_paths()
    from analises_gerais.registry import SPECS_BY_KEY

    spec = SPECS_BY_KEY.get(key)
    if spec is None:
        raise RuntimeError(f"Modalidade sem spec de análise: {key}")
    return spec


def _linhas_historico(key: str) -> Tuple[List[Dict[str, Any]], Any]:
    spec = _spec(key)
    from analises_gerais.loader import carregar_sorteios

    rows, status = carregar_sorteios(spec, POS_ROOT)
    if status != "ok" and not rows:
        raise RuntimeError(status or "Sem concursos na análise.")
    linhas = [{"concurso": c, "dezenas": dz} for c, _dt, dz in rows]
    return linhas, spec


def _ranking_diagonais(key: str) -> Tuple[List[Dict[str, Any]], Any]:
    linhas, spec = _linhas_historico(key)
    _ensure_paths()
    from analise_inteligentes_diadesorte.diagonais_volante import cruzar_linhas

    dmin, dmax = _dmin_dmax(key, spec)
    cruz = cruzar_linhas(
        linhas,
        dmin=dmin,
        dmax=dmax,
        cols=spec.colunas or 10,
        top_n=3,
    )
    ranking = list(cruz.get("ranking_diagonais") or [])
    return ranking, spec


def _dmin_dmax(key: str, spec) -> Tuple[int, int]:
    if key == "lotomania":
        return 0, 99
    return 1, int(spec.total_dezenas)


def _purge_models_modules() -> None:
    for name in list(sys.modules):
        if name == "models" or name.startswith("models."):
            sys.modules.pop(name, None)


def _dna_app(key: str):
    if key in _DNA_APPS:
        return _DNA_APPS[key]
    spec = _spec(key)
    app_dir = os.path.join(POS_ROOT, spec.app_dir)
    db_file = os.path.join(app_dir, "instance", spec.db_filename)
    if not os.path.isfile(db_file):
        raise RuntimeError(f"Banco de análise não encontrado: {db_file}")
    _purge_models_modules()
    _ensure_paths(app_dir)
    from flask import Flask
    from models.shared import db

    app = Flask(f"lab_dna_{key}")
    uri = "sqlite:///" + db_file.replace("\\", "/")
    app.config["SQLALCHEMY_DATABASE_URI"] = uri
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    db.init_app(app)
    _DNA_APPS[key] = (app, db)
    return _DNA_APPS[key]


def _gerar_dna(key: str, quantidade: int = 12) -> Dict[str, Any]:
    app, db = _dna_app(key)
    with app.app_context():
        db.session.remove()
        from resumo_modalidade.gerador import gerar_apostas_dna

        return gerar_apostas_dna(key, quantidade=quantidade)


def _escolher_semente(ranking: Sequence[Dict[str, Any]], evitar: Set[str]) -> Optional[Dict[str, Any]]:
    seeds = [
        s for s in ranking
        if s.get("nums") and 2 <= int(s.get("len") or 0) <= 3
        and str(s.get("key") or "") not in evitar
    ]
    if not seeds:
        seeds = [s for s in ranking if s.get("nums") and 2 <= int(s.get("len") or 0) <= 3]
    if not seeds:
        return None
    pesos = [max(1, int(s.get("vezes") or 1)) for s in seeds]
    return random.choices(seeds, weights=pesos, k=1)[0]


def _contem_semente(dezenas: Sequence[int], seed: Dict[str, Any]) -> bool:
    need = set(int(x) for x in (seed.get("nums") or []))
    return bool(need) and need <= set(int(x) for x in dezenas)


def _completar(base: Sequence[int], pick: int, extras: Sequence[int], universo: Sequence[int]) -> List[int]:
    out: List[int] = []
    seen: Set[int] = set()
    uni = set(int(x) for x in universo)
    for n in list(base) + list(extras) + list(universo):
        n = int(n)
        if n in seen or n not in uni:
            continue
        seen.add(n)
        out.append(n)
        if len(out) >= pick:
            break
    return sorted(out)


def gerar_combinacao(
    key: str,
    pick: Optional[int] = None,
    evitar_numeros: Optional[Sequence[Sequence[int]]] = None,
) -> Dict[str, Any]:
    """Uma combinação para o PLAY: semente de diagonal já ranqueada + DNA existente."""
    if key == "supersete":
        return {
            "sucesso": False,
            "erro": "Super Sete é por colunas; o gerador de diagonal+DNA do volante não se aplica.",
            "fallback": "aleatorio",
        }

    ranking, spec = _ranking_diagonais(key)
    dmin, dmax = _dmin_dmax(key, spec)
    universo = list(range(dmin, dmax + 1))
    k_oficial = int(spec.sorteadas)
    pick = int(pick or k_oficial)
    pick = max(k_oficial, min(pick, len(universo)))

    seed = _escolher_semente(ranking, set())
    dna_out: Dict[str, Any] = {}
    try:
        dna_out = _gerar_dna(key, quantidade=12)
    except Exception as exc:
        dna_out = {"sucesso": False, "erro": str(exc)}

    apostas = list((dna_out or {}).get("apostas") or []) if dna_out.get("sucesso") else []
    nucleo = list((dna_out or {}).get("nucleo_fortes") or [])
    seed_nums = [int(x) for x in (seed.get("nums") or [])] if seed else []
    escolhida: Optional[List[int]] = None
    origem = "diagonal+dna"

    if seed and apostas:
        for ap in apostas:
            dz = [int(x) for x in (ap.get("dezenas") or [])]
            if _contem_semente(dz, seed):
                escolhida = dz
                origem = "dna_com_diagonal"
                break
        if escolhida is None:
            escolhida = seed_nums + [int(x) for x in (apostas[0].get("dezenas") or [])]
            origem = "diagonal_plantada_dna"
    elif apostas:
        escolhida = [int(x) for x in (apostas[0].get("dezenas") or [])]
        origem = "dna"
    elif seed:
        escolhida = seed_nums
        origem = "diagonal"
    else:
        return {
            "sucesso": False,
            "erro": "Análises indisponíveis para gerar (sem ranking de diagonal e sem DNA).",
            "fallback": "aleatorio",
        }

    extras = seed_nums + nucleo
    for ap in apostas[1:4]:
        extras.extend(int(x) for x in (ap.get("dezenas") or []))

    numeros = _completar(escolhida or [], pick, extras, universo)

    evitar = [tuple(sorted(int(n) for n in row)) for row in (evitar_numeros or []) if row]
    if tuple(numeros) in evitar and apostas:
        for ap in apostas:
            cand = _completar(seed_nums + [int(x) for x in (ap.get("dezenas") or [])], pick, extras, universo)
            if tuple(cand) not in evitar:
                numeros = cand
                break

    return {
        "sucesso": True,
        "numeros": numeros,
        "origem": origem,
        "modo": "analises",
        "diagonal": {
            "nums": list(seed.get("nums") or []) if seed else [],
            "dir": seed.get("dir") if seed else None,
            "tipo": seed.get("tipo") if seed else None,
            "vezes": seed.get("vezes") if seed else 0,
            "key": seed.get("key") if seed else None,
        } if seed else None,
        "dna_ok": bool(dna_out.get("sucesso")),
        "nota": (
            "Combinação gerada pelas análises prontas (diagonal do volante + DNA). "
            "Não é previsão do próximo concurso."
        ),
    }
