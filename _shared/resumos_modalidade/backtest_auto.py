# -*- coding: utf-8 -*-
"""Geradores automáticos: gera com o histórico atual e compara um intervalo.

Não altera os geradores manuais. A geração enxerga o banco inteiro.
A comparação usa só os concursos entre o início e o fim.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sqlite3
import threading
import uuid
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Sequence

from resumos_modalidade.service import (
    _GERADORES, _GERADOR_FORA, _ORDEM, _spec_fonte, _tema_vars,
)


def _modalities() -> Dict[str, dict]:
    caminho = os.path.abspath(os.path.join(
        os.path.dirname(__file__), "..", "geradores_elite", "modality_config.py",
    ))
    spec = importlib.util.spec_from_file_location("bt_modality_config", caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo.MODALITIES


MODALITIES = _modalities()

AVISO_HISTORICO = (
    "A geração usa o histórico completo gravado agora, inclusive concursos "
    "posteriores ao intervalo. A comparação usa somente os concursos do "
    "intervalo. Não é um teste cego concurso a concurso. "
    "Desempenho passado não indica resultado futuro."
)

_PISO = {
    "diadesorte": 4,
    "megasena": 4,
    "quina": 2,
    "lotofacil": 11,
    "timemania": 3,
    "duplasena": 3,
    "maismilionaria": 2,
    "supersete": 3,
}

_JOBS: Dict[str, Dict[str, Any]] = {}
_LOCK = threading.Lock()


def meta_interface() -> List[Dict[str, Any]]:
    linhas = []
    for key in _ORDEM:
        cfg = MODALITIES[key]
        fonte = _spec_fonte(key)
        fora = {codigo for codigo, chaves in _GERADOR_FORA.items() if key in chaves}
        geradores = [
            {"codigo": codigo, "titulo": titulo}
            for titulo, _path, codigo in _GERADORES
            if codigo not in fora
        ]
        linhas.append({
            "key": key,
            "nome": fonte["nome"],
            "porta": fonte["porta"],
            "dezenas_min": int(cfg["pick_min"]),
            "dezenas_max": int(cfg["pick_max"]),
            "dezenas_padrao": int(cfg["pick_default"]),
            "premio_maximo": int(cfg["sorteadas"]),
            "faixas": list(faixas_premio(key)),
            "cor": _tema_vars(key)["cor"],
            "geradores": geradores,
        })
    return linhas


def _conexao(key: str) -> sqlite3.Connection:
    fonte = _spec_fonte(key)
    caminho = os.path.join(os.path.dirname(fonte["db"]), "geradores_backtest.db")
    con = sqlite3.connect(caminho, timeout=30)
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS execucao (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id TEXT,
            modality TEXT NOT NULL,
            inicio INTEGER NOT NULL,
            fim INTEGER NOT NULL,
            quantidade INTEGER NOT NULL,
            dezenas INTEGER NOT NULL,
            geradores TEXT NOT NULL,
            status TEXT NOT NULL,
            aviso TEXT,
            criado TEXT NOT NULL,
            concursos_avaliados INTEGER,
            concursos_ausentes INTEGER
        )
        """
    )
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS resultado (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            execucao_id INTEGER NOT NULL,
            codigo TEXT NOT NULL,
            titulo TEXT NOT NULL,
            apostas INTEGER NOT NULL,
            media REAL,
            melhor INTEGER,
            premio_taxa REAL,
            faixa_alta_taxa REAL,
            hist TEXT,
            erro TEXT,
            posicao INTEGER
        )
        """
    )
    existentes = {row[1] for row in con.execute("PRAGMA table_info(resultado)")}
    for nome, tipo in (
        ("qtd_dezenas", "TEXT"),
        ("premio_data", "TEXT"),
        ("premio_concurso", "INTEGER"),
    ):
        if nome not in existentes:
            con.execute(f"ALTER TABLE resultado ADD COLUMN {nome} {tipo}")
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS jogo (
            execucao_id INTEGER NOT NULL,
            codigo TEXT NOT NULL,
            ordem INTEGER NOT NULL,
            dezenas TEXT NOT NULL
        )
        """
    )
    return con


