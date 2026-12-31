"""Fluxos que dependem do banco. Criam uma empresa temporária no projeto do .env e a apagam no fim."""
import hashlib
import io
import re
import secrets
import time

import pytest

pytestmark = pytest.mark.integracao


@pytest.fixture(scope="module")
def app():
    from app import create_app

    a = create_app()
    a.config.update(TESTING=True)
    return a


@pytest.fixture
def banco():
    from apps.core.conexao_supabase import get_supabase_client

    return get_supabase_client()


@pytest.fixture
def empresa(banco):
    t = banco.table("tenants").insert({"nome": "Teste", "slug": "t-" + secrets.token_hex(3)}).execute().data[0]["id"]
    usuario = banco.table("usuarios").insert(
        {"tenant_id": t, "nome": "RH", "email": "t@x.com", "papel": "rh"}).execute().data[0]["id"]
    yield {"tenant": t, "usuario": usuario}
    banco.table("tenants").delete().eq("id", t).execute()


def test_email_chega_ao_envio(app, monkeypatch):
    import apps.core.email_service as es

    enviados = []
    monkeypatch.setattr(es, "_enviar_email_sync", lambda *a: enviados.append(a))
    with app.test_request_context():
        es.enviar_email("a@b.com", "assunto", "<p>x</p>")
    time.sleep(1)
    assert len(enviados) == 1


def test_divulgar_salario_segue_o_formulario(app, empresa):
    from flask import g
    from apps.vagas.models.vaga import create_vaga, get_vaga_by_id, update_vaga

    with app.test_request_context():
        g.usuario = {"tenant_id": empresa["tenant"], "id": empresa["usuario"]}
        vaga = create_vaga({"titulo": "V", "divulgacao_salario": "Inserir Salário", "salario": 5000})
        assert get_vaga_by_id(vaga)["divulgar_salario"] is True
        update_vaga(vaga, {"titulo": "V", "divulgacao_salario": "Salário a combinar"})
        assert get_vaga_by_id(vaga)["divulgar_salario"] is False


def _candidatura(banco, empresa, status):
    t = empresa["tenant"]
    vaga = banco.table("vagas").insert({"tenant_id": t, "titulo": "V"}).execute().data[0]["id"]
    cand = banco.table("candidatos").insert(
        {"tenant_id": t, "nome": "Maria", "cpf": "529.982.247-25", "email": "m@x.com"}).execute().data[0]["id"]
    cdt = banco.table("candidaturas").insert(
        {"tenant_id": t, "vaga_id": vaga, "candidato_id": cand, "status": status}).execute().data[0]["id"]
    etapa = banco.table("etapas_entrevista").insert(
        {"tenant_id": t, "vaga_id": vaga, "titulo": "E1", "ordem": 1}).execute().data[0]["id"]
    ent = banco.table("entrevistas_candidato").insert(
        {"tenant_id": t, "candidatura_id": cdt, "etapa_id": etapa, "status": "agendado"}).execute().data[0]["id"]
    return vaga, cdt, ent


@pytest.mark.parametrize("acao,esperado", [("aprovado", "Aprovado_Entrevistas"), ("reprovado", "Reprovado")])
def test_avancar_etapa_notifica_sem_erro(app, banco, empresa, acao, esperado):
    from flask import g
    from apps.entrevistas.models.entrevista import avancar_etapa

    _, cdt, ent = _candidatura(banco, empresa, "Em_Entrevistas")
    with app.test_request_context():
        g.usuario = {"tenant_id": empresa["tenant"], "id": empresa["usuario"]}
        avancar_etapa(ent, acao, "feedback", empresa["usuario"])
    assert banco.table("candidaturas").select("status").eq("id", cdt).execute().data[0]["status"] == esperado
    assert banco.table("notificacoes").select("id").eq("tenant_id", empresa["tenant"]).execute().data


def test_cpf_existente_nao_e_sobrescrito(app, banco, empresa):
    t = empresa["tenant"]
    vaga = banco.table("vagas").insert(
        {"tenant_id": t, "titulo": "P", "status_vaga": "publicada", "ativo": True}).execute().data[0]["id"]
    cand = banco.table("candidatos").insert(
        {"tenant_id": t, "nome": "Maria", "cpf": "529.982.247-25", "email": "m@x.com"}).execute().data[0]["id"]
    cdt = banco.table("candidaturas").insert(
        {"tenant_id": t, "vaga_id": vaga, "candidato_id": cand, "resumo": "ORIGINAL"}).execute().data[0]["id"]
    cli = app.test_client()
    token = re.search(r'name="csrf_token" value="([^"]+)"', cli.get("/").get_data(as_text=True)).group(1)
    for cpf in ("52998224725", "529.982.247-25"):  # sem e com máscara
        cli.post(f"/vaga/{vaga}/apply", data={
            "csrf_token": token, "nome": "ATACANTE", "cpf": cpf, "telefone": "1", "email": "atk@x.com",
            "aceito_termos": "1", "curriculo": (io.BytesIO(b"%PDF-1.4 x"), "cv.pdf")},
            content_type="multipart/form-data")
    assert banco.table("candidaturas").select("resumo").eq("id", cdt).execute().data[0]["resumo"] == "ORIGINAL"
    assert banco.table("candidatos").select("nome").eq("id", cand).execute().data[0]["nome"] == "Maria"
    assert len(banco.table("candidatos").select("id").eq("tenant_id", t).execute().data) == 1


def test_gestor_nao_ve_solicitacao_de_outro(app, banco, empresa):
    t = empresa["tenant"]
    dono = banco.table("usuarios").insert(
        {"tenant_id": t, "nome": "G1", "email": "g1@x.com", "papel": "gestor"}).execute().data[0]["id"]
    outro = banco.table("usuarios").insert(
        {"tenant_id": t, "nome": "G2", "email": "g2@x.com", "papel": "gestor"}).execute().data[0]["id"]
    vaga = banco.table("vagas").insert(
        {"tenant_id": t, "titulo": "S", "status_vaga": "solicitada", "criado_por": dono, "gestor_owner_id": dono}
    ).execute().data[0]["id"]

    def abrir(uid):
        cli = app.test_client()
        with cli.session_transaction() as s:
            s["revalidado_em"] = time.time()
            s["user"] = {"id": uid, "tenant_id": t, "nome": "G", "papel": "gestor", "ativo": True, "tenants": {"nome": "T"}}
        return cli.get(f"/solicitacao/{vaga}")

    assert abrir(dono).status_code == 200
    resposta = abrir(outro)
    assert resposta.status_code == 302 and resposta.headers["Location"].endswith("/admin/")


def _entrar(app, empresa, papel="rh"):
    cli = app.test_client()
    with cli.session_transaction() as s:
        s["revalidado_em"] = time.time()
        s["user"] = {"id": empresa["usuario"], "tenant_id": empresa["tenant"], "nome": "RH", "papel": papel,
                     "ativo": True, "tenants": {"nome": "T"}}
    return cli


def _status(banco, cdt):
    return banco.table("candidaturas").select("status,nota").eq("id", cdt).execute().data[0]


def test_banco_aceita_status_ajustes_pendentes(banco, empresa):
    vaga = banco.table("vagas").insert({"tenant_id": empresa["tenant"], "titulo": "V"}).execute().data[0]["id"]
    try:
        banco.table("vagas").update({"status_vaga": "ajustes_pendentes"}).eq("id", vaga).execute()
    except Exception as e:
        pytest.skip(f"aplique supabase/migrations/015_status_vaga_ajustes.sql no banco ({str(e)[:60]})")


def test_etapa_nova_chega_aos_candidatos_em_andamento(app, banco, empresa):
    from flask import g
    from apps.entrevistas.models.entrevista import adicionar_etapa, avancar_etapa, get_progresso_candidato

    vaga, cdt, ent = _candidatura(banco, empresa, "Em_Entrevistas")
    with app.test_request_context():
        g.usuario = {"tenant_id": empresa["tenant"], "id": empresa["usuario"]}
        adicionar_etapa(vaga, "Etapa nova")
        progresso = get_progresso_candidato(cdt)
        assert len(progresso) == 2
        for p in progresso:
            avancar_etapa(p["id"], "aprovado", "ok", empresa["usuario"])
    assert _status(banco, cdt)["status"] == "Aprovado_Entrevistas"


def test_reprovado_nao_volta_ao_agendar(app, banco, empresa):
    from flask import g
    from apps.entrevistas.models.entrevista import iniciar_entrevistas_candidato

    vaga, cdt, _ = _candidatura(banco, empresa, "Reprovado")
    with app.test_request_context():
        g.usuario = {"tenant_id": empresa["tenant"], "id": empresa["usuario"]}
        assert iniciar_entrevistas_candidato(cdt, vaga, "2030-01-01T10:00") == []
    assert _status(banco, cdt)["status"] == "Reprovado"


def test_reprocessar_ia_nao_mexe_em_quem_esta_em_entrevistas(app, banco, empresa):
    from flask import g
    from apps.candidaturas.models.candidatura import reset_candidatura_ai_eval

    _, cdt, _ = _candidatura(banco, empresa, "Em_Entrevistas")
    banco.table("candidaturas").update({"nota": 88}).eq("id", cdt).execute()
    with app.test_request_context():
        g.usuario = {"tenant_id": empresa["tenant"], "id": empresa["usuario"]}
        reset_candidatura_ai_eval(cdt)
    assert _status(banco, cdt) == {"status": "Em_Entrevistas", "nota": 88}


def test_nao_seleciona_contratado_nem_reprovado(app, banco, empresa):
    _, cdt, _ = _candidatura(banco, empresa, "Contratado")
    _entrar(app, empresa).post(f"/admin/candidato/{cdt}/selecionar")
    assert _status(banco, cdt)["status"] == "Contratado"


def test_vaga_rascunho_pode_ser_publicada(app, banco, empresa):
    vaga = banco.table("vagas").insert(
        {"tenant_id": empresa["tenant"], "titulo": "R", "status_vaga": "rascunho"}).execute().data[0]["id"]
    app.config["WTF_CSRF_ENABLED"] = False
    try:
        _entrar(app, empresa).post(f"/solicitacao/{vaga}/publicar")
    finally:
        app.config["WTF_CSRF_ENABLED"] = True
    assert banco.table("vagas").select("status_vaga").eq("id", vaga).execute().data[0]["status_vaga"] == "publicada"


@pytest.fixture
def migration_018(banco):
    try:
        banco.table("vaga_beneficios").select("vaga_id").limit(1).execute()
    except Exception as e:
        pytest.skip(f"aplique supabase/migrations/018_beneficios_e_contratacao.sql ({str(e)[:60]})")


def test_beneficios_da_vaga_por_id(app, banco, empresa, migration_018):
    from flask import g
    from apps.vagas.models.beneficio import copiar_beneficios_da_ficha, get_beneficios_da_vaga, set_beneficios_da_vaga
    from apps.vagas.forms import beneficios_do_form

    t = empresa["tenant"]
    outro = banco.table("tenants").insert({"nome": "O", "slug": "o-" + secrets.token_hex(3)}).execute().data[0]["id"]
    try:
        vr = banco.table("beneficios").insert({"tenant_id": t, "nome": "VR"}).execute().data[0]["id"]
        vt = banco.table("beneficios").insert({"tenant_id": t, "nome": "VT"}).execute().data[0]["id"]
        alheio = banco.table("beneficios").insert({"tenant_id": outro, "nome": "X"}).execute().data[0]["id"]
        vaga = banco.table("vagas").insert({"tenant_id": t, "titulo": "V"}).execute().data[0]["id"]
        ficha = banco.table("fichas_tecnicas").insert({"tenant_id": t, "titulo": "F"}).execute().data[0]["id"]
        banco.table("ficha_beneficios").insert({"ficha_id": ficha, "beneficio_id": vr}).execute()
        with app.test_request_context():
            g.usuario = {"tenant_id": t, "id": empresa["usuario"]}
            set_beneficios_da_vaga(vaga, [vr, alheio, "lixo"])  # benefício de outra empresa e id inválido ficam de fora
            assert [b["id"] for b in get_beneficios_da_vaga(vaga)] == [vr]
            copiar_beneficios_da_ficha(vaga, ficha)
            set_beneficios_da_vaga(vaga, [vr, vt])
            banco.table("beneficios").update({"nome": "Vale Refeição"}).eq("id", vr).execute()  # renomear vale para a vaga
            assert [b["nome"] for b in get_beneficios_da_vaga(vaga)] == ["Vale Refeição", "VT"]
            assert beneficios_do_form({"id": vaga})["beneficios_marcados"] == {vr, vt}
            banco.table("beneficios").delete().eq("id", vt).execute()  # apagar do catálogo tira da vaga
            assert [b["id"] for b in get_beneficios_da_vaga(vaga)] == [vr]
    finally:
        banco.table("tenants").delete().eq("id", outro).execute()


