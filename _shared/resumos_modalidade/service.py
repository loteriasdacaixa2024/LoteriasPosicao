# -*- coding: utf-8 -*-
"""Cards de cada modalidade e do ciclo dela, reunidos numa página.

Lê o SQLite de cada app. Não usa o pacote resumo_modalidades.
"""
from __future__ import annotations

import os
import sqlite3
import threading
from collections import Counter
from typing import Any, Dict, List, Optional, Sequence, Tuple

_RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_CICLO_LOCK = threading.Lock()

# Ordem da página: Dia de Sorte (app atual) e, em seguida, as outras oito.
_ORDEM = (
    "diadesorte",
    "megasena",
    "quina",
    "maismilionaria",
    "lotofacil",
    "lotomania",
    "duplasena",
    "timemania",
    "supersete",
)

# Cards fixos da home de cada modalidade, na ordem em que aparecem lá.
# Concursos, último e a aposta simples entram à parte.
_FIXOS: Dict[str, List[Dict[str, str]]] = {
    "diadesorte": [
        {"valor": "31", "rotulo": "Dezenas", "tom": "verde"},
        {"valor": "12", "rotulo": "Meses de Sorte", "tom": "verde"},
    ],
    "megasena": [
        {"valor": "6", "rotulo": "Dezenas Sorteadas", "tom": "verde"},
        {"valor": "60", "rotulo": "Total de Dezenas", "tom": "verde"},
    ],
    "quina": [
        {"valor": "5", "rotulo": "Dezenas Sorteadas", "tom": "verde"},
        {"valor": "80", "rotulo": "Total de Dezenas", "tom": "verde"},
    ],
    "maismilionaria": [
        {"valor": "6+2", "rotulo": "dez + trevos", "tom": "verde"},
        {"valor": "7", "rotulo": "Categorias de prêmio", "tom": "verde"},
    ],
    "lotofacil": [
        {"valor": "15", "rotulo": "Dezenas Sorteadas", "tom": "verde"},
        {"valor": "15", "rotulo": "Você Marca", "tom": "verde"},
    ],
    "lotomania": [
        {"valor": "20", "rotulo": "Dezenas Sorteadas", "tom": "verde"},
        {"valor": "50", "rotulo": "Você Marca", "tom": "verde"},
    ],
    "duplasena": [
        {"valor": "2×", "rotulo": "Chances por aposta", "tom": "verde"},
    ],
    "timemania": [
        {"valor": "80", "rotulo": "Dezenas totais", "tom": "verde"},
        {"valor": "80", "rotulo": "Times cadastrados", "tom": "verde"},
    ],
    "supersete": [
        {"valor": "7", "rotulo": "Colunas independentes", "tom": "verde"},
        {"valor": "10M", "rotulo": "Combinações possíveis", "tom": "verde"},
    ],
}

_ULTIMO_CURTO = {"diadesorte", "timemania"}


def tabela_faixas() -> List[Dict[str, Any]]:
    """Quantidade e nome das faixas de Combinações, na ordem desta página."""
    from analise_estudos.core.combinacoes import FAIXAS_POR_JOGO, nome_faixa
    from analise_estudos.specs import get_estudos_config

    linhas: List[Dict[str, Any]] = []
    for key in _ORDEM:
        cfg = get_estudos_config(key)
        tema = _tema_vars(key)
        ks = FAIXAS_POR_JOGO.get(key)
        if not ks:
            faixas = "Não entra em Combinações"
            qtd = 0
        else:
            nomes = [nome_faixa(k, int(cfg["sorteadas"]))[0] for k in ks]
            faixas = ", ".join(nomes)
            qtd = len(nomes)
        linhas.append({
            "nome": cfg["nome"],
            "quantidade": qtd,
            "faixas": faixas,
            **tema,
        })
    return linhas


_RANK_PEQUENAS = (
    "diadesorte",
    "megasena",
    "quina",
    "maismilionaria",
    "duplasena",
    "timemania",
)
_RANK_GRANDES = ("lotofacil", "lotomania")
_RANK_CACHE: Dict[str, Any] = {"sig": None, "blocos": None}


