# -*- coding: utf-8 -*-
"""Gasto da Geração por padrão — compartilhado entre as 9 modalidades."""
from __future__ import annotations

import json
import os
import tempfile
from typing import Any, Dict, Optional

from geracao_padrao.historico import PASTA

ARQUIVO = os.path.join(PASTA, "gastos_por_modalidade.json")

# Volume inicial da Geração por padrão: 6 padrões (1 cada); Super Sete = 7 linhas.
_VOLUME_PADRAO = {
    "lotofacil": 6,
    "diadesorte": 6,
    "lotomania": 6,
    "quina": 6,
    "megasena": 6,
    "maismilionaria": 6,
    "duplasena": 6,
    "timemania": 6,
    "supersete": 7,
}

_PRECO_PADRAO = {
    "lotofacil": 3.5,
    "diadesorte": 2.5,
    "lotomania": 3.0,
    "quina": 3.0,
    "megasena": 6.0,
    "maismilionaria": 6.0,
    "duplasena": 3.0,
    "timemania": 3.5,
    "supersete": 3.0,
}

_SLUGS = tuple(_VOLUME_PADRAO.keys())


def _chave(modality_key: str) -> str:
    texto = str(modality_key or "").strip().lower()
    if texto not in _SLUGS:
        raise ValueError("Modalidade inválida.")
    return texto


def _preco(slug: str) -> float:
    try:
        from configuracoes.settings_service import obter_preco_simples

        valor = float(obter_preco_simples(slug))
        if valor > 0:
            return valor
    except Exception:
        pass
    return float(_PRECO_PADRAO.get(slug) or 0)


def gasto_padrao(slug: str) -> float:
    """Gasto inicial: volume padrão × preço simples da modalidade."""
    chave = str(slug or "").strip().lower()
    volume = int(_VOLUME_PADRAO.get(chave) or 6)
    return round(volume * _preco(chave), 2)


def mapa_padrao() -> Dict[str, float]:
    return {slug: gasto_padrao(slug) for slug in _SLUGS}


def _ler_bruto() -> Dict[str, Any]:
    if not os.path.isfile(ARQUIVO):
        return {}
    try:
        with open(ARQUIVO, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        return dados if isinstance(dados, dict) else {}
    except Exception:
        return {}


def _persistir(mapa: Dict[str, Any]) -> None:
    os.makedirs(PASTA, exist_ok=True)
    fd, temporario = tempfile.mkstemp(prefix="gastos.", suffix=".tmp", dir=PASTA)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as arquivo:
            json.dump(mapa, arquivo, ensure_ascii=False, indent=2, sort_keys=True)
        os.replace(temporario, ARQUIVO)
    finally:
        if os.path.exists(temporario):
            try:
                os.remove(temporario)
            except OSError:
                pass


def _normalizar(bruto: Dict[str, Any]) -> Dict[str, float]:
    saida: Dict[str, float] = {}
    for slug in _SLUGS:
        if slug not in bruto:
            saida[slug] = gasto_padrao(slug)
            continue
        try:
            valor = float(bruto.get(slug) or 0)
        except (TypeError, ValueError):
            valor = gasto_padrao(slug)
        if valor < 0:
            valor = 0.0
        saida[slug] = round(valor, 2)
    return saida


def garantir_padroes() -> Dict[str, float]:
    """Garante as 9 modalidades com o gasto inicial (6×preço; Super Sete 7×preço)."""
    bruto = _ler_bruto()
    faltando = [slug for slug in _SLUGS if slug not in bruto]
    mapa = _normalizar(bruto)
    if faltando or not os.path.isfile(ARQUIVO):
        _persistir(mapa)
    return mapa


def ler() -> Dict[str, float]:
    return garantir_padroes()


def gravar(modality_key: str, valor: float) -> Dict[str, float]:
    slug = _chave(modality_key)
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        numero = 0.0
    if numero < 0:
        numero = 0.0
    numero = round(numero, 2)
    mapa = garantir_padroes()
    mapa[slug] = numero
    _persistir(mapa)
    return mapa


def soma_todas(mapa: Optional[Dict[str, float]] = None) -> float:
    dados = mapa if mapa is not None else ler()
    total = 0.0
    for valor in dados.values():
        total += float(valor or 0)
    return round(total, 2)


def soma_outras(modality_key: str, mapa: Optional[Dict[str, float]] = None) -> float:
    slug = str(modality_key or "").strip().lower()
    dados = mapa if mapa is not None else ler()
    total = 0.0
    for chave, valor in dados.items():
        if chave == slug:
            continue
        total += float(valor or 0)
    return round(total, 2)
