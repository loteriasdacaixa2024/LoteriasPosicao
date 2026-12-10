# -*- coding: utf-8 -*-
"""Geração por padrão inicial, por modalidade.

As dezenas saem das linhas do Resumo (o que não saiu no último concurso).
No Dia de Sorte, cada aposta do grupo A leva uma das repetidas marcadas.
O grupo B não leva dezena do concurso atual.
A aposta inteira não se repete nos dois grupos.
Duas apostas diferentes compartilham de 2 a 4 dezenas.
Os campos medidos (mês, pares, soma, gaps e o restante) não repetem o último concurso
e, entre as apostas válidas, ficam os valores mais comuns no histórico.
"""
from __future__ import annotations

import heapq
import os
import random
import sys
import time
from collections import Counter
from itertools import combinations, product
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

_SHARED = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "_shared"))
if _SHARED not in sys.path:
    sys.path.insert(0, _SHARED)

MESES = {
    1: "Jan", 2: "Fev", 3: "Mar", 4: "Abr", 5: "Mai", 6: "Jun",
    7: "Jul", 8: "Ago", 9: "Set", 10: "Out", 11: "Nov", 12: "Dez",
}
MES_NOME = {
    1: "Janeiro", 2: "Fevereiro", 3: "Março", 4: "Abril",
    5: "Maio", 6: "Junho", 7: "Julho", 8: "Agosto",
    9: "Setembro", 10: "Outubro", 11: "Novembro", 12: "Dezembro",
}
PADROES_PADRAO = (
    {"n": 4, "qtd": 2},
    {"n": 7, "qtd": 2},
    {"n": 8, "qtd": 1},
    {"n": 10, "qtd": 1},
    {"n": 13, "qtd": 2},
    {"n": 14, "qtd": 2},
)
@dataclass
class Perfil:
    key: str = "diadesorte"
    jogo: int = 7
    dmin: int = 1
    dmax: int = 31
    mes: bool = True
    cols: int = 10

    @property
    def max_linha(self) -> int:
        return int(self.dmax) // 10


PERFIL = Perfil()
_CACHE: Dict[str, Dict[str, Any]] = {}
_CACHE_S = 60.0
_VARREDURA = 300000
_AMOSTRA = 80000
_CURTOS = 400


def linha_de(n: int) -> int:
    return int(n) // 10


def fmt(n: int) -> str:
    return f"{int(n):02d}"


def juntar(nums: Sequence[int]) -> str:
    return " ".join(fmt(n) for n in nums)


def qtd_linha(nums: Sequence[int]) -> str:
    lista = [int(x) for x in nums]
    if not lista:
        return "—"
    return f"{len(lista)} | {juntar(lista)}"


def pool_por_linha(ultimo: Sequence[int]) -> Dict[int, List[int]]:
    """Dezenas que não saíram, na mesma divisão L1–L4 do Resumo (dígito inicial)."""
    saidos = {int(x) for x in ultimo}
    pools: Dict[int, List[int]] = {i: [] for i in range(PERFIL.max_linha + 1)}
    for n in range(PERFIL.dmin, PERFIL.dmax + 1):
        if n not in saidos:
            pools[linha_de(n)].append(n)
    return pools


def leitura_repetidas(ultimo: Sequence[int], penultimo: Sequence[int]) -> Dict[str, List[int]]:
    """Tira as que já repetiram e as que estão nos pares. Sobram as ímpares do resultado."""
    ult = [int(x) for x in ultimo]
    ant = {int(x) for x in penultimo}
    repetidos = sorted(n for n in set(ult) if n in ant)
    pode = sorted(n for n in set(ult) if n not in ant)
    pares = sorted(n for n in set(ult) if n % 2 == 0)
    pares_set = set(pares)
    candidatas = [n for n in pode if n not in pares_set]
    return {
        "repetidos": repetidos,
        "pode": pode,
        "pares": pares,
        "candidatas": candidatas,
    }


def padroes_liberados(padroes: Sequence[Dict[str, Any]], padrao_atual: str) -> List[Dict[str, Any]]:
    """Só padrões que já saíram, e nunca o padrão inicial do concurso em destaque."""
    atual = str(padrao_atual or "").strip()
    livres = []
    for p in padroes:
        texto = str(p.get("padrao") or "").strip()
        if not texto or texto == atual:
            continue
        if "ocorrencias" in p and int(p.get("ocorrencias") or 0) <= 0:
            continue
        livres.append(p)
    return livres


def need_do_padrao(padrao: str) -> Optional[Dict[int, int]]:
    toks = [int(x) for x in str(padrao).replace(",", " ").split() if x.strip().isdigit()]
    linhas_ok = set(range(PERFIL.max_linha + 1))
    if len(toks) != PERFIL.jogo or any(t not in linhas_ok for t in toks):
        return None
    need = {0: 0, 1: 0, 2: 0, 3: 0}
    for t in toks:
        need[t] += 1
    return need


def _grupos_seq(nums: Sequence[int]) -> List[List[int]]:
    ordered = sorted(int(x) for x in nums)
    grupos: List[List[int]] = []
    i = 0
    while i < len(ordered):
        j = i
        while j + 1 < len(ordered) and ordered[j + 1] - ordered[j] == 1:
            j += 1
        if j > i:
            grupos.append(ordered[i : j + 1])
        i = j + 1
    return grupos


def _tem_final_igual(nums: Sequence[int]) -> bool:
    fins = [int(n) % 10 for n in nums]
    return len(fins) != len(set(fins))


