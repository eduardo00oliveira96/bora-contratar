import logging
import os
import re
import time
from urllib.parse import urlparse, urljoin
import requests
from flask import Blueprint, render_template, request, flash, redirect, url_for, session, g
from apps.core.decorators import role_required, verificar_jwt
from apps.core.config import Config
from apps.core.login_tracker import get_block_status, register_failure, register_success
from apps.usuarios.models.grupo import permissoes_do_usuario
from apps.usuarios.models.usuario import (
    buscar_usuario_por_auth, criar_usuario, listar_tenants, para_sessao,
    criar_tenant, listar_usuarios_do_tenant, atualizar_usuario, buscar_usuario_do_tenant
)
from apps.core.conexao_supabase import get_supabase_client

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
from flask_limiter.util import get_remote_address
from apps.core.limiter import limiter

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


def _chaves_de_login(email):
    """Chaves para o bloqueio de login: o IP e, quando informado, o e-mail.

    O bloqueio por IP contenha o ataque vindo de uma origem; o bloqueio por
    e-mail contém a força bruta distribuída contra uma conta específica (IPs
    rotativos). Só com o IP, trocar de origem burla o limite. O e-mail é
    normalizado para que variações de caixa/espaço não criem contadores novos.
    """
    chaves = [f"ip:{get_remote_address()}"]
    email = email.strip().lower()
    if email:
        chaves.append(f"email:{email}")
    return chaves


def _registrar_falhas(chaves):
    for chave in chaves:
        register_failure(chave)


def _registrar_sucesso(chaves):
    for chave in chaves:
        register_success(chave)


@auth_bp.route('/login', methods=['GET', 'POST'])
@limiter.limit("30 per minute", methods=["POST"])  # por IP (pode ser a equipe toda); por conta quem limita é o login_tracker
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        chaves = _chaves_de_login(email)

        for chave in chaves:
            block_status = get_block_status(chave)
            if block_status["blocked"]:
                flash(f"Muitas tentativas de login. Tente novamente em {block_status['remaining_minutes']} minutos.", "warning")
                return render_template('auth/login.html')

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
                _registrar_falhas(chaves)
                flash("Email ou senha inválidos.", "error")
                return render_template('auth/login.html')

            auth_data = resp.json()
            access_token = auth_data["access_token"]
            auth_user_id = auth_data["user"]["id"]

            jwt_payload = verificar_jwt(access_token)
            if not jwt_payload:
                _registrar_falhas(chaves)
                flash("Email ou senha inválidos.", "error")
                return render_template('auth/login.html')

            usuario = buscar_usuario_por_auth(auth_user_id)
            if not usuario:
                _registrar_falhas(chaves)
                flash("Email ou senha inválidos.", "error")
                return render_template('auth/login.html')

            if not usuario.get("ativo"):
                _registrar_falhas(chaves)
                flash("Usuário desativado. Contate o administrador.", "error")
                return render_template('auth/login.html')

            _registrar_sucesso(chaves)
            session.clear()  # evita herdar dados de outra sessão (fixação de sessão)
            session["user"] = para_sessao(usuario)
            session["user"]["permissoes"] = permissoes_do_usuario(usuario["id"], usuario["tenant_id"])
            # O token em si não vai para o cookie (que o navegador do usuário consegue ler);
            # guarda-se só a validade, que é o que o app confere.
            session["token_exp"] = jwt_payload["exp"]
            session["revalidado_em"] = time.time()
            session.permanent = True

            next_url = request.args.get('next')
            if next_url and is_safe_url(next_url):
                return redirect(next_url)
            return redirect(url_for('painel.dashboard'))

        except requests.RequestException as e:
            # queda do serviço de login não é tentativa errada do usuário: não conta para o bloqueio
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
            return redirect(url_for('painel.dashboard'))

        except Exception:
            flash("Erro ao criar tenant.", "error")
            return render_template('auth/register.html')

    return render_template('auth/register.html')


def _papeis_gerenciaveis(ator):
    """Papéis que o ator pode dar e mexer: o admin não toca em admin/superadmin (evita escalar privilégio ou derrubar um par)."""
    return {'rh', 'gestor', 'aprovador'} | ({'admin'} if ator.get("papel") == "superadmin" else set())


def _alvo_usuario(id):
    """(tenant_id, usuário alvo) ou (tenant_id, None) se não existe, é o próprio ator ou o ator não pode mexer nele."""
    ator = g.usuario
    tenant_id = request.form.get("tenant_id") if ator.get("papel") == "superadmin" and request.form.get("tenant_id") else ator.get("tenant_id")
    alvo = buscar_usuario_do_tenant(str(id), tenant_id)
    if not alvo or alvo["id"] == ator.get("id") or alvo.get("papel") not in _papeis_gerenciaveis(ator):
        return tenant_id, None
    return tenant_id, alvo


@auth_bp.route('/usuarios/<uuid:id>/editar', methods=['POST'])
@role_required('admin', 'superadmin')
def usuario_editar(id):
    tenant_id, alvo = _alvo_usuario(id)
    nome = request.form.get('nome', '').strip()
    papel = request.form.get('papel', '')
    if not alvo:
        flash("Usuário não encontrado ou sem permissão para alterá-lo.", "error")
    elif not nome or len(nome) > 120 or papel not in _papeis_gerenciaveis(g.usuario):
        flash("Informe um nome (até 120 letras) e um papel válido.", "warning")
    else:
        atualizar_usuario(alvo["id"], tenant_id, {"nome": nome, "papel": papel})
        flash("Usuário atualizado. Mudança de papel vale em até 5 minutos.", "success")
    return redirect(url_for('auth.gerenciar_usuarios', tenant_id=tenant_id))


@auth_bp.route('/usuarios/<uuid:id>/<any(desativar,reativar):acao>', methods=['POST'])
@role_required('admin', 'superadmin')
def usuario_ativar(id, acao):
    tenant_id, alvo = _alvo_usuario(id)
    if not alvo:
        flash("Usuário não encontrado ou sem permissão para alterá-lo.", "error")
    else:
        atualizar_usuario(alvo["id"], tenant_id, {"ativo": acao == "reativar"})
        flash("Acesso reativado." if acao == "reativar" else "Acesso desativado. Vale no próximo login ou em até 5 minutos.", "success")
    return redirect(url_for('auth.gerenciar_usuarios', tenant_id=tenant_id))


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
    return render_template('auth/usuarios.html', usuarios=usuarios, tenants=tenants, tenant_id=tenant_id,
                           editaveis=sorted(_papeis_gerenciaveis(usuario)))
