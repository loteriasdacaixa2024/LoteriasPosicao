# -*- coding: utf-8 -*-
"""Histórico imutável das gerações por padrão. Um arquivo novo por geração."""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime

PASTA = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "geracao_padrao"))
PASTA_CONFERENCIA = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "conferencia_apostas", "dia-de-sorte")
)
_MESES = {
    "jan": (1, "Jan"), "fev": (2, "Fev"), "mar": (3, "Mar"), "abr": (4, "Abr"),
    "mai": (5, "Mai"), "jun": (6, "Jun"), "jul": (7, "Jul"), "ago": (8, "Ago"),
    "set": (9, "Set"), "out": (10, "Out"), "nov": (11, "Nov"), "dez": (12, "Dez"),
}


def _id_seguro(valor) -> str:
    texto = str(valor or "").strip()
    if not texto or any(parte in texto for parte in ("/", "\\", "..")):
        return ""
    if not texto.replace("-", "").replace("_", "").isalnum():
        return ""
    return texto


def _pasta(concurso: int) -> str:
    return os.path.join(PASTA, str(int(concurso)))


def gravar(corpo: dict) -> dict:
    concurso = int(corpo.get("concurso") or 0)
    if concurso < 1:
        raise ValueError("Concurso inválido.")
    geracao = corpo.get("geracao") or {}
    if geracao.get("status") != "success":
        raise ValueError("Só entra no histórico uma geração concluída.")
    pasta = _pasta(concurso)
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


def listar(concurso: int) -> list:
    pasta = _pasta(concurso)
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


def ler(concurso: int, geracao_id: str | None = None) -> dict | None:
    ident = _id_seguro(geracao_id) if geracao_id else ""
    if geracao_id and not ident:
        return None
    if not ident:
        itens = listar(concurso)
        if not itens:
            return None
        ident = itens[0]["id"]
    caminho = os.path.join(_pasta(concurso), ident + ".json")
    if not os.path.isfile(caminho):
        return None
    with open(caminho, encoding="utf-8") as arquivo:
        doc = json.load(arquivo)
    if int(doc.get("concurso") or 0) != int(concurso):
        return None
    return doc


def caminho_apostas(concurso: int) -> str:
    return os.path.join(PASTA_CONFERENCIA, str(int(concurso)), "apostas.json")


def ler_apostas_arquivo(concurso: int) -> list | None:
    caminho = caminho_apostas(concurso)
    if not os.path.isfile(caminho):
        return None
    with open(caminho, encoding="utf-8") as arquivo:
        doc = json.load(arquivo)
    apostas = doc.get("apostas") if isinstance(doc, dict) else None
    if not isinstance(apostas, list) or not apostas:
        return None
    return apostas


def _mes_de(texto: str) -> tuple:
    chave = str(texto or "").strip().lower()[:3]
    return _MESES.get(chave, (0, str(texto or "—")))


def _padrao_inicial(nums: list) -> str:
    return " ".join(str(int(n) // 10) for n in nums)


def montar_registro_apostas(concurso: int, apostas: list, sorteio: dict | None = None) -> dict | None:
    """Monta o retrato da aba a partir de conferencia_apostas/<concurso>/apostas.json."""
    sorteio = sorteio or {}
    oficiais = {int(n) for n in (sorteio.get("dezenas") or [])}
    meses = [
        {"num": num, "mes": nome, "mes_nome": nome}
        for _chave, (num, nome) in _MESES.items()
    ]
    grupos = {"A": [], "B": []}
    for item in apostas:
        nums = [int(n) for n in (item.get("numeros") or item.get("dezenas") or [])]
        if len(nums) != 7:
            continue
        mes_num, mes = _mes_de(item.get("mes") or "")
        pares = [n for n in nums if n % 2 == 0]
        impares = [n for n in nums if n % 2]
        linha = {
            "ordem": int(item.get("numero") or item.get("ordem") or 0),
            "n": 0,
            "padrao_inicial": _padrao_inicial(sorted(nums)),
            "padrao_final": " ".join(str(int(n) % 10) for n in nums),
            "dezenas": nums,
            "dezenas_txt": " ".join(f"{int(n):02d}" for n in nums),
            "mes_num": mes_num,
            "mes": mes,
            "mes_nome": mes,
            "qtd_pares": str(len(pares)),
            "qtd_impares": str(len(impares)),
            "sequencia": "—",
            "finais": "—",
            "diagonais": "—",
            "gaps": " ".join(str(sorted(nums)[i] - sorted(nums)[i - 1]) for i in range(1, len(nums))),
            "soma": str(sum(nums)),
        }
        destino = "A" if oficiais and (set(nums) & oficiais) else "B"
        if not oficiais:
            destino = "A"
        grupos[destino].append(linha)
    for chave in ("A", "B"):
        for i, linha in enumerate(grupos[chave], start=1):
            if not linha["ordem"]:
                linha["ordem"] = i
    if not grupos["A"] and not grupos["B"]:
        return None
    nucleo = set(grupos["A"][0]["dezenas"]) if grupos["A"] else set()
    for linha in grupos["A"][1:]:
        nucleo &= set(linha["dezenas"])
    nucleo = sorted(n for n in nucleo if not oficiais or n in oficiais)
    dezenas = [int(n) for n in (sorteio.get("dezenas") or [])]
    return {
        "id": "conferencia",
        "gravado_em": "",
        "concurso": int(concurso),
        "origem": "conferencia_apostas",
        "aviso": f"{len(grupos['A']) + len(grupos['B'])} apostas lidas da pasta do concurso {int(concurso)}.",
        "pedido": {"linhas": [], "repetidas": nucleo},
        "contexto": {
            "concurso": int(concurso),
            "data": sorteio.get("data") or "",
            "mes": sorteio.get("mes") or "",
            "mes_num": sorteio.get("mes_num"),
            "dezenas": dezenas,
            "padrao_atual": _padrao_inicial(sorted(dezenas)) if dezenas else "",
            "linhas": [],
            "leitura": {"candidatas": nucleo, "repetidos": [], "pode": [], "pares": []},
            "padroes": [],
            "ranking": [],
            "meses": meses,
        },
        "geracao": {
            "status": "success",
            "concurso": int(concurso),
            "repetidas": nucleo,
            "grupo_a": grupos["A"],
            "grupo_b": grupos["B"],
            "meses": meses,
        },
    }
