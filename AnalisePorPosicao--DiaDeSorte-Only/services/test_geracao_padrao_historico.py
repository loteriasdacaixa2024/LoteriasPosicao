# -*- coding: utf-8 -*-
import json
import os
import sys
import tempfile
import unittest

_AQUI = os.path.dirname(os.path.abspath(__file__))
_APP = os.path.dirname(_AQUI)
if _APP not in sys.path:
    sys.path.insert(0, _APP)

import services.geracao_padrao_historico as historico


class HistoricoGeracaoTeste(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.antes = historico.PASTA
        historico.PASTA = self.tmp.name

    def tearDown(self):
        historico.PASTA = self.antes
        self.tmp.cleanup()

    def _corpo(self, dezena):
        return {
            "concurso": 1363,
            "pedido": {"linhas": [{"n": 4, "qtd": 2}], "repetidas": [dezena]},
            "contexto": {"concurso": 1363, "dezenas": [dezena]},
            "geracao": {"status": "success", "concurso": 1363, "grupo_a": [{"dezenas": [dezena]}], "grupo_b": []},
        }

    def test_duas_geracoes_do_mesmo_concurso_ficam_guardadas(self):
        primeira = historico.gravar(self._corpo(3))
        segunda = historico.gravar(self._corpo(11))
        self.assertNotEqual(primeira["id"], segunda["id"])
        itens = historico.listar(1363)
        self.assertEqual([item["id"] for item in itens], [segunda["id"], primeira["id"]])
        atual = historico.ler(1363)
        self.assertEqual(atual["id"], segunda["id"])
        antiga = historico.ler(1363, primeira["id"])
        self.assertEqual(antiga["pedido"]["repetidas"], [3])
        self.assertTrue(os.path.isfile(os.path.join(self.tmp.name, "1363", primeira["id"] + ".json")))
        self.assertTrue(os.path.isfile(os.path.join(self.tmp.name, "1363", segunda["id"] + ".json")))

    def test_rejeita_geracao_incompleta_e_id_estranho(self):
        with self.assertRaises(ValueError):
            historico.gravar({"concurso": 10, "geracao": {"status": "incompativel"}})
        self.assertIsNone(historico.ler(10, "../segredo"))
        self.assertEqual(historico.listar(10), [])

    def test_pasta_do_concurso_1362_vira_registro(self):
        apostas = historico.ler_apostas_arquivo(1362)
        self.assertIsNotNone(apostas)
        self.assertEqual(len(apostas), 20)
        registro = historico.montar_registro_apostas(1362, apostas, {
            "dezenas": [4, 7, 11, 12, 23, 24, 29],
            "data": "02/12/2026",
            "mes": "Fev",
        })
        self.assertEqual(registro["origem"], "conferencia_apostas")
        self.assertEqual(len(registro["geracao"]["grupo_a"]), 20)
        self.assertEqual(registro["geracao"]["grupo_b"], [])
        self.assertEqual(registro["pedido"]["repetidas"], [29])
        self.assertEqual(registro["contexto"]["dezenas"], [4, 7, 11, 12, 23, 24, 29])

    def test_arquivo_e_json_valido(self):
        salvo = historico.gravar(self._corpo(7))
        caminho = os.path.join(self.tmp.name, "1363", salvo["id"] + ".json")
        with open(caminho, encoding="utf-8") as arquivo:
            doc = json.load(arquivo)
        self.assertEqual(doc["geracao"]["grupo_a"][0]["dezenas"], [7])


if __name__ == "__main__":
    unittest.main()
