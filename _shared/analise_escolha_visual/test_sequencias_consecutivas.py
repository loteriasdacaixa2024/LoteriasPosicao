# -*- coding: utf-8 -*-
"""Testes do motor de sequências consecutivas."""
from __future__ import annotations

import unittest

from analise_escolha_visual.sequencias_consecutivas import (
    CHAVE_POR_TAMANHO,
    TAMANHOS,
    _completar,
    _todas_sequencias_possiveis,
    grupos_consecutivos,
)


class TestGruposConsecutivos(unittest.TestCase):
    def test_exemplo_trinca_e_dupla(self):
        grupos = grupos_consecutivos([1, 2, 3, 10, 11, 20, 29])
        self.assertEqual(grupos, [[1, 2, 3], [10, 11]])

    def test_quadra_e_dupla(self):
        grupos = grupos_consecutivos([1, 2, 3, 4, 10, 11, 29])
        self.assertEqual(grupos, [[1, 2, 3, 4], [10, 11]])

    def test_sem_sequencia(self):
        self.assertEqual(grupos_consecutivos([1, 5, 9, 12, 18, 22, 30]), [])

    def test_setima(self):
        self.assertEqual(grupos_consecutivos([5, 6, 7, 8, 9, 10, 11]), [[5, 6, 7, 8, 9, 10, 11]])

    def test_desordenado(self):
        grupos = grupos_consecutivos([11, 1, 10, 3, 2, 29, 20])
        self.assertEqual(grupos, [[1, 2, 3], [10, 11]])


class TestAuxiliares(unittest.TestCase):
    def test_tamanhos_completos(self):
        self.assertEqual(sorted(TAMANHOS), [2, 3, 4, 5, 6, 7])
        self.assertEqual(CHAVE_POR_TAMANHO[4], "quadra")

    def test_todas_duplas_dds(self):
        duplas = _todas_sequencias_possiveis(2, 1, 31)
        self.assertEqual(len(duplas), 30)
        self.assertEqual(duplas[0], (1, 2))
        self.assertEqual(duplas[-1], (30, 31))

    def test_completar(self):
        import random
        rng = random.Random(1)
        out = _completar({1, 2, 3}, 7, 1, 31, rng)
        self.assertIsNotNone(out)
        self.assertEqual(len(out), 7)
        self.assertTrue({1, 2, 3}.issubset(out))


if __name__ == "__main__":
    unittest.main()
