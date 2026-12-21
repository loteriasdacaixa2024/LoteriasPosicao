# -*- coding: utf-8 -*-
"""Extração de texto dos arquivos de apostas, sem gravar pasta."""
import io
import os
import sys
import unittest
import zipfile
import zlib

_HERE = os.path.dirname(os.path.abspath(__file__))
_SHARED = os.path.abspath(os.path.join(_HERE, ".."))
if _SHARED not in sys.path:
    sys.path.insert(0, _SHARED)

from central_conferencias.arquivo_apostas_service import (  # noqa: E402
    ArquivoApostasErro,
    extrair_texto_arquivo,
)
from central_conferencias.config import get_conf  # noqa: E402
from central_conferencias.conversor_service import ConversorApostasService  # noqa: E402

LINHAS = [
    "01 02 04 08 11 21 29 Fev",
    "04 10 11 12 13 15 26 Mai",
    "05 07 13 14 15 20 24 Mar",
]


def _docx_bytes(linhas):
    paragrafos = "".join(
        f'<w:p><w:r><w:t>{linha}</w:t></w:r></w:p>' for linha in linhas
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{paragrafos}</w:body></w:document>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types></Types>")
        zf.writestr("word/document.xml", xml)
    return buf.getvalue()


def _xlsx_bytes(linhas):
    from openpyxl import Workbook

    livro = Workbook()
    folha = livro.active
    for linha in linhas:
        folha.append(linha.split())
    buf = io.BytesIO()
    livro.save(buf)
    return buf.getvalue()


def _pdf_bytes(linhas):
    comandos = ["BT", "/F1 12 Tf", "50 750 Td"]
    for i, linha in enumerate(linhas):
        if i:
            comandos.append("0 -16 Td")
        seguro = linha.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        comandos.append(f"({seguro}) Tj")
    comandos.append("ET")
    fluxo = "\n".join(comandos).encode("latin-1")
    comprimido = zlib.compress(fluxo)
    objetos = []
    objetos.append(b"1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n")
    objetos.append(b"2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n")
    objetos.append(
        b"3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>endobj\n"
    )
    objetos.append(
        b"4 0 obj<< /Length %d /Filter /FlateDecode >>stream\n" % len(comprimido)
        + comprimido
        + b"\nendstream\nendobj\n"
    )
    objetos.append(b"5 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj\n")
    corpo = b"%PDF-1.4\n" + b"".join(objetos) + b"trailer<< /Root 1 0 R >>\n%%EOF\n"
    return corpo


class ArquivoApostasTest(unittest.TestCase):
    def test_txt_utf8_bom_e_crlf(self):
        bruto = ("\ufeff" + "\r\n".join(LINHAS) + "\r\n\r\n").encode("utf-8")
        saida = extrair_texto_arquivo("apostas.txt", bruto)
        self.assertEqual(saida["texto"].splitlines(), LINHAS)

    def test_txt_windows_1252(self):
        bruto = "01 15 17 19 20 27 31 Março\n".encode("cp1252")
        saida = extrair_texto_arquivo("apostas.txt", bruto)
        self.assertIn("Mar", saida["texto"])

    def test_csv_virgula(self):
        bruto = "01,02,04,08,11,21,29,Fev\n".encode("utf-8")
        saida = extrair_texto_arquivo("apostas.csv", bruto)
        self.assertEqual(saida["texto"], "01 02 04 08 11 21 29 Fev")

    def test_docx_e_xlsx_e_pdf(self):
        for nome, bruto in (
            ("apostas.docx", _docx_bytes(LINHAS)),
            ("apostas.xlsx", _xlsx_bytes(LINHAS)),
            ("apostas.pdf", _pdf_bytes(LINHAS)),
        ):
            saida = extrair_texto_arquivo(nome, bruto)
            svc = ConversorApostasService("diasorte")
            esperado = svc.texto_para_json("\n".join(LINHAS), 1)
            obtido = svc.texto_para_json(saida["texto"], 1)
            self.assertEqual(obtido, esperado, nome)

    def test_mesmo_texto_da_colagem_gera_as_mesmas_apostas(self):
        texto_colado = "\n".join(LINHAS)
        extraido = extrair_texto_arquivo("apostas.txt", texto_colado.encode("utf-8"))["texto"]
        svc = ConversorApostasService("diasorte")
        colado = svc.texto_para_json(texto_colado, 1377)
        arquivo = svc.texto_para_json(extraido, 1377)
        self.assertEqual(colado, arquivo)
        self.assertTrue(svc.validar_apostas(arquivo)["valido"])
        self.assertEqual(get_conf("diasorte")["key"], "diasorte")
        self.assertEqual(get_conf("lotofacil")["key"], "lotofacil")
        lotofacil = ConversorApostasService("lotofacil")
        linha_lf = "01 02 03 04 05 06 07 08 09 10 11 12 13 14 15"
        extraido_lf = extrair_texto_arquivo("apostas.txt", linha_lf.encode("utf-8"))["texto"]
        self.assertEqual(
            lotofacil.texto_para_json(linha_lf, 1),
            lotofacil.texto_para_json(extraido_lf, 1),
        )
        self.assertTrue(lotofacil.validar_apostas(lotofacil.texto_para_json(extraido_lf, 1))["valido"])

    def test_arquivo_vazio_invalido_e_sem_aposta(self):
        with self.assertRaises(ArquivoApostasErro):
            extrair_texto_arquivo("apostas.txt", b"")
        with self.assertRaises(ArquivoApostasErro):
            extrair_texto_arquivo("apostas.exe", b"01 02 03")
        with self.assertRaises(ArquivoApostasErro):
            extrair_texto_arquivo("apostas.txt", b"sem numeros aqui")
        with self.assertRaises(ArquivoApostasErro):
            extrair_texto_arquivo("apostas.docx", b"nao e zip")


if __name__ == "__main__":
    unittest.main()
