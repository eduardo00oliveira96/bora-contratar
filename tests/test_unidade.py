"""Testes sem banco: formatos, validações e sanitização."""
import time

from apps.core import login_tracker
from apps.core.json_utils import lista_de_texto
from apps.core.rich_text import para_texto, sanitizar
from apps.core.validacao import cor_hex, url_http


def test_lista_de_texto_aceita_json_e_repr_python():
    assert lista_de_texto('["a", "b"]') == ["a", "b"]
    assert lista_de_texto("['a', 'b']") == ["a", "b"]
    assert lista_de_texto(None) == []
    assert lista_de_texto("lixo") == []
    assert lista_de_texto('{"a": 1}') == []


def test_url_http_bloqueia_esquemas_perigosos():
    assert url_http("https://exemplo.com/x") == "https://exemplo.com/x"
    for ruim in ("javascript:alert(1)", "//evil.com", "data:text/html,x", 'http://a.com/"x', "ftp://a.com", ""):
        assert url_http(ruim) is None


def test_cor_hex_so_aceita_seis_digitos():
    assert cor_hex("#aBc123") == "#aBc123"
    for ruim in ("red;}</style>", "#fff", "123456", ""):
        assert cor_hex(ruim) is None


def test_rich_text_remove_script_e_mantem_lista():
    assert "<script" not in sanitizar("<p>oi</p><script>alert(1)</script>")
    assert "onerror" not in sanitizar('<img src=x onerror="alert(1)">texto<p>x</p>')
    assert para_texto("<ul><li>A</li><li>B</li></ul>") == "- A\n- B"
    assert sanitizar("<p><br></p>") == ""


def test_open_redirect_com_barra_invertida_e_recusado():
    from flask import Flask
    from apps.usuarios.routes.auth import is_safe_url

    with Flask(__name__).test_request_context("/", base_url="http://app.local"):
        assert is_safe_url("/admin/vagas")
        for ruim in ("//evil.com", "/\\evil.com", "https://evil.com", "javascript:alert(1)"):
            assert not is_safe_url(ruim)


def test_bloqueio_de_login_expira(tmp_path, monkeypatch):
    monkeypatch.setattr(login_tracker, "PERSISTENCE_FILE", tmp_path / "t.json")
    monkeypatch.setattr(login_tracker, "_tracker", {})
    for _ in range(5):
        login_tracker.register_failure("9.9.9.9")
    assert login_tracker.get_block_status("9.9.9.9")["blocked"]
    for _ in range(20):
        login_tracker.register_failure("9.9.9.9")
    estado = login_tracker.get_block_status("9.9.9.9")
    assert estado["blocked"] and estado["remaining_minutes"] > 60  # ban de 24 h, não permanente
    login_tracker._tracker["x"] = {"failures": [], "banned_until": time.time() - 1}
    login_tracker.register_failure("1.1.1.1")
    assert "x" not in login_tracker._tracker  # entrada vencida é podada


def test_cpf_valido():
    from apps.publico.routes.public import cpf_valido

    assert cpf_valido("529.982.247-25") and cpf_valido("52998224725")
    assert not cpf_valido("111.111.111-11") and not cpf_valido("123")


def test_normalizar_campos_admissao():
    import pytest
    from apps.admissao.models.admissao_modelo import campos_padrao, normalizar_campos

    ok = normalizar_campos([{"rotulo": " CPF ", "tipo": "anexo", "obrigatorio": 1, "id": "a1"},
                            {"rotulo": "UF", "tipo": "selecao", "opcoes": ["SP", "RJ", " "]}])
    assert ok[0]["rotulo"] == "CPF" and ok[0]["obrigatorio"] is True and ok[1]["opcoes"] == ["SP", "RJ"]
    assert len({c["id"] for c in campos_padrao()}) == len(campos_padrao()) == 5
    for ruim in ([], [{"rotulo": "", "tipo": "texto"}], [{"rotulo": "x", "tipo": "xx"}],
                 [{"rotulo": "x", "tipo": "selecao", "opcoes": ["so uma"]}]):
        with pytest.raises(ValueError):
            normalizar_campos(ruim)


def test_documento_pelo_conteudo_e_caminho_do_tenant():
    from apps.admissao.services.upload_documento import detectar_documento, url_assinada

    assert detectar_documento(b"%PDF-1.4 x") == ("application/pdf", "pdf")
    assert detectar_documento(b"MZ\x90 executavel.pdf") is None
    assert url_assinada("outro-tenant/a/b.pdf", "meu-tenant") is None


def test_email_sem_link_nao_tem_botao():
    from apps.core.email_service import montar_corpo_email

    assert "<a " not in montar_corpo_email("T", "m", "V", None, "Abrir")
    assert 'href="http://x/y"' in montar_corpo_email("T", "m", "V", "http://x/y", "Abrir")
