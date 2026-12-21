# -*- coding: utf-8 -*-
from flask import jsonify, request

from _laboratorio.analysis_bridge import gerar_combinacao, key_from_app


def register_laboratorio_routes(app):
    if "laboratorio_gerar" in app.view_functions:
        return

    @app.route("/api/laboratorio/gerar", methods=["POST"])
    def laboratorio_gerar():
        key = key_from_app(app)
        data = request.get_json(silent=True) or {}
        pick = data.get("pick")
        try:
            pick = int(pick) if pick not in (None, "", 0, "0") else None
        except (TypeError, ValueError):
            pick = None
        evitar = data.get("evitar") or []
        limpos = []
        for row in evitar:
            if isinstance(row, (list, tuple)):
                try:
                    limpos.append([int(n) for n in row])
                except (TypeError, ValueError):
                    continue
        try:
            out = gerar_combinacao(key, pick=pick, evitar_numeros=limpos)
        except Exception as exc:
            return jsonify({
                "sucesso": False,
                "erro": str(exc),
                "fallback": "aleatorio",
            }), 200
        return jsonify(out), 200
