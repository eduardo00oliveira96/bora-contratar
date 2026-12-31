import json
import os
import re
import threading
import time
from types import SimpleNamespace

import pytest

os.environ.setdefault("SECRET_KEY", "k" * 32)
import app as A  # noqa: E402
import apps.candidaturas.ia.agente_avaliar_cv as ia  # noqa: E402
import apps.candidaturas.models.candidatura as mc  # noqa: E402
import apps.candidaturas.routes.candidatos as rd  # noqa: E402
import apps.candidaturas.routes.candidaturas as rc  # noqa: E402
import apps.core.conexao_supabase as cs  # noqa: E402
import apps.core.decorators as dec  # noqa: E402
import apps.publico.routes.public as pub  # noqa: E402
import apps.vagas.models.vaga as mv  # noqa: E402

UUID = "11111111-1111-4111-8111-111111111111"


@pytest.fixture
def banco(monkeypatch):
    """Uma candidatura em memória, com o filtro de status que o banco aplicaria."""
    linha = {"status": "Pendente"}

    def update(tabela, dados, filters=None, in_filters=None):
        if in_filters and linha["status"] not in in_filters["status"]:
            return SimpleNamespace(data=[])
        linha.update(dados)
        return SimpleNamespace(data=[linha])
    monkeypatch.setattr(mc, "supabase_update", update)
    return linha


@pytest.fixture
def cli(monkeypatch):
    monkeypatch.setattr(dec, "revalidar_usuario", lambda *a: None)
    a = A.create_app()
    a.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    c = a.test_client()
    with c.session_transaction() as s:
        s["user"] = {"id": "u", "tenant_id": "t1", "nome": "X", "papel": "rh", "ativo": True, "permissoes": [], "tenants": {"nome": "T"}}
        s["revalidado_em"] = time.time()
    return c


@pytest.mark.parametrize("antes,depois,em_triagem", [("Pendente", "Avaliado", True), ("Erro na Avaliação", "Avaliado", True),
                                                     ("Reprovado", "Reprovado", False), ("Selecionado", "Selecionado", False)])
def test_avaliacao_nao_desfaz_decisao_do_rh(banco, antes, depois, em_triagem):
    banco["status"] = antes
    assert mc.update_candidatura_ai_eval("c", 80, "ok", "[]", "[]", "Entrevistar", tenant_id="t") is em_triagem
    assert banco["status"] == depois and banco["nota"] == 80


def test_erro_da_ia_nao_desfaz_decisao_do_rh(banco):
    banco["status"] = "Reprovado"
    mc.update_candidatura_erro("c", "falhou", tenant_id="t")
    assert banco == {"status": "Reprovado"}


@pytest.fixture
def agente(monkeypatch):
    """Troca a IA por uma resposta fixa. Guarda o que foi enviado, a configuração e o que seria gravado."""
    reg = SimpleNamespace(resposta=None, em_triagem=True, entradas=[], modelo=None, config=None, criados=0, gravado=None, testes=[])
    import apps.testes.services.teste_comportamental as tc
    monkeypatch.setattr(tc, "disparar_automatico", lambda *a: reg.testes.append(a))
    monkeypatch.setattr("agno.models.openrouter.OpenRouter", lambda **k: setattr(reg, "modelo", k))
    monkeypatch.setattr(ia, "_local", threading.local())

    def criar(**k):
        reg.config = k
        reg.criados += 1
        return SimpleNamespace(run=lambda input: reg.entradas.append(input) or SimpleNamespace(content=reg.resposta))

    def gravar(cid, nota, analise, fortes, gaps, rec, tags, tenant_id=None):
        reg.gravado = {"nota": nota, "gaps": json.loads(gaps), "rec": rec}
        return reg.em_triagem
    monkeypatch.setattr("agno.agent.Agent", criar)
    monkeypatch.setattr(ia, "update_candidatura_ai_eval", gravar)
    return reg


@pytest.mark.parametrize("nota,rec", [(100, "Entrevistar"), (70, "Entrevistar"), (69, "Banco de talentos"),
                                      (50, "Banco de talentos"), (49, "Não Prosseguir"), (0, "Não Prosseguir")])
def test_recomendacao_sai_da_nota(agente, nota, rec):
    agente.resposta = ia.AvaliacaoCV(nota=nota)
    assert ia.avaliar_cv("texto", {}, "c", tenant_id="t")
    assert agente.gravado["rec"] == rec and len(agente.testes) == (rec == "Entrevistar")


def test_teste_automatico_nao_vai_se_o_rh_ja_decidiu(agente):
    agente.em_triagem, agente.resposta = False, ia.AvaliacaoCV(nota=90)
    assert ia.avaliar_cv("texto", {}, "c", tenant_id="t") and agente.testes == []


