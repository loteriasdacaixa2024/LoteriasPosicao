# -*- coding: utf-8 -*-
"""Pesos e limites do distanciamento do último resultado (Gerador EV).

Todos os softs começam com peso 1 (sem dobra). Hard não entra no score.
"""
from __future__ import annotations

from typing import Dict

# Janela de concursos cujos PI / PF / gaps classificados / soma são proibidos.
K_PADRAO = 1
K_MIN = 1
K_MAX = 3

# Score soft 0–100: candidatas abaixo do limite são descartadas (com relaxamento).
LIMITE_MIN_PADRAO = 60
LIMITE_RELAX_PASSO = 10
LIMITE_RELAX_PISO = 30

# Amostragem por aposta.
CANDIDATAS_POR_APOSTA = 1000
TENTATIVAS_MONTAGEM = 80

# Diversidade entre apostas (máx. dezenas em comum).
OVERLAP_MAX_PADRAO = 4

# Soft: peso igual em todas as métricas pontuadas.
PESOS_SOFT: Dict[str, float] = {
    "pares": 1.0,
    "impares": 1.0,
    "linhas_l": 1.0,
    "repetido": 1.0,
    "sequencia": 1.0,  # assinatura de formação (não os números)
    "finais": 1.0,
    "diagonais": 1.0,
    "digitos": 1.0,
    "mes": 1.0,
    "jogos": 1.0,
    "regua": 1.0,
    "geometria": 1.0,
    "gaps_ordem": 1.0,  # soft; hard prefere gaps classificados
}

HARD_CAMPOS = ("padrao", "padrao_final", "gaps_classificado", "soma")
