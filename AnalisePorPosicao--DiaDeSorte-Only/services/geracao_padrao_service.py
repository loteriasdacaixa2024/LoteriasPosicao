# -*- coding: utf-8 -*-
"""Fachada do Dia de Sorte. A geração mora em _shared/geracao_padrao."""
import os
import sys

_SHARED = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "_shared"))
if _SHARED not in sys.path:
    sys.path.insert(0, _SHARED)

from geracao_padrao.service import *  # noqa: F401,F403
from geracao_padrao.service import (  # noqa: F401
    GeracaoPadraoService,
    _BARATOS,
    gerar_com_base,
    leitura_repetidas,
    montar_concentrado,
    need_do_padrao,
    padroes_liberados,
    pool_por_linha,
)

GeracaoPadraoService.usar("diadesorte")
