from database.conexao_supabase import select_tenant, update_tenant, get_supabase_client, get_tenant_id, supabase_select, supabase_insert, supabase_update, supabase_delete
from models.admissao_modelo import exigir_modelo
from src.rich_text import sanitizar_campos

def listar_fichas(apenas_ativas=True):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return []
    filters = {"tenant_id": tenant_id}
    if apenas_ativas:
        filters["ativo"] = True
    result = supabase_select("fichas_tecnicas", filters=filters, order_by="titulo", ascending=True)
    return result.data if result.data else []

def get_ficha_by_id(ficha_id):
    linhas = select_tenant("fichas_tecnicas", filters={"id": ficha_id}, limit=1)
    return linhas[0] if linhas else None

def criar_ficha(data):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return None
    data = sanitizar_campos(dict(data))
    payload = {
        "tenant_id": tenant_id,
        "titulo": data.get("titulo"),
        "descricao": data.get("descricao"),
        "local_trabalho": data.get("local_trabalho"),
        "tipo_contrato": data.get("tipo_contrato") or data.get("contrato_trabalho"),
        "requisitos": data.get("requisitos"),
        "habilidades": data.get("habilidades"),
        "salario": data.get("salario"),
        "beneficios": data.get("beneficios"),
        "admissao_modelo_id": exigir_modelo(data.get("admissao_modelo_id")),
    }
    result = supabase_insert("fichas_tecnicas", payload)
    return result.data[0] if result.data else None

def atualizar_ficha(ficha_id, data):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return
    campos_validos = {"titulo", "descricao", "local_trabalho", "tipo_contrato",
                      "requisitos", "habilidades", "salario", "beneficios"}
    payload = {}
    if "admissao_modelo_id" in data:  # quando vem no formulário, é obrigatório
        payload["admissao_modelo_id"] = exigir_modelo(data["admissao_modelo_id"])
    for k, v in data.items():
        if v is None:
            continue
        if k == "contrato_trabalho":
            k = "tipo_contrato"
        if k in campos_validos:
            payload[k] = v
    if not payload:
        return
    sanitizar_campos(payload)
    payload["updated_at"] = "now()"
    supabase_update("fichas_tecnicas", payload, filters={"id": ficha_id, "tenant_id": tenant_id})

def arquivar_ficha(ficha_id):
    update_tenant("fichas_tecnicas", {"ativo": False, "updated_at": "now()"}, filters={"id": ficha_id})

def get_ficha_beneficios(ficha_id):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return []
    if not get_ficha_by_id(ficha_id):
        return []
    result = supabase_select("ficha_beneficios", columns="beneficio_id", filters={"ficha_id": ficha_id})
    return [row["beneficio_id"] for row in (result.data or [])]

def set_ficha_beneficios(ficha_id, beneficio_ids):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return
    if not get_ficha_by_id(ficha_id):  # a ficha tem de ser desta empresa
        return
    # Os benefícios vêm do formulário: só entram os que existem nesta empresa
    existentes = {b["id"] for b in (supabase_select("beneficios", columns="id", filters={"tenant_id": tenant_id}).data or [])}
    beneficio_ids = [bid for bid in beneficio_ids if bid in existentes]
    supabase_delete("ficha_beneficios", filters={"ficha_id": ficha_id})
    if beneficio_ids:
        rows = [{"ficha_id": ficha_id, "beneficio_id": bid} for bid in beneficio_ids]
        client = get_supabase_client()
        client.table("ficha_beneficios").insert(rows).execute()
