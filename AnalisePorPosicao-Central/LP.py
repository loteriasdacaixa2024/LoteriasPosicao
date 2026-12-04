import atexit
import logging
import os
import re
import sys
from io import BytesIO
from urllib.parse import quote

import requests
from flask import Flask, Response, jsonify, redirect, render_template, request, send_file
from jinja2 import ChoiceLoader, FileSystemLoader
from werkzeug.middleware.proxy_fix import ProxyFix

_SHARED = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "_shared"))
_POS_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
for _p in (_POS_ROOT, _SHARED):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from configuracoes.app_integration import extend_config_app
from configuracoes.config import MODALITIES as MODALITIES_CFG
from configuracoes.public_urls import (
    CENTRAL_PORT,
    is_tunnel_or_remote_host,
    modalities_public_map,
    modality_public_url,
    normalize_script_prefix,
    rewrite_html_public_prefix,
)
from configuracoes.routes_central import config_central_bp
from _shared.analises_gerais.routes_central import analises_gerais_bp
from _shared.modality_launcher import (
    start_all_modalities,
    status_modalities,
    stop_all_modalities,
)
from _shared.componentes_launcher import (
    boot_satelites_depois_da_central,
    ensure_conferencias,
    run_download_job,
    status_componentes,
    status_conferencias,
    status_download,
    stop_conferencias_if_started_by_us,
)
from modality_proxy import proxy_modality_request

log = logging.getLogger("lp.estatisticas_excel")

app = Flask(__name__)
app.config["TEMPLATES_AUTO_RELOAD"] = True
app.jinja_env.auto_reload = True
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
extend_config_app(app)
app.register_blueprint(config_central_bp, url_prefix="/configuracoes")

_tpl_ag = os.path.join(_SHARED, "analises_gerais", "templates")
_loaders = [app.jinja_loader, FileSystemLoader(_tpl_ag)]
app.jinja_loader = ChoiceLoader(_loaders)

app.register_blueprint(analises_gerais_bp, url_prefix="/analises-gerais")


def _shutdown_orquestracao():
    stop_conferencias_if_started_by_us()
    stop_all_modalities()


atexit.register(_shutdown_orquestracao)

MODALIDADES = {
    key: (int(meta["porta"]), meta.get("nome", key))
    for key, meta in MODALITIES_CFG.items()
}

_PROXY_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"]


def _request_public_host():
    host = request.headers.get("X-Forwarded-Host") or request.host
    scheme = (
        request.headers.get("X-Forwarded-Proto")
        or request.scheme
        or "http"
    )
    prefix = normalize_script_prefix(
        request.script_root,
        request.headers.get("X-Forwarded-Prefix", ""),
    )
    return host, scheme, prefix


def _prefix_modality_paths(text: str, public_prefix: str) -> str:
    """Completa /m/... com o prefixo público do Nginx, sem duplicar."""
    p = (public_prefix or "").rstrip("/")
    if not p or not text:
        return text
    return re.sub(r"""(['"`])/m/""", rf"\1{p}/m/", text)


@app.after_request
def _adapt_public_prefix(resp):
    prefix = normalize_script_prefix(
        request.script_root,
        request.headers.get("X-Forwarded-Prefix", ""),
    )
    if not prefix:
        return resp
    loc = resp.headers.get("Location")
    if loc and loc.startswith("/") and not loc.startswith(prefix):
        resp.headers["Location"] = prefix + loc
    ct = (resp.content_type or "").lower()
    if "text/html" not in ct and "javascript" not in ct:
        return resp
    data = resp.get_data(as_text=True)
    if request.path.startswith("/m/"):
        new = _prefix_modality_paths(data, prefix)
    else:
        new = rewrite_html_public_prefix(data, prefix)
    if new != data:
        resp.set_data(new)
        resp.headers.pop("Content-Length", None)
    return resp


@app.route("/")
def central_dashboard():
    host, scheme, prefix = _request_public_host()
    mods = modalities_public_map(
        request_host=host, request_scheme=scheme, request_prefix=prefix,
    )
    ordem = [
        "lotofacil", "diadesorte", "lotomania", "quina", "megasena",
        "maismilionaria", "duplasena", "timemania", "supersete",
    ]
    cards = [mods[k] for k in ordem if k in mods]
    return render_template(
        "index.html",
        modality_cards=cards,
        modality_urls={k: v["url"] for k, v in mods.items()},
        modality_ports={k: v["porta"] for k, v in mods.items()},
        central_port=CENTRAL_PORT,
        via_proxy=is_tunnel_or_remote_host(host) or bool(prefix),
    )


