from flask import render_template, request, flash, redirect, url_for, session
from apps.core.json_utils import lista_de_texto
from apps.candidaturas.models.candidatura import get_candidatura_by_id, update_candidatura_status, selecionar_candidato, STATUS_SELECIONAVEIS, update_observacoes_rh
from apps.admissao.models.admissao import STATUS_ROTULO as ADMISSAO_ROTULO, get_admissao_da_candidatura
from apps.empresas.models.empresa import get_empresa_by_tenant_id
from apps.candidaturas.services.upload_curriculo import get_curriculo_url
from apps.candidaturas.models.candidato import anonimizar_candidato
from apps.core.conexao_supabase import get_tenant_id
from apps.testes.models.teste_comportamental import PERFIS, DESCRICAO as PERFIS_DESCRICAO, do_candidato, dominantes
from apps.testes.services.teste_comportamental import enviar_teste
from apps.candidaturas.routes import candidaturas_bp


STATUS_MANUAIS = ('Reprovado', 'Banco_Talentos')

@candidaturas_bp.route('/candidato/<uuid:id>', methods=['GET'])
def candidato_detalhes(id):
    candidato = get_candidatura_by_id(str(id))
    if not candidato:
        flash("Candidato não encontrado.", "error")
        return redirect(url_for('painel.dashboard'))

    fortes = lista_de_texto(candidato.get('pontos_fortes'))
    gaps = lista_de_texto(candidato.get('gaps_atencao'))
    tags = lista_de_texto(candidato.get('tags'))

    admissao = get_admissao_da_candidatura(str(id)) if candidato.get('status') == 'Contratado' else None
    tenant_id = get_tenant_id()
    modo_teste = (get_empresa_by_tenant_id(tenant_id) or {}).get("teste_comportamental", "desligado")
    teste = do_candidato(str(id), tenant_id) if modo_teste != "desligado" else None
    wa = session.get("teste_wa")
    wa_url = session.pop("teste_wa").get("url") if wa and wa.get("id") == str(id) else None
    return render_template('admin/candidato_detalhes.html', candidato=candidato, fortes=fortes, gaps=gaps, tags=tags,
                           admissao=admissao, admissao_rotulos=ADMISSAO_ROTULO, modo_teste=modo_teste, teste=teste, wa_url=wa_url,
                           perfis=PERFIS, perfis_descricao=PERFIS_DESCRICAO, dominantes=dominantes((teste or {}).get("resultado")))


@candidaturas_bp.route('/candidato/<uuid:id>/teste', methods=['POST'])
def candidato_teste_enviar(id):
    tenant_id = get_tenant_id()
    if (get_empresa_by_tenant_id(tenant_id) or {}).get("teste_comportamental", "desligado") == "desligado":
        flash("O teste comportamental está desligado nas configurações da empresa.", "warning")
        return redirect(url_for('candidaturas.candidato_detalhes', id=id))
    ok, mensagem, wa = enviar_teste(str(id), tenant_id)
    flash(("Teste enviado: " if ok else "Não foi possível enviar: ") + mensagem + ".", "success" if ok else "error")
    if wa:
        session["teste_wa"] = {"id": str(id), "url": wa}  # o link do WhatsApp só existe agora (o token não fica guardado)
    return redirect(url_for('candidaturas.candidato_detalhes', id=id))


@candidaturas_bp.route('/candidato/<uuid:id>/anonimizar', methods=['POST'])
def candidato_anonimizar(id):
    if request.form.get('confirmar') != 'sim':
        flash("Marque a confirmação para apagar os dados do candidato.", "warning")
        return redirect(url_for('candidaturas.candidato_detalhes', id=id))
    ok, mensagem = anonimizar_candidato(str(id))
    flash(mensagem, "success" if ok else "error")
    return redirect(url_for('candidaturas.candidato_detalhes', id=id))


@candidaturas_bp.route('/candidato/<uuid:id>/selecionar', methods=['POST'])
def candidato_selecionar(id):
    candidato = get_candidatura_by_id(str(id))
    if not candidato:
        flash("Candidatura não encontrada.", "error")
        return redirect(url_for('painel.dashboard'))

    if candidato.get("status") not in STATUS_SELECIONAVEIS:
        flash(f"Este candidato está em '{candidato.get('status')}' e não pode ser selecionado agora.", "warning")
        return redirect(url_for('candidaturas.candidato_detalhes', id=id))

    selecionar_candidato(str(id))
    flash(f"Candidato {candidato.get('nome', '')} selecionado! Configure o pipeline de entrevistas.", "success")
    return redirect(url_for('entrevista.pipeline', id=candidato.get('vaga_id')))


@candidaturas_bp.route('/candidato/<uuid:id>/status', methods=['POST'])
def candidato_status(id):
    # Só os dois status que os botões da tela enviam ("Banco de Talentos" é o nome antigo de Banco_Talentos)
    status = {"Banco de Talentos": "Banco_Talentos"}.get(request.form.get('status'), request.form.get('status'))
    candidato = get_candidatura_by_id(str(id))
    if status in STATUS_MANUAIS and candidato and candidato.get('status') != 'Contratado':
        update_candidatura_status(str(id), status)
        flash(f"Status atualizado para: {status}", "success")
        return redirect(url_for('candidaturas.candidato_detalhes', id=id))
    return redirect(url_for('painel.dashboard'))


@candidaturas_bp.route('/candidato/<uuid:id>/curriculo')
def download_cv(id):
    candidato = get_candidatura_by_id(str(id))
    if not candidato or not candidato.get('link_curriculo'):
        flash("Currículo não encontrado.", "error")
        return redirect(url_for('candidaturas.candidato_detalhes', id=id))

    url = get_curriculo_url(candidato['link_curriculo'])
    if url:
        return redirect(url)
    flash("Erro ao gerar link do currículo.", "error")
    return redirect(url_for('candidaturas.candidato_detalhes', id=id))


@candidaturas_bp.route('/candidato/<uuid:id>/observacoes', methods=['POST'])
def candidato_observacoes(id):
    data = request.get_json(silent=True) or {}
    texto = (data.get("observacoes_rh", "") or "").strip()
    update_observacoes_rh(str(id), texto)
    return {"ok": True}


# ===== CENTRAL DE SOLICITAÇÕES =====
