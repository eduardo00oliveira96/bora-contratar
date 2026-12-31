from flask import render_template, request, flash, redirect, url_for
from apps.admissao.models.admissao_modelo import listar_modelos
from apps.vagas.models.ficha_tecnica import listar_fichas, get_ficha_by_id, criar_ficha, atualizar_ficha, arquivar_ficha, get_ficha_beneficios, set_ficha_beneficios
from apps.vagas.models.beneficio import listar_beneficios
from apps.vagas.routes import vagas_bp
from apps.vagas.forms import modelos_do_form


@vagas_bp.route('/fichas')
def fichas_listar():
    fichas = listar_fichas(apenas_ativas=False)
    nomes_modelos = {m["id"]: m["nome"] for m in listar_modelos(apenas_ativos=False)}
    return render_template('admin/fichas.html', fichas=fichas, nomes_modelos=nomes_modelos)


@vagas_bp.route('/fichas/nova', methods=['GET', 'POST'])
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
            "admissao_modelo_id": request.form.get('admissao_modelo_id'),
        }
        if not data["titulo"]:
            flash("Informe o título da ficha técnica.", "warning")
            return render_template('admin/ficha_form.html', ficha=None, beneficios=beneficios_lista, **modelos_do_form())
        try:
            ficha = criar_ficha(data)
        except ValueError as e:
            flash(str(e), "warning")
            return render_template('admin/ficha_form.html', ficha={**data, "tipo_contrato": data["contrato_trabalho"]},
                                   beneficios=beneficios_lista,
                                   **modelos_do_form(data["admissao_modelo_id"]))
        if ficha:
            set_ficha_beneficios(ficha["id"], request.form.getlist('beneficios'))
        flash("Ficha técnica criada com sucesso!", "success")
        return redirect(url_for('vagas.fichas_listar'))
    return render_template('admin/ficha_form.html', ficha=None, beneficios=beneficios_lista, **modelos_do_form())


@vagas_bp.route('/fichas/<uuid:id>/editar', methods=['GET', 'POST'])
def fichas_editar(id):
    ficha = get_ficha_by_id(str(id))
    if not ficha:
        flash("Ficha não encontrada.", "error")
        return redirect(url_for('vagas.fichas_listar'))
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
            "admissao_modelo_id": request.form.get('admissao_modelo_id') or "",
        }
        try:
            atualizar_ficha(str(id), data)
        except ValueError as e:
            flash(str(e), "warning")
            return render_template('admin/ficha_form.html', ficha={**ficha, **data}, beneficios=beneficios_lista,
                                   ficha_beneficios_ids=ficha_beneficios_ids, **modelos_do_form())
        set_ficha_beneficios(str(id), request.form.getlist('beneficios'))
        flash("Ficha técnica atualizada!", "success")
        return redirect(url_for('vagas.fichas_listar'))
    return render_template('admin/ficha_form.html', ficha=dict(ficha), beneficios=beneficios_lista,
                           ficha_beneficios_ids=ficha_beneficios_ids, **modelos_do_form(ficha.get("admissao_modelo_id")))


@vagas_bp.route('/fichas/<uuid:id>/arquivar', methods=['POST'])
def fichas_arquivar(id):
    arquivar_ficha(str(id))
    flash("Ficha técnica arquivada.", "info")
    return redirect(url_for('vagas.fichas_listar'))


# ===== BENEFÍCIOS =====
