import certifi
import requests
from typing import Dict, Any, Optional, Set, List

from models.shared import db
from models.sorteio_maismilionaria import SorteioMaisMilionaria

BASE_URL = "https://servicebus2.caixa.gov.br/portaldeloterias/api/maismilionaria/"


class ApiMaisMilionariaService:
    @staticmethod
    def get_headers():
        return {"Accept": "application/json", "User-Agent": "Mozilla/5.0"}

    @staticmethod
    def _get(url: str, timeout: int = 30):
        headers = ApiMaisMilionariaService.get_headers()
        ultimo_erro = None
        for verify in (certifi.where(), False):
            try:
                return requests.get(url, headers=headers, timeout=timeout, verify=verify)
            except requests.exceptions.RequestException as exc:
                ultimo_erro = exc
        if ultimo_erro:
            raise ultimo_erro

    @staticmethod
    def buscar_ultimo_concurso(timeout: int = 30) -> int:
        try:
            r = ApiMaisMilionariaService._get(BASE_URL, timeout=timeout)
            if r.status_code != 200:
                return 0
            d = r.json()
            return int(d.get("numero") or d.get("numeroConcurso") or 0)
        except Exception as e:
            print(f"[API Caixa] Erro: {e}")
        return 0

    @staticmethod
    def buscar_concurso_especifico(numero: int) -> Optional[dict]:
        try:
            r = ApiMaisMilionariaService._get(f"{BASE_URL}{numero}")
            return r.json() if r.status_code == 200 else None
        except Exception:
            return None

    @staticmethod
    def _extrair_trevos(dados: dict) -> Optional[List[int]]:
        for campo in ("trevosSorteados", "listaBolasTrevo", "trevo", "trevos", "listaTrevo", "dezenasTrevo", "bolasTrevo"):
            val = dados.get(campo)
            if val and len(val) >= 2:
                return [int(v) for v in val[:2]]
        return None

    @staticmethod
    def _concursos_no_banco() -> Set[int]:
        return {r[0] for r in db.session.query(SorteioMaisMilionaria.concurso).all()}

    @staticmethod
    def status_banco() -> Dict[str, Any]:
        total = SorteioMaisMilionaria.query.count()
        min_local = db.session.query(db.func.min(SorteioMaisMilionaria.concurso)).scalar()
        max_local = db.session.query(db.func.max(SorteioMaisMilionaria.concurso)).scalar()
        ultimo_api = ApiMaisMilionariaService.buscar_ultimo_concurso(timeout=20)
        alvo = ultimo_api or max_local or 0
        faltantes = 0
        if alvo:
            gravados = db.session.query(SorteioMaisMilionaria.concurso).filter(
                SorteioMaisMilionaria.concurso >= 1, SorteioMaisMilionaria.concurso <= alvo
            ).count()
            faltantes = max(0, alvo - gravados)
        api_offline = ultimo_api == 0 and (max_local or 0) > 0
        completo = faltantes == 0 and total > 0 and (min_local or 0) == 1 and ultimo_api > 0
        return {
            "total_registros": total, "concurso_minimo": min_local or 0, "concurso_maximo": max_local or 0,
            "ultimo_concurso_api": ultimo_api, "alvo_sincronizacao": alvo, "concursos_faltantes": faltantes,
            "api_offline": api_offline, "completo": completo, "precisa_sincronizar": faltantes > 0 or total == 0,
        }

    @staticmethod
    def _salvar_concurso(concurso: int, dados: dict) -> bool:
        raw = dados.get("dezenasSorteadasOrdemSorteio") or dados.get("listaDezenas")
        if raw:
            raw = raw[:6]
        trevos = ApiMaisMilionariaService._extrair_trevos(dados)
        if not raw or len(raw) != 6 or not trevos:
            return False
        dez = [int(d) for d in raw]
        tr = [int(t) for t in trevos]
        db.session.merge(SorteioMaisMilionaria(
            concurso=concurso, data=dados.get("dataApuracao", "") or dados.get("data", ""),
            d1=dez[0], d2=dez[1], d3=dez[2], d4=dez[3], d5=dez[4], d6=dez[5], t1=tr[0], t2=tr[1],
        ))
        return True

    @classmethod
    def sincronizar_banco(cls, modo: str = "completo", limite: int = 60, teto_concurso: Optional[int] = None) -> Dict[str, Any]:
        limite = max(1, min(int(limite or 60), 200))
        ultimo_oficial = teto_concurso or cls.buscar_ultimo_concurso()
        if not ultimo_oficial:
            return {"status": "error", "message": "Não foi possível consultar a API da Caixa. Verifique sua conexão."}
        presentes = cls._concursos_no_banco()
        max_local = max(presentes) if presentes else 0
        candidatos = list(range(max_local + 1, ultimo_oficial + 1)) if modo == "incremental" else [i for i in range(1, ultimo_oficial + 1) if i not in presentes]
        if not candidatos:
            st = cls.status_banco()
            return {"status": "info", "message": f"Base completa: {st['total_registros']} concursos (1 a {ultimo_oficial}).", "news": 0, "continuar": False, **st}
        lote = candidatos[:limite]
        sucessos = falhas = 0
        for concurso in lote:
            print(f"[API Caixa] +Milionária {concurso}/{ultimo_oficial}...", end="", flush=True)
            dados = cls.buscar_concurso_especifico(concurso)
            if dados and cls._salvar_concurso(concurso, dados):
                sucessos += 1
                print(" [OK]")
            else:
                falhas += 1
                print(" [FALHOU]")
        db.session.commit()
        restantes = len(candidatos) - len(lote)
        st = cls.status_banco()
        if sucessos > 0:
            try:
                from analise_comparar.melhores15 import agendar_melhores15
                agendar_melhores15("maismilionaria")
            except Exception:
                pass
        msg = (f"{sucessos} concurso(s) importado(s) neste lote. Faltam {restantes} de {len(candidatos)} — continue a sincronização." if restantes > 0
               else f"Sincronização concluída! {sucessos} concurso(s) importado(s) neste lote.")
        return {"status": "progress" if restantes > 0 else "success", "message": msg, "news": sucessos, "falhas": falhas,
                "processados_lote": len(lote), "faltantes_restantes": restantes, "faltantes_total": len(candidatos),
                "ultimo_oficial": ultimo_oficial, "continuar": restantes > 0, **st}
