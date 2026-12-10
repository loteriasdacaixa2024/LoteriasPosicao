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
    seis_pela_sucessao,
    serie_numeros,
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
        todas = []
        for aposta in saida["grupo_a"]:
            dezenas = aposta["dezenas"]
            self.assertEqual(len(set(dezenas) & {7, 29}), 1)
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
            todas.append(set(dezenas))
        for aposta in saida["grupo_b"]:
            dezenas = set(aposta["dezenas"])
            self.assertFalse(dezenas & saidos)
            self.assertEqual(aposta["padrao_inicial"], aposta["padrao"])
            self.assertNotEqual(aposta["mes"], "Fev")
            todas.append(dezenas)
        self.assertEqual(len(todas), len({tuple(sorted(s)) for s in todas}))
        for i, a in enumerate(todas):
            for b in todas[i + 1 :]:
                self.assertGreaterEqual(len(a & b), 2)
                self.assertLessEqual(len(a & b), 4)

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
        saida = gerar_com_base(base, {"linhas": [{"n": 4, "qtd": 1}], "repetidas": [7, 29]})
        self.assertEqual(saida["status"], "success")
        self.assertEqual(saida["grupo_a"], [])
        self.assertEqual(len(saida["grupo_b"]), 1)
        self.assertTrue(any("não comporta" in a for a in saida["avisos"]))
        self.assertTrue(all(m["num"] != 2 for m in saida["meses"]))
        self.assertFalse(set(saida["grupo_b"][0]["dezenas"]) & set(ultimo))

    def test_uma_repetida_por_aposta_e_padrao_5_permanece(self):
        from analise_gaps_ciclo.geometria import layout_de

        ultimo = [2, 4, 5, 9, 13, 26, 30]
        penultimo = [3, 8, 19, 20, 21, 26, 29]
        base = {
            "ultimo": ultimo,
            "mes_num": 12,
            "concurso": 1364,
            "pools": pool_por_linha(ultimo),
            "leitura": leitura_repetidas(ultimo, penultimo),
            "proibido": {
                "padrao_inicial": "0 0 0 0 1 2 3",
                "pares": "4 | 02 04 26 30",
                "impares": "3 | 05 09 13",
                "repetido": "26",
                "sequencia": "04 05",
                "finais": "—",
                "padrao_final": "2 4 5 9 3 6 0",
                "gaps": "2 1 4 4 13 4",
                "soma": "89",
                "digitos": "0 1 2 3 4 5 6 9 | 8",
                "diagonais": "↘ | 02-13 · ↗ | 13-04",
                "diag_chaves": ["down:2-13", "up:4-13"],
            },
            "freq": {campo: Counter() for campo in list(_BARATOS) + ["diagonais", "geometria", "regua"]},
            "freq_mes": Counter({11: 20, 4: 18, 12: 30}),
            "refs": [4, 8, 12, 16, 20, 24, 28],
            "layout": layout_de("diadesorte"),
            "padroes": [
                {"n": 5, "padrao": "0 1 1 1 2 2 2", "ocorrencias": 69},
                {"n": 1, "padrao": "0 0 1 1 2 2 2", "ocorrencias": 110},
            ],
            "historico": {},
            "forma": {"exige_seq": True, "exige_fin": True, "qtd_seq": 1, "tam_seq": 2},
        }
        saida = gerar_com_base(base, {
            "linhas": [{"n": 5, "qtd": 1}, {"n": 1, "qtd": 1}],
            "repetidas": [5, 9, 13],
        })
        self.assertEqual(saida["status"], "success")
        self.assertEqual(len(saida["grupo_a"]), 2)
        self.assertEqual(len(saida["grupo_b"]), 2)
        self.assertEqual([ap["n"] for ap in saida["grupo_a"]], [5, 1])
        for aposta in saida["grupo_a"]:
            self.assertEqual(len(set(aposta["dezenas"]) & {5, 9, 13}), 1)
        todas = [set(ap["dezenas"]) for ap in saida["grupo_a"] + saida["grupo_b"]]
        self.assertEqual(len(todas), len({tuple(sorted(s)) for s in todas}))
        for i, a in enumerate(todas):
            for b in todas[i + 1 :]:
                self.assertGreaterEqual(len(a & b), 2)
                self.assertLessEqual(len(a & b), 4)
        self.assertFalse(any("não comporta" in a for a in saida["avisos"]))

    def _base_exemplo(self):
        from analise_gaps_ciclo.geometria import layout_de

        ultimo = [4, 7, 11, 12, 23, 24, 29]
        penultimo = [4, 11, 23, 1, 2, 3, 5]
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
            "diag_chaves": ["down:12-23"],
            "padrao_inicial": "0 0 1 1 2 2 2",
        }
        freq = {campo: Counter() for campo in list(_BARATOS) + ["diagonais", "geometria", "regua"]}
        return {
            "ultimo": ultimo,
            "mes_num": 2,
            "concurso": 1362,
            "pools": pool_por_linha(ultimo),
            "leitura": leitura_repetidas(ultimo, penultimo),
            "proibido": proibido,
            "freq": freq,
            "freq_mes": Counter({1: 20, 3: 18, 4: 10, 2: 30}),
            "refs": [4, 8, 12, 16, 20, 24, 28],
            "layout": layout_de("diadesorte"),
            "padroes": [{"n": 4, "padrao": "0 0 1 1 2 2 3", "ocorrencias": 8}],
            "forma": {"exige_seq": True, "exige_fin": True, "qtd_seq": 1, "tam_seq": 2},
            "historico": {},
        }

    def test_volume_alto_usa_as_dezenas_que_nao_sairam(self):
        saida = gerar_com_base(self._base_exemplo(), {
            "linhas": [{"n": 4, "qtd": 8}],
            "repetidas": [7, 29],
        })
        self.assertEqual(saida["status"], "success")
        self.assertEqual(len(saida["grupo_a"]), 8)
        self.assertEqual(len(saida["grupo_b"]), 8)
        todas = [set(ap["dezenas"]) for ap in saida["grupo_a"] + saida["grupo_b"]]
        self.assertEqual(len(todas), 16)
        for aposta in saida["grupo_a"]:
            self.assertEqual(len(set(aposta["dezenas"]) & {7, 29}), 1)
        for aposta in saida["grupo_b"]:
            self.assertFalse(set(aposta["dezenas"]) & set(self._base_exemplo()["ultimo"]))
        for i, a in enumerate(todas):
            for b in todas[i + 1 :]:
                self.assertGreaterEqual(len(a & b), 2)
                self.assertLessEqual(len(a & b), 4)

    def test_quantidade_incompleta_entrega_o_que_fechou(self):
        saida = gerar_com_base(self._base_exemplo(), {
            "linhas": [{"n": 4, "qtd": 80}],
            "repetidas": [7],
        })
        self.assertEqual(saida["status"], "success")
        self.assertGreater(len(saida["grupo_a"]), 0)
        self.assertLess(len(saida["grupo_a"]), 80)
        self.assertTrue(any("fecharam" in a for a in saida["avisos"]))
        self.assertFalse(any("não foi alterada" in a for a in saida["avisos"]))


