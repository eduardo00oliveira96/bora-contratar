from apps.core.conexao_supabase import select_tenant, update_tenant, delete_tenant, get_tenant_id, supabase_select, supabase_insert, supabase_update
from apps.core.rich_text import sanitizar_campos
from apps.admissao.models.admissao_modelo import exigir_modelo
from apps.vagas.models.beneficio import set_beneficios_da_vaga
from apps.core.validacao import cor_hex

def get_all_vagas(active_only=False, papel=None, usuario_id=None):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return []
    filters = {"tenant_id": tenant_id}
    if papel == "gestor" and usuario_id:
        filters["gestor_owner_id"] = usuario_id
    elif active_only and papel != "rh":
        filters["status_vaga"] = "publicada"

    result = supabase_select("vagas", filters=filters, order_by="created_at", ascending=False)
    return result.data if result.data else []

def get_vaga_by_id(vaga_id, tenant_id=None):
    tenant_id = tenant_id or get_tenant_id()
    if not tenant_id:
        return None
    result = supabase_select("vagas", filters={"id": vaga_id, "tenant_id": tenant_id}, limit=1)
    return result.data[0] if result.data else None

VAGA_PUBLIC_COLUMNS = "id, tenant_id, titulo, descricao, requisitos, habilidades, local_trabalho, tipo_contrato, salario, divulgar_salario, status_vaga"

def get_vaga_public_by_id(vaga_id):
    """Busca uma vaga específica para exibição pública, sem filtro de tenant do usuário logado.

    Só retorna vagas publicadas: uma vaga em rascunho/solicitada/encerrada
    não deve ser acessível publicamente mesmo sabendo o UUID.
    """
    result = supabase_select(
        "vagas",
        columns=VAGA_PUBLIC_COLUMNS,
        filters={"id": vaga_id, "status_vaga": "publicada", "ativo": True},
        limit=1,
    )
    if not result.data:
        return None
    vaga = result.data[0]
    # Empresa que desativou a página pública não aparece, nem pelo link direto da vaga
    empresa = supabase_select("empresas", columns="ativo", filters={"tenant_id": vaga["tenant_id"]}, limit=1)
    if empresa.data and empresa.data[0].get("ativo") is False:
        return None
    return vaga

def create_vaga(data):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return None

    data = sanitizar_campos(dict(data))
    papel = data.get("papel_criador", "rh")
    status_vaga = "solicitada" if papel == "gestor" else "rascunho"

    payload = {
        "tenant_id": tenant_id,
        "titulo": data.get("titulo"),
        "descricao": data.get("descricao"),
        "local_trabalho": data.get("local_trabalho"),
        "tipo_contrato": data.get("tipo_contrato") or data.get("contrato_trabalho"),
        "requisitos": data.get("requisitos"),
        "habilidades": data.get("habilidades"),
        "salario": data.get("salario"),
        "divulgar_salario": data.get("divulgacao_salario") == "Inserir Salário",
        "user_created": data.get("user_created", "Admin"),
        "criado_por": data.get("criado_por"),
        "gestor_owner_id": data.get("gestor_owner_id"),
        "status_vaga": status_vaga,
        "admissao_modelo_id": exigir_modelo(data["admissao_modelo_id"]) if data.get("admissao_modelo_id") else None,
    }
    result = supabase_insert("vagas", payload)
    if result.data:
        set_beneficios_da_vaga(result.data[0]["id"], data.get("beneficios_ids") or [], tenant_id)
        return result.data[0]["id"]
    return None