def _assinatura_ranking() -> Tuple[Any, ...]:
    partes = []
    for key in _ORDEM:
        if key == "supersete":
            continue
        caminho = _spec_fonte(key)["db"]
        try:
            st = os.stat(caminho)
            partes.append((key, st.st_mtime_ns, st.st_size))
        except OSError:
            partes.append((key, 0, 0))
    return tuple(partes)


def _registros_ranking(key: str) -> Tuple[Dict[str, Any], List[dict], List[int]]:
    """Sorteios no mesmo recorte da aba Combinações (1º sorteio na Dupla Sena)."""
    from analise_estudos.specs import get_estudos_config

    cfg = get_estudos_config(key)
    fonte = _spec_fonte(key)
    if key == "duplasena":
        cols = [f"s1_d{i}" for i in range(1, 7)]
    else:
        cols = list(fonte["cols"])
    if not os.path.isfile(fonte["db"]):
        raise FileNotFoundError(fonte["db"])
    sql = "SELECT concurso, " + ", ".join(cols) + f" FROM {fonte['tabela']} ORDER BY concurso ASC"
    con = sqlite3.connect(f"file:{fonte['db']}?mode=ro", uri=True)
    try:
        rows = con.execute(sql).fetchall()
    finally:
        con.close()
    lo, hi = int(cfg["dezena_min"]), int(cfg["dezena_max"])
    registros: List[dict] = []
    numeros: List[int] = []
    for row in rows:
        concurso = int(row[0])
        numeros.append(concurso)
        dezenas = [
            int(v) for v in row[1:]
            if v is not None and lo <= int(v) <= hi
        ]
        registros.append({"concurso": concurso, "data": "", "dezenas": dezenas})
    return cfg, registros, numeros


def _top_por_categoria(key: str) -> Optional[Dict[str, Any]]:
    from analise_estudos.core.combinacoes import auditar_combinacoes

    cfg, registros, numeros = _registros_ranking(key)
    bruto = auditar_combinacoes(
        registros,
        concursos_da_base=numeros,
        dezena_min=int(cfg["dezena_min"]),
        dezena_max=int(cfg["dezena_max"]),
        sorteadas=int(cfg["sorteadas"]),
        modality_key=key,
    )
    por_cat: Dict[str, List[Dict[str, Any]]] = {}
    ordem: List[str] = []
    for cat in bruto.get("categorias") or []:
        bloco = (bruto.get("rankings") or {}).get(str(cat["k"])) or {}
        linhas = (bloco.get("mais") or [])[:3]
        if not linhas:
            continue
        nome = cat["nome"]
        ordem.append(nome)
        por_cat[nome] = [
            {
                "combinacao": row.get("combinacao") or "",
                "vezes": int(row.get("ocorrencias") or 0),
            }
            for row in linhas
        ]
    if not por_cat:
        return None
    return {
        "nome": cfg["nome"],
        "ordem": ordem,
        "por_cat": por_cat,
        **_tema_vars(key),
    }