def _padrao_hora(n, hora, vezes=10, texto=None):
    return {
        "n": n,
        "padrao": texto or f"p{n}",
        "ocorrencias": vezes,
        "intervalo_medio": 1,
        "ultimo_concurso": int(hora) - 1,
    }


class SucessaoPadraoTeste(unittest.TestCase):
    def _catalogo(self):
        horas = {3: 1366, 21: 1373, 1: 1374, 17: 1361, 5: 1376, 6: 1377, 2: 1400, 8: 1500, 15: 1600}
        catalogo = [_padrao_hora(n, hora) for n, hora in horas.items()]
        catalogo.append(_padrao_hora(13, 1367, texto="atual"))
        return catalogo

    def test_alterna_sucessao_e_hora(self):
        serie = []
        for n, vezes in ((2, 5), (8, 4), (15, 1)):
            serie.extend([13, n] * vezes)
        saida = seis_pela_sucessao(self._catalogo(), serie, "atual", 13, 1367)
        self.assertEqual([item["n"] for item in saida], [2, 3, 8, 21, 15, 1])
        self.assertTrue(all(item["qtd"] == 1 for item in saida))

    def test_sem_sucessor_usa_a_hora(self):
        saida = seis_pela_sucessao(self._catalogo(), [1, 2, 3], "atual", 13, 1367)
        self.assertEqual([item["n"] for item in saida], [3, 21, 1, 17, 5, 6])

    def test_nao_repete_numero_nem_o_que_acabou_de_sair(self):
        serie = [13, 3] * 4 + [13, 21] * 2 + [13, 13] * 6
        saida = seis_pela_sucessao(self._catalogo(), serie, "atual", 13, 1367)
        numeros = [item["n"] for item in saida]
        self.assertEqual(numeros, [3, 21, 1, 17, 5, 6])
        self.assertNotIn(13, numeros)
        self.assertEqual(len(numeros), len(set(numeros)))

    def test_serie_le_o_texto_e_as_dezenas(self):
        padroes = [{"n": 4, "padrao": "0 0 1 1 2 2 2", "ocorrencias": 2}]
        linhas = [
            {"concurso": 2, "padrao_inicial": "0 0 1 1 2 2 2", "dezenas": []},
            {"concurso": 1, "dezenas": [1, 2, 10, 11, 20, 21, 22]},
            {"concurso": 3, "padrao_inicial": "9 9 9 9 9 9 9", "dezenas": []},
        ]
        self.assertEqual(serie_numeros(linhas, padroes), [4, 4])


if __name__ == "__main__":
    unittest.main()
