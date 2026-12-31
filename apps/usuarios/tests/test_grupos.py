import os
import time

import pytest

os.environ.setdefault("SECRET_KEY", "k" * 32)
import apps.usuarios.routes.grupos as gr  # noqa: E402
import apps.core.decorators as dec  # noqa: E402
import app as A  # noqa: E402
from apps.core.navegacao import montar_menu  # noqa: E402
from apps.core.permissoes import CATALOGO, chaves_validas, permite  # noqa: E402


def test_permissao_cobre_so_seus_endpoints():
    assert permite(["vagas.gerenciar"], "vagas.vaga_nova")
    assert not permite(["vagas.gerenciar"], "candidaturas.candidato_anonimizar")
    assert permite(["fichas.gerenciar"], "vagas.fichas_editar")
    assert not permite([], "vagas.vaga_nova") and not permite(None, "vagas.vaga_nova")


def test_chaves_desconhecidas_sao_ignoradas():
    assert chaves_validas(["vagas.gerenciar", "inventada", "usuarios.gerenciar"]) == ["vagas.gerenciar"]


def test_catalogo_so_aponta_para_endpoints_que_existem():
    from fnmatch import fnmatchcase
    existentes = [r.endpoint for r in A.create_app().url_map.iter_rules()]
    for p in CATALOGO:
        for padrao in p.endpoints:
            assert any(fnmatchcase(e, padrao) for e in existentes), f"{p.chave}: {padrao}"


def test_gestao_de_usuarios_e_grupos_nao_e_concedivel():
    for e in ("auth.gerenciar_usuarios", "auth.usuario_editar", "grupo.novo", "grupo.editar", "grupo.listar"):
        assert not any(permite([p.chave], e) for p in CATALOGO), e


def test_menu_soma_permissoes_ao_papel():
    def rotulos(m):
        return {i["rotulo"] for s in m["secoes"] for i in s["itens"]}
    sem = rotulos(montar_menu("gestor", "painel.dashboard"))
    com = rotulos(montar_menu("gestor", "painel.dashboard", ["relatorios.ver"]))
    assert "Relatórios" not in sem and "Relatórios" in com
    assert sem <= com


@pytest.fixture
def cli(monkeypatch):
    monkeypatch.setattr(dec, "revalidar_usuario", lambda *a: None)
    a = A.create_app()
    a.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    c = a.test_client()

    def entrar(papel, permissoes=()):
        with c.session_transaction() as s:
            s["user"] = {"id": "u", "tenant_id": "t1", "nome": "X", "papel": papel, "ativo": True,
                         "permissoes": list(permissoes), "tenants": {"nome": "T"}}
            s["revalidado_em"] = time.time()
    c.entrar = entrar
    return c


def test_grupo_libera_rota_que_o_papel_nao_tem(cli, monkeypatch):
    import apps.vagas.routes.vagas as adm
    monkeypatch.setattr(adm, "get_all_vagas", lambda *a, **k: [])
    cli.entrar("gestor")
    assert cli.get("/admin/vagas").status_code == 302          # papel sozinho: barrado
    cli.entrar("gestor", ["vagas.gerenciar"])
    r = cli.get("/admin/vagas")
    assert r.status_code != 302                                   # papel + grupo: passa


def test_grupo_nao_da_acesso_a_gestao_de_grupos(cli, monkeypatch):
    monkeypatch.setattr(gr, "listar_grupos", lambda: [])
    cli.entrar("rh", [p.chave for p in CATALOGO])
    assert cli.get("/grupos/").status_code == 302
    cli.entrar("admin")
    assert cli.get("/grupos/").status_code == 200


def test_nao_cria_grupo_com_nome_repetido(monkeypatch):
    import apps.usuarios.models.grupo as mg
    monkeypatch.setattr(mg, "get_tenant_id", lambda: "t1")
    monkeypatch.setattr(mg, "select_tenant", lambda *a, **k: [{"nome": "RH Extra"}])
    assert mg.criar_grupo("rh extra", "", [], []) is None


def test_formulario_lista_todas_as_permissoes_e_os_usuarios(cli, monkeypatch):
    monkeypatch.setattr(gr, "_usuarios", lambda: [{"id": "u1", "nome": "Ana", "papel": "gestor"}])
    cli.entrar("admin")
    html = cli.get("/grupos/novo").get_data(as_text=True)
    assert html.count('name="permissoes"') == len(CATALOGO) and 'value="u1"' in html


def test_tem_le_as_permissoes_do_usuario():
    from apps.core.permissoes import tem
    assert tem({"permissoes": ["feedback.gerenciar"]}, "feedback.gerenciar")
    assert not tem({"permissoes": []}, "feedback.gerenciar") and not tem(None, "x") and not tem({}, "x")


def test_gestor_com_permissao_ve_a_gestao_de_pesquisas(cli, monkeypatch):
    import apps.pesquisas.routes.pesquisa as ps
    monkeypatch.setattr(ps, "pendentes", lambda u: [])
    monkeypatch.setattr(ps, "listar_com_andamento", lambda: [{"id": "p", "titulo": "Clima XYZ", "status": "rascunho", "perguntas": 0, "respostas": 0, "elegiveis": 0}])
    cli.entrar("gestor")
    sem = cli.get("/pesquisas/").get_data(as_text=True)
    cli.entrar("gestor", ["pesquisas.gerenciar"])
    com = cli.get("/pesquisas/").get_data(as_text=True)
    assert "Clima XYZ" not in sem and "Clima XYZ" in com
