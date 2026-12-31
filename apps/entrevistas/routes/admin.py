from flask import render_template
from flask import Blueprint
from apps.core.decorators import proteger_blueprint

entrevistas_admin_bp = Blueprint('entrevistas_admin', __name__, url_prefix='/admin')
proteger_blueprint(entrevistas_admin_bp, 'admin', 'rh', 'superadmin')


@entrevistas_admin_bp.route('/entrevistas')
def entrevistas_listar():
    from apps.entrevistas.models.entrevista import get_vagas_entrevistas_resumo
    return render_template('admin/entrevistas/lista.html', vagas=get_vagas_entrevistas_resumo())