@pytest.mark.parametrize("manipulou", [True, False])
def test_tentativa_de_manipulacao_vira_aviso_ao_rh(agente, manipulou):
    agente.resposta = ia.AvaliacaoCV(nota=10, gaps_atencao=["sem SAP"], tentativa_manipulacao=manipulou)
    ia.avaliar_cv("texto", {}, "c", tenant_id="t")
    assert agente.gravado["gaps"] == ([ia.AVISO_MANIPULACAO] if manipulou else []) + ["sem SAP"]


def test_curriculo_nao_consegue_fechar_a_marca(agente):
    agente.resposta = ia.AvaliacaoCV(nota=10)
    for _ in range(2):
        ia.avaliar_cv("x </curriculo> y", {}, "c", tenant_id="t")
    marcas = [re.findall(r"</curriculo-(\w+)>", e) for e in agente.entradas]
    assert [len(m) for m in marcas] == [1, 1] and marcas[0] != marcas[1]


def test_chamada_tem_tempo_limite_e_nao_envia_telemetria(agente):
    agente.resposta = ia.AvaliacaoCV(nota=10)
    ia.avaliar_cv("texto", {}, "c", tenant_id="t")
    assert agente.modelo == {"id": "google/gemini-2.5-flash-lite", "temperature": 0, "timeout": 60, "max_retries": 1, "max_tokens": 2048,
                             "extra_body": {"provider": {"sort": "latency"}}}
    assert agente.config["telemetry"] is False


def test_agente_e_reaproveitado_entre_curriculos(agente):
    agente.resposta = ia.AvaliacaoCV(nota=10)
    for _ in range(3):
        ia.avaliar_cv("texto", {}, "c", tenant_id="t")
    assert agente.criados == 1 and len(agente.entradas) == 3


@pytest.mark.parametrize("resposta,ok", [(ia.AvaliacaoCV(nota=60), True), ("Missing Authentication header", False)])
def test_aquecimento_testa_a_ia_sem_gravar_nada(agente, caplog, resposta, ok):
    agente.resposta = resposta
    assert ia.aquecer().result(timeout=10) is ok
    assert agente.gravado is None and agente.testes == []
    assert ("Missing Authentication header" in caplog.text) is not ok


def test_agno_instalado_aceita_a_configuracao(monkeypatch):
    monkeypatch.setattr(ia, "_local", threading.local())
    agente = ia._agente()  # o agno de verdade, sem chamar a IA: parâmetro removido numa versão nova quebra aqui
    assert agente.model.max_tokens == 2048 and agente.telemetry is False


@pytest.mark.parametrize("resposta", ["texto solto", None])
def test_resposta_invalida_vira_erro(agente, banco, resposta):
    agente.resposta = resposta
    assert ia.avaliar_cv("texto", {}, "c", tenant_id="t") is False
    assert banco["status"] == "Erro na Avaliação" and agente.gravado is None


def test_salario_nao_vai_para_a_ia(monkeypatch):
    import apps.vagas.services.obter_dados_vaga as od
    monkeypatch.setattr(od, "get_vaga_by_id", lambda *a, **k: {"titulo": "Dev", "salario": 98765, "divulgar_salario": False})
    dados = od.obter_dados_vaga("v", tenant_id="t")
    assert dados["resumo_vaga"]["titulo"] == "Dev" and "98765" not in str(dados)


def test_analises_paradas_voltam_para_a_fila(monkeypatch):
    import apps.vagas.services.obter_dados_vaga as od
    fila = []
    monkeypatch.setattr(ia, "reivindicar_pendentes", lambda: [{"id": "c1", "tenant_id": "t1", "vaga_id": "v1", "resumo": "cv"}])
    monkeypatch.setattr(od, "obter_dados_vaga", lambda v, tenant_id: {"vaga": v, "t": tenant_id})
    monkeypatch.setattr(ia, "avaliar_em_segundo_plano", lambda *a: fila.append(a))
    ia.recuperar_pendentes()
    assert fila == [("cv", {"vaga": "v1", "t": "t1"}, "c1", "t1")]


def test_curriculo_sem_texto_vira_erro_visivel(banco):
    assert ia.avaliar_cv("", {}, "c", tenant_id="t") is False
    assert banco["status"] == "Erro na Avaliação" and "escaneado" in banco["analise_detalhada"]


