# -*- coding: utf-8 -*-
"""Extrai texto de arquivos de apostas. Não valida nem grava apostas."""
from __future__ import annotations

import io
import re
import struct
import zipfile
import zlib
from typing import List, Optional, Tuple
from xml.etree import ElementTree as ET

MAX_ARQUIVO_BYTES = 8 * 1024 * 1024
MAX_TEXTO_EXTRAIDO = 1_500_000
MAX_ZIP_ABERTO = 30 * 1024 * 1024
EXTENSOES_ACEITAS = (".txt", ".csv", ".docx", ".doc", ".xlsx", ".xls", ".pdf")

_W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


class ArquivoApostasErro(Exception):
    def __init__(self, mensagem: str):
        self.mensagem = mensagem
        super().__init__(mensagem)


def extensao_arquivo(nome: str) -> str:
    texto = str(nome or "").strip().lower()
    ponto = texto.rfind(".")
    return texto[ponto:] if ponto >= 0 else ""


def extrair_texto_arquivo(nome: str, dados: bytes) -> dict:
    """Devolve o texto extraído ou levanta ArquivoApostasErro."""
    if not dados:
        raise ArquivoApostasErro("O arquivo está vazio.")
    if len(dados) > MAX_ARQUIVO_BYTES:
        raise ArquivoApostasErro("O arquivo passou do limite de 8 MB.")

    ext = extensao_arquivo(nome)
    if ext not in EXTENSOES_ACEITAS:
        raise ArquivoApostasErro("Formato não suportado. Use TXT, CSV, DOCX, DOC, XLSX, XLS ou PDF.")

    try:
        if ext in (".txt", ".csv"):
            texto = _texto_simples(dados, csv=(ext == ".csv"))
        elif ext == ".docx" or (ext == ".doc" and dados.startswith(b"PK")):
            texto = _texto_docx(dados)
        elif ext == ".doc":
            texto = _texto_doc(dados)
        elif ext == ".xlsx" or (ext == ".xls" and dados.startswith(b"PK")):
            texto = _texto_xlsx(dados)
        elif ext == ".xls":
            texto = _texto_xls(dados)
        else:
            texto = _texto_pdf(dados)
    except ArquivoApostasErro:
        raise
    except Exception:
        raise ArquivoApostasErro("Não foi possível ler o arquivo. Ele pode estar corrompido.")

    texto = _normalizar_texto(texto)
    if not texto:
        raise ArquivoApostasErro("O arquivo não tem conteúdo legível.")
    if len(texto) > MAX_TEXTO_EXTRAIDO:
        raise ArquivoApostasErro("O texto extraído passou do limite aceito para as apostas.")
    if not re.search(r"\d", texto):
        raise ArquivoApostasErro("Nenhuma aposta identificável foi encontrada no arquivo.")
    return {"sucesso": True, "texto": texto, "formato": ext.lstrip(".")}


