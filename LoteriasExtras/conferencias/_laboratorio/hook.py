# -*- coding: utf-8 -*-
from _laboratorio.routes import register_laboratorio_routes


def attach_laboratorio(app):
    register_laboratorio_routes(app)
    return app
