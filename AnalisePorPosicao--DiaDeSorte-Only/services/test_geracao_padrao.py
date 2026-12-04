# -*- coding: utf-8 -*-
import os
import sys
import unittest
from collections import Counter

_AQUI = os.path.dirname(os.path.abspath(__file__))
_APP = os.path.dirname(_AQUI)
_SHARED = os.path.abspath(os.path.join(_APP, "..", "_shared"))
for caminho in (_APP, _SHARED):
    if caminho not in sys.path:
        sys.path.insert(0, caminho)

from services.geracao_padrao_service import (  # noqa: E402
    _BARATOS,
    gerar_com_base,
    leitura_repetidas,
    montar_concentrado,
    need_do_padrao,
    padroes_liberados,
    pool_por_linha,
)


class GeracaoPadraoTeste(unittest.TestCase):
    def test_candidatas_e_linhas_do_exemplo(self):
        ultimo = [4, 7, 11, 12, 23, 24, 29]
        penultimo = [4, 11, 23, 1, 2, 3, 5]
        leitura = leitura_repetidas(ultimo, penultimo)
        self.assertEqual(leitura["repetidos"], [4, 11, 23])
        self.assertEqual(leitura["candidatas"], [7, 29])
        pools = pool_por_linha(ultimo)
        self.assertEqual(pools[0], [1, 2, 3, 5, 6, 8, 9])
        self.assertEqual(pools[1], [10, 13, 14, 15, 16, 17, 18, 19])
        self.assertEqual(pools[2], [20, 21, 22, 25, 26, 27, 28])
        self.assertEqual(pools[3], [30, 31])

    def test_grupos_respeitam_padrao_e_repetidas(self):
        from analise_gaps_ciclo.geometria import layout_de

        ultimo = [4, 7, 11, 12, 23, 24, 29]
        penultimo = [4, 11, 23, 1, 2, 3, 5]
        leitura = leitura_repetidas(ultimo, penultimo)
        proibido = {
            "pares": "3 | 04 12 24",
            "impares": "4 | 07 11 23 29",
            "repetido": "04 11 23",
            "sequencia": "11 12 · 23 24",
            "finais": "04,24",
            "padrao_final": "4 7 9 1 2 3 4",
            "gaps": "03 04 01 11 01 05",
            "soma": "110",
            "digitos": "0 1 2 3 4 7 9 | 7",
            "diagonais": "↘ | 12-23",
            "geometria": "igual-ao-ultimo",
            "regua": "P1 04 +3",
            "padrao_inicial": "0 0 1 1 2 2 2",
        }
        freq = {campo: Counter() for campo in list(_BARATOS) + ["diagonais", "geometria", "regua"]}
        base = {
            "ultimo": ultimo,
            "mes_num": 2,
            "concurso": 1362,
            "pools": pool_por_linha(ultimo),
            "leitura": leitura,
            "proibido": proibido,
            "freq": freq,
            "freq_mes": Counter({1: 20, 3: 18, 4: 10, 2: 30}),
            "refs": [4, 8, 12, 16, 20, 24, 28],
            "layout": layout_de("diadesorte"),
            "padroes": [
                {"n": 4, "padrao": "0 0 1 1 2 2 3"},
                {"n": 8, "padrao": "0 0 0 1 1 1 2"},
            ],
            "forma": {"exige_seq": True, "exige_fin": True, "qtd_seq": 1, "tam_seq": 2},
        }
        self.assertEqual(need_do_padrao("0 0 1 1 2 2 3"), {0: 2, 1: 2, 2: 2, 3: 1})
        saida = gerar_com_base(base, {
            "linhas": [{"n": 4, "qtd": 2}, {"n": 8, "qtd": 1}],
            "repetidas": [7, 29],
        })
        self.assertEqual(saida["status"], "success")
        self.assertEqual(len(saida["grupo_a"]), 3)
        self.assertEqual(len(saida["grupo_b"]), 3)
        saidos = set(ultimo)
        for aposta in saida["grupo_a"]:
            dezenas = aposta["dezenas"]
            self.assertIn(7, dezenas)
            self.assertIn(29, dezenas)
            self.assertTrue(set(dezenas) - {7, 29} <= (set(range(1, 32)) - saidos))
            self.assertEqual(aposta["padrao_inicial"], aposta["padrao"])
            self.assertNotEqual(aposta["mes"], "Fev")
            self.assertNotIn(aposta["mes_num"], (2,))
            self.assertNotEqual(aposta["pares"], proibido["pares"])
            self.assertNotEqual(aposta["sequencia"], "—")
            self.assertNotEqual(aposta["finais"], "—")
            self.assertTrue(str(aposta["qtd_pares"]).isdigit())
            self.assertNotIn("geometria", aposta)
            self.assertNotIn("regua", aposta)
            self.assertNotEqual(aposta["soma"], proibido["soma"])
        for aposta in saida["grupo_b"]:
            dezenas = set(aposta["dezenas"])
            self.assertFalse(dezenas & saidos)
            self.assertEqual(aposta["padrao_inicial"], aposta["padrao"])
            self.assertNotEqual(aposta["mes"], "Fev")
        conjuntos = [set(aposta["dezenas"]) for aposta in saida["grupo_a"]]
        maior = max(len(a & b) for i, a in enumerate(conjuntos) for b in conjuntos[i + 1 :])
        self.assertGreaterEqual(maior, 3)

    def test_lista_sem_padrao_atual_nem_nunca_saiu(self):
        padroes = [
            {"n": 1, "padrao": "0 0 1 1 2 2 2", "ocorrencias": 12},
            {"n": 4, "padrao": "0 0 1 1 2 2 3", "ocorrencias": 8},
            {"n": 9, "padrao": "0 0 0 1 1 2 3", "ocorrencias": 0},
        ]
        livres = padroes_liberados(padroes, "0 0 1 1 2 2 2")
        self.assertEqual([p["n"] for p in livres], [4])

    def test_concentra_dezenas_entre_apostas(self):
        candidatos = [
            (100, (1, 2, 3, 4, 5, 6, 7), {}),
            (90, (8, 9, 10, 11, 12, 13, 14), {}),
            (50, (1, 2, 3, 4, 5, 6, 8), {}),
        ]
        saida = montar_concentrado(candidatos, 2, [])
        self.assertEqual([item[0] for item in saida], [
            (1, 2, 3, 4, 5, 6, 7),
            (1, 2, 3, 4, 5, 6, 8),
        ])

    def test_recusa_padrao_que_nao_comporta_sem_entregar_aposta(self):
        from analise_gaps_ciclo.geometria import layout_de

        ultimo = [4, 7, 11, 12, 23, 24, 29]
        penultimo = [4, 11, 23, 1, 2, 3, 5]
        base = {
            "ultimo": ultimo,
            "mes_num": 2,
            "concurso": 1362,
            "pools": pool_por_linha(ultimo),
            "leitura": leitura_repetidas(ultimo, penultimo),
            "proibido": {"padrao_inicial": "0 0 1 1 2 2 2", "pares": "3 | 04 12 24", "impares": "4 | 07 11 23 29",
                         "repetido": "04 11 23", "sequencia": "—", "finais": "—", "padrao_final": "—",
                         "gaps": "—", "soma": "110", "digitos": "—", "diagonais": "—"},
            "freq": {campo: Counter() for campo in list(_BARATOS) + ["diagonais", "geometria", "regua"]},
            "freq_mes": Counter({1: 20, 3: 18}),
            "refs": [4, 8, 12, 16, 20, 24, 28],
            "layout": layout_de("diadesorte"),
            "padroes": [{"n": 4, "padrao": "1 1 1 1 1 1 3", "ocorrencias": 4}],
            "historico": {},
        }
        saida = gerar_com_base(base, {"linhas": [{"n": 4, "qtd": 2}], "repetidas": [7, 29]})
        self.assertEqual(saida["status"], "incompativel")
        self.assertEqual(saida["grupo_a"], [])
        self.assertEqual(saida["grupo_b"], [])
        self.assertTrue(any("não comporta" in a for a in saida["avisos"]))
        self.assertTrue(all(m["num"] != 2 for m in saida["meses"]))


if __name__ == "__main__":
    unittest.main()
