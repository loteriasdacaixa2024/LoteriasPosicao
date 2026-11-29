import os
import sys

_SHARED = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "_shared"))
if _SHARED not in sys.path:
    sys.path.insert(0, _SHARED)

from flask import Blueprint, render_template, jsonify, request, send_file
from models.shared import db
from services.analise_lotofacil_service import AnaliseLotofacilService
import os

analise_bp = Blueprint('analise', __name__)

@analise_bp.route('/api/ultimos', methods=['GET'])
def api_ultimos():
    try:
        return jsonify({
            "status": "success",
            "sorteios": AnaliseLotofacilService.ultimos_sorteios(),
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@analise_bp.route('/')
def analise_index():
    return render_template('sniper.html')

@analise_bp.route('/api/gerar-sniper', methods=['POST', 'GET'])
def gerar_sniper():
    try:
        resultado = AnaliseLotofacilService.gerar_matriz_sniper_vertical()
        return jsonify(resultado)
    except Exception as e:
        return jsonify({"error": f"Erro interno ao gerar matriz Sniper: {str(e)}"})

@analise_bp.route('/atrasos')
def atrasos_posicao():
    return render_template('atrasos.html')

@analise_bp.route('/api/atrasos')
def api_atrasos():
    try:
        resultado = AnaliseLotofacilService.calcular_atrasos_absolutos()
        return jsonify(resultado)
    except Exception as e:
        return jsonify({"error": str(e)})

@analise_bp.route('/api/aposta-sniper-atraso')
def api_aposta_sniper_atraso():
    try:
        resultado = AnaliseLotofacilService.gerar_aposta_por_maior_atraso()
        return jsonify(resultado)
    except Exception as e:
        return jsonify({"error": str(e)})

@analise_bp.route('/api/download-24-apostas', methods=['POST'])
def api_download_24_apostas():
    """Gera 24 apostas sniper, salva em docs/ e retorna para download."""
    try:
        resultado = AnaliseLotofacilService.gerar_e_salvar_24_apostas()
        if "error" in resultado:
            return jsonify({"error": resultado["error"]})
        return jsonify(resultado)
    except Exception as e:
        return jsonify({"error": str(e)})

@analise_bp.route('/api/download-arquivo-txt')
def api_download_arquivo_txt():
    """Serve o arquivo TXT para download direto pelo browser."""
    caminho = request.args.get('caminho', '')
    if not caminho or not os.path.exists(caminho):
        return jsonify({"error": "Arquivo não encontrado"}), 404
    return send_file(caminho, as_attachment=True, mimetype='text/plain')

# POSICAO_ANALISE_WIRED
from posicao_analise.app_integration import wire_posicao_analise
wire_posicao_analise(analise_bp, "lotofacil")
from concentracao_acertos.app_integration import wire_concentracao_analise
wire_concentracao_analise(analise_bp, "lotofacil")
from analise_estudos.app_integration import wire_analise_estudos
wire_analise_estudos(analise_bp, "lotofacil")

from linhas_universo.app_integration import wire_camadas_linhas_dd_du
wire_camadas_linhas_dd_du(analise_bp, "lotofacil")
from analise_inteligentes_diadesorte.app_integration import wire_analise_inteligentes
wire_analise_inteligentes(analise_bp, "lotofacil")
from geradores_elite.comportamento_analise_integration import wire_analise_comportamento
wire_analise_comportamento(analise_bp, "lotofacil")
from analise_somas_digitos.app_integration import wire_analise_somas_digitos
wire_analise_somas_digitos(analise_bp, "lotofacil")

from analise_gaps_ciclo.app_integration import wire_analise_gaps_ciclo
wire_analise_gaps_ciclo(analise_bp, "lotofacil")

from analise_escolha_visual.app_integration import wire_analise_escolha_visual
wire_analise_escolha_visual(analise_bp, "lotofacil")
from analise_tubular_inteligente.app_integration import wire_analise_tubular_inteligente
wire_analise_tubular_inteligente(analise_bp, "lotofacil")

from resumo_modalidade.app_integration import wire_resumo_modalidade
wire_resumo_modalidade(analise_bp, "lotofacil")
from resumos_modalidade.app_integration import wire_resumos_modalidade
wire_resumos_modalidade(analise_bp, "lotofacil")

from analise_cores.app_integration import wire_tabela_cores
wire_tabela_cores(analise_bp, "lotofacil")

from resultados_sorteio.app_integration import wire_resultados_sorteio
wire_resultados_sorteio(analise_bp, "lotofacil")
