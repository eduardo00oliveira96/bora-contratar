from flask import render_template, request, flash, redirect, url_for, g
from apps.core.json_utils import lista_de_texto
from apps.vagas.models.vaga import get_all_vagas, get_vaga_by_id, create_vaga, update_vaga, close_vaga, excluir_vaga
from apps.candidaturas.models.candidatura import get_candidaturas_by_vaga
from apps.admissao.models.admissao_modelo import modelo_id_da_vaga
from apps.vagas.routes import vagas_bp
from apps.vagas.forms import beneficios_do_form, modelos_do_form


@vagas_bp.route('/vagas')
def vagas_listar():
    usuario = g.usuario
    vagas = get_all_vagas(papel=usuario.get("papel"), usuario_id=usuario.get("id"))
    return render_template('admin/vagas.html', vagas=vagas)


@vagas_bp.route('/vaga/nova', methods=['GET', 'POST'])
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
            "beneficios_ids": request.form.getlist('beneficios'),
            "criado_por": usuario.get("id"),
            "gestor_owner_id": usuario.get("id") if usuario.get("papel") == "gestor" else None,
            "user_created": usuario.get("nome"),
            "papel_criador": usuario.get("papel"),
            "admissao_modelo_id": request.form.get('admissao_modelo_id'),
        }
        if not data["admissao_modelo_id"]:
            flash("Escolha o formulário de documentação (admissão).", "warning")
            return redirect(url_for('vagas.vaga_nova'))
        create_vaga(data)

        if usuario.get("papel") == "gestor":
            flash("Solicitação de vaga enviada para aprovação do RH!", "success")
        else:
            flash("Nova vaga criada com sucesso!", "success")

        return redirect(url_for('painel.dashboard'))

    return render_template('admin/vaga_form.html', vaga=None, **beneficios_do_form(None), **modelos_do_form())


@vagas_bp.route('/vaga/<uuid:id>/editar', methods=['GET', 'POST'])
def vaga_editar(id):
    vaga = get_vaga_by_id(str(id))
    if not vaga:
        flash("Vaga não encontrada.", "error")
        return redirect(url_for('painel.dashboard'))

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
            "beneficios_ids": request.form.getlist('beneficios'),
            "admissao_modelo_id": request.form.get('admissao_modelo_id'),
        }
        if not data["admissao_modelo_id"]:
            flash("Escolha o formulário de documentação (admissão).", "warning")
            return redirect(url_for('vagas.vaga_editar', id=id))
        update_vaga(str(id), data)
        flash("Vaga atualizada com sucesso!", "success")
        return redirect(url_for('painel.dashboard'))

    return render_template('admin/vaga_form.html', vaga=dict(vaga), **beneficios_do_form(vaga),
                           **modelos_do_form(modelo_id_da_vaga(vaga)))


@vagas_bp.route('/vaga/<uuid:id>/encerrar', methods=['POST'])
def vaga_encerrar(id):
    close_vaga(str(id))
    flash("Vaga encerrada.", "warning")
    return redirect(url_for('painel.dashboard'))


@vagas_bp.route('/vaga/<uuid:id>/excluir', methods=['POST'])
def vaga_excluir(id):
    vaga = get_vaga_by_id(str(id))
    # Gestor com a permissão só exclui as próprias, as mesmas que a listagem mostra a ele
    if not vaga or (g.usuario.get("papel") == "gestor" and vaga.get("gestor_owner_id") != g.usuario.get("id")):
        flash("Vaga não encontrada.", "error")
        return redirect(url_for('vagas.vagas_listar'))
    try:
        excluir_vaga(str(id))
    except ValueError as e:
        flash(str(e), "warning")
    else:
        flash("Vaga excluída.", "success")
    return redirect(url_for('vagas.vagas_listar'))


@vagas_bp.route('/vaga/<uuid:id>/candidatos')
def vaga_candidatos(id):
    vaga = get_vaga_by_id(str(id))
    if not vaga:
        flash("Vaga não encontrada.", "error")
        return redirect(url_for('painel.dashboard'))

    candidatos = get_candidaturas_by_vaga(str(id))
    return render_template('admin/candidatos.html', vaga=vaga, candidatos=candidatos)


@vagas_bp.route('/vaga/<uuid:id>/comparar')
def vaga_comparar(id):
    vaga = get_vaga_by_id(str(id))
    if not vaga:
        flash("Vaga não encontrada.", "error")
        return redirect(url_for('painel.dashboard'))

    candidatos = get_candidaturas_by_vaga(str(id))

    for c in candidatos:
        c['pontos_fortes_lista'] = lista_de_texto(c.get('pontos_fortes'))
        c['gaps_lista'] = lista_de_texto(c.get('gaps_atencao'))

    return render_template('admin/comparativo.html', vaga=vaga, candidatos=candidatos)
