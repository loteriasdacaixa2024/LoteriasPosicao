# -*- coding: utf-8 -*-
"""Nome de arquivo das nove modalidades, no mesmo padrão das pastas."""

SLUGS = {
    "lotofacil": "lotofacil",
    "diadesorte": "dia-de-sorte",
    "quina": "quina",
    "megasena": "megasena",
    "lotomania": "lotomania",
    "timemania": "timemania",
    "duplasena": "duplasena",
    "maismilionaria": "mais-milionaria",
    "supersete": "supersete",
    "super7": "supersete",
}


def slug_modalidade(chave: str) -> str:
    texto = str(chave or "").strip().lower()
    return SLUGS.get(texto, texto)
