from apps.painel.models.relatorios import calcular_funil

VAGAS = [
    {"id": "v1", "titulo": "Dev", "created_at": "2026-01-01T00:00:00+00:00",
     "data_conclusao": "2026-01-31T00:00:00+00:00", "candidatura_contratada_id": "c3"},
    {"id": "v2", "titulo": "RH", "created_at": "2026-02-01T00:00:00+00:00", "data_conclusao": None,
     "candidatura_contratada_id": None},
    {"id": "v3", "titulo": "Sem candidatos", "created_at": "2026-02-01T00:00:00+00:00",
     "data_conclusao": None, "candidatura_contratada_id": None},
]
CANDS = [
    {"id": "c1", "vaga_id": "v1", "status": "Reprovado", "nota": 40},
    {"id": "c2", "vaga_id": "v1", "status": "Aprovado_Entrevistas", "nota": 80},
    {"id": "c3", "vaga_id": "v1", "status": "Contratado", "nota": 90},
    {"id": "c4", "vaga_id": "v2", "status": "Pendente", "nota": None},
]


def test_funil_e_tabela_por_vaga():
    r = calcular_funil(VAGAS, CANDS)
    assert [e["qtd"] for e in r["funil"]] == [4, 3, 2, 1]
    assert r["funil"][3]["pct"] == 25.0
    assert r["tempo_medio"] == 30 and r["reprovados"] == 1
    assert [v["titulo"] for v in r["vagas"]] == ["Dev", "RH"]  # vaga sem candidatura some
    assert r["vagas"][0]["nota_media"] == 70.0 and r["vagas"][1]["nota_media"] is None


def test_sem_dados_nao_divide_por_zero():
    r = calcular_funil([], [])
    assert r["funil"][0]["pct"] == 0 and r["tempo_medio"] is None
