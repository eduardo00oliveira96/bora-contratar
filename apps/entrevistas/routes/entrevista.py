import requests
from apps.vagas.models.beneficio import get_beneficios_da_vaga
from flask import Blueprint, render_template, request, flash, redirect, url_for, g, Response
from apps.core.json_utils import lista_de_texto
from apps.core.decorators import role_required
from apps.vagas.models.vaga import get_vaga_by_id, iniciar_entrevistas_vaga
from apps.candidaturas.models.candidatura import get_candidatura_by_id, contratar_candidato, mover_banco_talentos
from apps.core.conexao_supabase import select_tenant
from apps.candidaturas.services.upload_curriculo import get_curriculo_url
from apps.entrevistas.models.entrevista import (
    get_etapas_da_vaga, adicionar_etapa, iniciar_entrevistas_candidato, get_progresso_candidato,
    avancar_etapa, agendar_entrevista,
    get_candidatos_pipeline_por_vaga,
    get_candidatos_selecionados,
    get_agendamentos,
    reagendar_entrevista,
    get_entrevista_com_vaga,
)
from apps.notificacoes.models.notificacao import notificar_entrevista_agendada, notificar_entrevista_reagendada

entrevista_bp = Blueprint('entrevista', __name__, url_prefix='/entrevistas')

MSG_CONTRATADO = "Candidato contratado! Inicie a admissão digital abaixo para coletar os dados e documentos."


@entrevista_bp.route('/vaga/<uuid:id>')
@role_required('admin', 'rh', 'superadmin')
def pipeline(id):
    vaga = get_vaga_by_id(str(id))
    if not vaga:
        flash("Vaga não encontrada.", "error")
        return redirect(url_for('painel.dashboard'))

    pipeline_data = get_candidatos_pipeline_por_vaga(str(id))
    selecionados = get_candidatos_selecionados(str(id))

    return render_template('admin/entrevistas/kanban.html',
                         vaga=vaga, pipeline_data=pipeline_data,
                         selecionados=selecionados)


@entrevista_bp.route('/agenda')
@role_required('admin', 'rh', 'superadmin', 'gestor')
def agenda():
    agendamentos = get_agendamentos()
    from collections import defaultdict
    from datetime import datetime
    hoje_str = datetime.now().strftime('%Y-%m-%d')
    
    grupos = defaultdict(list)
    for a in agendamentos:
        dia = (a.get("agendado_para") or "")[:10]
        grupos[dia].append(a)
        
    return render_template('admin/entrevistas/agenda.html',
                         grupos=dict(grupos),
                         total=len(agendamentos),
                         hoje_str=hoje_str)


@entrevista_bp.route('/vaga/<uuid:id>/configurar', methods=['POST'])
@role_required('admin', 'rh', 'superadmin')
def configurar(id):
    vaga = get_vaga_by_id(str(id))
    if not vaga:
        flash("Vaga não encontrada.", "error")
        return redirect(url_for('painel.dashboard'))

    acao = request.form.get('acao')

    if acao == 'iniciar_entrevistas':
        if vaga.get("status_vaga") == "publicada":
            iniciar_entrevistas_vaga(str(id))
        flash("Vaga movida para fase de Entrevistas.", "success")

    elif acao == 'copiar_da_ficha':
        from apps.vagas.models.ficha_tecnica import get_ficha_by_id
        from apps.entrevistas.models.entrevista import copiar_etapas_da_ficha, criar_etapas_padrao
        ficha_id = vaga.get("ficha_tecnica_id")
        if ficha_id:
            ficha = get_ficha_by_id(ficha_id)
            if ficha and ficha.get("pipeline_personalizado"):
                copiar_etapas_da_ficha(str(id), ficha_id)
                flash("Pipeline copiado da ficha técnica.", "success")
            else:
                criar_etapas_padrao(str(id))
                flash("Etapas padrão (RH + Gestor) criadas com base na ficha.", "success")
        else:
            criar_etapas_padrao(str(id))
            flash("Etapas padrão (RH + Gestor) criadas.", "success")

    elif acao == 'adicionar_etapa':
        titulo = request.form.get('titulo')
        if titulo:
            adicionar_etapa(str(id), titulo,
                          request.form.get('descricao', ''),
                          request.form.get('responsavel_papel'))
            flash("Etapa adicionada.", "success")

    return redirect(url_for('entrevista.pipeline', id=id))


