import os
import time

import pytest

os.environ.setdefault("SECRET_KEY", "k" * 32)
import apps.usuarios.routes.auth as au  # noqa: E402
import apps.core.decorators as dec  # noqa: E402
import app as A  # noqa: E402

ID_A, ID_B, ID_EU = ("00000000-0000-0000-0000-00000000000%d" % i for i in (1, 2, 3))
BANCO = {}


@pytest.fixture
def cli(monkeypatch):
    BANCO.clear()
    BANCO.update({
        ID_A: {"id": ID_A, "tenant_id": "t1", "nome": "Ana", "papel": "rh", "ativo": True},
        ID_B: {"id": ID_B, "tenant_id": "t1", "nome": "Beto", "papel": "admin", "ativo": True},
        ID_EU: {"id": ID_EU, "tenant_id": "t1", "nome": "Eu", "papel": "gestor", "ativo": True},
    })
    monkeypatch.setattr(au, "buscar_usuario_do_tenant", lambda i, t: BANCO.get(i) if BANCO.get(i, {}).get("tenant_id") == t else None)
    monkeypatch.setattr(au, "atualizar_usuario", lambda i, t, c: BANCO[i].update(c))
    monkeypatch.setattr(dec, "revalidar_usuario", lambda *a: None)
    a = A.create_app()
    a.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    c = a.test_client()

    def entrar(papel="admin", uid="admin-1", tenant="t1"):
        with c.session_transaction() as s:
            s["user"] = {"id": uid, "tenant_id": tenant, "nome": "X", "papel": papel, "ativo": True, "tenants": {"nome": "T"}}
            s["revalidado_em"] = time.time()
    c.entrar = entrar
    return c


def test_admin_edita_nome_e_papel(cli):
    cli.entrar()
    cli.post(f"/auth/usuarios/{ID_A}/editar", data={"nome": "Ana Paula", "papel": "gestor"})
    assert BANCO[ID_A]["nome"] == "Ana Paula" and BANCO[ID_A]["papel"] == "gestor"


def test_papel_invalido_ou_admin_nao_e_aceito(cli):
    cli.entrar()
    cli.post(f"/auth/usuarios/{ID_A}/editar", data={"nome": "Ana", "papel": "admin"})   # admin não promove a admin
    cli.post(f"/auth/usuarios/{ID_A}/editar", data={"nome": "", "papel": "rh"})
    assert BANCO[ID_A]["papel"] == "rh" and BANCO[ID_A]["nome"] == "Ana"


def test_admin_nao_mexe_em_outro_admin_nem_em_si_mesmo(cli):
    cli.entrar(uid=ID_EU)
    cli.post(f"/auth/usuarios/{ID_B}/desativar", data={})
    cli.entrar(uid=ID_A, papel="admin")
    cli.post(f"/auth/usuarios/{ID_A}/desativar", data={})
    assert BANCO[ID_B]["ativo"] and BANCO[ID_A]["ativo"]


def test_desativar_e_reativar(cli):
    cli.entrar()
    cli.post(f"/auth/usuarios/{ID_A}/desativar", data={})
    assert BANCO[ID_A]["ativo"] is False
    cli.post(f"/auth/usuarios/{ID_A}/reativar", data={})
    assert BANCO[ID_A]["ativo"] is True


def test_outra_empresa_e_papel_sem_permissao(cli):
    cli.entrar(tenant="t2")
    cli.post(f"/auth/usuarios/{ID_A}/desativar", data={})
    assert BANCO[ID_A]["ativo"]
    cli.entrar(papel="rh")  # rh não gerencia usuários
    cli.post(f"/auth/usuarios/{ID_A}/desativar", data={})
    assert BANCO[ID_A]["ativo"]


def test_superadmin_pode_promover_a_admin(cli):
    cli.entrar(papel="superadmin", uid="sa")
    cli.post(f"/auth/usuarios/{ID_A}/editar", data={"nome": "Ana", "papel": "admin", "tenant_id": "t1"})
    assert BANCO[ID_A]["papel"] == "admin"


def test_tela_mostra_acoes_so_para_quem_pode_ser_editado(cli, monkeypatch):
    monkeypatch.setattr(au, "listar_usuarios_do_tenant", lambda t: list(BANCO.values()))
    cli.entrar(uid=ID_EU)
    html = cli.get("/auth/usuarios").get_data(as_text=True)
    assert f"/auth/usuarios/{ID_A}/editar" in html          # rh: editável
    assert f"/auth/usuarios/{ID_B}/editar" not in html      # admin: não
    assert f"/auth/usuarios/{ID_EU}/editar" not in html     # o próprio: não
