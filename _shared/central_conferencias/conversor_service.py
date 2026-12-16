# -*- coding: utf-8 -*-
"""Conversor TXT ↔ JSON parametrizado por modalidade."""
import json
import re
from typing import Dict, List, Optional, Tuple

from .config import get_conf

MESES_ABREV = {
    1: "Jan", 2: "Fev", 3: "Mar", 4: "Abr", 5: "Mai", 6: "Jun",
    7: "Jul", 8: "Ago", 9: "Set", 10: "Out", 11: "Nov", 12: "Dez",
}

_MES_LOOKUP = {
    "1": "Jan", "jan": "Jan", "janeiro": "Jan",
    "2": "Fev", "fev": "Fev", "fevereiro": "Fev",
    "3": "Mar", "mar": "Mar", "marco": "Mar", "março": "Mar",
    "4": "Abr", "abr": "Abr", "abril": "Abr",
    "5": "Mai", "mai": "Mai", "maio": "Mai",
    "6": "Jun", "jun": "Jun", "junho": "Jun",
    "7": "Jul", "jul": "Jul", "julho": "Jul",
    "8": "Ago", "ago": "Ago", "agosto": "Ago",
    "9": "Set", "set": "Set", "setembro": "Set",
    "10": "Out", "out": "Out", "outubro": "Out",
    "11": "Nov", "nov": "Nov", "novembro": "Nov",
    "12": "Dez", "dez": "Dez", "dezembro": "Dez",
}

# T:03-06 | T 03 06 | T:3-6  (não confundir com Time:…)
_TREVO_RE = re.compile(r"(?i)\bT\s*:?\s*((?:\d{1,2}(?:\s*-\s*|\s+))*\d{1,2})")
_TIME_MARK_RE = re.compile(r"(?i)\b(?:time|tm)\s*:\s*(.+)$")


def _strip_accents(texto: str) -> str:
    table = str.maketrans({
        "á": "a", "à": "a", "â": "a", "ã": "a", "ä": "a",
        "é": "e", "ê": "e", "ë": "e",
        "í": "i", "î": "i", "ï": "i",
        "ó": "o", "ô": "o", "õ": "o", "ö": "o",
        "ú": "u", "û": "u", "ü": "u",
        "ç": "c",
        "Á": "A", "À": "A", "Â": "A", "Ã": "A", "Ä": "A",
        "É": "E", "Ê": "E", "Ë": "E",
        "Í": "I", "Î": "I", "Ï": "I",
        "Ó": "O", "Ô": "O", "Õ": "O", "Ö": "O",
        "Ú": "U", "Û": "U", "Ü": "U",
        "Ç": "C",
    })
    return (texto or "").translate(table)


def _norm_time_key(texto: str) -> str:
    return re.sub(r"\s+", " ", _strip_accents(str(texto or "")).strip().lower())


def _catalogo_times() -> Dict[int, str]:
    try:
        from simulador_globo.dados_times import TIMES_DO_CORACAO
        return {int(k): str(v) for k, v in TIMES_DO_CORACAO.items()}
    except Exception:
        return {}


_TIMES_BY_NUM: Dict[int, str] = {}
_TIMES_BY_NORM: Dict[str, str] = {}
_TIMES_NORMS_SORTED: List[str] = []


def _ensure_times_index() -> None:
    global _TIMES_BY_NUM, _TIMES_BY_NORM, _TIMES_NORMS_SORTED
    if _TIMES_BY_NUM:
        return
    _TIMES_BY_NUM = _catalogo_times()
    by_norm: Dict[str, str] = {}
    for nome in _TIMES_BY_NUM.values():
        key = _norm_time_key(nome)
        if key:
            by_norm[key] = nome
    _TIMES_BY_NORM = by_norm
    _TIMES_NORMS_SORTED = sorted(by_norm.keys(), key=len, reverse=True)


def normalizar_time(valor) -> Optional[str]:
    """Devolve o nome canônico do Time do Coração, ou o texto limpo se não estiver no catálogo."""
    if valor is None or valor == "":
        return None
    _ensure_times_index()
    if isinstance(valor, int):
        return _TIMES_BY_NUM.get(valor) or None
    texto = str(valor).strip()
    if not texto:
        return None
    if re.fullmatch(r"\d{1,2}", texto):
        return _TIMES_BY_NUM.get(int(texto)) or None
    key = _norm_time_key(texto)
    if key in _TIMES_BY_NORM:
        return _TIMES_BY_NORM[key]
    # Aceita nomes oficiais novos (ex.: fora do catálogo local).
    return re.sub(r"\s+", " ", texto).strip() or None