def _ultimo_concurso(key: str) -> int:
    fonte = _spec_fonte(key)
    con = sqlite3.connect(f"file:{fonte['db']}?mode=ro", uri=True)
    try:
        row = con.execute(f"SELECT MAX(concurso) FROM {fonte['tabela']}").fetchone()
    finally:
        con.close()
    return int(row[0] or 0)


def carregar_intervalo(key: str, inicio: int, fim: int) -> Dict[str, Any]:
    fonte = _spec_fonte(key)
    tabela = fonte["tabela"]
    con = sqlite3.connect(f"file:{fonte['db']}?mode=ro", uri=True)
    try:
        if key == "duplasena":
            cols = [f"s1_d{i}" for i in range(1, 7)] + [f"s2_d{i}" for i in range(1, 7)]
            sql = (
                "SELECT concurso, data, " + ", ".join(cols)
                + f" FROM {tabela} WHERE concurso BETWEEN ? AND ? ORDER BY concurso"
            )
            bruto = con.execute(sql, (inicio, fim)).fetchall()
            linhas = []
            for row in bruto:
                s1 = [int(n) for n in row[2:8]]
                s2 = [int(n) for n in row[8:14]]
                linhas.append({
                    "concurso": int(row[0]),
                    "data": row[1] or "",
                    "s1": s1,
                    "s2": s2,
                })
            tipo = "dupla"
        elif key == "supersete":
            cols = fonte["cols"]
            sql = (
                "SELECT concurso, data, " + ", ".join(cols)
                + f" FROM {tabela} WHERE concurso BETWEEN ? AND ? ORDER BY concurso"
            )
            bruto = con.execute(sql, (inicio, fim)).fetchall()
            linhas = [
                {
                    "concurso": int(row[0]),
                    "data": row[1] or "",
                    "colunas": [int(n) for n in row[2:]],
                }
                for row in bruto
            ]
            tipo = "colunas"
        else:
            cols = fonte["cols"]
            lo, hi = int(fonte["lo"]), int(fonte["hi"])
            sql = (
                "SELECT concurso, data, " + ", ".join(cols)
                + f" FROM {tabela} WHERE concurso BETWEEN ? AND ? ORDER BY concurso"
            )
            bruto = con.execute(sql, (inicio, fim)).fetchall()
            linhas = []
            for row in bruto:
                vistos = []
                ja = set()
                for valor in row[2:]:
                    if valor is None:
                        continue
                    n = int(valor)
                    if lo <= n <= hi and n not in ja:
                        ja.add(n)
                        vistos.append(n)
                if vistos:
                    linhas.append({
                        "concurso": int(row[0]),
                        "data": row[1] or "",
                        "dezenas": set(vistos),
                    })
            tipo = "conjunto"
    finally:
        con.close()
    presentes = {item["concurso"] for item in linhas}
    ausentes = [n for n in range(inicio, fim + 1) if n not in presentes]
    return {"tipo": tipo, "linhas": linhas, "ausentes": ausentes}


def faixas_premio(key: str) -> tuple:
    """Faixas premiadas da modalidade, da mais alta para a mais baixa.

    A Lotomania inclui o 0, que também premia. O peso desse 0 no score é zero.
    """
    if key == "lotomania":
        return (20, 19, 18, 17, 16, 15, 0)
    teto = int(MODALITIES[key]["sorteadas"])
    piso = int(_PISO[key])
    return tuple(range(teto, piso - 1, -1))


def _premiou(key: str, acertos: int) -> bool:
    if key == "lotomania":
        return acertos == 0 or acertos >= 15
    return acertos >= _PISO[key]


def _acertos_de(tipo: str, aposta: Sequence[int], linha: dict) -> int:
    if tipo == "colunas":
        cols = linha["colunas"]
        return sum(1 for i, n in enumerate(aposta) if i < len(cols) and int(n) == cols[i])
    if tipo == "dupla":
        jogo = set(int(n) for n in aposta)
        return max(len(jogo & set(linha["s1"])), len(jogo & set(linha["s2"])))
    return len(set(int(n) for n in aposta) & linha["dezenas"])


