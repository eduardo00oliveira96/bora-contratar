from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from apps.colaboradores.models.colaborador import RH
from apps.feedback.models.feedback import (
    NOTA_ROTULO, TIPO_ROTULO, abrir_avaliacao, avaliacoes_do_ciclo, criar_ciclo, editar_ciclo, encerrar_ciclo, enviadas_do_ciclo,
    enviar, excluir_ciclo, get_ciclo, listar_ciclos, pendentes, resultado, resultados,
)
from apps.core.permissoes import tem
from apps.core.decorators import role_required

feedback_bp = Blueprint('feedback', __name__, url_prefix='/feedback')
PARTICIPANTES = ('colaborador', 'gestor', *RH)


@feedback_bp.route('/')
@role_required(*PARTICIPANTES)
def inicio():
    rh = g.usuario["papel"] in RH or tem(g.usuario, "feedback.gerenciar")
    return render_template('feedback/inicio.html', ciclos=listar_ciclos() if rh else [], pendentes=pendentes(g.usuario),
                           resultados=resultados(g.usuario), rh=rh, tipos=TIPO_ROTULO)


@feedback_bp.route('/ciclos/novo', methods=['GET', 'POST'])
@role_required(*RH)
def ciclo_novo():
    if request.method == 'POST':
        try:
            c = criar_ciclo(g.usuario, request.form)
        except ValueError as e:
            flash(str(e), "warning")
            return render_template('feedback/ciclo_novo.html', dados=request.form)
        flash("Ciclo aberto. Cada pessoa já tem as suas avaliações em Feedback.", "success")
        return redirect(url_for('feedback.ciclo_detalhe', id=c["id"]))
    return render_template('feedback/ciclo_novo.html', dados={})


@feedback_bp.route('/ciclos/<uuid:id>')
@role_required(*RH)
def ciclo_detalhe(id):
    ciclo = get_ciclo(str(id))
    if not ciclo:
        abort(404)
    return render_template('feedback/ciclo_detalhe.html', ciclo=ciclo, quadro=avaliacoes_do_ciclo(str(id)),
                           pode_excluir=ciclo['status'] == 'aberto' and not enviadas_do_ciclo(str(id)))


@feedback_bp.route('/ciclos/<uuid:id>/editar', methods=['GET', 'POST'])
@role_required(*RH)
def ciclo_editar(id):
    ciclo = get_ciclo(str(id))
    if not ciclo:
        abort(404)
    if request.method == 'POST':
        try:
            editar_ciclo(ciclo, request.form)
        except ValueError as e:
            flash(str(e), "warning")
            return render_template('feedback/ciclo_novo.html', dados=request.form, ciclo=ciclo)
        flash("Ciclo atualizado.", "success")
        return redirect(url_for('feedback.ciclo_detalhe', id=id))
    return render_template('feedback/ciclo_novo.html', dados=ciclo, ciclo=ciclo)


@feedback_bp.route('/ciclos/<uuid:id>/excluir', methods=['POST'])
@role_required(*RH)
def ciclo_excluir(id):
    ciclo = get_ciclo(str(id))
    if not ciclo:
        abort(404)
    try:
        excluir_ciclo(ciclo)
    except ValueError as e:
        flash(str(e), "warning")
        return redirect(url_for('feedback.ciclo_detalhe', id=id))
    flash("Ciclo excluído.", "success")
    return redirect(url_for('feedback.inicio'))


@feedback_bp.route('/ciclos/<uuid:id>/encerrar', methods=['POST'])
@role_required(*RH)
def ciclo_encerrar(id):
    ciclo = get_ciclo(str(id))
    if not ciclo:
        abort(404)
    try:
        encerrar_ciclo(ciclo)
        flash("Ciclo encerrado. Os resultados foram liberados.", "success")
    except ValueError as e:
        flash(str(e), "warning")
    return redirect(url_for('feedback.ciclo_detalhe', id=id))


@feedback_bp.route('/avaliacao/<uuid:id>', methods=['GET', 'POST'])
@role_required(*PARTICIPANTES)
def avaliar(id):
    achou = abrir_avaliacao(str(id), g.usuario)
    if not achou:
        abort(404)  # só o avaliador abre; 404 para os demais
    av, ciclo, colab = achou
    if request.method == 'POST':
        try:
            enviar(av, ciclo, request.form)
        except ValueError as e:
            flash(str(e), "warning")
            return render_template('feedback/avaliar.html', av=av, ciclo=ciclo, colab=colab, dados=request.form, notas=NOTA_ROTULO, tipos=TIPO_ROTULO)
        flash("Avaliação enviada. Obrigado!", "success")
        if av["tipo"] == "gestor":  # agora o gestor já pode ler a autoavaliação dessa pessoa
            return redirect(url_for('feedback.ver_resultado', ciclo_id=ciclo["id"], colaborador_id=colab["id"]))
        return redirect(url_for('feedback.inicio'))
    return render_template('feedback/avaliar.html', av=av, ciclo=ciclo, colab=colab, dados={}, notas=NOTA_ROTULO, tipos=TIPO_ROTULO)


@feedback_bp.route('/resultado/<uuid:ciclo_id>/<uuid:colaborador_id>')
@role_required(*PARTICIPANTES)
def ver_resultado(ciclo_id, colaborador_id):
    achou = resultado(str(ciclo_id), str(colaborador_id), g.usuario)
    if not achou:
        abort(404)
    ciclo, colab, auto, gestor = achou
    return render_template('feedback/resultado.html', ciclo=ciclo, colab=colab, avaliacoes=[("auto", auto), ("gestor", gestor)],
                           notas=NOTA_ROTULO, tipos=TIPO_ROTULO)