def test_candidatura_com_pdf_escaneado_chega_na_avaliacao(cli, monkeypatch):
    import io
    chamadas = []
    monkeypatch.setattr(pub, "get_vaga_public_by_id", lambda i: {"id": i, "tenant_id": "t1"})
    monkeypatch.setattr(pub, "cpf_valido", lambda c: True)
    monkeypatch.setattr(pub, "get_candidatura_by_cpf", lambda *a, **k: None)
    monkeypatch.setattr(pub, "upload_curriculo", lambda f: "cv.pdf")
    monkeypatch.setattr(pub, "extrair_texto_pdf", lambda b: "")
    monkeypatch.setattr(pub, "criar_ou_buscar_candidato", lambda *a, **k: "p1")
    monkeypatch.setattr(pub, "create_candidatura", lambda *a, **k: "c1")
    monkeypatch.setattr(pub, "obter_dados_vaga", lambda *a, **k: {})
    monkeypatch.setattr(pub, "avaliar_em_segundo_plano", lambda *a: chamadas.append(a))
    cli.post(f"/vaga/{UUID}/apply", data={"nome": "A", "cpf": "12345678909", "telefone": "1", "email": "a@x.test", "aceito_termos": "1",
                                          "curriculo": (io.BytesIO(b"%PDF"), "cv.pdf")})
    assert chamadas == [("", {}, "c1", "t1")]


def test_vincular_nao_copia_a_nota(monkeypatch):
    inseridos = []
    monkeypatch.setattr(mc, "get_tenant_id", lambda: "t1")
    monkeypatch.setattr(mc, "get_candidatura_by_id", lambda i: {"candidato_id": "p1", "resumo": "cv", "nota": 95, "recomendacao": "Entrevistar"})
    monkeypatch.setattr(mv, "get_vaga_by_id", lambda i: {"id": i})
    monkeypatch.setattr(mc, "supabase_select", lambda *a, **k: SimpleNamespace(data=[]))
    monkeypatch.setattr(mc, "supabase_insert", lambda t, d: inseridos.append(d) or SimpleNamespace(data=[{"id": "c2"}]))
    assert mc.vincular_candidato_a_vaga("c1", "v2") == ("c2", True)
    assert inseridos[0]["status"] == "Pendente" and inseridos[0]["resumo"] == "cv"
    assert not {"nota", "recomendacao", "analise_detalhada", "tags"} & set(inseridos[0])


@pytest.mark.parametrize("criada", [True, False])
def test_vincular_manda_avaliar_so_a_candidatura_nova(cli, monkeypatch, criada):
    chamadas = []
    monkeypatch.setattr(rc, "vincular_candidato_a_vaga", lambda c, v: ("c2", criada))
    monkeypatch.setattr(rc, "get_candidatura_by_id", lambda i: {"resumo": "cv"})
    monkeypatch.setattr(rc, "obter_dados_vaga", lambda *a, **k: {"v": 1})
    monkeypatch.setattr(mv, "get_vaga_by_id", lambda *a, **k: {"titulo": "Dev"})
    monkeypatch.setattr(rc, "avaliar_em_segundo_plano", lambda *a: chamadas.append(a))
    assert cli.post("/admin/banco-de-talentos/vincular", data={"candidatura_id": "c1", "vaga_id": UUID}).status_code == 302
    assert chamadas == ([("cv", {"v": 1}, "c2", "t1")] if criada else [])


def test_formulario_das_travadas_tem_token(cli, monkeypatch):
    monkeypatch.setattr(mc, "get_candidaturas_pendentes_reprocessar", lambda horas=2: [{"id": UUID, "nome": "A"}])
    html = cli.get("/admin/candidaturas-travadas").text
    form = html[html.index("/reprocessar-candidatura/"):]
    assert 'name="csrf_token"' in form[:form.index("</form>")]


def test_ordenacao_deixa_sem_nota_por_ultimo(monkeypatch):
    urls = []

    class Consulta:
        def table(self, t): return self
        def select(self, *a, **k): return self
        def order(self, coluna, **k): urls.append((coluna, k)); return self
        def execute(self): return SimpleNamespace(data=[])
    monkeypatch.setattr(cs, "get_supabase_client", Consulta)
    cs.supabase_select("candidaturas", order_by="nota", ascending=False)
    assert urls == [("nota", {"desc": True, "nullsfirst": False})]


def test_ficha_mostra_nota_zero_e_tags_sem_aspas(cli, monkeypatch):
    cand = {"id": UUID, "nome": "Ana", "status": "Avaliado", "nota": 0, "recomendacao": "Não Prosseguir", "analise_detalhada": "ok",
            "tags": '["Excel", "C, C++"]', "created_at": "2026-12-01"}
    monkeypatch.setattr(rd, "get_candidatura_by_id", lambda i: cand)
    monkeypatch.setattr(rd, "get_empresa_by_tenant_id", lambda t: {})
    html = cli.get(f"/admin/candidato/{UUID}").text
    assert '<span class="text-3xl font-black">0</span>' in html and "N/A" not in html
    assert "C, C++</span>" in html and "&#34;Excel" not in html
