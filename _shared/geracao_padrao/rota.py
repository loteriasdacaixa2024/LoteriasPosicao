# -*- coding: utf-8 -*-
"""Liga a aba Geração por padrão no desdobramento de cada modalidade."""
from __future__ import annotations


def registrar_geracao_padrao(bp, modality_key: str):
    from flask import jsonify, request

    def api_geracao_padrao():
        from geracao_padrao.service import GeracaoPadraoService

        GeracaoPadraoService.usar(modality_key)
        try:
            if request.method == "GET":
                return jsonify(GeracaoPadraoService.contexto())
            pedido = request.get_json(silent=True) or {}
            return jsonify(GeracaoPadraoService.gerar(pedido))
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)}), 500

    api_geracao_padrao.__name__ = f"api_geracao_padrao_{modality_key}"
    bp.add_url_rule(
        "/api/geracao-padrao",
        endpoint=api_geracao_padrao.__name__,
        view_func=api_geracao_padrao,
        methods=["GET", "POST"],
    )
    return api_geracao_padrao
