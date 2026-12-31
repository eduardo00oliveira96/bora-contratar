from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from apps.colaboradores.models.colaborador import RH, get_colaborador, pode_ver
from apps.pdi.models.pdi import (
    META_ROTULO, STATUS_ROTULO, abrir, adicionar_meta, atrasada, criar, editar, encerrar, listar, mudar_status_meta,
    remover_meta,
)
from apps.core.decorators import role_required

pdi_bp = Blueprint('pdi', __name__, url_prefix='/pdi')
PARTICIPANTES = ('colaborador', 'gestor', *RH)


def _abrir_ou_404(id):
    achou = abrir(str(id), g.usuario)
    if not achou:
        abort(404)  # 404 também para quem não participa: não confirma que o id existe
    return achou


def _volta(id):
    return redirect(url_for('pdi.detalhe', id=id))


@pdi_bp.route('/')
@role_required(*PARTICIPANTES)
def listar_pdis():
    return render_template('pdi/lista.html', pdis=listar(g.usuario), rotulos=STATUS_ROTULO)


@pdi_bp.route('/novo/<uuid:colaborador_id>', methods=['GET', 'POST'])
@role_required('gestor', *RH)
def novo(colaborador_id):
    colab = get_colaborador(str(colaborador_id))
    if not colab or not pode_ver(colab, g.usuario):
        abort(404)
    if request.method == 'POST':
        try:
            p = criar(colab, g.usuario, request.form)
        except ValueError as e:
            flash(str(e), "warning")
            return render_template('pdi/novo.html', colab=colab, dados=request.form)
        flash("PDI criado. Agora adicione as metas.", "success")
        return _volta(p["id"])
    return render_template('pdi/novo.html', colab=colab, dados={})


@pdi_bp.route('/<uuid:id>')
@role_required(*PARTICIPANTES)
def detalhe(id):
    pdi, colab, papel = _abrir_ou_404(id)
    return render_template('pdi/detalhe.html', pdi=pdi, colab=colab, papel=papel, rotulos=STATUS_ROTULO, metas_rotulo=META_ROTULO, atrasada=atrasada)


def _acao(id, quem, fazer, mensagem=None):
    """Mesma forma para todas: abre, confere o papel, executa, erro vira aviso."""
    pdi, colab, papel = _abrir_ou_404(id)
    if papel not in quem:
        abort(404)
    try:
        fazer(pdi)
        if mensagem:
            flash(mensagem, "success")
    except ValueError as e:
        flash(str(e), "warning")
    return _volta(id)


@pdi_bp.route('/<uuid:id>/editar', methods=['POST'])
@role_required(*PARTICIPANTES)
def editar_pdi(id):
    return _acao(id, ('gestor',), lambda p: editar(p, request.form), "PDI atualizado.")


@pdi_bp.route('/<uuid:id>/encerrar', methods=['POST'])
@role_required(*PARTICIPANTES)
def encerrar_pdi(id):
    concluido = request.form.get('resultado') == 'concluido'
    return _acao(id, ('gestor',), lambda p: encerrar(p, concluido), "PDI concluído." if concluido else "PDI cancelado.")


@pdi_bp.route('/<uuid:id>/metas', methods=['POST'])
@role_required(*PARTICIPANTES)
def meta_nova(id):
    return _acao(id, ('gestor', 'colaborador'), lambda p: adicionar_meta(p, g.usuario["id"], request.form))


@pdi_bp.route('/<uuid:id>/metas/<uuid:meta_id>/situacao', methods=['POST'])
@role_required(*PARTICIPANTES)
def meta_situacao(id, meta_id):
    return _acao(id, ('gestor', 'colaborador'), lambda p: mudar_status_meta(p, str(meta_id), request.form.get('status')))


@pdi_bp.route('/<uuid:id>/metas/<uuid:meta_id>/remover', methods=['POST'])
@role_required(*PARTICIPANTES)
def meta_remover(id, meta_id):
    return _acao(id, ('gestor',), lambda p: remover_meta(p, str(meta_id)))
