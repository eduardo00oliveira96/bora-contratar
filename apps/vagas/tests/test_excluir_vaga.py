import os
import time

import pytest

os.environ.setdefault("SECRET_KEY", "k" * 32)
import app as A  # noqa: E402
import apps.core.decorators as dec  # noqa: E402
import apps.vagas.models.vaga as mv  # noqa: E402
import apps.vagas.routes.vagas as rv  # noqa: E402

UUID = "11111111-1111-4111-8111-111111111111"
VAGA = {"id": UUID, "titulo": "Dev", "status_vaga": "publicada", "gestor_owner_id": "outro"}


@pytest.fixture
def cenario(monkeypatch):
    monkeypatch.setattr(dec, "revalidar_usuario", lambda *a: None)
    vaga, candidaturas, apagadas = dict(VAGA), [], []
    monkeypatch.setattr(rv, "get_vaga_by_id", lambda i: vaga)
    monkeypatch.setattr(rv, "get_all_vagas", lambda **k: [vaga])
    monkeypatch.setattr(mv, "select_tenant", lambda *a, **k: candidaturas)
    monkeypatch.setattr(mv, "delete_tenant", lambda t, filters: apagadas.append((t, filters["id"])))
    a = A.create_app()
    a.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    c = a.test_client()

    def entrar(papel, permissoes=()):
        with c.session_transaction() as s:
            s["user"] = {"id": "u", "tenant_id": "t1", "nome": "X", "papel": papel, "ativo": True,
                         "permissoes": list(permissoes), "tenants": {"nome": "T"}}
            s["revalidado_em"] = time.time()
    return c, entrar, vaga, candidaturas, apagadas


@pytest.mark.parametrize("papel,permissoes,pode", [
    ("superadmin", (), True), ("admin", (), True), ("rh", (), True),
    ("gestor", (), False), ("aprovador", (), False), ("colaborador", (), False),
    ("aprovador", ("vagas.gerenciar",), False), ("aprovador", ("vagas.excluir",), True),
    ("gestor", ("vagas.excluir",), False),  # a vaga é de outro gestor
])
def test_quem_pode_excluir(cenario, papel, permissoes, pode):
    c, entrar, _, _, apagadas = cenario
    entrar(papel, permissoes)
    assert c.post(f"/admin/vaga/{UUID}/excluir").status_code == 302
    assert apagadas == ([("vagas", UUID)] if pode else [])


def test_gestor_com_permissao_exclui_a_propria(cenario):
    c, entrar, vaga, _, apagadas = cenario
    vaga["gestor_owner_id"] = "u"
    entrar("gestor", ["vagas.excluir"])
    c.post(f"/admin/vaga/{UUID}/excluir")
    assert apagadas == [("vagas", UUID)]


def test_vaga_com_candidatura_nao_e_excluida(cenario):
    c, entrar, _, candidaturas, apagadas = cenario
    candidaturas.append({"id": "c1"})
    entrar("admin")
    r = c.post(f"/admin/vaga/{UUID}/excluir", follow_redirects=True)
    assert apagadas == [] and "já recebeu candidaturas" in r.text


def test_botoes_da_listagem_seguem_a_permissao(cenario):
    c, entrar, *_ = cenario
    excluir, editar = f"/admin/vaga/{UUID}/excluir", f"/admin/vaga/{UUID}/editar"
    for papel, permissoes, ve_excluir, ve_editar in (("rh", [], True, True), ("aprovador", ["vagas.gerenciar"], False, True),
                                                     ("aprovador", ["vagas.excluir"], True, False)):
        entrar(papel, permissoes)
        html = c.get("/admin/vagas").text
        assert (excluir in html, editar in html) == (ve_excluir, ve_editar), (papel, permissoes)
