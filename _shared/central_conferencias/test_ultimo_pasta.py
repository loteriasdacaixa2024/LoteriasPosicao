# -*- coding: utf-8 -*-
"""escopo=ultimo usa a maior pasta, não o último apurado no banco."""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

_HERE = os.path.dirname(os.path.abspath(__file__))
_SHARED = os.path.abspath(os.path.join(_HERE, ".."))
_ROOT = os.path.abspath(os.path.join(_SHARED, ".."))
_APP = os.path.join(_ROOT, "AnalisePorPosicao-MaisMilionaria-Only")
for _p in (_ROOT, _SHARED, _APP):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from central_conferencias.config import get_conf  # noqa: E402
from central_conferencias.folder_service import ConferenciaApostasFolderService  # noqa: E402


class UltimoPastaTest(unittest.TestCase):
    def setUp(self):
        self.cfg = get_conf("maismilionaria")
        self.base = tempfile.mkdtemp()
        for n in (396, 416):
            pasta = os.path.join(self.base, str(n))
            os.makedirs(pasta)
            with open(os.path.join(pasta, "apostas.json"), "w", encoding="utf-8") as f:
                f.write('{"concurso": %d, "apostas": []}' % n)

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def test_ultimo_pasta_ignora_apurado_menor(self):
        svc = ConferenciaApostasFolderService.__new__(ConferenciaApostasFolderService)
        svc.cfg = self.cfg
        svc.Sorteo = mock.Mock()
        query = mock.Mock()
        query.filter.return_value.all.return_value = []
        svc.Sorteo.query = query

        with mock.patch.object(svc, "pasta_base", return_value=self.base):
            with mock.patch.object(svc, "ultimo_concurso_apurado", return_value=396):
                numeros = svc._numeros_pastas()
                self.assertEqual(sorted(numeros, reverse=True), [416, 396])
                self.assertEqual(svc.ultimo_concurso_pasta(numeros), 416)
                self.assertEqual(svc.ultimo_concurso_apurado(numeros), 396)
                lista = svc.listar_concursos_disponiveis(escopo="ultimo")
                self.assertEqual(len(lista), 1)
                self.assertEqual(lista[0]["numero_concurso"], 416)


if __name__ == "__main__":
    unittest.main()
