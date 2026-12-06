from database.conexao_supabase import supabase_select, supabase_update
from models.vaga import VAGA_PUBLIC_COLUMNS
from src.validacao import url_http, cor_hex

def _seguro(empresa):
    """Zera links e cores fora do formato seguro (dados gravados antes da validação)."""
    if empresa:
        for campo in ("website", "linkedin"):
            empresa[campo] = url_http(empresa.get(campo))
        for campo in ("cor_primaria", "cor_secundaria"):
            empresa[campo] = cor_hex(empresa.get(campo))
    return empresa

def get_empresa_by_tenant_id(tenant_id):
    result = supabase_select("empresas", filters={"tenant_id": tenant_id})
    return _seguro(result.data[0]) if result.data else None

def get_empresa_by_slug(slug):
    result = supabase_select("empresas", filters={"slug": slug})
    return _seguro(result.data[0]) if result.data else None

def atualizar_empresa(tenant_id, data):
    # Usamos o tenant_id como filtro para garantir que estamos atualizando a empresa certa
    return supabase_update("empresas", data, filters={"tenant_id": tenant_id})

def get_vagas_da_empresa(tenant_id):
    """Retorna lista de vagas publicadas da empresa (tenant)"""
    result = supabase_select(
        "vagas",
        columns=VAGA_PUBLIC_COLUMNS,
        filters={"tenant_id": tenant_id, "status_vaga": "publicada", "ativo": True},
        order_by="created_at",
        ascending=False,
    )
    return result.data if result.data else []

def get_setores_disponiveis():
    return [
        "Tecnologia", "Varejo", "Saúde", "Educação", "Financeiro", 
        "Indústria", "Serviços", "Consultoria", "Logística", "Outros"
    ]

def get_portes_disponiveis():
    return ["Micro", "Pequena", "Média", "Grande", "Multinacional"]
