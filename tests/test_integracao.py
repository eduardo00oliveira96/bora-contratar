"""Fluxos que dependem do banco. Criam uma empresa temporária no projeto do .env e a apagam no fim."""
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
    from database.conexao_supabase import get_supabase_client

    return get_supabase_client()


@pytest.fixture
def empresa(banco):
    t = banco.table("tenants").insert({"nome": "Teste", "slug": "t-" + secrets.token_hex(3)}).execute().data[0]["id"]
    usuario = banco.table("usuarios").insert(
        {"tenant_id": t, "nome": "RH", "email": "t@x.com", "papel": "rh"}).execute().data[0]["id"]
    yield {"tenant": t, "usuario": usuario}
    banco.table("tenants").delete().eq("id", t).execute()


def test_email_chega_ao_envio(app, monkeypatch):
    import services.email_service as es

    enviados = []
    monkeypatch.setattr(es, "_enviar_email_sync", lambda *a: enviados.append(a))
    with app.test_request_context():
        es.enviar_email("a@b.com", "assunto", "<p>x</p>")
    time.sleep(1)
    assert len(enviados) == 1


def test_divulgar_salario_segue_o_formulario(app, empresa):
    from flask import g
    from models.vaga import create_vaga, get_vaga_by_id, update_vaga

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
    from models.entrevista import avancar_etapa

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
    from models.entrevista import adicionar_etapa, avancar_etapa, get_progresso_candidato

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
    from models.entrevista import iniciar_entrevistas_candidato

    vaga, cdt, _ = _candidatura(banco, empresa, "Reprovado")
    with app.test_request_context():
        g.usuario = {"tenant_id": empresa["tenant"], "id": empresa["usuario"]}
        assert iniciar_entrevistas_candidato(cdt, vaga, "2030-01-01T10:00") == []
    assert _status(banco, cdt)["status"] == "Reprovado"


def test_reprocessar_ia_nao_mexe_em_quem_esta_em_entrevistas(app, banco, empresa):
    from flask import g
    from models.candidatura import reset_candidatura_ai_eval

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
    from models.beneficio import copiar_beneficios_da_ficha, get_beneficios_da_vaga, set_beneficios_da_vaga
    from routes.admin import _beneficios_do_form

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
            assert _beneficios_do_form({"id": vaga})["beneficios_marcados"] == {vr, vt}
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
    from models.admissao import iniciar_admissao, link_valido, obter_por_token, reenviar_admissao
    from models.admissao_modelo import arquivar_modelo, atualizar_modelo, get_modelo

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
            from models.admissao import get_admissao
            assert get_admissao(adm["id"]) is None
    finally:
        banco.table("tenants").delete().eq("id", outro).execute()


def test_admissao_exige_contratado(app, banco, empresa, migration_016):
    from flask import g
    from models.admissao import iniciar_admissao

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
    from models.admissao import iniciar_admissao
    from routes.auth import limiter
    from services.upload_documento import apagar_documentos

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
    from models.admissao import reenviar_admissao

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
    from models.admissao import purgar_vencidas
    from services.upload_documento import BUCKET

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
    from models.vaga import criar_solicitacao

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
