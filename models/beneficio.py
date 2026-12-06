from database.conexao_supabase import select_tenant, update_tenant, delete_tenant, get_tenant_id, supabase_insert

def listar_beneficios():
    return select_tenant("beneficios", order_by="nome", ascending=True)

def get_beneficio_by_id(beneficio_id):
    linhas = select_tenant("beneficios", filters={"id": beneficio_id}, limit=1)
    return linhas[0] if linhas else None

def criar_beneficio(nome):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return None
    payload = {"tenant_id": tenant_id, "nome": nome}
    result = supabase_insert("beneficios", payload)
    return result.data[0] if result.data else None

def atualizar_beneficio(beneficio_id, nome):
    update_tenant("beneficios", {"nome": nome}, filters={"id": beneficio_id})

def excluir_beneficio(beneficio_id):
    delete_tenant("beneficios", filters={"id": beneficio_id})
