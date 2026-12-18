# -*- coding: utf-8 -*-
"""Testes do motor de sequências consecutivas."""
from __future__ import annotations

import unittest

from analise_escolha_visual.sequencias_consecutivas import (
    CHAVE_POR_TAMANHO,
    TAMANHOS,
    _completar,
    _janelas_no_run,
    _todas_sequencias_possiveis,
    grupos_consecutivos,
    probabilidade_teorica,
    tamanhos_possiveis_modalidade,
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


class TestModosContidaExata(unittest.TestCase):
    def test_trinca_gera_duplas_contidas(self):
        run = [5, 6, 7]
        self.assertEqual(_janelas_no_run(run, 2), [(5, 6), (6, 7)])
        self.assertEqual(_janelas_no_run(run, 3), [(5, 6, 7)])

    def test_exata_nao_gera_duplas_do_mesmo_run(self):
        """Critério: 05 06 07 em Exata conta só a trinca (run máximo)."""
        runs = grupos_consecutivos([5, 6, 7, 10, 15, 20, 25])
        self.assertEqual(runs, [[5, 6, 7]])
        exatas = [tuple(r) for r in runs]
        self.assertEqual(exatas, [(5, 6, 7)])
        contidas2 = []
        for r in runs:
            contidas2.extend(_janelas_no_run(r, 2))
        self.assertEqual(contidas2, [(5, 6), (6, 7)])

    def test_dois_blocos_exata(self):
        runs = grupos_consecutivos([1, 2, 4, 5, 6, 20, 25])
        self.assertEqual(runs, [[1, 2], [4, 5, 6]])
        exatas = [tuple(r) for r in runs]
        self.assertIn((1, 2), exatas)
        self.assertIn((4, 5, 6), exatas)
        self.assertNotIn((4, 5), exatas)
        self.assertNotIn((5, 6), exatas)

    def test_borda_30_31_e_nao_circular(self):
        runs = grupos_consecutivos([1, 5, 10, 15, 20, 30, 31])
        self.assertEqual(runs, [[30, 31]])
        self.assertEqual(grupos_consecutivos([1, 31, 15, 20, 22, 25, 28]), [])

    def test_165_possiveis_dds(self):
        total = sum(len(_todas_sequencias_possiveis(k, 1, 31)) for k in range(2, 8))
        self.assertEqual(total, 165)

    def test_esperado_muda_com_modo(self):
        p_c = probabilidade_teorica(2, modo="contida", borda=False, n_universo=31, k_sorteio=7)
        p_e = probabilidade_teorica(2, modo="exata", borda=False, n_universo=31, k_sorteio=7)
        p_b = probabilidade_teorica(2, modo="exata", borda=True, n_universo=31, k_sorteio=7)
        self.assertIsNotNone(p_c)
        self.assertIsNotNone(p_e)
        self.assertGreater(p_c, p_e)
        self.assertGreater(p_b, p_e)
        self.assertLess(p_b, p_c)


class TestTamanhosPorModalidade(unittest.TestCase):
    def test_diadesorte_ate_hepteto(self):
        self.assertEqual(
            tamanhos_possiveis_modalidade(sorteadas=7, dezena_min=1, dezena_max=31),
            [2, 3, 4, 5, 6, 7],
        )

    def test_quina_para_em_quina(self):
        self.assertEqual(
            tamanhos_possiveis_modalidade(sorteadas=5, dezena_min=1, dezena_max=80),
            [2, 3, 4, 5],
        )

    def test_megasena_para_em_sena(self):
        self.assertEqual(
            tamanhos_possiveis_modalidade(sorteadas=6, dezena_min=1, dezena_max=60),
            [2, 3, 4, 5, 6],
        )

    def test_lotofacil_teto_7(self):
        self.assertEqual(
            tamanhos_possiveis_modalidade(sorteadas=15, dezena_min=1, dezena_max=25),
            [2, 3, 4, 5, 6, 7],
        )

    def test_lotomania_universo_0_a_99(self):
        tams = tamanhos_possiveis_modalidade(sorteadas=20, dezena_min=0, dezena_max=99)
        self.assertEqual(tams, [2, 3, 4, 5, 6, 7])
        self.assertEqual(len(_todas_sequencias_possiveis(2, 0, 99)), 99)
        self.assertEqual(_todas_sequencias_possiveis(2, 0, 99)[0], (0, 1))

    def test_esperado_quina_usa_k5(self):
        p = probabilidade_teorica(5, modo="contida", borda=False, n_universo=80, k_sorteio=5)
        self.assertIsNotNone(p)
        self.assertIsNone(
            probabilidade_teorica(6, modo="contida", borda=False, n_universo=80, k_sorteio=5)
        )


class TestMontagemUltimosPadroes(unittest.TestCase):
    def test_formacao_trinca_e_dupla_exata(self):
        import random
        from collections import Counter
        from analise_escolha_visual.sequencias_consecutivas import _montar_formacao

        rng = random.Random(7)
        # universo artificial com blocos claros
        pool = [1, 2, 3, 10, 11, 20, 22, 24, 26, 28, 30]
        extra = [5, 7, 9, 13, 15, 17]
        out = _montar_formacao(Counter({3: 1, 2: 1}), 7, pool, extra, rng, tentativas=200)
        self.assertIsNotNone(out)
        grupos = grupos_consecutivos(out["dezenas"])
        self.assertEqual(Counter(len(g) for g in grupos), Counter({3: 1, 2: 1}))
        self.assertEqual(len(out["dezenas"]), 7)

    def test_31_e_01_nao_consecutivos_na_montagem(self):
        import random
        from collections import Counter
        from analise_escolha_visual.sequencias_consecutivas import _montar_formacao

        rng = random.Random(3)
        # pool só com 31 e 01 + isoladas — não deve criar run 31-01
        pool = [1, 5, 9, 12, 18, 22, 31]
        out = _montar_formacao(Counter(), 7, pool, [], rng, tentativas=50)
        self.assertIsNotNone(out)
        self.assertEqual(grupos_consecutivos(out["dezenas"]), [])

    def test_hard_rejeita_mesmo_padrao_e_soma(self):
        from analise_escolha_visual.distanciamento import passa_hard

        ref = {
            "padrao": "0 0 0 0 1 2 2",
            "padrao_final": "3 4 5 7 9 0 4",
            "gaps_classificado": "1 1 2 12 1 4",
            "soma": "82",
        }
        igual = dict(ref)
        self.assertFalse(passa_hard(igual, [ref]))
        longe = {
            "padrao": "0 0 1 1 2 2 3",
            "padrao_final": "1 2 3 4 5 6 7",
            "gaps_classificado": "2 3 4 5 6 7",
            "soma": "99",
        }
        self.assertTrue(passa_hard(longe, [ref]))

    def test_score_soft_sequencia_por_assinatura(self):
        from analise_escolha_visual.distanciamento import score_soft

        ref = {"sequencia_chave": "2+3", "sequencia_rotulo": "1 Dupla + 1 Trinca",
               "pares_qtd": 3, "impares_qtd": 4, "linhas_l": {"L1": 2}, "repetido_qtd": 0,
               "finais_qtd": 0, "diagonais_qtd": 0, "digitos_qtd": 8, "mes": "Out",
               "jogos": 56700, "gaps_ordem": "1 2", "regua_deslocs": (), "geometria_nums": {}}
        igual = dict(ref)
        dif = dict(ref)
        dif["sequencia_chave"] = "2"
        dif["sequencia_rotulo"] = "1 Dupla"
        s_igual = score_soft(igual, ref)
        s_dif = score_soft(dif, ref)
        self.assertLess(s_igual["score"], s_dif["score"])
        self.assertTrue(s_igual["detalhes"]["sequencia"]["igual"])
        self.assertFalse(s_dif["detalhes"]["sequencia"]["igual"])


if __name__ == "__main__":
    unittest.main()
