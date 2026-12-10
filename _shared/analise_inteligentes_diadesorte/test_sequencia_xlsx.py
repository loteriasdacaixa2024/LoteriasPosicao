# -*- coding: utf-8 -*-
"""O Excel da Sequência sorteada guarda as 15 colunas da tabela, com largura e filtro."""
from __future__ import annotations

import io
import os
import sys
import unittest

_SHARED = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_APP = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "AnalisePorPosicao--DiaDeSorte-Only"))
for _p in (_APP, _SHARED):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from openpyxl import load_workbook  # noqa: E402

from analise_inteligentes_diadesorte.sequencia_xlsx import (  # noqa: E402
    COLUNAS,
    build_xlsx_sequencia,
)


class SequenciaXlsxTeste(unittest.TestCase):
    def test_planilha_com_colunas_ajustadas(self):
        blob, nome = build_xlsx_sequencia(
            [
                {
                    "concurso": 1367,
                    "data": "08/12/2026",
                    "n_padrao": 13,
                    "padrao": "0 0 1 1 1 1 2",
                    "jogos": 75600,
                    "aposta_n": 5927,
                    "restantes": 69673,
                    "sequencia_n": 26244,
                    "dezenas": "01 04 12 16 17 19 26",
                    "diagonais": "↘01-12 | ↗26-17",
                    "soma": 95,
                    "status": "Próxima da média",
                    "status_media": "proxima",
                    "digitos": "0 1 2 4 6 7 9",
                    "qtd": 7,
                    "par_imp": "4P/3I",
                },
                {
                    "concurso": 1,
                    "data": "01/01/2018",
                    "n_padrao": 1,
                    "padrao": "0 0 1 1 2 2 2",
                    "jogos": 1,
                    "aposta_n": None,
                    "restantes": None,
                    "sequencia_n": None,
                    "dezenas": "02 03",
                    "diagonais": "",
                    "soma": 5,
                    "status": "",
                    "digitos": "0 2 3",
                    "qtd": 3,
                    "par_imp": "2P/0I",
                },
            ],
            completo=True,
        )
        self.assertEqual(nome, "sequencia-sorteada_1-a-1367.xlsx")
        wb = load_workbook(io.BytesIO(blob))
        ws = wb.active
        self.assertEqual(ws.title, "Sequência sorteada")
        self.assertEqual(
            [c.value for c in ws[1]],
            [titulo for titulo, *_resto in COLUNAS],
        )
        self.assertEqual(ws.freeze_panes, "A2")
        self.assertEqual(ws.auto_filter.ref, "A1:O3")
        self.assertEqual(ws["A2"].value, 1367)
        self.assertEqual(ws["C2"].value, 13)
        self.assertEqual(ws["D2"].value, "0 0 1 1 1 1 2")
        self.assertEqual(ws["E2"].value, 75600)
        self.assertEqual(ws["E2"].number_format, "#,##0")
        self.assertEqual(ws["I2"].value, "01 04 12 16 17 19 26")
        self.assertEqual(ws["J2"].value, "↘01-12 | ↗26-17")
        self.assertEqual(ws["L2"].value, "Próxima da média")
        self.assertEqual(ws["L2"].fill.fgColor.rgb[-6:], "FFF8E1")
        self.assertGreaterEqual(ws.column_dimensions["I"].width, 22)
        self.assertGreaterEqual(ws.column_dimensions["D"].width, len("0 0 1 1 1 1 2") + 2)
        self.assertIsNone(ws["F3"].value)
        self.assertEqual(ws["A2"].alignment.horizontal, "right")
        self.assertEqual(ws["I2"].alignment.horizontal, "left")

    def test_filtro_muda_o_nome(self):
        _blob, nome = build_xlsx_sequencia(
            [{"concurso": 10, "data": "01/01/2020", "n_padrao": 2, "padrao": "0 1"}],
            completo=False,
        )
        self.assertEqual(nome, "sequencia-sorteada.xlsx")

    def test_vazio_recusa(self):
        with self.assertRaises(ValueError):
            build_xlsx_sequencia([])


if __name__ == "__main__":
    unittest.main()
