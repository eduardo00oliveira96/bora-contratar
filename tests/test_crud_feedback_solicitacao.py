import glob
import os
import time

import pytest

os.environ.setdefault("SECRET_KEY", "k" * 32)
import apps.feedback.models.feedback as fb  # noqa: E402
import apps.solicitacoes.routes.solicitacao as sol  # noqa: E402
import apps.core.decorators as dec  # noqa: E402
import app as A  # noqa: E402

AMANHA = "2999-01-01"


def _ciclo(status="aberto", prazo=AMANHA):
    return {"id": "c1", "status": status, "prazo": prazo, "titulo": "T"}


def test_editar_ciclo(monkeypatch):
    feitos = []
    monkeypatch.setattr(fb, "update_tenant", lambda tab, dados, filters=None: feitos.append((tab, dados, filters)))
    fb.editar_ciclo(_ciclo(), {"titulo": "  Novo  ", "prazo": "2999-02-02"})
    assert feitos == [("feedback_ciclos", {"titulo": "Novo", "prazo": "2999-02-02"}, {"id": "c1"})]
    for ruim in ({"titulo": "", "prazo": AMANHA}, {"titulo": "x", "prazo": "2000-01-01"}):
        with pytest.raises(ValueError):
            fb.editar_ciclo(_ciclo(), ruim)
    with pytest.raises(ValueError):
        fb.editar_ciclo(_ciclo("encerrado"), {"titulo": "x", "prazo": AMANHA})


def test_prazo_antigo_inalterado_nao_bloqueia_edicao_do_titulo(monkeypatch):
    monkeypatch.setattr(fb, "update_tenant", lambda *a, **k: None)
    fb.editar_ciclo(_ciclo(prazo="2000-01-01"), {"titulo": "Só o título", "prazo": "2000-01-01"})


def test_excluir_ciclo_so_sem_respostas(monkeypatch):
    apagados = []
    monkeypatch.setattr(fb, "delete_tenant", lambda tab, filters=None: apagados.append(tab))
    monkeypatch.setattr(fb, "enviadas_do_ciclo", lambda i: 0)
    fb.excluir_ciclo(_ciclo())
    assert apagados == ["feedback_avaliacoes", "feedback_ciclos"]       # filhos antes do ciclo
    monkeypatch.setattr(fb, "enviadas_do_ciclo", lambda i: 2)
    with pytest.raises(ValueError):
        fb.excluir_ciclo(_ciclo())
    with pytest.raises(ValueError):
        fb.excluir_ciclo(_ciclo("encerrado"))


VAGA = {"id": "v1", "titulo": "Dev", "status_vaga": "em_triagem", "criado_por": "gestor-1", "gestor_owner_id": "gestor-1"}


@pytest.fixture
def cli(monkeypatch):
    monkeypatch.setattr(dec, "revalidar_usuario", lambda *a: None)
    a = A.create_app()
    a.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    c = a.test_client()

    def entrar(uid, papel="gestor"):
        with c.session_transaction() as s:
            s["user"] = {"id": uid, "tenant_id": "t", "nome": "N", "papel": papel, "ativo": True, "tenants": {"nome": "T"}}
            s["revalidado_em"] = time.time()
    c.entrar = entrar
    return c


def _stub(monkeypatch, vaga):
    chamadas = []
    monkeypatch.setattr(sol, "get_vaga_by_id", lambda i: dict(vaga))
    monkeypatch.setattr(sol, "atualizar_status_vaga", lambda i, s, extra=None: chamadas.append(("status", s, extra)))
    monkeypatch.setattr(sol, "notificar_rh", lambda *a: chamadas.append(("rh",)))
    monkeypatch.setattr(sol, "notificar_aprovadores", lambda *a: chamadas.append(("aprovadores",)))
    return chamadas


def test_solicitante_cancela_e_rh_e_avisado(cli, monkeypatch):
    ch = _stub(monkeypatch, VAGA)
    cli.entrar("gestor-1")
    cli.post("/solicitacao/00000000-0000-0000-0000-000000000001/cancelar")
    assert ch[0] == ("status", "encerrada", {"ativo": False, "observacoes_rh": "Cancelada pelo solicitante."}) and ("rh",) in ch
    assert ("aprovadores",) not in ch


def test_cancelar_em_aprovacao_avisa_aprovadores(cli, monkeypatch):
    ch = _stub(monkeypatch, {**VAGA, "status_vaga": "aguardando_aprovacao"})
    cli.entrar("gestor-1")
    cli.post("/solicitacao/00000000-0000-0000-0000-000000000001/cancelar")
    assert ("aprovadores",) in ch


@pytest.mark.parametrize("uid,status", [("outro-gestor", "em_triagem"), ("gestor-1", "em_recrutamento"), ("gestor-1", "publicada")])
def test_nao_cancela_de_outro_nem_depois_de_recrutar(cli, monkeypatch, uid, status):
    ch = _stub(monkeypatch, {**VAGA, "status_vaga": status})
    cli.entrar(uid)
    cli.post("/solicitacao/00000000-0000-0000-0000-000000000001/cancelar")
    assert ch == []


def test_nenhum_confirm_inline_sobrou_nos_templates():
    for f in glob.glob("templates/**/*.html", recursive=True):
        assert "return confirm(" not in open(f, encoding="utf-8").read(), f


def test_nenhum_handler_inline_nos_templates():
    """A CSP (script-src-attr 'none') ignora onclick/onchange/onsubmit...: tudo vai por data-call, data-confirm etc."""
    import re
    for f in glob.glob("templates/**/*.html", recursive=True):
        achados = re.findall(r'\son(?:click|change|submit|input|keyup|keydown|load|error|mouse\w+|focus|blur)=', open(f, encoding="utf-8").read())
        assert not achados, f