def normalizar_mes(valor) -> Optional[str]:
    """Converte nome, abreviação ou número (1–12) para abreviação canônica (Jan…Dez)."""
    if valor is None or valor == "":
        return None
    if isinstance(valor, int):
        return MESES_ABREV.get(valor)
    key = str(valor).strip().lower().replace("ç", "c")
    if not key:
        return None
    if key in _MES_LOOKUP:
        return _MES_LOOKUP[key]
    if key[:3] in _MES_LOOKUP:
        return _MES_LOOKUP[key[:3]]
    return None


def normalizar_trevos(valor, trevo_min: int = 1, trevo_max: int = 6) -> List[int]:
    """Aceita lista, string '03-06' / '3 6' / 'T:03-06' e devolve trevos únicos ordenados."""
    if valor is None or valor == "":
        return []
    if isinstance(valor, (list, tuple, set)):
        brutos = list(valor)
    else:
        texto = str(valor).strip()
        m = _TREVO_RE.search(texto)
        if m:
            texto = m.group(1)
        brutos = re.findall(r"\d+", texto)
    out = []
    vistos = set()
    for item in brutos:
        try:
            n = int(item)
        except (TypeError, ValueError):
            continue
        if trevo_min <= n <= trevo_max and n not in vistos:
            vistos.add(n)
            out.append(n)
    out.sort()
    return out


