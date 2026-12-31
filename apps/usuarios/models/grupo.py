"""Grupos de permissões da empresa. Escritas sempre confirmam que o grupo e os usuários são do tenant."""
from apps.core.conexao_supabase import (get_tenant_id, select_tenant, supabase_insert, supabase_delete,
                                       supabase_select, update_tenant, delete_tenant)
from apps.core.permissoes import chaves_validas


def listar_grupos():
    grupos = select_tenant("grupos", order_by="nome", ascending=True)
    perms, membros = {}, {}
    for r in select_tenant("grupo_permissoes"):
        perms.setdefault(r["grupo_id"], []).append(r["permissao"])
    for r in select_tenant("usuario_grupos"):
        membros.setdefault(r["grupo_id"], []).append(r["usuario_id"])
    for g in grupos:
        g["permissoes"] = sorted(perms.get(g["id"], []))
        g["membros"] = membros.get(g["id"], [])
    return grupos


def buscar_grupo(grupo_id):
    return next((g for g in listar_grupos() if g["id"] == str(grupo_id)), None)


def _gravar_permissoes_e_membros(grupo_id, tenant_id, permissoes, usuario_ids):
    delete_tenant("grupo_permissoes", {"grupo_id": grupo_id})
    delete_tenant("usuario_grupos", {"grupo_id": grupo_id})
    for chave in chaves_validas(permissoes):
        supabase_insert("grupo_permissoes", {"grupo_id": grupo_id, "tenant_id": tenant_id, "permissao": chave})
    validos = {u["id"] for u in select_tenant("usuarios", columns="id")}
    for uid in sorted(set(usuario_ids) & validos):
        supabase_insert("usuario_grupos", {"grupo_id": grupo_id, "tenant_id": tenant_id, "usuario_id": uid})


def criar_grupo(nome, descricao, permissoes, usuario_ids):
    """Devolve o id do grupo, ou None se o nome já existe."""
    tenant_id = get_tenant_id()
    nome = (nome or "").strip()[:80]
    if not tenant_id or not nome or any(g["nome"].lower() == nome.lower() for g in select_tenant("grupos", columns="nome")):
        return None
    grupo_id = supabase_insert("grupos", {"tenant_id": tenant_id, "nome": nome, "descricao": (descricao or "").strip()[:300]}).data[0]["id"]
    _gravar_permissoes_e_membros(grupo_id, tenant_id, permissoes, usuario_ids)
    return grupo_id


def editar_grupo(grupo_id, nome, descricao, permissoes, usuario_ids):
    """False se o grupo não é da empresa ou o nome já é de outro grupo."""
    tenant_id = get_tenant_id()
    nome = (nome or "").strip()[:80]
    if not tenant_id or not nome or not select_tenant("grupos", filters={"id": str(grupo_id)}, columns="id", limit=1):
        return False
    if any(g["nome"].lower() == nome.lower() and g["id"] != str(grupo_id) for g in select_tenant("grupos", columns="id,nome")):
        return False
    update_tenant("grupos", {"nome": nome, "descricao": (descricao or "").strip()[:300]}, filters={"id": str(grupo_id)})
    _gravar_permissoes_e_membros(str(grupo_id), tenant_id, permissoes, usuario_ids)
    return True


def excluir_grupo(grupo_id):
    delete_tenant("grupos", {"id": str(grupo_id)})  # as permissões e os vínculos saem em cascata


def permissoes_do_usuario(usuario_id, tenant_id):
    """Chaves de permissão que os grupos do usuário concedem. Lista vazia se a tabela ainda não existe."""
    try:
        gids = [r["grupo_id"] for r in supabase_select("usuario_grupos", columns="grupo_id",
                                                       filters={"usuario_id": usuario_id, "tenant_id": tenant_id}).data or []]
        if not gids:
            return []
        rows = supabase_select("grupo_permissoes", columns="permissao", filters={"tenant_id": tenant_id},
                               in_filters={"grupo_id": gids}).data or []
        return chaves_validas(r["permissao"] for r in rows)
    except Exception:
        return []