def forma_seq_fin(linhas: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Mesma leitura de Sequências e Finais iguais do Resumo Geral."""
    qtd_seq: Counter = Counter()
    tam_seq: Counter = Counter()
    com_seq = 0
    com_fin = 0
    total = 0
    for linha in linhas:
        dz = [int(x) for x in (linha.get("dezenas") or [])]
        if len(dz) != PERFIL.jogo:
            continue
        total += 1
        grupos = _grupos_seq(dz)
        if grupos:
            com_seq += 1
            qtd_seq[len(grupos)] += 1
            for grupo in grupos:
                tam_seq[len(grupo)] += 1
        if _tem_final_igual(dz):
            com_fin += 1
    pct_seq = (100.0 * com_seq / total) if total else 0.0
    pct_fin = (100.0 * com_fin / total) if total else 0.0
    return {
        "exige_seq": pct_seq >= 55,
        "exige_fin": pct_fin >= 55,
        "qtd_seq": qtd_seq.most_common(1)[0][0] if qtd_seq else 1,
        "tam_seq": tam_seq.most_common(1)[0][0] if tam_seq else 2,
    }


def _seq_txt(nums: Sequence[int]) -> str:
    partes = [" ".join(fmt(n) for n in grupo) for grupo in _grupos_seq(nums)]
    return " · ".join(partes) if partes else "—"


def _fin_txt(nums: Sequence[int]) -> str:
    by: Dict[int, List[int]] = {}
    for n in nums:
        by.setdefault(int(n) % 10, []).append(int(n))
    partes = [",".join(fmt(n) for n in sorted(g)) for g in by.values() if len(g) > 1]
    return " · ".join(partes) if partes else "—"


def _gaps_txt(nums: Sequence[int]) -> str:
    dz = sorted(int(x) for x in nums)
    if len(dz) < 2:
        return "—"
    return " ".join(str(dz[i] - dz[i - 1]) for i in range(1, len(dz)))


def _digitos_txt(nums: Sequence[int]) -> str:
    s = sorted({d for n in nums for d in f"{int(n):02d}"})
    return f"{' '.join(s)} | {len(s)}" if s else "—"


def _padrao_final(nums: Sequence[int]) -> str:
    return " ".join(str(int(n) % 10) for n in nums)


def _padrao_inicial(nums: Sequence[int]) -> str:
    return " ".join(str(linha_de(n)) for n in nums)


def _regua_txt(nums: Sequence[int], refs: Sequence[Optional[int]]) -> str:
    partes = []
    for i, n in enumerate(nums):
        ref = refs[i] if i < len(refs) else None
        if ref is None:
            continue
        partes.append(f"P{i + 1} {fmt(n)} {int(n) - int(ref):+d}")
    return " · ".join(partes) if partes else "—"


def _medida_barata(nums: Sequence[int], ultimo: Sequence[int]) -> Dict[str, str]:
    dz = [int(x) for x in nums]
    pares = [n for n in dz if n % 2 == 0]
    impares = [n for n in dz if n % 2 != 0]
    ant = {int(x) for x in ultimo}
    repetidos = [n for n in dz if n in ant]
    return {
        "pares": qtd_linha(pares),
        "impares": qtd_linha(impares),
        "repetido": juntar(repetidos) or "—",
        "sequencia": _seq_txt(dz),
        "finais": _fin_txt(dz),
        "padrao_final": _padrao_final(dz),
        "padrao_inicial": _padrao_inicial(dz),
        "gaps": _gaps_txt(dz),
        "soma": str(sum(dz)),
        "digitos": _digitos_txt(dz),
    }


def _chocou(medida: Dict[str, str], proibido: Dict[str, str], campos: Iterable[str]) -> bool:
    for campo in campos:
        if medida.get(campo) and medida.get(campo) == proibido.get(campo):
            return True
    return False


def _diag_volante(nums: Sequence[int]) -> List[Dict[str, Any]]:
    from analise_inteligentes_diadesorte.diagonais_volante import diagonais_na_aposta

    return diagonais_na_aposta(nums, dmin=PERFIL.dmin, dmax=PERFIL.dmax) or []


def _cruza_diagonal(medida: Dict[str, Any], proibido: Dict[str, Any]) -> bool:
    """Recusa a aposta que repete qualquer diagonal do último sorteio."""
    atual = set(medida.get("diag_chaves") or [])
    ultimo = set(proibido.get("diag_chaves") or [])
    return bool(atual and ultimo and atual & ultimo)


_BARATOS = ("pares", "impares", "repetido", "sequencia", "finais", "padrao_final", "gaps", "soma", "digitos")
_FAIXA = (2, 4)


def _iter_combos(pools: Dict[int, List[int]], need: Dict[int, int], semente: str):
    grupos = []
    for i in range(4):
        k = int(need.get(i) or 0)
        opcoes = list(combinations(pools.get(i) or [], k))
        if k and not opcoes:
            return
        grupos.append(opcoes or [()])
    total = 1
    for g in grupos:
        total *= len(g)
    if total <= _VARREDURA:
        for parts in product(*grupos):
            yield tuple(sorted(n for parte in parts for n in parte))
        return
    rnd = random.Random(semente)
    vistos = set()
    teto = min(_AMOSTRA, total)
    while len(vistos) < teto:
        idx = rnd.randrange(total)
        if idx in vistos:
            continue
        vistos.add(idx)
        partes = []
        rest = idx
        for g in grupos:
            rest, r = divmod(rest, len(g))
            partes.append(g[r])
        yield tuple(sorted(n for parte in partes for n in parte))


def _need_com_fixas(need: Dict[int, int], fixas: Sequence[int]) -> Optional[Dict[int, int]]:
    falta = dict(need)
    for n in fixas:
        lin = linha_de(n)
        if falta.get(lin, 0) <= 0:
            return None
        falta[lin] -= 1
    return falta


def _pontuar(medida: Dict[str, str], freq: Dict[str, Counter]) -> int:
    return sum(int(freq.get(campo, Counter()).get(medida.get(campo), 0)) for campo in _BARATOS)


def _anexar_regras(base: Dict[str, Any]) -> None:
    """As regras de /analise/resumo-geral/. A geração só combina as dezenas que já tem."""
    if PERFIL.key != "diadesorte":
        return
    try:
        from resumo_modalidade.gerador_menu import _ctx, _preparar_grupos
        from resumo_modalidade.service import ResumoModalidadeService, _carregar_sorteios
        from resumo_modalidade.specs import get_resumo_spec

        data = ResumoModalidadeService.calcular(PERFIL.key)
        if not data.get("sucesso"):
            return
        spec = get_resumo_spec(PERFIL.key)
        sorteios = _carregar_sorteios(spec)
        draws = []
        for s in sorteios:
            dz = sorted(int(x) for x in s["dezenas"])[: spec.sorteadas]
            if len(dz) == spec.sorteadas:
                draws.append(dz)
        ctx = _ctx(spec, data, sorteios)
        exige = []
        for regra in data.get("regras") or []:
            if regra.get("tipo") != "frequente":
                continue
            nome = str(regra.get("criterio") or "")
            if nome in ("Repetidas do anterior", "Padrão inicial"):
                continue
            exige.append(nome)
        _preparar_grupos(ctx, [{"criterio": nome} for nome in exige], draws)
        base["regras_rota"] = {"ctx": ctx, "exige": exige}
    except Exception:
        return


_PROTEGIDAS = {"Pares × ímpares", "Diagonais do volante"}


def _forma_viavel(pools, need, fixas, forma: Dict[str, Any], semente: str, qtd: int = 1) -> Dict[str, Any]:
    """Estas dezenas decidem. Regra que elas não comportam sai da trava."""
    pacote = forma.get("regras_rota")
    if not pacote:
        return forma
    exige = list(pacote["exige"])
    ctx = pacote["ctx"]
    from resumo_modalidade.gerador_menu import _avalia

    falhas = []
    for parcial in _iter_combos(pools, need, semente):
        combo = tuple(sorted(list(fixas) + list(parcial)))
        if len(combo) != PERFIL.jogo or len(set(combo)) != PERFIL.jogo:
            continue
        falhas.append(frozenset(nome for nome in exige if _avalia(nome, combo, ctx) is False))
    if not falhas:
        return forma
    vivo = [nome for nome in exige if any(nome not in ruim for ruim in falhas)]

    def conta(nomes) -> int:
        ativo = set(nomes)
        return sum(1 for ruim in falhas if not (ruim & ativo))

    alvo = max(int(qtd or 1), 1)
    while conta(vivo) < alvo:
        melhor = None
        melhor_n = conta(vivo)
        for nome in vivo:
            if nome in _PROTEGIDAS:
                continue
            trial = [item for item in vivo if item != nome]
            achou = conta(trial)
            if achou > melhor_n:
                melhor = nome
                melhor_n = achou
        if melhor is None:
            break
        vivo = [item for item in vivo if item != melhor]
    novo = dict(forma)
    novo["regras_rota"] = {"ctx": ctx, "exige": [nome for nome in exige if nome in set(vivo)]}
    return novo


def _segue_rota(combo: Sequence[int], forma: Dict[str, Any]) -> bool:
    pacote = forma.get("regras_rota")
    if not pacote:
        return True
    from resumo_modalidade.gerador_menu import _avalia

    ctx = pacote["ctx"]
    for nome in pacote["exige"]:
        if _avalia(nome, combo, ctx) is False:
            return False
    return True


def _bonus_forma(combo: Sequence[int], forma: Dict[str, Any]) -> int:
    if not _segue_rota(combo, forma):
        return -1
    grupos = _grupos_seq(combo)
    if forma.get("exige_seq") and not grupos:
        return -1
    if forma.get("exige_fin") and not _tem_final_igual(combo):
        return -1
    if (
        len(grupos) == int(forma.get("qtd_seq") or 1)
        and grupos
        and all(len(grupo) == int(forma.get("tam_seq") or 2) for grupo in grupos)
    ):
        return 1_000_000
    return 0


def _top(pools, need, fixas, ultimo, proibido, freq, semente: str, forma: Optional[Dict[str, Any]] = None):
    forma = forma or {}
    heap: List[Tuple[int, int, Tuple[int, ...], Dict[str, str]]] = []
    for i, parcial in enumerate(_iter_combos(pools, need, semente)):
        combo = tuple(sorted(list(fixas) + list(parcial)))
        if len(combo) != PERFIL.jogo or len(set(combo)) != PERFIL.jogo:
            continue
        bonus = _bonus_forma(combo, forma)
        if bonus < 0:
            continue
        medida = _medida_barata(combo, ultimo)
        if _chocou(medida, proibido, _BARATOS):
            continue
        nota = _pontuar(medida, freq) + bonus
        item = (nota, -i, combo, medida)
        if len(heap) < _CURTOS:
            heapq.heappush(heap, item)
        elif item[:2] > heap[0][:2]:
            heapq.heapreplace(heap, item)
    heap.sort(key=lambda item: (-item[0], -item[1]))
    return [(nota, combo, medida) for nota, _i, combo, medida in heap]


def _completo(nums, ultimo, refs, layout, texto_geo, indicadores_de):
    from analise_escolha_visual.enriquecimento.motor import conjuntos_concurso
    from resumo_modalidade.concurso import _texto_diagonais

    det = conjuntos_concurso(
        nums, ultimo, com_cruzamentos=False, com_diagonais=True,
        dmin=getattr(layout, "dmin", PERFIL.dmin),
        dmax=getattr(layout, "dmax", PERFIL.dmax),
        cols=getattr(layout, "cols", 10),
    )
    grupos = ((det.get("basicos") or {}).get("diagonais") or {}).get("detalhe", {}).get("grupos") or []
    geo = texto_geo(indicadores_de(nums, layout), 2)
    medida = _medida_barata(nums, ultimo)
    if PERFIL.key == "diadesorte":
        try:
            alt = _diag_volante(nums)
            medida["diagonais"] = _texto_diagonais(alt, 2)
            medida["diag_chaves"] = [g.get("key") for g in alt if g.get("key")]
        except Exception:
            medida["diagonais"] = _texto_diagonais(grupos, 2)
            medida["diag_chaves"] = []
    else:
        medida["diagonais"] = _texto_diagonais(grupos, 2)
    medida["geometria"] = geo
    medida["regua"] = _regua_txt(nums, refs)
    return medida


def montar_concentrado(candidatos, qtd: int, nucleo: Sequence[int]):
    """A aposta inteira não se repete. As dezenas se reaproveitam de uma aposta para a outra."""
    restantes = list(candidatos)
    escolhidos = []
    usados = set()
    base = {int(n) for n in nucleo}
    while restantes and len(escolhidos) < qtd:
        if base:
            idx = max(
                range(len(restantes)),
                key=lambda i: (len(set(restantes[i][1]) & base), restantes[i][0]),
            )
        else:
            idx = 0
        _nota, combo, medida = restantes.pop(idx)
        if combo in usados:
            continue
        usados.add(combo)
        escolhidos.append((combo, medida))
        base.update(combo)
    return escolhidos


def _escolher(candidatos, qtd: int, ultimo, proibido, refs, layout, freq, texto_geo, indicadores_de, nucleo=()):
    """Cada aposta seguinte reaproveita as dezenas já escolhidas no grupo."""
    fila = list(candidatos)
    escolhidos = []
    usados = set()
    base = {int(n) for n in nucleo}
    vistos = 0
    teto = max(qtd * 20, 40)
    while fila and len(escolhidos) < qtd and vistos < teto:
        if base:
            fila.sort(key=lambda item: (len(set(item[1]) & base), item[0]), reverse=True)
        nota, combo, _medida = fila.pop(0)
        vistos += 1
        if combo in usados:
            continue
        cheia = _completo(combo, ultimo, refs, layout, texto_geo, indicadores_de)
        if PERFIL.key == "diadesorte":
            if _cruza_diagonal(cheia, proibido):
                continue
        elif _chocou(cheia, proibido, ("diagonais",)):
            continue
        usados.add(combo)
        escolhidos.append((combo, cheia))
        base.update(combo)
    return escolhidos


def _ordem_meses(freq_mes: Counter, proibido: Optional[int]) -> List[int]:
    ordem = [n for n, _c in freq_mes.most_common() if n in MESES and n != proibido]
    for n in range(1, 13):
        if n != proibido and n not in ordem:
            ordem.append(n)
    return ordem or [n for n in range(1, 13) if n != proibido]


def meses_opcoes(freq_mes: Counter, proibido: Optional[int]) -> List[Dict[str, Any]]:
    cores: Dict[int, str] = {}
    if PERFIL.mes:
        try:
            from diadesorte.meses_cores import cor_do_mes

            cores = {n: cor_do_mes(mes_num=n) for n in range(1, 13)}
        except Exception:
            cores = {}
    return [
        {"num": n, "mes": MESES[n], "mes_nome": MES_NOME[n], "cor": cores.get(n, "")}
        for n in _ordem_meses(freq_mes, proibido)
    ]


def _meses(freq_mes: Counter, proibido: Optional[int], qtd: int) -> List[int]:
    ordem = _ordem_meses(freq_mes, proibido)
    if not ordem:
        return []
    return [ordem[i % len(ordem)] for i in range(qtd)]


def ranking_repetidas(linhas: Sequence[Dict[str, Any]], candidatas: Sequence[int]) -> List[Dict[str, Any]]:
    """Quantas vezes cada candidata repetiu de um concurso para o seguinte."""
    cont: Counter = Counter()
    ultimo_i: Dict[int, int] = {}
    total = max(len(linhas) - 1, 0)
    for i in range(total):
        atual = {int(x) for x in (linhas[i].get("dezenas") or [])}
        anterior = {int(x) for x in (linhas[i + 1].get("dezenas") or [])}
        for n in atual & anterior:
            cont[n] += 1
            if n not in ultimo_i:
                ultimo_i[n] = i
    saida = []
    for n in candidatas:
        atraso = ultimo_i.get(int(n))
        saida.append({
            "n": int(n),
            "vezes": int(cont[int(n)]),
            "em": total,
            "atraso": atraso,
            "par": int(n) % 2 == 0,
        })
    return saida


def _historico(linhas: Sequence[Dict[str, Any]]) -> Dict[Tuple[int, ...], Dict[str, Any]]:
    achados: Dict[Tuple[int, ...], Dict[str, Any]] = {}
    for linha in linhas:
        dz = tuple(sorted(int(x) for x in (linha.get("dezenas") or [])))
        if len(dz) != PERFIL.jogo or dz in achados:
            continue
        achados[dz] = {
            "concurso": int(linha.get("concurso") or 0),
            "data": linha.get("data") or "",
        }
    return achados


def _qtd_de(texto: str) -> str:
    parte = str(texto or "").split(" | ", 1)[0].strip()
    return parte if parte.isdigit() else "0"


def _resposta_vazia(base: Dict[str, Any], repetidas: Sequence[int], avisos: Sequence[str]) -> Dict[str, Any]:
    return {
        "status": "incompativel",
        "concurso": base["concurso"],
        "mes_evitado": MESES.get(base["mes_num"] or 0, "—"),
        "repetidas": list(repetidas),
        "grupo_a": [],
        "grupo_b": [],
        "avisos": list(avisos),
        "meses": meses_opcoes(base["freq_mes"], base["mes_num"]),
    }


def _linhas_pool(fixas: Sequence[int], base_pools: Dict[int, List[int]]) -> Dict[int, List[int]]:
    fix = {int(x) for x in fixas}
    return {i: [n for n in nums if n not in fix] for i, nums in base_pools.items()}


def _faixa_ok(combo: Sequence[int], anteriores: Sequence[set]) -> bool:
    """A primeira aposta entra. As seguintes compartilham de 2 a 4 dezenas com cada uma já escolhida."""
    if not anteriores:
        return True
    conjunto = set(int(n) for n in combo)
    lo, hi = _FAIXA
    for prev in anteriores:
        k = len(conjunto & prev)
        if k < lo or k > hi:
            return False
    return True


def _fixas_que_cabem(need: Dict[int, int], repetidas: Sequence[int]) -> List[int]:
    return [int(n) for n in repetidas if int(need.get(linha_de(n)) or 0) >= 1]


def _listar_dia(pools, need, fixas_opcoes, ultimo, proibido, freq, forma):
    """Cada combinação do padrão nas dezenas que não saíram e que passa nas regras baratas."""
    opcoes = [()] if not fixas_opcoes else [(int(n),) for n in fixas_opcoes]
    vistos = set()
    validos = []
    for fixas in opcoes:
        falta = _need_com_fixas(need, fixas)
        if falta is None:
            continue
        pools_g = _linhas_pool(fixas, pools)
        grupos = []
        impossivel = False
        for i in range(4):
            k = int(falta.get(i) or 0)
            bruto = list(pools_g.get(i) or [])
            if k > len(bruto):
                impossivel = True
                break
            grupos.append(list(combinations(bruto, k)) if k else [()])
        if impossivel:
            continue
        for parts in product(*grupos):
            combo = tuple(sorted(list(fixas) + [n for parte in parts for n in parte]))
            if len(combo) != PERFIL.jogo or len(set(combo)) != PERFIL.jogo or combo in vistos:
                continue
            bonus = _bonus_forma(combo, forma)
            if bonus < 0:
                continue
            medida = _medida_barata(combo, ultimo)
            if _chocou(medida, proibido, _BARATOS):
                continue
            vistos.add(combo)
            validos.append((_pontuar(medida, freq) + bonus, combo))
    return validos


def _diag_recusa(combo: Sequence[int], proibido: Dict[str, Any]) -> bool:
    if PERFIL.key != "diadesorte":
        return False
    try:
        alt = _diag_volante(combo)
        chaves = {g.get("key") for g in alt if g.get("key")}
    except Exception:
        return False
    ultimo = set(proibido.get("diag_chaves") or [])
    return bool(chaves and ultimo and chaves & ultimo)


def _mascara(nums: Sequence[int]) -> int:
    bits = 0
    for n in nums:
        bits |= 1 << int(n)
    return bits


def _faixa_bits(mask: int, anteriores: Sequence[int]) -> bool:
    lo, hi = _FAIXA
    for prev in anteriores:
        k = (mask & prev).bit_count()
        if k < lo or k > hi:
            return False
    return True


def _repartir_faixa(tarefas, usados, anteriores, proibido, semente: str = ""):
    """Reparte a faixa entre os padrões. Cada volta dá uma aposta a quem ainda tem cota."""
    preparados = []
    for numero, padrao, qtd, grupo, validos in tarefas:
        livres = [(combo, _mascara(combo)) for _nota, combo in validos if combo not in usados]
        preparados.append((numero, grupo, int(qtd), livres))
    vazio = {(numero, grupo): [] for numero, grupo, _qtd, _livres in preparados}
    if not preparados or not any(item[3] for item in preparados):
        return vazio
    base_bits = [_mascara(grupo) for grupo in anteriores]
    rnd = random.Random(semente)
    melhor = vazio
    melhor_chave = (-1, -1)
    for _rodada in range(8):
        ordem = []
        for numero, grupo, qtd, livres in preparados:
            seq = list(livres)
            rnd.shuffle(seq)
            ordem.append([numero, grupo, qtd, seq, 0])
        bits = list(base_bits)
        usados_local = set(usados)
        bags = {(numero, grupo): [] for numero, grupo, _qtd, _livres in preparados}
        while True:
            progresso = False
            for item in ordem:
                numero, grupo, qtd, seq, cursor = item
                chave = (numero, grupo)
                if len(bags[chave]) >= qtd:
                    continue
                i = cursor
                achou = None
                while i < len(seq):
                    combo, mask = seq[i]
                    i += 1
                    if combo in usados_local or not _faixa_bits(mask, bits) or _diag_recusa(combo, proibido):
                        continue
                    achou = (combo, mask)
                    break
                item[4] = i
                if achou is None:
                    continue
                combo, mask = achou
                bags[chave].append(combo)
                bits.append(mask)
                usados_local.add(combo)
                progresso = True
            if not progresso:
                break
        total = sum(len(v) for v in bags.values())
        cobertos = sum(1 for v in bags.values() if v)
        chave_sol = (cobertos, total)
        if chave_sol > melhor_chave:
            melhor_chave = chave_sol
            melhor = {k: list(v) for k, v in bags.items()}
    return melhor


def gerar_com_base(base: Dict[str, Any], pedido: Dict[str, Any]) -> Dict[str, Any]:
    from analise_gaps_ciclo.geometria import indicadores_de
    from resumo_modalidade.concurso import _texto_geometria

    catalogo = {int(p["n"]): p for p in base["padroes"]}
    padrao_atual = str((base.get("proibido") or {}).get("padrao_inicial") or "").strip()
    liberar_atual = bool(pedido.get("liberar_padrao_atual"))
    linhas_pedido = pedido.get("linhas") or PADROES_PADRAO
    repetidas = []
    for n in pedido.get("repetidas") or []:
        try:
            valor = int(n)
        except (TypeError, ValueError):
            continue
        if valor not in repetidas:
            repetidas.append(valor)
    permitidas = set(base["leitura"]["candidatas"])
    repetidas = [n for n in repetidas if n in permitidas]
    ultimo = list(base["ultimo"])
    proibido = base["proibido"]
    freq = base["freq"]
    refs = base["refs"]
    layout = base["layout"]
    pools = base["pools"]
    grupos = {"A": [], "B": []}
    avisos: List[str] = []
    usados = {"A": set(), "B": set()}
    nucleo = {"A": set(repetidas), "B": set()}
    planos = []

    for item in linhas_pedido:
        try:
            numero = int(item.get("n"))
            qtd = int(item.get("qtd") or 0)
        except (TypeError, ValueError, AttributeError):
            avisos.append("Uma linha de padrão veio sem número ou quantidade.")
            continue
        if numero < 1:
            avisos.append(f"Padrão {numero} não entra na lista.")
            continue
        if qtd <= 0:
            continue
        reg = catalogo.get(numero)
        if not reg:
            avisos.append(f"Padrão {numero:02d} não está na lista desta modalidade.")
            continue
        padrao = str(reg.get("padrao") or "").strip()
        if padrao == padrao_atual and not liberar_atual:
            avisos.append(f"Padrão {numero:02d} acabou de sair e não entra na lista.")
            continue
        if "ocorrencias" in reg and int(reg.get("ocorrencias") or 0) <= 0:
            avisos.append(f"Padrão {numero:02d} nunca saiu e não entra na lista.")
            continue
        need = need_do_padrao(padrao)
        if not need:
            avisos.append(f"Padrão {numero:02d} não tem {PERFIL.jogo} linhas válidas.")
            continue
        if PERFIL.key != "diadesorte":
            for grupo, fixas in (("A", repetidas), ("B", [])):
                if _need_com_fixas(need, fixas) is None:
                    avisos.append(
                        f"Padrão {numero:02d} não comporta as repetidas no grupo {grupo}."
                    )
        planos.append((numero, padrao, qtd, need))

    if not planos and not avisos:
        avisos.append("Informe a quantidade de ao menos um padrão.")
    if avisos:
        return _resposta_vazia(base, repetidas, avisos)

    forma = dict(base.get("forma") or {})
    if base.get("regras_rota"):
        forma["regras_rota"] = base["regras_rota"]

    usados_geral = set()
    anteriores: List[set] = []
    dia = PERFIL.key == "diadesorte"

    def _guardar(numero, padrao, grupo, pegos):
        for combo, medida in pegos:
            dezenas = tuple(combo)
            if dezenas in usados_geral or dezenas in usados[grupo]:
                continue
            usados[grupo].add(dezenas)
            usados_geral.add(dezenas)
            anteriores.append(set(dezenas))
            nucleo[grupo].update(dezenas)
            grupos[grupo].append({
                "n": numero,
                "padrao": padrao,
                "dezenas": list(dezenas),
                "medida": medida,
            })

    if dia:
        tarefas = []
        lista_cache: Dict[Tuple, List] = {}
        for numero, padrao, qtd, need in planos:
            for grupo, fixas in (("A", repetidas), ("B", [])):
                opcoes = _fixas_que_cabem(need, fixas) if fixas else []
                if fixas and not opcoes:
                    avisos.append(
                        f"Padrão {numero:02d} não comporta as repetidas no grupo {grupo}."
                    )
                    continue
                chave_lista = (padrao, tuple(int(n) for n in opcoes))
                validos = lista_cache.get(chave_lista)
                if validos is None:
                    forma_g = {k: v for k, v in forma.items() if k != "regras_rota"}
                    validos = _listar_dia(pools, need, opcoes, ultimo, proibido, freq, forma_g)
                    lista_cache[chave_lista] = validos
                tarefas.append((numero, padrao, qtd, grupo, validos))
        escolha = _repartir_faixa(tarefas, usados_geral, anteriores, proibido, "dia")
        for numero, padrao, qtd, grupo, _validos in tarefas:
            combos = escolha.get((numero, grupo)) or []
            if len(combos) < qtd:
                avisos.append(
                    f"Padrão {numero:02d}, grupo {grupo}: a quantidade pedida é {qtd} "
                    f"e as condições fecharam {len(combos)}."
                )
            if not combos:
                continue
            pegos = [
                (combo, _completo(combo, ultimo, refs, layout, _texto_geometria, indicadores_de))
                for combo in combos
            ]
            _guardar(numero, padrao, grupo, pegos)
    else:
        for numero, padrao, qtd, need in planos:
            for grupo, fixas in (("A", repetidas), ("B", [])):
                falta = _need_com_fixas(need, fixas)
                pools_g = _linhas_pool(fixas, pools)
                semente = f"{grupo}-{numero}-{padrao}"
                top = _top(
                    pools_g,
                    falta,
                    fixas,
                    ultimo,
                    proibido,
                    freq,
                    semente,
                    _forma_viavel(pools_g, falta, fixas, forma, semente, qtd),
                )
                livres = [(nota, combo, med) for nota, combo, med in top if combo not in usados[grupo]]
                pegos = _escolher(
                    livres, qtd, ultimo, proibido, refs, layout, freq, _texto_geometria, indicadores_de,
                    nucleo[grupo],
                )
                if len(pegos) < qtd:
                    avisos.append(
                        f"Padrão {numero:02d}, grupo {grupo}: a quantidade pedida é {qtd} "
                        f"e as condições só fecharam {len(pegos)}. A quantidade não foi alterada."
                    )
                    continue
                _guardar(numero, padrao, grupo, pegos)

    if dia:
        ordem = {numero: i for i, (numero, _padrao, _qtd, _need) in enumerate(planos)}
        for grupo in grupos:
            grupos[grupo].sort(key=lambda item: ordem.get(item["n"], 999))

    if not dia and avisos:
        return _resposta_vazia(base, repetidas, avisos)
    if dia and not grupos["A"] and not grupos["B"]:
        if not avisos:
            avisos.append("Nenhuma aposta fechou com as regras pedidas.")
        return _resposta_vazia(base, repetidas, avisos)

    historico = base.get("historico") or {}
    saida = {}
    for grupo, itens in grupos.items():
        meses = _meses(base["freq_mes"], base["mes_num"], len(itens))
        linhas = []
        for i, item in enumerate(itens):
            mes_num = meses[i]
            medida = item["medida"]
            dezenas = tuple(item["dezenas"])
            hit = historico.get(dezenas) or {}
            linhas.append({
                "ordem": i + 1,
                "n": item["n"],
                "padrao": item["padrao"],
                "dezenas": item["dezenas"],
                "dezenas_txt": juntar(item["dezenas"]),
                "mes_num": mes_num,
                "mes": MESES.get(mes_num, "—"),
                "mes_nome": MES_NOME.get(mes_num, ""),
                "soma": medida["soma"],
                "gaps": medida["gaps"],
                "pares": medida["pares"],
                "impares": medida["impares"],
                "qtd_pares": _qtd_de(medida["pares"]),
                "qtd_impares": _qtd_de(medida["impares"]),
                "sequencia": medida["sequencia"],
                "finais": medida["finais"],
                "padrao_final": medida["padrao_final"],
                "diagonais": medida.get("diagonais") or "—",
                "padrao_inicial": medida["padrao_inicial"],
                "ja_sorteada": bool(hit),
                "concurso_historico": hit.get("concurso"),
                "data_historico": hit.get("data") or "",
            })
        saida[grupo] = linhas
    return {
        "status": "success",
        "concurso": base["concurso"],
        "mes_evitado": MESES.get(base["mes_num"] or 0, "—"),
        "repetidas": repetidas,
        "grupo_a": saida["A"],
        "grupo_b": saida["B"],
        "avisos": avisos if dia else [],
        "meses": meses_opcoes(base["freq_mes"], base["mes_num"]),
    }


def _refs_de(linhas: Sequence[Dict[str, Any]]) -> List[Optional[int]]:
    from analise_gaps_ciclo.core import analisar_regua_combinacoes

    combos = [list(l.get("dezenas") or []) for l in linhas if l.get("dezenas")]
    regua = analisar_regua_combinacoes(combos, limite_linhas=1)
    return [p.get("referencia") for p in (regua.get("referencias") or [])]


def _frequencias(linhas: Sequence[Dict[str, Any]], refs, layout) -> Tuple[Dict[str, Counter], Counter]:
    from analise_gaps_ciclo.geometria import indicadores_de
    from resumo_modalidade.concurso import _texto_geometria

    freq: Dict[str, Counter] = {campo: Counter() for campo in list(_BARATOS) + ["diagonais", "geometria", "regua"]}
    freq_mes: Counter = Counter()
    for i, linha in enumerate(linhas):
        dezenas = [int(x) for x in (linha.get("dezenas") or [])]
        if len(dezenas) != PERFIL.jogo:
            continue
        anterior = linhas[i + 1]["dezenas"] if i + 1 < len(linhas) else []
        medida = _medida_barata(dezenas, anterior)
        try:
            cheia = _completo(dezenas, anterior, refs, layout, _texto_geometria, indicadores_de)
            medida.update(cheia)
        except Exception:
            pass
        for campo, cont in freq.items():
            if medida.get(campo):
                cont[medida[campo]] += 1
        mes = int(linha.get("mes_num") or 0)
        if mes:
            freq_mes[mes] += 1
    return freq, freq_mes


def montar_base(linhas: Sequence[Dict[str, Any]], padroes: Sequence[Dict[str, Any]], layout) -> Dict[str, Any]:
    if len(linhas) < 1:
        raise RuntimeError("Sem concursos para a geração.")
    atual = linhas[0]
    anterior = linhas[1]["dezenas"] if len(linhas) > 1 else []
    ultimo = [int(x) for x in atual.get("dezenas") or []]
    leitura = leitura_repetidas(ultimo, anterior)
    refs = _refs_de(linhas)
    freq, freq_mes = _frequencias(linhas, refs, layout)
    proibido = _medida_barata(ultimo, anterior)
    try:
        from analise_gaps_ciclo.geometria import indicadores_de
        from resumo_modalidade.concurso import _texto_geometria
        cheia = _completo(ultimo, anterior, refs, layout, _texto_geometria, indicadores_de)
        proibido.update(cheia)
    except Exception:
        proibido["diagonais"] = "—"
        proibido["geometria"] = "—"
        proibido["regua"] = "—"
    return {
        "concurso": int(atual.get("concurso") or 0),
        "data": atual.get("data") or "",
        "mes_num": int(atual.get("mes_num") or 0) or None,
        "mes": MESES.get(int(atual.get("mes_num") or 0), atual.get("mes_abrev") or "—"),
        "ultimo": ultimo,
        "anterior_concurso": int(linhas[1]["concurso"]) if len(linhas) > 1 else None,
        "pools": pool_por_linha(ultimo),
        "leitura": leitura,
        "proibido": proibido,
        "freq": freq,
        "freq_mes": freq_mes,
        "refs": refs,
        "layout": layout,
        "padroes": list(padroes),
    }


def _norm_padrao(texto: Any) -> str:
    return " ".join(str(texto or "").replace(",", " ").split())


def seis_pela_hora(
    padroes: Sequence[Dict[str, Any]],
    padrao_atual: str,
    concurso: int,
) -> Tuple[int, List[Dict[str, Any]]]:
    """Os 6 padrões cuja hora (última saída + espaço médio) está mais perto do próximo concurso."""
    proximo = int(concurso or 0) + 1
    atual = _norm_padrao(padrao_atual)
    fila: List[Tuple[int, int, int, Dict[str, Any]]] = []
    for p in padroes:
        texto = _norm_padrao(p.get("padrao"))
        if not texto or texto == atual or not p.get("n"):
            continue
        if int(p.get("ocorrencias") or 0) <= 0:
            continue
        media = p.get("intervalo_medio")
        ultimo = p.get("ultimo_concurso")
        if media is None or not ultimo:
            continue
        hora = int(ultimo) + int(round(float(media)))
        item = {
            "n": int(p["n"]),
            "padrao": texto,
            "hora": hora,
            "vezes": int(p.get("ocorrencias") or 0),
        }
        fila.append((abs(hora - proximo), -item["vezes"], item["n"], item))
    fila.sort(key=lambda row: row[:3])
    return proximo, [row[3] for row in fila[:6]]


def serie_numeros(
    linhas: Sequence[Dict[str, Any]],
    padroes: Sequence[Dict[str, Any]],
) -> List[int]:
    """Nº do padrão em cada concurso, do primeiro ao atual. O mesmo Nº da coluna Nº."""
    por_texto: Dict[str, int] = {}
    for p in padroes:
        texto = _norm_padrao(p.get("padrao"))
        if texto and p.get("n"):
            por_texto[texto] = int(p["n"])
    ordenadas = sorted(linhas, key=lambda linha: int(linha.get("concurso") or 0))
    serie: List[int] = []
    for linha in ordenadas:
        pad = _norm_padrao(linha.get("padrao_inicial"))
        if pad not in por_texto:
            dez: List[int] = []
            for item in linha.get("dezenas") or []:
                try:
                    dez.append(int(item))
                except (TypeError, ValueError):
                    continue
            if dez:
                pad = _norm_padrao(_padrao_inicial(sorted(dez)))
        n = por_texto.get(pad)
        if n:
            serie.append(n)
    return serie


def seis_pela_sucessao(
    padroes: Sequence[Dict[str, Any]],
    serie: Sequence[int],
    padrao_atual: str,
    atual_n: Optional[int],
    concurso: int,
) -> List[Dict[str, Any]]:
    """Seis números: alterna o que veio depois do Nº atual com os que estão na hora.

    O Nº que acabou de sair fica de fora. Empate na sucessão desempata pela hora,
    e depois pelo próprio número.
    """
    _proximo, hora_itens = seis_pela_hora(padroes, padrao_atual, concurso)
    atual_txt = _norm_padrao(padrao_atual)
    por_n: Dict[int, Dict[str, Any]] = {}
    for p in padroes:
        if not p.get("n"):
            continue
        texto = _norm_padrao(p.get("padrao"))
        if not texto or texto == atual_txt:
            continue
        if int(p.get("ocorrencias") or 0) <= 0:
            continue
        por_n[int(p["n"])] = p

    def distancia(n: int) -> int:
        p = por_n.get(int(n)) or {}
        media = p.get("intervalo_medio")
        ultimo = p.get("ultimo_concurso")
        if media is None or not ultimo:
            return 10**9
        hora = int(ultimo) + int(round(float(media)))
        return abs(hora - (int(concurso or 0) + 1))

    cont: Counter = Counter()
    if atual_n:
        marcado = int(atual_n)
        for anterior, seguinte in zip(serie, serie[1:]):
            if int(anterior) == marcado:
                cont[int(seguinte)] += 1
    seguidores = [
        n
        for n, _vezes in sorted(cont.items(), key=lambda kv: (-kv[1], distancia(kv[0]), kv[0]))
        if n in por_n
    ]
    hora_ns = [int(item["n"]) for item in hora_itens if int(item["n"]) in por_n]
    resto = sorted(por_n, key=lambda n: (distancia(n), n))
    escolhidos: List[int] = []
    vistos = set()

    def por(n: int) -> None:
        numero = int(n)
        if numero in vistos or numero not in por_n or len(escolhidos) >= 6:
            return
        vistos.add(numero)
        escolhidos.append(numero)

    i = j = 0
    vez_seguidor = True
    while len(escolhidos) < 6 and (i < len(seguidores) or j < len(hora_ns)):
        if vez_seguidor and i < len(seguidores):
            por(seguidores[i])
            i += 1
        elif j < len(hora_ns):
            por(hora_ns[j])
            j += 1
        elif i < len(seguidores):
            por(seguidores[i])
            i += 1
        else:
            break
        vez_seguidor = not vez_seguidor
    for n in resto:
        if len(escolhidos) >= 6:
            break
        por(n)
    return [{"n": n, "qtd": 1} for n in escolhidos]


def _contexto_publico(base: Dict[str, Any]) -> Dict[str, Any]:
    pools = []
    for i in sorted(base["pools"]):
        nums = base["pools"][i]
        pools.append({"rotulo": f"L{i + 1}", "qtd": len(nums), "dezenas": nums, "txt": juntar(nums)})
    padrao_atual = str((base.get("proibido") or {}).get("padrao_inicial") or "").strip()
    livres = padroes_liberados(base["padroes"], padrao_atual)
    livres_n = {int(p["n"]) for p in livres}
    atual_n = next(
        (int(p["n"]) for p in base["padroes"] if str(p.get("padrao") or "").strip() == padrao_atual and p.get("n")),
        None,
    )
    proximo, insight_itens = seis_pela_hora(base["padroes"], padrao_atual, int(base["concurso"] or 0))
    sucessao = seis_pela_sucessao(
        base["padroes"],
        base.get("serie_n") or [],
        padrao_atual,
        atual_n,
        int(base["concurso"] or 0),
    )
    if PERFIL.key == "diadesorte":
        sugestao = [{"n": n, "qtd": 1} for n in range(1, 7)]
    elif livres and all(int(p["n"]) in livres_n for p in PADROES_PADRAO):
        sugestao = list(PADROES_PADRAO)
    else:
        sugestao = [{"n": int(p["n"]), "qtd": 1} for p in livres[:6]]
    meses = meses_opcoes(base["freq_mes"], base["mes_num"]) if PERFIL.mes else []
    mes_cor = ""
    if PERFIL.mes and base.get("mes_num"):
        try:
            from diadesorte.meses_cores import cor_do_mes

            mes_cor = cor_do_mes(mes_num=int(base["mes_num"]))
        except Exception:
            mes_cor = ""
    return {
        "status": "success",
        "concurso": base["concurso"],
        "data": base["data"],
        "mes": base["mes"] if PERFIL.mes else "",
        "mes_cor": mes_cor,
        "mes_num": base["mes_num"] if PERFIL.mes else None,
        "tem_mes": PERFIL.mes,
        "dmin": PERFIL.dmin,
        "dmax": PERFIL.dmax,
        "jogo": PERFIL.jogo,
        "volante_cols": PERFIL.cols,
        "dezenas": base["ultimo"],
        "dezenas_txt": juntar(base["ultimo"]),
        "anterior_concurso": base["anterior_concurso"],
        "linhas": pools,
        "leitura": base["leitura"],
        "proibido": base["proibido"],
        "padrao_atual": padrao_atual,
        "padrao_atual_n": atual_n,
        "padroes": list(base["padroes"]),
        "ranking": list(base.get("ranking") or []),
        "meses": meses,
        "sugestao": sugestao,
        "sugestao_sucessao": sucessao,
        "insight": {"proximo": proximo, "itens": insight_itens},
    }


class GeracaoPadraoService:
    @staticmethod
    def usar(modality_key: str) -> None:
        global PERFIL
        from analise_estudos.specs import get_estudos_config

        cfg = get_estudos_config(modality_key)
        PERFIL = Perfil(
            key=str(modality_key),
            jogo=int(cfg["sorteadas"]),
            dmin=int(cfg["dezena_min"]),
            dmax=int(cfg["dezena_max"]),
            mes=bool(cfg.get("extra_mes")),
            cols=int(cfg.get("volante_cols") or 10),
        )

    @staticmethod
    def carregar(forcar: bool = False) -> Dict[str, Any]:
        agora = time.time()
        slot = _CACHE.setdefault(PERFIL.key, {"t": 0.0, "base": None})
        if not forcar and slot.get("base") and agora - float(slot["t"]) < _CACHE_S:
            return slot["base"]
        from analise_gaps_ciclo.geometria import layout_de
        from analise_inteligentes_diadesorte.recorrencia_padroes import montar_recorrencia
        from analise_inteligentes_diadesorte.service import make_inteligentes_service

        svc = make_inteligentes_service(PERFIL.key)
        dados = svc.listar_resultados(janela=0, base="geral")
        linhas = list(dados.get("linhas") or [])
        if linhas:
            amostra = [int(x) for x in (linhas[0].get("dezenas") or [])]
            if amostra and len(amostra) != PERFIL.jogo:
                PERFIL.jogo = len(amostra)
        rec = montar_recorrencia(svc, base="geral")
        padroes = [
            {
                "n": int(p["n_padrao"]),
                "padrao": p["padrao"],
                "ocorrencias": int(p.get("ocorrencias") or 0),
                "intervalo_medio": p.get("intervalo_medio"),
                "ultimo_concurso": p.get("ultimo_concurso"),
            }
            for p in (rec.get("padroes") or [])
            if p.get("n_padrao")
        ]
        base = montar_base(linhas, padroes, layout_de(PERFIL.key))
        base["serie_n"] = serie_numeros(linhas, padroes)
        base["historico"] = _historico(linhas)
        base["ranking"] = ranking_repetidas(linhas, base["leitura"]["candidatas"])
        base["forma"] = forma_seq_fin(linhas)
        _anexar_regras(base)
        slot["t"] = agora
        slot["base"] = base
        return base

    @staticmethod
    def contexto() -> Dict[str, Any]:
        return _contexto_publico(GeracaoPadraoService.carregar())

    @staticmethod
    def gerar(pedido: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        base = GeracaoPadraoService.carregar()
        return gerar_com_base(base, pedido or {})
