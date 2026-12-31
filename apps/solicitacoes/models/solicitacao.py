from apps.core.conexao_supabase import get_tenant_id, supabase_select, supabase_insert, supabase_update

# aprovacoes_solicitacao não tem coluna tenant_id: o isolamento vem da vaga, que as rotas já validam por tenant.

def adicionar_aprovador(vaga_id, usuario_id, ordem=1):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return None
    # O id vem do formulário: só vale se for um aprovador ativo desta mesma empresa
    valido = supabase_select("usuarios", columns="id",
                             filters={"id": usuario_id, "tenant_id": tenant_id, "papel": "aprovador", "ativo": True}, limit=1)
    if not valido.data:
        return None
    payload = {
        "vaga_id": vaga_id,
        "usuario_id": usuario_id,
        "ordem_aprovacao": ordem,
    }
    result = supabase_insert("aprovacoes_solicitacao", payload)
    return result.data[0] if result.data else None

def get_aprovadores_da_solicitacao(vaga_id):
    if not get_tenant_id():
        return []
    result = supabase_select(
        "aprovacoes_solicitacao",
        columns="*, usuarios!aprovacoes_solicitacao_usuario_id_fkey(nome, email, papel)",
        filters={"vaga_id": vaga_id},
        order_by="ordem_aprovacao",
        ascending=True,
    )
    return result.data or []

def registrar_parecer_aprovador(aprovacao_id, parecer, observacoes=""):
    if not get_tenant_id():
        return
    supabase_update("aprovacoes_solicitacao", {
        "parecer": parecer,
        "observacoes": observacoes,
        "respondido_em": "now()",
    }, filters={"id": aprovacao_id})

def verificar_status_aprovacao(vaga_id):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return "pendente"
    result = supabase_select("aprovacoes_solicitacao", columns="parecer", filters={"vaga_id": vaga_id})
    aprovacoes = result.data if result.data else []
    if not aprovacoes:
        return "sem_aprovadores"

    todos_responderam = all(a["parecer"] != "pendente" for a in aprovacoes)
    if not todos_responderam:
        return "pendente"

    tem_reprovado = any(a["parecer"] == "reprovado" for a in aprovacoes)
    if tem_reprovado:
        return "reprovado"

    tem_ressalvas = any(a["parecer"] == "aprovado_ressalvas" for a in aprovacoes)
    if tem_ressalvas:
        return "aprovado_ressalvas"

    return "aprovado"

def get_aprovacao_pendente(vaga_id, usuario_id):
    if not get_tenant_id():
        return None
    result = supabase_select(
        "aprovacoes_solicitacao",
        filters={"vaga_id": vaga_id, "usuario_id": usuario_id, "parecer": "pendente"},
        limit=1,
    )
    return result.data[0] if result.data else None

def listar_aprovadores_disponiveis(tenant_id):
    result = supabase_select(
        "usuarios",
        columns="id, nome, email",
        filters={"tenant_id": tenant_id, "papel": "aprovador", "ativo": True},
        order_by="nome",
        ascending=True,
    )
    return result.data if result.data else []
