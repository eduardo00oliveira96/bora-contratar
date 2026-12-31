import os
import re

os.environ.setdefault("SECRET_KEY", "k" * 32)
import app as A  # noqa: E402
from apps.core.navegacao import MENU  # noqa: E402

# Blueprints cujo papel é exigido por proteger_blueprint (before_request), sem @role_required nas rotas
UUID = "11111111-1111-4111-8111-111111111111"
PROTEGIDOS = ("vagas", "candidaturas", "empresas", "entrevistas_admin", "solicitacoes_admin", "admissao", "grupo")


def _app():
    a = A.create_app()
    a.config.update(WTF_CSRF_ENABLED=False)
    return a


def _itens(itens):
    for i in itens:
        yield i
        yield from _itens(i.filhos)


def test_menu_so_aponta_para_endpoints_que_existem():
    existentes = {r.endpoint for r in _app().url_map.iter_rules()}
    faltando = [i.endpoint for s in MENU for i in _itens(s.itens)
                if i.endpoint and i.endpoint not in existentes]
    assert not faltando, faltando


def test_blueprints_protegidos_barram_anonimo_em_toda_rota():
    a = _app()
    c = a.test_client()
    liberadas = []
    for r in a.url_map.iter_rules():
        if r.endpoint.split(".")[0] not in PROTEGIDOS or "GET" not in r.methods:
            continue
        resp = c.get(re.sub(r"<(?:uuid:)?\w+>", UUID, r.rule) if "<uuid:" in r.rule else re.sub(r"<(?:\w+:)?\w+>", "x", r.rule))
        if resp.status_code != 302 or "/auth/login" not in resp.headers["Location"]:
            liberadas.append(r.endpoint)
    assert not liberadas, liberadas


def test_prefixo_fica_no_blueprint_e_nao_no_registro():
    # url_prefix definido no construtor: register_blueprint não deve repetir/alterar o prefixo
    a = _app()
    for nome, bp in a.blueprints.items():
        regras = [r.rule for r in a.url_map.iter_rules() if r.endpoint.startswith(nome + ".")]
        assert all(r.startswith(bp.url_prefix or "/") for r in regras), nome
