from flask import g, has_request_context
from apps.core.conexao_supabase import get_tenant_id, supabase_select_all
from collections import defaultdict

STATUS_ORDER = ['solicitada', 'em_triagem', 'ajustes_pendentes', 'aguardando_aprovacao', 'aprovada', 'aprovada_ressalvas', 'em_recrutamento', 'publicada', 'em_entrevistas', 'concluida', 'rascunho', 'encerrada']
STATUS_LABELS = {
    'solicitada': 'Solicitada', 'em_triagem': 'Em Triagem',
    'ajustes_pendentes': 'Ajustes Pendentes',
    'aguardando_aprovacao': 'Aguard. Aprovação', 'aprovada': 'Aprovada',
    'aprovada_ressalvas': 'Aprovada c/ Ressalvas', 'em_recrutamento': 'Em Recrutamento',
    'publicada': 'Publicada', 'em_entrevistas': 'Em Entrevistas', 'concluida': 'Concluída',
    'rascunho': 'Rascunho', 'encerrada': 'Encerrada',
}


def _dados(tenant_id):
    """Vagas e candidaturas do tenant, lidas uma única vez por requisição.

    Antes, cada gráfico do dashboard baixava de novo as mesmas tabelas
    (cerca de 8 consultas), e o limite de 1000 linhas do Supabase truncava os totais.
    """
    if has_request_context():
        cache = getattr(g, "_dash_dados", None)
        if cache and cache[0] == tenant_id:
            return cache[1]
    dados = {
        "vagas": supabase_select_all(
            "vagas", columns="id,titulo,status_vaga,user_created,created_at",
            filters={"tenant_id": tenant_id}, order_by="created_at", ascending=False),
        "candidaturas": supabase_select_all(
            "candidaturas", columns="id,status,nota,created_at,vaga_id",
            filters={"tenant_id": tenant_id}, order_by="created_at", ascending=False),
    }
    if has_request_context():
        g._dash_dados = (tenant_id, dados)
    return dados


def get_kpis():
    tenant_id = get_tenant_id()
    if not tenant_id:
        return {}

    vagas_data = _dados(tenant_id)['vagas']

    vagas_ativas = sum(1 for v in vagas_data if v.get('status_vaga') in ('publicada', 'em_recrutamento', 'em_entrevistas'))
    vagas_encerradas = sum(1 for v in vagas_data if v.get('status_vaga') in ('encerrada', 'concluida'))
    total_vagas = len(vagas_data)

    cand_data = _dados(tenant_id)['candidaturas']
    total_candidatos = len(cand_data)

    notas = []
    for c in cand_data:
        n = c.get('nota')
        if n is not None:
            try:
                notas.append(float(n))
            except (ValueError, TypeError):
                pass
    score_medio = round(sum(notas) / len(notas), 1) if notas else 0
    avaliacoes_ia = sum(1 for c in cand_data if c.get('nota') is not None)

    contratados = sum(1 for c in cand_data if c.get('status') == 'Contratado')
    taxa_conversao = round(contratados / total_candidatos * 100, 1) if total_candidatos > 0 else 0

    return {
        'vagas_ativas': vagas_ativas,
        'vagas_encerradas': vagas_encerradas,
        'total_vagas': total_vagas,
        'total_candidatos': total_candidatos,
        'score_medio': score_medio,
        'avaliacoes_ia': avaliacoes_ia,
        'taxa_conversao': taxa_conversao,
        'contratados': contratados,
    }


def get_vagas_por_status():
    tenant_id = get_tenant_id()
    if not tenant_id:
        return {}

    data = _dados(tenant_id)['vagas']

    counts = defaultdict(int)
    for v in data:
        counts[v.get('status_vaga') or 'rascunho'] += 1

    labels = []
    values = []
    colors = {
        'solicitada': '#f59e0b', 'em_triagem': '#3b82f6',
        'ajustes_pendentes': '#f97316',
        'aguardando_aprovacao': '#8b5cf6', 'aprovada': '#10b981',
        'aprovada_ressalvas': '#f59e0b', 'em_recrutamento': '#06b6d4',
        'publicada': '#10b981', 'em_entrevistas': '#ec4899', 'concluida': '#6366f1',
        'rascunho': '#94a3b8', 'encerrada': '#ef4444',
    }

    for s in STATUS_ORDER:
        if counts[s] > 0:
            labels.append(STATUS_LABELS.get(s, s))
            values.append(counts[s])
    return {'labels': labels, 'values': values, 'colors': [colors.get(s, '#94a3b8') for s in STATUS_ORDER if counts[s] > 0]}


def get_candidatos_por_status():
    tenant_id = get_tenant_id()
    if not tenant_id:
        return {}

    data = _dados(tenant_id)['candidaturas']

    counts = defaultdict(int)
    for c in data:
        s = c.get('status') or 'Pendente'
        counts[s] += 1

    labels = []
    values = []
    colors_list = []
    palette = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#06b6d4', '#ec4899']

    for i, (status, count) in enumerate(sorted(counts.items(), key=lambda x: -x[1])):
        labels.append(status)
        values.append(count)
        colors_list.append(palette[i % len(palette)])

    return {'labels': labels, 'values': values, 'colors': colors_list}


def get_notas_distribuicao():
    tenant_id = get_tenant_id()
    if not tenant_id:
        return {}

    data = _dados(tenant_id)['candidaturas']

    buckets = {'0-20': 0, '21-40': 0, '41-60': 0, '61-80': 0, '81-100': 0}
    for c in data:
        n = c.get('nota')
        if n is None:
            continue
        n = float(n)
        if n <= 20: buckets['0-20'] += 1
        elif n <= 40: buckets['21-40'] += 1
        elif n <= 60: buckets['41-60'] += 1
        elif n <= 80: buckets['61-80'] += 1
        else: buckets['81-100'] += 1

    return {'labels': list(buckets.keys()), 'values': list(buckets.values())}


def get_vagas_por_mes():
    tenant_id = get_tenant_id()
    if not tenant_id:
        return {}

    # _dados vem do mais novo para o mais antigo; o gráfico é cronológico
    data = list(reversed(_dados(tenant_id)['vagas']))

    from dateutil import parser
    months = defaultdict(int)
    for v in data:
        try:
            dt = parser.isoparse(v['created_at'])
            key = dt.strftime('%b/%y')
            months[key] += 1
        except (KeyError, ValueError, TypeError):
            pass

    return {'labels': list(months.keys()), 'values': list(months.values())}


def get_recentes():
    tenant_id = get_tenant_id()
    if not tenant_id:
        return [], []

    dados = _dados(tenant_id)
    vagas_recentes = dados['vagas'][:5]
    candidaturas_recentes = dados['candidaturas'][:5]
    vagas_map = {v['id']: v['titulo'] for v in dados['vagas']}

    recent_cands = []
    for c in candidaturas_recentes:
        recent_cands.append({
            'id': c['id'],
            'status': c.get('status', 'Pendente'),
            'nota': c.get('nota'),
            'data': c.get('created_at', '')[:10],
            'vaga_titulo': vagas_map.get(c.get('vaga_id'), '—'),
        })

    return vagas_recentes, recent_cands
