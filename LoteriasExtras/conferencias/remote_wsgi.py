# Prefixos publicos via Nginx (X-Forwarded-Prefix / ProxyFix).
import os
from flask import send_from_directory
from werkzeug.middleware.proxy_fix import ProxyFix

_SHARED_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_shared")


def apply_proxy(app):
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    if "lotocheck_shared" not in app.view_functions:
        @app.route("/shared/<path:filename>")
        def lotocheck_shared(filename):
            return send_from_directory(_SHARED_DIR, filename)

    try:
        from _laboratorio.hook import attach_laboratorio
        attach_laboratorio(app)
    except Exception as exc:
        print(f"[laboratorio] rota não registrada: {exc}")

    return app