def test_uma_contratacao_por_vaga(banco, empresa, migration_018):
    vaga, cdt, _ = _candidatura(banco, empresa, "Contratado")
    cand2 = banco.table("candidatos").insert({"tenant_id": empresa["tenant"], "nome": "J", "cpf": "111.444.777-35"}).execute().data[0]["id"]
    with pytest.raises(Exception):
        banco.table("candidaturas").insert({"tenant_id": empresa["tenant"], "vaga_id": vaga, "candidato_id": cand2, "status": "Contratado"}).execute()


def _modelo(empresa_tenant, banco, nome="M"):
    return banco.table("admissao_modelos").insert(
        {"tenant_id": empresa_tenant, "nome": nome, "campos": [{"id": "a", "rotulo": "RG", "tipo": "anexo"}]}
    ).execute().data[0]["id"]


@pytest.fixture
def migration_016(banco):
    try:
        banco.table("admissao_modelos").select("id").limit(1).execute()
    except Exception as e:
        pytest.skip(f"aplique supabase/migrations/016_admissao_digital.sql ({str(e)[:60]})")


def test_admissao_snapshot_token_e_isolamento(app, banco, empresa, migration_016):
    from flask import g
    from apps.admissao.models.admissao import iniciar_admissao, link_valido, obter_por_token, reenviar_admissao
    from apps.admissao.models.admissao_modelo import arquivar_modelo, atualizar_modelo, get_modelo

    t = empresa["tenant"]
    modelo = _modelo(t, banco)
    vaga, cdt, _ = _candidatura(banco, empresa, "Contratado")
    banco.table("vagas").update({"admissao_modelo_id": modelo}).eq("id", vaga).execute()
    outro = banco.table("tenants").insert({"nome": "Outro", "slug": "o-" + secrets.token_hex(3)}).execute().data[0]["id"]
    try:
        with app.test_request_context():
            g.usuario = {"tenant_id": t, "id": empresa["usuario"]}
            adm, token = iniciar_admissao(cdt, empresa["usuario"])
            assert link_valido(obter_por_token(token)) and obter_por_token(token + "x") is None
            with pytest.raises(ValueError):  # uma admissão por candidatura
                iniciar_admissao(cdt, empresa["usuario"])
            atualizar_modelo(modelo, "M2", [{"rotulo": "CTPS", "tipo": "anexo"}])
            snap = banco.table("admissoes").select("campos").eq("id", adm["id"]).execute().data[0]["campos"]
            assert snap[0]["rotulo"] == "RG"  # a cópia não muda com o modelo
            novo = reenviar_admissao(adm["id"])
            assert obter_por_token(token) is None and obter_por_token(novo)
            with pytest.raises(ValueError):  # em uso
                arquivar_modelo(modelo)
            g.usuario = {"tenant_id": outro, "id": empresa["usuario"]}  # empresa B não enxerga nada da A
            assert get_modelo(modelo) is None
            from apps.admissao.models.admissao import get_admissao
            assert get_admissao(adm["id"]) is None
    finally:
        banco.table("tenants").delete().eq("id", outro).execute()


def test_admissao_exige_contratado(app, banco, empresa, migration_016):
    from flask import g
    from apps.admissao.models.admissao import iniciar_admissao

    _, cdt, _ = _candidatura(banco, empresa, "Em_Entrevistas")
    with app.test_request_context():
        g.usuario = {"tenant_id": empresa["tenant"], "id": empresa["usuario"]}
        with pytest.raises(ValueError):
            iniciar_admissao(cdt, empresa["usuario"])


def test_construtor_de_formularios_de_admissao(app, banco, empresa, migration_016):
    import json

    t = empresa["tenant"]
    app.config["WTF_CSRF_ENABLED"] = False
    try:
        rh = _entrar(app, empresa)
        assert rh.get("/admin/admissao/modelos").status_code == 200
        assert _entrar(app, empresa, papel="gestor").get("/admin/admissao/modelos").status_code == 302

        rh.post("/admin/admissao/modelos/padrao")
        padrao = banco.table("admissao_modelos").select("*").eq("tenant_id", t).execute().data
        assert len(padrao) == 1 and len(padrao[0]["campos"]) == 5

        campos = [{"rotulo": "Telefone secundário", "tipo": "telefone"}, {"rotulo": "UF", "tipo": "selecao", "opcoes": ["SP", "RJ"]}]
        rh.post("/admin/admissao/modelos/novo", data={"nome": "CLT", "campos": json.dumps(campos)})
        novo = banco.table("admissao_modelos").select("*").eq("tenant_id", t).eq("nome", "CLT").execute().data[0]
        assert [c["tipo"] for c in novo["campos"]] == ["telefone", "selecao"]

        # inválido: nada é salvo e a tela volta com o aviso
        r = rh.post("/admin/admissao/modelos/novo", data={"nome": "Ruim", "campos": "[]"})
        assert r.status_code == 200 and b"pelo menos um campo" in r.data
        assert rh.get(f"/admin/admissao/modelos/{novo['id']}/editar").status_code == 200

        rh.post(f"/admin/admissao/modelos/{novo['id']}/editar", data={"nome": "CLT 2", "campos": json.dumps(campos[:1])})
        assert banco.table("admissao_modelos").select("nome,campos").eq("id", novo["id"]).execute().data[0]["nome"] == "CLT 2"

        rh.post(f"/admin/admissao/modelos/{novo['id']}/arquivar")
        assert banco.table("admissao_modelos").select("ativo").eq("id", novo["id"]).execute().data[0]["ativo"] is False
    finally:
        app.config["WTF_CSRF_ENABLED"] = True


def test_ficha_e_vaga_exigem_formulario_de_admissao(app, banco, empresa, migration_016):
    t = empresa["tenant"]
    modelo = _modelo(t, banco)
    outro_t = banco.table("tenants").insert({"nome": "B", "slug": "b-" + secrets.token_hex(3)}).execute().data[0]["id"]
    app.config["WTF_CSRF_ENABLED"] = False
    try:
        modelo_alheio = _modelo(outro_t, banco)
        rh = _entrar(app, empresa)
        base = {"titulo": "Dev", "local_trabalho": "Remoto", "contrato_trabalho": "CLT"}

        for ruim in ("", modelo_alheio):  # vazio e formulário de outra empresa
            rh.post("/admin/fichas/nova", data={**base, "admissao_modelo_id": ruim})
        assert not banco.table("fichas_tecnicas").select("id").eq("tenant_id", t).execute().data

        rh.post("/admin/fichas/nova", data={**base, "admissao_modelo_id": modelo})
        ficha = banco.table("fichas_tecnicas").select("*").eq("tenant_id", t).execute().data[0]
        assert ficha["admissao_modelo_id"] == modelo

        # editar sem escolher formulário não salva
        rh.post(f"/admin/fichas/{ficha['id']}/editar", data={**base, "titulo": "Novo título", "admissao_modelo_id": ""})
        assert banco.table("fichas_tecnicas").select("titulo").eq("id", ficha["id"]).execute().data[0]["titulo"] == "Dev"

        # vaga direta
        vaga_form = {**base, "titulo": "Direta", "descricao": "d", "requisitos": "r", "habilidades": "h"}
        rh.post("/admin/vaga/nova", data=vaga_form)
        assert not banco.table("vagas").select("id").eq("tenant_id", t).eq("titulo", "Direta").execute().data
        rh.post("/admin/vaga/nova", data={**vaga_form, "admissao_modelo_id": modelo})
        v = banco.table("vagas").select("admissao_modelo_id").eq("tenant_id", t).eq("titulo", "Direta").execute().data
        assert v and v[0]["admissao_modelo_id"] == modelo
        assert b"Dev" in rh.get("/admin/fichas").data
    finally:
        app.config["WTF_CSRF_ENABLED"] = True
        banco.table("tenants").delete().eq("id", outro_t).execute()


def test_triagem_nao_altera_a_ficha_modelo(app, banco, empresa, migration_016):
    t = empresa["tenant"]
    modelo = _modelo(t, banco)
    ficha = banco.table("fichas_tecnicas").insert(
        {"tenant_id": t, "titulo": "F", "requisitos": "ORIGINAL", "admissao_modelo_id": modelo}).execute().data[0]["id"]
    vaga = banco.table("vagas").insert(
        {"tenant_id": t, "titulo": "V", "status_vaga": "em_triagem", "ficha_tecnica_id": ficha,
         "admissao_modelo_id": modelo}).execute().data[0]["id"]
    app.config["WTF_CSRF_ENABLED"] = False
    try:
        _entrar(app, empresa).post(f"/solicitacao/{vaga}/triar", data={"parecer_rh": "validada", "requisitos": "MUDADO"})
    finally:
        app.config["WTF_CSRF_ENABLED"] = True
    assert banco.table("fichas_tecnicas").select("requisitos").eq("id", ficha).execute().data[0]["requisitos"] == "ORIGINAL"
    assert banco.table("vagas").select("requisitos").eq("id", vaga).execute().data[0]["requisitos"] == "MUDADO"


def test_solicitacao_herda_formulario_da_ficha(app, banco, empresa, migration_016):
    t = empresa["tenant"]
    modelo = _modelo(t, banco)
    ficha = banco.table("fichas_tecnicas").insert(
        {"tenant_id": t, "titulo": "Analista", "admissao_modelo_id": modelo}).execute().data[0]["id"]
    app.config["WTF_CSRF_ENABLED"] = False
    try:
        _entrar(app, empresa, papel="admin").post("/solicitacao/nova", data={
            "tipo_solicitacao": "aumento_quadro", "ficha_id": ficha, "justificativa": "j", "previsao_inicio": "2030-01-01"})
    finally:
        app.config["WTF_CSRF_ENABLED"] = True
    v = banco.table("vagas").select("admissao_modelo_id,ficha_tecnica_id").eq("tenant_id", t).execute().data
    assert v and v[0] == {"admissao_modelo_id": modelo, "ficha_tecnica_id": ficha}


def test_erro_ao_criar_ficha_continua_em_modo_criacao(app, banco, empresa, migration_016):
    app.config["WTF_CSRF_ENABLED"] = False
    try:
        r = _entrar(app, empresa).post("/admin/fichas/nova", data={
            "titulo": "Dev", "contrato_trabalho": "PJ", "admissao_modelo_id": ""})
    finally:
        app.config["WTF_CSRF_ENABLED"] = True
    html = r.get_data(as_text=True)
    assert "Nova Ficha Técnica" in html and "Editar Ficha" not in html and 'value="Dev"' in html


