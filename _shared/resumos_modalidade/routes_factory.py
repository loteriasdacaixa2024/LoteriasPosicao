# -*- coding: utf-8 -*-
"""Rota /analise/resumos-modalidade/ — só este pacote."""
from __future__ import annotations

from flask import Blueprint, render_template

from resumos_modalidade.service import (
    montar_todos,
    tabela_faixas,
    tabela_geradores,
    tabela_informacoes,
    tabela_ranking,
)


def register_resumos_modalidade(analise_bp: Blueprint, modality_key: str) -> None:
    @analise_bp.route("/resumos-modalidade/")
    def resumos_modalidade_page():
        return render_template(
            "resumos_modalidade.html",
            page_title="Resumo Geral das modalidades",
            blocos=montar_todos(),
            faixas=tabela_faixas(),
            rankings=tabela_ranking(),
            informacoes=tabela_informacoes(),
            geradores=tabela_geradores(),
        )
