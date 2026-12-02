# -*- coding: utf-8 -*-
"""Rota /analise/resumos-modalidade/ — só este pacote."""
from __future__ import annotations

import json
from typing import Optional
from urllib import error as urlerror
from urllib import request as urlrequest

from flask import Blueprint, Response, current_app, jsonify, render_template, request

from resumos_modalidade.backtest_auto import (
    cancelar,
    iniciar,
    meta_interface,
    painel,
    status,
)
from resumos_modalidade.service import (
    _spec_fonte,
    montar_todos,
    tabela_faixas,
    tabela_geradores,
    tabela_informacoes,
    tabela_ranking,
)


def _repassar(alvo: str, caminho: str, body: Optional[dict] = None):
    fonte = _spec_fonte(alvo)
    url = f"http://127.0.0.1:{fonte['porta']}/analise/resumos-modalidade/api/backtest/{caminho}"
    dados = None if body is None else json.dumps(body).encode("utf-8")
    pedido = urlrequest.Request(
        url,
        data=dados,
        headers={"Content-Type": "application/json", "X-Backtest-Local": "1"},
        method="POST" if body is not None else "GET",
    )
    try:
        with urlrequest.urlopen(pedido, timeout=12) as resposta:
            return Response(resposta.read(), status=resposta.status, mimetype="application/json")
    except urlerror.HTTPError as exc:
        bruto = exc.read()
        if exc.code == 404:
            return jsonify({
                "sucesso": False,
                "erro": (
                    f"O servidor de {fonte['nome']} na porta {fonte['porta']} "
                    "ainda não tem o backtesting. Reinicie essa modalidade."
                ),
            }), 409
        return Response(bruto, status=exc.code, mimetype="application/json")
    except Exception as exc:
        return jsonify({
            "sucesso": False,
            "erro": f"O servidor de {fonte['nome']} na porta {fonte['porta']} não respondeu. {exc}",
        }), 502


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
            backtest_meta=meta_interface(),
            backtest_modality=modality_key,
        )

    @analise_bp.route("/resumos-modalidade/api/backtest/painel")
    def backtest_painel():
        alvo = (request.args.get("modality") or modality_key).strip().lower()
        return jsonify(painel(alvo))

    @analise_bp.route("/resumos-modalidade/api/backtest/executar", methods=["POST"])
    def backtest_executar():
        body = request.get_json(silent=True) or {}
        alvo = str(body.get("modality") or modality_key).strip().lower()
        if alvo != modality_key:
            if request.headers.get("X-Backtest-Local") == "1":
                return jsonify({"sucesso": False, "erro": "Modalidade diferente deste servidor."}), 400
            return _repassar(alvo, "executar", body)
        return jsonify(iniciar(modality_key, body, current_app._get_current_object()))

    @analise_bp.route("/resumos-modalidade/api/backtest/status/<job_id>")
    def backtest_status(job_id: str):
        alvo = (request.args.get("modality") or modality_key).strip().lower()
        if alvo != modality_key:
            if request.headers.get("X-Backtest-Local") == "1":
                return jsonify(status(job_id))
            return _repassar(alvo, f"status/{job_id}")
        return jsonify(status(job_id))

    @analise_bp.route("/resumos-modalidade/api/backtest/cancelar/<job_id>", methods=["POST"])
    def backtest_cancelar(job_id: str):
        alvo = str((request.get_json(silent=True) or {}).get("modality") or modality_key).strip().lower()
        if alvo != modality_key:
            if request.headers.get("X-Backtest-Local") == "1":
                return jsonify(cancelar(job_id))
            return _repassar(alvo, f"cancelar/{job_id}", {"modality": alvo})
        return jsonify(cancelar(job_id))