def update_vaga(vaga_id, data):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return
    data = sanitizar_campos(dict(data))
    payload = {
        "titulo": data.get("titulo"),
        "descricao": data.get("descricao"),
        "local_trabalho": data.get("local_trabalho"),
        "tipo_contrato": data.get("tipo_contrato") or data.get("contrato_trabalho"),
        "requisitos": data.get("requisitos"),
        "habilidades": data.get("habilidades"),
        "salario": data.get("salario"),
        "divulgar_salario": data.get("divulgacao_salario") == "Inserir Salário",
        "updated_at": "now()",
    }
    if data.get("admissao_modelo_id"):
        payload["admissao_modelo_id"] = exigir_modelo(data["admissao_modelo_id"])
    supabase_update("vagas", payload, filters={"id": vaga_id, "tenant_id": tenant_id})
    if "beneficios_ids" in data:  # quem não manda a lista não apaga os benefícios
        set_beneficios_da_vaga(vaga_id, data["beneficios_ids"], tenant_id)

def close_vaga(vaga_id):
    update_tenant("vagas", {"ativo": False, "status_vaga": "encerrada", "updated_at": "now()"}, filters={"id": vaga_id})

def excluir_vaga(vaga_id):
    """Só vaga sem candidaturas: o banco apagaria em cascata candidaturas, entrevistas e admissões. Com elas, encerre."""
    # shortcut: uma candidatura que chegue entre a checagem e a exclusão vai junto; se importar, mover para uma função SQL
    if select_tenant("candidaturas", columns="id", filters={"vaga_id": vaga_id}, limit=1):
        raise ValueError("Esta vaga já recebeu candidaturas e não pode ser excluída. Encerre a vaga para manter o histórico.")
    delete_tenant("vagas", filters={"id": vaga_id})

def publicar_vaga(vaga_id):
    update_tenant("vagas", {"status_vaga": "publicada", "ativo": True, "updated_at": "now()"}, filters={"id": vaga_id})

def get_all_vagas_public():
    """Retorna todas as vagas publicadas de todos os tenants ativos, incluindo dados da empresa"""
    result = supabase_select(
        "vagas",
        columns=VAGA_PUBLIC_COLUMNS + ", created_at",
        filters={"status_vaga": "publicada", "ativo": True},
        order_by="created_at",
        ascending=False,
    )
    vagas = result.data if result.data else []

    if not vagas:
        return []

    # Busca dados da empresa para cada tenant_id único
    tenant_ids = list({v["tenant_id"] for v in vagas if v.get("tenant_id")})
    empresas_map = {}
    if tenant_ids:
        empresas_result = supabase_select("empresas", columns="tenant_id, nome, slug, logo_url, cor_primaria, ativo, cidade, estado, lat, lng", in_filters={"tenant_id": tenant_ids})
        if empresas_result.data:
            for emp in empresas_result.data:
                empresas_map[emp["tenant_id"]] = emp

    vagas = [v for v in vagas if (empresas_map.get(v.get("tenant_id")) or {}).get("ativo") is not False]

    for vaga in vagas:
        emp = empresas_map.get(vaga.get("tenant_id"))
        if emp:
            vaga["empresa_nome"] = emp.get("nome")
            vaga["empresa_slug"] = emp.get("slug")
            vaga["empresa_logo_url"] = emp.get("logo_url")
            vaga["empresa_cor_primaria"] = cor_hex(emp.get("cor_primaria"))
            cidade = (emp.get("cidade") or "").strip()
            estado = (emp.get("estado") or "").strip()
            vaga["empresa_local"] = (cidade + (" - " + estado if estado else "")) if cidade else None
            vaga["empresa_lat"], vaga["empresa_lng"] = emp.get("lat"), emp.get("lng")
        else:
            vaga["empresa_local"] = None
            vaga["empresa_lat"] = vaga["empresa_lng"] = None
            vaga["empresa_nome"] = None
            vaga["empresa_slug"] = None
            vaga["empresa_logo_url"] = None
            vaga["empresa_cor_primaria"] = None

    return vagas


def get_vagas_solicitadas():
    return select_tenant("vagas", filters={"status_vaga": "solicitada"}, order_by="created_at", ascending=False)

# ===== NOVO FLUXO DE SOLICITAÇÃO =====

