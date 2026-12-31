from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from apps.colaboradores.models.colaborador import (
    RH, STATUS_ROTULO, atualizar, criar_manual, desligar, get_colaborador, gestores_disponiveis,
    gerar_convite, listar_colaboradores, pode_ver, reativar,
)
from apps.reunioes.models.reuniao import STATUS_ROTULO as REUNIAO_ROTULO
from apps.reunioes.models.reuniao import listar as listar_reunioes
from apps.pdi.models.pdi import ativo_do_colaborador
from apps.core.permissoes import tem
from apps.core.decorators import role_required

colaborador_bp = Blueprint('colaborador', __name__, url_prefix='/admin/colaboradores')

LEITURA = (*RH, 'gestor')


def _colaborador_ou_404(id):
    colab = get_colaborador(str(id))
    if not colab or not pode_ver(colab, g.usuario):
        abort(404)  # 404 também para quem não é do time: não confirma que o id existe
    return colab


@colaborador_bp.route('/')
@role_required(*LEITURA)
def listar():
    status = request.args.get('status', 'ativo')
    return render_template('admin/colaboradores.html', colaboradores=listar_colaboradores(g.usuario, request.args.get('busca', ''), status),
                           status=status, busca=request.args.get('busca', ''), rotulos=STATUS_ROTULO)


@colaborador_bp.route('/novo', methods=['GET', 'POST'])
@role_required(*RH)
def novo():
    if request.method == 'POST':
        try:
            colab = criar_manual(request.form)
        except ValueError as e:
            flash(str(e), "warning")
            return render_template('admin/colaborador_form.html', gestores=gestores_disponiveis(), dados=request.form)
        flash("Colaborador cadastrado.", "success")
        return redirect(url_for('colaborador.detalhe', id=colab["id"]))
    return render_template('admin/colaborador_form.html', gestores=gestores_disponiveis(), dados={})


@colaborador_bp.route('/<uuid:id>')
@role_required(*LEITURA)
def detalhe(id):
    colab = _colaborador_ou_404(id)
    return render_template('admin/colaborador_detalhe.html', colab=colab, rotulos=STATUS_ROTULO, reunioes=listar_reunioes(g.usuario, colab["id"])[:5],
                           reuniao_rotulos=REUNIAO_ROTULO, pdi=ativo_do_colaborador(colab["id"]),
                           gestores=gestores_disponiveis() if g.usuario["papel"] in RH or tem(g.usuario, "colaboradores.gerenciar") else [])


@colaborador_bp.route('/<uuid:id>/editar', methods=['POST'])
@role_required(*RH)
def editar(id):
    _colaborador_ou_404(id)
    try:
        atualizar(str(id), request.form)
        flash("Dados atualizados.", "success")
    except ValueError as e:
        flash(str(e), "warning")
    return redirect(url_for('colaborador.detalhe', id=id))


@colaborador_bp.route('/<uuid:id>/desligar', methods=['POST'])
@role_required(*RH)
def desligar_colaborador(id):
    _colaborador_ou_404(id)
    try:
        desligar(str(id), request.form.get('data'))
        flash("Colaborador desligado.", "info")
    except ValueError as e:
        flash(str(e), "warning")
    return redirect(url_for('colaborador.detalhe', id=id))


@colaborador_bp.route('/<uuid:id>/convidar', methods=['POST'])
@role_required(*RH)
def convidar(id):
    colab = _colaborador_ou_404(id)
    try:
        token = gerar_convite(str(id), request.form.get('dias', 7, type=int))
    except ValueError as e:
        flash(str(e), "warning")
        return redirect(url_for('colaborador.detalhe', id=id))
    link = url_for('convite.aceitar', token=token, _external=True)
    from apps.core.email_service import enviar_email, montar_corpo_email
    enviar_email(colab["email"], "[Bora Contratar] Crie o seu acesso",
                 montar_corpo_email("Crie o seu acesso", "Você foi convidado para o sistema. Defina a sua senha pelo link abaixo, dentro do prazo.",
                                    colab.get("cargo") or "", link, "Criar acesso"))
    return render_template('admin/colaborador_convite.html', colab=colab, link=link)


@colaborador_bp.route('/<uuid:id>/reativar', methods=['POST'])
@role_required(*RH)
def reativar_colaborador(id):
    _colaborador_ou_404(id)
    reativar(str(id))
    flash("Colaborador reativado.", "success")
    return redirect(url_for('colaborador.detalhe', id=id))
