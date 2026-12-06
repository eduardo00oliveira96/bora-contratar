import logging
from flask import Blueprint, render_template, request, flash, redirect, url_for, g
from src.decorators import login_required, role_required
from src.json_utils import lista_de_texto
from src.validacao import url_http, cor_hex
from models.vaga import (
    get_all_vagas, get_vaga_by_id, create_vaga, update_vaga,
    close_vaga, get_vagas_solicitadas,
    get_solicitacoes_em_triagem, get_solicitacoes_aguardando_aprovacao,
    get_solicitacoes_por_papel,
    get_all_vagas_status, get_solicitacoes_ajustes_pendentes
)
from models.candidatura import (
    get_candidaturas_by_vaga, get_candidatura_by_id, update_candidatura_status,
    selecionar_candidato, STATUS_SELECIONAVEIS, STATUS_REPROCESSAVEIS,
    update_observacoes_rh, get_banco_talentos, vincular_candidato_a_vaga,
    reset_candidatura_ai_eval
)
from models.admissao import STATUS_ROTULO as ADMISSAO_ROTULO, get_admissao_da_candidatura
from models.admissao_modelo import listar_modelos, modelo_id_da_vaga
from models.ficha_tecnica import (
    listar_fichas, get_ficha_by_id, criar_ficha, atualizar_ficha, 
    arquivar_ficha, get_ficha_beneficios, set_ficha_beneficios
)
from models.beneficio import (
    listar_beneficios, get_beneficio_by_id, criar_beneficio, 
    atualizar_beneficio, excluir_beneficio
)
from models.empresa import (
    get_empresa_by_tenant_id, atualizar_empresa, 
    get_setores_disponiveis, get_portes_disponiveis
)
from models.dashboard import (
    get_kpis, get_vagas_por_status, get_candidatos_por_status, 
    get_notas_distribuicao, get_vagas_por_mes, get_recentes
)
from services.upload_curriculo import get_curriculo_url
from services.upload_imagem import upload_imagem_empresa
from services.obter_dados_vaga import obter_dados_vaga
from ai.agente_avaliar_cv import avaliar_em_segundo_plano

admin_bp = Blueprint('admin', __name__)
STATUS_MANUAIS = ('Reprovado', 'Banco_Talentos')
logger = logging.getLogger(__name__)


@admin_bp.route('/')
@login_required
def dashboard():
    usuario = g.usuario
    papel = usuario.get("papel")
    usuario_id = usuario.get("id")

    vagas = get_all_vagas(papel=papel, usuario_id=usuario_id)

    vagas_solicitadas = []
    solicitacoes_triagem = []
    solicitacoes_aprovacao = []
    solicitacoes_aprovar = []

    if papel in ("admin", "rh", "superadmin"):
        vagas_solicitadas = get_vagas_solicitadas()
        solicitacoes_triagem = get_solicitacoes_em_triagem()
        solicitacoes_aprovacao = get_solicitacoes_aguardando_aprovacao()

    solicitacoes_ajustes = get_solicitacoes_ajustes_pendentes(usuario_id)

    if papel == "aprovador":
        solicitacoes_aprovar = get_solicitacoes_por_papel("aprovador", usuario_id)

    # Chart data
    kpis = get_kpis()
    vagas_por_status = get_vagas_por_status()
    candidatos_por_status = get_candidatos_por_status()
    notas_dist = get_notas_distribuicao()
    vagas_por_mes = get_vagas_por_mes()
    recentes_vagas, recentes_cands = get_recentes()

    return render_template('admin/dashboard.html',
                         vagas=vagas,
                         vagas_solicitadas=vagas_solicitadas,
                         solicitacoes_triagem=solicitacoes_triagem,
                         solicitacoes_aprovacao=solicitacoes_aprovacao,
                         solicitacoes_ajustes=solicitacoes_ajustes,
                         solicitacoes_aprovar=solicitacoes_aprovar,
                         kpis=kpis,
                         vagas_por_status=vagas_por_status,
                         candidatos_por_status=candidatos_por_status,
                         notas_dist=notas_dist,
                         vagas_por_mes=vagas_por_mes,
                         recentes_vagas=recentes_vagas,
                         recentes_cands=recentes_cands)