def _normalizar_texto(texto: str) -> str:
    linhas = []
    for linha in str(texto or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        limpa = re.sub(r"[ \t]+", " ", linha).strip()
        if limpa:
            linhas.append(limpa)
    return "\n".join(linhas)


def _decodificar_texto(dados: bytes) -> str:
    if dados.startswith(b"\xef\xbb\xbf"):
        return dados.decode("utf-8-sig")
    if dados.startswith(b"\xff\xfe") or dados.startswith(b"\xfe\xff"):
        return dados.decode("utf-16")
    try:
        return dados.decode("utf-8")
    except UnicodeDecodeError:
        pass
    try:
        from charset_normalizer import from_bytes

        melhor = from_bytes(dados).best()
        if melhor is not None:
            return str(melhor)
    except Exception:
        pass
    return dados.decode("cp1252")


def _texto_simples(dados: bytes, csv: bool) -> str:
    texto = _decodificar_texto(dados)
    if not csv:
        return texto
    linhas = []
    for linha in texto.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        bruta = linha.strip()
        if not bruta:
            continue
        partes = [p.strip().strip('"').strip("'") for p in re.split(r"[;,]", bruta)]
        partes = [p for p in partes if p]
        linhas.append(" ".join(partes) if partes else bruta)
    return "\n".join(linhas)


def _abrir_zip(dados: bytes) -> zipfile.ZipFile:
    try:
        zf = zipfile.ZipFile(io.BytesIO(dados))
    except zipfile.BadZipFile:
        raise ArquivoApostasErro("O arquivo está corrompido ou não é um documento válido.")
    total = 0
    for info in zf.infolist():
        nome = info.filename.replace("\\", "/")
        if nome.startswith("/") or ".." in nome.split("/"):
            raise ArquivoApostasErro("O arquivo contém um caminho interno inválido.")
        if info.file_size > MAX_ZIP_ABERTO:
            raise ArquivoApostasErro("O arquivo descompactado passou do limite aceito.")
        total += info.file_size
        if total > MAX_ZIP_ABERTO:
            raise ArquivoApostasErro("O arquivo descompactado passou do limite aceito.")
    return zf


def _texto_docx(dados: bytes) -> str:
    with _abrir_zip(dados) as zf:
        nomes = set(zf.namelist())
        if "word/document.xml" not in nomes:
            raise ArquivoApostasErro("O DOCX não tem o documento principal.")
        raiz = ET.fromstring(zf.read("word/document.xml"))
    paragrafos = []
    for paragrafo in raiz.iter(_W_NS + "p"):
        partes = []
        for no in paragrafo.iter():
            if no.tag == _W_NS + "t" and no.text:
                partes.append(no.text)
            elif no.tag == _W_NS + "tab":
                partes.append(" ")
        linha = "".join(partes).strip()
        if linha:
            paragrafos.append(linha)
    return "\n".join(paragrafos)


def _texto_xlsx(dados: bytes) -> str:
    try:
        from openpyxl import load_workbook
    except ImportError:
        raise ArquivoApostasErro("A leitura de XLSX não está disponível neste ambiente.")
    try:
        livro = load_workbook(io.BytesIO(dados), read_only=True, data_only=True)
    except Exception:
        raise ArquivoApostasErro("Não foi possível ler a planilha XLSX.")
    try:
        linhas = []
        for planilha in livro.worksheets:
            for row in planilha.iter_rows(values_only=True):
                celulas = [_celula_texto(valor) for valor in row]
                celulas = [c for c in celulas if c]
                if celulas:
                    linhas.append(" ".join(celulas))
            if linhas:
                break
        return "\n".join(linhas)
    finally:
        livro.close()


def _celula_texto(valor) -> str:
    if valor is None:
        return ""
    if isinstance(valor, bool):
        return ""
    if isinstance(valor, int):
        return str(valor)
    if isinstance(valor, float):
        if valor.is_integer():
            return str(int(valor))
        return str(valor).replace(".", ",")
    return str(valor).strip()


def _texto_pdf(dados: bytes) -> str:
    if not dados.startswith(b"%PDF"):
        raise ArquivoApostasErro("O PDF está corrompido ou não é um PDF válido.")
    if b"/Encrypt" in dados[:4096] or re.search(rb"/Encrypt\s+\d+\s+\d+\s+R", dados):
        raise ArquivoApostasErro("PDF protegido não pode ser lido.")
    trechos = []
    for cabeca, fluxo in _fluxos_pdf(dados):
        bruto = fluxo
        if b"/FlateDecode" in cabeca:
            try:
                bruto = zlib.decompress(fluxo)
            except zlib.error:
                continue
        elif b"/Filter" in cabeca:
            continue
        trechos.append(_texto_operadores_pdf(bruto))
    texto = "\n".join(t for t in trechos if t.strip())
    if not texto.strip():
        raise ArquivoApostasErro("O PDF não tem texto extraível. Envie um PDF com texto, ou um TXT.")
    return texto


def _fluxos_pdf(dados: bytes) -> List[Tuple[bytes, bytes]]:
    saida = []
    pos = 0
    while True:
        inicio = dados.find(b"stream", pos)
        if inicio < 0:
            break
        cabeca = dados[max(0, inicio - 500):inicio]
        corpo_ini = inicio + 6
        if dados[corpo_ini:corpo_ini + 2] == b"\r\n":
            corpo_ini += 2
        elif dados[corpo_ini:corpo_ini + 1] in (b"\n", b"\r"):
            corpo_ini += 1
        fim = dados.find(b"endstream", corpo_ini)
        if fim < 0:
            break
        fluxo = dados[corpo_ini:fim]
        if fluxo.endswith(b"\r\n"):
            fluxo = fluxo[:-2]
        elif fluxo.endswith(b"\n") or fluxo.endswith(b"\r"):
            fluxo = fluxo[:-1]
        saida.append((cabeca, fluxo))
        pos = fim + 9
    return saida


def _texto_operadores_pdf(conteudo: bytes) -> str:
    texto = conteudo.decode("latin-1", errors="ignore")
    partes = []
    for match in re.finditer(r"\((?:\\.|[^\\)])*\)\s*Tj|\[(.*?)\]\s*TJ", texto, re.S):
        bloco = match.group(0)
        if bloco.endswith("TJ"):
            interno = match.group(1) or ""
            pedacos = re.findall(r"\((?:\\.|[^\\)])*\)", interno)
            partes.append("".join(_pdf_literal(p) for p in pedacos))
        else:
            literal = re.search(r"\((?:\\.|[^\\)])*\)", bloco)
            if literal:
                partes.append(_pdf_literal(literal.group(0)))
        partes.append("\n")
    return "".join(partes)


def _pdf_literal(token: str) -> str:
    corpo = token[1:-1]
    corpo = corpo.replace(r"\n", "\n").replace(r"\r", "\n").replace(r"\t", " ")
    corpo = corpo.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
    corpo = re.sub(r"\\([0-7]{1,3})", lambda m: chr(int(m.group(1), 8)), corpo)
    return corpo


class _OleArquivo:
    def __init__(self, dados: bytes):
        if not dados.startswith(_OLE_MAGIC) or len(dados) < 512:
            raise ArquivoApostasErro("O arquivo está corrompido ou não é um documento válido.")
        self.dados = dados
        self.setor = 1 << struct.unpack_from("<H", dados, 30)[0]
        self.mini_setor = 1 << struct.unpack_from("<H", dados, 32)[0]
        self.mini_corte = struct.unpack_from("<I", dados, 56)[0]
        self.dir_inicio = struct.unpack_from("<i", dados, 48)[0]
        self.mini_fat_inicio = struct.unpack_from("<i", dados, 60)[0]
        self.mini_fat_qtd = struct.unpack_from("<I", dados, 64)[0]
        difat_inicio = struct.unpack_from("<i", dados, 68)[0]
        difat_qtd = struct.unpack_from("<I", dados, 72)[0]
        fat_ids = [struct.unpack_from("<i", dados, 76 + i * 4)[0] for i in range(109)]
        fat_ids = [n for n in fat_ids if n >= 0]
        prox = difat_inicio
        vistos = set()
        while prox >= 0 and difat_qtd and prox not in vistos:
            vistos.add(prox)
            bloco = self._setor(prox)
            entradas = self.setor // 4
            for i in range(entradas - 1):
                n = struct.unpack_from("<i", bloco, i * 4)[0]
                if n >= 0:
                    fat_ids.append(n)
            prox = struct.unpack_from("<i", bloco, (entradas - 1) * 4)[0]
        self.fat = []
        for sid in fat_ids:
            bloco = self._setor(sid)
            for i in range(self.setor // 4):
                self.fat.append(struct.unpack_from("<i", bloco, i * 4)[0])
        self.entradas = self._ler_diretorio()
        self.mini_fat = self._ler_mini_fat()
        raiz = self.entradas[0] if self.entradas else None
        self.mini_fluxo = self._ler_cadeia(raiz["inicio"], raiz["tamanho"]) if raiz else b""

    def _setor(self, indice: int) -> bytes:
        if indice < 0:
            raise ArquivoApostasErro("O arquivo está corrompido.")
        inicio = 512 + indice * self.setor
        fim = inicio + self.setor
        if fim > len(self.dados):
            raise ArquivoApostasErro("O arquivo está corrompido.")
        return self.dados[inicio:fim]

    def _cadeia_ids(self, inicio: int, tabela: List[int]) -> List[int]:
        ids = []
        atual = inicio
        vistos = set()
        while atual >= 0:
            if atual in vistos or atual >= len(tabela):
                raise ArquivoApostasErro("O arquivo está corrompido.")
            vistos.add(atual)
            ids.append(atual)
            atual = tabela[atual]
            if atual == -2:
                break
        return ids

    def _ler_cadeia(self, inicio: int, tamanho: int) -> bytes:
        if inicio < 0 or tamanho <= 0:
            return b""
        partes = [self._setor(i) for i in self._cadeia_ids(inicio, self.fat)]
        return b"".join(partes)[:tamanho]

    def _ler_diretorio(self) -> List[dict]:
        bruto = b"".join(self._setor(i) for i in self._cadeia_ids(self.dir_inicio, self.fat))
        entradas = []
        for off in range(0, len(bruto), 128):
            bloco = bruto[off:off + 128]
            if len(bloco) < 128:
                break
            nome_len = struct.unpack_from("<H", bloco, 64)[0]
            nome = bloco[:max(0, nome_len - 2)].decode("utf-16le", errors="ignore")
            entradas.append({
                "nome": nome,
                "tipo": bloco[66],
                "inicio": struct.unpack_from("<i", bloco, 116)[0],
                "tamanho": struct.unpack_from("<I", bloco, 120)[0],
            })
        return entradas

    def _ler_mini_fat(self) -> List[int]:
        if self.mini_fat_inicio < 0 or self.mini_fat_qtd <= 0:
            return []
        bruto = b"".join(self._setor(i) for i in self._cadeia_ids(self.mini_fat_inicio, self.fat))
        return [struct.unpack_from("<i", bruto, i * 4)[0] for i in range(len(bruto) // 4)]

    def fluxo(self, nome: str) -> bytes:
        alvo = nome.lower()
        for entrada in self.entradas:
            if entrada["tipo"] == 2 and entrada["nome"].lower() == alvo:
                if entrada["tamanho"] < self.mini_corte and self.mini_fat:
                    return self._ler_mini(entrada["inicio"], entrada["tamanho"])
                return self._ler_cadeia(entrada["inicio"], entrada["tamanho"])
        raise ArquivoApostasErro("O arquivo não tem o conteúdo esperado.")

    def _ler_mini(self, inicio: int, tamanho: int) -> bytes:
        partes = []
        atual = inicio
        vistos = set()
        while atual >= 0 and len(b"".join(partes)) < tamanho:
            if atual in vistos or atual >= len(self.mini_fat):
                raise ArquivoApostasErro("O arquivo está corrompido.")
            vistos.add(atual)
            off = atual * self.mini_setor
            partes.append(self.mini_fluxo[off:off + self.mini_setor])
            atual = self.mini_fat[atual]
            if atual == -2:
                break
        return b"".join(partes)[:tamanho]


def _texto_doc(dados: bytes) -> str:
    ole = _OleArquivo(dados)
    word = ole.fluxo("WordDocument")
    if len(word) < 0x01A6 or struct.unpack_from("<H", word, 0)[0] != 0xA5EC:
        raise ArquivoApostasErro("O DOC não pôde ser lido.")
    flags = struct.unpack_from("<H", word, 0x0A)[0]
    tabela_nome = "1Table" if flags & 0x0200 else "0Table"
    tabela = ole.fluxo(tabela_nome)
    fc_clx, lcb_clx = struct.unpack_from("<II", word, 0x01A2)
    if lcb_clx <= 0 or fc_clx < 0 or fc_clx + lcb_clx > len(tabela):
        raise ArquivoApostasErro("O DOC não tem texto extraível.")
    clx = tabela[fc_clx:fc_clx + lcb_clx]
    pecas = _pecas_doc(clx)
    partes = []
    for cp_ini, cp_fim, fc, comprimido in pecas:
        qtd = max(0, cp_fim - cp_ini)
        if comprimido:
            bruto = word[fc:fc + qtd]
            partes.append(bruto.decode("cp1252", errors="replace"))
        else:
            bruto = word[fc:fc + qtd * 2]
            partes.append(bruto.decode("utf-16le", errors="replace"))
    texto = "".join(partes).replace("\r", "\n").replace("\x07", "\n")
    texto = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", texto)
    if not texto.strip():
        raise ArquivoApostasErro("O DOC não tem texto extraível.")
    return texto


def _pecas_doc(clx: bytes) -> List[Tuple[int, int, int, bool]]:
    pos = 0
    while pos < len(clx):
        marca = clx[pos]
        if marca == 0x01:
            if pos + 3 > len(clx):
                break
            tamanho = struct.unpack_from("<H", clx, pos + 1)[0]
            pos += 3 + tamanho
            continue
        if marca != 0x02:
            break
        if pos + 5 > len(clx):
            break
        lcb = struct.unpack_from("<I", clx, pos + 1)[0]
        plc = clx[pos + 5:pos + 5 + lcb]
        if len(plc) < 16:
            break
        n = (len(plc) - 4) // 12
        cps = [struct.unpack_from("<I", plc, i * 4)[0] for i in range(n + 1)]
        base = (n + 1) * 4
        pecas = []
        for i in range(n):
            fc_bruto = struct.unpack_from("<I", plc, base + i * 8 + 2)[0]
            comprimido = bool(fc_bruto & 0x40000000)
            fc = fc_bruto & 0x3FFFFFFF
            if comprimido:
                fc //= 2
            pecas.append((cps[i], cps[i + 1], fc, comprimido))
        return pecas
    raise ArquivoApostasErro("O DOC não tem texto extraível.")


def _texto_xls(dados: bytes) -> str:
    ole = _OleArquivo(dados)
    try:
        livro = ole.fluxo("Workbook")
    except ArquivoApostasErro:
        livro = ole.fluxo("Book")
    registros = _registros_biff(livro)
    sst = _sst_biff(registros)
    linhas_por_aba = []
    atual = None
    for tipo, corpo in registros:
        if tipo == 0x0809 and len(corpo) >= 4:
            # BOF de planilha: dt = 0x0010
            dt = struct.unpack_from("<H", corpo, 2)[0]
            if dt == 0x0010:
                atual = {}
                linhas_por_aba.append(atual)
            continue
        if atual is None:
            continue
        if tipo == 0x000A:
            atual = None
            continue
        celula = _celula_biff(tipo, corpo, sst)
        if celula is None:
            continue
        linha, coluna, valor = celula
        if not valor:
            continue
        atual.setdefault(linha, {})[coluna] = valor
    for grade in linhas_por_aba:
        saida = []
        for linha in sorted(grade):
            celulas = [grade[linha][c] for c in sorted(grade[linha])]
            if celulas:
                saida.append(" ".join(celulas))
        if saida:
            return "\n".join(saida)
    raise ArquivoApostasErro("A planilha XLS não tem texto extraível.")


def _registros_biff(dados: bytes) -> List[Tuple[int, bytes]]:
    registros = []
    pos = 0
    while pos + 4 <= len(dados):
        tipo, tamanho = struct.unpack_from("<HH", dados, pos)
        pos += 4
        corpo = dados[pos:pos + tamanho]
        pos += tamanho
        registros.append((tipo, corpo))
        if pos > len(dados):
            break
    return registros


def _sst_biff(registros: List[Tuple[int, bytes]]) -> List[str]:
    blocos = []
    coletando = False
    for tipo, corpo in registros:
        if tipo == 0x00FC:
            coletando = True
            blocos.append(corpo)
            continue
        if coletando and tipo == 0x003C:
            blocos.append(corpo)
            continue
        if coletando:
            break
    if not blocos:
        return []
    bruto = b"".join(blocos)
    if len(bruto) < 8:
        return []
    total = struct.unpack_from("<I", bruto, 4)[0]
    pos = 8
    textos = []
    while len(textos) < total and pos < len(bruto):
        texto, pos = _string_biff(bruto, pos)
        textos.append(texto)
    return textos


def _string_biff(dados: bytes, pos: int) -> Tuple[str, int]:
    if pos + 3 > len(dados):
        return "", len(dados)
    qtd = struct.unpack_from("<H", dados, pos)[0]
    flags = dados[pos + 2]
    pos += 3
    rico = flags & 0x08
    asiatico = flags & 0x04
    largo = flags & 0x01
    extra_rico = 0
    extra_asiatico = 0
    if rico:
        extra_rico = struct.unpack_from("<H", dados, pos)[0]
        pos += 2
    if asiatico:
        extra_asiatico = struct.unpack_from("<I", dados, pos)[0]
        pos += 4
    if largo:
        bruto = dados[pos:pos + qtd * 2]
        pos += qtd * 2
        texto = bruto.decode("utf-16le", errors="replace")
    else:
        bruto = dados[pos:pos + qtd]
        pos += qtd
        texto = bruto.decode("cp1252", errors="replace")
    pos += extra_rico * 4 + extra_asiatico
    return texto, pos


def _celula_biff(tipo: int, corpo: bytes, sst: List[str]) -> Optional[Tuple[int, int, str]]:
    if len(corpo) < 6:
        return None
    linha, coluna = struct.unpack_from("<HH", corpo, 0)
    if tipo == 0x00FD and len(corpo) >= 10:
        idx = struct.unpack_from("<I", corpo, 6)[0]
        valor = sst[idx] if 0 <= idx < len(sst) else ""
        return linha, coluna, valor.strip()
    if tipo == 0x0204 and len(corpo) >= 8:
        texto, _ = _string_biff(corpo, 6)
        return linha, coluna, texto.strip()
    if tipo == 0x0203 and len(corpo) >= 14:
        numero = struct.unpack_from("<d", corpo, 6)[0]
        return linha, coluna, _celula_texto(numero)
    if tipo == 0x027E and len(corpo) >= 10:
        rk = struct.unpack_from("<I", corpo, 6)[0]
        return linha, coluna, _celula_texto(_rk_numero(rk))
    return None


def _rk_numero(rk: int) -> float:
    if rk & 0x02:
        valor = float(rk >> 2)
        if rk & 0x80000000:
            valor -= float(1 << 30)
    else:
        bruto = (rk & 0xFFFFFFFC) << 32
        valor = struct.unpack("<d", struct.pack("<Q", bruto))[0]
    if rk & 0x01:
        valor /= 100.0
    return valor