@entrevista_bp.route('/candidatura/<uuid:id>')
@role_required('admin', 'rh', 'superadmin', 'gestor')
def candidato_progresso(id):
    candidato = get_candidatura_by_id(str(id))
    if not candidato:
        flash("Candidatura não encontrada.", "error")
        return redirect(url_for('painel.dashboard'))

    progresso = get_progresso_candidato(str(id))
    vaga = get_vaga_by_id(candidato.get("vaga_id"))
    if vaga:
        vaga["beneficios"] = ", ".join(b["nome"] for b in get_beneficios_da_vaga(vaga["id"]))
    etapas = get_etapas_da_vaga(candidato.get("vaga_id"))

    etapa_atual = None
    for p in progresso:
        if p["status"] == "realizado":
            etapa_atual = p
            break
    if not etapa_atual:
        for p in progresso:
            if p["status"] in ("pendente", "agendado"):
                etapa_atual = p
                break
    if not etapa_atual and progresso:
        etapa_atual = progresso[-1]

    fortes = lista_de_texto(candidato.get("pontos_fortes"))
    gaps = lista_de_texto(candidato.get("gaps_atencao"))

    return render_template('admin/entrevistas/candidato.html',
                         candidato=candidato, progresso=progresso, vaga=vaga,
                         etapas=etapas, etapa_atual=etapa_atual,
                         fortes=fortes, gaps=gaps)


@entrevista_bp.route('/candidatura/<uuid:id>/vista')
@role_required('admin', 'rh', 'superadmin', 'gestor')
def candidato_vista(id):
    candidato = get_candidatura_by_id(str(id))
    if not candidato:
        return "", 404

    vaga = get_vaga_by_id(candidato.get("vaga_id"))
    if vaga:
        vaga["beneficios"] = ", ".join(b["nome"] for b in get_beneficios_da_vaga(vaga["id"]))

    fortes = lista_de_texto(candidato.get("pontos_fortes"))
    gaps = lista_de_texto(candidato.get("gaps_atencao"))

    return render_template('admin/entrevistas/candidato_vista.html',
                         candidato=candidato, vaga=vaga,
                         fortes=fortes, gaps=gaps)


@entrevista_bp.route('/candidatura/<uuid:id>/curriculo')
@role_required('admin', 'rh', 'superadmin', 'gestor')
def candidato_curriculo(id):
    candidato = get_candidatura_by_id(str(id))
    if not candidato or not candidato.get('link_curriculo'):
        return "", 404

    url = get_curriculo_url(candidato['link_curriculo'])
    if not url:
        return "", 502

    try:
        r = requests.get(url, timeout=30)
        if r.status_code != 200:
            return "", 502
        return Response(r.content, mimetype='application/pdf',
                       headers={'Content-Disposition': 'inline'})
    except requests.RequestException:
        return "", 502


