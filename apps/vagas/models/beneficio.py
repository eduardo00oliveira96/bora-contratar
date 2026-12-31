from apps.core.conexao_supabase import select_tenant, update_tenant, delete_tenant, get_tenant_id, supabase_insert, supabase_select, supabase_select_all, supabase_delete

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


def get_beneficios_da_vaga(vaga_id):
    """[{id, nome}] da vaga, pelo vínculo vaga_beneficios (sem filtro de empresa: o chamador já validou a vaga)."""
    linhas = supabase_select("vaga_beneficios", columns="beneficios!vaga_beneficios_beneficio_id_fkey(id,nome)", filters={"vaga_id": vaga_id}).data or []
    return sorted((l["beneficios"] for l in linhas if l.get("beneficios")), key=lambda b: b["nome"].lower())


def set_beneficios_da_vaga(vaga_id, beneficio_ids, tenant_id=None):
    """Troca os benefícios da vaga. Só entram ids de benefícios da mesma empresa da vaga."""
    tenant_id = tenant_id or get_tenant_id()
    if not tenant_id or not supabase_select("vagas", columns="id", filters={"id": vaga_id, "tenant_id": tenant_id}, limit=1).data:
        return
    validos = {b["id"] for b in supabase_select_all("beneficios", columns="id", filters={"tenant_id": tenant_id})}
    ids = sorted({b for b in beneficio_ids if b in validos})
    supabase_delete("vaga_beneficios", filters={"vaga_id": vaga_id})
    if ids:
        supabase_insert("vaga_beneficios", [{"vaga_id": vaga_id, "beneficio_id": b} for b in ids])


def copiar_beneficios_da_ficha(vaga_id, ficha_id):
    """A vaga nasce com os benefícios da ficha (cópia: mexer na ficha depois não muda a vaga)."""
    ids = [r["beneficio_id"] for r in supabase_select("ficha_beneficios", columns="beneficio_id", filters={"ficha_id": ficha_id}).data or []]
    set_beneficios_da_vaga(vaga_id, ids)