def avaliar(key: str, apostas: Sequence[dict], inicio: int, fim: int, cancelar: Callable[[], bool]) -> Dict[str, Any]:
    bloco = carregar_intervalo(key, inicio, fim)
    linhas = bloco["linhas"]
    if not linhas:
        raise RuntimeError("Nenhum concurso encontrado nesse intervalo.")
    jogos = [list(item["dezenas"]) for item in apostas]
    hist: Dict[int, int] = {}
    soma = 0
    melhor = -1
    premios = 0
    pares = 0
    teto = 0
    premio_concurso = None
    premio_data = ""
    for linha in linhas:
        if cancelar():
            raise RuntimeError("Execução interrompida.")
        for jogo in jogos:
            ac = _acertos_de(bloco["tipo"], jogo, linha)
            hist[ac] = hist.get(ac, 0) + 1
            soma += ac
            if ac > melhor or (
                ac == melhor and int(linha["concurso"]) > int(premio_concurso or 0)
            ):
                melhor = ac
                premio_concurso = int(linha["concurso"])
                premio_data = str(linha.get("data") or "")
            if _premiou(key, ac):
                premios += 1
            pares += 1
            if ac > teto:
                teto = ac
    if melhor < 0:
        melhor = 0
    faixa_alta = hist.get(teto, 0) if pares else 0
    return {
        "apostas": len(jogos),
        "premio_data": premio_data,
        "premio_concurso": premio_concurso,
        "concursos": len(linhas),
        "ausentes": len(bloco["ausentes"]),
        "ausentes_amostra": bloco["ausentes"][:12],
        "media": round(soma / pares, 4) if pares else 0,
        "melhor": melhor,
        "premio_taxa": round(premios / pares, 6) if pares else 0,
        "faixa_alta_taxa": round(faixa_alta / pares, 6) if pares else 0,
        "hist": hist,
    }


def _numeros_de(item: Any) -> Optional[List[int]]:
    if isinstance(item, dict):
        bruto = (
            item.get("dezenas")
            or item.get("dezenas_ordem")
            or item.get("jogo")
            or item.get("numeros")
            or item.get("nums")
        )
    elif isinstance(item, (list, tuple)):
        bruto = item
    else:
        bruto = None
    if not bruto:
        return None
    try:
        return [int(n) for n in bruto]
    except (TypeError, ValueError):
        return None


def _extrair(payload: Any) -> List[dict]:
    erro = None
    if isinstance(payload, dict) and payload.get("sucesso") is False:
        erro = str(payload.get("erro") or "O gerador recusou a geração.")
    elif isinstance(payload, dict) and payload.get("ok") is False:
        erro = str(payload.get("erro") or "O gerador recusou a geração.")
    bruto = None
    if isinstance(payload, dict):
        for chave in ("apostas", "jogos", "linhas"):
            if payload.get(chave):
                bruto = payload[chave]
                break
    elif isinstance(payload, list):
        bruto = payload
    saida: List[dict] = []
    vistos = set()

    def guardar(nums: Optional[List[int]]) -> None:
        if not nums:
            return
        chave = tuple(nums)
        if chave in vistos:
            return
        vistos.add(chave)
        saida.append({"dezenas": nums})

    for item in bruto or []:
        guardar(_numeros_de(item))
    if isinstance(payload, dict):
        detalhe = ((payload.get("validacao_global") or {}).get("rejeitadas_detalhe") or [])
        for rec in detalhe:
            if isinstance(rec, dict):
                guardar(_numeros_de(rec.get("dezenas") if rec.get("dezenas") is not None else rec.get("item")))
    if not saida and erro:
        raise RuntimeError(erro)
    return saida


