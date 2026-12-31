"""Recuperação de senha: o usuário pede o link pelo e-mail e define uma senha nova pela página pública."""
import html
import logging
import os

from flask import Blueprint, flash, redirect, render_template, request, url_for

from apps.empresas.models.empresa import get_empresa_by_tenant_id
from apps.usuarios.models.recuperacao import VALIDADE_MIN, encerrar, gerar_token, usuario_do_token
from apps.core.limiter import limiter
from apps.usuarios.routes.auth import _atualizar_senha_auth, validar_senha
from apps.core.email_service import enviar_email

logger = logging.getLogger(__name__)
recuperar_bp = Blueprint('recuperar', __name__, url_prefix='/recuperar')


@recuperar_bp.after_request
def cabecalhos(resp):
    """O token está na URL: nada de cache, indexação ou vazamento pelo Referer."""
    resp.headers['Cache-Control'] = 'no-store'
    resp.headers['X-Robots-Tag'] = 'noindex, nofollow'
    resp.headers['Referrer-Policy'] = 'no-referrer'
    return resp


def _link(token):
    """APP_BASE_URL fixa o domínio do link: o cabeçalho Host vem do cliente e não serve para montar link de senha."""
    base = os.getenv("APP_BASE_URL", "").rstrip("/")
    caminho = url_for('recuperar.redefinir', token=token)
    return base + caminho if base else url_for('recuperar.redefinir', token=token, _external=True)


def _corpo(nome, mensagem, link=None):
    nome, mensagem = html.escape(nome.split(' ')[0]), html.escape(mensagem)
    botao = (f'<p style="margin:20px 0"><a href="{html.escape(link, quote=True)}" style="background:#c2410c;color:#fff;padding:12px 22px;'
             f'border-radius:8px;text-decoration:none;font-weight:bold;display:inline-block">Criar nova senha</a></p>'
             f'<p style="color:#666;font-size:13px">Se o botão não abrir, copie este endereço no navegador:<br>{html.escape(link)}</p>') if link else ""
    return (f'<!DOCTYPE html><html><body style="font-family:Arial,sans-serif;background:#f4f4f4;padding:20px"><div style="max-width:560px;margin:auto;'
            f'background:#fff;border-radius:8px;padding:28px"><h2 style="margin:0 0 12px;color:#222">Olá, {nome}</h2>'
            f'<p style="color:#444;line-height:1.6">{mensagem}</p>{botao}'
            f'<p style="color:#888;font-size:12px;margin-top:24px">Bora Contratar</p></div></body></html>')


@recuperar_bp.route('/', methods=['GET', 'POST'])
@limiter.limit("5 per minute; 20 per hour", methods=["POST"])
def esqueci():
    if request.method == 'POST':
        achou = gerar_token(request.form.get('email', ''))
        if achou:
            usuario, token = achou
            enviar_email(usuario["email"], "Crie uma nova senha",
                         _corpo(usuario["nome"], f"Recebemos um pedido para criar uma nova senha no Bora Contratar. O link vale por {VALIDADE_MIN} minutos "
                                "e só pode ser usado uma vez. Se não foi você, ignore este e-mail: a sua senha continua a mesma.", _link(token)))
        # Mesma resposta com ou sem cadastro: a tela não revela quem usa o sistema
        return render_template('recuperar/esqueci.html', enviado=True, email=request.form.get('email', '').strip())
    return render_template('recuperar/esqueci.html', enviado=False, email="")


@recuperar_bp.route('/<string:token>', methods=['GET', 'POST'])
@limiter.limit("10 per minute")
def redefinir(token):
    usuario = usuario_do_token(token)
    if not usuario:
        return render_template('convite/erro.html', empresa=None,
                               mensagem="Este link expirou ou já foi usado. Peça um novo em “Esqueci minha senha”."), 410
    empresa = get_empresa_by_tenant_id(usuario["tenant_id"])

    def formulario():
        return render_template('recuperar/redefinir.html', usuario=usuario, empresa=empresa)

    if request.method == 'POST':
        senha = request.form.get('senha', '')
        if senha != request.form.get('confirmar', ''):
            flash("As senhas não são iguais.", "error")
            return formulario()
        erros = validar_senha(senha)
        if erros:
            flash(f"Senha fraca: {', '.join(erros)}.", "error")
            return formulario()
        if not _atualizar_senha_auth(usuario["auth_user_id"], senha):
            flash("Não foi possível trocar a senha agora. Tente de novo em instantes.", "error")
            return formulario()
        encerrar(usuario)
        enviar_email(usuario["email"], "Sua senha foi alterada",
                     _corpo(usuario["nome"], "A senha da sua conta no Bora Contratar acabou de ser alterada. Se não foi você, "
                            "peça outro link em “Esqueci minha senha” agora e avise o RH da sua empresa."))
        flash("Senha alterada! Entre com a nova senha.", "success")
        return redirect(url_for('auth.login'))
    return formulario()