@entrevista_bp.route('/candidatura/<uuid:id>/iniciar', methods=['POST'])
@role_required('admin', 'rh', 'superadmin')
def iniciar_por_candidato(id):
    candidato = get_candidatura_by_id(str(id))
    if not candidato:
        flash("Candidatura não encontrada.", "error")
        return redirect(url_for('painel.dashboard'))

    vaga_id = candidato.get("vaga_id")
    agendado_para = request.form.get('agendado_para', '') or None

    if not agendado_para:
        flash("Informe a data/hora para agendar a entrevista.", "warning")
        return redirect(url_for('entrevista.pipeline', id=vaga_id))

    ids_criados = iniciar_entrevistas_candidato(str(id), vaga_id, agendado_para)

    if not ids_criados:
        flash("Só candidatos selecionados ou já em entrevistas podem ser agendados.", "error")
        return redirect(url_for('entrevista.pipeline', id=vaga_id))

    flash(f"Candidato {candidato.get('nome', '')} agendado e movido para entrevistas.", "success")

    vaga_obj = get_vaga_by_id(vaga_id)
    notificar_entrevista_agendada(
        {"id": vaga_id, "titulo": (vaga_obj.get("titulo") if vaga_obj else "")},
        candidato.get("nome", ""), ids_criados[0], agendado_para, str(id)
    )

    return redirect(url_for('entrevista.pipeline', id=vaga_id))


@entrevista_bp.route('/entrevista/<uuid:id>/avancar', methods=['POST'])
@role_required('admin', 'rh', 'superadmin')
def avancar_etapa_route(id):
    status = request.form.get('status')
    feedback = request.form.get('feedback', '')
    if status not in ("realizado", "aprovado", "reprovado"):
        flash("Status inválido.", "error")
        return redirect(url_for('painel.dashboard'))

    entrevista = get_entrevista_com_vaga(id)

    if not entrevista:
        flash("Registro de entrevista não encontrado.", "error")
        return redirect(url_for('painel.dashboard'))

    vaga_id = entrevista["etapas_entrevista"]["vaga_id"]
    usuario_id = g.usuario.get("id")
    avancar_etapa(str(id), status, feedback, usuario_id)

    if status == "aprovado" or status == "realizado":
        flash("Etapa registrada com sucesso!", "success")
    elif status == "reprovado":
        flash("Candidato reprovado nesta etapa.", "info")

    return redirect(url_for('entrevista.pipeline', id=vaga_id))


@entrevista_bp.route('/entrevista/<uuid:id>/agendar', methods=['POST'])
@role_required('admin', 'rh', 'superadmin')
def agendar_entrevista_route(id):
    agendado_para = request.form.get('agendado_para')
    if not agendado_para:
        flash("Informe a data/hora do agendamento.", "warning")
        return redirect(request.referrer or url_for('painel.dashboard'))

    entrevista = get_entrevista_com_vaga(id)

    if not entrevista:
        flash("Registro não encontrado.", "error")
        return redirect(url_for('painel.dashboard'))

    agendar_entrevista(str(id), agendado_para)

    cand = get_candidatura_by_id(entrevista.get("candidatura_id"))
    vaga = get_vaga_by_id(entrevista["etapas_entrevista"]["vaga_id"])
    if cand and vaga:
        notificar_entrevista_agendada(
            {"id": vaga["id"], "titulo": vaga.get("titulo", "")},
            cand.get("nome", ""), str(id), agendado_para, entrevista.get("candidatura_id")
        )

    flash("Entrevista agendada!", "success")
    return redirect(url_for('entrevista.pipeline', id=entrevista["etapas_entrevista"]["vaga_id"]))


@entrevista_bp.route('/entrevista/<uuid:id>/reagendar', methods=['POST'])
@role_required('admin', 'rh', 'superadmin')
def reagendar_entrevista_route(id):
    agendado_para = request.form.get('agendado_para')
    if not agendado_para:
        return {"ok": False, "erro": "Data obrigatória"}, 400

    entrevista = get_entrevista_com_vaga(id)
    if not entrevista:
        return {"ok": False, "erro": "Entrevista não encontrada"}, 404

    reagendar_entrevista(str(id), agendado_para)

    cand = get_candidatura_by_id(entrevista.get("candidatura_id"))
    vaga = get_vaga_by_id(entrevista["etapas_entrevista"]["vaga_id"])
    if cand and vaga:
        notificar_entrevista_reagendada(
            {"id": vaga["id"], "titulo": vaga.get("titulo", "")},
            cand.get("nome", ""), str(id), agendado_para, entrevista.get("candidatura_id")
        )

    return {"ok": True}


