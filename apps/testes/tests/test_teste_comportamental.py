import os
import time

import pytest

os.environ.setdefault("SECRET_KEY", "k" * 32)
import apps.testes.models.teste_comportamental as tc  # noqa: E402
import apps.testes.routes.teste_publico as tp  # noqa: E402
import apps.testes.services.teste_comportamental as svc  # noqa: E402
import apps.core.decorators as dec  # noqa: E402
import app as A  # noqa: E402


def test_cada_pergunta_tem_os_quatro_perfis_uma_vez():
    assert len(tc.QUESTOES) == 15
    for _, opcoes in tc.QUESTOES:
        assert sorted(p for p, _ in opcoes) == ["C", "D", "I", "S"]


def test_pontuar_conta_por_perfil_e_rejeita_invalido():
    letras, res = tc.pontuar([0] * 15)
    assert sum(res.values()) == 15 and letras == [o[0][0] for _, o in tc.QUESTOES]
    assert tc.pontuar([0] * 14) is None and tc.pontuar([4] + [0] * 14) is None
    assert tc.pontuar([None] + [0] * 14) is None and tc.pontuar([True] + [0] * 14) is None


def test_dominantes_inclui_empates():
    assert tc.dominantes({"D": 6, "I": 3, "S": 3, "C": 3}) == ["D"]
    assert tc.dominantes({"D": 5, "I": 5, "S": 3, "C": 2}) == ["D", "I"]
    assert tc.dominantes(None) == []


class FakeBanco:
    def __init__(self):
        self.linhas = []

    def select(self, tabela, filters=None, **k):
        achou = [l for l in self.linhas if all(l.get(c) == v for c, v in (filters or {}).items())]
        return type("R", (), {"data": achou})

    def insert(self, tabela, dados):
        if any(l["candidatura_id"] == dados["candidatura_id"] for l in self.linhas):
            raise Exception("duplicate")
        self.linhas.append({"id": f"id{len(self.linhas)}", "status": "enviado", **dados})

    def update(self, tabela, dados, filters=None, **k):
        alvo = [l for l in self.linhas if all(l.get(c) == v for c, v in filters.items())]
        for l in alvo:
            l.update(dados)
        return type("R", (), {"data": alvo})


@pytest.fixture
def banco(monkeypatch):
    b = FakeBanco()
    monkeypatch.setattr(tc, "supabase_select", b.select)
    monkeypatch.setattr(tc, "supabase_insert", b.insert)
    monkeypatch.setattr(tc, "supabase_update", b.update)
    return b


def test_token_so_guarda_hash_e_nao_duplica(banco):
    t1 = tc.criar_ou_renovar("c1", "t1")
    assert t1 and t1 not in str(banco.linhas) and len(banco.linhas) == 1
    t2 = tc.criar_ou_renovar("c1", "t1")                       # reenviar renova o link, sem criar outra linha
    assert t2 and t2 != t1 and len(banco.linhas) == 1
    assert tc.por_token(t1) is None and tc.por_token(t2)


def test_responde_uma_vez_e_depois_nao_reenvia(banco):
    token = tc.criar_ou_renovar("c1", "t1")
    teste = tc.por_token(token)
    assert tc.responder(teste, [0] * 15)
    assert tc.responder(teste, [1] * 15) is None               # segunda resposta não sobrescreve
    assert tc.por_token(token) is None and tc.criar_ou_renovar("c1", "t1") is None


def test_link_expirado_nao_abre(banco):
    token = tc.criar_ou_renovar("c1", "t1")
    banco.linhas[0]["expira_em"] = "2000-01-01T00:00:00+00:00"
    assert tc.por_token(token) is None


def test_automatico_so_age_no_modo_automatico(monkeypatch):
    enviados = []
    monkeypatch.setattr(svc, "enviar_teste", lambda *a, **k: enviados.append(a) or (True, "ok", None))
    for modo, esperado in (("desligado", 0), ("manual", 0), (None, 0), ("automatico", 1)):
        enviados.clear()
        monkeypatch.setattr(svc, "get_empresa_by_tenant_id", lambda t, m=modo: {"teste_comportamental": m})
        svc.disparar_automatico("c1", "t1")
        assert len(enviados) == esperado, modo


def test_automatico_nao_propaga_erro(monkeypatch):
    monkeypatch.setattr(svc, "get_empresa_by_tenant_id", lambda t: {"teste_comportamental": "automatico"})
    monkeypatch.setattr(svc, "enviar_teste", lambda *a, **k: 1 / 0)
    svc.disparar_automatico("c1", "t1")  # não pode levantar: derrubaria a avaliação da IA


def test_whatsapp_gera_link_com_ddi_e_mensagem(monkeypatch):
    monkeypatch.setattr(svc, "get_candidatura_by_id", lambda i, t: {"nome": "Maria Silva", "email": None, "telefone": "(85) 99999-0000", "titulo_vaga": "Analista"})
    monkeypatch.setattr(svc, "criar_ou_renovar", lambda c, t: "TOK")
    monkeypatch.setattr(svc, "get_empresa_by_tenant_id", lambda t: {"nome": "Acme"})
    monkeypatch.setenv("APP_BASE_URL", "https://app.exemplo.com")
    ok, _, wa = svc.enviar_teste("c1", "t1")
    assert ok and wa.startswith("https://wa.me/5585999990000?text=") and "app.exemplo.com%2Fteste%2FTOK" in wa


def test_sem_contato_nao_envia(monkeypatch):
    monkeypatch.setattr(svc, "get_candidatura_by_id", lambda i, t: {"nome": "X", "email": None, "telefone": None, "titulo_vaga": "V"})
    monkeypatch.setattr(svc, "criar_ou_renovar", lambda c, t: "TOK")
    monkeypatch.setattr(svc, "get_empresa_by_tenant_id", lambda t: {})
    monkeypatch.setenv("APP_BASE_URL", "https://app.exemplo.com")
    assert svc.enviar_teste("c1", "t1")[0] is False


@pytest.fixture
def cli(monkeypatch):
    monkeypatch.setattr(dec, "revalidar_usuario", lambda *a: None)
    a = A.create_app()
    a.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    return a.test_client()


def test_pagina_publica_link_invalido_da_410(cli, monkeypatch):
    monkeypatch.setattr(tp, "por_token", lambda t: None)
    assert cli.get("/teste/abc").status_code == 410


def test_pagina_publica_exige_todas_as_respostas(cli, monkeypatch):
    monkeypatch.setattr(tp, "por_token", lambda t: {"id": "1", "tenant_id": "t1"})
    monkeypatch.setattr(tp, "get_empresa_by_tenant_id", lambda t: {"nome": "Acme"})
    gravados = []
    monkeypatch.setattr(tp, "responder", lambda teste, esc: gravados.append(esc) or (None if None in esc else {"D": 15}))
    assert cli.get("/teste/abc").status_code == 200
    r = cli.post("/teste/abc", data={"q0": "1"})
    assert "Responda todas" in r.get_data(as_text=True)
    r = cli.post("/teste/abc", data={f"q{i}": "0" for i in range(15)})
    assert "Respostas enviadas" in r.get_data(as_text=True) and gravados[-1] == [0] * 15
