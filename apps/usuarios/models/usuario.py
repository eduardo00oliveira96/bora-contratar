from apps.core.conexao_supabase import get_supabase_client, get_tenant_id
from apps.usuarios.models.grupo import permissoes_do_usuario

def criar_usuario(data):
    client = get_supabase_client()
    payload = {
        "tenant_id": data["tenant_id"],
        "auth_user_id": data.get("auth_user_id"),
        "nome": data["nome"],
        "email": data["email"],
        "papel": data["papel"],
        "ativo": data.get("ativo", True),
    }
    result = client.table("usuarios").insert(payload).execute()
    return result.data[0] if result.data else None

def buscar_usuario_por_auth(auth_user_id):
    client = get_supabase_client()
    result = client.table("usuarios").select("*, tenants(nome, slug)").eq("auth_user_id", auth_user_id).limit(1).execute()
    return result.data[0] if result.data else None

CAMPOS_SESSAO = ("id", "tenant_id", "nome", "email", "papel", "ativo")


def para_sessao(usuario):
    """Só o que as telas e as permissões usam; o cookie de sessão fica pequeno e sem dados desnecessários."""
    dados = {k: usuario.get(k) for k in CAMPOS_SESSAO}
    dados["tenants"] = {"nome": (usuario.get("tenants") or {}).get("nome")}
    return dados


def revalidar_usuario(usuario_id, tenant_id):
    """Relê o usuário no banco. Devolve o registro enxuto da sessão, ou None se não existe mais."""
    client = get_supabase_client()
    result = (client.table("usuarios").select("*, tenants(nome, slug)")
              .eq("id", usuario_id).eq("tenant_id", tenant_id).limit(1).execute())
    if not result.data:
        return None
    dados = para_sessao(result.data[0])
    dados["permissoes"] = permissoes_do_usuario(usuario_id, tenant_id)
    return dados


def listar_usuarios_do_tenant(tenant_id):
    client = get_supabase_client()
    result = client.table("usuarios").select("*").eq("tenant_id", tenant_id).order("created_at", desc=True).execute()
    return result.data if result.data else []

def buscar_usuario_por_id(usuario_id):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return None
    client = get_supabase_client()
    result = client.table("usuarios").select("*").eq("id", usuario_id).eq("tenant_id", tenant_id).limit(1).execute()
    return result.data[0] if result.data else None

def listar_tenants():
    client = get_supabase_client()
    result = client.table("tenants").select("*").order("created_at", desc=True).execute()
    return result.data if result.data else []

def criar_tenant(data):
    client = get_supabase_client()
    result = client.table("tenants").insert(data).execute()
    return result.data[0] if result.data else None


def atualizar_usuario(usuario_id, tenant_id, campos):
    """Atualiza só nome, papel e ativo, e só se o usuário for da empresa indicada."""
    dados = {k: v for k, v in campos.items() if k in ("nome", "papel", "ativo")}
    if dados:
        get_supabase_client().table("usuarios").update(dados).eq("id", usuario_id).eq("tenant_id", tenant_id).execute()


def buscar_usuario_do_tenant(usuario_id, tenant_id):
    result = get_supabase_client().table("usuarios").select("*").eq("id", usuario_id).eq("tenant_id", tenant_id).limit(1).execute()
    return result.data[0] if result.data else None
