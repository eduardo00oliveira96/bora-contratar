from flask import render_template
from apps.vagas.models.vaga import get_all_vagas_status
from flask import Blueprint
from apps.core.decorators import proteger_blueprint

solicitacoes_admin_bp = Blueprint('solicitacoes_admin', __name__, url_prefix='/admin')
proteger_blueprint(solicitacoes_admin_bp, 'admin', 'rh', 'superadmin')


@solicitacoes_admin_bp.route('/solicitacoes')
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
