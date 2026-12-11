from dotenv import load_dotenv
load_dotenv()

import hashlib
import logging
import re
import os
import secrets
logging.basicConfig(level=logging.INFO, format='%(name)s %(levelname)s %(message)s')
# Estes registram a URL de cada consulta ao Supabase, e as URLs trazem CPF e e-mail dos filtros
for _nome in ('httpx', 'httpcore'):
    logging.getLogger(_nome).setLevel(logging.WARNING)

from flask import Flask, g, session, render_template, request
from src.navegacao import montar_menu, PAPEIS_ROTULO
from src.rich_text import rich
from flask_compress import Compress
from flask_wtf.csrf import CSRFProtect, CSRFError
from src.config import Config
from routes.public import public_bp
from routes.admin import admin_bp
from routes.auth import auth_bp, limiter
from routes.solicitacao import solicitacao_bp
from routes.entrevista import entrevista_bp
from routes.notificacao import notificacao_bp
from routes.admissao import admissao_bp
from routes.admissao_publica import admissao_publica_bp
from routes.colaborador import colaborador_bp
from routes.convite import convite_bp
from routes.recuperacao import recuperar_bp
from routes.espaco import espaco_bp
from routes.feedback import feedback_bp
from routes.pesquisa import pesquisa_bp
from routes.grupos import grupo_bp
from routes.teste_publico import teste_bp
from routes.mural import mural_bp
from routes.pdi import pdi_bp
from routes.reuniao import reuniao_bp
from models.notificacao import nao_lidas_em_cache

from src.sessao_cifrada import sessao_cifrada

csrf = CSRFProtect()

# Política de segurança de conteúdo. Os scripts inline recebem um nonce por requisição
# (CSP3: a presença do nonce faz o navegador ignorar 'unsafe-inline' em script-src),
# então 'unsafe-inline' não é mais necessário para scripts. Estilos: só os <style> com nonce
# e arquivos .css (o Tailwind é compilado em static/css/tailwind.css: npm run css); style="" inline não vale.
# A política também bloqueia plugins, <base>
# forjado, envio de formulários para fora e a incorporação do site em páginas de
# terceiros (clickjacking).
def montar_csp(nonce):
    return "; ".join([
        "default-src 'self'",
        f"script-src 'self' 'nonce-{nonce}' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com",
        "script-src-attr 'none'",
        "worker-src 'self' blob:",
        f"style-src 'self' 'nonce-{nonce}' https://fonts.googleapis.com https://cdn.jsdelivr.net https://cdnjs.cloudflare.com",
        "font-src 'self' data: https://fonts.gstatic.com https://cdnjs.cloudflare.com",
        "img-src 'self' data: https:",
        "connect-src 'self'",
        "frame-src 'self'",
        "object-src 'none'",
        "base-uri 'none'",
        "form-action 'self'",
        "frame-ancestors 'self'",
    ])