def criar_solicitacao(data):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return None
    payload = {
        "tenant_id": tenant_id,
        "titulo": data.get("titulo"),
        "user_created": data.get("user_created", "Gestor"),
        "criado_por": data.get("criado_por"),
        "gestor_owner_id": data.get("gestor_owner_id"),
        "tipo_solicitacao": data.get("tipo_solicitacao"),
        "justificativa": data.get("justificativa"),
        "previsao_inicio": data.get("previsao_inicio") or None,  # data em branco chega como "" e o banco recusa
        "status_vaga": "solicitada",
    }
    result = supabase_insert("vagas", payload)
    if result.data:
        return result.data[0]["id"]
    return None

def preencher_ficha_tecnica(vaga_id, data):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return
    payload = {k: v for k, v in data.items() if v is not None and v != ""}

    if not payload:
        return
    payload["updated_at"] = "now()"
    supabase_update("vagas", payload, filters={"id": vaga_id, "tenant_id": tenant_id})

def triar_solicitacao(vaga_id, parecer_rh, observacoes=""):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return
    payload = {
        "parecer_rh": parecer_rh,
        "observacoes_rh": observacoes,
        "updated_at": "now()",
    }
    if parecer_rh == "validada":
        payload["status_vaga"] = "em_triagem"
    elif parecer_rh == "ajustes":
        payload["status_vaga"] = "ajustes_pendentes"
    elif parecer_rh == "reprovada_rh":
        payload["status_vaga"] = "encerrada"
        payload["ativo"] = False
    supabase_update("vagas", payload, filters={"id": vaga_id, "tenant_id": tenant_id})

def encaminhar_para_aprovacao(vaga_id):
    update_tenant("vagas", {"status_vaga": "aguardando_aprovacao", "updated_at": "now()"}, filters={"id": vaga_id})

def atualizar_status_vaga(vaga_id, status, extra=None):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return
    payload = {"status_vaga": status, "updated_at": "now()"}
    if extra:
        payload.update(extra)
    if status == "encerrada":
        payload["ativo"] = False
    supabase_update("vagas", payload, filters={"id": vaga_id, "tenant_id": tenant_id})

def get_solicitacoes_por_papel(papel, usuario_id, tenant_id=None):
    if not tenant_id:
        tenant_id = get_tenant_id()
    if not tenant_id:
        return []
    filters = {"tenant_id": tenant_id}
    in_filters = None

    if papel == "gestor":
        filters["gestor_owner_id"] = usuario_id
    elif papel == "aprovador":
        vagas_com_aprovacao = supabase_select("aprovacoes_solicitacao", columns="vaga_id", filters={"usuario_id": usuario_id, "parecer": "pendente"})
        vaga_ids = [r["vaga_id"] for r in vagas_com_aprovacao.data] if vagas_com_aprovacao.data else []
        if vaga_ids:
            in_filters = {"id": vaga_ids}
        else:
            return []

    result = supabase_select("vagas", filters=filters, in_filters=in_filters, order_by="created_at", ascending=False)
    return result.data if result.data else []

def get_solicitacoes_em_triagem():
    return select_tenant("vagas", filters={"status_vaga": "em_triagem"}, order_by="created_at", ascending=False)

def get_solicitacoes_aguardando_aprovacao():
    return select_tenant("vagas", filters={"status_vaga": "aguardando_aprovacao"}, order_by="created_at", ascending=False)

def get_all_vagas_status(status_list):
    return select_tenant("vagas", in_filters={"status_vaga": status_list}, order_by="created_at", ascending=False)


def get_solicitacoes_ajustes_pendentes(usuario_id):
    return select_tenant(
        "vagas",
        filters={"criado_por": usuario_id, "status_vaga": "ajustes_pendentes"},
        order_by="updated_at",
        ascending=False,
    )

def iniciar_entrevistas_vaga(vaga_id):
    update_tenant("vagas", {"status_vaga": "em_entrevistas", "updated_at": "now()"}, filters={"id": vaga_id})
