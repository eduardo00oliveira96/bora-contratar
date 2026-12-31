"""Página pública do convite: o colaborador abre o link do RH e define a própria senha."""
import logging

from flask import Blueprint, flash, redirect, render_template, request, url_for

from apps.core.conexao_supabase import get_supabase_client
from apps.colaboradores.models.colaborador import colaborador_do_convite, vincular_usuario
from apps.empresas.models.empresa import get_empresa_by_tenant_id
from apps.usuarios.models.usuario import criar_usuario
from apps.core.limiter import limiter
from apps.usuarios.routes.auth import _criar_auth_user, _remover_auth_user, validar_senha

logger = logging.getLogger(__name__)
convite_bp = Blueprint('convite', __name__, url_prefix='/convite')


@convite_bp.after_request
def cabecalhos(resp):
    """O token está na URL: nada de cache, indexação ou vazamento pelo Referer."""
    resp.headers['Cache-Control'] = 'no-store'
    resp.headers['X-Robots-Tag'] = 'noindex, nofollow'
    resp.headers['Referrer-Policy'] = 'no-referrer'
    return resp


@convite_bp.route('/<string:token>', methods=['GET', 'POST'])
@limiter.limit("10 per minute")
def aceitar(token):
    colab = colaborador_do_convite(token)
    if not colab:
        return render_template('convite/erro.html', empresa=None,
                               mensagem="Este convite expirou ou não é mais válido. Peça um novo ao RH da empresa."), 410
    empresa = get_empresa_by_tenant_id(colab["tenant_id"])

    def formulario():
        return render_template('convite/definir_senha.html', colab=colab, empresa=empresa)

    if request.method == 'POST':
        senha = request.form.get('senha', '')
        if senha != request.form.get('confirmar', ''):
            flash("As senhas não são iguais.", "error")
            return formulario()
        erros = validar_senha(senha)
        if erros:
            flash(f"Senha fraca: {', '.join(erros)}.", "error")
            return formulario()
        auth_id = _criar_auth_user(colab["email"], senha)
        if not auth_id:
            flash("Não foi possível criar o acesso. O e-mail pode já estar em uso: fale com o RH.", "error")
            return formulario()
        usuario = None
        try:
            usuario = criar_usuario({"tenant_id": colab["tenant_id"], "auth_user_id": auth_id, "nome": colab["nome"],
                                     "email": colab["email"], "papel": "colaborador"})
            vincular_usuario(colab, usuario["id"])
        except Exception:
            logger.exception("Falha ao criar o acesso do colaborador %s", colab["id"])
            if usuario:
                get_supabase_client().table("usuarios").delete().eq("id", usuario["id"]).execute()
            _remover_auth_user(auth_id)
            flash("Erro ao criar o acesso. Tente de novo.", "error")
            return formulario()
        flash("Acesso criado! Entre com o seu e-mail e a senha que você escolheu.", "success")
        return redirect(url_for('auth.login'))
    return formulario()
