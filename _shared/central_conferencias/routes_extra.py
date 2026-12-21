# -*- coding: utf-8 -*-
"""Rotas extras da Central de Conferências (conversor + pasta) — aditivas ao blueprint existente."""
import io
import json

from flask import jsonify, request, send_file

from .conversor_service import ConversorApostasService
from .folder_service import ConferenciaApostasFolderService, proximo_concurso
from .config import get_conf
from .arquivo_apostas_service import (
    EXTENSOES_ACEITAS,
    MAX_ARQUIVO_BYTES,
    ArquivoApostasErro,
    extensao_arquivo,
    extrair_texto_arquivo,
)
from arquivo_modalidade import slug_modalidade


def register_central_conferencias_extras(bp, modality_key: str) -> None:
    """Registra rotas no blueprint `conferencia` já existente do app."""
    if getattr(bp, "_cc_extras_registered", False):
        return
    bp._cc_extras_registered = True
    cfg = get_conf(modality_key)

    def _conversor():
        return ConversorApostasService(modality_key)

    def _folder():
        return ConferenciaApostasFolderService(modality_key)

    @bp.route("/api/proximo-concurso", methods=["GET"])
    def api_proximo_concurso():
        try:
            return jsonify(proximo_concurso(modality_key))
        except Exception as e:
            return jsonify({"sucesso": False, "erro": str(e)}), 500

    @bp.route("/api/conversor/upload", methods=["POST"])
    def conversor_upload():
        try:
            if "file" not in request.files:
                return jsonify({"sucesso": False, "erro": "Nenhum arquivo enviado"}), 400
            arquivo = request.files["file"]
            if not arquivo.filename:
                return jsonify({"sucesso": False, "erro": "Arquivo vazio"}), 400
            concurso = int(request.form.get("concurso", 1))
            tipo = "json" if arquivo.filename.lower().endswith(".json") else "txt"
            conteudo = arquivo.read().decode("utf-8")
            resultado = _conversor().processar_arquivo_upload(conteudo, tipo, concurso)
            return jsonify(resultado), (200 if resultado.get("sucesso") else 400)
        except Exception as e:
            return jsonify({"sucesso": False, "erro": str(e)}), 500

    @bp.route("/api/conversor/texto-para-json", methods=["POST"])
    def conversor_texto_para_json():
        try:
            dados = request.get_json() or {}
            texto = dados.get("texto", "").strip()
            if not texto:
                return jsonify({"sucesso": False, "erro": 'Campo "texto" obrigatório'}), 400
            concurso = int(dados.get("concurso", 1))
            svc = _conversor()
            resultado_json = svc.texto_para_json(texto, concurso)
            validacao = svc.validar_apostas(resultado_json)
            return jsonify({"sucesso": True, "dados": resultado_json, "validacao": validacao})
        except Exception as e:
            return jsonify({"sucesso": False, "erro": str(e)}), 500

    @bp.route("/api/conversor/json-para-texto", methods=["POST"])
    def conversor_json_para_texto():
        try:
            dados = request.get_json()
            if not dados:
                return jsonify({"sucesso": False, "erro": "JSON vazio"}), 400
            texto = _conversor().json_para_texto(_conversor().normalizar_json(dados))
            return jsonify({"sucesso": True, "texto": texto})
        except Exception as e:
            return jsonify({"sucesso": False, "erro": str(e)}), 500

    @bp.route("/api/conversor/download/json", methods=["POST"])
    def conversor_download_json():
        try:
            dados = request.get_json()
            if not dados:
                return jsonify({"sucesso": False, "erro": "JSON vazio"}), 400
            json_str = _conversor().formatar_json_download(dados)
            buffer = io.BytesIO(json_str.encode("utf-8"))
            buffer.seek(0)
            return send_file(
                buffer,
                mimetype="application/json",
                as_attachment=True,
                download_name=f"apostas_{slug_modalidade(modality_key)}.json",
            )
        except Exception as e:
            return jsonify({"sucesso": False, "erro": str(e)}), 500

    @bp.route("/api/conversor/download/txt", methods=["POST"])
    def conversor_download_txt():
        try:
            dados = request.get_json()
            if not dados:
                return jsonify({"sucesso": False, "erro": "JSON vazio"}), 400
            texto = _conversor().json_para_texto(_conversor().normalizar_json(dados))
            buffer = io.BytesIO(texto.encode("utf-8"))
            buffer.seek(0)
            return send_file(
                buffer,
                mimetype="text/plain",
                as_attachment=True,
                download_name=f"apostas_{slug_modalidade(modality_key)}.txt",
            )
        except Exception as e:
            return jsonify({"sucesso": False, "erro": str(e)}), 500

    @bp.route("/api/conferencia-apostas/concursos-disponiveis", methods=["GET"])
    def listar_concursos_disponiveis_pasta():
        try:
            escopo = (request.args.get("escopo") or "todos").strip().lower()
            concurso = request.args.get("concurso", type=int)
            escopos_validos = {"todos", "especifico", "ultimo", "indice"}
            if escopo not in escopos_validos:
                return jsonify({
                    "sucesso": False,
                    "erro": "escopo inválido",
                    "mensagem": "Escolha todos, um concurso específico ou o último concurso da pasta.",
                }), 400

            folder = _folder()
            if escopo == "indice":
                indice = folder.listar_indice_concursos()
                return jsonify({
                    "sucesso": True,
                    "escopo": "indice",
                    "total": indice["total"],
                    "ultimo_apurado": indice["ultimo_apurado"],
                    "ultimo_conferivel": indice.get("ultimo_conferivel"),
                    "ultimo_pasta": indice.get("ultimo_pasta"),
                    "ultimo_banco": indice.get("ultimo_banco"),
                    "concursos": indice["concursos"],
                    "pasta_base": folder.pasta_base(),
                    "modalidade": cfg["nome"],
                })

            if escopo == "especifico" and not concurso:
                return jsonify({
                    "sucesso": False,
                    "erro": "concurso obrigatório",
                    "mensagem": "Informe o número do concurso para pesquisar somente um.",
                }), 400

            concursos = folder.listar_concursos_disponiveis(escopo=escopo, concurso=concurso)
            mensagem = None
            numeros = folder._numeros_pastas()
            ultimo_pasta = folder.ultimo_concurso_pasta(numeros)
            ultimo_conferivel = folder.ultimo_concurso_apurado(numeros)
            ultimo_banco = folder.ultimo_concurso_banco()
            if escopo == "ultimo":
                if not concursos:
                    mensagem = "Nenhuma pasta de concurso foi encontrada."
                elif ultimo_pasta and ultimo_conferivel and ultimo_pasta != ultimo_conferivel:
                    mensagem = (
                        f"Pasta mais recente: {ultimo_pasta} (ainda sem resultado no banco). "
                        f"Último conferível: {ultimo_conferivel}."
                        + (f" Banco vai até {ultimo_banco}." if ultimo_banco else "")
                    )
                elif ultimo_pasta and not ultimo_conferivel:
                    mensagem = (
                        f"Pasta mais recente: {ultimo_pasta}, sem resultado no banco."
                        + (f" Último no banco: {ultimo_banco}." if ultimo_banco else "")
                    )
            elif escopo == "especifico" and not concursos:
                mensagem = f"A pasta do concurso {concurso} não foi encontrada."

            return jsonify({
                "sucesso": True,
                "escopo": escopo,
                "concurso": concurso,
                "ultimo_apurado": ultimo_conferivel,
                "ultimo_conferivel": ultimo_conferivel,
                "ultimo_pasta": ultimo_pasta,
                "ultimo_banco": ultimo_banco,
                "total": len(concursos),
                "mensagem": mensagem,
                "concursos": concursos,
                "pasta_base": folder.pasta_base(),
                "modalidade": cfg["nome"],
            })
        except Exception as e:
            return jsonify({"sucesso": False, "mensagem": str(e)}), 500

    @bp.route("/api/conferir-txt-historico", methods=["POST"])
    def api_conferir_txt_historico():
        try:
            data = request.get_json(silent=True) or {}
            texto = (data.get("texto") or "").strip()
            if not texto and "file" in request.files:
                arq = request.files["file"]
                texto = arq.read().decode("utf-8", errors="replace").strip()
            min_ac = int(data.get("min_acertos", 11))
            resultado = _folder().conferir_txt_historico(texto, min_acertos=min_ac)
            status = 200 if resultado.get("sucesso") else 400
            return jsonify(resultado), status
        except Exception as e:
            return jsonify({"sucesso": False, "mensagem": str(e)}), 500

    @bp.route("/api/conferencia-apostas/historico-aposta", methods=["POST"])
    def historico_aposta_volante():
        try:
            dados = request.get_json(force=True, silent=True) or {}
            numeros = dados.get("numeros") or []
            min_ac = dados.get("min_acertos")
            resultado = _folder().historico_aposta_volante(numeros, min_acertos=min_ac)
            status = 200 if resultado.get("sucesso") else 400
            return jsonify(resultado), status
        except Exception as e:
            return jsonify({"sucesso": False, "mensagem": str(e)}), 500

    @bp.route("/api/conferencia-apostas/frequencia-abs", methods=["GET"])
    def frequencia_abs_pasta():
        try:
            return jsonify(_folder().frequencia_abs_pasta())
        except Exception as e:
            return jsonify({"sucesso": False, "mensagem": str(e)}), 500

    @bp.route("/api/conferencia-apostas/resumo-abs-historico", methods=["GET"])
    def resumo_abs_historico_pasta():
        try:
            max_abs = request.args.get("max_abs", 20, type=int)
            pagina = request.args.get("pagina", 1, type=int)
            por_pagina = request.args.get("por_pagina", 40, type=int)
            return jsonify(_folder().resumo_abs_historico_pasta(max_abs, pagina, por_pagina))
        except Exception as e:
            return jsonify({"sucesso": False, "mensagem": str(e)}), 500

    @bp.route("/api/conferencia-apostas/extrair-arquivo", methods=["POST"])
    def extrair_arquivo_apostas():
        try:
            if "file" not in request.files:
                return jsonify({"sucesso": False, "mensagem": "Nenhum arquivo enviado."}), 400
            arquivo = request.files["file"]
            nome = arquivo.filename or ""
            if not nome:
                return jsonify({"sucesso": False, "mensagem": "Arquivo vazio."}), 400
            if extensao_arquivo(nome) not in EXTENSOES_ACEITAS:
                return jsonify({
                    "sucesso": False,
                    "mensagem": "Formato não suportado. Use TXT, CSV, DOCX, DOC, XLSX, XLS ou PDF.",
                }), 400
            dados = arquivo.read(MAX_ARQUIVO_BYTES + 1)
            if len(dados) > MAX_ARQUIVO_BYTES:
                return jsonify({"sucesso": False, "mensagem": "O arquivo passou do limite de 8 MB."}), 400
            resultado = extrair_texto_arquivo(nome, dados)
            resultado["nome"] = nome
            return jsonify(resultado)
        except ArquivoApostasErro as e:
            return jsonify({"sucesso": False, "mensagem": e.mensagem}), 400
        except Exception:
            return jsonify({"sucesso": False, "mensagem": "Não foi possível ler o arquivo."}), 500

    @bp.route("/api/conferencia-apostas/ler", methods=["GET"])
    def ler_apostas_pasta():
        try:
            concurso = request.args.get("concurso", type=int)
            resultado = _folder().ler_apostas_texto(concurso)
            status = 200 if resultado.get("sucesso") else 400
            return jsonify(resultado), status
        except Exception as e:
            return jsonify({"sucesso": False, "mensagem": str(e)}), 500

    @bp.route("/api/conferencia-apostas/salvar", methods=["POST"])
    def salvar_apostas_pasta():
        try:
            dados = request.get_json(silent=True) or {}
            resultado = _folder().salvar_apostas_texto(
                dados.get("concurso"),
                dados.get("texto") or "",
                substituir=bool(dados.get("substituir")),
                incluir=bool(dados.get("incluir")),
            )
            status = 200 if resultado.get("sucesso") or resultado.get("ja_existe") else 400
            return jsonify(resultado), status
        except Exception as e:
            return jsonify({"sucesso": False, "mensagem": str(e)}), 500

    @bp.route("/api/conferencia-apostas/processar/<int:concurso>", methods=["POST"])
    def processar_concurso_pasta(concurso):
        try:
            resultado = _folder().processar_concurso(concurso)
            status = 200 if resultado.get("sucesso") else 400
            return jsonify(resultado), status
        except Exception as e:
            return jsonify({"sucesso": False, "mensagem": str(e)}), 500

    @bp.route("/api/conferencia-apostas/analise-retroativa", methods=["POST"])
    def analise_retroativa_pasta():
        try:
            resultado = _folder().analise_retroativa()
            status = 200 if resultado.get("sucesso") else 400
            return jsonify(resultado), status
        except Exception as e:
            return jsonify({"sucesso": False, "mensagem": str(e)}), 500

    @bp.route("/api/conferencia-apostas/analise-retroativa/detalhe", methods=["POST"])
    def detalhe_retroativo_pasta():
        try:
            dados = request.get_json(silent=True) or {}
            origem = str(dados.get("origem") or "").strip()
            numero = int(dados.get("numero"))
            arquivo = str(dados.get("arquivo") or "").strip() or None
            resultado = _folder().detalhe_retroativo(origem, numero, arquivo)
            status = 200 if resultado.get("sucesso") else 400
            return jsonify(resultado), status
        except (TypeError, ValueError):
            return jsonify({"sucesso": False, "mensagem": "Informe a origem e o número da aposta."}), 400
        except Exception as e:
            return jsonify({"sucesso": False, "mensagem": str(e)}), 500
