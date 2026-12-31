from flask import Blueprint
from flask import render_template, request, redirect, url_for, g
from apps.core.decorators import login_required, role_required
from apps.vagas.models.vaga import get_all_vagas, get_vagas_solicitadas, get_solicitacoes_em_triagem, get_solicitacoes_aguardando_aprovacao, get_solicitacoes_por_papel, get_solicitacoes_ajustes_pendentes
from apps.painel.models.dashboard import get_kpis, get_vagas_por_status, get_candidatos_por_status, get_notas_distribuicao, get_vagas_por_mes, get_recentes
from apps.painel.models.relatorios import get_funil, PERIODOS


painel_bp = Blueprint('painel', __name__, url_prefix='/admin')


@painel_bp.route('/')
@login_required
def dashboard():
    usuario = g.usuario
    papel = usuario.get("papel")
    usuario_id = usuario.get("id")
    if papel == "colaborador":
        return redirect(url_for('espaco.inicio'))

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


@painel_bp.route('/relatorios')
@role_required('admin', 'rh', 'superadmin')
def relatorios():
    periodo = request.args.get('periodo', '90')
    if periodo not in PERIODOS:
        periodo = '90'
    return render_template('admin/relatorios.html', periodo=periodo, r=get_funil(periodo))


@painel_bp.route('/upgrade')
@role_required('admin', 'superadmin')
def upgrade():
    return render_template('admin/upgrade.html')
