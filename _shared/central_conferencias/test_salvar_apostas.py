# -*- coding: utf-8 -*-
"""Grava, lê, inclui e atualiza apostas de um concurso sem apagar as demais."""
import os
import shutil
import sys
import tempfile
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_SHARED = os.path.abspath(os.path.join(_HERE, ".."))
_ROOT = os.path.abspath(os.path.join(_SHARED, ".."))
_APP = os.path.join(_ROOT, "AnalisePorPosicao--DiaDeSorte-Only")
for _p in (_ROOT, _SHARED, _APP):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from central_conferencias.config import get_conf  # noqa: E402
from central_conferencias.folder_service import (  # noqa: E402
    ler_apostas_da_pasta,
    salvar_apostas_na_pasta,
)


class SalvarApostasTest(unittest.TestCase):
    def setUp(self):
        self.cfg = get_conf("diasorte")
        self.base = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def test_crud_na_pasta(self):
        linha = "01 15 17 19 20 27 31 Out"
        outra = "02 04 06 08 10 12 14 Jan"
        vazio = ler_apostas_da_pasta(self.cfg, 1358, base_dir=self.base)
        self.assertTrue(vazio["sucesso"])
        self.assertFalse(vazio["existe"])

        criado = salvar_apostas_na_pasta(self.cfg, 1358, linha, base_dir=self.base)
        self.assertTrue(criado["sucesso"], criado)
        self.assertEqual(criado["total_apostas"], 1)

        lido = ler_apostas_da_pasta(self.cfg, 1358, base_dir=self.base)
        self.assertTrue(lido["existe"])
        self.assertIn("01 15 17 19 20 27 31 Out", lido["texto"])

        bloqueado = salvar_apostas_na_pasta(self.cfg, 1358, outra, base_dir=self.base)
        self.assertTrue(bloqueado["ja_existe"])
        self.assertEqual(ler_apostas_da_pasta(self.cfg, 1358, base_dir=self.base)["total_apostas"], 1)

        incluido = salvar_apostas_na_pasta(
            self.cfg, 1358, outra, incluir=True, base_dir=self.base,
        )
        self.assertTrue(incluido["sucesso"], incluido)
        self.assertEqual(incluido["total_apostas"], 2)
        self.assertIn(linha, incluido["texto"])
        self.assertIn("02 04 06 08 10 12 14 Jan", incluido["texto"])

        trocada = "03 05 07 09 11 13 15 Fev"
        atualizado = salvar_apostas_na_pasta(
            self.cfg, 1358, trocada, substituir=True, base_dir=self.base,
        )
        self.assertTrue(atualizado["sucesso"], atualizado)
        self.assertEqual(atualizado["total_apostas"], 1)
        self.assertNotIn("01 15", atualizado["texto"])
        self.assertIn(trocada, atualizado["texto"])


if __name__ == "__main__":
    unittest.main()
