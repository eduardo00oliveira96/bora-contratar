import base64
import json

from flask import Flask, session

from apps.core.sessao_cifrada import sessao_cifrada


def test_cookie_nao_expoe_dados_e_volta_certo():
    app = Flask(__name__)
    app.secret_key = "k" * 32
    app.session_interface = sessao_cifrada(app.secret_key)

    @app.route("/s")
    def s():
        session["user"] = {"email": "fulano@empresa.com"}
        return "ok"

    @app.route("/l")
    def l():
        return session.get("user", {}).get("email", "vazio")

    c = app.test_client()
    cookie = c.get("/s").headers["Set-Cookie"].split(";")[0].split("=", 1)[1]
    assert "fulano" not in cookie
    assert "fulano" not in base64.urlsafe_b64decode(cookie.split(".")[0] + "==").decode(errors="ignore")
    assert c.get("/l").text == "fulano@empresa.com"
    c.set_cookie("session", "eyJ1c2VyIjoie30ifQ.xx.yy")  # lixo/antigo => sessão vazia, sem erro
    assert c.get("/l").text == "vazio"


def test_cookie_antigo_assinado_mas_nao_cifrado_vira_sessao_vazia():
    from flask.sessions import SecureCookieSessionInterface
    app = Flask(__name__)
    app.secret_key = "k" * 32
    cookie_antigo = SecureCookieSessionInterface().get_signing_serializer(app).dumps({"user": {"email": "velho@x.test"}})
    app.session_interface = sessao_cifrada(app.secret_key)

    @app.route("/l")
    def l():
        return session.get("user", {}).get("email", "vazio")

    c = app.test_client()
    c.set_cookie("session", cookie_antigo)
    r = c.get("/l")
    assert r.status_code == 200 and r.text == "vazio"
