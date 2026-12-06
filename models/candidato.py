from database.conexao_supabase import get_tenant_id, supabase_select, supabase_insert

def criar_ou_buscar_candidato(data, tenant_id=None):
    tenant_id = tenant_id or get_tenant_id()
    if not tenant_id:
        return None
    cpf = data.get("cpf") or None  # sem CPF é NULL: "" colidiria no UNIQUE(tenant_id, cpf)

    if cpf:
        existing = supabase_select("candidatos", filters={"tenant_id": tenant_id, "cpf": cpf}, limit=1)
        if existing.data:
            return existing.data[0]["id"]

    payload = {
        "tenant_id": tenant_id,
        "nome": data.get("nome"),
        "cpf": cpf,
        "telefone": data.get("telefone"),
        "email": data.get("email"),
    }
    result = supabase_insert("candidatos", payload)
    if result.data:
        return result.data[0]["id"]
    return None
