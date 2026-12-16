from datetime import datetime

from flask import Blueprint, jsonify, render_template, request

from services.ciclo_service import CicloDiaDeSorteService
from services.desdobramento_service import DesdobramentoDiaDeSorteService
from services.geracao_padrao_service import GeracaoPadraoService

desdobramento_bp = Blueprint('desdobramento', __name__)
MAX_DEZENA = 31


@desdobramento_bp.route('/')
def desdobramento_index():
    try:
        ciclo_info = CicloDiaDeSorteService.obter_ciclo_atual()
    except Exception as e:
        print(f"Erro ao obter ciclo: {e}")
        ciclo_info = {
            "ciclo_num": 1,
            "dezenas_sorteadas": [],
            "dezenas_faltantes": list(range(1, MAX_DEZENA + 1)),
            "total_sorteadas": 0,
            "total_faltantes": MAX_DEZENA,
            "concursos_no_ciclo": 0,
        }
    return render_template(
        'desdobramento.html',
        ciclo=ciclo_info,
        modalidade='Dia de Sorte',
        max_dezena=MAX_DEZENA,
        suporta_trevo=False,
    )


@desdobramento_bp.route('/api/ciclo', methods=['GET'])
def api_ciclo():
    try:
        return jsonify({"status": "success", **CicloDiaDeSorteService.obter_ciclo_atual()})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@desdobramento_bp.route('/api/sugestoes-colunas', methods=['GET'])
def api_sugestoes_colunas():
    try:
        return jsonify({"status": "success", "sugestoes": DesdobramentoDiaDeSorteService.obter_sugestoes_colunas()})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


def _validar_colunas(numeros):
    colunas = {}
    for n in numeros:
        col = 10 if n % 10 == 0 else n % 10
        colunas.setdefault(col, []).append(n)
    if len(colunas) != 4:
        return "Deve selecionar dezenas de exatamente 4 colunas."
    for col, dezenas in colunas.items():
        if len(dezenas) != 4:
            return f"A coluna {col} deve conter exatamente 4 dezenas."
    return None


@desdobramento_bp.route('/api/desdobrar', methods=['POST'])
def api_desdobrar():
    try:
        data = request.get_json() or {}
        numeros = data.get('numeros', [])
        nome = data.get('nome', f"Desdobramento {datetime.now().strftime('%d/%m/%Y %H:%M')}")
        modo = data.get('modo', 'bronze').lower()
        if len(numeros) != 16:
            return jsonify({"status": "error", "message": "Deve fornecer exatamente 16 números."}), 400
        for num in numeros:
            if num < 1 or num > MAX_DEZENA:
                return jsonify({"status": "error", "message": f"Os números devem estar entre 01 e {MAX_DEZENA:02d}."}), 400
        err = _validar_colunas(numeros)
        if err:
            return jsonify({"status": "error", "message": err}), 400
        id_salvo = DesdobramentoDiaDeSorteService.salvar_desdobramento(nome, numeros, modo)
        detalhes = DesdobramentoDiaDeSorteService.buscar_por_id(id_salvo)
        if not detalhes:
            return jsonify({"status": "error", "message": "Erro ao recuperar desdobramento salvo."}), 500
        return jsonify({"status": "success", "sucesso": True, **detalhes})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@desdobramento_bp.route('/api/desdobramentos', methods=['GET'])
def api_listar_desdobramentos():
    try:
        tipo = request.args.get('tipo')
        return jsonify({"status": "success", "desdobramentos": DesdobramentoDiaDeSorteService.listar_todos(tipo)})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@desdobramento_bp.route('/api/desdobramento/<int:id>', methods=['GET'])
def api_buscar_desdobramento(id):
    try:
        detalhes = DesdobramentoDiaDeSorteService.buscar_por_id(id)
        if not detalhes:
            return jsonify({"status": "error", "message": "Desdobramento não encontrado."}), 404
        return jsonify({"status": "success", "desdobramento": detalhes})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@desdobramento_bp.route('/api/geracao-padrao', methods=['GET', 'POST'])
