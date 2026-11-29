import os
from flask import Flask
from models.shared import db
from routes.index_routes import index_bp
from routes.analise_routes import analise_bp
from routes.conferencia_routes import conferencia_bp
from routes.modelos_routes import modelos_bp
from routes.desdobramento_routes import desdobramento_bp
from routes.geradores_elite_routes import geradores_elite_bp


import os as _cc_os
import sys as _cc_sys
_CC_ROOT = _cc_os.path.abspath(_cc_os.path.join(_cc_os.path.dirname(__file__), "..", "_shared"))
_POS_ROOT = _cc_os.path.abspath(_cc_os.path.join(_cc_os.path.dirname(__file__), ".."))
for _p in (_CC_ROOT, _POS_ROOT):
    if _p not in _cc_sys.path:
        _cc_sys.path.insert(0, _p)
from central_conferencias.app_integration import extend_app as cc_extend_app, register_conferencia_extras
from routes.config_routes import config_bp
from configuracoes.app_integration import extend_config_app
from auto_sync import start_auto_sync_once
from analise_comparar.routes_factory import register_comparar
from analise_repeticao.routes_factory import register_repeticao
from menu.app_integration import extend_nav_app
from simulador_globo.app_integration import extend_simulador_globo_app
from analise_cores.app_integration import extend_analise_cores_app
from filtros_posicao.app_integration import register_filtros_posicao
from posicao_analise.app_integration import extend_posicao_app
from concentracao_acertos.app_integration import extend_concentracao_app
from analise_estudos.app_integration import extend_analise_estudos_app
from linhas_universo.app_integration import extend_camadas_linhas_dd_du_app
from analise_escolha_visual.app_integration import extend_analise_escolha_visual_app
from analise_tubular_inteligente.app_integration import extend_analise_tubular_inteligente_app
from geradores_elite.comportamento_analise_integration import extend_comportamento_analise_app
from analise_somas_digitos.app_integration import extend_analise_somas_digitos_app
from analise_gaps_ciclo.app_integration import extend_analise_gaps_ciclo_app
from analise_inteligentes_diadesorte.app_integration import extend_analise_inteligentes_app
from resumo_modalidade.app_integration import extend_resumo_modalidade_app
from resumos_modalidade.app_integration import extend_resumos_modalidade_app
from ciclo_cobertura.app_integration import extend_ciclo_cobertura_app
from services.analise_lotofacil_service import AnaliseLotofacilService
from services.ciclo_service import CicloLotofacilService
from services.desdobramento_service import DesdobramentoLotofacilService
from _shared.desdobramento_especial.app_integration import register_desdobramento_especial

def create_app():
    app = Flask(__name__)
    
    # Configurações do banco de dados e da aplicação
    app.config['SECRET_KEY'] = 'sniper_lotofacil_secret'
    basedir = os.path.abspath(os.path.dirname(__file__))
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'instance', 'lotofacil.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['TEMPLATES_AUTO_RELOAD'] = True

    # Inicializa o banco de dados com a aplicação
    db.init_app(app)
    extend_config_app(app)
    cc_extend_app(app, 'lotofacil')
    extend_nav_app(app, 'lotofacil')
    extend_simulador_globo_app(app, 'lotofacil')
    extend_analise_cores_app(app)
    extend_posicao_app(app, 'lotofacil')
    extend_concentracao_app(app, 'lotofacil')
    extend_analise_estudos_app(app)
    extend_camadas_linhas_dd_du_app(app)
    extend_analise_escolha_visual_app(app)
    extend_analise_tubular_inteligente_app(app)
    extend_comportamento_analise_app(app)
    extend_analise_somas_digitos_app(app)
    extend_analise_gaps_ciclo_app(app)
    extend_analise_inteligentes_app(app)
    extend_resumo_modalidade_app(app)
    from resultados_sorteio.app_integration import extend_resultados_sorteio_app
    extend_resultados_sorteio_app(app)
    extend_resumos_modalidade_app(app)
    extend_ciclo_cobertura_app(app, 'lotofacil')

    # Registra os blueprints
    app.register_blueprint(index_bp)
    app.register_blueprint(analise_bp, url_prefix='/analise')
    register_conferencia_extras(conferencia_bp, 'lotofacil')
    app.register_blueprint(conferencia_bp, url_prefix='/central-conferencias')
    app.register_blueprint(modelos_bp, url_prefix='/modelos')
    app.register_blueprint(desdobramento_bp, url_prefix='/desdobramento')
    app.register_blueprint(config_bp, url_prefix='/configuracoes')
    app.register_blueprint(geradores_elite_bp)
    register_comparar(app, 'lotofacil')
    register_repeticao(app, 'lotofacil')

    # Criação do banco de dados caso não exista
    with app.app_context():
        import models.sorteio_lotofacil # Certificar que os modelos estão disponíveis
        import models.desdobramento
        import models.construtor_construcoes
        db.create_all()
        from caixa_excel.complemento import ensure_schema as _ensure_excel_comp
        _ensure_excel_comp(db)
        from geradores_elite.construtor.schema_ensure import ensure_construtor_schema
        ensure_construtor_schema()

    start_auto_sync_once(
        app,
        "services.api_lotofacil_service",
        "ApiLotofacilService",
    )
    register_desdobramento_especial(
        app,
        'lotofacil',
        CicloLotofacilService,
        DesdobramentoLotofacilService,
        analise_service_class=AnaliseLotofacilService,
    )
    register_filtros_posicao(app, 'lotofacil')

    return app

if __name__ == '__main__':
    app = create_app()
    porta = int(os.getenv('PORT', 5152))
    print(f"===========================================================")
    print(f"[OK] Servidor Lotofácil rodando em DESENVOLVIMENTO na porta {porta}")
    print(f"[URL] Acesse: http://localhost:{porta}")
    print(f"[URL] Sniper: http://localhost:{porta}/analise/")
    print(f"[URL] Conferência: http://localhost:{porta}/conferencia/")
    print(f"===========================================================")
    app.run(host='0.0.0.0', port=porta, debug=False, threaded=True)