@app.route("/goto/<mod_id>/", defaults={"subpath": ""})
@app.route("/goto/<mod_id>/<path:subpath>")
def goto_modalidade(mod_id, subpath):
    """
    Local → http://localhost:515x/...
    Tunnel → /m/<mod>/...  (mesma origem 8083)
    """
    if mod_id not in MODALIDADES:
        return jsonify({"error": "Modalidade não encontrada"}), 404
    host, scheme, prefix = _request_public_host()
    path = "/" + (subpath or "") if subpath else "/"
    target = modality_public_url(
        mod_id, path,
        request_host=host,
        request_scheme=scheme,
        request_prefix=prefix,
    )
    qs = request.query_string.decode("utf-8", errors="ignore")
    if qs:
        target = target + ("&" if "?" in target else "?") + qs
    return redirect(target, code=302)


@app.route("/m/<mod_id>/", defaults={"subpath": ""}, methods=_PROXY_METHODS)
@app.route("/m/<mod_id>/<path:subpath>", methods=_PROXY_METHODS)
def proxy_modalidade(mod_id, subpath):
    """Proxy path-based: /m/duplasena/... → 127.0.0.1:5158/..."""
    mod_data = MODALIDADES.get(mod_id)
    if not mod_data:
        return jsonify({"error": "Modalidade não encontrada"}), 404
    port, _nome = mod_data
    return proxy_modality_request(mod_id, port, subpath, request)


@app.route("/api/modelos/<mod_id>", methods=["POST"])
def proxy_modelos(mod_id):
    mod_data = MODALIDADES.get(mod_id)
    if not mod_data:
        return jsonify({"error": "Modalidade não encontrada"}), 404

    port, nome = mod_data
    try:
        r = requests.post(f"http://127.0.0.1:{port}/modelos/api/backtesting", timeout=120)
        if r.status_code == 200:
            data = r.json()
            data["modalidade_nome"] = nome
            return jsonify(data)
        if r.status_code == 404:
            return jsonify({"error": "Endpoint de modelos não encontrado nesta loteria."})
        return jsonify({"error": f"Erro {r.status_code} na origem."})
    except requests.exceptions.RequestException:
        return jsonify({"error": "API Offline ou tempo limite excedido."})


@app.route("/api/modelos/<mod_id>/gerar/<int:modelo_id>", methods=["POST"])
def proxy_gerar_modelo(mod_id, modelo_id):
    mod_data = MODALIDADES.get(mod_id)
    if not mod_data:
        return jsonify({"error": "Modalidade não encontrada"}), 404
    port, _nome = mod_data
    try:
        r = requests.post(
            f"http://127.0.0.1:{port}/modelos/api/gerar/{modelo_id}",
            timeout=120,
        )
        return Response(
            r.content,
            status=r.status_code,
            content_type=r.headers.get("Content-Type", "application/json"),
        )
    except requests.exceptions.RequestException as e:
        return jsonify({"error": f"API Offline: {e}"}), 502


@app.route("/api/urls")
def api_urls_publicas():
    host, scheme, prefix = _request_public_host()
    return jsonify({
        "status": "success",
        "central_port": CENTRAL_PORT,
        "via_proxy": is_tunnel_or_remote_host(host) or bool(prefix),
        "modalities": modalities_public_map(
            request_host=host, request_scheme=scheme, request_prefix=prefix,
        ),
    })


_ESTRUTURA_GERADOR = {
    "gaps": "ATR + RÉGUA",
    "comportamento": "PA/PR/RT/MO/MS",
    "construtor": "SOMA + PADRÃO",
    "concentracao": "CONC",
    "ciclo": "CICLO",
    "resumo": "RESUMO",
    "engine": "ENGINE",
    "elite": "ELITE",
    "estatisticas": "FREQ + CICLO",
    "posicao": "POS",
    "repeticao": "REP",
    "digitos": "DÍG + SOMA",
    "tubular": "ESCOLHA + TUBO",
    "gc": "PADRÃO",
    "sniper": "SNIPER",
}


def _analise_geradores(key: str):
    """Último backtesting, com a contagem de cada faixa premiada.

    O total e os pontos somam só essas faixas. Quem não gerou aposta volta
    com o erro gravado, sem entrar na conta como zero.
    """
    try:
        from resumos_modalidade.backtest_auto import _ler_execucao
        from resumos_modalidade.service import _GERADORES
        caminhos = {codigo: path for _titulo, path, codigo in _GERADORES}
        execucao = _ler_execucao(key)
    except Exception:
        return {"linhas": [], "faixas": [], "concursos": 0}
    if not execucao:
        return {"linhas": [], "faixas": [], "concursos": 0}
    saida = []
    faixas = []
    for linha in list(execucao.get("linhas") or []):
        faixas = list(linha.get("faixas") or faixas)
        contagem = [int(n) for n in (linha.get("contagem") or [])]
        apostas = int(linha.get("apostas") or 0)
        score = int(linha.get("score") or 0)
        hits = {
            str(faixa): int(qtd)
            for faixa, qtd in zip(faixas, contagem)
        }
        saida.append({
            "titulo": linha.get("titulo") or "",
            "codigo": linha.get("codigo") or "",
            "estrutura": _ESTRUTURA_GERADOR.get(linha.get("codigo") or "", ""),
            "href": caminhos.get(linha.get("codigo") or "", ""),
            "erro": (linha.get("erro") or "").strip(),
            "apostas": apostas,
            "media": linha.get("media"),
            "melhor": linha.get("melhor"),
            "faixas": faixas,
            "contagem": contagem,
            "hits": hits,
            "total": int(linha.get("total_faixas") or 0),
            "score": score,
            "por_aposta": round(score / apostas, 4) if apostas else 0,
        })
    return {
        "linhas": saida,
        "faixas": faixas,
        "concursos": int(execucao.get("concursos") or 0),
        "inicio": execucao.get("inicio"),
        "fim": execucao.get("fim"),
    }


