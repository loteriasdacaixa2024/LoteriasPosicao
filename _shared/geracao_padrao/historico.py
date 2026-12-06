# -*- coding: utf-8 -*-
"""Histórico das gerações por padrão, separado por modalidade."""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime

PASTA = os.path.abspath(os.path.join(os.path.dirname(__file__), "historico_dados"))


def _chave(modality_key: str) -> str:
    texto = str(modality_key or "").strip().lower()
    if not texto or any(parte in texto for parte in ("/", "\\", "..")):
        raise ValueError("Modalidade inválida.")
    if not texto.replace("-", "").replace("_", "").isalnum():
        raise ValueError("Modalidade inválida.")
    return texto


def _id_seguro(valor) -> str:
    texto = str(valor or "").strip()
    if not texto or any(parte in texto for parte in ("/", "\\", "..")):
        return ""
    if not texto.replace("-", "").replace("_", "").isalnum():
        return ""
    return texto


def _pasta(modality_key: str, concurso: int) -> str:
    return os.path.join(PASTA, _chave(modality_key), str(int(concurso)))


def gravar(modality_key: str, corpo: dict) -> dict:
    concurso = int(corpo.get("concurso") or 0)
    if concurso < 1:
        raise ValueError("Concurso inválido.")
    geracao = corpo.get("geracao") or {}
    if geracao.get("status") != "success":
        raise ValueError("Só entra no histórico uma geração concluída.")
    pasta = _pasta(modality_key, concurso)
    os.makedirs(pasta, exist_ok=True)
    agora = datetime.now()
    ident = agora.strftime("%Y%m%d-%H%M%S-%f")
    destino = os.path.join(pasta, ident + ".json")
    doc = {
        "id": ident,
        "gravado_em": agora.isoformat(timespec="seconds"),
        "concurso": concurso,
        "pedido": corpo.get("pedido") or {},
        "contexto": corpo.get("contexto") or {},
        "geracao": geracao,
    }
    fd, temporario = tempfile.mkstemp(prefix=ident + ".", suffix=".tmp", dir=pasta)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as arquivo:
            json.dump(doc, arquivo, ensure_ascii=False, indent=2)
        os.replace(temporario, destino)
    finally:
        if os.path.exists(temporario):
            os.remove(temporario)
    return {"id": ident, "gravado_em": doc["gravado_em"], "concurso": concurso}


def listar(modality_key: str, concurso: int) -> list:
    pasta = _pasta(modality_key, concurso)
    if not os.path.isdir(pasta):
        return []
    itens = []
    for nome in os.listdir(pasta):
        if not nome.endswith(".json"):
            continue
        ident = nome[:-5]
        caminho = os.path.join(pasta, nome)
        gravado = ""
        try:
            with open(caminho, encoding="utf-8") as arquivo:
                doc = json.load(arquivo)
            gravado = str(doc.get("gravado_em") or "")
            ident = str(doc.get("id") or ident)
        except (OSError, json.JSONDecodeError):
            continue
        itens.append({"id": ident, "gravado_em": gravado, "concurso": int(concurso)})
    itens.sort(key=lambda item: item["id"], reverse=True)
    return itens


def ler(modality_key: str, concurso: int, geracao_id: str | None = None) -> dict | None:
    ident = _id_seguro(geracao_id) if geracao_id else ""
    if geracao_id and not ident:
        return None
    if not ident:
        itens = listar(modality_key, concurso)
        if not itens:
            return None
        ident = itens[0]["id"]
    caminho = os.path.join(_pasta(modality_key, concurso), ident + ".json")
    if not os.path.isfile(caminho):
        return None
    with open(caminho, encoding="utf-8") as arquivo:
        doc = json.load(arquivo)
    if int(doc.get("concurso") or 0) != int(concurso):
        return None
    return doc
