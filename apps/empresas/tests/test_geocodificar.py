import requests

import apps.empresas.services.geocodificar as g

EMP = {"logradouro": "Av. Paulista", "numero": "1000", "cidade": "São Paulo", "estado": "SP", "cep": "01310-100"}


def _com(monkeypatch, respostas):
    """respostas: lista de resultados por chamada (None = não achou, tupla = achou)."""
    fila, chamadas = list(respostas), []
    monkeypatch.setattr(g.time, "sleep", lambda s: None)
    monkeypatch.setattr(g, "_buscar", lambda **p: chamadas.append(p) or fila.pop(0))
    return chamadas


def test_ordem_das_tentativas_do_mais_preciso_ao_menos():
    t = g.tentativas(EMP)
    assert [p for p, _ in t] == ["endereco", "rua", "cep", "cidade"]
    assert t[0][1] == {"city": "São Paulo", "state": "São Paulo", "country": "Brasil", "street": "1000 Av. Paulista"}
    assert t[2][1] == {"postalcode": "01310-100", "country": "Brasil"}
    assert g.tentativas({"cidade": "Recife", "estado": "PE"}) == [("cidade", {"city": "Recife", "state": "Pernambuco", "country": "Brasil"})]
    assert g.tentativas({}) == []


def test_acha_de_primeira(monkeypatch):
    ch = _com(monkeypatch, [(-23.56, -46.65)])
    assert g.geocodificar(EMP) == (-23.56, -46.65, "endereco") and len(ch) == 1


def test_sem_o_numero_cai_para_a_rua(monkeypatch):
    _com(monkeypatch, [None, (-23.57, -46.66)])
    assert g.geocodificar(EMP) == (-23.57, -46.66, "rua")


def test_sem_rua_cai_para_o_cep_e_depois_a_cidade(monkeypatch):
    _com(monkeypatch, [None, None, (-23.5, -46.6)])
    assert g.geocodificar(EMP)[2] == "cep"
    _com(monkeypatch, [None, None, None, (-23.55, -46.63)])
    assert g.geocodificar(EMP)[2] == "cidade"


def test_nada_achado_e_falha_de_rede(monkeypatch):
    _com(monkeypatch, [None] * 4)
    assert g.geocodificar(EMP) == (None, None, None)
    monkeypatch.setattr(g.time, "sleep", lambda s: None)
    monkeypatch.setattr(g, "_buscar", lambda **p: (_ for _ in ()).throw(requests.ConnectionError("off")))
    assert g.geocodificar(EMP) == (None, None, None)


def test_buscar_descarta_resultado_fora_do_brasil(monkeypatch):
    class R:
        def raise_for_status(self): pass
        def json(self): return [{"lat": "48.85", "lon": "2.35"}]
    monkeypatch.setattr(g.requests, "get", lambda *a, **k: R())
    assert g._buscar(city="Paris") is None