class ConversorApostasService:
    def __init__(self, modality_key: str):
        self.cfg = get_conf(modality_key)
        self.min_d = self.cfg["pick_min"]
        self.max_d = self.cfg["pick_max"]
        self.dmin = self.cfg["dezena_min"]
        self.dmax = self.cfg["dezena_max"]
        self.has_mes = bool(self.cfg.get("has_mes"))
        self.has_trevos = bool(self.cfg.get("has_trevos"))
        self.has_time = bool(self.cfg.get("has_time"))
        self.trevo_min = int(self.cfg.get("trevo_min") or 1)
        self.trevo_max = int(self.cfg.get("trevo_max") or 6)
        self.trevo_pick_min = int(self.cfg.get("trevo_pick_min") or 2)
        self.trevo_pick_max = int(self.cfg.get("trevo_pick_max") or 6)
        if self.has_time:
            _ensure_times_index()

    def extrair_numeros_linha(self, linha: str) -> List[int]:
        resultado = []
        for num_str in re.findall(r"\d+", linha):
            try:
                num = int(num_str)
                if self.dmin <= num <= self.dmax:
                    resultado.append(num)
            except ValueError:
                continue
        return resultado

    def extrair_mes_linha(self, linha: str) -> Optional[str]:
        for tok in re.findall(r"[A-Za-zÀ-ÿ]+", linha or ""):
            mes = normalizar_mes(tok)
            if mes:
                return mes
        return None

    def extrair_trevos_linha(self, linha: str) -> Tuple[List[int], str]:
        """Separa marcador T:… da linha e devolve (trevos, linha_sem_trevos)."""
        m = _TREVO_RE.search(linha or "")
        if not m:
            return [], linha or ""
        trevos = normalizar_trevos(m.group(1), self.trevo_min, self.trevo_max)
        resto = ((linha or "")[: m.start()] + (linha or "")[m.end() :]).strip()
        return trevos, resto

    def extrair_time_linha(self, linha: str) -> Tuple[Optional[str], str]:
        """Separa Time:… ou nome do catálogo no fim da linha."""
        texto = linha or ""
        m = _TIME_MARK_RE.search(texto.strip())
        if m:
            nome = normalizar_time(m.group(1).strip())
            resto = texto[: m.start()].strip()
            return nome, resto
        _ensure_times_index()
        lower = _norm_time_key(texto)
        for key in _TIMES_NORMS_SORTED:
            if lower == key or lower.endswith(" " + key):
                # Corta o sufixo pelo tamanho aproximado em caracteres originais.
                nome = _TIMES_BY_NORM[key]
                # Remove o nome canônico (ou variação) do fim.
                padrao = re.compile(
                    r"(?i)(?:^|\s)" + re.escape(nome) + r"\s*$"
                )
                if padrao.search(texto):
                    resto = padrao.sub("", texto).strip()
                    return nome, resto
                # Fallback: corta pelos últimos len(key) tokens normalizados.
                partes = texto.strip().split()
                for i in range(len(partes)):
                    sufixo = _norm_time_key(" ".join(partes[i:]))
                    if sufixo == key:
                        return nome, " ".join(partes[:i]).strip()
        return None, texto

    def _aposta_item(
        self,
        numero: int,
        numeros: List[int],
        mes: Optional[str] = None,
        trevos: Optional[List[int]] = None,
        time: Optional[str] = None,
    ) -> Dict:
        item = {"numero": numero, "numeros": numeros}
        if mes:
            item["mes"] = mes
        if trevos:
            item["trevos"] = list(trevos)
        if time:
            item["time"] = time
        return item

    def texto_para_json(self, texto: str, concurso: int) -> Dict:
        if self.has_mes or self.has_trevos or self.has_time:
            return self._texto_para_json_por_linha(texto, concurso)

        linhas = texto.strip().split("\n")
        apostas = []
        numero_aposta = 1
        buffer: List[int] = []

        for linha in linhas:
            linha = linha.strip()
            if not linha:
                continue
            numeros_linha = self.extrair_numeros_linha(linha)
            if numeros_linha:
                buffer.extend(numeros_linha)
            while len(buffer) >= self.min_d:
                qtd = min(len(buffer), self.max_d)
                apostas.append({"numero": numero_aposta, "numeros": buffer[:qtd]})
                numero_aposta += 1
                buffer = buffer[qtd:]

        return {"concurso": concurso, "apostas": apostas}

    def _texto_para_json_por_linha(self, texto: str, concurso: int) -> Dict:
        """Uma linha = uma aposta (mês, trevos e/ou time opcionais na mesma linha)."""
        apostas = []
        numero_aposta = 1
        for linha in texto.strip().split("\n"):
            linha = linha.strip()
            if not linha:
                continue
            corpo = linha
            trevos: List[int] = []
            time_nome: Optional[str] = None
            if self.has_time:
                time_nome, corpo = self.extrair_time_linha(corpo)
            if self.has_trevos:
                trevos, corpo = self.extrair_trevos_linha(corpo)
            numeros = self.extrair_numeros_linha(corpo)
            if not numeros:
                continue
            # Mantém a ordem da linha (Timemania/Lotomania etc. podem repetir? não — unique)
            if self.cfg.get("key") != "supersete":
                vistos = set()
                unicos = []
                for n in numeros:
                    if n not in vistos:
                        vistos.add(n)
                        unicos.append(n)
                numeros = unicos
            mes = self.extrair_mes_linha(corpo) if self.has_mes else None
            apostas.append(self._aposta_item(
                numero_aposta,
                numeros,
                mes=mes,
                trevos=trevos or None,
                time=time_nome,
            ))
            numero_aposta += 1
        return {"concurso": concurso, "apostas": apostas}

    def json_para_texto(self, dados_json: Dict) -> str:
        linhas = []
        for aposta in dados_json.get("apostas", []):
            numeros = aposta.get("numeros", [])
            if self.cfg["key"] == "supersete":
                linha = " ".join(str(n) for n in numeros)
            else:
                linha = " ".join(f"{n:02d}" for n in numeros)
            mes = normalizar_mes(aposta.get("mes"))
            if mes:
                linha = f"{linha} {mes}"
            trevos = normalizar_trevos(
                aposta.get("trevos"), self.trevo_min, self.trevo_max,
            ) if self.has_trevos else []
            if trevos:
                linha = f"{linha} T:" + "-".join(f"{n:02d}" for n in trevos)
            if self.has_time:
                time_nome = normalizar_time(
                    aposta.get("time") or aposta.get("time_coracao")
                )
                if time_nome:
                    linha = f"{linha} Time:{time_nome}"
            linhas.append(linha)
        return "\n".join(linhas)

    def _normalizar_aposta(self, aposta: Dict, idx: int) -> Dict:
        numeros = aposta.get("numeros", [])
        if isinstance(numeros, str):
            numeros = self.extrair_numeros_linha(numeros)
        trevos = None
        if self.has_trevos:
            trevos = normalizar_trevos(
                aposta.get("trevos"), self.trevo_min, self.trevo_max,
            ) or None
        time_nome = None
        if self.has_time:
            time_nome = normalizar_time(
                aposta.get("time") or aposta.get("time_coracao")
            )
        return self._aposta_item(
            aposta.get("numero", idx),
            numeros,
            mes=normalizar_mes(aposta.get("mes")),
            trevos=trevos,
            time=time_nome,
        )

    def normalizar_json(self, dados: Dict) -> Dict:
        apostas = []
        for i, aposta in enumerate(dados.get("apostas", []), 1):
            apostas.append(self._normalizar_aposta(aposta, i))
        return {"concurso": dados.get("concurso", 1), "apostas": apostas}

    def validar_apostas(self, dados: Dict) -> Dict:
        erros = []
        avisos = []
        apostas = dados.get("apostas", [])
        if not apostas:
            erros.append("Nenhuma aposta encontrada.")
        for ap in apostas:
            nums = ap.get("numeros", [])
            if len(nums) < self.min_d:
                erros.append(f"Aposta {ap.get('numero')}: mínimo {self.min_d} números.")
            if len(nums) > self.max_d:
                erros.append(f"Aposta {ap.get('numero')}: máximo {self.max_d} números.")
            for n in nums:
                if n < self.dmin or n > self.dmax:
                    erros.append(f"Aposta {ap.get('numero')}: número {n} fora do volante.")
            if self.has_mes and not ap.get("mes"):
                avisos.append(f"Aposta {ap.get('numero')}: mês não informado.")
            if self.has_trevos:
                trevos = normalizar_trevos(
                    ap.get("trevos"), self.trevo_min, self.trevo_max,
                )
                if not trevos:
                    erros.append(
                        f"Aposta {ap.get('numero')}: informe os trevos "
                        f"({self.trevo_pick_min} a {self.trevo_pick_max}, de "
                        f"{self.trevo_min} a {self.trevo_max})."
                    )
                elif len(trevos) < self.trevo_pick_min:
                    erros.append(
                        f"Aposta {ap.get('numero')}: mínimo {self.trevo_pick_min} trevos."
                    )
                elif len(trevos) > self.trevo_pick_max:
                    erros.append(
                        f"Aposta {ap.get('numero')}: máximo {self.trevo_pick_max} trevos."
                    )
            if self.has_time:
                time_nome = normalizar_time(
                    ap.get("time") or ap.get("time_coracao")
                )
                if not time_nome:
                    erros.append(
                        f"Aposta {ap.get('numero')}: informe o Time do Coração."
                    )
                elif len(set(nums)) != len(nums):
                    erros.append(
                        f"Aposta {ap.get('numero')}: dezenas repetidas na Timemania."
                    )
        return {
            "valido": len(erros) == 0,
            "erros": erros,
            "avisos": avisos,
            "total_apostas": len(apostas),
        }

    def processar_arquivo_upload(self, conteudo: str, tipo: str, concurso: int) -> Dict:
        try:
            if tipo == "json":
                dados = json.loads(conteudo)
                dados = self.normalizar_json(dados)
            else:
                dados = self.texto_para_json(conteudo, concurso)
            validacao = self.validar_apostas(dados)
            return {"sucesso": True, "dados": dados, "validacao": validacao}
        except Exception as e:
            return {"sucesso": False, "erro": str(e)}

    def formatar_json_download(self, dados: Dict) -> str:
        dados = self.normalizar_json(dados)
        apostas = dados.get("apostas") or []
        linhas = [
            "{",
            f'  "concurso": {int(dados.get("concurso") or 1)},',
            '  "apostas": [',
        ]
        for i, a in enumerate(apostas):
            nums = ", ".join(str(n) for n in a.get("numeros", []))
            mes = a.get("mes")
            mes_part = f', "mes": "{mes}"' if mes else ""
            trevos = a.get("trevos") or []
            trevos_part = ""
            if trevos:
                trevos_part = ', "trevos": [' + ", ".join(str(int(n)) for n in trevos) + "]"
            time_nome = a.get("time")
            time_part = ""
            if time_nome:
                time_esc = str(time_nome).replace("\\", "\\\\").replace('"', '\\"')
                time_part = f', "time": "{time_esc}"'
            virg = "," if i < len(apostas) - 1 else ""
            linhas.append(
                f'    {{"numero": {a.get("numero")}, "numeros": [{nums}]'
                f"{mes_part}{trevos_part}{time_part}}}{virg}"
            )
        linhas.extend(["  ]", "}"])
        return "\n".join(linhas)
