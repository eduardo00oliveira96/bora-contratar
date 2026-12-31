from flask import render_template, request, flash, redirect, url_for
from apps.vagas.models.beneficio import listar_beneficios, get_beneficio_by_id, criar_beneficio, atualizar_beneficio, excluir_beneficio
from apps.vagas.routes import vagas_bp


@vagas_bp.route('/beneficios')
def beneficios_listar():
    beneficios = listar_beneficios()
    return render_template('admin/beneficios.html', beneficios=beneficios)


@vagas_bp.route('/beneficios/novo', methods=['GET', 'POST'])
def beneficios_novo():
    if request.method == 'POST':
        nome = request.form.get('nome')
        if not nome:
            flash("Informe o nome do benefício.", "warning")
            return render_template('admin/beneficio_form.html', beneficio=None)
        criar_beneficio(nome)
        flash("Benefício criado com sucesso!", "success")
        return redirect(url_for('vagas.beneficios_listar'))
    return render_template('admin/beneficio_form.html', beneficio=None)


@vagas_bp.route('/beneficios/<uuid:id>/editar', methods=['GET', 'POST'])
def beneficios_editar(id):
    beneficio = get_beneficio_by_id(str(id))
    if not beneficio:
        flash("Benefício não encontrado.", "error")
        return redirect(url_for('vagas.beneficios_listar'))
    if request.method == 'POST':
        nome = request.form.get('nome')
        if not nome:
            flash("Informe o nome do benefício.", "warning")
            return render_template('admin/beneficio_form.html', beneficio=beneficio)
        atualizar_beneficio(str(id), nome)
        flash("Benefício atualizado!", "success")
        return redirect(url_for('vagas.beneficios_listar'))
    return render_template('admin/beneficio_form.html', beneficio=beneficio)


@vagas_bp.route('/beneficios/<uuid:id>/excluir', methods=['POST'])
def beneficios_excluir(id):
    excluir_beneficio(str(id))
    flash("Benefício excluído.", "info")
    return redirect(url_for('vagas.beneficios_listar'))
