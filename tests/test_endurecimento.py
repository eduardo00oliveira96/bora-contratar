"""Host confiável, next relativo, banco fora do ar e limites do login. Sem banco."""
import httpx
import pytest

import app as A
from apps.core import login_tracker


@pytest.fixture
def cli():
    a = A.create_app()
    a.config.update(WTF_CSRF_ENABLED=False)
    return a.test_client()


def test_host_desconhecido_recebe_400(cli):
    for caminho in ("/admin/", "/recuperar/", "/"):
        r = cli.get(caminho, headers={"Host": "evil.example"})
        assert r.status_code == 400 and "evil.example" not in r.headers.get("Location", "")
    assert cli.get("/", headers={"Host": "localhost:5000"}).status_code == 200


def test_next_do_login_e_relativo_e_preserva_a_busca(cli):
    assert cli.get("/admin/").headers["Location"] == "/auth/login?next=/admin/"
    assert cli.get("/admin/?a=1&b=2").headers["Location"] == "/auth/login?next=/admin/?a%3D1%26b%3D2"


def test_hosts_confiaveis_vem_do_ambiente(monkeypatch):
    from apps.core.config import _hosts_confiaveis

    monkeypatch.setenv("TRUSTED_HOSTS", "192.168.0.14, app.local")
    monkeypatch.setenv("APP_BASE_URL", "https://app.exemplo.com:8443/x")
    monkeypatch.setenv("APP_ENV", "production")
    assert _hosts_confiaveis() == ["192.168.0.14", "app.local", "app.exemplo.com"]


def test_banco_inacessivel_responde_503(cli, monkeypatch):
    def cai():
        raise httpx.ConnectError("getaddrinfo failed")

    monkeypatch.setattr("apps.publico.routes.public.get_all_vagas_public", cai)
    r = cli.get("/vagas")
    assert r.status_code == 503 and r.headers["Retry-After"] and "getaddrinfo" not in r.get_data(as_text=True)


def test_ip_compartilhado_tem_mais_folga_que_a_conta(tmp_path, monkeypatch):
    monkeypatch.setattr(login_tracker, "PERSISTENCE_FILE", tmp_path / "t.json")
    monkeypatch.setattr(login_tracker, "_tracker", {})

    def falhar(chave, n):
        for _ in range(n):
            login_tracker.register_failure(chave)
        return login_tracker.get_block_status(chave)["blocked"]

    assert falhar("email:a@b.com", 5)
    assert not falhar("ip:1.2.3.4", 24)
    assert falhar("ip:1.2.3.4", 1)


def test_abrir_a_tela_de_login_nao_gasta_o_limite(cli):
    assert all(cli.get("/auth/login").status_code == 200 for _ in range(35))
