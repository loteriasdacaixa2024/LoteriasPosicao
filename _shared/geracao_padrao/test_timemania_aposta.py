# -*- coding: utf-8 -*-
"""Timemania: aposta final tem 10 dezenas mesmo com sorteio de 7."""
import os
import sys
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_SHARED = os.path.abspath(os.path.join(_HERE, ".."))
_ROOT = os.path.abspath(os.path.join(_SHARED, ".."))
_APP = os.path.join(_ROOT, "AnalisePorPosicao-Timemania-Only")
for _p in (_ROOT, _SHARED, _APP):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from geracao_padrao import service as gp  # noqa: E402


class TimemaniaApostaTest(unittest.TestCase):
    def test_completar_7_para_10(self):
        gp.PERFIL = gp.Perfil(
            key="timemania", jogo=7, dmin=1, dmax=80, mes=False, time=True, aposta=10,
        )
        out = gp._completar_aposta([2, 5, 6, 36, 41, 57, 58], 10, "teste")
        self.assertEqual(len(out), 10)
        self.assertEqual(len(set(out)), 10)
        self.assertTrue(set([2, 5, 6, 36, 41, 57, 58]).issubset(set(out)))

    def test_usar_define_aposta_10(self):
        gp.GeracaoPadraoService.usar("timemania")
        self.assertEqual(gp.PERFIL.jogo, 7)
        self.assertEqual(gp.PERFIL.tamanho_aposta, 10)
        self.assertTrue(gp.PERFIL.time)


if __name__ == "__main__":
    unittest.main()
