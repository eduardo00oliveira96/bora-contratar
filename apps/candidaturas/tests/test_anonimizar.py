import apps.candidaturas.models.candidato as mc


class _R:
    def __init__(self, data): self.data = data


def _banco(monkeypatch, candidaturas, removidos=None, falhar=()):
    chamadas = []
    monkeypatch.setattr(mc, "get_tenant_id", lambda: "t1")
    monkeypatch.setattr(mc, "_limpar_notificacoes", lambda t, n: chamadas.append(("notificacoes", n)))
    monkeypatch.setattr(mc, "supabase_select", lambda tab, **k: _R([{"id": "c1", "candidato_id": "p1", "nome": "Maria Souza"}]))
    monkeypatch.setattr(mc, "supabase_select_all", lambda tab, **k: candidaturas)
    monkeypatch.setattr(mc, "supabase_update", lambda tab, dados, filters=None, in_filters=None: chamadas.append((tab, dados, filters, in_filters)))
    monkeypatch.setattr(mc, "remover_curriculos", lambda caminhos: (removidos.extend(caminhos) if removidos is not None else None) or [c for c in caminhos if c in falhar])
    return chamadas


def test_apaga_dados_pessoais_de_todas_as_candidaturas(monkeypatch):
    arquivos = []
    chamadas = _banco(monkeypatch, [{"id": "c1", "status": "Avaliado", "link_curriculo": "a.pdf"},
                                   {"id": "c2", "status": "Reprovado", "link_curriculo": "b.pdf"}], arquivos)
    ok, msg = mc.anonimizar_candidato("c1")
    assert ok and "apagados" in msg
    tab = {c[0]: c for c in chamadas}
    assert tab["notificacoes"] == ("notificacoes", "Maria Souza")
    assert tab["candidaturas"][1]["link_curriculo"] is None and tab["candidaturas"][3] == {"id": ["c1", "c2"]}
    assert tab["candidaturas"][2] == {"tenant_id": "t1"}                      # nunca sem filtro de empresa
    assert tab["entrevistas_candidato"][1] == {"feedback": None}
    assert tab["candidatos"][1] == {"nome": mc.NOME_ANONIMO, "cpf": None, "telefone": None, "email": None}
    assert tab["candidatos"][2] == {"id": "p1", "tenant_id": "t1"}
    assert arquivos == ["a.pdf", "b.pdf"]


def test_contratado_nao_e_apagado(monkeypatch):
    chamadas = _banco(monkeypatch, [{"id": "c1", "status": "Avaliado", "link_curriculo": None},
                                   {"id": "c2", "status": "Contratado", "link_curriculo": None}])
    ok, msg = mc.anonimizar_candidato("c1")
    assert not ok and "contratado" in msg and chamadas == []


def test_falha_ao_remover_arquivo_e_avisada(monkeypatch):
    _banco(monkeypatch, [{"id": "c1", "status": "Avaliado", "link_curriculo": "a.pdf"}], falhar=("a.pdf",))
    ok, msg = mc.anonimizar_candidato("c1")
    assert ok and "1 arquivo" in msg


def test_sem_empresa_na_sessao_nao_faz_nada(monkeypatch):
    chamadas = _banco(monkeypatch, [])
    monkeypatch.setattr(mc, "get_tenant_id", lambda: None)
    assert mc.anonimizar_candidato("c1")[0] is False and chamadas == []