def _juntar(chamar: Callable[[int, int], Any], quantidade: int) -> List[dict]:
    juntos: List[dict] = []
    vistos = set()
    ultimo: Any = None
    for salt in range(8):
        if len(juntos) >= quantidade:
            break
        falta = quantidade - len(juntos)
        ultimo = chamar(falta, salt)
        novos = _extrair(ultimo)
        entrou = 0
        for ap in novos:
            chave = tuple(ap["dezenas"])
            if chave in vistos:
                continue
            vistos.add(chave)
            juntos.append(ap)
            entrou += 1
            if len(juntos) >= quantidade:
                break
        if entrou == 0:
            break
    if not juntos:
        erro = ""
        if isinstance(ultimo, dict):
            erro = str(ultimo.get("erro") or "")
        raise RuntimeError(erro or "Nenhuma aposta válida.")
    return juntos


def _produzir(codigo: str, key: str, quantidade: int, dezenas: int) -> List[dict]:
    cfg = MODALITIES[key]

    def ciclo(falta: int, salt: int):
        from ciclo_cobertura.gerador import gerar_apostas_ciclo
        return gerar_apostas_ciclo(key, quantidade=falta, pick=dezenas, seed=salt + 1)

    def engine(falta: int, _salt: int):
        from geradores_elite.engine_final_core import gerar_apostas
        return gerar_apostas(key, falta, qtd_dezenas=dezenas)

    def gaps(falta: int, _salt: int):
        from analise_gaps_ciclo.gerador import gerar_apostas
        return gerar_apostas(key, quantidade=falta)

    def tubular(falta: int, salt: int):
        from gerador_escolha_tubular.service import gerar_apostas
        return gerar_apostas(key, quantidade=falta, pick=dezenas, seed=salt + 1)

    def estatisticas(falta: int, _salt: int):
        from geradores_elite.estatisticas_ciclo.service import gerar_apostas_estatisticas_ciclo
        return gerar_apostas_estatisticas_ciclo(key, quantidade=falta)

    def comportamento(falta: int, _salt: int):
        from geradores_elite.inteligente import get_comportamento_service
        svc = get_comportamento_service(key)
        if svc is None:
            raise RuntimeError("Comportamento indisponível.")
        ui = svc.ui_config()
        return svc.gerar(
            quantidade=falta,
            perfil="equilibrado",
            modo_geracao="automatico",
            modo_motor="perfil_sorteio",
            dezenas_por_jogo=dezenas,
            janela=int(ui.get("janela_default", 10)),
            regras_manuais={},
            base_estatistica="geral",
        )

    def sniper(falta: int, _salt: int):
        from geradores_elite.inteligente import get_inteligente_service
        svc = get_inteligente_service(key)
        if svc is None:
            raise RuntimeError("Sniper indisponível.")
        kwargs = {
            "quantidade": falta,
            "perfil": "equilibrado",
            "modo_geracao": "automatico",
            "regras_manuais": {},
            "usar_ultimo_par_chk": True,
        }
        if key != "supersete":
            kwargs["dezenas_por_jogo"] = dezenas
        return svc.gerar(**kwargs)

    def repeticao(falta: int, _salt: int):
        from analise_repeticao.repeticao_service import RepeticaoConcursosService
        return RepeticaoConcursosService(key).gerar_apostas(
            quantidade=falta,
            dezenas_por_jogo=dezenas,
        )

    def posicao(falta: int, _salt: int):
        from posicao_analise.service_factory import make_service
        return make_service(key).gerar_apostas(quantidade=falta)

    def concentracao(falta: int, _salt: int):
        from concentracao_acertos.service import ConcentracaoAcertosService
        from concentracao_acertos.specs import get_concentracao_config
        estrategia = get_concentracao_config(key).get("estrategia_padrao") or "A"
        return ConcentracaoAcertosService(key).gerar(estrategia, quantidade=falta)

    def resumo(falta: int, _salt: int):
        from resumo_modalidade.gerador_menu import criterios_para_tela, gerar_resumo_geral
        tela = criterios_para_tela(key)
        nomes = [
            item["criterio"]
            for item in (tela.get("criterios") or [])
            if item.get("papel") in ("corte", "ponto")
        ]
        return gerar_resumo_geral(key, nomes[:4] or nomes, falta, dezenas)

    def construtor(falta: int, salt: int):
        from geradores_elite.construtor.construcoes_core import gerar_construcao
        pool = list(range(int(cfg["dezena_min"]), int(cfg["dezena_max"]) + 1))
        return gerar_construcao(pool, dezenas, "automatica", seed=salt + 1, quantidade=falta)

    def _digitos(falta: int, salt: int, modo: str):
        from analise_inteligentes_diadesorte.service import make_inteligentes_service
        svc = make_inteligentes_service(key)
        concurso = _ultimo_concurso(key)
        if modo == "elite":
            return svc.gerar_elite(6, qtd_jogos=falta, seed=salt + 1, concurso=concurso)
        if modo == "digitos":
            return svc.gerar_elite(4, qtd_jogos=falta, seed=salt + 1, concurso=concurso)
        return svc.gerar_gc([], qtd_jogos=falta, seed=salt + 1, concurso=concurso)

    chamadas = {
        "ciclo": ciclo,
        "engine": engine,
        "gaps": gaps,
        "tubular": tubular,
        "estatisticas": estatisticas,
        "comportamento": comportamento,
        "sniper": sniper,
        "repeticao": repeticao,
        "posicao": posicao,
        "concentracao": concentracao,
        "resumo": resumo,
        "construtor": construtor,
        "digitos": lambda falta, salt: _digitos(falta, salt, "digitos"),
        "gc": lambda falta, salt: _digitos(falta, salt, "gc"),
        "elite": lambda falta, salt: _digitos(falta, salt, "elite"),
    }
    if codigo not in chamadas:
        raise RuntimeError("Gerador sem execução automática.")
    return _juntar(chamadas[codigo], quantidade)