def api_geracao_padrao():
    try:
        if request.method == 'GET':
            return jsonify(GeracaoPadraoService.contexto())
        pedido = request.get_json(silent=True) or {}
        return jsonify(GeracaoPadraoService.gerar(pedido))
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@desdobramento_bp.route('/api/geracao-padrao/pagina', methods=['POST'])
def api_geracao_padrao_pagina():
    """Página de cada aposta na aba Apostas por padrão."""
    try:
        from analise_inteligentes_diadesorte.service import AnaliseInteligentesService

        corpo = request.get_json(silent=True) or {}
        apostas = corpo.get("apostas") or []
        return jsonify(AnaliseInteligentesService.paginas_das_apostas(apostas))
    except Exception as e:
        return jsonify({"sucesso": False, "erro": str(e)}), 500


@desdobramento_bp.route('/api/geracao-padrao/retrato', methods=['POST'])
def api_geracao_padrao_retrato():
    """Retrato do resumo de cada aposta, contra o concurso de referência."""
    try:
        from resumo_modalidade.concurso import retratos_apostas

        corpo = request.get_json(silent=True) or {}
        concurso = int(corpo.get("concurso") or 0)
        apostas = corpo.get("apostas") or []
        return jsonify(retratos_apostas("diadesorte", concurso, apostas))
    except Exception as e:
        return jsonify({"sucesso": False, "erro": str(e)}), 500


@desdobramento_bp.route('/api/geracao-padrao/gastos', methods=['GET', 'POST'])
def api_geracao_padrao_gastos():
    """Gasto atual + acumulado das 9 modalidades (arquivo compartilhado)."""
    try:
        from geracao_padrao.gastos import gravar, ler, soma_outras, soma_todas

        if request.method == 'GET':
            mapa = ler()
            return jsonify({
                "status": "success",
                "gastos": mapa,
                "atual": float(mapa.get("diadesorte") or 0),
                "outras": soma_outras("diadesorte", mapa),
                "total": soma_todas(mapa),
            })
        corpo = request.get_json(silent=True) or {}
        if "valor" not in corpo:
            return jsonify({"status": "error", "message": "Informe o valor."}), 400
        mapa = gravar("diadesorte", corpo.get("valor"))
        return jsonify({
            "status": "success",
            "gastos": mapa,
            "atual": float(mapa.get("diadesorte") or 0),
            "outras": soma_outras("diadesorte", mapa),
            "total": soma_todas(mapa),
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@desdobramento_bp.route('/api/geracao-padrao/historico', methods=['GET', 'POST'])
def api_geracao_padrao_historico():
    from services.geracao_padrao_historico import gravar, ler, listar

    try:
        if request.method == 'GET':
            concurso = request.args.get('concurso', type=int)
            if not concurso:
                return jsonify({"status": "error", "message": "Informe o concurso."}), 400
            from services.geracao_padrao_historico import ler_apostas_arquivo, montar_registro_apostas

            registro = ler(concurso, request.args.get('id'))
            if registro is None and not request.args.get('id'):
                apostas = ler_apostas_arquivo(concurso)
                if apostas:
                    from models.sorteio_diadesorte import SorteioDiaDeSorte

                    sorteio = SorteioDiaDeSorte.query.get(int(concurso))
                    registro = montar_registro_apostas(
                        concurso,
                        apostas,
                        {
                            "dezenas": sorteio.dezenas_lista() if sorteio else [],
                            "data": sorteio.data if sorteio else "",
                            "mes": sorteio.mes_abrev() if sorteio else "",
                            "mes_num": sorteio.mes_num if sorteio else None,
                        },
                    )
            return jsonify({
                "status": "success",
                "concurso": concurso,
                "itens": listar(concurso),
                "registro": registro,
            })
        corpo = request.get_json(silent=True) or {}
        salvo = gravar(corpo)
        return jsonify({"status": "success", **salvo})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@desdobramento_bp.route('/api/desdobramento/<int:id>', methods=['DELETE'])
def api_deletar_desdobramento(id):
    try:
        if not DesdobramentoDiaDeSorteService.deletar_por_id(id):
            return jsonify({"status": "error", "message": "Desdobramento não encontrado."}), 404
        return jsonify({"status": "success", "sucesso": True})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