@app.route("/api/geradores-backtest/<mod_id>")
def api_geradores_backtest(mod_id):
    if mod_id not in MODALIDADES:
        return jsonify({"sucesso": False, "erro": "Modalidade não encontrada"}), 404
    pacote = _analise_geradores(mod_id)
    return jsonify({"sucesso": True, **pacote})


def _should_boot_modalities() -> bool:
    if os.environ.get("CENTRAL_SEM_BOOT") == "1":
        return False
    return os.environ.get("WERKZEUG_RUN_MAIN") != "true"


@app.route("/api/modalidades/status", methods=["GET"])
def api_modalidades_status():
    st = status_modalities()
    return jsonify({"status": "success", **st})


@app.route("/api/modalidades/iniciar", methods=["POST"])
def api_modalidades_iniciar():
    body = request.get_json(silent=True) or {}
    force = bool(body.get("force"))
    st = start_all_modalities(force=force, wait_online=True)
    return jsonify({"status": "success", **st})


@app.route("/api/componentes/status", methods=["GET"])
def api_componentes_status():
    return jsonify({"status": "success", **status_componentes()})


@app.route("/api/componentes/download/status", methods=["GET"])
def api_download_status():
    return jsonify({"status": "success", **status_download()})


@app.route("/api/componentes/download/atualizar", methods=["POST"])
def api_download_atualizar():
    st = run_download_job()
    okish = bool(st.get("ok") or st.get("duplicado") or st.get("em_andamento"))
    http = 200 if okish else 500
    return jsonify({"status": "success" if st.get("ok") else "error", **st}), http


@app.route("/api/componentes/conferencias/status", methods=["GET"])
def api_conferencias_status():
    return jsonify({"status": "success", **status_conferencias()})


@app.route("/api/componentes/conferencias/abrir", methods=["POST"])
def api_conferencias_abrir():
    st = ensure_conferencias()
    http = 200 if st.get("ok") else 503
    return jsonify({"status": "success" if st.get("ok") else "error", **st}), http


@app.route("/api/estatisticas-basicas/todas.xlsx", methods=["GET"])
def api_estatisticas_todas_xlsx():
    """Excel único com a seção 2 de cada modalidade. A cópia fica na raiz do acervo."""
    try:
        from analise_escolha_visual.export_estatisticas import (
            ARQUIVO_CONSOLIDADO,
            gerar_consolidado,
        )
        res = gerar_consolidado()
    except Exception:
        log.exception("Falha ao consolidar as estatísticas básicas.")
        return jsonify({
            "sucesso": False,
            "mensagem": "Não foi possível gerar o arquivo agora.",
        }), 500
    if not res.get("ok") or not res.get("conteudo"):
        return jsonify({
            "sucesso": False,
            "mensagem": res.get("mensagem") or "Não foi possível gerar o arquivo agora.",
        }), 503
    bio = BytesIO(res["conteudo"])
    bio.seek(0)
    resp = send_file(
        bio,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=ARQUIVO_CONSOLIDADO,
        max_age=0,
    )
    resp.headers["Cache-Control"] = "no-store"
    if res.get("mensagem"):
        resp.headers["X-Estatisticas-Aviso"] = quote(res["mensagem"])
    return resp


if __name__ == "__main__":
    try:
        if _should_boot_modalities():
            print("[Central] Subindo apps das modalidades (5152–5160) para links e APIs…")
            start_all_modalities(wait_online=True)
        boot_satelites_depois_da_central(CENTRAL_PORT)
        print(f"[Central] Interface: http://127.0.0.1:{CENTRAL_PORT}")
        app.run(
            host="0.0.0.0",
            port=CENTRAL_PORT,
            debug=False,
            threaded=True,
            use_reloader=False,
        )
    except KeyboardInterrupt:
        print("\n[Central] Encerrando.")
    except OSError as e:
        print(f"[Central] Porta {CENTRAL_PORT} indisponível: {e}")
        sys.exit(1)