@pytest.fixture
def admissao_aberta(app, banco, empresa, migration_016):
    """Admissão pronta (formulário com 4 campos) e o token do link; limpa os arquivos do storage no fim."""
    from flask import g
    from apps.admissao.models.admissao import iniciar_admissao
    from apps.core.limiter import limiter
    from apps.admissao.services.upload_documento import apagar_documentos

    t = empresa["tenant"]
    campos = [
        {"id": "nome2", "rotulo": "Nome da mãe", "tipo": "texto", "obrigatorio": True},
        {"id": "tel", "rotulo": "Telefone secundário", "tipo": "telefone"},
        {"id": "uf", "rotulo": "UF", "tipo": "selecao", "opcoes": ["SP", "RJ"]},
        {"id": "rg", "rotulo": "RG", "tipo": "anexo", "obrigatorio": True},
    ]
    modelo = banco.table("admissao_modelos").insert({"tenant_id": t, "nome": "M", "campos": campos}).execute().data[0]["id"]
    vaga, cdt, _ = _candidatura(banco, empresa, "Contratado")
    banco.table("vagas").update({"admissao_modelo_id": modelo}).eq("id", vaga).execute()
    with app.test_request_context():
        g.usuario = {"tenant_id": t, "id": empresa["usuario"]}
        adm, token = iniciar_admissao(cdt, empresa["usuario"])
    app.config["WTF_CSRF_ENABLED"] = False
    limiter.enabled = False
    yield {"id": adm["id"], "token": token, "tenant": t}
    limiter.enabled = True
    app.config["WTF_CSRF_ENABLED"] = True
    paths = [d["storage_path"] for d in banco.table("admissao_documentos").select("storage_path").eq("admissao_id", adm["id"]).execute().data]
    apagar_documentos(paths)


def _adm(banco, aid):
    return banco.table("admissoes").select("*").eq("id", aid).execute().data[0]


