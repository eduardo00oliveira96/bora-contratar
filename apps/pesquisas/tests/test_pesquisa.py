import pytest

import apps.pesquisas.models.pesquisa as m

QS = [{"id": "a", "texto": "Escala", "tipo": "escala", "opcoes": []},
      {"id": "b", "texto": "Escolha", "tipo": "escolha", "opcoes": ["X", "Y"]},
      {"id": "c", "texto": "Texto", "tipo": "texto", "opcoes": []}]


def test_validar_respostas_ok_e_texto_opcional():
    assert m.validar_respostas(QS, {"q_a": "4", "q_b": "Y"}) == [("a", "4"), ("b", "Y")]
    assert m.validar_respostas(QS, {"q_a": "5", "q_b": "X", "q_c": " oi "})[-1] == ("c", "oi")


@pytest.mark.parametrize("form", [{"q_b": "X"}, {"q_a": "9", "q_b": "X"}, {"q_a": "abc", "q_b": "X"}, {"q_a": "3", "q_b": "Z"}])
def test_validar_respostas_rejeita_invalidas(form):
    with pytest.raises(ValueError):
        m.validar_respostas(QS, form)


def test_agregar_e_texto_sem_ordem_de_chegada():
    resp = [{"pergunta_id": "a", "valor": v} for v in "4455"] + [{"pergunta_id": "b", "valor": "X"}] \
        + [{"pergunta_id": "c", "valor": "zebra"}, {"pergunta_id": "c", "valor": "abelha"}]
    a, b, c = m.agregar(QS, resp)
    assert a["media"] == 4.5 and a["favoravel"] == 100 and a["dist"][0] == {"nota": 5, "rotulo": "Concordo totalmente", "qtd": 2, "pct": 50}
    assert b["dist"][0]["qtd"] == 1 and b["dist"][1]["qtd"] == 0
    assert c["textos"] == ["abelha", "zebra"]


def test_limpar_opcoes():
    assert m.limpar_opcoes(" A \n\nB\nA\n") == ["A", "B"]


def test_resultados_escondidos_abaixo_do_minimo(monkeypatch):
    monkeypatch.setattr(m, "get_tenant_id", lambda: "t")
    monkeypatch.setattr(m, "supabase_select_all", lambda tabela, **k: [{"x": i} for i in range(4 if tabela == "pesquisa_participacoes" else 20)])
    r = m.resultados({"id": "p"})
    assert r["itens"] is None and r["participantes"] == 4 and r["taxa"] == 20


def test_no_publico_por_area_sem_diferenciar_maiuscula():
    todos, vendas = {"publico_areas": []}, {"publico_areas": ["Vendas"]}
    assert m.no_publico(todos, None) and m.no_publico(todos, "Qualquer")
    assert m.no_publico(vendas, " vendas ") and not m.no_publico(vendas, "Financeiro") and not m.no_publico(vendas, None)


def test_criar_pesquisa_so_grava_areas_existentes(monkeypatch):
    from werkzeug.datastructures import MultiDict
    gravado = {}
    monkeypatch.setattr(m, "get_tenant_id", lambda: "t")
    monkeypatch.setattr(m, "listar_areas", lambda: ["Vendas", "Financeiro"])
    class R:  # resposta fake do insert
        data = [{"id": "p1"}]
    monkeypatch.setattr(m, "supabase_insert", lambda t, d: gravado.update(d) or R())
    m.criar_pesquisa({"id": "u"}, MultiDict([("titulo", "T"), ("areas", "vendas"), ("areas", "Inventada"), ("areas", "Vendas")]))
    assert gravado["publico_areas"] == ["Vendas"]


def test_elegiveis_contam_so_a_area(monkeypatch):
    monkeypatch.setattr(m, "get_tenant_id", lambda: "t")
    colabs = [{"usuario_id": "1", "area": "Vendas"}, {"usuario_id": "2", "area": "vendas"},
              {"usuario_id": None, "area": "Vendas"}, {"usuario_id": "3", "area": "RH"}]
    monkeypatch.setattr(m, "supabase_select_all", lambda tabela, **k: colabs if tabela == "colaboradores" else [])
    assert m.resultados({"id": "p", "publico_areas": ["Vendas"]})["elegiveis"] == 2


def test_atualizar_publico_so_em_rascunho(monkeypatch):
    from werkzeug.datastructures import MultiDict
    gravado = []
    monkeypatch.setattr(m, "listar_areas", lambda: ["Vendas", "RH"])
    monkeypatch.setattr(m, "update_tenant", lambda t, d, filters: gravado.append((d, filters)))
    m.atualizar_publico({"id": "p", "status": "rascunho"}, MultiDict([("areas", "rh"), ("areas", "X")]))
    assert gravado == [({"publico_areas": ["RH"]}, {"id": "p", "status": "rascunho"})]
    with pytest.raises(ValueError):
        m.atualizar_publico({"id": "p", "status": "aberta"}, MultiDict())
