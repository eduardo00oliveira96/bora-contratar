import logging
import os
import re
import time
from urllib.parse import urlparse, urljoin
import requests
from flask import Blueprint, render_template, request, flash, redirect, url_for, session, g
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from src.decorators import role_required, verificar_jwt
from src.login_tracker import get_block_status, register_failure, register_success
from models.usuario import (
    buscar_usuario_por_auth, criar_usuario, listar_tenants, para_sessao,
    criar_tenant, listar_usuarios_do_tenant
)
from database.conexao_supabase import get_supabase_client

logger = logging.getLogger(__name__)

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')
# get_remote_address usa request.remote_addr, que só reflete o IP real do
# cliente se a app receber tráfego diretamente (sem proxy/load balancer na
# frente), que é o cenário atual. Se a app passar a rodar atrás de um proxy
# reverso (Render, Heroku, nginx, Cloudflare, etc.), é necessário registrar
# werkzeug.middleware.proxy_fix.ProxyFix em app.py (configurado para confiar
# em exatamente 1 hop) — do contrário, todo o rate limiting por IP (incluindo
# o bloqueio de login em src/login_tracker.py) passa a enxergar um único IP
# para todos os usuários. NÃO adicionar ProxyFix sem proxy real na frente:
# isso permitiria forjar X-Forwarded-For para burlar o bloqueio.
limiter = Limiter(key_func=get_remote_address, storage_uri=os.getenv("RATELIMIT_STORAGE_URI", "memory://"))

SUPABASE_URL = os.getenv("SUPABASE_URL", "http://localhost:8000")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")


def _criar_auth_user(email, password):
    """Cria o usuário no Supabase Auth via API admin (já confirmado).

    Retorna o id do usuário, ou None se falhar. Não depende do formato da
    resposta do /signup, que muda quando a confirmação de e-mail está ligada.
    """
    resp = requests.post(
        f"{SUPABASE_URL}/auth/v1/admin/users",
        json={"email": email, "password": password, "email_confirm": True},
        headers={
            "apikey": SUPABASE_KEY,
            "Authorization": f"Bearer {SUPABASE_KEY}",
            "Content-Type": "application/json",
        },
        timeout=15,
    )
    if resp.status_code not in (200, 201):
        logger.error("Erro ao criar auth user: HTTP %s", resp.status_code)
        return None
    return resp.json().get("id")


def _remover_auth_user(auth_user_id):
    try:
        requests.delete(
            f"{SUPABASE_URL}/auth/v1/admin/users/{auth_user_id}",
            headers={"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}"},
            timeout=15,
        )
    except requests.RequestException as e:
        logger.error("Falha ao remover auth user órfão %s: %s", auth_user_id, e)


def _atualizar_senha_auth(auth_user_id, senha):
    """Troca a senha no Supabase Auth (API admin). True se deu certo."""
    try:
        resp = requests.put(
            f"{SUPABASE_URL}/auth/v1/admin/users/{auth_user_id}",
            json={"password": senha},
            headers={"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}", "Content-Type": "application/json"},
            timeout=15,
        )
    except requests.RequestException as e:
        logger.error("Falha ao trocar a senha de %s: %s", auth_user_id, e)
        return False
    if resp.status_code != 200:
        logger.error("Erro ao trocar a senha: HTTP %s", resp.status_code)
    return resp.status_code == 200


def is_safe_url(target):
    # O navegador trata "\" como "/": "/\evil.com" viraria "//evil.com"
    if not target or "\\" in target or any(ord(c) < 32 for c in target):
        return False
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    return test_url.scheme in ('http', 'https') and ref_url.netloc == test_url.netloc


def validar_senha(senha):
    erros = []
    if len(senha) < 8:
        erros.append("mínimo 8 caracteres")
    if not re.search(r"[A-Z]", senha):
        erros.append("uma letra maiúscula")
    if not re.search(r"[a-z]", senha):
        erros.append("uma letra minúscula")
    if not re.search(r"\d", senha):
        erros.append("um número")
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>_\-]", senha):
        erros.append("um caractere especial")
    return erros


@auth_bp.route('/login', methods=['GET', 'POST'])
@limiter.limit("10 per minute")
def login():
    if request.method == 'POST':
        ip = get_remote_address()

        block_status = get_block_status(ip)
        if block_status["blocked"]:
            flash(f"Muitas tentativas de login. Tente novamente em {block_status['remaining_minutes']} minutos.", "warning")
            return render_template('auth/login.html')

        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        if not email or not password:
            flash("Preencha email e senha.", "warning")
            return render_template('auth/login.html')

        try:
            resp = requests.post(
                f"{SUPABASE_URL}/auth/v1/token?grant_type=password",
                json={"email": email, "password": password},
                headers={
                    "apikey": SUPABASE_KEY,
                    "Content-Type": "application/json"
                },
                timeout=15,
            )

            if resp.status_code != 200:
                register_failure(ip)
                flash("Email ou senha inválidos.", "error")
                return render_template('auth/login.html')

            auth_data = resp.json()
            access_token = auth_data["access_token"]
            auth_user_id = auth_data["user"]["id"]

            jwt_payload = verificar_jwt(access_token)
            if not jwt_payload:
                register_failure(ip)
                flash("Email ou senha inválidos.", "error")
                return render_template('auth/login.html')

            usuario = buscar_usuario_por_auth(auth_user_id)
            if not usuario:
                register_failure(ip)
                flash("Email ou senha inválidos.", "error")
                return render_template('auth/login.html')

            if not usuario.get("ativo"):
                register_failure(ip)
                flash("Usuário desativado. Contate o administrador.", "error")
                return render_template('auth/login.html')

            register_success(ip)
            session.clear()  # evita herdar dados de outra sessão (fixação de sessão)
            session["user"] = para_sessao(usuario)
            # O token em si não vai para o cookie (que o navegador do usuário consegue ler);
            # guarda-se só a validade, que é o que o app confere.
            session["token_exp"] = jwt_payload["exp"]
            session["revalidado_em"] = time.time()
            session.permanent = True

            next_url = request.args.get('next')
            if next_url and is_safe_url(next_url):
                return redirect(next_url)
            return redirect(url_for('admin.dashboard'))

        except requests.RequestException as e:
            register_failure(ip)
            flash("Erro de conexão com o servidor de autenticação.", "error")
            logger.error("Auth error: %s", e)
            return render_template('auth/login.html')

    return render_template('auth/login.html')


