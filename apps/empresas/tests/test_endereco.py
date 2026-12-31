from apps.empresas.models.empresa import _seguro, endereco_linha
from apps.core.validacao import cep, uf


def test_uf_e_cep():
    assert uf(" sp ") == "SP" and uf("XX") is None and uf("") is None
    assert cep("01310100") == "01310-100" and cep("01310-100") == "01310-100" and cep("123") is None


def test_endereco_linha_com_o_que_houver():
    e = {"logradouro": "Av. Paulista", "numero": "1000", "complemento": "sala 4", "bairro": "Bela Vista",
         "cidade": "São Paulo", "estado": "SP", "cep": "01310-100"}
    assert endereco_linha(e) == "Av. Paulista, 1000 - sala 4, Bela Vista, São Paulo - SP, CEP 01310-100"
    assert endereco_linha({"cidade": "Recife", "estado": "PE"}) == "Recife - PE"
    assert endereco_linha({}) == "" and endereco_linha({"cep": "01310-100"}) == ""


def test_seguro_monta_link_do_mapa_codificado():
    e = _seguro({"logradouro": "Rua A & B", "cidade": "Rio", "estado": "RJ"})
    assert e["mapa_url"].startswith("https://www.google.com/maps/search/?api=1&query=Rua%20A%20%26%20B")
    assert _seguro({"nome": "x"})["mapa_url"] is None


def test_permissions_policy_libera_geolocalizacao_so_na_lista_de_vagas(monkeypatch):
    import os
    os.environ.setdefault("SECRET_KEY", "k" * 32)
    import apps.publico.routes.public as pub
    import app as A
    monkeypatch.setattr(pub, "get_all_vagas_public", lambda: [])
    c = A.create_app().test_client()
    assert "geolocation=(self)" in c.get("/vagas").headers["Permissions-Policy"]
    assert c.get("/termos").headers["Permissions-Policy"].endswith("geolocation=()")


def test_paginas_html_levam_assinatura_do_head_e_marca_nos_estilos(monkeypatch):
    import os
    os.environ.setdefault("SECRET_KEY", "k" * 32)
    import apps.publico.routes.public as pub
    import app as A
    monkeypatch.setattr(pub, "get_all_vagas_public", lambda: [])
    html = A.create_app().test_client().get("/vagas").get_data(as_text=True)
    assert html.count('name="head-sig"') == 1 and 'rel="stylesheet" data-srv' in html and "js/ajax-nav.js" in html
