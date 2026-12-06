import json

from flask import Blueprint, Response, abort, flash, g, redirect, render_template, request, url_for

from models.admissao import (
    STATUS_ROTULO, cancelar, concluir, dados_do_candidato, enviar_ao_candidato, get_admissao,
    exportar_admissao, excluir_admissao, get_documento, get_documentos, iniciar_admissao, listar_admissoes_com_candidato, pedir_ajustes, reenviar_admissao,
    registrar_acesso, revisar_documento,
)
from models.admissao_modelo import (
    CAMPOS_PRONTOS, TIPOS, arquivar_modelo, atualizar_modelo, campos_padrao, criar_modelo, get_modelo,
    listar_modelos, uso_do_modelo,
)
from models.colaborador import do_candidatura
from services.upload_documento import url_assinada
from src.decorators import role_required

admissao_bp = Blueprint('admissao', __name__)

RH = ('admin', 'rh', 'superadmin')


def _form_modelo(modelo, campos):
    return render_template('admin/admissao_modelo_form.html', modelo=modelo, campos=campos,
                           tipos=TIPOS, prontos=CAMPOS_PRONTOS)


def _campos_do_post():
    try:
        campos = json.loads(request.form.get('campos') or '[]')
    except ValueError:
        campos = []
    return campos if isinstance(campos, list) else []


@admissao_bp.route('/modelos')
@role_required(*RH)
def modelos_listar():
    modelos = listar_modelos()
    for m in modelos:
        m["em_uso"] = uso_do_modelo(m["id"])
    return render_template('admin/admissao_modelos.html', modelos=modelos)


@admissao_bp.route('/modelos/novo', methods=['GET', 'POST'])
@role_required(*RH)
def modelos_novo():
    if request.method == 'POST':
        campos = _campos_do_post()
        try:
            criar_modelo(request.form.get('nome'), campos)
        except ValueError as e:
            flash(str(e), "warning")
            return _form_modelo(None, campos)
        flash("Formulário criado!", "success")
        return redirect(url_for('admissao.modelos_listar'))
    return _form_modelo(None, [])


@admissao_bp.route('/modelos/padrao', methods=['POST'])
@role_required(*RH)
def modelos_padrao():
    criar_modelo("Documentação padrão", campos_padrao())
    flash("Formulário padrão criado. Ajuste os campos como precisar.", "success")
    return redirect(url_for('admissao.modelos_listar'))


@admissao_bp.route('/modelos/<uuid:id>/editar', methods=['GET', 'POST'])
@role_required(*RH)
def modelos_editar(id):
    modelo = get_modelo(str(id))
    if not modelo:
        flash("Formulário não encontrado.", "error")
        return redirect(url_for('admissao.modelos_listar'))
    if request.method == 'POST':
        campos = _campos_do_post()
        try:
            atualizar_modelo(str(id), request.form.get('nome'), campos)
        except ValueError as e:
            flash(str(e), "warning")
            return _form_modelo(modelo, campos)
        flash("Formulário atualizado. Admissões já enviadas continuam com a versão anterior.", "success")
        return redirect(url_for('admissao.modelos_listar'))
    return _form_modelo(modelo, modelo["campos"])


@admissao_bp.route('/modelos/<uuid:id>/arquivar', methods=['POST'])
@role_required(*RH)
def modelos_arquivar(id):
    try:
        arquivar_modelo(str(id))
        flash("Formulário arquivado.", "info")
    except ValueError as e:
        flash(str(e), "warning")
    return redirect(url_for('admissao.modelos_listar'))


# ---------- Admissões em andamento ----------

def _admissao_ou_404(id):
    adm = get_admissao(str(id))
    if not adm:
        abort(404)
    return adm


def _mostrar_link(adm, token, enviado):
    link = url_for('admissao_publica.abrir', token=token, _external=True)
    return render_template('admin/admissao_link.html', adm=adm, link=link, enviado=enviado,
                           candidato=dados_do_candidato(adm))


@admissao_bp.route('/')
@role_required(*RH)
def listar():
    return render_template('admin/admissoes.html', admissoes=listar_admissoes_com_candidato(), rotulos=STATUS_ROTULO)


@admissao_bp.route('/iniciar/<uuid:candidatura_id>', methods=['POST'])
@role_required(*RH)
def iniciar(candidatura_id):
    try:
        adm, token = iniciar_admissao(str(candidatura_id), g.usuario["id"], request.form.get('dias', 7, type=int))
    except ValueError as e:
        flash(str(e), "warning")
        return redirect(url_for('admin.candidato_detalhes', id=candidatura_id))
    registrar_acesso(adm["tenant_id"], adm["id"], "iniciar", g.usuario["id"])
    enviado = enviar_ao_candidato(adm, "Sua admissão está pronta para começar",
                                  "Parabéns pela contratação! Envie seus dados e documentos pelo link abaixo, dentro do prazo.", token)
    return _mostrar_link(adm, token, enviado)