def create_app():
    
    app = Flask(__name__)
    app.config.from_object(Config)

    # Só ativar com proxy real na frente (senão X-Forwarded-For é forjável); ver routes/auth.py
    if os.getenv("TRUSTED_PROXIES"):
        from werkzeug.middleware.proxy_fix import ProxyFix
        n = int(os.environ["TRUSTED_PROXIES"])
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=n, x_proto=n)

    app.session_interface = sessao_cifrada(Config.SECRET_KEY)  # cookie de sessão ilegível no navegador
    csrf.init_app(app)
    limiter.init_app(app)
    app.jinja_env.filters["rich"] = rich
    Compress(app)  # gzip/brotli para HTML, CSS, JS e JSON (a tela de candidaturas passava de 700 KB)

    @app.errorhandler(CSRFError)
    def handle_csrf_error(e):
        logging.error(f"Erro de CSRF: {e.description}")
        return render_template('errors/400.html', reason=e.description), 400

    @app.errorhandler(413)
    def arquivo_grande(e):
        limite = app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
        return render_template('errors/400.html', reason=f"Arquivos muito grandes: o envio todo pode ter até {limite} MB. Mande menos arquivos de cada vez ou reduza o tamanho."), 413

    @app.before_request
    def carregar_usuario():
        g.usuario = session.get("user")
        # Nonce por requisição: autoriza só os <script> que o próprio template marca.
        g.csp_nonce = secrets.token_urlsafe(16)

    @app.context_processor
    def inject_csp_nonce():
        return {"csp_nonce": g.get("csp_nonce", "")}

    @app.context_processor
    def inject_notificacoes():
        usuario = g.get("usuario")

        def contar():
            # Preguiçoso: só consulta (e com cache de 60 s) se o template chamar.
            if not usuario:
                return 0
            try:
                return nao_lidas_em_cache(usuario.get("id"))
            except Exception:
                return 0

        return {"notificacoes_nao_lidas": contar}

    @app.context_processor
    def inject_menu_admin():
        usuario = g.get("usuario")
        if not usuario:
            return {}
        return {
            "menu_admin": montar_menu(usuario.get("papel"), request.endpoint, usuario.get("permissoes")),
            "papeis_rotulo": PAPEIS_ROTULO,
        }

    @app.url_defaults
    def versionar_estaticos(endpoint, values):
        """/static/x.js?v=<data de modificação>: mudou o arquivo, mudou a URL, o navegador não usa cópia velha."""
        if endpoint == "static" and "filename" in values:
            try:
                values["v"] = int(os.stat(os.path.join(app.static_folder, values["filename"])).st_mtime)
            except OSError:
                pass

    def _assinar_head(resp):
        """Marca a página com a assinatura dos scripts do <head>. A navegação AJAX (static/js/ajax-nav.js) só troca o <body>
        quando a assinatura da página nova é igual à da atual; se difere, recarrega por inteiro."""
        if resp.mimetype != 'text/html' or resp.direct_passthrough or resp.headers.get('Content-Encoding') or resp.status_code == 304:
            return
        html = resp.get_data(as_text=True)
        m = re.search(r'<head\b.*?</head>', html, re.S | re.I)
        if not m:
            return
        head = re.sub(r'\snonce="[^"]*"', '', m.group(0))
        scripts = re.findall(r'<script\b.*?</script>', head, re.S | re.I)
        assinatura = hashlib.sha1("".join(scripts).encode()).hexdigest()[:12]
        # data-srv marca os estilos vindos do servidor: o JS troca os da página antiga pelos da nova (os que o Tailwind injeta ficam)
        novo_head = re.sub(r'<(link\b[^>]*rel="stylesheet"|style\b)', r'<\1 data-srv', m.group(0), flags=re.I)
        novo_head = novo_head.replace('</head>', f'<meta name="head-sig" content="{assinatura}"></head>', 1)
        resp.set_data(html[:m.start()] + novo_head + html[m.end():])

    @app.after_request
    def add_security_headers(resp):
        resp.headers['X-Content-Type-Options'] = 'nosniff'
        resp.headers['X-Frame-Options'] = 'SAMEORIGIN'
        resp.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        # geolocation liberada (só para a própria origem) apenas na lista de vagas, onde o candidato pode pedir "Perto de mim"
        resp.headers['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=' + ('(self)' if request.endpoint == 'public.listar_vagas' else '()')
        # HSTS só faz sentido sobre HTTPS (em http://localhost seria ignorado/indevido)
        if request.is_secure:
            resp.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
        nome_csp = 'Content-Security-Policy-Report-Only' if Config.CSP_REPORT_ONLY else 'Content-Security-Policy'
        resp.headers[nome_csp] = montar_csp(g.get("csp_nonce", ""))
        _assinar_head(resp)
        return resp

    @app.errorhandler(404)
    def not_found(e):
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def server_error(e):
        return render_template('errors/500.html'), 500

    app.register_blueprint(public_bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(auth_bp)
    app.register_blueprint(solicitacao_bp)
    app.register_blueprint(entrevista_bp)
    app.register_blueprint(notificacao_bp)
    app.register_blueprint(admissao_bp, url_prefix='/admin/admissao')
    app.register_blueprint(admissao_publica_bp)
    app.register_blueprint(colaborador_bp, url_prefix='/admin/colaboradores')
    app.register_blueprint(convite_bp)
    app.register_blueprint(recuperar_bp)
    app.register_blueprint(espaco_bp, url_prefix='/espaco')
    app.register_blueprint(mural_bp, url_prefix='/mural')
    app.register_blueprint(reuniao_bp, url_prefix='/reunioes')
    app.register_blueprint(pdi_bp, url_prefix='/pdi')
    app.register_blueprint(feedback_bp, url_prefix='/feedback')
    app.register_blueprint(pesquisa_bp, url_prefix='/pesquisas')
    app.register_blueprint(grupo_bp, url_prefix='/grupos')
    app.register_blueprint(teste_bp)

    return app


if __name__ == '__main__':
    app = create_app()
    app.run(debug=Config.DEBUG, host='127.0.0.1', port=Config.PORT, use_reloader=False)
    
    
