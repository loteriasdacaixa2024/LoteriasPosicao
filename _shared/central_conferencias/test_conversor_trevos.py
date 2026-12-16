# -*- coding: utf-8 -*-
"""+Milionária: TXT com T:xx-yy vira apostas.json com trevos."""
import os
import sys
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_SHARED = os.path.abspath(os.path.join(_HERE, ".."))
_ROOT = os.path.abspath(os.path.join(_SHARED, ".."))
for _p in (_ROOT, _SHARED):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from central_conferencias.conversor_service import ConversorApostasService  # noqa: E402


class ConversorTrevosTest(unittest.TestCase):
    def setUp(self):
        self.svc = ConversorApostasService("maismilionaria")

    def test_texto_para_json_com_trevos(self):
        texto = "05 17 21 33 34 41 T:03-06\n04 05 17 21 33 41 T:01-04"
        dados = self.svc.texto_para_json(texto, 416)
        self.assertEqual(dados["concurso"], 416)
        self.assertEqual(len(dados["apostas"]), 2)
        self.assertEqual(dados["apostas"][0]["numeros"], [5, 17, 21, 33, 34, 41])
        self.assertEqual(dados["apostas"][0]["trevos"], [3, 6])
        self.assertEqual(dados["apostas"][1]["trevos"], [1, 4])
        validacao = self.svc.validar_apostas(dados)
        self.assertTrue(validacao["valido"], validacao)

    def test_json_para_texto_preserva_trevos(self):
        dados = {
            "concurso": 396,
            "apostas": [
                {"numero": 1, "numeros": [15, 42, 30, 6, 28, 50], "trevos": [3, 6]},
            ],
        }
        texto = self.svc.json_para_texto(dados)
        self.assertIn("T:03-06", texto)
        de_volta = self.svc.texto_para_json(texto, 396)
        self.assertEqual(de_volta["apostas"][0]["trevos"], [3, 6])

    def test_formatar_json_download_inclui_trevos(self):
        dados = {
            "concurso": 416,
            "apostas": [
                {"numero": 1, "numeros": [5, 17, 21, 33, 34, 41], "trevos": [2, 5]},
            ],
        }
        blob = self.svc.formatar_json_download(dados)
        self.assertIn('"trevos": [2, 5]', blob)
        self.assertIn('"concurso": 416', blob)

    def test_sem_trevos_invalido(self):
        dados = self.svc.texto_para_json("05 17 21 33 34 41", 416)
        validacao = self.svc.validar_apostas(dados)
        self.assertFalse(validacao["valido"])
        self.assertTrue(any("trevos" in e.lower() for e in validacao["erros"]))

    def test_normalizar_json_preserva_trevos(self):
        bruto = {
            "concurso": 396,
            "apostas": [{"numero": 1, "numeros": [1, 2, 3, 4, 5, 6], "trevos": [6, 3]}],
        }
        normal = self.svc.normalizar_json(bruto)
        self.assertEqual(normal["apostas"][0]["trevos"], [3, 6])


if __name__ == "__main__":
    unittest.main()