@admissao_bp.route('/<uuid:id>')
@role_required(*RH)
def detalhe(id):
    adm = _admissao_ou_404(id)
    docs = {d["campo_id"]: d for d in get_documentos(adm["id"], adm["tenant_id"])}
    registrar_acesso(adm["tenant_id"], adm["id"], "ver", g.usuario["id"])
    for c in adm["campos"]:  # cada dado sensível exibido fica registrado
        if c.get("sensivel") and (adm["respostas"].get(c["id"]) or c["id"] in docs):
            registrar_acesso(adm["tenant_id"], adm["id"], "ver_sensivel", g.usuario["id"], c["id"])
    colaborador = do_candidatura(adm["candidatura_id"]) if adm["status"] == "concluida" else None
    return render_template('admin/admissao_detalhe.html', adm=adm, docs=docs, rotulos=STATUS_ROTULO,
                           candidato=dados_do_candidato(adm), colaborador=colaborador)


@admissao_bp.route('/<uuid:id>/documento/<uuid:doc_id>')
@role_required(*RH)
def documento(id, doc_id):
    adm = _admissao_ou_404(id)
    doc = get_documento(adm, str(doc_id))
    url = doc and url_assinada(doc["storage_path"], adm["tenant_id"])
    if not url:
        abort(404)
    registrar_acesso(adm["tenant_id"], adm["id"], "baixar", g.usuario["id"], doc["campo_id"])
    return redirect(url)


@admissao_bp.route('/<uuid:id>/documento/<uuid:doc_id>/revisar', methods=['POST'])
@role_required(*RH)
def documento_revisar(id, doc_id):
    adm = _admissao_ou_404(id)
    aprovar = request.form.get('acao') == 'aprovar'
    try:
        revisar_documento(adm, str(doc_id), aprovar, request.form.get('motivo'))
        registrar_acesso(adm["tenant_id"], adm["id"], "aprovar" if aprovar else "rejeitar", g.usuario["id"])
        flash("Documento aprovado." if aprovar else "Documento rejeitado.", "success")
    except ValueError as e:
        flash(str(e), "warning")
    return redirect(url_for('admissao.detalhe', id=id))


@admissao_bp.route('/<uuid:id>/ajustes', methods=['POST'])
@role_required(*RH)
def ajustes(id):
    adm = _admissao_ou_404(id)
    obs = request.form.get('observacao')
    try:
        pedir_ajustes(adm, obs)
    except ValueError as e:
        flash(str(e), "warning")
        return redirect(url_for('admissao.detalhe', id=id))
    registrar_acesso(adm["tenant_id"], adm["id"], "pedir_ajustes", g.usuario["id"])
    avisado = enviar_ao_candidato(adm, "A sua admissão precisa de ajustes",
                                  (obs or "O RH rejeitou algum documento.") + " Abra o mesmo link que você recebeu antes e corrija os itens.")
    flash("Ajustes pedidos. O candidato foi avisado por e-mail." if avisado
          else "Ajustes pedidos, mas o candidato não tem e-mail cadastrado: avise por outro canal.", "success" if avisado else "warning")
    return redirect(url_for('admissao.detalhe', id=id))


@admissao_bp.route('/<uuid:id>/concluir', methods=['POST'])
@role_required(*RH)
def concluir_admissao(id):
    adm = _admissao_ou_404(id)
    try:
        concluir(adm)
    except ValueError as e:
        flash(str(e), "warning")
        return redirect(url_for('admissao.detalhe', id=id))
    registrar_acesso(adm["tenant_id"], adm["id"], "concluir", g.usuario["id"])
    flash("Admissão concluída.", "success")
    return redirect(url_for('admissao.detalhe', id=id))


@admissao_bp.route('/<uuid:id>/reenviar', methods=['POST'])
@role_required(*RH)
def reenviar(id):
    adm = _admissao_ou_404(id)
    try:
        token = reenviar_admissao(adm["id"], request.form.get('dias', 7, type=int))
    except ValueError as e:
        flash(str(e), "warning")
        return redirect(url_for('admissao.detalhe', id=id))
    registrar_acesso(adm["tenant_id"], adm["id"], "reenviar", g.usuario["id"])
    enviado = enviar_ao_candidato(adm, "Novo link para a sua admissão",
                                  "O link anterior deixou de valer. Use o novo link para enviar seus dados e documentos.", token)
    return _mostrar_link(adm, token, enviado)


@admissao_bp.route('/<uuid:id>/cancelar', methods=['POST'])
@role_required(*RH)
def cancelar_admissao(id):
    adm = _admissao_ou_404(id)
    try:
        cancelar(adm)
        registrar_acesso(adm["tenant_id"], adm["id"], "cancelar", g.usuario["id"])
        flash("Admissão cancelada. Os dados serão apagados no prazo de retenção.", "info")
    except ValueError as e:
        flash(str(e), "warning")
    return redirect(url_for('admissao.detalhe', id=id))


@admissao_bp.route('/<uuid:id>/exportar')
@role_required(*RH)
def exportar(id):
    adm = _admissao_ou_404(id)
    registrar_acesso(adm["tenant_id"], adm["id"], "exportar", g.usuario["id"])
    return Response(json.dumps(exportar_admissao(adm), ensure_ascii=False, indent=2), mimetype='application/json',
                    headers={'Content-Disposition': f'attachment; filename=admissao-{adm["id"]}.json'})


@admissao_bp.route('/<uuid:id>/excluir', methods=['POST'])
@role_required(*RH)
def excluir(id):
    adm = _admissao_ou_404(id)
    excluir_admissao(adm, g.usuario["id"])
    flash("Dados da admissão apagados, com os documentos.", "success")
    return redirect(url_for('admissao.listar'))