@admin_bp.route('/vagas')
@role_required('admin', 'rh', 'superadmin')
def vagas_listar():
    usuario = g.usuario
    vagas = get_all_vagas(papel=usuario.get("papel"), usuario_id=usuario.get("id"))
    return render_template('admin/vagas.html', vagas=vagas)


@admin_bp.route('/entrevistas')
@role_required('admin', 'rh', 'superadmin')
def entrevistas_listar():
    from models.entrevista import get_vagas_entrevistas_resumo
    return render_template('admin/entrevistas/lista.html', vagas=get_vagas_entrevistas_resumo())


@admin_bp.route('/candidaturas')
@role_required('admin', 'rh', 'superadmin')
def candidaturas_listar():
    from models.candidatura import listar_candidaturas_pagina
    busca = (request.args.get('busca') or '').strip()[:60]
    status = (request.args.get('status') or '').strip()[:40]
    pagina = request.args.get('pagina', 1, type=int) or 1
    por_pagina = 25
    candidaturas, total, busca_truncada = listar_candidaturas_pagina(pagina, por_pagina, busca, status)
    total_paginas = max(1, -(-total // por_pagina))
    if pagina > total_paginas:  # página além do fim (ex.: filtro novo): volta à última
        return redirect(url_for('admin.candidaturas_listar', busca=busca or None, status=status or None, pagina=total_paginas))
    return render_template('admin/candidaturas.html', candidaturas=candidaturas, total=total,
                           pagina=pagina, total_paginas=total_paginas, por_pagina=por_pagina,
                           busca=busca, status=status, busca_truncada=busca_truncada)


@admin_bp.route('/candidaturas/exportar.csv')
@role_required('admin', 'rh', 'superadmin')
def candidaturas_exportar():
    """Exporta TODAS as candidaturas do filtro (não só a página atual)."""
    import csv
    import io
    from datetime import date
    from flask import Response
    from models.candidatura import iterar_candidaturas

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


def _beneficios_do_form(vaga):
    """Opções do formulário: os benefícios cadastrados da empresa mais qualquer um já gravado na vaga.

    A vaga guarda os nomes separados por vírgula (as vagas antigas podem ter ids; viram nomes aqui).
    Sem manter o que já está gravado, salvar o formulário apagaria benefícios fora da lista.
    """
    cadastrados = listar_beneficios()
    nome_por_id = {b["id"]: b["nome"] for b in cadastrados}
    marcados = [nome_por_id.get(x.strip(), x.strip()) for x in ((vaga or {}).get("beneficios") or "").split(",") if x.strip()]
    opcoes = [b["nome"] for b in cadastrados]
    opcoes += [n for n in marcados if n not in opcoes]
    return {"beneficios_opcoes": opcoes, "beneficios_marcados": marcados}


def _modelos_do_form(selecionado=None):
    return {"modelos": listar_modelos(), "modelo_selecionado": selecionado}


@admin_bp.route('/vaga/nova', methods=['GET', 'POST'])
@role_required('admin', 'rh', 'superadmin')
def vaga_nova():
    usuario = g.usuario
    if request.method == 'POST':
        data = {
            "titulo": request.form.get('titulo'),
            "descricao": request.form.get('descricao'),
            "local_trabalho": request.form.get('local_trabalho'),
            "contrato_trabalho": request.form.get('contrato_trabalho'),
            "requisitos": request.form.get('requisitos'),
            "habilidades": request.form.get('habilidades'),
            "salario": request.form.get('salario', type=float) if request.form.get('salario') else None,
            "divulgacao_salario": request.form.get('divulgacao_salario'),
            "beneficios": ",".join(request.form.getlist('beneficios')),
            "criado_por": usuario.get("id"),
            "gestor_owner_id": usuario.get("id") if usuario.get("papel") == "gestor" else None,
            "user_created": usuario.get("nome"),
            "papel_criador": usuario.get("papel"),
            "admissao_modelo_id": request.form.get('admissao_modelo_id'),
        }
        if not data["admissao_modelo_id"]:
            flash("Escolha o formulário de documentação (admissão).", "warning")
            return redirect(url_for('admin.vaga_nova'))
        create_vaga(data)

        if usuario.get("papel") == "gestor":
            flash("Solicitação de vaga enviada para aprovação do RH!", "success")
        else:
            flash("Nova vaga criada com sucesso!", "success")

        return redirect(url_for('admin.dashboard'))

    return render_template('admin/vaga_form.html', vaga=None, **_beneficios_do_form(None), **_modelos_do_form())


@admin_bp.route('/vaga/<uuid:id>/editar', methods=['GET', 'POST'])
@role_required('admin', 'rh', 'superadmin')
def vaga_editar(id):
    vaga = get_vaga_by_id(str(id))
    if not vaga:
        flash("Vaga não encontrada.", "error")
        return redirect(url_for('admin.dashboard'))

    if request.method == 'POST':
        data = {
            "titulo": request.form.get('titulo'),
            "descricao": request.form.get('descricao'),
            "local_trabalho": request.form.get('local_trabalho'),
            "contrato_trabalho": request.form.get('contrato_trabalho'),
            "requisitos": request.form.get('requisitos'),
            "habilidades": request.form.get('habilidades'),
            "salario": request.form.get('salario', type=float) if request.form.get('salario') else None,
            "divulgacao_salario": request.form.get('divulgacao_salario'),
            "beneficios": ",".join(request.form.getlist('beneficios')),
            "admissao_modelo_id": request.form.get('admissao_modelo_id'),
        }
        if not data["admissao_modelo_id"]:
            flash("Escolha o formulário de documentação (admissão).", "warning")
            return redirect(url_for('admin.vaga_editar', id=id))
        update_vaga(str(id), data)
        flash("Vaga atualizada com sucesso!", "success")
        return redirect(url_for('admin.dashboard'))

    return render_template('admin/vaga_form.html', vaga=dict(vaga), **_beneficios_do_form(vaga),
                           **_modelos_do_form(modelo_id_da_vaga(vaga)))


@admin_bp.route('/vaga/<uuid:id>/encerrar', methods=['POST'])
@role_required('admin', 'rh', 'superadmin')
def vaga_encerrar(id):
    close_vaga(str(id))
    flash("Vaga encerrada.", "warning")
    return redirect(url_for('admin.dashboard'))


@admin_bp.route('/vaga/<uuid:id>/candidatos')
@role_required('admin', 'rh', 'superadmin')
def vaga_candidatos(id):
    vaga = get_vaga_by_id(str(id))
    if not vaga:
        flash("Vaga não encontrada.", "error")
        return redirect(url_for('admin.dashboard'))

    candidatos = get_candidaturas_by_vaga(str(id))
    return render_template('admin/candidatos.html', vaga=vaga, candidatos=candidatos)


@admin_bp.route('/vaga/<uuid:id>/comparar')
@role_required('admin', 'rh', 'superadmin')
def vaga_comparar(id):
    vaga = get_vaga_by_id(str(id))
    if not vaga:
        flash("Vaga não encontrada.", "error")
        return redirect(url_for('admin.dashboard'))

    candidatos = get_candidaturas_by_vaga(str(id))

    for c in candidatos:
        c['pontos_fortes_lista'] = lista_de_texto(c.get('pontos_fortes'))
        c['gaps_lista'] = lista_de_texto(c.get('gaps_atencao'))

    return render_template('admin/comparativo.html', vaga=vaga, candidatos=candidatos)


@admin_bp.route('/candidato/<uuid:id>', methods=['GET'])
@role_required('admin', 'rh', 'superadmin')
def candidato_detalhes(id):
    candidato = get_candidatura_by_id(str(id))
    if not candidato:
        flash("Candidato não encontrado.", "error")
        return redirect(url_for('admin.dashboard'))

    fortes = lista_de_texto(candidato.get('pontos_fortes'))
    gaps = lista_de_texto(candidato.get('gaps_atencao'))

    admissao = get_admissao_da_candidatura(str(id)) if candidato.get('status') == 'Contratado' else None
    return render_template('admin/candidato_detalhes.html', candidato=candidato, fortes=fortes, gaps=gaps,
                           admissao=admissao, admissao_rotulos=ADMISSAO_ROTULO)


@admin_bp.route('/candidato/<uuid:id>/selecionar', methods=['POST'])
@role_required('admin', 'rh', 'superadmin')
def candidato_selecionar(id):
    candidato = get_candidatura_by_id(str(id))
    if not candidato:
        flash("Candidatura não encontrada.", "error")
        return redirect(url_for('admin.dashboard'))

    if candidato.get("status") not in STATUS_SELECIONAVEIS:
        flash(f"Este candidato está em '{candidato.get('status')}' e não pode ser selecionado agora.", "warning")
        return redirect(url_for('admin.candidato_detalhes', id=id))

    selecionar_candidato(str(id))
    flash(f"Candidato {candidato.get('nome', '')} selecionado! Configure o pipeline de entrevistas.", "success")
    return redirect(url_for('entrevista.pipeline', id=candidato.get('vaga_id')))


@admin_bp.route('/candidato/<uuid:id>/status', methods=['POST'])
@role_required('admin', 'rh', 'superadmin')
def candidato_status(id):
    # Só os dois status que os botões da tela enviam ("Banco de Talentos" é o nome antigo de Banco_Talentos)
    status = {"Banco de Talentos": "Banco_Talentos"}.get(request.form.get('status'), request.form.get('status'))
    candidato = get_candidatura_by_id(str(id))
    if status in STATUS_MANUAIS and candidato and candidato.get('status') != 'Contratado':
        update_candidatura_status(str(id), status)
        flash(f"Status atualizado para: {status}", "success")
        return redirect(url_for('admin.candidato_detalhes', id=id))
    return redirect(url_for('admin.dashboard'))


@admin_bp.route('/candidato/<uuid:id>/curriculo')
@role_required('admin', 'rh', 'superadmin')
def download_cv(id):
    candidato = get_candidatura_by_id(str(id))
    if not candidato or not candidato.get('link_curriculo'):
        flash("Currículo não encontrado.", "error")
        return redirect(url_for('admin.candidato_detalhes', id=id))

    url = get_curriculo_url(candidato['link_curriculo'])
    if url:
        return redirect(url)
    flash("Erro ao gerar link do currículo.", "error")
    return redirect(url_for('admin.candidato_detalhes', id=id))


@admin_bp.route('/candidato/<uuid:id>/observacoes', methods=['POST'])
@role_required('admin', 'rh', 'superadmin')
def candidato_observacoes(id):
    data = request.get_json(silent=True) or {}
    texto = (data.get("observacoes_rh", "") or "").strip()
    update_observacoes_rh(str(id), texto)
    return {"ok": True}


# ===== CENTRAL DE SOLICITAÇÕES =====

@admin_bp.route('/solicitacoes')
@role_required('admin', 'rh', 'superadmin')
def solicitacoes_listar():
    pendentes = get_all_vagas_status(["solicitada", "em_triagem", "ajustes_pendentes"])
    em_aprovacao = get_all_vagas_status(["aguardando_aprovacao"])
    aprovadas = get_all_vagas_status(["aprovada", "aprovada_ressalvas", "em_recrutamento", "publicada", "em_entrevistas", "concluida"])
    recusadas = get_all_vagas_status(["encerrada"])
    return render_template('admin/solicitacoes.html',
                         pendentes=pendentes,
                         em_aprovacao=em_aprovacao,
                         aprovadas=aprovadas,
                         recusadas=recusadas)


# ===== FICHAS TÉCNICAS =====

@admin_bp.route('/fichas')
@role_required('admin', 'rh', 'superadmin')
def fichas_listar():
    fichas = listar_fichas(apenas_ativas=False)
    nomes_modelos = {m["id"]: m["nome"] for m in listar_modelos(apenas_ativos=False)}
    return render_template('admin/fichas.html', fichas=fichas, nomes_modelos=nomes_modelos)


@admin_bp.route('/fichas/nova', methods=['GET', 'POST'])
@role_required('admin', 'rh', 'superadmin')
def fichas_nova():
    beneficios_lista = listar_beneficios()
    if request.method == 'POST':
        data = {
            "titulo": request.form.get('titulo'),
            "descricao": request.form.get('descricao'),
            "local_trabalho": request.form.get('local_trabalho'),
            "contrato_trabalho": request.form.get('contrato_trabalho'),
            "requisitos": request.form.get('requisitos'),
            "habilidades": request.form.get('habilidades'),
            "salario": request.form.get('salario', type=float) if request.form.get('salario') else None,
            "beneficios": ",".join(request.form.getlist('beneficios')),
            "admissao_modelo_id": request.form.get('admissao_modelo_id'),
        }
        if not data["titulo"]:
            flash("Informe o título da ficha técnica.", "warning")
            return render_template('admin/ficha_form.html', ficha=None, beneficios=beneficios_lista, **_modelos_do_form())
        try:
            ficha = criar_ficha(data)
        except ValueError as e:
            flash(str(e), "warning")
            return render_template('admin/ficha_form.html', ficha={**data, "tipo_contrato": data["contrato_trabalho"]},
                                   beneficios=beneficios_lista,
                                   **_modelos_do_form(data["admissao_modelo_id"]))
        if ficha:
            set_ficha_beneficios(ficha["id"], request.form.getlist('beneficios'))
        flash("Ficha técnica criada com sucesso!", "success")
        return redirect(url_for('admin.fichas_listar'))
    return render_template('admin/ficha_form.html', ficha=None, beneficios=beneficios_lista, **_modelos_do_form())


@admin_bp.route('/fichas/<uuid:id>/editar', methods=['GET', 'POST'])
@role_required('admin', 'rh', 'superadmin')
def fichas_editar(id):
    ficha = get_ficha_by_id(str(id))
    if not ficha:
        flash("Ficha não encontrada.", "error")
        return redirect(url_for('admin.fichas_listar'))
    beneficios_lista = listar_beneficios()
    ficha_beneficios_ids = get_ficha_beneficios(str(id))
    if request.method == 'POST':
        data = {
            "titulo": request.form.get('titulo'),
            "descricao": request.form.get('descricao'),
            "local_trabalho": request.form.get('local_trabalho'),
            "contrato_trabalho": request.form.get('contrato_trabalho'),
            "requisitos": request.form.get('requisitos'),
            "habilidades": request.form.get('habilidades'),
            "salario": request.form.get('salario', type=float) if request.form.get('salario') else None,
            "beneficios": ",".join(request.form.getlist('beneficios')),
            "admissao_modelo_id": request.form.get('admissao_modelo_id') or "",
        }
        try:
            atualizar_ficha(str(id), data)
        except ValueError as e:
            flash(str(e), "warning")
            return render_template('admin/ficha_form.html', ficha={**ficha, **data}, beneficios=beneficios_lista,
                                   ficha_beneficios_ids=ficha_beneficios_ids, **_modelos_do_form())
        set_ficha_beneficios(str(id), request.form.getlist('beneficios'))
        flash("Ficha técnica atualizada!", "success")
        return redirect(url_for('admin.fichas_listar'))
    return render_template('admin/ficha_form.html', ficha=dict(ficha), beneficios=beneficios_lista,
                           ficha_beneficios_ids=ficha_beneficios_ids, **_modelos_do_form(ficha.get("admissao_modelo_id")))


@admin_bp.route('/fichas/<uuid:id>/arquivar', methods=['POST'])
@role_required('admin', 'rh', 'superadmin')
def fichas_arquivar(id):
    arquivar_ficha(str(id))
    flash("Ficha técnica arquivada.", "info")
    return redirect(url_for('admin.fichas_listar'))


# ===== BENEFÍCIOS =====

@admin_bp.route('/beneficios')
@role_required('admin', 'rh', 'superadmin')
def beneficios_listar():
    beneficios = listar_beneficios()
    return render_template('admin/beneficios.html', beneficios=beneficios)


@admin_bp.route('/beneficios/novo', methods=['GET', 'POST'])
@role_required('admin', 'rh', 'superadmin')
def beneficios_novo():
    if request.method == 'POST':
        nome = request.form.get('nome')
        if not nome:
            flash("Informe o nome do benefício.", "warning")
            return render_template('admin/beneficio_form.html', beneficio=None)
        criar_beneficio(nome)
        flash("Benefício criado com sucesso!", "success")
        return redirect(url_for('admin.beneficios_listar'))
    return render_template('admin/beneficio_form.html', beneficio=None)


@admin_bp.route('/beneficios/<uuid:id>/editar', methods=['GET', 'POST'])
@role_required('admin', 'rh', 'superadmin')
def beneficios_editar(id):
    beneficio = get_beneficio_by_id(str(id))
    if not beneficio:
        flash("Benefício não encontrado.", "error")
        return redirect(url_for('admin.beneficios_listar'))
    if request.method == 'POST':
        nome = request.form.get('nome')
        if not nome:
            flash("Informe o nome do benefício.", "warning")
            return render_template('admin/beneficio_form.html', beneficio=beneficio)
        atualizar_beneficio(str(id), nome)
        flash("Benefício atualizado!", "success")
        return redirect(url_for('admin.beneficios_listar'))
    return render_template('admin/beneficio_form.html', beneficio=beneficio)


@admin_bp.route('/beneficios/<uuid:id>/excluir', methods=['POST'])
@role_required('admin', 'rh', 'superadmin')
def beneficios_excluir(id):
    excluir_beneficio(str(id))
    flash("Benefício excluído.", "info")
    return redirect(url_for('admin.beneficios_listar'))


@admin_bp.route('/upgrade')
@role_required('admin', 'superadmin')
def upgrade():
    return render_template('admin/upgrade.html')


@admin_bp.route('/banco-de-talentos')
@role_required('admin', 'rh', 'superadmin')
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


@admin_bp.route('/banco-de-talentos/vincular', methods=['POST'])
@role_required('admin', 'rh', 'superadmin')
def banco_talentos_vincular():
    candidatura_id = request.form.get('candidatura_id')
    vaga_id = request.form.get('vaga_id')

    if not candidatura_id or not vaga_id:
        flash("Dados de vinculação incompletos.", "error")
        return redirect(url_for('admin.banco_talentos'))

    nova_candidatura_id = vincular_candidato_a_vaga(candidatura_id, vaga_id)
    if nova_candidatura_id:
        from models.vaga import get_vaga_by_id
        vaga = get_vaga_by_id(vaga_id)
        titulo_vaga = vaga.get("titulo", "") if vaga else "vaga selecionada"
        flash(f"Candidato vinculado com sucesso à vaga '{titulo_vaga}'!", "success")
        return redirect(url_for('admin.vaga_candidatos', id=vaga_id))
    else:
        flash("O candidato já está inscrito ou ocorreu um erro ao vincular a esta vaga.", "error")
        return redirect(url_for('admin.banco_talentos'))


@admin_bp.route('/candidaturas-travadas')
@role_required('admin', 'rh', 'superadmin')
def candidaturas_travadas():
    """Candidaturas presas em Pendente (a avaliação de IA morreu, por exemplo num reinício do servidor)."""
    from models.candidatura import get_candidaturas_pendentes_reprocessar
    travadas = get_candidaturas_pendentes_reprocessar(horas=2)
    return render_template('admin/candidaturas_travadas.html', travadas=travadas)


@admin_bp.route('/reprocessar-candidatura/<candidatura_id>', methods=['POST'])
@role_required('admin', 'rh', 'superadmin')
def reprocessar_candidatura(candidatura_id):
    """Reenvia para a IA uma candidatura travada em Pendente."""
    cand = get_candidatura_by_id(candidatura_id)
    if not cand:
        flash('Candidatura nao encontrada.', 'danger')
        return redirect(url_for('admin.candidaturas_travadas'))
    if cand.get('status') not in STATUS_REPROCESSAVEIS:
        flash('Esta candidatura já está em andamento e não pode ser reprocessada.', 'warning')
        return redirect(url_for('admin.candidaturas_travadas'))

    resumo = cand.get('resumo', '')
    vaga_id = cand.get('vaga_id')
    if not resumo or not resumo.strip() or not vaga_id:
        flash('Candidatura sem texto de currículo ou vaga associada para reprocessar.', 'warning')
        return redirect(url_for('admin.candidaturas_travadas'))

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
    return redirect(url_for('admin.candidaturas_travadas'))


@admin_bp.route('/empresa/config', methods=['GET', 'POST'])
@role_required('admin', 'superadmin')
def configurar_empresa():
    tenant_id = g.usuario.get("tenant_id")
    if not tenant_id:
        flash("Erro: Tenant ID não encontrado para o seu usuário.", "danger")
        return redirect(url_for('admin.dashboard'))
    
    if request.method == 'POST':
        data = {
            "nome": request.form.get('nome'),
            "descricao_curta": request.form.get('descricao_curta'),
            "descricao_completa": request.form.get('descricao_completa'),
            "setor": request.form.get('setor'),
            "porte": request.form.get('porte'),
            "cidade": request.form.get('cidade'),
            "estado": request.form.get('estado'),
            "ativo": request.form.get('ativo') == 'on'
        }
        # Links e cores vão para href e CSS da página pública: só valores de formato seguro são gravados
        for campo, valido in (("website", url_http), ("linkedin", url_http),
                              ("cor_primaria", cor_hex), ("cor_secundaria", cor_hex)):
            bruto = (request.form.get(campo) or '').strip()
            if not bruto:
                data[campo] = None
            elif valido(bruto):
                data[campo] = bruto
            else:
                flash(f"O campo '{campo.replace('_', ' ')}' é inválido e não foi alterado "
                      "(links: comece com http:// ou https://; cores: #RRGGBB).", "warning")

        logger.info(f"Tentando atualizar empresa para tenant {tenant_id}")
        
        logo = request.files.get('logo')
        if logo and logo.filename:
            logo_url = upload_imagem_empresa(logo, pasta="logos")
            if logo_url:
                data["logo_url"] = logo_url
                logger.info(f"Novo logo enviado: {logo_url}")
            else:
                flash("O logo não foi enviado: use uma imagem PNG, JPG ou WEBP de até 5 MB.", "warning")
                
        banner = request.files.get('banner')
        if banner and banner.filename:
            banner_url = upload_imagem_empresa(banner, pasta="banners")
            if banner_url:
                data["banner_url"] = banner_url
                logger.info(f"Novo banner enviado: {banner_url}")
            else:
                flash("O banner não foi enviado: use uma imagem PNG, JPG ou WEBP de até 5 MB.", "warning")
        
        try:
            atualizar_empresa(tenant_id, data)
            flash("Configurações da empresa atualizadas com sucesso!", "success")
        except Exception as e:
            logger.error(f"Erro ao atualizar empresa: {e}", exc_info=True)
            flash("Erro ao salvar as configurações. Tente novamente.", "error")
        
        return redirect(url_for('admin.configurar_empresa'))

    empresa = get_empresa_by_tenant_id(tenant_id)
    setores = get_setores_disponiveis()
    portes = get_portes_disponiveis()
    return render_template('admin/config_empresa.html', empresa=empresa, setores=setores, portes=portes)