@entrevista_bp.route('/api/mover', methods=['POST'])
@role_required('admin', 'rh', 'superadmin')
def kanban_mover():
    data = request.get_json(silent=True) or {}
    candidatura_id = data.get("candidatura_id")
    entrevista_id = data.get("entrevista_id")
    acao = data.get("acao")
    feedback = (data.get("feedback") or "").strip()

    if not candidatura_id or not acao:
        return {"ok": False, "erro": "Dados incompletos"}, 400

    # a etapa precisa ser da candidatura informada (senão dá para mexer na entrevista de outro candidato)
    if entrevista_id and acao in ("finalizar", "aprovar", "reprovar") and not select_tenant(
            "entrevistas_candidato", filters={"id": str(entrevista_id), "candidatura_id": str(candidatura_id)}, columns="id", limit=1):
        return {"ok": False, "erro": "Etapa não pertence a esta candidatura"}, 404

    if acao == "finalizar":
        if not entrevista_id:
            return {"ok": False, "erro": "entrevista_id necessário"}, 400
        if not feedback:
            return {"ok": False, "erro": "Feedback é obrigatório"}, 400
        usuario_id = g.usuario.get("id")
        avancar_etapa(str(entrevista_id), "realizado", feedback, usuario_id)

    elif acao == "aprovar":
        if not entrevista_id:
            return {"ok": False, "erro": "entrevista_id necessário"}, 400
        usuario_id = g.usuario.get("id")
        agendado_para = data.get("agendado_para")
        avancar_etapa(str(entrevista_id), "aprovado", feedback, usuario_id, agendado_para=agendado_para)
    elif acao == "reprovar":
        if not entrevista_id:
            return {"ok": False, "erro": "entrevista_id necessário"}, 400
        usuario_id = g.usuario.get("id")
        avancar_etapa(str(entrevista_id), "reprovado", feedback, usuario_id)
    elif acao == "talento":
        cand = get_candidatura_by_id(str(candidatura_id))
        if not cand:
            return {"ok": False, "erro": "Candidatura não encontrada"}, 404
        if cand.get("status") == "Contratado":
            return {"ok": False, "erro": "Candidato contratado não vai para o banco de talentos"}, 400
        mover_banco_talentos(str(candidatura_id))
    elif acao == "contratar":
        if not feedback:
            return {"ok": False, "erro": "Feedback é obrigatório"}, 400
        cand = get_candidatura_by_id(str(candidatura_id))
        if not cand:
            return {"ok": False, "erro": "Candidatura não encontrada"}, 404
        if cand.get("status") != "Aprovado_Entrevistas":
            return {"ok": False, "erro": "Só é possível contratar candidatos aprovados em todas as etapas"}, 400
        if not contratar_candidato(str(candidatura_id), cand["vaga_id"]):
            return {"ok": False, "erro": "Não foi possível contratar: a vaga já tem um contratado."}, 409
        flash(MSG_CONTRATADO, "success")
        return {"ok": True, "redirect": url_for('candidaturas.candidato_detalhes', id=candidatura_id)}
    else:
        return {"ok": False, "erro": "Ação inválida"}, 400

    return {"ok": True}


@entrevista_bp.route('/vaga/<uuid:id>/contratar/<uuid:candidatura_id>', methods=['POST'])
@role_required('admin', 'rh', 'superadmin')
def contratar(id, candidatura_id):
    vaga = get_vaga_by_id(str(id))
    if not vaga:
        flash("Vaga não encontrada.", "error")
        return redirect(url_for('painel.dashboard'))

    ok = contratar_candidato(str(candidatura_id), str(id))
    if ok:
        flash(MSG_CONTRATADO, "success")
        return redirect(url_for('candidaturas.candidato_detalhes', id=candidatura_id))
    flash("Não foi possível contratar. Verifique se o candidato está aprovado em todas as etapas.", "warning")
    return redirect(url_for('painel.dashboard'))
