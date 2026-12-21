# -*- coding: utf-8 -*-
"""Concursos em conferencia_apostas/<modalidade>/<numero>/apostas.json."""
import heapq
import importlib
import json
import os
import re
import tempfile
import threading
from collections import Counter
from itertools import combinations
from typing import Any, Dict, List, Optional, Set, Tuple

from sqlalchemy import desc, func

from models.shared import db

from .config import get_conf

try:
    from configuracoes.acertos_posicionais import (
        contar_acertos_posicional,
        digitos_acertados,
        normalizar_aposta_ss,
        validar_aposta_ss,
    )
except ImportError:
    from _shared.configuracoes.acertos_posicionais import (  # type: ignore
        contar_acertos_posicional,
        digitos_acertados,
        normalizar_aposta_ss,
        validar_aposta_ss,
    )


def _scoring_positional(cfg: dict) -> bool:
    return cfg.get("scoring") == "positional" or cfg.get("key") == "supersete"


def _repo_root() -> str:
    """Raiz do repositório (pai de _shared), independente do cwd do app."""
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def _apostas_root() -> str:
    return os.path.join(_repo_root(), "conferencia_apostas")


def pasta_modalidade(cfg: dict) -> str:
    slug = cfg.get("pasta_apostas") or cfg["key"]
    return os.path.join(_apostas_root(), slug)


def _contar_screenshots(pasta: str) -> int:
    try:
        nomes = os.listdir(pasta)
    except OSError:
        return 0
    return sum(1 for nome in nomes if nome.lower().endswith((".jpg", ".jpeg", ".png")))


def _arquivo_json(pasta: str) -> Optional[str]:
    """apostas.json do conversor; se não houver, o primeiro *.json que não é cópia."""
    preferido = os.path.join(pasta, "apostas.json")
    if os.path.isfile(preferido):
        return preferido
    extras = []
    try:
        nomes = os.listdir(pasta)
    except OSError:
        return None
    for nome in nomes:
        baixo = nome.lower()
        if not baixo.endswith(".json"):
            continue
        if "copia" in baixo or baixo.startswith("apostas_"):
            continue
        extras.append(os.path.join(pasta, nome))
    extras.sort()
    return extras[0] if extras else None


def _load_sorteio_model(cfg: dict):
    mod = importlib.import_module(cfg["sorteio_model"][0])
    return getattr(mod, cfg["sorteio_model"][1])


def _sorteadas(sorteio, cfg: dict) -> List[int]:
    method = cfg["dezenas_method"]
    if hasattr(sorteio, method):
        return list(getattr(sorteio, method)())
    if hasattr(sorteio, "dezenas_lista"):
        return list(sorteio.dezenas_lista())
    if hasattr(sorteio, "dezenas"):
        d = sorteio.dezenas()
        return sorted(d) if isinstance(d, set) else list(d)
    return []


def _ordem_sorteio(sorteio, cfg: dict) -> List[int]:
    """Ordem em que as dezenas saíram (d1…dn). Cai na lista oficial se o modelo não guardar a ordem."""
    if sorteio is not None and hasattr(sorteio, "dezenas_ordem_lista"):
        try:
            ordem = [int(n) for n in sorteio.dezenas_ordem_lista()]
        except (TypeError, ValueError):
            ordem = []
        if ordem:
            return ordem
    return list(_sorteadas(sorteio, cfg))


_CFG_PRECO = {"diasorte": "diadesorte"}

_MESES = {
    "jan": 1, "janeiro": 1, "fev": 2, "fevereiro": 2, "mar": 3, "marco": 3, "março": 3,
    "abr": 4, "abril": 4, "mai": 5, "maio": 5, "jun": 6, "junho": 6,
    "jul": 7, "julho": 7, "ago": 8, "agosto": 8, "set": 9, "setembro": 9,
    "out": 10, "outubro": 10, "nov": 11, "novembro": 11, "dez": 12, "dezembro": 12,
}


def _chave_preco(cfg: dict) -> str:
    return _CFG_PRECO.get(cfg["key"], cfg["key"])


def _mes_num(valor) -> Optional[int]:
    if valor is None:
        return None
    if isinstance(valor, int) and 1 <= valor <= 12:
        return valor
    txt = str(valor).strip().lower()
    if txt.isdigit():
        n = int(txt)
        return n if 1 <= n <= 12 else None
    return _MESES.get(txt)


_MES_ABREV = ("", "Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez")


def _json_e_copia(nome: str) -> bool:
    """apostas_.json e apostas__.json são rascunhos; o anual e os demais JSON entram na varredura."""
    baixo = nome.lower()
    if not baixo.endswith(".json"):
        return True
    if "copia" in baixo or "cópia" in baixo:
        return True
    return re.fullmatch(r"apostas_+\.json", baixo) is not None


_HEAP_SEQ = 0


def _guardar_heap(heap: list, limite: int, chave: Tuple, item: Dict[str, Any]) -> None:
    global _HEAP_SEQ
    _HEAP_SEQ += 1
    pacote = (chave, _HEAP_SEQ, item)
    if len(heap) < limite:
        heapq.heappush(heap, pacote)
    elif chave > heap[0][0]:
        heapq.heapreplace(heap, pacote)


def _bits_mascara(mask: int, dmin: int) -> List[int]:
    saida: List[int] = []
    while mask:
        bit = (mask & -mask).bit_length() - 1
        saida.append(bit + dmin)
        mask &= mask - 1
    return saida


def _texto_acerto(acertos: int, mes_ok: bool) -> Optional[str]:
    if not acertos:
        return "mês" if mes_ok else None
    texto = f"{int(acertos)} dezenas"
    if mes_ok:
        texto += " + mês"
    return texto


def _medir_acertos(masks: List[int], draws: List[Tuple[int, int, Optional[int]]], concurso_origem: int, combo: int):
    """Compara um lote de apostas com todos os sorteios. Máscaras cabem em 64 bits."""
    import numpy as np

    quantidade = len(masks)
    n = len(draws)
    dmasks = np.fromiter((int(d[1]) for d in draws), dtype=np.uint64, count=n)
    concursos = np.fromiter((int(d[0]) for d in draws), dtype=np.int32, count=n)
    meses = np.fromiter((int(d[2] or 0) for d in draws), dtype=np.int16, count=n)
    idx_proprio = -1
    for i, concurso in enumerate(concursos.tolist()):
        if int(concurso) == int(concurso_origem):
            idx_proprio = i
            break
    apostas = np.asarray(masks, dtype=np.uint64)
    melhor = np.empty(quantidade, dtype=np.uint8)
    vezes = np.empty(quantidade, dtype=np.int16)
    pos = np.empty(quantidade, dtype=np.int32)
    proprio = np.full(quantidade, -1, dtype=np.int16)
    eventos = np.zeros(combo + 1, dtype=np.int64)
    for start in range(0, quantidade, 8192):
        end = min(start + 8192, quantidade)
        hits = np.bitwise_count(apostas[start:end, None] & dmasks)
        hits = np.minimum(hits, combo).astype(np.uint8, copy=False)
        eventos += np.bincount(hits.ravel(), minlength=combo + 1)
        mel = hits.max(axis=1)
        melhor[start:end] = mel
        pos[start:end] = hits.shape[1] - 1 - np.argmax(hits[:, ::-1], axis=1)
        vezes[start:end] = np.where(mel > 0, (hits == mel[:, None]).sum(axis=1), 0)
        if idx_proprio >= 0:
            proprio[start:end] = hits[:, idx_proprio]
    return melhor, vezes, pos, proprio, eventos, idx_proprio, dmasks, concursos, meses


_PRECO_VOLANTE_CACHE: Dict[Tuple[str, int], float] = {}
_ABS_PASTA_CACHE: Dict[str, Dict[str, Any]] = {}
_ABS_PASTA_LOCK = threading.Lock()
_ABS_GUARDAR = 20
_ABS_POR_PAGINA = 40


def _preco_volante(cfg: dict, n_dezenas: int) -> float:
    """Preço oficial da página Configurações (aposta simples editável + tabela Caixa)."""
    chave = _chave_preco(cfg)
    cache_key = (chave, int(n_dezenas))
    if cache_key in _PRECO_VOLANTE_CACHE:
        return _PRECO_VOLANTE_CACHE[cache_key]
    valor = float(n_dezenas)
    try:
        from configuracoes.regras_modalidade import preco_aposta
        from configuracoes.settings_service import obter_preco_simples
        from configuracoes.config import MODALITIES

        tabela = preco_aposta(chave, int(n_dezenas))
        meta = MODALITIES.get(chave) or {}
        simples_n = int((meta.get("aposta") or {}).get("simples") or cfg["combo_size"])
        catalogo = preco_aposta(chave, simples_n)
        atual = float(obter_preco_simples(chave))
        if tabela is not None and catalogo:
            valor = round(float(tabela) * (atual / float(catalogo)), 2)
        elif tabela is not None:
            valor = round(float(tabela), 2)
        elif atual:
            valor = round(atual, 2)
    except Exception:
        valor = float(n_dezenas)
    _PRECO_VOLANTE_CACHE[cache_key] = valor
    return valor


# Caixa: 5 acertos, 4 acertos e Mês da Sorte são prêmios fixos.
# 7 e 6 vêm do rateio do concurso. O mês acumula com qualquer faixa de dezenas.
_FIXOS_DIASORTE = {5: 25.0, 4: 5.0, 0: 2.5}


_API_SLUG = {
    "lotofacil": "lotofacil",
    "quina": "quina",
    "megasena": "megasena",
    "maismilionaria": "maismilionaria",
    "duplasena": "duplasena",
    "timemania": "timemania",
    "lotomania": "lotomania",
    "supersete": "supersete",
}
_RATEIO_CACHE: Dict[Tuple[str, int], Dict[Any, float]] = {}


def _rateios_concurso(cfg: dict, numero: int) -> Dict[Any, float]:
    if cfg.get("key") == "diasorte":
        out: Dict[Any, float] = dict(_FIXOS_DIASORTE)
        try:
            from models.caixa_excel_premiacao import CaixaExcelPremiacaoDiaDeSorte
            row = CaixaExcelPremiacaoDiaDeSorte.query.filter_by(concurso=int(numero)).first()
        except Exception:
            return out
        if not row:
            return out
        out[7] = float(row.rateio_7 or 0)
        out[6] = float(row.rateio_6 or 0)
        return out
    chave = (cfg.get("key") or "", int(numero))
    if chave in _RATEIO_CACHE:
        return dict(_RATEIO_CACHE[chave])
    faixas = _faixas_api(cfg, numero) or _faixas_complemento(numero)
    indexed = _indexar_rateios(cfg.get("key") or "", faixas)
    _RATEIO_CACHE[chave] = indexed
    return dict(indexed)


def _faixas_complemento(numero: int) -> List[Dict[str, Any]]:
    try:
        from sqlalchemy import text
        row = db.session.execute(
            text("SELECT payload_json FROM caixa_excel_complemento WHERE concurso = :c"),
            {"c": int(numero)},
        ).fetchone()
    except Exception:
        return []
    if not row:
        return []
    try:
        payload = json.loads(row[0] or "{}")
    except (TypeError, json.JSONDecodeError):
        return []
    return list(payload.get("faixas") or [])


def _faixas_api(cfg: dict, numero: int) -> List[Dict[str, Any]]:
    slug = _API_SLUG.get(cfg.get("key") or "")
    if not slug:
        return []
    # A Super Sete deixou de responder em servicebus2; as demais modalidades seguem nele.
    host = "servicebus3" if slug == "supersete" else "servicebus2"
    url = f"https://{host}.caixa.gov.br/portaldeloterias/api/{slug}/{int(numero)}"
    try:
        import requests
        resp = requests.get(
            url,
            headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0"},
            timeout=12,
            verify=False,
        )
        if resp.status_code != 200:
            return []
        data = resp.json()
    except Exception:
        return []
    out = []
    for item in data.get("listaRateioPremio") or []:
        if not isinstance(item, dict):
            continue
        nome = str(item.get("descricaoFaixa") or "").strip()
        if not nome:
            continue
        try:
            valor = float(item.get("valorPremio") or 0)
        except (TypeError, ValueError):
            valor = 0.0
        out.append({"nome": nome, "rateio": valor})
    return out


