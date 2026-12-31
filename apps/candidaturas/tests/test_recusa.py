import apps.candidaturas.models.recusa as r


def test_renderizar_troca_so_campos_conhecidos():
    out = r.renderizar("Oi {nome}, {vaga} na {empresa} {outra} {nome.__class__}", "Ana", "Dev", "Acme")
    assert out == "Oi Ana, Dev na Acme {outra} {nome.__class__}"


def test_lote_pula_contratado_repetido_e_outro_tenant(monkeypatch):
    base = {"1": {"id": "1", "status": "Avaliado", "nome": "A", "email": "a@x.test", "titulo_vaga": "V"},
            "2": {"id": "2", "status": "Contratado", "nome": "B", "email": "b@x.test", "titulo_vaga": "V"},
            "3": {"id": "3", "status": "Pendente", "nome": "C", "email": "", "titulo_vaga": "V"}}
    monkeypatch.setattr(r, "get_candidatura_by_id", lambda i: base.get(i))  # "9" = de outra empresa
    marcados, enviados = [], []
    monkeypatch.setattr(r, "update_candidatura_status", lambda i, s: marcados.append((i, s)))
    monkeypatch.setattr(r, "enviar_email", lambda *a: enviados.append(a[0]))
    rec, sem = r.recusar_em_lote(["1", "1", "2", "3", "9"], "Oi {nome}", "Acme")
    assert (rec, sem) == (2, 1)
    assert marcados == [("1", "Reprovado"), ("3", "Reprovado")] and enviados == ["a@x.test"]


def test_salvar_modelo_atualiza_se_nome_existe(monkeypatch):
    chamadas = []
    monkeypatch.setattr(r, "get_tenant_id", lambda: "t1")
    monkeypatch.setattr(r, "supabase_insert", lambda t, d: chamadas.append(("ins", d)))
    monkeypatch.setattr(r, "update_tenant", lambda t, d, filters: chamadas.append(("upd", filters)))
    monkeypatch.setattr(r, "select_tenant", lambda *a, **k: [{"id": "m"}] if k["filters"]["nome"] == "Formal" else [])
    assert r.salvar_modelo("Formal", "texto") and r.salvar_modelo("Novo", "texto")
    assert chamadas[0] == ("upd", {"nome": "Formal"}) and chamadas[1][0] == "ins"
    assert chamadas[1][1]["tenant_id"] == "t1"
    assert not r.salvar_modelo("  ", "texto") and not r.salvar_modelo("x", "")
