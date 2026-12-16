# -*- coding: utf-8 -*-
"""Validação de apostas inéditas vs histórico oficial."""
from __future__ import annotations

from typing import Any, Callable, FrozenSet, List, Set, Type

from models.shared import db


def carregar_combinacoes_historicas(
    sorteio_model: Type[Any],
    dezenas_fn: Callable[[Any], List[int]],
    posicional: bool = False,
) -> Set[Any]:
    """Carrega as combinações já sorteadas.

    Padrão: conjunto de dezenas (ordem irrelevante). Posicional (Super Sete): tupla na
    ordem das colunas, pois a mesma coluna com o mesmo dígito é que identifica o resultado.
    """
    rows = db.session.query(sorteio_model).all()
    out: Set[Any] = set()
    for s in rows:
        dz = dezenas_fn(s)
        if dz:
            out.add(tuple(int(x) for x in dz) if posicional else frozenset(dz))
    return out


def aposta_ja_sorteada(dezenas: List[int], historico: Set[Any], posicional: bool = False) -> bool:
    if not dezenas:
        return True
    chave = tuple(int(x) for x in dezenas) if posicional else frozenset(dezenas)
    return chave in historico
