from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from apps.colaboradores.models.colaborador import RH, get_colaborador, pode_ver
from apps.reunioes.models.reuniao import (
    RESPONSAVEIS, STATUS_ROTULO, abrir, adicionar_acao, agendar, alternar_acao, cancelar, concluir, listar, reagendar,
    remover_acao, salvar_pauta,
)
from apps.pdi.models.pdi import ativo_do_colaborador
from apps.core.decorators import role_required

reuniao_bp = Blueprint('reuniao', __name__, url_prefix='/reunioes')
PARTICIPANTES = ('colaborador', 'gestor', *RH)


def _abrir_ou_404(id):
    achou = abrir(str(id), g.usuario)
    if not achou:
        abort(404)  # 404 também para quem não participa: não confirma que o id existe
    return achou


def _volta(id):
    return redirect(url_for('reuniao.detalhe', id=id))


@reuniao_bp.route('/')
@role_required(*PARTICIPANTES)
def listar_reunioes():
    return render_template('reuniao/lista.html', reunioes=listar(g.usuario), rotulos=STATUS_ROTULO)


@reuniao_bp.route('/nova/<uuid:colaborador_id>', methods=['GET', 'POST'])
@role_required('gestor', *RH)
def nova(colaborador_id):
    colab = get_colaborador(str(colaborador_id))
    if not colab or not pode_ver(colab, g.usuario):
        abort(404)
    if request.method == 'POST':
        try:
            r = agendar(colab, g.usuario, request.form)
        except ValueError as e:
            flash(str(e), "warning")
            return render_template('reuniao/nova.html', colab=colab, dados=request.form)
        flash("1:1 agendado.", "success")
        return _volta(r["id"])
    return render_template('reuniao/nova.html', colab=colab, dados={})


@reuniao_bp.route('/<uuid:id>')
@role_required(*PARTICIPANTES)
def detalhe(id):
    r, colab, papel = _abrir_ou_404(id)
    return render_template('reuniao/detalhe.html', r=r, colab=colab, papel=papel, rotulos=STATUS_ROTULO, responsaveis=RESPONSAVEIS,
                           pdi=ativo_do_colaborador(colab["id"]))


def _acao(id, quem, fazer, mensagem=None):
    """Mesma forma para todas: abre, confere o papel, executa, erro vira aviso."""
    r, colab, papel = _abrir_ou_404(id)
    if papel not in quem:
        abort(404)
    try:
        fazer(r, papel)
        if mensagem:
            flash(mensagem, "success")
    except ValueError as e:
        flash(str(e), "warning")
    return _volta(id)


@reuniao_bp.route('/<uuid:id>/pauta', methods=['POST'])
@role_required(*PARTICIPANTES)
def pauta(id):
    return _acao(id, ('gestor', 'colaborador'), lambda r, p: salvar_pauta(r, request.form.get('pauta')), "Pauta salva.")


@reuniao_bp.route('/<uuid:id>/reagendar', methods=['POST'])
@role_required(*PARTICIPANTES)
def reagendar_reuniao(id):
    return _acao(id, ('gestor',), lambda r, p: reagendar(r, request.form), "1:1 reagendado.")


@reuniao_bp.route('/<uuid:id>/concluir', methods=['POST'])
@role_required(*PARTICIPANTES)
def concluir_reuniao(id):
    return _acao(id, ('gestor',), lambda r, p: concluir(r, request.form.get('notas'), request.form.get('notas_privadas')), "1:1 registrado como realizado.")


@reuniao_bp.route('/<uuid:id>/cancelar', methods=['POST'])
@role_required(*PARTICIPANTES)
def cancelar_reuniao(id):
    return _acao(id, ('gestor',), lambda r, p: cancelar(r), "1:1 cancelado.")


@reuniao_bp.route('/<uuid:id>/acoes', methods=['POST'])
@role_required(*PARTICIPANTES)
def acao_nova(id):
    return _acao(id, ('gestor', 'colaborador'), lambda r, p: adicionar_acao(r, request.form.get('texto'), request.form.get('responsavel')))


@reuniao_bp.route('/<uuid:id>/acoes/<uuid:acao_id>/alternar', methods=['POST'])
@role_required(*PARTICIPANTES)
def acao_alternar(id, acao_id):
    return _acao(id, ('gestor', 'colaborador'), lambda r, p: alternar_acao(r, str(acao_id)))


@reuniao_bp.route('/<uuid:id>/acoes/<uuid:acao_id>/remover', methods=['POST'])
@role_required(*PARTICIPANTES)
def acao_remover(id, acao_id):
    return _acao(id, ('gestor',), lambda r, p: remover_acao(r, str(acao_id)))