_ORDEM_GERADOR = {codigo: indice for indice, (_titulo, _caminho, codigo) in enumerate(_GERADORES)}


def score_historico(hist: Optional[dict], key: str) -> Dict[str, Any]:
    """Ocorrências de aposta × concurso nas faixas premiadas, e o score ponderado.

    Total soma só essas faixas. Score = soma de (faixa × quantidade).
    Não mistura com a quantidade de apostas nem com o melhor acerto.
    """
    origem = hist or {}
    faixas = faixas_premio(key)
    contagem = [
        int(origem.get(faixa) or origem.get(str(faixa)) or 0)
        for faixa in faixas
    ]
    return {
        "faixas": list(faixas),
        "contagem": contagem,
        "total_faixas": sum(contagem),
        "score": sum(qtd * faixa for qtd, faixa in zip(contagem, faixas)),
    }


def _ordenar(linhas: List[dict], key: Optional[str] = None) -> List[dict]:
    if key in MODALITIES:
        for item in linhas:
            item.update(score_historico(item.get("hist") or {}, key))
        linhas.sort(key=lambda item: tuple(
            [-int(n) for n in (item.get("contagem") or [])]
            + [-int(item.get("score") or 0), item.get("titulo") or ""]
        ))
    else:
        linhas.sort(key=lambda item: _ORDEM_GERADOR.get(item.get("codigo"), 999))
    for pos, item in enumerate(linhas, start=1):
        item["posicao"] = pos
    return linhas


