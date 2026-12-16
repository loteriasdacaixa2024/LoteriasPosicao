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

    def api_geracao_padrao_pagina():
        from analise_inteligentes_diadesorte.service import make_inteligentes_service

        try:
            corpo = request.get_json(silent=True) or {}
            svc = make_inteligentes_service(modality_key)
            return jsonify(svc.paginas_das_apostas(corpo.get("apostas") or []))
        except Exception as e:
            return jsonify({"sucesso": False, "erro": str(e)}), 500

    def api_geracao_padrao_retrato():
        from resumo_modalidade.concurso import retratos_apostas

        try:
            corpo = request.get_json(silent=True) or {}
            concurso = int(corpo.get("concurso") or 0)
            apostas = corpo.get("apostas") or []
            return jsonify(retratos_apostas(modality_key, concurso, apostas))
        except Exception as e:
            return jsonify({"sucesso": False, "erro": str(e)}), 500

    def api_geracao_padrao_historico():
        from geracao_padrao.historico import gravar, ler, listar

        try:
            if request.method == "GET":
                concurso = request.args.get("concurso", type=int)
                if not concurso:
                    return jsonify({"status": "error", "message": "Informe o concurso."}), 400
                return jsonify({
                    "status": "success",
                    "concurso": concurso,
                    "itens": listar(modality_key, concurso),
                    "registro": ler(modality_key, concurso, request.args.get("id")),
                })
            corpo = request.get_json(silent=True) or {}
            salvo = gravar(modality_key, corpo)
            return jsonify({"status": "success", **salvo})
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)}), 500

    def api_geracao_padrao_gastos():
        from geracao_padrao.gastos import gravar, ler, soma_outras, soma_todas

        try:
            if request.method == "GET":
                mapa = ler()
                return jsonify({
                    "status": "success",
                    "gastos": mapa,
                    "atual": float(mapa.get(modality_key) or 0),
                    "outras": soma_outras(modality_key, mapa),
                    "total": soma_todas(mapa),
                })
            corpo = request.get_json(silent=True) or {}
            if "valor" in corpo:
                valor = corpo.get("valor")
            else:
                return jsonify({"status": "error", "message": "Informe o valor."}), 400
            mapa = gravar(modality_key, valor)
            return jsonify({
                "status": "success",
                "gastos": mapa,
                "atual": float(mapa.get(modality_key) or 0),
                "outras": soma_outras(modality_key, mapa),
                "total": soma_todas(mapa),
            })
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)}), 500

    api_geracao_padrao.__name__ = f"api_geracao_padrao_{modality_key}"
    api_geracao_padrao_pagina.__name__ = f"api_geracao_padrao_pagina_{modality_key}"
    api_geracao_padrao_retrato.__name__ = f"api_geracao_padrao_retrato_{modality_key}"
    api_geracao_padrao_historico.__name__ = f"api_geracao_padrao_historico_{modality_key}"
    api_geracao_padrao_gastos.__name__ = f"api_geracao_padrao_gastos_{modality_key}"
    bp.add_url_rule(
        "/api/geracao-padrao",
        endpoint=api_geracao_padrao.__name__,
        view_func=api_geracao_padrao,
        methods=["GET", "POST"],
    )
    bp.add_url_rule(
        "/api/geracao-padrao/pagina",
        endpoint=api_geracao_padrao_pagina.__name__,
        view_func=api_geracao_padrao_pagina,
        methods=["POST"],
    )
    bp.add_url_rule(
        "/api/geracao-padrao/retrato",
        endpoint=api_geracao_padrao_retrato.__name__,
        view_func=api_geracao_padrao_retrato,
        methods=["POST"],
    )
    bp.add_url_rule(
        "/api/geracao-padrao/historico",
        endpoint=api_geracao_padrao_historico.__name__,
        view_func=api_geracao_padrao_historico,
        methods=["GET", "POST"],
    )
    bp.add_url_rule(
        "/api/geracao-padrao/gastos",
        endpoint=api_geracao_padrao_gastos.__name__,
        view_func=api_geracao_padrao_gastos,
        methods=["GET", "POST"],
    )
    return api_geracao_padrao
