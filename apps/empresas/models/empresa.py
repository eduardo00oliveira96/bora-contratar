from apps.core.conexao_supabase import supabase_select, supabase_update
from apps.vagas.models.vaga import VAGA_PUBLIC_COLUMNS
from urllib.parse import quote
from apps.core.validacao import url_http, cor_hex

def _seguro(empresa):
    """Zera links e cores fora do formato seguro (dados gravados antes da validação)."""
    if empresa:
        for campo in ("website", "linkedin"):
            empresa[campo] = url_http(empresa.get(campo))
        for campo in ("cor_primaria", "cor_secundaria"):
            empresa[campo] = cor_hex(empresa.get(campo))
        empresa["endereco_linha"] = endereco_linha(empresa)
        empresa["mapa_url"] = ("https://www.google.com/maps/search/?api=1&query=" + quote(empresa["endereco_linha"])) if empresa["endereco_linha"] else None
    return empresa


def endereco_linha(e):
    """'Rua X, 123 - sala 4, Bairro, Cidade - SP, CEP 00000-000' com o que estiver preenchido; '' se não houver endereço."""
    rua = ", ".join(p for p in ((e.get("logradouro") or "").strip(), (e.get("numero") or "").strip()) if p)
    if rua and (e.get("complemento") or "").strip():
        rua += " - " + e["complemento"].strip()
    cidade = (e.get("cidade") or "").strip()
    if cidade and (e.get("estado") or "").strip():
        cidade += " - " + e["estado"].strip()
    cep = ("CEP " + e["cep"].strip()) if (e.get("cep") or "").strip() else ""
    return ", ".join(p for p in (rua, (e.get("bairro") or "").strip(), cidade, cep) if p) if rua or cidade else ""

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