def _gravar(key: str, job: dict, linhas: List[dict], avaliados: int, ausentes: int, status: str) -> int:
    con = _conexao(key)
    try:
        cur = con.execute(
            """
            INSERT INTO execucao (
                job_id, modality, inicio, fim, quantidade, dezenas, geradores,
                status, aviso, criado, concursos_avaliados, concursos_ausentes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job["id"], key, job["inicio"], job["fim"], job["quantidade"],
                job["dezenas"], json.dumps(job["codigos"], ensure_ascii=False),
                status, AVISO_HISTORICO, job["criado"], avaliados, ausentes,
            ),
        )
        execucao_id = int(cur.lastrowid)
        for item in linhas:
            con.execute(
                """
                INSERT INTO resultado (
                    execucao_id, codigo, titulo, apostas, media, melhor,
                    premio_taxa, faixa_alta_taxa, hist, erro, posicao,
                    qtd_dezenas, premio_data, premio_concurso
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    execucao_id, item["codigo"], item["titulo"], item.get("apostas") or 0,
                    item.get("media"), item.get("melhor"), item.get("premio_taxa"),
                    item.get("faixa_alta_taxa"),
                    json.dumps(item.get("hist") or {}, ensure_ascii=False),
                    item.get("erro"), item.get("posicao"),
                    item.get("qtd_dezenas") or "",
                    item.get("premio_data") or "",
                    item.get("premio_concurso"),
                ),
            )
            for ordem, aposta in enumerate(item.get("jogos") or [], start=1):
                con.execute(
                    "INSERT INTO jogo (execucao_id, codigo, ordem, dezenas) VALUES (?, ?, ?, ?)",
                    (execucao_id, item["codigo"], ordem, json.dumps(aposta["dezenas"])),
                )
        con.commit()
        return execucao_id
    finally:
        con.close()


def _rodar(app, job_id: str) -> None:
    with _LOCK:
        job = _JOBS[job_id]
        key = job["modality"]
    titulos = {codigo: titulo for titulo, _path, codigo in _GERADORES}
    linhas = []
    avaliados = 0
    ausentes = 0
    try:
        with app.app_context():
            total = len(job["codigos"])
            for indice, codigo in enumerate(job["codigos"], start=1):
                if job["cancelar"]:
                    break
                with _LOCK:
                    job["gerador"] = titulos.get(codigo, codigo)
                    job["feitos"] = indice - 1
                    job["total"] = total
                item = {"codigo": codigo, "titulo": titulos.get(codigo, codigo), "jogos": []}
                try:
                    jogos = _produzir(codigo, key, job["quantidade"], job["dezenas"])
                    medida = avaliar(
                        key, jogos, job["inicio"], job["fim"], lambda: bool(job["cancelar"]),
                    )
                    item.update(medida)
                    item["qtd_dezenas"] = str(job["dezenas"])
                    item["jogos"] = jogos
                    avaliados = medida["concursos"]
                    ausentes = medida["ausentes"]
                except Exception as exc:
                    item["erro"] = str(exc)
                    item["apostas"] = 0
                    item["qtd_dezenas"] = "0"
                    linhas.append(item)
                    if job["cancelar"]:
                        break
                    continue
                linhas.append(item)
        situacao = "interrompido" if job["cancelar"] else "concluido"
        execucao_id = None
        if linhas:
            _ordenar(linhas, key)
            execucao_id = _gravar(key, job, linhas, avaliados, ausentes, situacao)
        with _LOCK:
            job["status"] = situacao
            job["execucao_id"] = execucao_id
            job["linhas"] = [_publico(item) for item in linhas]
            job["concursos"] = avaliados
            job["ausentes"] = ausentes
            job["feitos"] = len(linhas)
    except Exception as exc:
        with _LOCK:
            job["status"] = "erro"
            job["erro"] = str(exc)


def _publico(item: dict) -> dict:
    return {
        "codigo": item.get("codigo"),
        "titulo": item.get("titulo"),
        "posicao": item.get("posicao"),
        "apostas": item.get("apostas") or 0,
        "qtd_dezenas": item.get("qtd_dezenas") or "",
        "premio_data": item.get("premio_data") or "",
        "premio_concurso": item.get("premio_concurso"),
        "media": item.get("media"),
        "melhor": item.get("melhor"),
        "premio_taxa": item.get("premio_taxa"),
        "faixa_alta_taxa": item.get("faixa_alta_taxa"),
        "hist": item.get("hist") or {},
        "faixas": item.get("faixas") or [],
        "contagem": item.get("contagem") or [],
        "total_faixas": item.get("total_faixas") or 0,
        "score": item.get("score") or 0,
        "erro": item.get("erro"),
    }


