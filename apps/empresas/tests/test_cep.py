import requests

import apps.empresas.services.cep as c


class _R:
    def __init__(self, d): self._d = d
    def raise_for_status(self): pass
    def json(self): return self._d


def test_cep_encontrado(monkeypatch):
    visto = []
    monkeypatch.setattr(c.requests, "get", lambda url, **k: visto.append(url) or _R(
        {"cep": "01310-100", "logradouro": "Avenida Paulista", "bairro": "Bela Vista", "localidade": "São Paulo", "uf": "SP"}))
    assert c.buscar_cep("01310100") == {"cep": "01310-100", "logradouro": "Avenida Paulista", "bairro": "Bela Vista",
                                        "cidade": "São Paulo", "estado": "SP"}
    assert visto == ["https://viacep.com.br/ws/01310100/json/"]


def test_cep_inexistente_ou_invalido_nao_consulta(monkeypatch):
    monkeypatch.setattr(c.requests, "get", lambda *a, **k: _R({"erro": True}))
    assert c.buscar_cep("99999999") is None
    monkeypatch.setattr(c.requests, "get", lambda *a, **k: (_ for _ in ()).throw(AssertionError("não deveria chamar")))
    assert c.buscar_cep("123") is None and c.buscar_cep("") is None


def test_servico_fora_levanta_para_o_chamador(monkeypatch):
    monkeypatch.setattr(c.requests, "get", lambda *a, **k: (_ for _ in ()).throw(requests.ConnectionError("off")))
    try:
        c.buscar_cep("01310100")
        assert False
    except requests.RequestException:
        pass