@auth_bp.route('/logout')
def logout():
    session.clear()
    flash("Sessão encerrada.", "info")
    return redirect(url_for('auth.login'))


@auth_bp.route('/register', methods=['GET', 'POST'])
@role_required('superadmin')
def register():
    if request.method == 'POST':
        tenant_nome = request.form.get('tenant_nome', '').strip()
        tenant_slug = request.form.get('tenant_slug', '').strip()
        admin_nome = request.form.get('admin_nome', '').strip()
        admin_email = request.form.get('admin_email', '').strip()
        admin_password = request.form.get('admin_password', '')

        if not all([tenant_nome, tenant_slug, admin_nome, admin_email, admin_password]):
            flash("Preencha todos os campos.", "warning")
            return render_template('auth/register.html')

        erros_senha = validar_senha(admin_password)
        if erros_senha:
            flash(f"Senha fraca: {', '.join(erros_senha)}.", "warning")
            return render_template('auth/register.html')

        try:
            client = get_supabase_client()

            tenant_result = criar_tenant({"nome": tenant_nome, "slug": tenant_slug})
            if not tenant_result:
                flash("Erro ao criar tenant.", "error")
                return render_template('auth/register.html')

            tenant_id = tenant_result["id"]

            auth_user_id = _criar_auth_user(admin_email, admin_password)
            if not auth_user_id:
                client.table("tenants").delete().eq("id", tenant_id).execute()
                flash("Erro ao criar usuário de autenticação.", "error")
                return render_template('auth/register.html')

            try:
                criar_usuario({
                    "tenant_id": tenant_id,
                    "auth_user_id": auth_user_id,
                    "nome": admin_nome,
                    "email": admin_email,
                    "papel": "admin",
                })
            except Exception:
                _remover_auth_user(auth_user_id)
                client.table("tenants").delete().eq("id", tenant_id).execute()
                raise

            flash(f"Tenant '{tenant_nome}' e admin '{admin_email}' criados com sucesso!", "success")
            return redirect(url_for('admin.dashboard'))

        except Exception:
            flash("Erro ao criar tenant.", "error")
            return render_template('auth/register.html')

    return render_template('auth/register.html')


@auth_bp.route('/usuarios', methods=['GET', 'POST'])
@role_required('admin', 'superadmin')
def gerenciar_usuarios():
    usuario = g.usuario
    tenant_id = usuario.get("tenant_id")

    if usuario.get("papel") == "superadmin" and request.args.get("tenant_id"):
        tenant_id = request.args["tenant_id"]

    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        papel = request.form.get('papel', 'rh')

        if not all([nome, email, password]):
            flash("Preencha todos os campos.", "warning")
            return redirect(url_for('auth.gerenciar_usuarios', tenant_id=tenant_id))

        papeis_permitidos = {'rh', 'gestor', 'aprovador'}
        if usuario.get("papel") == "superadmin":
            papeis_permitidos.add('admin')
        if papel not in papeis_permitidos:
            flash("Papel inválido.", "error")
            return redirect(url_for('auth.gerenciar_usuarios', tenant_id=tenant_id))

        erros_senha = validar_senha(password)
        if erros_senha:
            flash(f"Senha fraca: {', '.join(erros_senha)}.", "warning")
            return redirect(url_for('auth.gerenciar_usuarios', tenant_id=tenant_id))

        try:
            auth_user_id = _criar_auth_user(email, password)
            if not auth_user_id:
                flash("Erro ao criar usuário. O e-mail pode já estar em uso.", "error")
                return redirect(url_for('auth.gerenciar_usuarios', tenant_id=tenant_id))

            try:
                criar_usuario({
                    "tenant_id": tenant_id,
                    "auth_user_id": auth_user_id,
                    "nome": nome,
                    "email": email,
                    "papel": papel,
                })
            except Exception:
                _remover_auth_user(auth_user_id)
                raise

            flash(f"Usuário '{nome}' criado como {papel}!", "success")
        except Exception:
            flash("Erro ao criar usuário.", "error")

        return redirect(url_for('auth.gerenciar_usuarios', tenant_id=tenant_id))

    usuarios = listar_usuarios_do_tenant(tenant_id)
    tenants = listar_tenants() if usuario.get("papel") == "superadmin" else []
    return render_template('auth/usuarios.html', usuarios=usuarios, tenants=tenants, tenant_id=tenant_id)
