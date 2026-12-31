import os
import time

import pytest

os.environ.setdefault("SECRET_KEY", "k" * 32)
import apps.entrevistas.routes.entrevista as ent  # noqa: E402
import apps.core.decorators as dec  # noqa: E402
import app as A  # noqa: E402


@pytest.fixture
def cli(monkeypatch):
    monkeypatch.setattr(dec, "revalidar_usuario", lambda *a: None)
    a = A.create_app()
    a.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    c = a.test_client()
    with c.session_transaction() as s:
        s["user"] = {"id": "u", "tenant_id": "t1", "nome": "X", "papel": "rh", "ativo": True, "tenants": {"nome": "T"}}
        s["revalidado_em"] = time.time()
    return c


def test_etapa_de_outra_candidatura_e_recusada(cli, monkeypatch):
    chamadas = []
    monkeypatch.setattr(ent, "select_tenant", lambda *a, **k: [])
    monkeypatch.setattr(ent, "avancar_etapa", lambda *a, **k: chamadas.append(a))
    r = cli.post("/entrevistas/api/mover", json={"candidatura_id": "c1", "entrevista_id": "e9", "acao": "reprovar"})
    assert r.status_code == 404 and not chamadas


def test_etapa_da_propria_candidatura_avanca(cli, monkeypatch):
    chamadas = []
    monkeypatch.setattr(ent, "select_tenant", lambda *a, **k: [{"id": "e1"}])
    monkeypatch.setattr(ent, "avancar_etapa", lambda *a, **k: chamadas.append(a))
    r = cli.post("/entrevistas/api/mover", json={"candidatura_id": "c1", "entrevista_id": "e1", "acao": "reprovar"})
    assert r.status_code == 200 and len(chamadas) == 1


def test_contratado_nao_vai_para_banco_de_talentos(cli, monkeypatch):
    movidos = []
    monkeypatch.setattr(ent, "get_candidatura_by_id", lambda i: {"status": "Contratado"})
    monkeypatch.setattr(ent, "mover_banco_talentos", lambda i: movidos.append(i))
    r = cli.post("/entrevistas/api/mover", json={"candidatura_id": "c1", "acao": "talento"})
    assert r.status_code == 400 and not movidos
