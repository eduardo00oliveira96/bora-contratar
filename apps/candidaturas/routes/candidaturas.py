import logging
from flask import render_template, request, flash, redirect, url_for, g
from apps.vagas.models.vaga import get_all_vagas, get_vaga_by_id
from apps.candidaturas.models.candidatura import get_candidatura_by_id, STATUS_REPROCESSAVEIS, get_banco_talentos, vincular_candidato_a_vaga, reset_candidatura_ai_eval
from apps.candidaturas.models.recusa import MENSAGEM_PADRAO, carregar_recusaveis, recusar_em_lote, LIMITE_LOTE, listar_modelos as listar_modelos_recusa, salvar_modelo, excluir_modelo
from apps.vagas.services.obter_dados_vaga import obter_dados_vaga
from apps.candidaturas.ia.agente_avaliar_cv import avaliar_em_segundo_plano
from apps.candidaturas.routes import candidaturas_bp


logger = logging.getLogger(__name__)


@candidaturas_bp.route('/candidaturas')
def candidaturas_listar():
    from apps.candidaturas.models.candidatura import listar_candidaturas_pagina
    busca = (request.args.get('busca') or '').strip()[:60]
    status = (request.args.get('status') or '').strip()[:40]
    pagina = request.args.get('pagina', 1, type=int) or 1
    por_pagina = 25
    candidaturas, total, busca_truncada = listar_candidaturas_pagina(pagina, por_pagina, busca, status)
    total_paginas = max(1, -(-total // por_pagina))
    if pagina > total_paginas:  # página além do fim (ex.: filtro novo): volta à última
        return redirect(url_for('candidaturas.candidaturas_listar', busca=busca or None, status=status or None, pagina=total_paginas))
    return render_template('admin/candidaturas.html', candidaturas=candidaturas, total=total,
                           pagina=pagina, total_paginas=total_paginas, por_pagina=por_pagina,
                           busca=busca, status=status, busca_truncada=busca_truncada)


@candidaturas_bp.route('/candidaturas/recusar', methods=['POST'])
def candidaturas_recusar():
    return _tela_recusar(request.form.getlist('ids'))


@candidaturas_bp.route('/candidaturas/recusar/modelos/<uuid:modelo_id>/excluir', methods=['POST'])
def candidaturas_recusar_modelo_excluir(modelo_id):
    excluir_modelo(str(modelo_id))
    flash("Modelo excluído.", "success")
    return _tela_recusar(request.form.getlist('ids'))


def _tela_recusar(ids):
    if not ids:
        flash("Selecione ao menos uma candidatura.", "warning")
        return redirect(url_for('candidaturas.candidaturas_listar'))
    candidaturas = carregar_recusaveis(ids)
    if not candidaturas:
        flash("Nenhuma das candidaturas selecionadas pode ser recusada (já reprovadas ou contratadas).", "warning")
        return redirect(url_for('candidaturas.candidaturas_listar'))
    return render_template('admin/recusar_lote.html', candidaturas=candidaturas,
                           mensagem=MENSAGEM_PADRAO, modelos=listar_modelos_recusa(),
                           limite=LIMITE_LOTE, truncado=len(set(ids)) > LIMITE_LOTE)


@candidaturas_bp.route('/candidaturas/recusar/confirmar', methods=['POST'])
def candidaturas_recusar_confirmar():
    mensagem = (request.form.get('mensagem') or '').strip()[:3000]
    enviar = request.form.get('enviar_email') == '1'
    if enviar and not mensagem:
        flash("Escreva a mensagem ou desmarque o envio de e-mail.", "error")
        return redirect(url_for('candidaturas.candidaturas_listar'))
    empresa = (g.usuario.get('tenants') or {}).get('nome') or ''
    nome_modelo = (request.form.get('salvar_nome') or '').strip()
    if nome_modelo and salvar_modelo(nome_modelo, mensagem):
        flash(f"Modelo \"{nome_modelo[:60]}\" salvo.", "success")
    recusados, sem_email = recusar_em_lote(request.form.getlist('ids'), mensagem, empresa, enviar)
    aviso = f"{recusados} candidatura(s) recusada(s)."
    if enviar:
        aviso += f" E-mail enviado para {recusados - sem_email}."
        if sem_email:
            aviso += f" {sem_email} sem e-mail cadastrado."
    flash(aviso, "success")
    return redirect(url_for('candidaturas.candidaturas_listar'))


@candidaturas_bp.route('/candidaturas/exportar.csv')
def candidaturas_exportar():
    """Exporta TODAS as candidaturas do filtro (não só a página atual)."""
    import csv
    import io
    from datetime import date
    from flask import Response
    from apps.candidaturas.models.candidatura import iterar_candidaturas

    busca = (request.args.get('busca') or '').strip()[:60]
    status = (request.args.get('status') or '').strip()[:40]
    tenant_id = g.usuario.get('tenant_id')  # capturado agora: o gerador abaixo roda fora da requisição

    def celula(valor):
        valor = '' if valor is None else str(valor)
        # Evita "injeção de fórmula" ao abrir no Excel/Sheets
        return ("'" + valor) if valor[:1] in ('=', '+', '-', '@', '\t', '\r') else valor

    def gerar():
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=';', quoting=csv.QUOTE_ALL)
        buf.write('\ufeff')
        w.writerow(['Nome', 'Vaga', 'Score', 'Status', 'Data', 'Email'])
        yield buf.getvalue(); buf.seek(0); buf.truncate()
        for c in iterar_candidaturas(busca, status, tenant_id=tenant_id):
            w.writerow([celula(c.get('nome')), celula(c.get('titulo_vaga')), celula(c.get('nota')),
                        celula(c.get('status') or 'Pendente'), celula((c.get('created_at') or '')[:10]),
                        celula(c.get('email_candidato'))])
            yield buf.getvalue(); buf.seek(0); buf.truncate()

    return Response(gerar(), mimetype='text/csv; charset=utf-8',
                    headers={'Content-Disposition': f'attachment; filename=candidaturas_{date.today().isoformat()}.csv'})


@candidaturas_bp.route('/banco-de-talentos')
def banco_talentos():
    talentos = get_banco_talentos()
    vagas_ativas = get_all_vagas(active_only=False)
    # Filtra apenas vagas ativas (onde ativo é True)
    vagas_ativas = [v for v in vagas_ativas if v.get("ativo") is True]

    # Extrai todas as tags únicas dos talentos para alimentar o filtro do frontend
    tags_unicas = set()
    for t in talentos:
        for tag in t.get("tags_lista", []):
            if tag:
                tags_unicas.add(tag.strip())

    return render_template('admin/banco_talentos.html',
                           talentos=talentos,
                           vagas=vagas_ativas,
                           tags_unicas=sorted(list(tags_unicas)))


@candidaturas_bp.route('/banco-de-talentos/vincular', methods=['POST'])
def banco_talentos_vincular():
    candidatura_id = request.form.get('candidatura_id')
    vaga_id = request.form.get('vaga_id')

    if not candidatura_id or not vaga_id:
        flash("Dados de vinculação incompletos.", "error")
        return redirect(url_for('candidaturas.banco_talentos'))

    nova_candidatura_id, criada = vincular_candidato_a_vaga(candidatura_id, vaga_id)
    if nova_candidatura_id:
        if criada:
            tenant_id = g.usuario.get('tenant_id')
            curriculo = (get_candidatura_by_id(nova_candidatura_id) or {}).get('resumo')
            avaliar_em_segundo_plano(curriculo, obter_dados_vaga(vaga_id, tenant_id=tenant_id), nova_candidatura_id, tenant_id)
        from apps.vagas.models.vaga import get_vaga_by_id
        vaga = get_vaga_by_id(vaga_id)
        titulo_vaga = vaga.get("titulo", "") if vaga else "vaga selecionada"
        if criada:
            flash(f"Candidato vinculado à vaga '{titulo_vaga}'. A IA está avaliando o currículo para ela.", "success")
        else:
            flash(f"O candidato já estava inscrito na vaga '{titulo_vaga}'.", "info")
        return redirect(url_for('vagas.vaga_candidatos', id=vaga_id))
    else:
        flash("Não foi possível vincular o candidato a esta vaga.", "error")
        return redirect(url_for('candidaturas.banco_talentos'))


@candidaturas_bp.route('/candidaturas-travadas')
def candidaturas_travadas():
    """Candidaturas presas em Pendente (a avaliação de IA morreu, por exemplo num reinício do servidor)."""
    from apps.candidaturas.models.candidatura import get_candidaturas_pendentes_reprocessar
    travadas = get_candidaturas_pendentes_reprocessar(horas=2)
    return render_template('admin/candidaturas_travadas.html', travadas=travadas)


@candidaturas_bp.route('/reprocessar-candidatura/<candidatura_id>', methods=['POST'])
def reprocessar_candidatura(candidatura_id):
    """Reenvia para a IA uma candidatura travada em Pendente."""
    cand = get_candidatura_by_id(candidatura_id)
    if not cand:
        flash('Candidatura nao encontrada.', 'danger')
        return redirect(url_for('candidaturas.candidaturas_travadas'))
    if cand.get('status') not in STATUS_REPROCESSAVEIS:
        flash('Esta candidatura já está em andamento e não pode ser reprocessada.', 'warning')
        return redirect(url_for('candidaturas.candidaturas_travadas'))

    resumo = cand.get('resumo', '')
    vaga_id = cand.get('vaga_id')
    if not resumo or not resumo.strip() or not vaga_id:
        flash('Candidatura sem texto de currículo ou vaga associada para reprocessar.', 'warning')
        return redirect(url_for('candidaturas.candidaturas_travadas'))

    try:
        tenant_id = g.usuario.get('tenant_id')
        reset_candidatura_ai_eval(candidatura_id, tenant_id=tenant_id)
        vaga_info = obter_dados_vaga(vaga_id, tenant_id=tenant_id)
        avaliar_em_segundo_plano(resumo, vaga_info, candidatura_id, tenant_id)
        logger.info(f'Reprocessamento iniciado para candidatura {candidatura_id}')
        flash('Reprocessamento iniciado com sucesso.', 'success')
    except Exception as e:
        logger.error(f'Erro ao reprocessar candidatura {candidatura_id}: {e}', exc_info=True)
        flash('Erro ao iniciar o reprocessamento. Tente novamente.', 'error')
    return redirect(url_for('candidaturas.candidaturas_travadas'))
