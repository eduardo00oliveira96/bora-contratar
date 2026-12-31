from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from apps.espaco.services.upload_mural import MAX_ARQUIVOS, url_assinada

from apps.colaboradores.models.colaborador import RH
from apps.espaco.models.mural import (
    LEITORES, TIPOS, alternar_curtida, alternar_fixado, anexar, arquivar_post, arquivos_do_post, atualizar_post, comentar,
    confirmar_leitura, criar_post, get_arquivo, get_post, remover_arquivo, remover_comentario, responder_presenca, votar,
)
from apps.core.decorators import role_required

mural_bp = Blueprint('mural', __name__, url_prefix='/mural')


def _post_ou_404(id):
    p = get_post(str(id))
    if not p or p["status"] != "publicado":
        abort(404)
    return p


def _volta(post_id=None):
    return redirect(url_for('espaco.inicio', _anchor=f"post-{post_id}" if post_id else None))


def _form(post, dados):
    return render_template('espaco/mural_form.html', post=post, dados=dados, tipos=TIPOS, max_arquivos=MAX_ARQUIVOS,
                           arquivos=arquivos_do_post(post["id"]) if post else [])


def _anexar(post):
    ok, recusados = anexar(post, request.files.getlist('arquivos'))
    if recusados:
        flash(f"{recusados} arquivo(s) não foram anexados: use PNG, JPEG, WEBP ou PDF de até 3 MB (no máximo {MAX_ARQUIVOS} por publicação).", "warning")


@mural_bp.route('/novo', methods=['GET', 'POST'])
@role_required(*RH)
def novo():
    if request.method == 'POST':
        try:
            p = criar_post(g.usuario["id"], request.form)
            _anexar(p)
        except ValueError as e:
            flash(str(e), "warning")
            return _form(None, request.form)
        flash("Publicado no mural.", "success")
        return _volta(p["id"])
    return _form(None, {})


@mural_bp.route('/<uuid:id>/editar', methods=['GET', 'POST'])
@role_required(*RH)
def editar(id):
    p = _post_ou_404(id)
    if request.method == 'POST':
        try:
            atualizar_post(str(id), request.form)
            _anexar(p)
        except ValueError as e:
            flash(str(e), "warning")
            return _form(p, request.form)
        flash("Publicação atualizada.", "success")
        return _volta(id)
    return _form(p, p)


@mural_bp.route('/<uuid:id>/arquivar', methods=['POST'])
@role_required(*RH)
def arquivar(id):
    _post_ou_404(id)
    arquivar_post(str(id))
    flash("Publicação removida do mural.", "info")
    return _volta()


@mural_bp.route('/<uuid:id>/fixar', methods=['POST'])
@role_required(*RH)
def fixar(id):
    _post_ou_404(id)
    alternar_fixado(str(id))
    return _volta(id)


@mural_bp.route('/<uuid:id>/curtir', methods=['POST'])
@role_required(*LEITORES)
def curtir(id):
    _post_ou_404(id)
    alternar_curtida(str(id), g.usuario["id"])
    return _volta(id)


@mural_bp.route('/<uuid:id>/comentar', methods=['POST'])
@role_required(*LEITORES)
def comentar_post(id):
    _post_ou_404(id)
    try:
        comentar(str(id), g.usuario["id"], request.form.get('corpo'), request.form.get('parent_id') or None)
    except ValueError as e:
        flash(str(e), "warning")
    return _volta(id)


@mural_bp.route('/<uuid:id>/comentarios/<uuid:comentario_id>/remover', methods=['POST'])
@role_required(*LEITORES)
def remover_comentario_post(id, comentario_id):
    if not remover_comentario(str(comentario_id), g.usuario):
        abort(404)
    return _volta(id)


def _interagir(id, acao, *args):
    """Voto, leitura e presença: mesma forma (post publicado, erro vira aviso, volta para o post)."""
    post = _post_ou_404(id)
    try:
        acao(post, g.usuario["id"], *args)
    except ValueError as e:
        flash(str(e), "warning")
    return _volta(id)


@mural_bp.route('/<uuid:id>/votar', methods=['POST'])
@role_required(*LEITORES)
def votar_enquete(id):
    return _interagir(id, votar, request.form.get('opcao_id'))


@mural_bp.route('/<uuid:id>/ler', methods=['POST'])
@role_required(*LEITORES)
def ler(id):
    return _interagir(id, confirmar_leitura)


@mural_bp.route('/<uuid:id>/presenca', methods=['POST'])
@role_required(*LEITORES)
def presenca(id):
    return _interagir(id, responder_presenca, request.form.get('resposta'))


@mural_bp.route('/<uuid:id>/arquivos/<uuid:arquivo_id>')
@role_required(*LEITORES)
def arquivo(id, arquivo_id):
    post = _post_ou_404(id)
    a = get_arquivo(str(id), str(arquivo_id))
    url = a and url_assinada(a["caminho"], post["tenant_id"])
    if not url:
        abort(404)
    return redirect(url)


@mural_bp.route('/<uuid:id>/arquivos/<uuid:arquivo_id>/remover', methods=['POST'])
@role_required(*RH)
def arquivo_remover(id, arquivo_id):
    _post_ou_404(id)
    a = get_arquivo(str(id), str(arquivo_id))
    if not a:
        abort(404)
    remover_arquivo(a)
    flash("Arquivo removido.", "info")
    return redirect(url_for('mural.editar', id=id))
