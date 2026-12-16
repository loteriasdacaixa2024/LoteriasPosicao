# -*- coding: utf-8 -*-
"""Timemania: TXT com Time:Nome vira apostas.json com time; 10 dezenas únicas."""
import os
import sys
import tempfile
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_SHARED = os.path.abspath(os.path.join(_HERE, ".."))
_ROOT = os.path.abspath(os.path.join(_SHARED, ".."))
_APP = os.path.join(_ROOT, "AnalisePorPosicao-Timemania-Only")
for _p in (_ROOT, _SHARED, _APP):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from central_conferencias.conversor_service import ConversorApostasService  # noqa: E402
from central_conferencias.config import get_conf  # noqa: E402
from central_conferencias.folder_service import salvar_apostas_na_pasta  # noqa: E402


class ConversorTimeTest(unittest.TestCase):
    def setUp(self):
        self.svc = ConversorApostasService("timemania")

    def test_texto_para_json_com_time(self):
        texto = (
            "01 02 03 04 05 06 07 08 09 10 Time:Flamengo\n"
            "11 12 13 14 15 16 17 18 19 20 Time:Palmeiras"
        )
        dados = self.svc.texto_para_json(texto, 2481)
        self.assertEqual(len(dados["apostas"]), 2)
        self.assertEqual(dados["apostas"][0]["time"], "Flamengo")
        self.assertEqual(dados["apostas"][1]["time"], "Palmeiras")
        self.assertEqual(len(dados["apostas"][0]["numeros"]), 10)
        self.assertTrue(self.svc.validar_apostas(dados)["valido"])

    def test_nome_no_final_sem_marcador(self):
        texto = "40 60 62 64 39 68 72 01 02 03 Flamengo"
        dados = self.svc.texto_para_json(texto, 2452)
        self.assertEqual(dados["apostas"][0]["time"], "Flamengo")
        self.assertEqual(dados["apostas"][0]["numeros"], [40, 60, 62, 64, 39, 68, 72, 1, 2, 3])

    def test_json_roundtrip_2452_style(self):
        bruto = {
            "concurso": 2452,
            "apostas": [
                {"numero": 1, "numeros": [40, 60, 62, 64, 39, 68, 72, 1, 2, 3], "time": "Flamengo"},
            ],
        }
        normal = self.svc.normalizar_json(bruto)
        self.assertEqual(normal["apostas"][0]["time"], "Flamengo")
        texto = self.svc.json_para_texto(normal)
        self.assertIn("Time:Flamengo", texto)
        blob = self.svc.formatar_json_download(normal)
        self.assertIn('"time": "Flamengo"', blob)

    def test_sem_time_invalido(self):
        dados = self.svc.texto_para_json("01 02 03 04 05 06 07 08 09 10", 2481)
        v = self.svc.validar_apostas(dados)
        self.assertFalse(v["valido"])
        self.assertTrue(any("Time" in e or "time" in e.lower() for e in v["erros"]))

    def test_salvar_pasta_com_time(self):
        cfg = get_conf("timemania")
        base = tempfile.mkdtemp()
        try:
            texto = "01 02 03 04 05 06 07 08 09 10 Time:Cruzeiro"
            salvo = salvar_apostas_na_pasta(cfg, 9999, texto, base_dir=base)
            self.assertTrue(salvo.get("sucesso"), salvo)
            caminho = os.path.join(base, "9999", "apostas.json")
            with open(caminho, encoding="utf-8") as f:
                gravado = f.read()
            self.assertIn('"time": "Cruzeiro"', gravado)
            self.assertIn('"numeros": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]', gravado)
        finally:
            import shutil
            shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