def _indexar_rateios(key: str, faixas: List[Dict[str, Any]]) -> Dict[Any, float]:
    out: Dict[Any, float] = {}
    if key == "duplasena" and faixas and not any(str(f.get("nome") or "").upper().startswith("S") for f in faixas):
        metade = max(1, len(faixas) // 2)
        for i, faixa in enumerate(faixas):
            lado = 1 if i < metade else 2
            m = re.search(r"(\d+)", str(faixa.get("nome") or ""))
            if not m:
                continue
            n = int(m.group(1))
            valor = float(faixa.get("rateio") or 0)
            rotulo = f"S{lado} {n} acertos"
            out[rotulo] = valor
            out[(lado, n)] = valor
        return out
    for faixa in faixas:
        nome = str(faixa.get("nome") or "").strip()
        if not nome:
            continue
        valor = float(faixa.get("rateio") or 0)
        out[nome] = valor
        if nome.lower().startswith("time"):
            out["Time"] = valor
        m = re.match(r"^(\d+)\s+acertos$", nome, re.I)
        if m and key != "duplasena":
            out[int(m.group(1))] = valor
        m2 = re.match(r"^S([12])\s+(\d+)\s+acertos$", nome, re.I)
        if m2:
            out[(int(m2.group(1)), int(m2.group(2)))] = valor
    return out


def _valor_unit(rateios: Optional[Dict[Any, float]], minimo, rotulo: Optional[str]) -> float:
    if not rateios:
        return 0.0
    if rotulo and rotulo in rateios:
        return float(rateios.get(rotulo) or 0)
    if minimo in rateios:
        return float(rateios.get(minimo) or 0)
    return 0.0


def _classificar_faixa(acertos: int, cfg: dict) -> Optional[str]:
    for min_ac, label in cfg["faixas"]:
        if acertos >= min_ac:
            return label
    return None


def _faixa_combo(acertos: int, mes_ok: bool, cfg: dict):
    """Melhor faixa de dezenas. No Dia de Sorte, 5 (R$ 25) e 4 (R$ 5) são fixos e não exigem o mês.
    6 e 7 saem do rateio e exigem o mês. O mês (R$ 2,50) soma em qualquer faixa."""
    faixas = cfg.get("faixas") or []
    if cfg.get("has_mes"):
        exige_mes = {6, 7}
        for minimo, label in faixas:
            if acertos >= minimo and (minimo not in exige_mes or mes_ok):
                return minimo, label
        if mes_ok:
            return 0, "Mês"
        return None, None
    if cfg.get("premio_zero") and acertos == 0:
        return 0, "0 acertos"
    vistos = set()
    for minimo, label in faixas:
        if minimo in vistos or minimo == 0:
            continue
        vistos.add(minimo)
        if acertos >= minimo:
            return minimo, label
    return None, None


def _norm_txt(valor) -> str:
    txt = str(valor or "").strip().lower()
    txt = re.sub(r"\s+", " ", txt)
    txt = txt.split("/")[0].strip()
    trocas = str.maketrans("áàâãéêíóôõúç", "aaaaeeiooouc")
    return txt.translate(trocas)


def _fmt_data_sorteio(valor) -> str:
    if valor is None:
        return ""
    if hasattr(valor, "strftime"):
        return valor.strftime("%d/%m/%Y")
    return str(valor)


def _mes_do_sorteio(sorteio, cfg: dict):
    if not cfg.get("has_mes") or sorteio is None:
        return None
    if hasattr(sorteio, "mes_abrev"):
        try:
            return sorteio.mes_abrev()
        except Exception:
            pass
    return getattr(sorteio, "mes_nome", None) or getattr(sorteio, "mes_num", None)


def _existe_combo(qtd: int, hits: int, combo: int, acertos: int) -> bool:
    """Existe um volante de `combo` dezenas com exatamente `acertos` números sorteados."""
    misses = qtd - hits
    faltam = combo - acertos
    return 0 <= acertos <= hits and 0 <= faltam <= misses


def _faixas_marcadas(
    numeros: List[int],
    sorteadas_set: Set[int],
    cfg: dict,
    mes_ok: bool,
    extras: Optional[Dict[str, Any]] = None,
) -> Tuple[str, ...]:
    """Rótulos de faixa que a aposta atinge, sem calcular prêmio em dinheiro."""
    extras = extras or {}
    combo = int(cfg["combo_size"])
    unicos = sorted(set(int(n) for n in numeros))
    qtd = len(unicos)
    if qtd < combo and cfg.get("key") != "lotomania":
        return ()
    hits = len(set(unicos) & sorteadas_set)
    vistos: List[str] = []
    visto = set()

    def _guarda(rotulo: Optional[str]) -> None:
        if not rotulo or rotulo == "Mês" or rotulo in visto:
            return
        visto.add(rotulo)
        vistos.append(rotulo)

    if cfg.get("key") == "lotomania":
        _minimo, rotulo = _faixa_combo(hits, True, cfg)
        _guarda(rotulo)
        return tuple(vistos)

    if cfg.get("has_trevos"):
        trevos_sorte = {int(n) for n in (extras.get("trevos_sorteio") or [])}
        trevos_ap = {int(n) for n in (extras.get("trevos_aposta") or []) if str(n).strip()}
        n_trevos = len(trevos_ap & trevos_sorte)
        for acertos in range(combo, -1, -1):
            if not _existe_combo(qtd, hits, combo, acertos):
                continue
            _guarda(_faixa_maismilionaria(acertos, n_trevos))
        return tuple(vistos)

    alvos = [("S1", sorteadas_set)] if cfg.get("dois_sorteios") else [("", sorteadas_set)]
    if cfg.get("dois_sorteios"):
        s2 = extras.get("sorteio2") or []
        if s2:
            alvos.append(("S2", {int(n) for n in s2}))
    for prefixo, alvo in alvos:
        acertos_alvo = len(set(unicos) & alvo) if alvo is not sorteadas_set else hits
        for acertos in range(combo, -1, -1):
            if not _existe_combo(qtd, acertos_alvo, combo, acertos):
                continue
            _minimo, rotulo = _faixa_combo(acertos, mes_ok, cfg)
            if prefixo and rotulo and rotulo != "Mês":
                rotulo = f"{prefixo} {rotulo}"
            _guarda(rotulo)
    return tuple(vistos)


def _time_confere(aposta, sorteio) -> bool:
    a = _norm_txt(aposta)
    s = _norm_txt(sorteio)
    if not a or not s:
        return False
    return a == s or a in s or s in a


def _faixa_maismilionaria(acertos: int, trevos: int) -> Optional[str]:
    if acertos == 6 and trevos >= 2:
        return "6 acertos + 2 trevos"
    if acertos == 6:
        return "6 acertos + 1 ou nenhum trevo"
    if acertos == 5 and trevos >= 2:
        return "5 acertos + 2 trevos"
    if acertos == 5:
        return "5 acertos + 1 ou nenhum trevo"
    if acertos == 4 and trevos >= 2:
        return "4 acertos + 2 trevos"
    if acertos == 4:
        return "4 acertos + 1 ou nenhum trevo"
    if acertos == 3 and trevos >= 2:
        return "3 acertos + 2 trevos"
    if acertos == 3 and trevos == 1:
        return "3 acertos + 1 trevo"
    if acertos == 2 and trevos >= 2:
        return "2 acertos + 2 trevos"
    if acertos == 2 and trevos == 1:
        return "2 acertos + 1 trevo"
    return None


def _pacote_aposta(valor_aposta, acertos, acertos_volante, hits, detalhes, cfg, extra=None):
    valor_ganho = round(sum(float(d.get("valor") or 0) for d in detalhes), 2)
    faixas_unicas = [d["descricao"] for d in detalhes if d.get("descricao")]
    extra = extra or {}
    resultado = {
        "acertos": acertos,
        "acertos_volante": acertos_volante,
        "numeros_acertados": hits,
        "faixa": " + ".join(faixas_unicas) if faixas_unicas else None,
        "faixas_atingidas": faixas_unicas,
        "detalhes_premios": detalhes,
        "valor_premio": valor_ganho,
        "premiado": bool(faixas_unicas),
        "destaque": bool(faixas_unicas),
        "premio_maximo": bool(extra.get("premio_maximo")),
    }
    resultado.update({k: v for k, v in extra.items() if k != "premio_maximo"})
    return {
        "valor_aposta": valor_aposta,
        "valor_premio": valor_ganho,
        "valor_ganho": valor_ganho,
        "resultado": resultado,
    }


def _analisar_aposta(
    numeros: List[int],
    sorteadas,
    cfg: dict,
    mes_aposta=None,
    mes_sorteio=None,
    rateios: Optional[Dict[Any, float]] = None,
    extras: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    combo = cfg["combo_size"]
    extras = extras or {}

    # Super Sete: acertos coluna a coluna (repetições permitidas).
    if _scoring_positional(cfg):
        seq = normalizar_aposta_ss(numeros, colunas=combo)
        sort_list = list(sorteadas)
        ac = contar_acertos_posicional(seq, sort_list, colunas=combo)
        hits = digitos_acertados(seq, sort_list, colunas=combo)
        minimo, faixa = _faixa_combo(ac, True, cfg)
        unit = _valor_unit(rateios, minimo, faixa) if faixa else 0.0
        detalhes = []
        if faixa:
            detalhes.append({"descricao": faixa, "quantidade": 1, "valor": round(unit, 2)})
        topo = cfg["faixas"][0][0] if cfg.get("faixas") else combo
        return _pacote_aposta(
            _preco_volante(cfg, combo), ac, ac, hits, detalhes, cfg,
            {"premio_maximo": bool(faixa) and minimo == topo},
        )

    sorteadas_set: Set[int] = set(sorteadas) if not isinstance(sorteadas, set) else sorteadas
    unicos = sorted(set(numeros))
    qtd = len(unicos)
    valor_aposta = _preco_volante(cfg, qtd)
    volante_set = set(unicos)
    hits_volante = sorted(volante_set & sorteadas_set)
    acertos_volante = len(hits_volante)
    mes_ok = True
    if cfg.get("has_mes"):
        n_ap = _mes_num(mes_aposta)
        n_so = _mes_num(mes_sorteio)
        mes_ok = n_ap is not None and n_so is not None and n_ap == n_so

    if cfg.get("key") == "lotomania":
        minimo, faixa = _faixa_combo(acertos_volante, True, cfg)
        detalhes = []
        if faixa:
            unit = _valor_unit(rateios, minimo, faixa)
            detalhes.append({"descricao": faixa, "quantidade": 1, "valor": round(unit, 2)})
        topo = cfg["faixas"][0][0] if cfg.get("faixas") else combo
        return _pacote_aposta(
            valor_aposta, acertos_volante, acertos_volante, hits_volante, detalhes, cfg,
            {"premio_maximo": bool(faixa) and minimo == topo},
        )

    if cfg.get("dois_sorteios"):
        return _analisar_duplasena(unicos, sorteadas_set, cfg, valor_aposta, hits_volante, acertos_volante, rateios, extras)

    if cfg.get("has_trevos"):
        return _analisar_maismilionaria(unicos, sorteadas_set, cfg, valor_aposta, hits_volante, acertos_volante, rateios, extras)

    if qtd == combo:
        combos: List[Tuple[int, ...]] = [tuple(unicos)]
    elif qtd > combo:
        combos = list(combinations(unicos, combo))
    else:
        combos = []

    max_acertos = 0
    contagem: Dict[str, Dict[str, Any]] = {}
    for c in combos:
        ac = len(set(c) & sorteadas_set)
        max_acertos = max(max_acertos, ac)
        minimo, faixa = _faixa_combo(ac, mes_ok, cfg)
        if not faixa:
            continue
        item = contagem.setdefault(faixa, {"minimo": minimo, "quantidade": 0})
        item["quantidade"] += 1

    detalhes = []
    valor_ganho = 0.0
    for faixa, item in contagem.items():
        unit = _valor_unit(rateios, item["minimo"], faixa)
        valor = round(unit * item["quantidade"], 2)
        valor_ganho += valor
        detalhes.append({
            "descricao": faixa,
            "quantidade": item["quantidade"],
            "valor": valor,
        })
    detalhes.sort(key=lambda d: -d["quantidade"])
    if cfg.get("has_mes") and mes_ok and not any(d["descricao"] == "Mês" for d in detalhes):
        unit_mes = _valor_unit(rateios, 0, "Mês") or float(_FIXOS_DIASORTE[0])
        if unit_mes:
            detalhes.append({"descricao": "Mês", "quantidade": 1, "valor": round(unit_mes, 2)})
    if cfg.get("has_time"):
        time_ok = _time_confere(extras.get("time_aposta"), extras.get("time_sorteio"))
        if time_ok and not any(str(d["descricao"]).lower().startswith("time") for d in detalhes):
            unit_time = _valor_unit(rateios, "Time", "Time")
            detalhes.append({"descricao": "Time do Coração", "quantidade": 1, "valor": round(unit_time, 2)})
    topo = cfg["faixas"][0][0] if cfg.get("faixas") else combo
    premio_maximo = any(item.get("minimo") == topo for item in contagem.values())
    extra = {"premio_maximo": premio_maximo}
    if cfg.get("has_mes"):
        extra["mes_ok"] = mes_ok
    if cfg.get("has_time"):
        extra["time_ok"] = _time_confere(extras.get("time_aposta"), extras.get("time_sorteio"))
    return _pacote_aposta(
        valor_aposta, max_acertos, acertos_volante, hits_volante, detalhes, cfg, extra,
    )


def _contar_combos(unicos: List[int], sorteadas_set: Set[int], combo: int):
    qtd = len(unicos)
    if qtd == combo:
        combos = [tuple(unicos)]
    elif qtd > combo:
        combos = list(combinations(unicos, combo))
    else:
        combos = []
    max_acertos = 0
    por_ac: Dict[int, int] = {}
    for c in combos:
        ac = len(set(c) & sorteadas_set)
        max_acertos = max(max_acertos, ac)
        por_ac[ac] = por_ac.get(ac, 0) + 1
    return max_acertos, por_ac


def _analisar_duplasena(unicos, sorteadas_set, cfg, valor_aposta, hits_volante, acertos_volante, rateios, extras):
    combo = cfg["combo_size"]
    lados = [(1, sorteadas_set, "S1")]
    s2 = extras.get("sorteio2") or []
    if s2:
        lados.append((2, set(s2), "S2"))
    detalhes = []
    max_acertos = 0
    premio_maximo = False
    for lado, alvo, prefixo in lados:
        melhor, por_ac = _contar_combos(unicos, alvo, combo)
        max_acertos = max(max_acertos, melhor)
        for ac, qtd in sorted(por_ac.items(), reverse=True):
            minimo, _faixa = _faixa_combo(ac, True, cfg)
            if not _faixa:
                continue
            rotulo = f"{prefixo} {minimo} acertos"
            unit = _valor_unit(rateios, (lado, minimo), rotulo)
            detalhes.append({"descricao": rotulo, "quantidade": qtd, "valor": round(unit * qtd, 2)})
            if minimo == (cfg["faixas"][0][0] if cfg.get("faixas") else combo):
                premio_maximo = True
    hits2 = sorted(set(unicos) & set(s2)) if s2 else []
    hits = sorted(set(hits_volante) | set(hits2))
    return _pacote_aposta(
        valor_aposta, max_acertos, max(acertos_volante, len(hits2)), hits, detalhes, cfg,
        {"premio_maximo": premio_maximo, "numeros_acertados_s2": hits2},
    )


def _analisar_maismilionaria(unicos, sorteadas_set, cfg, valor_aposta, hits_volante, acertos_volante, rateios, extras):
    combo = cfg["combo_size"]
    trevos_sorte = {int(n) for n in (extras.get("trevos_sorteio") or [])}
    trevos_ap = {int(n) for n in (extras.get("trevos_aposta") or []) if str(n).strip()}
    n_trevos = len(trevos_ap & trevos_sorte)
    _melhor, por_ac = _contar_combos(unicos, sorteadas_set, combo)
    contagem: Dict[str, int] = {}
    for ac, qtd in por_ac.items():
        rotulo = _faixa_maismilionaria(ac, n_trevos)
        if not rotulo:
            continue
        contagem[rotulo] = contagem.get(rotulo, 0) + qtd
    detalhes = []
    for rotulo, qtd in contagem.items():
        unit = _valor_unit(rateios, rotulo, rotulo)
        detalhes.append({"descricao": rotulo, "quantidade": qtd, "valor": round(unit * qtd, 2)})
    detalhes.sort(key=lambda d: -d["quantidade"])
    return _pacote_aposta(
        valor_aposta, acertos_volante, acertos_volante, hits_volante, detalhes, cfg,
        {
            "premio_maximo": "6 acertos + 2 trevos" in contagem,
            "trevos_acertados": n_trevos,
        },
    )


class ConferenciaApostasFolderService:
    def __init__(self, modality_key: str):
        self.cfg = get_conf(modality_key)
        self.Sorteo = _load_sorteio_model(self.cfg)
        self.min_d = self.cfg["pick_min"]
        self.max_d = self.cfg["pick_max"]
        self.dmin = self.cfg["dezena_min"]
        self.dmax = self.cfg["dezena_max"]
        self.combo = self.cfg["combo_size"]

    def historico_aposta_volante(self, numeros: List[int], min_acertos: int = None) -> Dict[str, Any]:
        if min_acertos is None:
            min_acertos = self.cfg["faixas"][-1][0] if self.cfg["faixas"] else self.combo
        if isinstance(numeros, str):
            numeros = [int(x) for x in re.findall(r"\d+", numeros)]

        if _scoring_positional(self.cfg):
            ok, msg, seq = validar_aposta_ss(numeros, colunas=self.combo)
            if not ok:
                return {"sucesso": False, "mensagem": msg}
            rows = db.session.query(self.Sorteo).order_by(desc(self.Sorteo.concurso)).all()
            historico: List[Dict[str, Any]] = []
            for s in rows:
                sorteadas = list(_sorteadas(s, self.cfg))
                ac = contar_acertos_posicional(seq, sorteadas, colunas=self.combo)
                if ac >= min_acertos:
                    faixa = _classificar_faixa(ac, self.cfg) or f"{ac}/{self.combo}"
                    historico.append({
                        "concurso": s.concurso,
                        "data": s.data,
                        "acertos": ac,
                        "faixa": faixa,
                        "sorteados": sorteadas,
                    })
            return {
                "sucesso": True,
                "numeros_apostados": seq,
                "min_acertos": min_acertos,
                "total": len(historico),
                "historico": historico,
            }

        unicos = sorted(set(int(n) for n in numeros))
        if len(unicos) < self.min_d:
            return {
                "sucesso": False,
                "mensagem": f"Informe pelo menos {self.min_d} números distintos.",
            }
        aposta_set = set(unicos)
        rows = db.session.query(self.Sorteo).order_by(desc(self.Sorteo.concurso)).all()
        historico = []
        for s in rows:
            sorteadas = set(_sorteadas(s, self.cfg))
            ac = len(aposta_set & sorteadas)
            if ac >= min_acertos:
                faixa = _classificar_faixa(ac, self.cfg) or f"{ac}/{self.combo}"
                historico.append({
                    "concurso": s.concurso,
                    "data": s.data,
                    "acertos": ac,
                    "faixa": faixa,
                    "sorteados": sorted(sorteadas),
                })
        return {
            "sucesso": True,
            "numeros_apostados": unicos,
            "min_acertos": min_acertos,
            "total": len(historico),
            "historico": historico,
        }

    def conferir_txt_historico(self, texto: str, min_acertos: int = 11) -> Dict[str, Any]:
        """Importa TXT (1 linha = 1 aposta) e confere cada jogo contra todos os sorteios do banco."""
        from .conversor_service import ConversorApostasService

        texto = (texto or "").strip()
        if not texto:
            return {"sucesso": False, "mensagem": "Arquivo ou texto vazio."}

        conv = ConversorApostasService(self.cfg["key"])
        parsed = conv.texto_para_json(texto, concurso=0)
        validacao = conv.validar_apostas(parsed)
        if not validacao.get("valido"):
            return {
                "sucesso": False,
                "mensagem": "TXT inválido.",
                "erros": validacao.get("erros") or [],
                "avisos": validacao.get("avisos") or [],
            }

        apostas_in = parsed.get("apostas") or []
        if not apostas_in:
            return {"sucesso": False, "mensagem": "Nenhuma aposta encontrada no TXT."}

        if min_acertos is None:
            min_acertos = self.cfg["faixas"][-1][0] if self.cfg["faixas"] else self.combo
        min_acertos = int(min_acertos)

        sorteios = db.session.query(self.Sorteo).order_by(desc(self.Sorteo.concurso)).all()
        if not sorteios:
            return {"sucesso": False, "mensagem": "Nenhum sorteio no banco. Sincronize na página inicial."}

        positional = _scoring_positional(self.cfg)
        if positional:
            cache_sorteios = [
                (s.concurso, s.data, list(_sorteadas(s, self.cfg)))
                for s in sorteios
            ]
        else:
            cache_sorteios = [
                (s.concurso, s.data, set(_sorteadas(s, self.cfg)))
                for s in sorteios
            ]

        faixas_ordem = [f[0] for f in self.cfg.get("faixas") or []]
        apostas_out: List[Dict[str, Any]] = []

        for ap in apostas_in:
            raw = ap.get("numeros") or []
            if positional:
                nums = normalizar_aposta_ss(raw, colunas=self.combo)
                if len(nums) != self.combo:
                    continue
            else:
                nums = sorted(set(int(n) for n in raw))
            aposta_set = set(nums)
            resumo = {str(f): 0 for f in faixas_ordem}
            detalhes: List[Dict[str, Any]] = []

            for concurso, data, sorteadas in cache_sorteios:
                if positional:
                    ac = contar_acertos_posicional(nums, sorteadas, colunas=self.combo)
                else:
                    ac = len(aposta_set & sorteadas)
                if ac < min_acertos:
                    continue
                faixa = _classificar_faixa(ac, self.cfg) or f"{ac}/{self.combo}"
                if str(ac) in resumo:
                    resumo[str(ac)] += 1
                detalhes.append({
                    "concurso": concurso,
                    "data": data,
                    "acertos": ac,
                    "faixa": faixa,
                })

            detalhes.sort(key=lambda x: (-x["acertos"], -x["concurso"]))
            melhor = detalhes[0] if detalhes else None
            apostas_out.append({
                "numero": ap.get("numero"),
                "dezenas": nums,
                "resumo": resumo,
                "total_premios": len(detalhes),
                "melhor": melhor,
                "detalhes": detalhes[:40],
            })

        apostas_out.sort(
            key=lambda x: (
                -(x["melhor"]["acertos"] if x["melhor"] else 0),
                -x["total_premios"],
            )
        )

        return {
            "sucesso": True,
            "total_apostas": len(apostas_out),
            "total_sorteios": len(cache_sorteios),
            "min_acertos": min_acertos,
            "apostas": apostas_out,
        }

    def pasta_base(self) -> str:
        return pasta_modalidade(self.cfg)

    def salvar_apostas_texto(
        self,
        numero_concurso,
        texto: str,
        substituir: bool = False,
        incluir: bool = False,
    ) -> Dict[str, Any]:
        return salvar_apostas_na_pasta(
            self.cfg, numero_concurso, texto, substituir=substituir, incluir=incluir,
        )

    def ler_apostas_texto(self, numero_concurso) -> Dict[str, Any]:
        return ler_apostas_da_pasta(self.cfg, numero_concurso)

    def _numeros_pastas(self) -> List[int]:
        base = self.pasta_base()
        if not os.path.isdir(base):
            return []
        numeros = []
        for nome in os.listdir(base):
            pasta = os.path.join(base, nome)
            if not os.path.isdir(pasta):
                continue
            try:
                numeros.append(int(nome))
            except ValueError:
                continue
        numeros.sort(reverse=True)
        return numeros

    def ultimo_concurso_apurado(self, numeros: Optional[List[int]] = None) -> Optional[int]:
        """Maior concurso que já tem pasta e resultado oficial no banco."""
        if numeros is None:
            numeros = self._numeros_pastas()
        if not numeros:
            return None
        sorteio = (
            self.Sorteo.query.filter(self.Sorteo.concurso.in_(numeros))
            .order_by(self.Sorteo.concurso.desc())
            .first()
        )
        return int(sorteio.concurso) if sorteio else None

    def ultimo_concurso_pasta(self, numeros: Optional[List[int]] = None) -> Optional[int]:
        """Maior número de pasta em conferencia_apostas (com ou sem resultado no banco)."""
        if numeros is None:
            numeros = self._numeros_pastas()
        return max(numeros) if numeros else None

    def ultimo_concurso_banco(self) -> Optional[int]:
        """Maior concurso com resultado oficial no banco (independe das pastas)."""
        try:
            from sqlalchemy import func

            ultimo = self.Sorteo.query.with_entities(func.max(self.Sorteo.concurso)).scalar()
        except Exception:
            return None
        return int(ultimo) if ultimo is not None else None

    def listar_indice_concursos(self) -> Dict[str, Any]:
        """Lista concursos sem ler apostas.json — usado pelo seletor de alcance."""
        numeros = self._numeros_pastas()
        sorteios = {}
        if numeros:
            for sorteio in self.Sorteo.query.filter(self.Sorteo.concurso.in_(numeros)).all():
                sorteios[int(sorteio.concurso)] = sorteio
        base = self.pasta_base()
        concursos = []
        for numero in numeros:
            pasta = os.path.join(base, str(numero))
            sorteio = sorteios.get(numero)
            concursos.append({
                "numero_concurso": numero,
                "tem_json": _arquivo_json(pasta) is not None,
                "resultado_disponivel": sorteio is not None,
                "data_sorteio": sorteio.data if sorteio else None,
            })
        apurados = [n for n in numeros if n in sorteios]
        return {
            "concursos": concursos,
            "total": len(concursos),
            "ultimo_apurado": max(apurados) if apurados else None,
            "ultimo_conferivel": max(apurados) if apurados else None,
            "ultimo_pasta": max(numeros) if numeros else None,
            "ultimo_banco": self.ultimo_concurso_banco(),
        }

    def listar_concursos_disponiveis(
        self,
        escopo: str = "todos",
        concurso: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Lista pastas de conferencia_apostas.

        escopo=todos lê cada apostas.json (comportamento anterior, sem parâmetro).
        escopo=ultimo lê só a pasta de concurso mais recente (maior número).
        escopo=especifico lê só o concurso informado.
        """
        base = self.pasta_base()
        if not os.path.isdir(base):
            return []
        escopo_norm = (escopo or "todos").strip().lower()
        if escopo_norm not in ("todos", "especifico", "ultimo"):
            escopo_norm = "todos"

        numeros = self._numeros_pastas()
        if escopo_norm == "especifico":
            try:
                alvo = int(concurso)
            except (TypeError, ValueError):
                return []
            numeros_alvo = [alvo] if alvo in numeros else []
        elif escopo_norm == "ultimo":
            # Sempre varre a maior pasta. Se ela ainda não tem resultado no banco,
            # inclui também o último conferível para o usuário poder processar.
            alvo = self.ultimo_concurso_pasta(numeros)
            numeros_alvo = [alvo] if alvo else []
            if alvo is not None:
                apurado = self.ultimo_concurso_apurado(numeros)
                if apurado is not None and apurado != alvo:
                    numeros_alvo.append(apurado)
        else:
            numeros_alvo = list(numeros)

        if not numeros_alvo:
            return []

        sorteios = {
            int(s.concurso): s
            for s in self.Sorteo.query.filter(self.Sorteo.concurso.in_(numeros_alvo)).all()
        }
        slug = self.cfg.get("pasta_apostas") or self.cfg["key"]
        concursos = []
        for numero in numeros_alvo:
            pasta = os.path.join(base, str(numero))
            if not os.path.isdir(pasta):
                continue
            arquivo_json = _arquivo_json(pasta)
            tem_json = arquivo_json is not None
            total_apostas = 0
            total_screenshots = _contar_screenshots(pasta)
            if tem_json:
                try:
                    with open(arquivo_json, "r", encoding="utf-8") as f:
                        dados = json.load(f)
                    if isinstance(dados, dict):
                        total_apostas = len(dados.get("apostas", []))
                    elif isinstance(dados, list):
                        total_apostas = len(dados)
                except Exception:
                    total_apostas = 0
            sorteio = sorteios.get(numero)
            dezenas_banco = _sorteadas(sorteio, self.cfg) if sorteio else None
            concursos.append({
                "numero_concurso": numero,
                "tem_json": tem_json,
                "arquivo": os.path.basename(arquivo_json) if arquivo_json else None,
                "total_apostas": total_apostas,
                "total_screenshots": total_screenshots,
                "resultado_disponivel": sorteio is not None,
                "data_sorteio": sorteio.data if sorteio else None,
                "dezenas_banco": dezenas_banco,
                "pasta": f"{slug}/{numero}",
            })
        concursos.sort(key=lambda x: x["numero_concurso"], reverse=True)
        return concursos

    def processar_concurso(self, numero_concurso: int) -> Dict[str, Any]:
        slug = self.cfg.get("pasta_apostas") or self.cfg["key"]
        pasta = os.path.join(self.pasta_base(), str(numero_concurso))
        if not os.path.isdir(pasta):
            return {
                "sucesso": False,
                "mensagem": f"Pasta conferencia_apostas/{slug}/{numero_concurso} não encontrada.",
            }
        sorteio = self.Sorteo.query.filter_by(concurso=numero_concurso).first()
        if not sorteio:
            return {
                "sucesso": False,
                "mensagem": (
                    f"Concurso {numero_concurso} não está no banco. "
                    "Sincronize os sorteios antes de conferir."
                ),
            }
        arquivo_json = _arquivo_json(pasta)
        if not arquivo_json:
            return {
                "sucesso": False,
                "mensagem": f"Arquivo apostas.json não encontrado em conferencia_apostas/{slug}/{numero_concurso}/",
            }
        try:
            with open(arquivo_json, "r", encoding="utf-8") as f:
                dados = json.load(f)
        except json.JSONDecodeError as e:
            return {"sucesso": False, "mensagem": str(e)}

        if "apostas" not in dados:
            return {"sucesso": False, "mensagem": 'JSON deve conter o campo "apostas".'}

        sorteadas_list = list(_sorteadas(sorteio, self.cfg))
        sorteadas = sorteadas_list if _scoring_positional(self.cfg) else set(sorteadas_list)
        mes_sorteio = None
        if self.cfg.get("has_mes"):
            if hasattr(sorteio, "mes_abrev"):
                mes_sorteio = sorteio.mes_abrev()
            else:
                mes_sorteio = getattr(sorteio, "mes_nome", None) or getattr(sorteio, "mes_num", None)
        rateios = _rateios_concurso(self.cfg, numero_concurso)
        extras_base: Dict[str, Any] = {}
        if self.cfg.get("dois_sorteios") and hasattr(sorteio, "sorteio2_lista"):
            extras_base["sorteio2"] = [int(n) for n in sorteio.sorteio2_lista()]
        if self.cfg.get("has_trevos") and hasattr(sorteio, "trevos_lista"):
            extras_base["trevos_sorteio"] = [int(n) for n in sorteio.trevos_lista()]
        if self.cfg.get("has_time"):
            extras_base["time_sorteio"] = getattr(sorteio, "time_nome", None) or getattr(sorteio, "time_num", None)
        apostas_brutas = dados.get("apostas") or []
        # A lista devolve todas as apostas conferidas. A tela pagina os cards.
        # O modo resumido só entra acima de 10 mil, para o JSON não estourar o proxy.
        limite_lista = 10000
        grande = len(apostas_brutas) > limite_lista
        apostas_out: List[Dict[str, Any]] = []
        vencedoras: List[Tuple[Any, ...]] = []
        melhores_abs: List[Tuple[Any, ...]] = []
        reserva_abs: List[Tuple[Any, ...]] = []
        erros: List[str] = []
        erros_ocultos = 0
        total_investido = 0.0
        total_ganho = 0.0
        total_validas = 0
        premiadas_total = 0
        distribuicao: Dict[str, Dict[str, Any]] = {}
        freq: Counter = Counter()
        meses_cnt: Counter = Counter()
        dist_ac: Counter = Counter()
        abs_hist: Counter = Counter()
        soma_acertos = 0
        acertou_mes = False
        cobertura: Set[int] = set()
        melhor: Optional[Tuple[int, int, List[int], List[int]]] = None
        abs_stats = {
            nome: {"apostas": 0, "tiers": {}, "mes": 0, "time": 0}
            for nome in ("verde", "amarelo", "neutro")
        }
        fmt = (lambda n: str(n)) if self.cfg["key"] == "supersete" else (lambda n: f"{n:02d}")
        posicional = _scoring_positional(self.cfg)
        sorteados_abs = list(sorteadas_list) if posicional else sorted(int(n) for n in sorteadas_list)

        def _anotar_erro(texto: str) -> None:
            nonlocal erros_ocultos
            if len(erros) < 40:
                erros.append(texto)
            else:
                erros_ocultos += 1

        def _montar_item(numeros_ok, analise_ok, numero_aposta) -> Dict[str, Any]:
            resultado_ap = analise_ok["resultado"]
            return {
                "numero_aposta": numero_aposta,
                "numeros_apostados": numeros_ok,
                "numeros": [fmt(n) for n in numeros_ok],
                "valor_aposta": analise_ok["valor_aposta"],
                "valor_ganho": analise_ok["valor_ganho"],
                "mes": aposta.get("mes"),
                "trevos": [int(n) for n in (aposta.get("trevos") or [])],
                "time": aposta.get("time") or aposta.get("time_coracao"),
                "acertos": resultado_ap["acertos"],
                "dezenas_acertadas": [fmt(n) for n in resultado_ap["numeros_acertados"]],
                "premiacao": resultado_ap["faixa"] or f"{resultado_ap['acertos']}/{self.combo}",
                "resultado": resultado_ap,
            }

        def _soma_abs(numeros_ok) -> Optional[int]:
            seq = list(numeros_ok) if posicional else sorted(int(n) for n in numeros_ok)
            n = min(self.combo, len(seq), len(sorteados_abs))
            if n <= 0:
                return None
            return sum(abs(int(seq[i]) - int(sorteados_abs[i])) for i in range(n))

        for idx, aposta in enumerate(apostas_brutas, 1):
            try:
                numeros = aposta.get("numeros", [])
                if isinstance(numeros, str):
                    numeros = [int(x) for x in re.findall(r"\d+", numeros)]
                else:
                    numeros = [int(n) for n in numeros]
                if posicional:
                    ok, msg, numeros = validar_aposta_ss(numeros, colunas=self.combo)
                    if not ok:
                        _anotar_erro(f"Aposta {idx}: {msg}")
                        continue
                elif len(numeros) < self.min_d or len(numeros) > self.max_d:
                    _anotar_erro(
                        f"Aposta {idx}: deve ter entre {self.min_d} e {self.max_d} números."
                    )
                    continue
                invalidas = [n for n in numeros if n < self.dmin or n > self.dmax]
                if invalidas:
                    _anotar_erro(f"Aposta {idx}: número(s) fora do volante: {invalidas}")
                    continue
                extras = dict(extras_base)
                extras["trevos_aposta"] = aposta.get("trevos") or []
                extras["time_aposta"] = aposta.get("time") or aposta.get("time_coracao")
                analise = _analisar_aposta(
                    numeros,
                    sorteadas,
                    self.cfg,
                    mes_aposta=aposta.get("mes"),
                    mes_sorteio=mes_sorteio,
                    rateios=rateios,
                    extras=extras,
                )
                resultado_ap = analise["resultado"]
                total_investido += analise["valor_aposta"]
                total_ganho += analise["valor_ganho"]
                total_validas += 1
                if resultado_ap.get("premiado"):
                    premiadas_total += 1
                for det in resultado_ap.get("detalhes_premios") or []:
                    faixa = det.get("descricao") or "Prêmio"
                    slot = distribuicao.setdefault(faixa, {"quantidade": 0, "total_ganho": 0.0})
                    slot["quantidade"] += int(det.get("quantidade") or 0)
                    slot["total_ganho"] = round(slot["total_ganho"] + float(det.get("valor") or 0), 2)
                if not grande:
                    apostas_out.append(_montar_item(numeros, analise, aposta.get("numero", idx)))
                    continue

                acertos = int(resultado_ap.get("acertos") or 0)
                unicos = sorted(set(int(n) for n in numeros))
                for n in unicos:
                    freq[n] += 1
                    cobertura.add(n)
                mes_txt = aposta.get("mes")
                if mes_txt not in (None, ""):
                    meses_cnt[str(mes_txt)] += 1
                dist_ac[acertos] += 1
                soma_acertos += acertos
                if resultado_ap.get("mes_ok"):
                    acertou_mes = True
                hits = [int(n) for n in (resultado_ap.get("numeros_acertados") or [])]
                numero_aposta = int(aposta.get("numero", idx) or idx)
                if melhor is None or acertos > melhor[0] or (acertos == melhor[0] and numero_aposta < melhor[1]):
                    melhor = (acertos, numero_aposta, unicos, hits)
                soma_abs = _soma_abs(numeros)
                if soma_abs is not None:
                    abs_hist[soma_abs] += 1
                    nome_bucket = "verde" if soma_abs <= 7 else "amarelo" if soma_abs <= 14 else "neutro"
                    bucket = abs_stats[nome_bucket]
                    bucket["apostas"] += 1
                    vistas = set()
                    for det in resultado_ap.get("detalhes_premios") or []:
                        desc = str(det.get("descricao") or "").strip()
                        if desc and desc not in vistas:
                            vistas.add(desc)
                            bucket["tiers"][desc] = int(bucket["tiers"].get(desc) or 0) + 1
                    if resultado_ap.get("mes_ok"):
                        bucket["mes"] += 1
                    if resultado_ap.get("time_ok"):
                        bucket["time"] += 1
                ganho_ap = float(analise["valor_ganho"] or 0)
                guarda_premio = bool(resultado_ap.get("premiado")) or ganho_ap > 0
                guarda_verde = soma_abs is not None and soma_abs <= 7
                chave_reserva = (-int(soma_abs or 0), -numero_aposta)
                guarda_reserva = (
                    soma_abs is not None
                    and not guarda_verde
                    and (
                        len(reserva_abs) < 200
                        or chave_reserva > (reserva_abs[0][0], reserva_abs[0][1])
                    )
                )
                if guarda_premio or guarda_verde or guarda_reserva:
                    item = _montar_item(numeros, analise, numero_aposta)
                    if guarda_premio:
                        vencedoras.append((acertos, ganho_ap, numero_aposta, item))
                    if guarda_verde:
                        melhores_abs.append((int(soma_abs), numero_aposta, item))
                    elif guarda_reserva:
                        pacote = (chave_reserva[0], chave_reserva[1], item)
                        if len(reserva_abs) < 200:
                            heapq.heappush(reserva_abs, pacote)
                        else:
                            heapq.heapreplace(reserva_abs, pacote)
            except (TypeError, ValueError) as exc:
                _anotar_erro(f"Aposta {idx}: {exc}")

        if erros_ocultos:
            erros.append(f"... e mais {erros_ocultos} aposta(s) ignorada(s).")

        variancia_amostra: List[Dict[str, Any]] = []
        premio_cortado = False
        if grande:
            if len(vencedoras) > 8000:
                vencedoras = sorted(vencedoras, key=lambda t: (t[0], t[1], t[2]), reverse=True)[:8000]
                premio_cortado = True
            else:
                vencedoras.sort(key=lambda t: (t[0], t[1], t[2]), reverse=True)
            apostas_out = [t[3] for t in vencedoras]
            if melhores_abs:
                melhores_abs.sort(key=lambda t: (t[0], t[1]))
                if len(melhores_abs) > 1500:
                    melhores_abs = melhores_abs[:1500]
                variancia_amostra = [t[2] for t in melhores_abs]
            else:
                reserva_abs.sort(key=lambda t: (-t[0], -t[1]))
                variancia_amostra = [t[2] for t in reserva_abs]

        dezenas_display = (
            sorteadas_list
            if posicional
            else sorted(sorteadas)
        )
        fmt_dez = (lambda n: str(n)) if self.cfg["key"] == "supersete" else (lambda n: f"{int(n):02d}")
        ordem_sorteio = _ordem_sorteio(sorteio, self.cfg)
        resposta: Dict[str, Any] = {
            "sucesso": True,
            "concurso": numero_concurso,
            "dezenas_sorteadas": [fmt_dez(n) for n in dezenas_display],
            "dezenas_ordem_sorteio": [fmt_dez(n) for n in ordem_sorteio],
            "data_sorteio": sorteio.data,
            "modalidade": self.cfg["nome"],
            "mes_sorteado": mes_sorteio,
            "trevos_sorteados": [f"{int(n):02d}" for n in extras_base.get("trevos_sorteio") or []],
            "time_sorteado": extras_base.get("time_sorteio"),
            "dezenas_sorteio2": [fmt_dez(n) for n in (extras_base.get("sorteio2") or [])],
            "dezenas_oficiais": self.combo,
            "resumo": {
                "total_apostas_validas": total_validas,
                "total_apostas": total_validas,
                "total_investido": round(total_investido, 2),
                "total_ganho": round(total_ganho, 2),
                "lucro": round(total_ganho - total_investido, 2),
                "roi": round((total_ganho - total_investido) / total_investido * 100, 2) if total_investido else 0.0,
                "distribuicao_faixas": distribuicao,
                "premiadas": premiadas_total,
            },
            "erros": erros,
            "apostas": apostas_out,
        }
        if grande:
            melhor_payload = None
            if melhor is not None:
                melhor_payload = {
                    "numero": melhor[1],
                    "numeros": melhor[2],
                    "acertos": melhor[0],
                    "hits": melhor[3],
                }
            resposta.update({
                "lista_parcial": True,
                "aviso_lista": (
                    f"Conferidas {total_validas} apostas. "
                    f"A lista mostra as {len(apostas_out)} premiadas"
                    f"{' de maior prêmio' if premio_cortado else ''} "
                    f"(5 acertos R$ 25, 4 acertos R$ 5 e mês R$ 2,50). "
                    f"A variância lista as {len(variancia_amostra)} melhores, as de menor ABS. "
                    "Investido, ganho e faixas usam o arquivo inteiro."
                ),
                "cobertura_dezenas": sorted(cobertura),
                "apostas_variancia": variancia_amostra,
                "abs_contagem": {str(k): int(v) for k, v in abs_hist.items()},
                "estatisticas": {
                    "total": total_validas,
                    "freq": {str(k): int(v) for k, v in freq.items()},
                    "meses": {str(k): int(v) for k, v in meses_cnt.items()},
                    "dist_acertos": {str(k): int(v) for k, v in dist_ac.items()},
                    "soma_acertos": soma_acertos,
                    "acertou_mes": acertou_mes,
                    "melhor": melhor_payload,
                    "abs": abs_stats,
                },
            })
        return resposta

    def _arquivos_retroativos(self) -> List[Tuple[str, int, str]]:
        """(origem, concurso_da_pasta, caminho). Origem é a pasta, não o campo do JSON."""
        base = self.pasta_base()
        if not os.path.isdir(base):
            return []
        achados: List[Tuple[str, int, str]] = []
        for nome in os.listdir(base):
            pasta = os.path.join(base, nome)
            if not os.path.isdir(pasta):
                continue
            try:
                numero = int(nome)
            except ValueError:
                continue
            raiz = _arquivo_json(pasta)
            if raiz:
                achados.append((str(numero), numero, raiz))
            try:
                filhos = os.listdir(pasta)
            except OSError:
                continue
            for filho in filhos:
                sub = os.path.join(pasta, filho)
                if not os.path.isdir(sub):
                    continue
                try:
                    int(filho)
                except ValueError:
                    continue
                arq = _arquivo_json(sub)
                if arq:
                    achados.append((f"{numero}/{filho}", numero, arq))
        achados.sort(key=lambda item: (-item[1], item[0]))
        return achados

    def _cache_sorteios_retro(self) -> List[Dict[str, Any]]:
        rows = db.session.query(self.Sorteo).order_by(self.Sorteo.concurso).all()
        cache: List[Dict[str, Any]] = []
        for sorteio in rows:
            dezenas = [int(n) for n in _sorteadas(sorteio, self.cfg)]
            item: Dict[str, Any] = {
                "concurso": int(sorteio.concurso),
                "dezenas": dezenas,
                "conjunto": set(dezenas),
                "data": getattr(sorteio, "data", None),
            }
            if self.cfg.get("dois_sorteios") and hasattr(sorteio, "sorteio2_lista"):
                s2 = [int(n) for n in sorteio.sorteio2_lista()]
                item["dezenas2"] = s2
                item["s2"] = set(s2)
            if self.cfg.get("has_trevos") and hasattr(sorteio, "trevos_lista"):
                item["trevos"] = [int(n) for n in sorteio.trevos_lista()]
            if self.cfg.get("has_mes"):
                if hasattr(sorteio, "mes_abrev"):
                    item["mes"] = sorteio.mes_abrev()
                else:
                    item["mes"] = getattr(sorteio, "mes_nome", None) or getattr(sorteio, "mes_num", None)
                item["mes_num"] = _mes_num(item.get("mes"))
            if self.cfg.get("has_time"):
                item["time"] = getattr(sorteio, "time_nome", None) or getattr(sorteio, "time_num", None)
            cache.append(item)
        return cache

    def _preparar_retro(self, numeros: List[Any]) -> Optional[Tuple]:
        if _scoring_positional(self.cfg):
            ok, _msg, seq = validar_aposta_ss(numeros, colunas=self.combo)
            if not ok:
                return None
            return ("pos", seq)
        unicos: List[int] = []
        vistos: Set[int] = set()
        for n in numeros:
            try:
                valor = int(n)
            except (TypeError, ValueError):
                return None
            if valor < self.dmin or valor > self.dmax:
                return None
            if valor in vistos:
                continue
            vistos.add(valor)
            unicos.append(valor)
        unicos.sort()
        if len(unicos) < self.min_d or len(unicos) > self.max_d:
            return None
        return ("set", unicos, set(unicos))

    def _acertos_retro(self, preparado: Tuple, draw: Dict[str, Any], com_hits: bool = False):
        if preparado[0] == "pos":
            seq = preparado[1]
            ac = contar_acertos_posicional(seq, draw["dezenas"], colunas=self.combo)
            hits = digitos_acertados(seq, draw["dezenas"], colunas=self.combo) if com_hits else []
            return ac, hits
        unicos, conjunto = preparado[1], preparado[2]
        alvo = draw["conjunto"]
        if self.cfg.get("dois_sorteios"):
            s2 = draw.get("s2") or set()
            if len(unicos) > self.combo:
                ac1, _ = _contar_combos(unicos, alvo, self.combo)
                ac2, _ = _contar_combos(unicos, s2, self.combo) if s2 else (0, {})
                ac = max(ac1, ac2)
            else:
                ac = max(len(conjunto & alvo), len(conjunto & s2))
            hits = sorted((conjunto & alvo) | (conjunto & s2)) if com_hits else []
            return ac, hits
        if len(unicos) > self.combo and self.cfg.get("key") != "lotomania" and not self.cfg.get("has_trevos"):
            ac, _ = _contar_combos(unicos, alvo, self.combo)
            hits = sorted(conjunto & alvo) if com_hits else []
            return ac, hits
        inter = conjunto & alvo
        return len(inter), (sorted(inter) if com_hits else [])

    def _ler_apostas_origem(self, caminho: str) -> List[Dict[str, Any]]:
        with open(caminho, "r", encoding="utf-8") as f:
            dados = json.load(f)
        if isinstance(dados, dict):
            apostas = dados.get("apostas") or []
        elif isinstance(dados, list):
            apostas = dados
        else:
            apostas = []
        return apostas if isinstance(apostas, list) else []

    def _varredura_direta(self) -> bool:
        if _scoring_positional(self.cfg):
            return False
        if self.cfg.get("dois_sorteios") or self.cfg.get("has_trevos"):
            return False
        return True

    def _min_faixa(self) -> int:
        menor = None
        for minimo, _rotulo in self.cfg.get("faixas") or []:
            if not minimo:
                continue
            minimo = int(minimo)
            menor = minimo if menor is None else min(menor, minimo)
        return menor if menor is not None else int(self.combo)

    def _rotulo_faixa(self, acertos: int, mes_ok: bool) -> Optional[str]:
        _minimo, label = _faixa_combo(acertos, bool(mes_ok), self.cfg)
        if not label:
            return None
        if mes_ok and label != "Mês" and self.cfg.get("has_mes"):
            return f"{label} + mês"
        return label

    def _faixas_payload(self) -> List[Dict[str, Any]]:
        vistos = set()
        faixas = []
        for minimo, rotulo in self.cfg.get("faixas") or []:
            if not minimo or int(minimo) in vistos:
                continue
            vistos.add(int(minimo))
            faixas.append({"minimo": int(minimo), "rotulo": rotulo})
        faixas.sort(key=lambda item: -item["minimo"])
        return faixas

    def _listar_jsons_varredura(self) -> List[Tuple[str, int, str, str]]:
        """(origem, concurso da pasta, caminho, nome do arquivo)."""
        base = self.pasta_base()
        if not os.path.isdir(base):
            return []
        achados: List[Tuple[str, int, str, str]] = []

        def visitar(pasta: str, origem: str, numero: int) -> None:
            try:
                nomes = os.listdir(pasta)
            except OSError:
                return
            jsons = [nome for nome in nomes if nome.lower().endswith(".json") and not _json_e_copia(nome)]
            jsons.sort(key=lambda nome: (0 if nome.lower() == "apostas.json" else 1, nome.lower()))
            for nome in jsons:
                achados.append((origem, numero, os.path.join(pasta, nome), nome))
            for filho in nomes:
                if not filho.isdigit():
                    continue
                sub = os.path.join(pasta, filho)
                if os.path.isdir(sub):
                    visitar(sub, f"{origem}/{filho}", numero)

        try:
            raizes = os.listdir(base)
        except OSError:
            return []
        for nome in raizes:
            pasta = os.path.join(base, nome)
            if not os.path.isdir(pasta):
                continue
            try:
                numero = int(nome)
            except ValueError:
                continue
            visitar(pasta, str(numero), numero)
        achados.sort(key=lambda item: (-item[1], item[0], item[3].lower()))
        return achados

    def _caminho_json_origem(self, origem: str, arquivo: Optional[str]):
        if not re.fullmatch(r"\d+(?:/\d+)?", origem or ""):
            return None, "Origem inválida.", None
        concurso_origem = int(origem.split("/")[0])
        pasta = os.path.join(self.pasta_base(), *origem.split("/"))
        if not os.path.isdir(pasta):
            return None, f"Pasta {origem} não encontrada.", concurso_origem
        if arquivo:
            nome = os.path.basename(str(arquivo))
            if nome != arquivo or not nome.lower().endswith(".json"):
                return None, "Arquivo inválido.", concurso_origem
            caminho = os.path.join(pasta, nome)
            if not os.path.isfile(caminho):
                return None, f"{nome} não encontrado em {origem}.", concurso_origem
            return caminho, None, concurso_origem
        caminho = _arquivo_json(pasta)
        if not caminho:
            return None, f"JSON não encontrado em {origem}.", concurso_origem
        return caminho, None, concurso_origem

    def analise_retroativa(self) -> Dict[str, Any]:
        if self._varredura_direta() and (int(self.dmax) - int(self.dmin)) < 64:
            return self._analise_retroativa_varredura()
        return self._analise_retroativa_classica()

    def _analise_retroativa_varredura(self) -> Dict[str, Any]:
        """Lê cada JSON das pastas e confere as apostas do concurso 1 até o último sorteio."""
        import time

        inicio = time.perf_counter()
        cache = self._cache_sorteios_retro()
        if not cache:
            return {"sucesso": False, "mensagem": "Nenhum sorteio no banco. Sincronize na página inicial."}
        arquivos = self._listar_jsons_varredura()
        if not arquivos:
            return {
                "sucesso": False,
                "mensagem": "Nenhum JSON de apostas encontrado nas pastas desta modalidade.",
            }

        dmin = int(self.dmin)
        min_d = int(self.min_d)
        max_d = int(self.max_d)
        combo = int(self.combo)
        tem_mes = bool(self.cfg.get("has_mes"))
        min_premio = self._min_faixa()
        bit_count = int.bit_count
        draws: List[Tuple[int, int, Optional[int]]] = []
        for draw in cache:
            mask = 0
            for n in draw["dezenas"]:
                mask |= 1 << (int(n) - dmin)
            draws.append((int(draw["concurso"]), mask, draw.get("mes_num")))
        if not draws:
            return {"sucesso": False, "mensagem": "Nenhum sorteio no banco. Sincronize na página inicial."}

        por_melhor = [0] * (combo + 1)
        eventos = [0] * (combo + 1)
        total_apostas = 0
        ignoradas = 0
        premiadas_total = 0
        meses_total = 0
        melhores: list = []
        pastas: List[Dict[str, Any]] = []

        for origem, concurso_origem, caminho, nome in arquivos:
            try:
                apostas = self._ler_apostas_origem(caminho)
            except (OSError, json.JSONDecodeError) as exc:
                pastas.append({
                    "origem": origem,
                    "arquivo": nome,
                    "concurso": concurso_origem,
                    "apostas": 0,
                    "erro": str(exc),
                    "melhor": 0,
                    "quantas": 0,
                    "onde": None,
                    "proprio_disponivel": False,
                    "proprio_melhor": None,
                    "premiadas": 0,
                    "meses": 0,
                    "por_melhor": {},
                    "destaques": [],
                    "no_concurso": [],
                })
                ignoradas += 1
                continue

            por_pasta = [0] * (combo + 1)
            heap_pasta: list = []
            heap_proprio: list = []
            melhor_pasta = 0
            quantas_pasta = 0
            onde_pasta = None
            proprio_disponivel = False
            proprio_melhor = None
            premiadas = 0
            meses = 0
            validas = 0

            masks: List[int] = []
            metas: List[Tuple[int, Optional[int]]] = []
            for idx, aposta in enumerate(apostas, 1):
                if not isinstance(aposta, dict):
                    ignoradas += 1
                    continue
                numeros = aposta.get("numeros", [])
                partes = re.findall(r"\d+", numeros) if isinstance(numeros, str) else numeros
                mask = 0
                invalida = False
                for bruto in partes:
                    try:
                        valor = int(bruto)
                    except (TypeError, ValueError):
                        invalida = True
                        break
                    if valor < dmin or valor > self.dmax:
                        invalida = True
                        break
                    mask |= 1 << (valor - dmin)
                if invalida:
                    ignoradas += 1
                    continue
                qtd = bit_count(mask)
                if qtd < min_d or qtd > max_d:
                    ignoradas += 1
                    continue
                numero = aposta.get("numero", idx)
                try:
                    numero = int(numero)
                except (TypeError, ValueError):
                    numero = idx
                masks.append(mask)
                metas.append((numero, _mes_num(aposta.get("mes")) if tem_mes else None))

            validas = len(masks)
            total_apostas += validas
            if validas:
                melhor_arr, vezes_arr, pos_arr, proprio_arr, ev_arr, idx_proprio, dmasks, concursos_arr, meses_arr = _medir_acertos(
                    masks, draws, concurso_origem, combo,
                )
                import numpy as np
                contagem = np.bincount(melhor_arr, minlength=combo + 1)
                for nivel in range(min_premio, combo + 1):
                    eventos[nivel] += int(ev_arr[nivel])
                for nivel in range(combo + 1):
                    por_pasta[nivel] = int(contagem[nivel])
                    por_melhor[nivel] += por_pasta[nivel]
                melhor_pasta = int(melhor_arr.max())
                if melhor_pasta > 0:
                    escolhidos = melhor_arr == melhor_pasta
                    quantas_pasta = int(escolhidos.sum())
                    onde_pasta = int(concursos_arr[pos_arr[escolhidos]].max())
                proprio_disponivel = idx_proprio >= 0
                mes_ok_proprio = None
                if proprio_disponivel:
                    proprio_melhor = int(proprio_arr.max())
                    mes_sorte = int(meses_arr[idx_proprio])
                    if mes_sorte:
                        mes_ok_proprio = [
                            meta[1] is not None and meta[1] == mes_sorte for meta in metas
                        ]
                        meses = sum(1 for ok in mes_ok_proprio if ok)
                    premiadas = int((proprio_arr >= min_premio).sum())
                for i, (numero, mes_aposta) in enumerate(metas):
                    melhor = int(melhor_arr[i])
                    vezes = int(vezes_arr[i])
                    pos = int(pos_arr[i])
                    concurso_melhor = int(concursos_arr[pos]) if melhor else None
                    proprio_ac = int(proprio_arr[i])
                    proprio_ac = None if proprio_ac < 0 else proprio_ac
                    mes_melhor = mes_aposta is not None and int(meses_arr[pos]) == mes_aposta
                    proprio_mes = bool(mes_ok_proprio[i]) if mes_ok_proprio is not None else False
                    chave = (melhor, vezes, concurso_melhor or 0, -numero)
                    guarda_pasta = len(heap_pasta) < 20 or chave > heap_pasta[0][0]
                    guarda_global = melhor >= min_premio and (len(melhores) < 150 or chave > melhores[0][0])
                    chave_propria = (proprio_ac or 0, 1 if proprio_mes else 0, -numero)
                    guarda_proprio = proprio_ac is not None and proprio_ac >= min_premio and (
                        len(heap_proprio) < 15 or chave_propria > heap_proprio[0][0]
                    )
                    if not guarda_pasta and not guarda_global and not guarda_proprio:
                        continue
                    mask = masks[i]
                    numeros_item = _bits_mascara(mask, dmin)
                    mes_txt = _MES_ABREV[mes_aposta] if mes_aposta else None
                    faixa_propria = _texto_acerto(proprio_ac or 0, proprio_mes) if proprio_ac is not None else None
                    if guarda_pasta or guarda_global:
                        item = {
                            "origem": origem,
                            "arquivo": nome,
                            "numero": numero,
                            "numeros": numeros_item,
                            "mes": mes_txt,
                            "melhor": melhor,
                            "vezes": vezes,
                            "concurso": concurso_melhor,
                            "coincidiram": _bits_mascara(mask & int(dmasks[pos]), dmin) if melhor else [],
                            "mes_ok": mes_melhor,
                            "faixa": _texto_acerto(melhor, mes_melhor),
                            "proprio": proprio_ac,
                            "proprio_mes": proprio_mes if proprio_ac is not None else None,
                            "proprio_faixa": faixa_propria,
                        }
                        if guarda_pasta:
                            _guardar_heap(heap_pasta, 20, chave, item)
                        if guarda_global:
                            _guardar_heap(melhores, 150, chave, item)
                    if guarda_proprio:
                        _guardar_heap(heap_proprio, 15, chave_propria, {
                            "origem": origem,
                            "arquivo": nome,
                            "numero": numero,
                            "numeros": numeros_item,
                            "mes": mes_txt,
                            "acertos": proprio_ac,
                            "coincidiram": _bits_mascara(mask & int(dmasks[idx_proprio]), dmin),
                            "mes_ok": proprio_mes,
                            "faixa": _texto_acerto(proprio_ac, proprio_mes),
                        })

            premiadas_total += premiadas
            meses_total += meses
            destaques = [item for _chave, _seq, item in heap_pasta]
            destaques.sort(key=lambda it: (-it["melhor"], -it["vezes"], -(it["concurso"] or 0), it["numero"]))
            no_concurso = [item for _chave, _seq, item in heap_proprio]
            no_concurso.sort(key=lambda it: (-it["acertos"], it["numero"]))
            pastas.append({
                "origem": origem,
                "arquivo": nome,
                "concurso": concurso_origem,
                "apostas": validas,
                "melhor": melhor_pasta,
                "quantas": quantas_pasta,
                "onde": onde_pasta,
                "proprio_disponivel": proprio_disponivel,
                "proprio_melhor": proprio_melhor,
                "premiadas": premiadas,
                "meses": meses,
                "por_melhor": {str(i): por_pasta[i] for i in range(combo + 1) if por_pasta[i]},
                "destaques": destaques,
                "no_concurso": no_concurso,
            })

        maiores = [item for _chave, _seq, item in melhores]
        maiores.sort(key=lambda it: (-it["melhor"], -it["vezes"], -(it["concurso"] or 0), it["numero"]))
        pastas.sort(key=lambda pasta: (-pasta["melhor"], -pasta["premiadas"], -pasta["concurso"], pasta["origem"]))
        chegaram = sum(por_melhor[i] for i in range(min_premio, combo + 1))
        return {
            "sucesso": True,
            "modo": "varredura",
            "modalidade": self.cfg["nome"],
            "combo": combo,
            "min_premio": min_premio,
            "faixas": self._faixas_payload(),
            "resumo": {
                "total_apostas": total_apostas,
                "ignoradas": ignoradas,
                "arquivos": len(arquivos),
                "pastas": len({item[0] for item in arquivos}),
                "concurso_inicial": draws[0][0],
                "concurso_atual": draws[-1][0],
                "sorteios_banco": len(draws),
                "premiadas_proprio": premiadas_total,
                "meses_proprio": meses_total,
                "chegaram": chegaram,
                "por_melhor": {str(i): por_melhor[i] for i in range(combo + 1) if por_melhor[i]},
                "eventos": {str(i): eventos[i] for i in range(combo + 1) if eventos[i]},
                "maiores_total": chegaram,
                "segundos": round(time.perf_counter() - inicio, 2),
            },
            "pastas": pastas,
            "maiores": maiores,
        }

    def _analise_retroativa_classica(self) -> Dict[str, Any]:
        """Compara cada aposta salva só com concursos anteriores da mesma modalidade."""
        import time

        inicio = time.perf_counter()
        cache = self._cache_sorteios_retro()
        if not cache:
            return {"sucesso": False, "mensagem": "Nenhum sorteio no banco. Sincronize na página inicial."}
        arquivos = self._arquivos_retroativos()
        if not arquivos:
            return {"sucesso": False, "mensagem": "Nenhum apostas.json encontrado nas pastas desta modalidade."}

        ranking: List[Dict[str, Any]] = []
        grupos: Dict[str, Dict[str, Any]] = {}
        ignoradas = 0
        tem_mes = bool(self.cfg.get("has_mes"))
        for origem, concurso_origem, caminho in arquivos:
            try:
                apostas = self._ler_apostas_origem(caminho)
            except (OSError, json.JSONDecodeError):
                ignoradas += 1
                continue
            for idx, aposta in enumerate(apostas, 1):
                if not isinstance(aposta, dict):
                    ignoradas += 1
                    continue
                numeros = aposta.get("numeros", [])
                if isinstance(numeros, str):
                    numeros = [int(x) for x in re.findall(r"\d+", numeros)]
                preparado = self._preparar_retro(numeros)
                if preparado is None:
                    ignoradas += 1
                    continue
                freq = [0] * (self.combo + 1)
                soma = 0
                n = 0
                melhor = 0
                real = None
                meses = 0
                mes_aposta = _mes_num(aposta.get("mes")) if tem_mes else None
                for draw in cache:
                    concurso = draw["concurso"]
                    if concurso > concurso_origem:
                        break
                    ac, _hits = self._acertos_retro(preparado, draw, False)
                    if concurso == concurso_origem:
                        real = ac
                        continue
                    if ac >= len(freq):
                        ac = len(freq) - 1
                    freq[ac] += 1
                    soma += ac
                    n += 1
                    if ac > melhor:
                        melhor = ac
                    if mes_aposta is not None and draw.get("mes_num") == mes_aposta:
                        meses += 1
                numeros_out = preparado[1]
                item = {
                    "origem": origem,
                    "concurso_origem": concurso_origem,
                    "numero": aposta.get("numero", idx),
                    "numeros": numeros_out,
                    "mes": aposta.get("mes"),
                    "trevos": aposta.get("trevos") or [],
                    "time": aposta.get("time") or aposta.get("time_coracao"),
                    "melhor": melhor,
                    "no_melhor": freq[melhor] if n and melhor < len(freq) else 0,
                    "media": round(soma / n, 2) if n else 0.0,
                    "concursos": n,
                    "freq": freq,
                    "real": real,
                    "meses": meses if tem_mes else None,
                }
                ranking.append(item)
                grupo = grupos.setdefault(origem, {
                    "origem": origem,
                    "concurso_origem": concurso_origem,
                    "apostas": 0,
                    "melhor": 0,
                    "soma_media": 0.0,
                })
                grupo["apostas"] += 1
                grupo["soma_media"] += item["media"]
                if melhor > grupo["melhor"]:
                    grupo["melhor"] = melhor

        ranking.sort(key=lambda a: (-a["melhor"], -a["no_melhor"], -a["media"], -a["concurso_origem"], a["numero"]))
        conjuntos = []
        for grupo in grupos.values():
            qtd = grupo["apostas"] or 1
            conjuntos.append({
                "origem": grupo["origem"],
                "concurso_origem": grupo["concurso_origem"],
                "apostas": grupo["apostas"],
                "melhor": grupo["melhor"],
                "media": round(grupo["soma_media"] / qtd, 2),
            })
        conjuntos.sort(key=lambda g: (-g["melhor"], -g["media"], -g["concurso_origem"]))
        return {
            "sucesso": True,
            "modalidade": self.cfg["nome"],
            "combo": self.combo,
            "resumo": {
                "total_apostas": len(ranking),
                "ignoradas": ignoradas,
                "arquivos": len(arquivos),
                "sorteios_banco": len(cache),
                "segundos": round(time.perf_counter() - inicio, 2),
            },
            "conjuntos": conjuntos,
            "ranking": ranking,
        }

    def detalhe_retroativo(self, origem: str, numero_aposta: int, arquivo: Optional[str] = None) -> Dict[str, Any]:
        caminho, erro, concurso_origem = self._caminho_json_origem(origem, arquivo)
        if erro:
            return {"sucesso": False, "mensagem": erro}
        arquivo = caminho
        try:
            apostas = self._ler_apostas_origem(arquivo)
        except (OSError, json.JSONDecodeError) as e:
            return {"sucesso": False, "mensagem": str(e)}
        escolhida = None
        for idx, aposta in enumerate(apostas, 1):
            if isinstance(aposta, dict) and int(aposta.get("numero", idx)) == int(numero_aposta):
                escolhida = aposta
                break
        if not escolhida:
            return {"sucesso": False, "mensagem": f"Aposta {numero_aposta} não encontrada em {origem}."}
        numeros = escolhida.get("numeros", [])
        if isinstance(numeros, str):
            numeros = [int(x) for x in re.findall(r"\d+", numeros)]
        preparado = self._preparar_retro(numeros)
        if preparado is None:
            return {"sucesso": False, "mensagem": "Aposta fora do volante desta modalidade."}
        cache = self._cache_sorteios_retro()
        fmt = (lambda n: str(n)) if self.cfg["key"] == "supersete" else (lambda n: f"{int(n):02d}")
        direta = self._varredura_direta()
        min_premio = self._min_faixa()
        real = None
        linhas = []
        for draw in cache:
            concurso = draw["concurso"]
            if not direta and concurso > concurso_origem:
                break
            ac, hits = self._acertos_retro(preparado, draw, True)
            mes_ok = False
            if self.cfg.get("has_mes"):
                mes_aposta = _mes_num(escolhida.get("mes"))
                mes_ok = mes_aposta is not None and draw.get("mes_num") == mes_aposta
            linha = {
                "concurso": concurso,
                "data": _fmt_data_sorteio(draw.get("data")),
                "acertos": ac,
                "coincidiram": [fmt(n) for n in hits],
                "sorteadas": [fmt(n) for n in draw["dezenas"]],
                "mes_ok": mes_ok,
                "faixa": _texto_acerto(ac, mes_ok),
            }
            if concurso == concurso_origem:
                real = linha
                continue
            if direta and ac < min_premio:
                continue
            linhas.append(linha)
        linhas.sort(key=lambda row: (-row["acertos"], -row["concurso"]))
        aviso = None
        if direta and len(linhas) > 300:
            aviso = f"Mostrando 300 de {len(linhas)} concursos com {min_premio} dezenas ou mais."
            linhas = linhas[:300]
        elif direta:
            aviso = f"Concursos em que esta aposta fez {min_premio} dezenas ou mais, do {cache[0]['concurso'] if cache else 1} ao atual."
        return {
            "sucesso": True,
            "modalidade": self.cfg["nome"],
            "origem": origem,
            "concurso_origem": concurso_origem,
            "numero": int(numero_aposta),
            "numeros": [fmt(n) for n in preparado[1]],
            "mes": escolhida.get("mes"),
            "arquivo": os.path.basename(arquivo) if arquivo else None,
            "min_acertos": min_premio if direta else None,
            "aviso": aviso,
            "real": real,
            "comparacoes": linhas,
        }

    def _assinatura_abs_pasta(self) -> Tuple:
        partes = []
        for origem, _numero, caminho in self._arquivos_retroativos():
            try:
                st = os.stat(caminho)
            except OSError:
                continue
            partes.append((origem, st.st_mtime_ns, st.st_size))
        return tuple(partes)

    def _cache_abs_pasta(self) -> Dict[str, Any]:
        """Uma leitura da pasta serve a frequência e o resumo ABS ≤ 20."""
        chave = self.cfg["key"]
        assinatura = self._assinatura_abs_pasta()
        with _ABS_PASTA_LOCK:
            atual = _ABS_PASTA_CACHE.get(chave)
            if atual and atual.get("assinatura") == assinatura:
                return atual
            pacote = self._varrer_abs_pasta()
            pacote["assinatura"] = assinatura
            _ABS_PASTA_CACHE[chave] = pacote
            return pacote

    def _varrer_abs_pasta(self) -> Dict[str, Any]:
        """ABS de cada aposta da pasta. Guarda as linhas com ABS ≤ 20 para o histórico."""
        arquivos = self._arquivos_retroativos()
        vazio = {
            "max_abs": 0,
            "total_apostas": 0,
            "total_concursos": 0,
            "contagem": {},
            "linhas": [],
        }
        if not arquivos:
            return vazio
        numeros = sorted({numero for _origem, numero, _caminho in arquivos})
        sorteios = {
            int(s.concurso): s
            for s in self.Sorteo.query.filter(self.Sorteo.concurso.in_(numeros)).all()
        }
        posicional = _scoring_positional(self.cfg)
        combo = int(self.combo)
        tem_mes = bool(self.cfg.get("has_mes"))
        tem_time = bool(self.cfg.get("has_time"))
        tem_trevos = bool(self.cfg.get("has_trevos"))
        dois = bool(self.cfg.get("dois_sorteios"))
        desenhos: Dict[int, Dict[str, Any]] = {}
        for numero, sorteio in sorteios.items():
            dezenas = []
            for n in _sorteadas(sorteio, self.cfg):
                try:
                    dezenas.append(int(n))
                except (TypeError, ValueError):
                    continue
            if not dezenas:
                continue
            item = {
                "dezenas": dezenas,
                "comparar": list(dezenas) if posicional else sorted(dezenas),
                "conjunto": set(dezenas),
                "data": _fmt_data_sorteio(getattr(sorteio, "data", None)),
                "mes": _mes_do_sorteio(sorteio, self.cfg),
            }
            if dois and hasattr(sorteio, "sorteio2_lista"):
                item["sorteio2"] = [int(n) for n in sorteio.sorteio2_lista()]
            if tem_trevos and hasattr(sorteio, "trevos_lista"):
                item["trevos"] = [int(n) for n in sorteio.trevos_lista()]
            if tem_time:
                item["time"] = getattr(sorteio, "time_nome", None) or getattr(sorteio, "time_num", None)
            desenhos[numero] = item

        contagem: Dict[int, int] = {}
        linhas: List[Tuple] = []
        total_apostas = 0
        concursos_usados: Set[int] = set()
        for origem, numero, caminho in arquivos:
            desenho = desenhos.get(numero)
            if not desenho:
                continue
            try:
                apostas = self._ler_apostas_origem(caminho)
            except (OSError, json.JSONDecodeError):
                continue
            comparar = desenho["comparar"]
            oficiais = len(comparar)
            if oficiais <= 0:
                continue
            usou = False
            for idx, aposta in enumerate(apostas, 1):
                if not isinstance(aposta, dict):
                    continue
                bruto = aposta.get("numeros")
                if isinstance(bruto, str):
                    bruto = re.findall(r"\d+", bruto)
                if not bruto:
                    continue
                nums: List[int] = []
                for n in bruto:
                    try:
                        nums.append(int(n))
                    except (TypeError, ValueError):
                        continue
                if len(nums) < oficiais:
                    continue
                seq = list(nums[:oficiais]) if posicional else sorted(nums)[:oficiais]
                deltas = tuple(int(seq[i]) - int(comparar[i]) for i in range(oficiais))
                soma = 0
                for delta in deltas:
                    soma += abs(delta)
                contagem[soma] = contagem.get(soma, 0) + 1
                total_apostas += 1
                usou = True
                if soma > _ABS_GUARDAR:
                    continue
                try:
                    numero_aposta = int(aposta.get("numero") or idx)
                except (TypeError, ValueError):
                    numero_aposta = idx
                mes_aposta = aposta.get("mes")
                mes_ok = False
                if tem_mes:
                    n_ap = _mes_num(mes_aposta)
                    n_so = _mes_num(desenho.get("mes"))
                    mes_ok = n_ap is not None and n_so is not None and n_ap == n_so
                extras = {}
                if dois:
                    extras["sorteio2"] = desenho.get("sorteio2") or []
                if tem_trevos:
                    extras["trevos_sorteio"] = desenho.get("trevos") or []
                    extras["trevos_aposta"] = aposta.get("trevos") or []
                if posicional:
                    acertos = sum(1 for i in range(oficiais) if int(seq[i]) == int(comparar[i]))
                    _minimo, rotulo = _faixa_combo(acertos, True, self.cfg)
                    faixas = (rotulo,) if rotulo and rotulo != "Mês" else ()
                else:
                    faixas = _faixas_marcadas(nums, desenho["conjunto"], self.cfg, mes_ok, extras)
                time_ok = False
                if tem_time:
                    time_ok = _time_confere(
                        aposta.get("time") or aposta.get("time_coracao"),
                        desenho.get("time"),
                    )
                rotulo_concurso = origem if "/" in origem else str(numero)
                linhas.append((
                    soma,
                    int(numero),
                    numero_aposta,
                    desenho["data"],
                    rotulo_concurso,
                    mes_aposta,
                    desenho.get("mes"),
                    tuple(int(n) for n in seq),
                    tuple(int(n) for n in comparar),
                    deltas,
                    faixas,
                    mes_ok,
                    time_ok,
                ))
            if usou:
                concursos_usados.add(numero)
        linhas.sort(key=lambda row: (row[0], -row[1], row[2], row[4]))
        max_abs = max(contagem) if contagem else 0
        return {
            "max_abs": max_abs,
            "total_apostas": total_apostas,
            "total_concursos": len(concursos_usados),
            "contagem": contagem,
            "linhas": linhas,
        }

    def frequencia_abs_pasta(self) -> Dict[str, Any]:
        """Conta o ABS posicional de cada aposta da pasta, do primeiro concurso ao último."""
        pacote = self._cache_abs_pasta()
        max_abs = int(pacote["max_abs"] or 0)
        contagem = pacote["contagem"]
        return {
            "sucesso": True,
            "max_abs": max_abs,
            "total_apostas": pacote["total_apostas"],
            "total_concursos": pacote["total_concursos"],
            "contagem": {str(i): int(contagem.get(i, 0)) for i in range(max_abs + 1)},
        }

    def resumo_abs_historico_pasta(self, max_abs: int = _ABS_GUARDAR, pagina: int = 1, por_pagina: int = _ABS_POR_PAGINA) -> Dict[str, Any]:
        """Página do resumo ABS ≤ 20 de todas as apostas da pasta, melhores primeiro."""
        try:
            teto = int(max_abs)
        except (TypeError, ValueError):
            teto = _ABS_GUARDAR
        teto = max(0, min(teto, _ABS_GUARDAR))
        try:
            pagina = int(pagina)
        except (TypeError, ValueError):
            pagina = 1
        try:
            por_pagina = int(por_pagina)
        except (TypeError, ValueError):
            por_pagina = _ABS_POR_PAGINA
        por_pagina = _ABS_POR_PAGINA if por_pagina != _ABS_POR_PAGINA else por_pagina
        if pagina < 1:
            pagina = 1
        pacote = self._cache_abs_pasta()
        linhas = pacote["linhas"]
        if teto < _ABS_GUARDAR:
            linhas = [row for row in linhas if row[0] <= teto]
        total_filtradas = len(linhas)
        total_paginas = max(1, (total_filtradas + por_pagina - 1) // por_pagina) if total_filtradas else 1
        if pagina > total_paginas:
            pagina = total_paginas
        inicio = (pagina - 1) * por_pagina
        fatia = linhas[inicio:inicio + por_pagina]
        saida = []
        for row in fatia:
            saida.append({
                "abs": row[0],
                "concurso": row[1],
                "numero": row[2],
                "data": row[3],
                "concurso_label": row[4],
                "mes": row[5],
                "mes_sorteado": row[6],
                "jogados": list(row[7]),
                "sorteados": list(row[8]),
                "deltas": list(row[9]),
                "faixas": list(row[10]),
                "mes_ok": row[11],
                "time_ok": row[12],
            })
        return {
            "sucesso": True,
            "max_abs": teto,
            "total_apostas_validas": pacote["total_apostas"],
            "total_apostas_filtradas": total_filtradas,
            "total_concursos": pacote["total_concursos"],
            "pagina": pagina,
            "por_pagina": por_pagina,
            "total_paginas": total_paginas,
            "linhas": saida,
        }


_MAX_TEXTO_APOSTAS = 1_500_000


def _gravar_atomico(caminho: str, conteudo: str) -> None:
    pasta = os.path.dirname(caminho)
    fd, tmp = tempfile.mkstemp(dir=pasta, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(conteudo)
        os.replace(tmp, caminho)
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _destino_concurso(cfg: dict, numero_concurso, base_dir: Optional[str] = None):
    """Valida o número e devolve (numero, slug, pasta) ou um erro já pronto para a API."""
    try:
        numero = int(numero_concurso)
    except (TypeError, ValueError):
        return None, {"sucesso": False, "mensagem": "Informe o número do concurso."}
    if numero < 1 or numero > 999999:
        return None, {"sucesso": False, "mensagem": "Número de concurso inválido."}

    slug = cfg.get("pasta_apostas") or cfg["key"]
    if not re.fullmatch(r"[a-z0-9\-]+", slug or ""):
        return None, {"sucesso": False, "mensagem": "Pasta da modalidade inválida."}

    base = base_dir or pasta_modalidade(cfg)
    pasta = os.path.join(base, str(numero))
    try:
        base_real = os.path.realpath(base)
        pasta_real = os.path.realpath(pasta)
        if os.path.commonpath([base_real, pasta_real]) != base_real:
            return None, {"sucesso": False, "mensagem": "Caminho do concurso recusado."}
    except ValueError:
        return None, {"sucesso": False, "mensagem": "Caminho do concurso recusado."}
    return (numero, slug, base, pasta), None


def _texto_canonico_salvo(cfg: dict, pasta: str) -> str:
    from .conversor_service import ConversorApostasService

    json_path = os.path.join(pasta, "apostas.json")
    txt_path = os.path.join(pasta, "apostas.txt")
    svc = ConversorApostasService(cfg["key"])
    if os.path.isfile(json_path):
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                atual = json.load(f)
            if isinstance(atual, dict):
                return svc.json_para_texto(svc.normalizar_json(atual)).strip()
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            pass
    if os.path.isfile(txt_path):
        try:
            with open(txt_path, "r", encoding="utf-8") as f:
                return f.read().strip()
        except OSError:
            return ""
    return ""


def ler_apostas_da_pasta(
    cfg: dict,
    numero_concurso,
    base_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """Lê as apostas já gravadas do concurso, uma por linha."""
    alvo, erro = _destino_concurso(cfg, numero_concurso, base_dir)
    if erro:
        return erro
    numero, slug, _base, pasta = alvo
    txt_path = os.path.join(pasta, "apostas.txt")
    json_path = os.path.join(pasta, "apostas.json")
    existe = os.path.isfile(txt_path) or os.path.isfile(json_path)
    texto = _texto_canonico_salvo(cfg, pasta) if existe else ""
    linhas = [ln for ln in texto.splitlines() if ln.strip()]
    return {
        "sucesso": True,
        "existe": bool(existe and linhas),
        "numero_concurso": numero,
        "texto": "\n".join(linhas),
        "total_apostas": len(linhas),
        "pasta": f"{slug}/{numero}",
    }


def salvar_apostas_na_pasta(
    cfg: dict,
    numero_concurso,
    texto: str,
    substituir: bool = False,
    incluir: bool = False,
    base_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """Cria a pasta do concurso e grava apostas.txt + apostas.json a partir do texto colado."""
    alvo, erro = _destino_concurso(cfg, numero_concurso, base_dir)
    if erro:
        return erro
    numero, slug, base, pasta = alvo

    texto = (texto or "").strip()
    if not texto:
        return {"sucesso": False, "mensagem": "Informe ao menos uma aposta."}
    if len(texto) > _MAX_TEXTO_APOSTAS:
        return {"sucesso": False, "mensagem": "O texto das apostas passou do limite."}

    from .conversor_service import ConversorApostasService

    txt_path = os.path.join(pasta, "apostas.txt")
    json_path = os.path.join(pasta, "apostas.json")
    existe = os.path.isfile(txt_path) or os.path.isfile(json_path)
    if existe and incluir:
        atual = _texto_canonico_salvo(cfg, pasta)
        texto = (atual + "\n" + texto).strip() if atual else texto
        if len(texto) > _MAX_TEXTO_APOSTAS:
            return {"sucesso": False, "mensagem": "O texto das apostas passou do limite."}
        substituir = True

    svc = ConversorApostasService(cfg["key"])
    dados = svc.texto_para_json(texto, numero)
    validacao = svc.validar_apostas(dados)
    if not validacao["valido"]:
        return {
            "sucesso": False,
            "mensagem": validacao["erros"][0] if validacao["erros"] else "Apostas inválidas.",
            "erros": validacao["erros"][:30],
            "avisos": validacao["avisos"][:30],
        }

    os.makedirs(base, exist_ok=True)
    if existe and not substituir:
        total_atual = 0
        if os.path.isfile(json_path):
            try:
                with open(json_path, "r", encoding="utf-8") as f:
                    atual = json.load(f)
                if isinstance(atual, dict):
                    total_atual = len(atual.get("apostas") or [])
            except (OSError, json.JSONDecodeError, TypeError):
                total_atual = 0
        detalhe = f" ({total_atual} apostas)" if total_atual else ""
        return {
            "sucesso": False,
            "ja_existe": True,
            "numero_concurso": numero,
            "total_apostas_atual": total_atual,
            "mensagem": f"O concurso {numero} já tem apostas salvas{detalhe}.",
        }

    os.makedirs(pasta, exist_ok=True)
    texto_out = svc.json_para_texto(dados)
    if texto_out and not texto_out.endswith("\n"):
        texto_out += "\n"
    json_out = svc.formatar_json_download(dados)
    if not json_out.endswith("\n"):
        json_out += "\n"
    _gravar_atomico(txt_path, texto_out)
    _gravar_atomico(json_path, json_out)
    texto_out = texto_out.rstrip("\n")
    return {
        "sucesso": True,
        "numero_concurso": numero,
        "total_apostas": validacao["total_apostas"],
        "avisos": validacao["avisos"][:30],
        "pasta": f"{slug}/{numero}",
        "substituido": bool(existe),
        "incluido": bool(incluir and existe),
        "texto": texto_out,
        "mensagem": (
            f"{validacao['total_apostas']} apostas gravadas em {slug}/{numero}."
        ),
    }


def proximo_concurso(modality_key: str) -> Dict[str, Any]:
    cfg = get_conf(modality_key)
    Sorteo = _load_sorteio_model(cfg)
    ultimo = db.session.query(func.max(Sorteo.concurso)).scalar()
    if ultimo is None:
        return {"sucesso": False, "erro": "Nenhum concurso no banco. Sincronize na página inicial."}
    ultimo = int(ultimo)
    return {"sucesso": True, "ultimo_concurso_banco": ultimo, "proximo_concurso": ultimo + 1}
