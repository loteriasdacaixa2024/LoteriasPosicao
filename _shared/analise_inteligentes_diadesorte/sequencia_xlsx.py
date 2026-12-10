# -*- coding: utf-8 -*-
"""Excel da tabela Sequência sorteada em cada concurso."""
from __future__ import annotations

import io
import re
from typing import Any, Iterable, List, Optional, Sequence, Tuple

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from analise_inteligentes_diadesorte.soma_media import STATUS_FILL

# (título, chave, tipo, largura mínima, largura máxima)
COLUNAS: Tuple[Tuple[str, str, str, int, int], ...] = (
    ("Concurso", "concurso", "num", 11, 14),
    ("Data", "data", "texto", 12, 14),
    ("Nº", "n_padrao", "num", 8, 10),
    ("Padrão", "padrao", "texto", 16, 22),
    ("Jogos", "jogos", "num", 10, 14),
    ("Nº válido", "aposta_n", "num", 12, 14),
    ("Restantes", "restantes", "num", 12, 14),
    ("Sequência", "sequencia_n", "num", 12, 14),
    ("Dezenas", "dezenas", "texto", 22, 28),
    ("Diagonais", "diagonais", "texto", 18, 42),
    ("Soma", "soma", "num", 8, 10),
    ("Status", "status", "texto", 20, 24),
    ("Dígitos", "digitos", "texto", 16, 22),
    ("Qtd", "qtd", "num", 8, 10),
    ("Par/Ímpar", "par_imp", "texto", 12, 14),
)

_LIMITE_LINHAS = 20000
_NOME_RE = re.compile(r"[^A-Za-z0-9._-]+")

_BORDA = Border(
    left=Side(style="thin", color="E4D7C3"),
    right=Side(style="thin", color="E4D7C3"),
    top=Side(style="thin", color="E4D7C3"),
    bottom=Side(style="thin", color="E4D7C3"),
)
_FONTE = Font(name="Calibri", size=11, color="1A1A1A")
_FONTE_CAB = Font(name="Calibri", size=11, bold=True, color="1A0A00")
_FILL_CAB = PatternFill("solid", fgColor="FFF8E1")
_FILL_STATUS = {
    "dentro": PatternFill("solid", fgColor=STATUS_FILL["dentro"]),
    "proxima": PatternFill("solid", fgColor=STATUS_FILL["proxima"]),
}
_ALINHA_CAB = Alignment(horizontal="center", vertical="center", wrap_text=False)
_ALINHA_NUM = Alignment(horizontal="right", vertical="center")
_ALINHA_TEXTO = Alignment(horizontal="left", vertical="center")
_FMT_MILHAR = "#,##0"


def _inteiro(valor: Any) -> Optional[int]:
    if isinstance(valor, bool) or valor is None:
        return None
    if isinstance(valor, int):
        return valor
    if isinstance(valor, float):
        return int(valor) if valor.is_integer() else None
    texto = str(valor).strip()
    if not texto:
        return None
    sinal = texto[0] in "+-"
    corpo = texto[1:] if sinal else texto
    if corpo.isdigit():
        return int(texto)
    return None


def _texto(valor: Any, limite: int = 180) -> str:
    if valor is None:
        return ""
    return " ".join(str(valor).split())[:limite]


def _largura_visivel(valor: Any, numerico: bool) -> int:
    if valor is None or valor == "":
        return 0
    if numerico and isinstance(valor, int):
        return len(f"{valor:,}".replace(",", "."))
    return len(str(valor))


def nome_arquivo(linhas: Sequence[dict], completo: bool) -> str:
    concursos = [n for n in (_inteiro(r.get("concurso")) for r in linhas) if n is not None]
    if completo and concursos:
        base = f"sequencia-sorteada_{min(concursos)}-a-{max(concursos)}"
    else:
        base = "sequencia-sorteada"
    base = _NOME_RE.sub("-", base).strip("-") or "sequencia-sorteada"
    return f"{base}.xlsx"


def _linhas_limpas(brutas: Iterable[dict]) -> List[dict]:
    saida: List[dict] = []
    for item in brutas:
        if not isinstance(item, dict):
            continue
        linha = {}
        for _titulo, chave, tipo, _mn, _mx in COLUNAS:
            if tipo == "num":
                linha[chave] = _inteiro(item.get(chave))
            else:
                linha[chave] = _texto(item.get(chave))
        linha["status_media"] = _texto(item.get("status_media"), 20)
        if linha.get("concurso") is None and not any(linha.get(c[1]) not in (None, "") for c in COLUNAS):
            continue
        saida.append(linha)
        if len(saida) > _LIMITE_LINHAS:
            raise ValueError(f"A tabela passou de {_LIMITE_LINHAS} linhas.")
    return saida


def _ajustar_larguras(ws: Worksheet, linhas: Sequence[dict]) -> None:
    for indice, (titulo, chave, tipo, minimo, maximo) in enumerate(COLUNAS, start=1):
        maior = len(titulo)
        for linha in linhas:
            maior = max(maior, _largura_visivel(linha.get(chave), tipo == "num"))
        ws.column_dimensions[get_column_letter(indice)].width = min(maximo, max(minimo, maior + 2))


def build_xlsx_sequencia(linhas: Sequence[dict], *, completo: bool = False) -> Tuple[bytes, str]:
    """Devolve o arquivo e o nome. A ordem das linhas é a recebida."""
    prontas = _linhas_limpas(linhas or [])
    if not prontas:
        raise ValueError("Nenhuma linha para exportar.")

    wb = Workbook()
    ws = wb.active
    ws.title = "Sequência sorteada"

    for col, (titulo, _chave, _tipo, _mn, _mx) in enumerate(COLUNAS, start=1):
        cel = ws.cell(1, col, titulo)
        cel.font = _FONTE_CAB
        cel.fill = _FILL_CAB
        cel.alignment = _ALINHA_CAB
        cel.border = _BORDA

    for r, linha in enumerate(prontas, start=2):
        status = linha.get("status_media") or ""
        for col, (_titulo, chave, tipo, _mn, _mx) in enumerate(COLUNAS, start=1):
            valor = linha.get(chave)
            cel = ws.cell(r, col, None if valor in (None, "") else valor)
            cel.font = _FONTE
            cel.border = _BORDA
            cel.alignment = _ALINHA_NUM if tipo == "num" else _ALINHA_TEXTO
            if tipo == "num" and isinstance(valor, int):
                cel.number_format = _FMT_MILHAR
            if chave == "status" and status in _FILL_STATUS:
                cel.fill = _FILL_STATUS[status]

    _ajustar_larguras(ws, prontas)
    ultima = get_column_letter(len(COLUNAS))
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{ultima}{len(prontas) + 1}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "1:1"
    ws.page_setup.horizontalCentered = True
    ws.sheet_view.showGridLines = False
    ws.row_dimensions[1].height = 22

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue(), nome_arquivo(prontas, completo)