def iniciar(key: str, body: dict, app) -> Dict[str, Any]:
    cfg = MODALITIES[key]
    try:
        inicio = int(body.get("inicio"))
        fim = int(body.get("fim"))
        quantidade = int(body.get("quantidade"))
        dezenas = int(body.get("dezenas") or cfg["pick_default"])
    except (TypeError, ValueError):
        return {"sucesso": False, "erro": "Preencha concurso, quantidade e dezenas com números."}
    if inicio < 1 or fim < inicio:
        return {"sucesso": False, "erro": "O concurso final precisa ser maior ou igual ao inicial."}
    ultimo = _ultimo_concurso(key)
    if fim > ultimo:
        return {"sucesso": False, "erro": f"O último concurso no banco é {ultimo}."}
    if not 1 <= quantidade <= 2000:
        return {"sucesso": False, "erro": "A quantidade de apostas fica entre 1 e 2000."}
    dezenas = max(int(cfg["pick_min"]), min(int(cfg["pick_max"]), dezenas))
    fora = {codigo for codigo, chaves in _GERADOR_FORA.items() if key in chaves}
    pedidos = [str(c) for c in (body.get("geradores") or [])]
    codigos = [c for c in pedidos if c not in fora and any(c == item[2] for item in _GERADORES)]
    if not codigos:
        return {"sucesso": False, "erro": "Selecione ao menos um gerador desta modalidade."}
    with _LOCK:
        for job in _JOBS.values():
            if job["modality"] == key and job["status"] == "rodando":
                return {"sucesso": False, "erro": "Já existe um backtesting rodando nesta modalidade."}
        job_id = uuid.uuid4().hex
        _JOBS[job_id] = {
            "id": job_id,
            "modality": key,
            "inicio": inicio,
            "fim": fim,
            "quantidade": quantidade,
            "dezenas": dezenas,
            "codigos": codigos,
            "status": "rodando",
            "cancelar": False,
            "criado": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "gerador": "",
            "feitos": 0,
            "total": len(codigos),
            "erro": "",
            "linhas": [],
        }
    threading.Thread(target=_rodar, args=(app, job_id), daemon=True).start()
    return {"sucesso": True, "job_id": job_id}


def status(job_id: str) -> Dict[str, Any]:
    with _LOCK:
        job = _JOBS.get(job_id)
        if not job:
            return {"sucesso": False, "erro": "Execução não encontrada neste servidor."}
        return {
            "sucesso": True,
            "job_id": job_id,
            "status": job["status"],
            "gerador": job.get("gerador") or "",
            "feitos": job.get("feitos") or 0,
            "total": job.get("total") or 0,
            "erro": job.get("erro") or "",
            "aviso": AVISO_HISTORICO,
            "linhas": job.get("linhas") or [],
            "concursos": job.get("concursos"),
            "ausentes": job.get("ausentes"),
            "dezenas": job.get("dezenas"),
            "execucao_id": job.get("execucao_id"),
            "criado": job.get("criado"),
        }


def cancelar(job_id: str) -> Dict[str, Any]:
    with _LOCK:
        job = _JOBS.get(job_id)
        if not job:
            return {"sucesso": False, "erro": "Execução não encontrada neste servidor."}
        job["cancelar"] = True
    return {"sucesso": True}


def _marcar_melhor(bloco: dict, apostas: Sequence[dict]) -> Dict[str, Any]:
    melhor = -1
    concurso = None
    data = ""
    jogos = [list(item["dezenas"]) for item in apostas]
    for linha in bloco["linhas"]:
        for jogo in jogos:
            ac = _acertos_de(bloco["tipo"], jogo, linha)
            if ac > melhor or (ac == melhor and int(linha["concurso"]) > int(concurso or 0)):
                melhor = ac
                concurso = int(linha["concurso"])
                data = str(linha.get("data") or "")
    return {"melhor": melhor if melhor >= 0 else 0, "premio_concurso": concurso, "premio_data": data}


