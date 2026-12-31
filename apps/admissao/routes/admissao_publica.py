"""Página pública da admissão: o candidato abre o link do RH, confirma o CPF e envia dados e documentos."""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from apps.admissao.models.admissao import (
    AVISO_VERSAO, EDITAVEL, MAX_TENTATIVAS, RETENCAO_DIAS, bloqueada, dados_do_candidato, get_admissao_publica,
    get_documentos, link_valido, notificar_envio, obter_por_token, registrar_ciencia, salvar, verificar_cpf,
)
from apps.empresas.models.empresa import get_empresa_by_tenant_id
from apps.core.limiter import limiter

admissao_publica_bp = Blueprint('admissao_publica', __name__, url_prefix='/admissao')


@admissao_publica_bp.after_request
def cabecalhos(resp):
    """Dados pessoais: nada de cache, indexação ou token vazando no Referer."""
    resp.headers['Cache-Control'] = 'no-store'
    resp.headers['X-Robots-Tag'] = 'noindex, nofollow'
    resp.headers['Referrer-Policy'] = 'no-referrer'
    return resp


def _erro(mensagem, empresa=None, status=410):
    return render_template('admissao/erro.html', mensagem=mensagem, empresa=empresa), status


def _admissao_da_sessao():
    """Admissão do link aberto neste navegador, se ainda valer; senão None."""
    aid = session.get("admissao_id")
    adm = get_admissao_publica(aid) if aid else None
    # O token da sessão tem de ser o atual: reenviar o link derruba quem já tinha aberto o antigo
    return adm if link_valido(adm) and adm["token_hash"] == session.get("admissao_th") else None


def _liberada(adm):
    return session.get("admissao_cpf_ok") == adm["id"]


@admissao_publica_bp.route('/<string:token>')
@limiter.limit("30 per minute")
def abrir(token):
    adm = obter_por_token(token)
    if not link_valido(adm):
        return _erro("Este link expirou ou não é mais válido. Peça um novo link ao RH da empresa.")
    # O token sai da URL: daqui em diante só o cookie de sessão identifica a admissão
    session.pop("admissao_cpf_ok", None)
    session["admissao_id"] = adm["id"]
    session["admissao_th"] = adm["token_hash"]
    return redirect(url_for('admissao_publica.verificar'))


@admissao_publica_bp.route('/verificar', methods=['GET', 'POST'])
@limiter.limit("10 per minute", methods=["POST"])
def verificar():
    adm = _admissao_da_sessao()
    if not adm:
        return _erro("Este link expirou ou não é mais válido. Peça um novo link ao RH da empresa.")
    empresa = get_empresa_by_tenant_id(adm["tenant_id"])
    if bloqueada(adm):
        return _erro("Muitas tentativas com CPF incorreto. Peça um novo link ao RH da empresa.", empresa, 403)
    if request.method == 'POST':
        if verificar_cpf(adm, request.form.get('cpf')):
            session["admissao_cpf_ok"] = adm["id"]
            return redirect(url_for('admissao_publica.formulario'))
        restantes = MAX_TENTATIVAS - adm["tentativas"] - 1
        flash(f"CPF não confere. Restam {restantes} tentativa(s)." if restantes > 0 else "CPF não confere.", "error")
        if restantes <= 0:
            return redirect(url_for('admissao_publica.verificar'))
    return render_template('admissao/verificar.html', empresa=empresa)


@admissao_publica_bp.route('/formulario', methods=['GET', 'POST'])
@limiter.limit("30 per minute", methods=["POST"])
def formulario():
    adm = _admissao_da_sessao()
    if not adm:
        return _erro("Este link expirou ou não é mais válido. Peça um novo link ao RH da empresa.")
    if bloqueada(adm) or not _liberada(adm):
        return redirect(url_for('admissao_publica.verificar'))
    empresa = get_empresa_by_tenant_id(adm["tenant_id"])
    candidato = dados_do_candidato(adm)
    if adm["status"] not in EDITAVEL:
        return render_template('admissao/enviado.html', empresa=empresa, candidato=candidato, adm=adm)

    erros, valores = {}, dict(adm["respostas"] or {})
    if request.method == 'POST':
        finalizar = request.form.get('acao') == 'enviar'
        precisa_ciencia = adm.get("aviso_versao") != AVISO_VERSAO
        if precisa_ciencia and not request.form.get('ciente'):
            flash("Leia o aviso de privacidade e marque que está ciente para continuar.", "error")
            valores = {c["id"]: request.form.get("c_" + c["id"], "") for c in adm["campos"]}
        else:
            erros = salvar(adm, request.form, request.files, finalizar)
            if not erros:
                if precisa_ciencia:
                    registrar_ciencia(adm)
                if finalizar:
                    notificar_envio(adm)
                else:
                    flash("Rascunho salvo. Você pode voltar a este link até o prazo.", "success")
                return redirect(url_for('admissao_publica.formulario'))
            valores = {c["id"]: request.form.get("c_" + c["id"], "") for c in adm["campos"]}
            flash("Corrija os campos destacados.", "error")

    docs = {d["campo_id"]: d for d in get_documentos(adm["id"], adm["tenant_id"])}
    return render_template('admissao/formulario.html', adm=adm, empresa=empresa, candidato=candidato, erros=erros,
                           valores=valores, docs=docs, retencao_dias=RETENCAO_DIAS, aviso_versao=AVISO_VERSAO)
