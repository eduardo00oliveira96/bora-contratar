from werkzeug.datastructures import MultiDict
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from apps.colaboradores.models.colaborador import RH
from apps.pesquisas.models.pesquisa import (
    ESCALA, PARTICIPANTES, TIPO_ROTULO, adicionar_pergunta, aberta_para, atualizar_publico, criar_pesquisa, encerrar, excluir,
    get_pesquisa, listar_areas, listar_com_andamento, pendentes, perguntas, publicar, remover_pergunta, resultados, responder,
    validar_respostas,
)
from apps.core.permissoes import tem
from apps.core.decorators import role_required

pesquisa_bp = Blueprint('pesquisa', __name__, url_prefix='/pesquisas')


def _do_rh(id):
    p = get_pesquisa(str(id))
    if not p:
        abort(404)
    return p


@pesquisa_bp.route('/')
@role_required(*PARTICIPANTES)
def inicio():
    rh = g.usuario["papel"] in RH or tem(g.usuario, "pesquisas.gerenciar")
    return render_template('pesquisa/inicio.html', rh=rh, pendentes=pendentes(g.usuario),
                           pesquisas=listar_com_andamento() if rh else [])


@pesquisa_bp.route('/nova', methods=['GET', 'POST'])
@role_required(*RH)
def nova():
    if request.method == 'POST':
        try:
            p = criar_pesquisa(g.usuario, request.form)
        except ValueError as e:
            flash(str(e), "warning")
            return render_template('pesquisa/nova.html', dados=request.form, areas=listar_areas())
        flash("Pesquisa criada como rascunho. Revise as perguntas e publique.", "success")
        return redirect(url_for('pesquisa.editar', id=p["id"]))
    return render_template('pesquisa/nova.html', dados=MultiDict(), areas=listar_areas())


@pesquisa_bp.route('/<uuid:id>/editar')
@role_required(*RH)
def editar(id):
    p = _do_rh(id)
    if p["status"] != "rascunho":
        return redirect(url_for('pesquisa.ver_resultados', id=id))
    return render_template('pesquisa/editar.html', p=p, perguntas=perguntas(p["id"]), tipos=TIPO_ROTULO, dados={}, areas=listar_areas())


@pesquisa_bp.route('/<uuid:id>/publico', methods=['POST'])
@role_required(*RH)
def publico_salvar(id):
    return _acao(id, lambda p: atualizar_publico(p, request.form), "Público atualizado.")


@pesquisa_bp.route('/<uuid:id>/perguntas', methods=['POST'])
@role_required(*RH)
def pergunta_nova(id):
    p = _do_rh(id)
    try:
        adicionar_pergunta(p, request.form)
    except ValueError as e:
        flash(str(e), "warning")
        return render_template('pesquisa/editar.html', p=p, perguntas=perguntas(p["id"]), tipos=TIPO_ROTULO, dados=request.form, areas=listar_areas())
    return redirect(url_for('pesquisa.editar', id=id))


@pesquisa_bp.route('/<uuid:id>/perguntas/<uuid:pergunta_id>/remover', methods=['POST'])
@role_required(*RH)
def pergunta_remover(id, pergunta_id):
    remover_pergunta(_do_rh(id), str(pergunta_id))
    return redirect(url_for('pesquisa.editar', id=id))


def _acao(id, funcao, ok):
    p = _do_rh(id)
    try:
        funcao(p)
        flash(ok, "success")
    except ValueError as e:
        flash(str(e), "warning")
    return redirect(url_for('pesquisa.editar', id=id))


@pesquisa_bp.route('/<uuid:id>/publicar', methods=['POST'])
@role_required(*RH)
def publicar_pesquisa(id):
    return _acao(id, publicar, "Pesquisa publicada. Todos já podem responder.")


@pesquisa_bp.route('/<uuid:id>/encerrar', methods=['POST'])
@role_required(*RH)
def encerrar_pesquisa(id):
    return _acao(id, encerrar, "Pesquisa encerrada.")


@pesquisa_bp.route('/<uuid:id>/excluir', methods=['POST'])
@role_required(*RH)
def excluir_pesquisa(id):
    excluir(_do_rh(id))
    flash("Pesquisa excluída com todas as respostas.", "success")
    return redirect(url_for('pesquisa.inicio'))


@pesquisa_bp.route('/<uuid:id>/resultados')
@role_required(*RH)
def ver_resultados(id):
    p = _do_rh(id)
    if p["status"] == "rascunho":
        return redirect(url_for('pesquisa.editar', id=id))
    return render_template('pesquisa/resultados.html', p=p, r=resultados(p))


@pesquisa_bp.route('/<uuid:id>/responder', methods=['GET', 'POST'])
@role_required(*PARTICIPANTES)
def responder_pesquisa(id):
    p = get_pesquisa(str(id))
    if not p:
        abort(404)
    if not aberta_para(p, g.usuario):
        flash("Esta pesquisa não está disponível para você (encerrada, fora do prazo ou já respondida).", "warning")
        return redirect(url_for('pesquisa.inicio'))
    qs = perguntas(p["id"])
    if request.method == 'POST':
        try:
            responder(p, g.usuario, request.form)
        except ValueError as e:
            flash(str(e), "warning")
            return render_template('pesquisa/responder.html', p=p, perguntas=qs, escala=ESCALA, dados=request.form)
        flash("Resposta enviada de forma anônima. Obrigado!", "success")
        return redirect(url_for('pesquisa.inicio'))
    return render_template('pesquisa/responder.html', p=p, perguntas=qs, escala=ESCALA, dados={})