def _completar_gravado(key: str, execucao_id: int, inicio: int, fim: int, dezenas: int, linhas: List[dict]) -> None:
    escolhida = str(dezenas)
    for linha in linhas:
        linha["qtd_dezenas"] = escolhida if (linha.get("apostas") or 0) else "0"
    faltam = [linha for linha in linhas if linha.get("apostas") and not linha.get("premio_concurso")]
    if not faltam:
        return
    con = _conexao(key)
    try:
        por_codigo: Dict[str, List[dict]] = {}
        for codigo, bruto in con.execute(
            "SELECT codigo, dezenas FROM jogo WHERE execucao_id = ?",
            (execucao_id,),
        ):
            por_codigo.setdefault(codigo, []).append({"dezenas": json.loads(bruto)})
        if not any(por_codigo.get(linha["codigo"]) for linha in faltam):
            return
        bloco = carregar_intervalo(key, inicio, fim)
        for linha in faltam:
            apostas = por_codigo.get(linha["codigo"]) or []
            if not apostas:
                continue
            marca = _marcar_melhor(bloco, apostas)
            linha["premio_concurso"] = marca["premio_concurso"]
            linha["premio_data"] = marca["premio_data"]
            con.execute(
                """
                UPDATE resultado
                SET qtd_dezenas = ?, premio_data = ?, premio_concurso = ?
                WHERE execucao_id = ? AND codigo = ?
                """,
                (escolhida, marca["premio_data"], marca["premio_concurso"], execucao_id, linha["codigo"]),
            )
        con.execute(
            "UPDATE resultado SET qtd_dezenas = ? WHERE execucao_id = ? AND apostas > 0",
            (escolhida, execucao_id),
        )
        con.execute(
            "UPDATE resultado SET qtd_dezenas = '0' WHERE execucao_id = ? AND apostas = 0",
            (execucao_id,),
        )
        con.commit()
    finally:
        con.close()


def _ler_execucao(key: str) -> Optional[dict]:
    try:
        con = _conexao(key)
    except sqlite3.Error:
        return None
    try:
        cab = con.execute(
            """
            SELECT id, inicio, fim, quantidade, dezenas, criado,
                   concursos_avaliados, concursos_ausentes, aviso
            FROM execucao
            WHERE modality = ? AND status IN ('concluido', 'interrompido')
            ORDER BY id DESC LIMIT 1
            """,
            (key,),
        ).fetchone()
        if not cab:
            return None
        rows = con.execute(
            """
            SELECT codigo, titulo, apostas, media, melhor, premio_taxa,
                   faixa_alta_taxa, hist, erro, posicao,
                   qtd_dezenas, premio_data, premio_concurso
            FROM resultado WHERE execucao_id = ? ORDER BY posicao IS NULL, posicao
            """,
            (cab[0],),
        ).fetchall()
    finally:
        con.close()
    linhas = []
    for row in rows:
        linhas.append({
            "codigo": row[0],
            "titulo": row[1],
            "apostas": row[2],
            "qtd_dezenas": row[10] or "",
            "premio_data": row[11] or "",
            "premio_concurso": row[12],
            "media": row[3],
            "melhor": row[4],
            "premio_taxa": row[5],
            "faixa_alta_taxa": row[6],
            "hist": json.loads(row[7] or "{}"),
            "erro": row[8],
            "posicao": row[9],
            **score_historico(json.loads(row[7] or "{}"), key),
        })
    _completar_gravado(key, int(cab[0]), int(cab[1]), int(cab[2]), int(cab[4]), linhas)
    return {
        "id": cab[0],
        "inicio": cab[1],
        "fim": cab[2],
        "quantidade": cab[3],
        "dezenas": cab[4],
        "criado": cab[5],
        "concursos": cab[6],
        "ausentes": cab[7],
        "aviso": cab[8],
        "linhas": linhas,
    }


def painel(key: str) -> Dict[str, Any]:
    if key not in MODALITIES:
        return {"sucesso": False, "erro": "Modalidade desconhecida."}
    try:
        ultimo = _ultimo_concurso(key)
    except Exception as exc:
        return {"sucesso": False, "erro": str(exc)}
    return {
        "sucesso": True,
        "modality": key,
        "ultimo": ultimo,
        "aviso": AVISO_HISTORICO,
        "execucao": _ler_execucao(key),
    }