def _grade_ranking(chaves: Sequence[str], por_jogo: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Uma faixa por linha. Modalidade sem essa faixa fica com a célula vazia."""
    ordem: List[str] = []
    vistas = set()
    for key in chaves:
        jogo = por_jogo.get(key)
        if not jogo:
            continue
        for nome in jogo["ordem"]:
            if nome not in vistas:
                vistas.add(nome)
                ordem.append(nome)
    colunas = [
        {"nome": por_jogo[key]["nome"], "cor": por_jogo[key]["cor"]}
        for key in chaves
        if key in por_jogo
    ]
    linhas: List[Dict[str, Any]] = []
    for nome in ordem:
        celulas = []
        tem = False
        for key in chaves:
            if key not in por_jogo:
                continue
            itens = por_jogo[key]["por_cat"].get(nome) or []
            celulas.append(itens)
            if itens:
                tem = True
        if tem:
            linhas.append({
                "categoria": nome,
                "faixa": len(linhas) % 2 == 1,
                "celulas": celulas,
            })
    return {"colunas": colunas, "linhas": linhas}


def tabela_ranking() -> Dict[str, Any]:
    """Top 3 mais frequentes. Jogos curtos numa grade, Lotofácil e Lotomania noutra.

    Mesma conta da aba Combinações em Análises Gerais. Super Sete fica de fora.
    """
    sig = _assinatura_ranking()
    if _RANK_CACHE["sig"] == sig and _RANK_CACHE["blocos"] is not None:
        return _RANK_CACHE["blocos"]

    por_jogo: Dict[str, Dict[str, Any]] = {}
    for key in _ORDEM:
        if key == "supersete":
            continue
        try:
            jogo = _top_por_categoria(key)
        except Exception:
            continue
        if jogo:
            por_jogo[key] = jogo
    blocos = {
        "pequenas": _grade_ranking(_RANK_PEQUENAS, por_jogo),
        "grandes": _grade_ranking(_RANK_GRANDES, por_jogo),
    }
    _RANK_CACHE["sig"] = sig
    _RANK_CACHE["blocos"] = blocos
    return blocos


_INFO_CACHE: Dict[str, Any] = {"sig": None, "blocos": None}


def _qtd_sequencias(ordenadas: Sequence[int]) -> int:
    n = 0
    i = 0
    while i < len(ordenadas):
        j = i
        while j + 1 < len(ordenadas) and ordenadas[j + 1] - ordenadas[j] == 1:
            j += 1
        if j > i:
            n += 1
        i = j + 1
    return n


def _qtd_finais_iguais(ordenadas: Sequence[int]) -> int:
    fins: Dict[int, int] = {}
    for d in ordenadas:
        unidade = int(d) % 10
        fins[unidade] = fins.get(unidade, 0) + 1
    return sum(1 for c in fins.values() if c >= 2)


def _pct1(qtd: int, total: int) -> str:
    if not total:
        return "—"
    return f"{100.0 * qtd / total:.1f}%"


def _assinatura_info() -> Tuple[Any, ...]:
    partes = []
    for key in _ORDEM:
        caminho = _spec_fonte(key)["db"]
        try:
            st = os.stat(caminho)
            partes.append((key, st.st_mtime_ns, st.st_size))
        except OSError:
            partes.append((key, 0, 0))
    return tuple(partes)


def _info_modalidade(key: str) -> Dict[str, Any]:
    """Perfil mais frequente do histórico, no mesmo recorte do ranking."""
    from analise_gaps_ciclo.core import gaps_de
    from analise_inteligentes_diadesorte.diagonais_volante import diagonais_na_aposta, padrao_de

    cfg, registros, _nums = _registros_ranking(key)
    n_esp = int(cfg["sorteadas"])
    dmin, dmax = int(cfg["dezena_min"]), int(cfg["dezena_max"])
    cols = int(cfg.get("volante_cols") or 10)
    gaps_c: Counter = Counter()
    pad_c: Counter = Counter()
    pi_c: Counter = Counter()
    seq_c: Counter = Counter()
    fin_c: Counter = Counter()
    somas: List[int] = []
    n = 0
    n_diag = 0
    n_seq = 0
    n_fin = 0
    diag_ok = True
    for reg in registros:
        dz = [int(x) for x in reg["dezenas"]]
        if len(dz) != n_esp:
            continue
        ordenadas = sorted(dz)
        n += 1
        if key == "supersete":
            gaps = [ordenadas[i] - ordenadas[i - 1] for i in range(1, len(ordenadas))]
            padrao = " ".join(str(x) for x in ordenadas)
        else:
            gaps = gaps_de(ordenadas)
            padrao = padrao_de(ordenadas)
        gaps_c[" ".join(f"{g:02d}" for g in gaps)] += 1
        pad_c[padrao] += 1
        pares = sum(1 for x in ordenadas if x % 2 == 0)
        pi_c[f"{pares}P / {n_esp - pares}I"] += 1
        somas.append(sum(ordenadas))
        qtd_seq = _qtd_sequencias(ordenadas)
        seq_c[qtd_seq] += 1
        if qtd_seq:
            n_seq += 1
        qtd_fin = _qtd_finais_iguais(ordenadas)
        fin_c[qtd_fin] += 1
        if qtd_fin:
            n_fin += 1
        if diag_ok:
            try:
                if diagonais_na_aposta(ordenadas, dmin=dmin, dmax=dmax, cols=cols):
                    n_diag += 1
            except Exception:
                diag_ok = False
    if not n:
        vazio = "—"
        linhas = [
            ("Gaps", vazio),
            ("Padrão", vazio),
            ("Soma", vazio),
            ("Pares e Impares", vazio),
            ("Diagonais", vazio),
            ("Finais iguais", vazio),
            ("Sequências", vazio),
        ]
    else:
        ss = sorted(somas)
        p20 = ss[int(0.20 * (n - 1))]
        p80 = ss[int(0.80 * (n - 1))]
        linhas = [
            ("Gaps", gaps_c.most_common(1)[0][0]),
            ("Padrão", pad_c.most_common(1)[0][0]),
            ("Soma", f"{p20}-{p80}"),
            ("Pares e Impares", pi_c.most_common(1)[0][0]),
            ("Diagonais", _pct1(n_diag, n) if diag_ok else "—"),
            ("Finais iguais", f"{fin_c.most_common(1)[0][0]} / {_pct1(n_fin, n)}"),
            ("Sequências", f"{seq_c.most_common(1)[0][0]} / {_pct1(n_seq, n)}"),
        ]
    return {
        "nome": cfg["nome"],
        "linhas": [{"rotulo": rotulo, "valor": valor} for rotulo, valor in linhas],
        **_tema_vars(key),
    }


def tabela_informacoes() -> List[Dict[str, Any]]:
    """Uma ficha por modalidade: gaps, padrão, soma, pares, diagonais, finais e sequências."""
    sig = _assinatura_info()
    if _INFO_CACHE["sig"] == sig and _INFO_CACHE["blocos"] is not None:
        return _INFO_CACHE["blocos"]
    blocos: List[Dict[str, Any]] = []
    for key in _ORDEM:
        try:
            blocos.append(_info_modalidade(key))
        except Exception:
            continue
    _INFO_CACHE["sig"] = sig
    _INFO_CACHE["blocos"] = blocos
    return blocos


# titulo, caminho, chave. Ausências conferidas nos servidores locais.
_GERADORES: Tuple[Tuple[str, str, str], ...] = (
    ("Comportamento", "/geradores-elite/comportamento-apostas/", "comportamento"),
    ("Repetição", "/geradores-elite/repeticao-apostas/", "repeticao"),
    ("Sniper", "/geradores-elite/apostas-inteligentes/", "sniper"),
    ("Ciclo", "/geradores-elite/ciclo-apostas/", "ciclo"),
    ("Estatísticas", "/geradores-elite/estatisticas-ciclo/", "estatisticas"),
    ("Gaps e Régua", "/geradores-elite/gaps-ciclo-apostas/", "gaps"),
    ("Resumo Geral", "/geradores-elite/resumo-geral-apostas/", "resumo"),
    ("Por Posição", "/geradores-elite/gerador-por-posicao/", "posicao"),
    ("Concentração", "/geradores-elite/gerador-concentracao/", "concentracao"),
    ("Escolha/Tubular", "/geradores-elite/escolha-tubular-apostas/", "tubular"),
    ("Engine Final", "/geradores-elite/engine-final/", "engine"),
    ("Pro / GC", "/geradores-elite/gerador-gc/", "gc"),
    ("Elite", "/geradores-elite/gerador-elite/", "elite"),
    ("Dígitos", "/geradores-elite/gerador-digitos-inteligente/", "digitos"),
    ("Construtor", "/geradores-elite/construtor-construcoes/", "construtor"),
)
_GERADOR_FORA = {
    "repeticao": frozenset({"lotofacil"}),
    "ciclo": frozenset({"supersete"}),
    "estatisticas": frozenset({"supersete"}),
    "resumo": frozenset({
        "megasena", "quina", "maismilionaria", "lotofacil",
        "lotomania", "duplasena", "timemania", "supersete",
    }),
    "concentracao": frozenset({"maismilionaria", "duplasena"}),
    "tubular": frozenset({"supersete"}),
}


def tabela_geradores() -> List[Dict[str, Any]]:
    """Geradores que abrem em cada modalidade, com o link do servidor local."""
    linhas: List[Dict[str, Any]] = []
    for key in _ORDEM:
        fonte = _spec_fonte(key)
        base = f"http://localhost:{fonte['porta']}"
        fora = set()
        for codigo, chaves in _GERADOR_FORA.items():
            if key in chaves:
                fora.add(codigo)
        itens = []
        for titulo, path, codigo in _GERADORES:
            if codigo in fora:
                itens.append({"titulo": titulo, "href": None})
            else:
                itens.append({"titulo": titulo, "href": base + path})
        linhas.append({
            "nome": fonte["nome"],
            "quantidade": sum(1 for item in itens if item["href"]),
            "itens": itens,
            **_tema_vars(key),
        })
    return linhas


def _spec_fonte(key: str) -> Dict[str, Any]:
    """Caminho do banco, tabela e colunas das dezenas de cada modalidade."""
    from ciclo_cobertura.specs import get_ciclo_spec
    from configuracoes.config import MODALITIES

    pastas = {
        "diadesorte": "AnalisePorPosicao--DiaDeSorte-Only",
        "megasena": "AnalisePorPosicao-MegaSena-Only",
        "quina": "AnalisePorPosicao-Quina-Only",
        "maismilionaria": "AnalisePorPosicao-MaisMilionaria-Only",
        "lotofacil": "AnalisePorPosicao-Lotofacil-Only",
        "lotomania": "AnalisePorPosicao-Lotomania-Only",
        "duplasena": "AnalisePorPosicao-DuplaSena-Only",
        "timemania": "AnalisePorPosicao-Timemania-Only",
        "supersete": "AnalisePorPosicao-SuperSete-Only",
    }
    spec = get_ciclo_spec(key)
    meta = MODALITIES[key]
    if key == "lotofacil":
        cols = [f"posicao_{i}" for i in range(1, 16)]
    elif key == "lotomania":
        cols = [f"d{i:02d}" for i in range(1, 21)]
    elif key == "duplasena":
        cols = [f"s1_d{i}" for i in range(1, 7)] + [f"s2_d{i}" for i in range(1, 7)]
    elif key == "timemania":
        cols = [f"d{i}" for i in range(1, 11)]
    elif key == "supersete":
        cols = [f"coluna_{i}" for i in range(1, 8)]
    else:
        cols = [f"d{i}" for i in range(1, spec.sorteadas + 1)]
    pasta = pastas[key]
    return {
        "key": key,
        "nome": meta["nome"],
        "porta": int(meta["porta"]),
        "db": os.path.join(_RAIZ, pasta, "instance", f"{key}.db"),
        "tabela": f"sorteio_{key}",
        "cols": cols,
        "lo": spec.dezena_min,
        "hi": spec.dezena_max,
        "universo": spec.universo_size,
        "ciclo": bool(spec.enabled and spec.motor == "conjunto"),
        "sorteios_dobro": key == "duplasena",
    }


def _tinta(cor: str) -> str:
    h = cor.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    luz = (0.299 * r + 0.587 * g + 0.114 * b) / 255
    return "#1a1a1a" if luz > 0.52 else "#ffffff"


def _tema_vars(key: str) -> Dict[str, str]:
    try:
        from configuracoes.temas_modalidade import get_tema

        tema = get_tema(key)
    except Exception:
        tema = {"primary": "#6b6256", "primary_dark": "#3d3832", "bg": "#f7f5f2"}
    return {
        "cor": tema["primary"],
        "cor_ciclo": tema["primary_dark"],
        "cor_suave": tema.get("bg") or "#f7f5f2",
        "tinta": _tinta(tema["primary"]),
        "tinta_ciclo": _tinta(tema["primary_dark"]),
    }


def _milhar(n: int) -> str:
    return f"{int(n):,}".replace(",", ".")


def _preco(key: str) -> str:
    from configuracoes.config import MODALITIES
    from configuracoes.fmt_utils import fmt_moeda

    try:
        from configuracoes.settings_service import obter_preco_simples

        valor = obter_preco_simples(key)
    except Exception:
        valor = float(MODALITIES[key]["preco_simples_default"])
    return fmt_moeda(valor)


def _ler_sorteios(fonte: Dict[str, Any]) -> Tuple[int, int, List[dict]]:
    if not os.path.isfile(fonte["db"]):
        raise FileNotFoundError(fonte["db"])
    cols = fonte["cols"]
    sql = "SELECT concurso, " + ", ".join(cols) + f" FROM {fonte['tabela']} ORDER BY concurso ASC"
    con = sqlite3.connect(f"file:{fonte['db']}?mode=ro", uri=True)
    try:
        rows = con.execute(sql).fetchall()
    finally:
        con.close()
    lo, hi = fonte["lo"], fonte["hi"]
    sorteios: List[dict] = []
    ultimo = 0
    for row in rows:
        concurso = int(row[0])
        ultimo = concurso
        dezenas = []
        vistos = set()
        for valor in row[1:]:
            if valor is None:
                continue
            n = int(valor)
            if lo <= n <= hi and n not in vistos:
                vistos.add(n)
                dezenas.append(n)
        if dezenas:
            sorteios.append({"concurso": concurso, "data": "", "dezenas": dezenas})
    return len(rows), ultimo, sorteios


def _links(porta: int) -> List[Dict[str, str]]:
    base = f"http://localhost:{porta}"
    return [
        {"titulo": "Comparar Concursos", "href": f"{base}/analise/comparar-concursos/"},
        {
            "titulo": "Comparar Apostas",
            "href": f"{base}/geradores-elite/comparador-apostas/",
        },
    ]


def _cards_identidade(fonte: Dict[str, Any], total: int, ultimo: int) -> List[Dict[str, str]]:
    key = fonte["key"]
    rotulo_ultimo = "Último" if key in _ULTIMO_CURTO else "Último Concurso"
    cards = [
        {"valor": _milhar(total), "rotulo": "Concursos", "tom": "ouro"},
        {"valor": f"#{ultimo}" if ultimo else "—", "rotulo": rotulo_ultimo, "tom": "ouro"},
    ]
    if fonte["sorteios_dobro"]:
        cards.append({
            "valor": _milhar(total * 2),
            "rotulo": "Total de Sorteios",
            "tom": "verde",
        })
    cards.extend(dict(c) for c in _FIXOS.get(key, []))
    cards.append({"valor": _preco(key), "rotulo": "Aposta simples", "tom": "verde"})
    return cards


def _ciclo_local(fonte: Dict[str, Any], sorteios: Sequence[dict]) -> Optional[dict]:
    """Mesma regra do ciclo oficial: fecha quando o universo inteiro já saiu."""
    if not sorteios:
        return None
    alvo = int(fonte["universo"])
    todas = set(range(int(fonte["lo"]), int(fonte["hi"]) + 1))
    numero = 1
    saidas: set = set()
    inicio = None
    qtd = 0
    ultimo = None
    fechado = None
    for sorteio in sorteios:
        dezenas = {int(x) for x in sorteio["dezenas"]}
        if inicio is None:
            inicio = sorteio["concurso"]
        saidas.update(dezenas)
        qtd += 1
        ultimo = sorteio["concurso"]
        if len(saidas) >= alvo:
            fechado = {
                "numero_ciclo": numero,
                "quantidade_concursos": qtd,
                "dezenas_saidas": sorted(saidas),
                "concurso_atual": ultimo,
                "em_andamento": False,
            }
            numero += 1
            saidas = set()
            inicio = None
            qtd = 0
    if qtd > 0:
        atual = {
            "numero_ciclo": numero,
            "quantidade_concursos": qtd,
            "dezenas_saidas": sorted(saidas),
            "concurso_atual": ultimo,
            "em_andamento": True,
        }
    else:
        atual = fechado
    if not atual:
        return None
    saidas_set = set(atual["dezenas_saidas"])
    pendentes = sorted(todas - saidas_set)
    atual["universo"] = alvo
    atual["total_dezenas_saidas"] = len(saidas_set)
    atual["dezenas_pendentes"] = pendentes
    return atual


def _indicadas(key: str, sorteios: Sequence[dict], ciclo: dict) -> List[int]:
    """Top 3 do mesmo placar de dezenas do ciclo, só entre as pendentes."""
    import ciclo_cobertura.inteligencia_service as intel

    pendentes = [int(n) for n in ciclo.get("dezenas_pendentes") or []]

    def _carregar(_modality_key: str = key):
        return list(sorteios)

    with _CICLO_LOCK:
        antigo = intel.carregar_sorteios_asc
        intel.carregar_sorteios_asc = _carregar
        try:
            scores = intel.CicloInteligenciaService._scores_dezenas(ciclo, pendentes, key)
        except Exception:
            scores = []
        finally:
            intel.carregar_sorteios_asc = antigo
    top = [int(s["dezena"]) for s in scores if s.get("pendente")]
    if not top:
        top = pendentes
    return top[:3]


def _vazio(nome: str, key: str, erro: str) -> Dict[str, Any]:
    bloco = {
        "sucesso": False,
        "nome": nome,
        "modality_key": key,
        "cards_modalidade": [],
        "cards_ciclo": [],
        "pendentes": [],
        "n_pendentes": 0,
        "links": [],
        "erro": erro,
    }
    bloco.update(_tema_vars(key))
    return bloco


def montar_bloco(modality_key: str) -> Dict[str, Any]:
    fonte = _spec_fonte(modality_key)
    total, ultimo, sorteios = _ler_sorteios(fonte)
    bloco: Dict[str, Any] = {
        "sucesso": True,
        "nome": fonte["nome"],
        "modality_key": fonte["key"],
        "cards_modalidade": _cards_identidade(fonte, total, ultimo),
        "cards_ciclo": [],
        "pendentes": [],
        "n_pendentes": 0,
        "links": _links(fonte["porta"]),
        "erro": None,
    }
    bloco.update(_tema_vars(fonte["key"]))
    if not fonte["ciclo"]:
        bloco["erro"] = (
            "Super Sete sorteia um dígito por coluna. Não há ciclo único de dezenas."
        )
        return bloco
    if not sorteios:
        bloco["sucesso"] = False
        bloco["erro"] = "Nenhum sorteio encontrado neste banco."
        return bloco

    ciclo = _ciclo_local(fonte, sorteios)
    indicadas = _indicadas(fonte["key"], sorteios, ciclo) if ciclo else []
    if not ciclo:
        bloco["sucesso"] = False
        bloco["erro"] = "Nenhum ciclo encontrado."
        return bloco

    universo = int(ciclo.get("universo") or fonte["universo"])
    saidas = int(ciclo.get("total_dezenas_saidas") or 0)
    pendentes = [int(x) for x in (ciclo.get("dezenas_pendentes") or [])]
    bloco["n_pendentes"] = len(pendentes)
    bloco["cards_ciclo"] = [
        {"valor": f"#{ciclo.get('numero_ciclo')}", "rotulo": "Ciclo Atual", "tom": "azul"},
        {"valor": str(ciclo.get("quantidade_concursos") or 0), "rotulo": "Concursos no Ciclo", "tom": "azul"},
        {"valor": f"{saidas}/{universo}", "rotulo": "Dezenas Saídas", "tom": "verde"},
        {"valor": str(len(pendentes)), "rotulo": "Dezenas Pendentes", "tom": "verde"},
    ]
    faltam = set(pendentes)
    ranks: Dict[int, int] = {}
    for n in indicadas:
        if n in faltam and n not in ranks:
            ranks[n] = len(ranks) + 1
        if len(ranks) == 3:
            break
    bloco["pendentes"] = [
        {"txt": str(n).zfill(2), "rank": ranks.get(n)}
        for n in pendentes
    ]
    return bloco


def montar_blocos(modality_keys: Optional[Sequence[str]] = None) -> List[Dict[str, Any]]:
    blocos = []
    for key in modality_keys or _ORDEM:
        try:
            blocos.append(montar_bloco(key))
        except Exception as exc:
            blocos.append(_vazio(key, key, str(exc)))
    return blocos


def montar_todos() -> List[Dict[str, Any]]:
    return montar_blocos(_ORDEM)
