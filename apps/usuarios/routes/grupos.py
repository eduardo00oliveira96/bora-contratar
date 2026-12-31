from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from apps.core.conexao_supabase import get_tenant_id
from apps.usuarios.models.grupo import buscar_grupo, criar_grupo, editar_grupo, excluir_grupo, listar_grupos
from apps.usuarios.models.usuario import listar_usuarios_do_tenant
from apps.core.decorators import proteger_blueprint
from apps.core.permissoes import CATALOGO, modulos

grupo_bp = Blueprint('grupo', __name__, url_prefix='/grupos')

# Só admin gerencia grupos: se um grupo pudesse liberar esta tela, quem estivesse nele daria poder a si mesmo.
ADMINS = ('admin', 'superadmin')
proteger_blueprint(grupo_bp, *ADMINS)


def _usuarios():
    return [u for u in listar_usuarios_do_tenant(get_tenant_id()) if u.get("ativo")]


def _form(grupo=None):
    return render_template('grupos/form.html', grupo=grupo, modulos=modulos(), usuarios=_usuarios())


def _campos():
    return (request.form.get('nome', ''), request.form.get('descricao', ''),
            request.form.getlist('permissoes'), request.form.getlist('usuarios'))


@grupo_bp.route('/')
def listar():
    rotulos = {p.chave: p.rotulo for p in CATALOGO}
    return render_template('grupos/lista.html', grupos=listar_grupos(), rotulos=rotulos)


@grupo_bp.route('/novo', methods=['GET', 'POST'])
def novo():
    if request.method == 'POST':
        if criar_grupo(*_campos()):
            flash("Grupo criado.", "success")
            return redirect(url_for('grupo.listar'))
        flash("Informe um nome que ainda não exista.", "warning")
    return _form()


@grupo_bp.route('/<uuid:id>/editar', methods=['GET', 'POST'])
def editar(id):
    grupo = buscar_grupo(id)
    if not grupo:
        abort(404)
    if request.method == 'POST':
        if editar_grupo(id, *_campos()):
            flash("Grupo atualizado. Vale para os usuários em até 5 minutos.", "success")
            return redirect(url_for('grupo.listar'))
        flash("Informe um nome que não seja de outro grupo.", "warning")
    return _form(grupo)


@grupo_bp.route('/<uuid:id>/excluir', methods=['POST'])
def excluir(id):
    if not buscar_grupo(id):
        abort(404)
    excluir_grupo(id)
    flash("Grupo excluído.", "success")
    return redirect(url_for('grupo.listar'))