def test_link_publico_fluxo_completo(app, banco, empresa, admissao_aberta):
    a = admissao_aberta
    cli = app.test_client()

    assert app.test_client().get("/admissao/token-errado").status_code == 410
    r = cli.get(f"/admissao/{a['token']}")
    assert r.status_code == 302 and r.headers["Location"].endswith("/admissao/verificar")
    assert r.headers["Cache-Control"] == "no-store" and "noindex" in r.headers["X-Robots-Tag"]

    # sem confirmar o CPF o formulário não abre
    assert cli.get("/admissao/formulario").headers["Location"].endswith("/admissao/verificar")
    assert b"CPF n\xc3\xa3o confere" in cli.post("/admissao/verificar", data={"cpf": "111.111.111-11"}).data
    assert _adm(banco, a["id"])["tentativas"] == 1
    r = cli.post("/admissao/verificar", data={"cpf": "529.982.247-25"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/admissao/formulario")
    pagina = cli.get("/admissao/formulario").get_data(as_text=True)
    assert "Nome da mãe" in pagina and "Aviso de privacidade" in pagina

    base = {"acao": "enviar", "c_nome2": "", "c_tel": "(11) 91234-5678", "c_uf": "SP"}
    # sem marcar ciência: nada é gravado
    r = cli.post("/admissao/formulario", data={**base, "c_nome2": "Ana"})
    assert "marque que está ciente" in r.get_data(as_text=True) and _adm(banco, a["id"])["status"] == "enviada"
    # faltam obrigatórios
    html = cli.post("/admissao/formulario", data={**base, "ciente": "1"}).get_data(as_text=True)
    assert "Preencha este campo." in html and "Envie este documento." in html
    # formato inválido e arquivo falso
    assert "Telefone inválido." in cli.post("/admissao/formulario", data={**base, "acao": "salvar", "ciente": "1", "c_tel": "12"}).get_data(as_text=True)
    falso = cli.post("/admissao/formulario", data={**base, "ciente": "1", "c_nome2": "Ana", "a_rg": (io.BytesIO(b"MZ exe"), "rg.pdf")},
                     content_type="multipart/form-data").get_data(as_text=True)
    assert "Arquivo inválido" in falso and _adm(banco, a["id"])["status"] == "enviada"

    # rascunho com arquivo
    r = cli.post("/admissao/formulario", data={**base, "acao": "salvar", "ciente": "1", "c_nome2": "Ana",
                 "a_rg": (io.BytesIO(b"%PDF-1.4 rg"), "rg.pdf")}, content_type="multipart/form-data")
    assert r.status_code == 302
    adm = _adm(banco, a["id"])
    assert adm["status"] == "em_preenchimento" and adm["respostas"]["nome2"] == "Ana" and adm["ciente_em"]
    docs = banco.table("admissao_documentos").select("*").eq("admissao_id", a["id"]).execute().data
    assert len(docs) == 1 and docs[0]["storage_path"].startswith(a["tenant"] + "/") and docs[0]["mime"] == "application/pdf"

    # envio final (o RG já está lá) e aviso ao RH desta empresa
    assert cli.post("/admissao/formulario", data={**base, "c_nome2": "Ana"}).status_code == 302
    assert _adm(banco, a["id"])["status"] == "enviada_ao_rh"
    assert banco.table("notificacoes").select("id").eq("tenant_id", a["tenant"]).eq("tipo", "admissao_enviada").execute().data
    assert "Recebemos seus documentos" in cli.get("/admissao/formulario").get_data(as_text=True)


def test_link_bloqueia_apos_erros_de_cpf_e_expira(app, banco, admissao_aberta):
    a = admissao_aberta
    cli = app.test_client()
    cli.get(f"/admissao/{a['token']}")
    for _ in range(5):
        cli.post("/admissao/verificar", data={"cpf": "111.111.111-11"})
    r = cli.post("/admissao/verificar", data={"cpf": "529.982.247-25"})  # CPF certo, mas já bloqueado
    assert r.status_code == 403 and _adm(banco, a["id"])["tentativas"] == 5

    banco.table("admissoes").update({"tentativas": 0, "expira_em": "2020-01-01T00:00:00+00:00"}).eq("id", a["id"]).execute()
    assert app.test_client().get(f"/admissao/{a['token']}").status_code == 410


def test_reenviar_link_derruba_quem_ja_tinha_aberto(app, banco, empresa, admissao_aberta):
    from flask import g
    from apps.admissao.models.admissao import reenviar_admissao

    a = admissao_aberta
    cli = app.test_client()
    cli.get(f"/admissao/{a['token']}")
    cli.post("/admissao/verificar", data={"cpf": "529.982.247-25"})
    assert cli.get("/admissao/formulario").status_code == 200
    with app.test_request_context():
        g.usuario = {"tenant_id": a["tenant"], "id": empresa["usuario"]}
        novo = reenviar_admissao(a["id"])
    assert cli.get("/admissao/formulario").status_code == 410  # a sessão do link antigo não vale mais
    assert app.test_client().get(f"/admissao/{a['token']}").status_code == 410
    assert app.test_client().get(f"/admissao/{novo}").status_code == 302


def test_upload_grande_demais_tem_resposta_amigavel(app, admissao_aberta):
    cli = app.test_client()
    cli.get(f"/admissao/{admissao_aberta['token']}")
    cli.post("/admissao/verificar", data={"cpf": "529.982.247-25"})
    r = cli.post("/admissao/formulario", data=b"x" * (17 * 1024 * 1024), content_type="multipart/form-data; boundary=x")
    assert r.status_code == 413 and "muito grandes" in r.get_data(as_text=True)


@pytest.fixture
def migration_017(banco, migration_016):
    try:
        banco.table("admissoes").select("observacao_rh").limit(1).execute()
    except Exception as e:
        pytest.skip(f"aplique supabase/migrations/017_admissao_observacao.sql ({str(e)[:60]})")


def _candidato_envia(app, a, rg=b"%PDF-1.4 rg"):
    """O candidato abre o link, confirma o CPF e envia tudo. Devolve o cliente (sessão do candidato)."""
    cli = app.test_client()
    cli.get(f"/admissao/{a['token']}")
    cli.post("/admissao/verificar", data={"cpf": "529.982.247-25"})
    dados = {"acao": "enviar", "ciente": "1", "c_nome2": "Ana", "a_rg": (io.BytesIO(rg), "rg.pdf")}
    assert cli.post("/admissao/formulario", data=dados, content_type="multipart/form-data").status_code == 302
    return cli


def test_rh_revisa_e_conclui_admissao(app, banco, empresa, admissao_aberta, migration_017):
    a = admissao_aberta
    cand = _candidato_envia(app, a)
    rh = _entrar(app, empresa)
    base = f"/admin/admissao/{a['id']}"

    assert b"Maria" in rh.get("/admin/admissao/").data
    pagina = rh.get(base).get_data(as_text=True)
    assert "Nome da mãe" in pagina and "Ana" in pagina
    acoes = [x["acao"] for x in banco.table("admissao_acessos").select("acao").eq("admissao_id", a["id"]).execute().data]
    assert "ver" in acoes

    doc = banco.table("admissao_documentos").select("*").eq("admissao_id", a["id"]).execute().data[0]
    r = rh.get(f"{base}/documento/{doc['id']}")
    assert r.status_code == 302 and "/storage/v1/object/sign/admissoes/" in r.headers["Location"]
    assert "baixar" in [x["acao"] for x in banco.table("admissao_acessos").select("acao").eq("admissao_id", a["id"]).execute().data]

    # concluir sem aprovar o documento não vale; rejeitar exige motivo
    rh.post(f"{base}/concluir")
    assert _adm(banco, a["id"])["status"] == "enviada_ao_rh"
    rh.post(f"{base}/documento/{doc['id']}/revisar", data={"acao": "rejeitar", "motivo": ""})
    assert banco.table("admissao_documentos").select("status").eq("id", doc["id"]).execute().data[0]["status"] == "pendente"
    rh.post(f"{base}/documento/{doc['id']}/revisar", data={"acao": "rejeitar", "motivo": "Ilegível"})
    rh.post(f"{base}/ajustes", data={"observacao": "Mande o RG de frente e verso"})
    adm = _adm(banco, a["id"])
    assert adm["status"] == "revisao_solicitada" and adm["observacao_rh"].startswith("Mande o RG")

    # o candidato vê o recado e reenvia; o documento novo substitui o rejeitado
    assert "Mande o RG de frente e verso" in cand.get("/admissao/formulario").get_data(as_text=True)
    novo = {"acao": "enviar", "c_nome2": "Ana", "a_rg": (io.BytesIO(b"%PDF-1.4 novo"), "rg2.pdf")}
    assert cand.post("/admissao/formulario", data=novo, content_type="multipart/form-data").status_code == 302
    docs = banco.table("admissao_documentos").select("id,status").eq("admissao_id", a["id"]).execute().data
    assert len(docs) == 1 and docs[0]["status"] == "pendente" and docs[0]["id"] != doc["id"]

    rh.post(f"{base}/documento/{docs[0]['id']}/revisar", data={"acao": "aprovar"})
    rh.post(f"{base}/concluir")
    adm = _adm(banco, a["id"])
    assert adm["status"] == "concluida" and adm["purgar_em"] is None
    assert cand.get("/admissao/formulario").status_code == 410  # link encerrado


def test_rh_inicia_reenvia_e_cancela_pela_tela(app, banco, empresa, migration_017):
    t = empresa["tenant"]
    modelo = _modelo(t, banco)
    vaga, cdt, _ = _candidatura(banco, empresa, "Contratado")
    banco.table("vagas").update({"admissao_modelo_id": modelo}).eq("id", vaga).execute()
    app.config["WTF_CSRF_ENABLED"] = False
    try:
        rh = _entrar(app, empresa)
        r = rh.post(f"/admin/admissao/iniciar/{cdt}", data={"dias": "3"})
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and "/admissao/" in html and "aparece só agora" in html
        adm = banco.table("admissoes").select("*").eq("candidatura_id", cdt).execute().data[0]
        assert adm["token_hash"] not in html  # só o hash fica guardado, nunca o link

        antigo = adm["token_hash"]
        assert rh.post(f"/admin/admissao/{adm['id']}/reenviar", data={"dias": "7"}).status_code == 200
        assert _adm(banco, adm["id"])["token_hash"] != antigo

        rh.post(f"/admin/admissao/{adm['id']}/cancelar")
        cancelada = _adm(banco, adm["id"])
        assert cancelada["status"] == "cancelada" and cancelada["purgar_em"]
        assert rh.post(f"/admin/admissao/iniciar/{cdt}").status_code == 302  # já existe: volta à candidatura
    finally:
        app.config["WTF_CSRF_ENABLED"] = True


def test_rh_de_outra_empresa_nao_ve_admissao(app, banco, empresa, admissao_aberta, migration_017):
    a = admissao_aberta
    cand = _candidato_envia(app, a)
    doc = banco.table("admissao_documentos").select("id").eq("admissao_id", a["id"]).execute().data[0]["id"]
    outro_t = banco.table("tenants").insert({"nome": "B", "slug": "b-" + secrets.token_hex(3)}).execute().data[0]["id"]
    try:
        u = banco.table("usuarios").insert({"tenant_id": outro_t, "nome": "RH B", "email": "b@x.com", "papel": "rh"}).execute().data[0]["id"]
        rh_b = _entrar(app, {"tenant": outro_t, "usuario": u})
        assert rh_b.get(f"/admin/admissao/{a['id']}").status_code == 404
        assert rh_b.get(f"/admin/admissao/{a['id']}/documento/{doc}").status_code == 404
        assert b"Maria" not in rh_b.get("/admin/admissao/").data
        assert rh_b.post(f"/admin/admissao/{a['id']}/concluir").status_code == 404
    finally:
        banco.table("tenants").delete().eq("id", outro_t).execute()
    assert cand  # o candidato continua com o próprio acesso


def test_pedir_ajustes_prorroga_o_link(app, banco, empresa, admissao_aberta, migration_017):
    from datetime import datetime, timedelta, timezone

    a = admissao_aberta
    _candidato_envia(app, a)
    # o RH só olha quando o link está para vencer
    banco.table("admissoes").update({"expira_em": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()}).eq("id", a["id"]).execute()
    _entrar(app, empresa).post(f"/admin/admissao/{a['id']}/ajustes", data={"observacao": "Corrigir o RG"})
    adm = _adm(banco, a["id"])
    assert adm["status"] == "revisao_solicitada"
    assert datetime.fromisoformat(adm["expira_em"]) > datetime.now(timezone.utc) + timedelta(days=6)
    assert datetime.fromisoformat(adm["purgar_em"]) > datetime.fromisoformat(adm["expira_em"])


def test_exportar_excluir_e_purgar(app, banco, empresa, admissao_aberta, migration_017):
    from datetime import datetime, timedelta, timezone
    from apps.admissao.models.admissao import purgar_vencidas
    from apps.admissao.services.upload_documento import BUCKET

    a = admissao_aberta
    _candidato_envia(app, a)
    rh = _entrar(app, empresa)
    r = rh.get(f"/admin/admissao/{a['id']}/exportar")
    assert r.status_code == 200 and r.get_json()["documentos"] and r.get_json()["candidato"]["cpf"]
    caminho = banco.table("admissao_documentos").select("storage_path").eq("admissao_id", a["id"]).execute().data[0]["storage_path"]
    # a purga só pega o que venceu
    purgar_vencidas()
    assert _adm(banco, a["id"])
    banco.table("admissoes").update({"purgar_em": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()}).eq("id", a["id"]).execute()
    assert purgar_vencidas() >= 1
    assert not banco.table("admissoes").select("id").eq("id", a["id"]).execute().data
    assert not banco.table("admissao_documentos").select("id").eq("storage_path", caminho).execute().data
    with pytest.raises(Exception):
        banco.storage.from_(BUCKET).download(caminho)
    acoes = {x["acao"] for x in banco.table("admissao_acessos").select("acao").eq("tenant_id", empresa["tenant"]).execute().data}
    assert {"exportar", "purgar"} <= acoes


def test_envio_do_candidato_adia_a_purga(app, banco, empresa, admissao_aberta, migration_017):
    from datetime import datetime, timedelta, timezone

    a = admissao_aberta
    banco.table("admissoes").update({"purgar_em": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()}).eq("id", a["id"]).execute()
    _candidato_envia(app, a)
    assert datetime.fromisoformat(_adm(banco, a["id"])["purgar_em"]) > datetime.now(timezone.utc) + timedelta(days=29)


def test_solicitacao_com_data_em_branco(app, empresa):
    from flask import g
    from apps.vagas.models.vaga import criar_solicitacao

    with app.test_request_context():
        g.usuario = {"tenant_id": empresa["tenant"], "id": empresa["usuario"]}
        assert criar_solicitacao({"titulo": "S", "tipo_solicitacao": "aumento_quadro", "previsao_inicio": ""})


@pytest.fixture
def migration_019(banco, migration_018):
    try:
        banco.table("vaga_beneficios").select("tenant_id").limit(1).execute()
    except Exception as e:
        pytest.skip(f"aplique supabase/migrations/019_integridade_por_empresa.sql ({str(e)[:60]})")


def test_banco_recusa_vinculo_entre_empresas(banco, empresa, migration_019):
    t = empresa["tenant"]
    outro = banco.table("tenants").insert({"nome": "O", "slug": "o-" + secrets.token_hex(3)}).execute().data[0]["id"]
    try:
        ficha_alheia = banco.table("fichas_tecnicas").insert({"tenant_id": outro, "titulo": "F"}).execute().data[0]["id"]
        vaga_alheia = banco.table("vagas").insert({"tenant_id": outro, "titulo": "V"}).execute().data[0]["id"]
        ben_alheio = banco.table("beneficios").insert({"tenant_id": outro, "nome": "X"}).execute().data[0]["id"]
        vaga = banco.table("vagas").insert({"tenant_id": t, "titulo": "V"}).execute().data[0]["id"]
        ben = banco.table("beneficios").insert({"tenant_id": t, "nome": "VR"}).execute().data[0]["id"]
        cand = banco.table("candidatos").insert({"tenant_id": t, "nome": "M"}).execute().data[0]["id"]

        with pytest.raises(Exception):  # vaga com ficha de outra empresa
            banco.table("vagas").update({"ficha_tecnica_id": ficha_alheia}).eq("id", vaga).execute()
        with pytest.raises(Exception):  # candidatura de uma empresa em vaga de outra
            banco.table("candidaturas").insert({"tenant_id": t, "vaga_id": vaga_alheia, "candidato_id": cand}).execute()
        with pytest.raises(Exception):  # benefício de outra empresa na vaga (o tenant_id é copiado da vaga)
            banco.table("vaga_beneficios").insert({"vaga_id": vaga, "beneficio_id": ben_alheio}).execute()

        # o caminho certo continua funcionando e o tenant_id vem sozinho
        ok = banco.table("vaga_beneficios").insert({"vaga_id": vaga, "beneficio_id": ben}).execute().data[0]
        assert ok["tenant_id"] == t
    finally:
        banco.table("tenants").delete().eq("id", outro).execute()


@pytest.fixture
def migration_020(banco):
    # sem a migração, o banco aceitaria qualquer texto; sonda inserindo um status inválido e desfazendo
    t = banco.table("tenants").insert({"nome": "P", "slug": "p-" + secrets.token_hex(3)}).execute().data[0]["id"]
    try:
        v = banco.table("vagas").insert({"tenant_id": t, "titulo": "V"}).execute().data[0]["id"]
        try:
            banco.table("candidaturas").insert({"tenant_id": t, "vaga_id": v, "status": "Inexistente"}).execute()
            pytest.skip("aplique supabase/migrations/020_status_candidatura.sql")
        except Exception as e:
            if isinstance(e, pytest.skip.Exception):
                raise
    finally:
        banco.table("tenants").delete().eq("id", t).execute()


def test_banco_recusa_status_de_candidatura_invalido(banco, empresa, migration_020):
    t = empresa["tenant"]
    vaga = banco.table("vagas").insert({"tenant_id": t, "titulo": "V"}).execute().data[0]["id"]
    with pytest.raises(Exception):
        banco.table("candidaturas").insert({"tenant_id": t, "vaga_id": vaga, "status": "Aprovadu"}).execute()
    ok = banco.table("candidaturas").insert({"tenant_id": t, "vaga_id": vaga}).execute().data[0]
    assert ok["status"] == "Pendente"


def test_contratar_leva_para_a_ficha_com_a_admissao(app, banco, empresa):
    # os dois caminhos de contratação terminam na ficha da candidatura, onde se inicia a admissão digital
    vaga, cdt, _ = _candidatura(banco, empresa, "Aprovado_Entrevistas")
    vaga2 = banco.table("vagas").insert({"tenant_id": empresa["tenant"], "titulo": "V2"}).execute().data[0]["id"]
    cand2 = banco.table("candidatos").insert({"tenant_id": empresa["tenant"], "nome": "J", "cpf": "111.444.777-35"}).execute().data[0]["id"]
    cdt2 = banco.table("candidaturas").insert({"tenant_id": empresa["tenant"], "vaga_id": vaga2, "candidato_id": cand2,
                                               "status": "Aprovado_Entrevistas"}).execute().data[0]["id"]
    app.config["WTF_CSRF_ENABLED"] = False
    try:
        r = _entrar(app, empresa).post(f"/entrevistas/vaga/{vaga}/contratar/{cdt}")
        r2 = _entrar(app, empresa).post("/entrevistas/api/mover", json={"candidatura_id": cdt2, "acao": "contratar", "feedback": "ok"})
    finally:
        app.config["WTF_CSRF_ENABLED"] = True
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/admin/candidato/{cdt}")
    assert r2.get_json()["redirect"].endswith(f"/admin/candidato/{cdt2}")
    assert _status(banco, cdt)["status"] == "Contratado" and _status(banco, cdt2)["status"] == "Contratado"


@pytest.fixture
def migration_021(banco):
    try:
        banco.table("colaboradores").select("id").limit(1).execute()
    except Exception as e:
        pytest.skip(f"aplique supabase/migrations/021_colaboradores.sql ({str(e)[:60]})")


def _usuario(banco, tenant, nome, papel):
    return banco.table("usuarios").insert({"tenant_id": tenant, "nome": nome, "email": f"{secrets.token_hex(3)}@x.com", "papel": papel}).execute().data[0]["id"]


def test_concluir_admissao_cria_colaborador(banco, empresa, migration_016, migration_021):
    from apps.admissao.models.admissao import concluir
    from apps.colaboradores.models.colaborador import criar_da_admissao

    t = empresa["tenant"]
    vaga, cdt, _ = _candidatura(banco, empresa, "Contratado")
    gestor = _usuario(banco, t, "Gestor", "gestor")
    banco.table("vagas").update({"gestor_owner_id": gestor, "titulo": "Analista"}).eq("id", vaga).execute()
    adm = banco.table("admissoes").insert({"tenant_id": t, "candidatura_id": cdt, "token_hash": secrets.token_hex(16),
                                           "expira_em": "2099-01-01T00:00:00+00:00", "status": "enviada_ao_rh"}).execute().data[0]
    concluir(adm)
    colab = banco.table("colaboradores").select("*").eq("candidatura_id", cdt).execute().data
    assert len(colab) == 1
    assert (colab[0]["nome"], colab[0]["cargo"], colab[0]["gestor_id"], colab[0]["vaga_id"]) == ("Maria", "Analista", gestor, vaga)
    assert criar_da_admissao(adm)["id"] == colab[0]["id"]  # idempotente: não duplica
    assert len(banco.table("colaboradores").select("id").eq("candidatura_id", cdt).execute().data) == 1


def test_gestor_so_ve_o_proprio_time(app, banco, empresa, migration_021):
    t = empresa["tenant"]
    g1, g2 = _usuario(banco, t, "Gestor Um", "gestor"), _usuario(banco, t, "Gestor Dois", "gestor")
    c1 = banco.table("colaboradores").insert({"tenant_id": t, "nome": "Do Um", "gestor_id": g1}).execute().data[0]["id"]
    c2 = banco.table("colaboradores").insert({"tenant_id": t, "nome": "Do Dois", "gestor_id": g2}).execute().data[0]["id"]

    def abrir(uid, papel):
        cli = app.test_client()
        with cli.session_transaction() as s:
            s["revalidado_em"] = time.time()
            s["user"] = {"id": uid, "tenant_id": t, "nome": "U", "papel": papel, "ativo": True, "tenants": {"nome": "T"}}
        return cli

    gestor = abrir(g1, "gestor")
    pagina = gestor.get("/admin/colaboradores/").get_data(as_text=True)
    assert "Do Um" in pagina and "Do Dois" not in pagina
    assert gestor.get(f"/admin/colaboradores/{c1}").status_code == 200
    assert gestor.get(f"/admin/colaboradores/{c2}").status_code == 404
    assert gestor.get("/admin/colaboradores/novo").status_code == 302  # só o RH cadastra

    rh = abrir(empresa["usuario"], "rh").get("/admin/colaboradores/").get_data(as_text=True)
    assert "Do Um" in rh and "Do Dois" in rh


def test_colaborador_desligar_reativar_e_gestor_de_outra_empresa(app, banco, empresa, migration_021):
    from flask import g
    from apps.colaboradores.models.colaborador import criar_manual, desligar, get_colaborador, reativar

    t = empresa["tenant"]
    outro = banco.table("tenants").insert({"nome": "O", "slug": "o-" + secrets.token_hex(3)}).execute().data[0]["id"]
    try:
        gestor_alheio = _usuario(banco, outro, "Alheio", "gestor")
        with app.test_request_context():
            g.usuario = {"tenant_id": t, "id": empresa["usuario"], "papel": "rh"}
            with pytest.raises(ValueError):
                criar_manual({"nome": "X", "gestor_id": gestor_alheio})
            with pytest.raises(ValueError):
                criar_manual({"nome": "  "})
            with pytest.raises(ValueError):
                criar_manual({"nome": "X", "data_inicio": "31/12/2026"})
            colab = criar_manual({"nome": "Carla", "data_inicio": "2026-01-15"})
            desligar(colab["id"])
            assert get_colaborador(colab["id"])["status"] == "desligado"
            reativar(colab["id"])
            assert get_colaborador(colab["id"])["status"] == "ativo"
        with pytest.raises(Exception):  # o banco também recusa, mesmo sem passar pelo código
            banco.table("colaboradores").insert({"tenant_id": t, "nome": "Y", "gestor_id": gestor_alheio}).execute()
    finally:
        banco.table("tenants").delete().eq("id", outro).execute()


@pytest.fixture
def migration_022(banco, migration_021):
    try:
        banco.table("colaboradores").select("convite_hash").limit(1).execute()
    except Exception as e:
        pytest.skip(f"aplique supabase/migrations/022_acesso_colaborador.sql ({str(e)[:60]})")


def test_convite_cria_acesso_do_colaborador(app, banco, empresa, migration_022, monkeypatch):
    import uuid

    import apps.usuarios.routes.convite as convite

    t = empresa["tenant"]
    monkeypatch.setattr(convite, "_criar_auth_user", lambda email, senha: str(uuid.uuid4()))  # sem tocar no Supabase Auth
    monkeypatch.setattr(convite, "_remover_auth_user", lambda _id: None)
    app.config["WTF_CSRF_ENABLED"] = False
    try:
        sem_email = banco.table("colaboradores").insert({"tenant_id": t, "nome": "Sem Email"}).execute().data[0]["id"]
        colab = banco.table("colaboradores").insert({"tenant_id": t, "nome": "Ana Souza", "email": f"{secrets.token_hex(3)}@x.com"}).execute().data[0]
        rh = _entrar(app, empresa)

        rh.post(f"/admin/colaboradores/{sem_email}/convidar")
        assert banco.table("colaboradores").select("convite_hash").eq("id", sem_email).execute().data[0]["convite_hash"] is None

        pagina = rh.post(f"/admin/colaboradores/{colab['id']}/convidar", data={"dias": 7}).get_data(as_text=True)
        link = re.search(r'value="https?://[^/]+(/convite/[^"]+)"', pagina).group(1)
        guardado = banco.table("colaboradores").select("convite_hash").eq("id", colab["id"]).execute().data[0]["convite_hash"]
        assert guardado and guardado not in link  # só o hash fica no banco

        publico = app.test_client()
        assert publico.get("/convite/token-que-nao-existe").status_code == 410
        assert publico.get(link).status_code == 200
        publico.post(link, data={"senha": "fraca", "confirmar": "fraca"})
        publico.post(link, data={"senha": "Forte@1234", "confirmar": "Outra@1234"})
        assert banco.table("colaboradores").select("usuario_id").eq("id", colab["id"]).execute().data[0]["usuario_id"] is None
        r = publico.post(link, data={"senha": "Forte@1234", "confirmar": "Forte@1234"})
        assert r.status_code == 302 and r.headers["Location"].endswith("/login")

        linha = banco.table("colaboradores").select("usuario_id,convite_hash").eq("id", colab["id"]).execute().data[0]
        assert linha["usuario_id"] and linha["convite_hash"] is None
        usuario = banco.table("usuarios").select("papel,tenant_id,ativo").eq("id", linha["usuario_id"]).execute().data[0]
        assert usuario == {"papel": "colaborador", "tenant_id": t, "ativo": True}
        assert publico.get(link).status_code == 410  # uso único

        # logado como colaborador: vai para o espaço e não entra em telas de RH
        cli = app.test_client()
        with cli.session_transaction() as s:
            s["revalidado_em"] = time.time()
            s["user"] = {"id": linha["usuario_id"], "tenant_id": t, "nome": "Ana", "papel": "colaborador", "ativo": True, "tenants": {"nome": "T"}}
        assert cli.get("/admin/").headers["Location"].endswith("/espaco/")
        assert "Ana" in cli.get("/espaco/").get_data(as_text=True)
        for rota in ("/admin/colaboradores/", "/admin/vagas", "/admin/candidaturas", "/admin/admissao/", "/admin/solicitacoes",
                     "/admin/beneficios", "/admin/fichas", "/admin/banco-de-talentos", "/admin/empresa/config", "/admin/entrevistas"):
            assert cli.get(rota).status_code in (302, 403), rota
        vaga, _, _ = _candidatura(banco, empresa, "Contratado")
        assert cli.get(f"/solicitacao/{vaga}").headers["Location"].endswith("/admin/")

        # desligar derruba o acesso; reativar devolve
        from flask import g

        from apps.colaboradores.models.colaborador import desligar, reativar
        with app.test_request_context():
            g.usuario = {"tenant_id": t, "id": empresa["usuario"], "papel": "rh"}
            desligar(colab["id"])
            assert banco.table("usuarios").select("ativo").eq("id", linha["usuario_id"]).execute().data[0]["ativo"] is False
            reativar(colab["id"])
            assert banco.table("usuarios").select("ativo").eq("id", linha["usuario_id"]).execute().data[0]["ativo"] is True
    finally:
        app.config["WTF_CSRF_ENABLED"] = True


def test_convite_vencido_ou_de_desligado_nao_vale(app, banco, empresa, migration_022):
    from flask import g

    from apps.colaboradores.models.colaborador import colaborador_do_convite, desligar, gerar_convite

    t = empresa["tenant"]
    colab = banco.table("colaboradores").insert({"tenant_id": t, "nome": "Bia", "email": "bia@x.com"}).execute().data[0]
    with app.test_request_context():
        g.usuario = {"tenant_id": t, "id": empresa["usuario"], "papel": "rh"}
        token = gerar_convite(colab["id"])
        assert colaborador_do_convite(token)["id"] == colab["id"]
        assert gerar_convite(colab["id"]) != token and colaborador_do_convite(token) is None  # novo convite invalida o anterior
        token = gerar_convite(colab["id"])
        banco.table("colaboradores").update({"convite_expira_em": "2000-01-01T00:00:00+00:00"}).eq("id", colab["id"]).execute()
        assert colaborador_do_convite(token) is None
        token = gerar_convite(colab["id"])
        desligar(colab["id"])
        assert colaborador_do_convite(token) is None


@pytest.fixture
def migration_023(banco, migration_022):
    try:
        banco.table("mural_posts").select("id").limit(1).execute()
    except Exception as e:
        pytest.skip(f"aplique supabase/migrations/023_mural.sql ({str(e)[:60]})")


def test_mural_rh_publica_colaborador_comenta_e_curte(app, banco, empresa, migration_023):
    t = empresa["tenant"]
    col = _usuario(banco, t, "Colab Um", "colaborador")
    col2 = _usuario(banco, t, "Colab Dois", "colaborador")
    app.config["WTF_CSRF_ENABLED"] = False
    try:
        def entrar(uid, papel):
            cli = app.test_client()
            with cli.session_transaction() as s:
                s["revalidado_em"] = time.time()
                s["user"] = {"id": uid, "tenant_id": t, "nome": "Fulano", "papel": papel, "ativo": True, "tenants": {"nome": "T"}}
            return cli

        rh, c1, c2 = entrar(empresa["usuario"], "rh"), entrar(col, "colaborador"), entrar(col2, "colaborador")
        # só o RH publica; evento exige data
        assert c1.post("/mural/novo", data={"titulo": "Hack"}).status_code == 302
        assert banco.table("mural_posts").select("id").eq("tenant_id", t).execute().data == []
        rh.post("/mural/novo", data={"titulo": "Festa", "tipo": "evento"})
        assert banco.table("mural_posts").select("id").eq("tenant_id", t).execute().data == []
        rh.post("/mural/novo", data={"titulo": "Festa junina", "tipo": "evento", "data_evento": "2027-06-20", "local": "Pátio", "corpo": "Traga um prato"})
        rh.post("/mural/novo", data={"titulo": "Aviso <b>geral</b>", "fixado": "1"})
        posts = banco.table("mural_posts").select("*").eq("tenant_id", t).execute().data
        evento = next(p for p in posts if p["tipo"] == "evento")
        pagina = c1.get("/espaco/").get_data(as_text=True)
        assert "Festa junina" in pagina and "Pátio" in pagina and "&lt;b&gt;geral" in pagina
        assert pagina.index("Aviso") < pagina.index("Festa junina")  # fixado primeiro
        assert c1.get(f"/mural/{evento['id']}/editar").status_code == 302  # colaborador não edita

        # curtir alterna; comentar e responder (resposta de resposta vira irmã)
        c1.post(f"/mural/{evento['id']}/curtir")
        c2.post(f"/mural/{evento['id']}/curtir")
        assert len(banco.table("mural_curtidas").select("*").eq("post_id", evento["id"]).execute().data) == 2
        c2.post(f"/mural/{evento['id']}/curtir")
        assert len(banco.table("mural_curtidas").select("*").eq("post_id", evento["id"]).execute().data) == 1
        c1.post(f"/mural/{evento['id']}/comentar", data={"corpo": "Vou!"})
        c1.post(f"/mural/{evento['id']}/comentar", data={"corpo": "   "})
        raiz = banco.table("mural_comentarios").select("*").eq("post_id", evento["id"]).execute().data
        assert len(raiz) == 1
        c2.post(f"/mural/{evento['id']}/comentar", data={"corpo": "Eu também", "parent_id": raiz[0]["id"]})
        resp = next(c for c in banco.table("mural_comentarios").select("*").eq("post_id", evento["id"]).execute().data if c["corpo"] == "Eu também")
        rh.post(f"/mural/{evento['id']}/comentar", data={"corpo": "Bem-vindos", "parent_id": resp["id"]})
        filhos = banco.table("mural_comentarios").select("parent_id,corpo").eq("post_id", evento["id"]).execute().data
        assert {c["corpo"]: c["parent_id"] for c in filhos} == {"Vou!": None, "Eu também": raiz[0]["id"], "Bem-vindos": raiz[0]["id"]}
        pagina = c2.get("/espaco/").get_data(as_text=True)
        assert "Vou!" in pagina and "Bem-vindos" in pagina

        # apagar: só o autor ou o RH; apagar o comentário leva as respostas
        assert c2.post(f"/mural/{evento['id']}/comentarios/{raiz[0]['id']}/remover").status_code == 404
        assert c1.post(f"/mural/{evento['id']}/comentarios/{raiz[0]['id']}/remover").status_code == 302
        assert banco.table("mural_comentarios").select("id").eq("post_id", evento["id"]).execute().data == []

        # RH remove do mural; some do feed e não aceita mais interação
        rh.post(f"/mural/{evento['id']}/arquivar")
        assert "Festa junina" not in c1.get("/espaco/").get_data(as_text=True)
        assert c1.post(f"/mural/{evento['id']}/curtir").status_code == 404
    finally:
        app.config["WTF_CSRF_ENABLED"] = True


def test_mural_nao_vaza_entre_empresas(app, banco, empresa, migration_023):
    t = empresa["tenant"]
    outro = banco.table("tenants").insert({"nome": "O", "slug": "o-" + secrets.token_hex(3)}).execute().data[0]["id"]
    try:
        alheio = banco.table("mural_posts").insert({"tenant_id": outro, "titulo": "Segredo alheio"}).execute().data[0]["id"]
        rh = _entrar(app, empresa)
        assert "Segredo alheio" not in rh.get("/espaco/").get_data(as_text=True)
        assert rh.get(f"/mural/{alheio}/editar").status_code == 404
        # o banco também recusa comentário apontando para post de outra empresa
        with pytest.raises(Exception):
            banco.table("mural_comentarios").insert({"tenant_id": t, "post_id": alheio, "usuario_id": empresa["usuario"], "corpo": "x"}).execute()
    finally:
        banco.table("tenants").delete().eq("id", outro).execute()


@pytest.fixture
def migration_024(banco, migration_023):
    try:
        banco.table("mural_votos").select("post_id").limit(1).execute()
    except Exception as e:
        pytest.skip(f"aplique supabase/migrations/024_mural_interacao.sql ({str(e)[:60]})")


def test_mural_enquete_leitura_e_presenca(app, banco, empresa, migration_024):
    t = empresa["tenant"]
    col, col2 = _usuario(banco, t, "Colab Um", "colaborador"), _usuario(banco, t, "Colab Dois", "colaborador")
    app.config["WTF_CSRF_ENABLED"] = False
    try:
        def entrar(uid, papel):
            cli = app.test_client()
            with cli.session_transaction() as s:
                s["revalidado_em"] = time.time()
                s["user"] = {"id": uid, "tenant_id": t, "nome": "Fulano", "papel": papel, "ativo": True, "tenants": {"nome": "T"}}
            return cli

        rh, c1, c2 = entrar(empresa["usuario"], "rh"), entrar(col, "colaborador"), entrar(col2, "colaborador")
        posts = lambda: banco.table("mural_posts").select("*").eq("tenant_id", t).execute().data  # noqa: E731

        # enquete exige 2 a 10 opções (repetidas contam uma vez)
        rh.post("/mural/novo", data={"titulo": "Sem opções", "tipo": "enquete", "opcoes": "Só uma\nSó uma"})
        assert posts() == []
        rh.post("/mural/novo", data={"titulo": "Almoço de sexta", "tipo": "enquete", "opcoes": "Pizza\nChurrasco\n\nSushi", "exige_leitura": "1"})
        enq = posts()[0]
        ops = {o["texto"]: o["id"] for o in banco.table("mural_opcoes").select("*").eq("post_id", enq["id"]).execute().data}
        assert set(ops) == {"Pizza", "Churrasco", "Sushi"}

        # voto único, troca de voto, opção de outra enquete e id inválido são recusados
        c1.post(f"/mural/{enq['id']}/votar", data={"opcao_id": ops["Pizza"]})
        c1.post(f"/mural/{enq['id']}/votar", data={"opcao_id": ops["Sushi"]})
        c2.post(f"/mural/{enq['id']}/votar", data={"opcao_id": ops["Sushi"]})
        c2.post(f"/mural/{enq['id']}/votar", data={"opcao_id": "lixo"})
        votos = banco.table("mural_votos").select("usuario_id,opcao_id").eq("post_id", enq["id"]).execute().data
        assert sorted(v["opcao_id"] for v in votos) == sorted([ops["Sushi"], ops["Sushi"]])
        pagina = c1.get("/espaco/").get_data(as_text=True)
        assert "100%" in pagina and "2 votos" in pagina
        with pytest.raises(Exception):  # o banco também recusa opção que não é desta enquete
            outra = banco.table("mural_posts").insert({"tenant_id": t, "titulo": "Outra", "tipo": "enquete"}).execute().data[0]["id"]
            banco.table("mural_votos").insert({"tenant_id": t, "post_id": outra, "usuario_id": col, "opcao_id": ops["Pizza"]}).execute()

        # enquete encerrada não recebe voto
        banco.table("mural_posts").update({"encerra_em": "2000-01-01"}).eq("id", enq["id"]).execute()
        c2.post(f"/mural/{enq['id']}/votar", data={"opcao_id": ops["Pizza"]})
        assert len(banco.table("mural_votos").select("*").eq("post_id", enq["id"]).eq("opcao_id", ops["Pizza"]).execute().data) == 0
        # editar não mexe nas opções nem troca o tipo
        rh.post(f"/mural/{enq['id']}/editar", data={"titulo": "Almoço!", "tipo": "aviso", "opcoes": "X\nY", "exige_leitura": "1"})
        assert banco.table("mural_posts").select("tipo,titulo").eq("id", enq["id"]).execute().data[0] == {"tipo": "enquete", "titulo": "Almoço!"}
        assert len(banco.table("mural_opcoes").select("id").eq("post_id", enq["id"]).execute().data) == 3

        # confirmação de leitura: o colaborador confirma, o RH vê quem falta
        assert "Li e estou ciente" in c1.get("/espaco/").get_data(as_text=True)
        c1.post(f"/mural/{enq['id']}/ler")
        c1.post(f"/mural/{enq['id']}/ler")  # repetir não duplica nem erra
        assert len(banco.table("mural_leituras").select("*").eq("post_id", enq["id"]).execute().data) == 1
        assert "Leitura confirmada" in c1.get("/espaco/").get_data(as_text=True)
        rh_pag = rh.get("/espaco/").get_data(as_text=True)
        assert "1 de 2 colaboradores" in rh_pag and "Colab Dois" in rh_pag
        assert "colaboradores confirmaram" not in c2.get("/espaco/").get_data(as_text=True)  # contagem é do RH

        # presença: só em evento, uma resposta por pessoa
        rh.post("/mural/novo", data={"titulo": "Festa", "tipo": "evento", "data_evento": "2027-06-20"})
        ev = next(p for p in posts() if p["tipo"] == "evento")
        c1.post(f"/mural/{ev['id']}/presenca", data={"resposta": "vou"})
        c1.post(f"/mural/{ev['id']}/presenca", data={"resposta": "talvez"})
        c2.post(f"/mural/{ev['id']}/presenca", data={"resposta": "invalida"})
        c2.post(f"/mural/{enq['id']}/presenca", data={"resposta": "vou"})  # enquete não tem presença
        pres = banco.table("mural_presencas").select("post_id,resposta").execute().data
        assert [(p["post_id"], p["resposta"]) for p in pres if p["post_id"] in (ev["id"], enq["id"])] == [(ev["id"], "talvez")]
        assert "Colab Um" in rh.get("/espaco/").get_data(as_text=True)
    finally:
        app.config["WTF_CSRF_ENABLED"] = True


@pytest.fixture
def migration_025(banco, migration_024):
    try:
        banco.table("mural_arquivos").select("id").limit(1).execute()
        banco.table("colaboradores").select("data_nascimento").limit(1).execute()
    except Exception as e:
        pytest.skip(f"aplique supabase/migrations/025_mural_midia_e_datas.sql ({str(e)[:60]})")


def test_mural_imagens_e_anexos(app, banco, empresa, migration_025):
    from apps.espaco.services import upload_mural

    t = empresa["tenant"]
    col = _usuario(banco, t, "Colab", "colaborador")
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 50
    pdf = b"%PDF-1.4 teste"
    app.config["WTF_CSRF_ENABLED"] = False
    caminhos = []
    try:
        def entrar(uid, papel):
            cli = app.test_client()
            with cli.session_transaction() as s:
                s["revalidado_em"] = time.time()
                s["user"] = {"id": uid, "tenant_id": t, "nome": "Fulano", "papel": papel, "ativo": True, "tenants": {"nome": "T"}}
            return cli

        rh, c1 = entrar(empresa["usuario"], "rh"), entrar(col, "colaborador")
        rh.post("/mural/novo", content_type="multipart/form-data", data={
            "titulo": "Com anexos",
            "arquivos": [(io.BytesIO(png), "foto.png"), (io.BytesIO(pdf), "regras.pdf"),
                         (io.BytesIO(b"MZ executavel"), "virus.png"), (io.BytesIO(b"texto"), "nota.txt")]})
        post = banco.table("mural_posts").select("id").eq("tenant_id", t).execute().data[0]
        arqs = banco.table("mural_arquivos").select("*").eq("post_id", post["id"]).execute().data
        caminhos = [a["caminho"] for a in arqs]
        assert sorted((a["nome"], a["mime"]) for a in arqs) == [("foto.png", "image/png"), ("regras.pdf", "application/pdf")]  # vale o conteúdo, não o nome
        assert all(a["caminho"].startswith(f"{t}/{post['id']}/") and "foto" not in a["caminho"] for a in arqs)

        pagina = c1.get("/espaco/").get_data(as_text=True)
        assert "regras.pdf" in pagina and 'alt="foto.png"' in pagina
        img = next(a for a in arqs if a["mime"] == "image/png")
        r = c1.get(f"/mural/{post['id']}/arquivos/{img['id']}")
        assert r.status_code == 302 and "/mural/" in r.headers["Location"]
        assert upload_mural.url_assinada(img["caminho"], "outra-empresa") is None  # nunca assina caminho de outra empresa

        # limite por publicação: já há 2, cabem só mais 2 das 3 enviadas
        rh.post(f"/mural/{post['id']}/editar", content_type="multipart/form-data", data={
            "titulo": "Com anexos", "arquivos": [(io.BytesIO(png + bytes([i])), f"x{i}.png") for i in range(3)]})
        assert len(banco.table("mural_arquivos").select("id").eq("post_id", post["id"]).execute().data) == 4
        caminhos = [a["caminho"] for a in banco.table("mural_arquivos").select("caminho").eq("post_id", post["id"]).execute().data]

        # só o RH remove; some do banco e do armazenamento
        assert c1.post(f"/mural/{post['id']}/arquivos/{img['id']}/remover").status_code == 302
        assert banco.table("mural_arquivos").select("id").eq("id", img["id"]).execute().data
        rh.post(f"/mural/{post['id']}/arquivos/{img['id']}/remover")
        assert not banco.table("mural_arquivos").select("id").eq("id", img["id"]).execute().data
        assert rh.get(f"/mural/{post['id']}/arquivos/{img['id']}").status_code == 404
    finally:
        app.config["WTF_CSRF_ENABLED"] = True
        upload_mural.apagar(caminhos)


def test_mural_aniversarios_e_tempo_de_casa(app, banco, empresa, migration_025):
    from datetime import date

    t = empresa["tenant"]
    hoje = date.today()
    outro_mes = date(hoje.year - 5, hoje.month % 12 + 1, 10).isoformat()
    banco.table("colaboradores").insert([
        {"tenant_id": t, "status": "ativo", "nome": "Aniversariante Do Mes", "data_nascimento": date(1990, hoje.month, 15).isoformat(), "data_inicio": outro_mes},
        {"tenant_id": t, "status": "ativo", "nome": "Tres Anos De Casa", "data_nascimento": outro_mes, "data_inicio": date(hoje.year - 3, hoje.month, 5).isoformat()},
        {"tenant_id": t, "status": "ativo", "nome": "Entrou Este Ano", "data_inicio": date(hoje.year, hoje.month, 2).isoformat()},
        {"tenant_id": t, "nome": "Desligado Ex", "data_nascimento": date(1985, hoje.month, 1).isoformat(), "status": "desligado"},
    ]).execute()
    pagina = _entrar(app, empresa).get("/espaco/").get_data(as_text=True)
    assert f"15/{hoje.month:02d} · Aniversariante Do Mes" in pagina
    assert "1990" not in pagina  # o ano de nascimento não vai para o mural
    assert f"05/{hoje.month:02d} · Tres Anos De Casa · 3 anos" in pagina
    assert "Entrou Este Ano" not in pagina and "Desligado Ex" not in pagina


@pytest.fixture
def migration_026(banco, migration_025):
    try:
        banco.table("reunioes").select("id").limit(1).execute()
    except Exception as e:
        pytest.skip(f"aplique supabase/migrations/026_reunioes_1a1.sql ({str(e)[:60]})")


def test_reunioes_1a1_permissoes_e_privacidade(app, banco, empresa, migration_026):
    t = empresa["tenant"]
    gest, outro_gest = _usuario(banco, t, "Gestora", "gestor"), _usuario(banco, t, "Outro Gestor", "gestor")
    u_col, u_col2 = _usuario(banco, t, "Colab", "colaborador"), _usuario(banco, t, "Colab Dois", "colaborador")
    c1 = banco.table("colaboradores").insert({"tenant_id": t, "nome": "Colab", "gestor_id": gest, "usuario_id": u_col, "status": "ativo"}).execute().data[0]["id"]
    c2 = banco.table("colaboradores").insert({"tenant_id": t, "nome": "Colab Dois", "gestor_id": outro_gest, "usuario_id": u_col2, "status": "ativo"}).execute().data[0]["id"]
    app.config["WTF_CSRF_ENABLED"] = False
    try:
        def entrar(uid, papel):
            cli = app.test_client()
            with cli.session_transaction() as s:
                s["revalidado_em"] = time.time()
                s["user"] = {"id": uid, "tenant_id": t, "nome": "Fulano", "papel": papel, "ativo": True, "tenants": {"nome": "T"}}
            return cli

        rh, g1, g2, k1, k2 = (entrar(empresa["usuario"], "rh"), entrar(gest, "gestor"), entrar(outro_gest, "gestor"),
                              entrar(u_col, "colaborador"), entrar(u_col2, "colaborador"))
        reunioes = lambda cid: banco.table("reunioes").select("*").eq("colaborador_id", cid).execute().data  # noqa: E731

        # agendar: só o gestor do colaborador (ou o RH); colaborador e gestor de outro time não
        assert k1.post(f"/reunioes/nova/{c1}", data={"data": "2027-03-10"}).status_code == 302
        assert g2.get(f"/reunioes/nova/{c1}").status_code == 404
        g1.post(f"/reunioes/nova/{c1}", data={"data": "10/03/2027"})
        g1.post(f"/reunioes/nova/{c1}", data={"data": "2027-03-10", "hora": "25:99"})
        assert reunioes(c1) == []
        g1.post(f"/reunioes/nova/{c1}", data={"data": "2027-03-10", "hora": "14:30", "pauta": "Carreira"})
        r = reunioes(c1)[0]
        assert (r["gestor_id"], r["hora"][:5], r["status"]) == (gest, "14:30", "agendada")
        url = f"/reunioes/{r['id']}"

        # quem participa abre; o resto recebe 404
        assert g1.get(url).status_code == 200 and k1.get(url).status_code == 200 and rh.get(url).status_code == 200
        assert g2.get(url).status_code == 404 and k2.get(url).status_code == 404

        # a pauta é dos dois; colaborador não conclui, não cancela, não reagenda; RH só lê
        k1.post(f"{url}/pauta", data={"pauta": "Carreira\nFérias"})
        assert reunioes(c1)[0]["pauta"].endswith("Férias")
        assert k1.post(f"{url}/concluir", data={"notas": "x"}).status_code == 404
        assert k1.post(f"{url}/cancelar").status_code == 404
        assert rh.post(f"{url}/pauta", data={"pauta": "RH mexeu"}).status_code == 404
        assert reunioes(c1)[0]["status"] == "agendada" and "RH mexeu" not in reunioes(c1)[0]["pauta"]

        # ações combinadas: ambos criam e marcam; só o gestor remove
        k1.post(f"{url}/acoes", data={"texto": "Enviar relatório", "responsavel": "colaborador"})
        k1.post(f"{url}/acoes", data={"texto": "", "responsavel": "colaborador"})
        g1.post(f"{url}/acoes", data={"texto": "Rever salário", "responsavel": "outro"})
        acoes = banco.table("reuniao_acoes").select("*").eq("reuniao_id", r["id"]).execute().data
        assert [a["texto"] for a in acoes] == ["Enviar relatório"]
        k1.post(f"{url}/acoes/{acoes[0]['id']}/alternar")
        assert banco.table("reuniao_acoes").select("concluida").eq("id", acoes[0]["id"]).execute().data[0]["concluida"] is True
        assert k1.post(f"{url}/acoes/{acoes[0]['id']}/remover").status_code == 404

        # concluir: notas privadas só aparecem para o gestor da reunião
        g1.post(f"{url}/concluir", data={"notas": "Combinamos metas", "notas_privadas": "Preocupação com prazo"})
        assert reunioes(c1)[0]["status"] == "realizada"
        assert "Preocupação com prazo" in g1.get(url).get_data(as_text=True)
        for cli in (k1, rh):
            pag = cli.get(url).get_data(as_text=True)
            assert "Combinamos metas" in pag and "Preocupação com prazo" not in pag
        g1.post(f"{url}/cancelar")  # já realizada: não volta atrás
        assert reunioes(c1)[0]["status"] == "realizada"

        # listas respeitam o time
        assert "Colab" in g1.get("/reunioes/").get_data(as_text=True)
        assert url not in g2.get("/reunioes/").get_data(as_text=True) and url not in k2.get("/reunioes/").get_data(as_text=True)
        assert url in k1.get("/reunioes/").get_data(as_text=True) and url in rh.get("/reunioes/").get_data(as_text=True)
        # RH agenda em nome do gestor do colaborador
        rh.post(f"/reunioes/nova/{c2}", data={"data": "2027-04-01"})
        assert reunioes(c2)[0]["gestor_id"] == outro_gest
        # o banco recusa 1:1 apontando para colaborador de outra empresa
        outra = banco.table("tenants").insert({"nome": "O", "slug": "o-" + secrets.token_hex(3)}).execute().data[0]["id"]
        try:
            with pytest.raises(Exception):
                banco.table("reunioes").insert({"tenant_id": outra, "colaborador_id": c1, "data": "2027-01-01"}).execute()
        finally:
            banco.table("tenants").delete().eq("id", outra).execute()
    finally:
        app.config["WTF_CSRF_ENABLED"] = True


@pytest.fixture
def migration_027(banco, migration_026):
    try:
        banco.table("pdis").select("id").limit(1).execute()
    except Exception as e:
        pytest.skip(f"aplique supabase/migrations/027_pdi.sql ({str(e)[:60]})")


def test_pdi_permissoes_metas_e_encerramento(app, banco, empresa, migration_027):
    t = empresa["tenant"]
    gest, outro_gest = _usuario(banco, t, "Gestora", "gestor"), _usuario(banco, t, "Outro Gestor", "gestor")
    u_col, u_col2 = _usuario(banco, t, "Colab", "colaborador"), _usuario(banco, t, "Colab Dois", "colaborador")
    c1 = banco.table("colaboradores").insert({"tenant_id": t, "nome": "Colab", "gestor_id": gest, "usuario_id": u_col, "status": "ativo"}).execute().data[0]["id"]
    banco.table("colaboradores").insert({"tenant_id": t, "nome": "Colab Dois", "gestor_id": outro_gest, "usuario_id": u_col2, "status": "ativo"}).execute()
    app.config["WTF_CSRF_ENABLED"] = False
    try:
        def entrar(uid, papel):
            cli = app.test_client()
            with cli.session_transaction() as s:
                s["revalidado_em"] = time.time()
                s["user"] = {"id": uid, "tenant_id": t, "nome": "Fulano", "papel": papel, "ativo": True, "tenants": {"nome": "T"}}
            return cli

        rh, g1, g2, k1, k2 = (entrar(empresa["usuario"], "rh"), entrar(gest, "gestor"), entrar(outro_gest, "gestor"),
                              entrar(u_col, "colaborador"), entrar(u_col2, "colaborador"))
        pdis = lambda: banco.table("pdis").select("*").eq("colaborador_id", c1).execute().data  # noqa: E731
        plano = {"titulo": "Virar pleno", "inicio": "2027-01-01", "fim": "2027-12-31"}

        # criar: só o gestor do colaborador (ou o RH); período coerente; um ativo por vez
        assert k1.post(f"/pdi/novo/{c1}", data=plano).status_code == 302
        assert g2.get(f"/pdi/novo/{c1}").status_code == 404
        g1.post(f"/pdi/novo/{c1}", data={**plano, "fim": "2026-12-31"})
        g1.post(f"/pdi/novo/{c1}", data={**plano, "titulo": " "})
        assert pdis() == []
        g1.post(f"/pdi/novo/{c1}", data=plano)
        g1.post(f"/pdi/novo/{c1}", data={**plano, "titulo": "Segundo"})
        assert [p["titulo"] for p in pdis()] == ["Virar pleno"]
        pdi = pdis()[0]
        url = f"/pdi/{pdi['id']}"
        with pytest.raises(Exception):  # o banco também barra dois ativos
            banco.table("pdis").insert({"tenant_id": t, "colaborador_id": c1, **plano, "titulo": "Outro"}).execute()

        # quem participa abre; o resto recebe 404
        assert g1.get(url).status_code == 200 and k1.get(url).status_code == 200 and rh.get(url).status_code == 200
        assert g2.get(url).status_code == 404 and k2.get(url).status_code == 404

        # metas: os dois criam e mudam a situação; só o gestor (ou RH) remove e edita o plano
        k1.post(f"{url}/metas", data={"titulo": "Curso de SQL", "prazo": "2000-01-01"})
        g1.post(f"{url}/metas", data={"titulo": "Liderar um projeto"})
        k1.post(f"{url}/metas", data={"titulo": "  "})
        metas = {m["titulo"]: m for m in banco.table("pdi_metas").select("*").eq("pdi_id", pdi["id"]).execute().data}
        assert set(metas) == {"Curso de SQL", "Liderar um projeto"}
        assert "atrasada" in k1.get(url).get_data(as_text=True)  # prazo vencido e não concluída
        sql = metas["Curso de SQL"]
        k1.post(f"{url}/metas/{sql['id']}/situacao", data={"status": "concluida"})
        k1.post(f"{url}/metas/{metas['Liderar um projeto']['id']}/situacao", data={"status": "invalida"})
        assert banco.table("pdi_metas").select("status,concluida_em").eq("id", sql["id"]).execute().data[0]["concluida_em"]
        assert banco.table("pdi_metas").select("status").eq("id", metas["Liderar um projeto"]["id"]).execute().data[0]["status"] == "pendente"
        assert "50% das metas" in g1.get(url).get_data(as_text=True)
        assert k1.post(f"{url}/metas/{sql['id']}/remover").status_code == 404
        assert k1.post(f"{url}/editar", data={**plano, "titulo": "Hack"}).status_code == 404
        g1.post(f"{url}/editar", data={**plano, "titulo": "Virar pleno em 2027"})
        assert pdis()[0]["titulo"] == "Virar pleno em 2027"

        # o 1:1 do colaborador aponta para o PDI ativo
        reuniao = banco.table("reunioes").insert({"tenant_id": t, "colaborador_id": c1, "gestor_id": gest, "data": "2027-03-10"}).execute().data[0]["id"]
        assert url in k1.get(f"/reunioes/{reuniao}").get_data(as_text=True)

        # lista respeita o time
        assert url in g1.get("/pdi/").get_data(as_text=True) and url in k1.get("/pdi/").get_data(as_text=True)
        assert url not in g2.get("/pdi/").get_data(as_text=True) and url not in k2.get("/pdi/").get_data(as_text=True)

        # encerrar: só o gestor; depois ninguém mexe, e um novo plano pode começar
        assert k1.post(f"{url}/encerrar", data={"resultado": "concluido"}).status_code == 404
        g1.post(f"{url}/encerrar", data={"resultado": "concluido"})
        assert pdis()[0]["status"] == "concluido"
        k1.post(f"{url}/metas", data={"titulo": "Depois de encerrado"})
        g1.post(f"{url}/metas/{metas['Liderar um projeto']['id']}/remover")
        assert len(banco.table("pdi_metas").select("id").eq("pdi_id", pdi["id"]).execute().data) == 2
        g1.post(f"/pdi/novo/{c1}", data={**plano, "titulo": "Próximo ciclo"})
        assert sorted(p["status"] for p in pdis()) == ["ativo", "concluido"]
    finally:
        app.config["WTF_CSRF_ENABLED"] = True


@pytest.fixture
def migration_028(banco, migration_027):
    try:
        banco.table("feedback_ciclos").select("id").limit(1).execute()
    except Exception as e:
        pytest.skip(f"aplique supabase/migrations/028_feedback_ciclos.sql ({str(e)[:60]})")


def test_feedback_em_ciclos(app, banco, empresa, migration_028):
    t = empresa["tenant"]
    gest, outro_gest = _usuario(banco, t, "Gestora", "gestor"), _usuario(banco, t, "Outro Gestor", "gestor")
    u_col, u_col2 = _usuario(banco, t, "Colab", "colaborador"), _usuario(banco, t, "Colab Dois", "colaborador")
    c1 = banco.table("colaboradores").insert({"tenant_id": t, "nome": "Colab", "gestor_id": gest, "usuario_id": u_col, "status": "ativo"}).execute().data[0]["id"]
    banco.table("colaboradores").insert({"tenant_id": t, "nome": "Colab Dois", "gestor_id": outro_gest, "usuario_id": u_col2, "status": "ativo"}).execute()
    app.config["WTF_CSRF_ENABLED"] = False
    try:
        def entrar(uid, papel):
            cli = app.test_client()
            with cli.session_transaction() as s:
                s["revalidado_em"] = time.time()
                s["user"] = {"id": uid, "tenant_id": t, "nome": "Fulano", "papel": papel, "ativo": True, "tenants": {"nome": "T"}}
            return cli

        rh, g1, g2, k1, k2 = (entrar(empresa["usuario"], "rh"), entrar(gest, "gestor"), entrar(outro_gest, "gestor"),
                              entrar(u_col, "colaborador"), entrar(u_col2, "colaborador"))
        avs = lambda: banco.table("feedback_avaliacoes").select("*").eq("colaborador_id", c1).execute().data  # noqa: E731
        achar = lambda tipo: next(a for a in avs() if a["tipo"] == tipo)  # noqa: E731

        # só o RH abre ciclo; prazo no passado e título vazio são recusados
        assert k1.post("/feedback/ciclos/novo", data={"titulo": "X", "prazo": "2099-01-01"}).status_code == 302
        assert g1.get("/feedback/ciclos/novo").status_code == 302
        rh.post("/feedback/ciclos/novo", data={"titulo": "Passado", "prazo": "2000-01-01"})
        rh.post("/feedback/ciclos/novo", data={"titulo": " ", "prazo": "2099-01-01"})
        assert banco.table("feedback_ciclos").select("id").eq("tenant_id", t).execute().data == []
        rh.post("/feedback/ciclos/novo", data={"titulo": "Ciclo 2027.1", "prazo": "2099-01-01"})
        ciclo = banco.table("feedback_ciclos").select("*").eq("tenant_id", t).execute().data[0]
        assert sorted((a["tipo"], a["avaliador_id"]) for a in avs()) == sorted([("auto", u_col), ("gestor", gest)])

        # cada um vê só o que é seu para responder; o avaliador é o único que abre o formulário
        assert "Autoavaliação" in k1.get("/feedback/").get_data(as_text=True)
        assert "Colab" in g1.get("/feedback/").get_data(as_text=True) and "Colab Dois" not in g1.get("/feedback/").get_data(as_text=True)
        auto, av_g = achar("auto"), achar("gestor")
        assert k1.get(f"/feedback/avaliacao/{auto['id']}").status_code == 200
        assert k2.get(f"/feedback/avaliacao/{auto['id']}").status_code == 404 and g2.get(f"/feedback/avaliacao/{av_g['id']}").status_code == 404
        assert k1.get(f"/feedback/avaliacao/{av_g['id']}").status_code == 404

        # nota obrigatória de 1 a 5
        k1.post(f"/feedback/avaliacao/{auto['id']}", data={"nota": "9"})
        k1.post(f"/feedback/avaliacao/{auto['id']}", data={})
        assert achar("auto")["status"] == "pendente"

        # avaliação cega: o gestor só lê a auto depois de enviar a dele; o colaborador só lê a do gestor com o ciclo encerrado
        k1.post(f"/feedback/avaliacao/{auto['id']}", data={"nota": "4", "pontos_fortes": "Entrego no prazo", "a_desenvolver": "Delegar"})
        url = f"/feedback/resultado/{ciclo['id']}/{c1}"
        assert "Entrego no prazo" not in g1.get(url).get_data(as_text=True)
        g1.post(f"/feedback/avaliacao/{av_g['id']}", data={"nota": "3", "pontos_fortes": "Boa comunicação segredo-gestor"})
        assert "Entrego no prazo" in g1.get(url).get_data(as_text=True)
        assert "segredo-gestor" not in k1.get(url).get_data(as_text=True)
        k1.post(f"/feedback/avaliacao/{auto['id']}", data={"nota": "1"})  # reenvio é ignorado
        assert achar("auto")["nota"] == 4
        assert "Entrego no prazo" in rh.get(url).get_data(as_text=True)
        assert g2.get(url).status_code == 404 and k2.get(url).status_code == 404

        # quadro do RH e encerramento; depois de encerrado o colaborador lê o resultado
        assert "Colab Dois" in rh.get(f"/feedback/ciclos/{ciclo['id']}").get_data(as_text=True)
        assert k1.post(f"/feedback/ciclos/{ciclo['id']}/encerrar").status_code == 302
        assert banco.table("feedback_ciclos").select("status").eq("id", ciclo["id"]).execute().data[0]["status"] == "aberto"
        rh.post(f"/feedback/ciclos/{ciclo['id']}/encerrar")
        assert "segredo-gestor" in k1.get(url).get_data(as_text=True)
        assert url in k1.get("/feedback/").get_data(as_text=True) and url in g1.get("/feedback/").get_data(as_text=True)
        assert url not in k2.get("/feedback/").get_data(as_text=True)
        # ciclo encerrado não recebe mais avaliação
        c2_av = banco.table("feedback_avaliacoes").select("id,avaliador_id").eq("ciclo_id", ciclo["id"]).eq("status", "pendente").eq("avaliador_id", u_col2).execute().data[0]
        k2.post(f"/feedback/avaliacao/{c2_av['id']}", data={"nota": "5"})
        assert banco.table("feedback_avaliacoes").select("status").eq("id", c2_av["id"]).execute().data[0]["status"] == "pendente"
    finally:
        app.config["WTF_CSRF_ENABLED"] = True


def test_paginas_juridicas_publicas(app):
    c = app.test_client()
    t, p = c.get("/termos"), c.get("/privacidade")
    assert t.status_code == 200 and p.status_code == 200
    assert "Termos de Uso" in t.get_data(as_text=True) and "Encarregado" in p.get_data(as_text=True)
    assert "/termos" in p.get_data(as_text=True) and "/privacidade" in t.get_data(as_text=True)


@pytest.fixture
def migration_029(banco):
    try:
        banco.table("usuarios").select("reset_hash").limit(1).execute()
    except Exception as e:
        pytest.skip(f"aplique supabase/migrations/029_recuperacao_senha.sql ({str(e)[:60]})")


def test_recuperacao_de_senha(app, banco, empresa, migration_029, monkeypatch):
    import re
    import apps.usuarios.routes.recuperacao as rec

    email = f"rec-{secrets.token_hex(3)}@x.com"
    auth_id = "00000000-0000-0000-0000-" + secrets.token_hex(6)
    uid = banco.table("usuarios").insert({"tenant_id": empresa["tenant"], "nome": "Rita Souza", "email": email.upper(), "papel": "rh",
                                          "auth_user_id": auth_id}).execute().data[0]["id"]
    enviados, trocas = [], []
    monkeypatch.setattr(rec, "enviar_email", lambda para, assunto, corpo: enviados.append((para, assunto, corpo)))
    monkeypatch.setattr(rec, "_atualizar_senha_auth", lambda a, s: trocas.append((a, s)) or True)
    c = app.test_client()
    c.application.config["WTF_CSRF_ENABLED"] = False
    try:
        # e-mail desconhecido: mesma resposta, nada enviado
        r = c.post("/recuperar/", data={"email": "ninguem@x.com"})
        assert r.status_code == 200 and "Confira o seu e-mail" in r.get_data(as_text=True) and not enviados
        # e-mail conhecido (maiúsculas não importam): link enviado ao endereço cadastrado
        r = c.post("/recuperar/", data={"email": email})
        assert "Confira o seu e-mail" in r.get_data(as_text=True) and len(enviados) == 1 and enviados[0][0] == email.upper()
        token = re.search(r"/recuperar/([A-Za-z0-9_-]{20,})", enviados[0][2]).group(1)
        # pedido repetido em seguida é ignorado (intervalo mínimo)
        c.post("/recuperar/", data={"email": email})
        assert len(enviados) == 1
        assert "Criar nova senha" in c.get(f"/recuperar/{token}").get_data(as_text=True)
        assert c.get("/recuperar/" + "x" * 43).status_code == 410
        # senha fraca e senhas diferentes não trocam nada
        assert "Senha fraca" in c.post(f"/recuperar/{token}", data={"senha": "abc", "confirmar": "abc"}).get_data(as_text=True)
        assert "não são iguais" in c.post(f"/recuperar/{token}", data={"senha": "Senha#Forte1", "confirmar": "outra"}).get_data(as_text=True)
        assert not trocas
        # senha boa: troca no Auth, link morre, aviso de alteração é enviado
        r = c.post(f"/recuperar/{token}", data={"senha": "Senha#Forte1", "confirmar": "Senha#Forte1"})
        assert r.status_code == 302 and trocas == [(auth_id, "Senha#Forte1")]
        assert c.get(f"/recuperar/{token}").status_code == 410
        assert enviados[-1][1] == "Sua senha foi alterada"
        # link vencido não abre
        banco.table("usuarios").update({"reset_hash": hashlib.sha256(b"velho").hexdigest(), "reset_expira_em": "2020-01-01T00:00:00+00:00"}).eq("id", uid).execute()
        assert c.get("/recuperar/velho").status_code == 410
        # usuário desativado não recebe link
        banco.table("usuarios").update({"ativo": False, "reset_expira_em": None, "reset_hash": None}).eq("id", uid).execute()
        n = len(enviados)
        c.post("/recuperar/", data={"email": email})
        assert len(enviados) == n
    finally:
        c.application.config["WTF_CSRF_ENABLED"] = True
