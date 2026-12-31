import logging
from apps.core.conexao_supabase import select_tenant, update_tenant, delete_tenant, get_supabase_client, get_tenant_id, supabase_select, supabase_insert, supabase_update

logger = logging.getLogger(__name__)

def criar_etapas_padrao(vaga_id):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return
    etapas = [
        {"tenant_id": tenant_id, "vaga_id": vaga_id, "titulo": "Entrevista RH", "ordem": 1, "responsavel_papel": "rh"},
        {"tenant_id": tenant_id, "vaga_id": vaga_id, "titulo": "Entrevista Gestor", "ordem": 2, "responsavel_papel": "gestor"},
    ]
    supabase_insert("etapas_entrevista", etapas)


def copiar_etapas_da_ficha(vaga_id, ficha_id):
    """Cria as etapas padrão (RH + Gestor) e marca na vaga se a ficha pede pipeline personalizado.

    shortcut: etapas personalizadas por ficha ainda não existem (falta uma tabela etapas_ficha);
    até lá, as duas opções criam as mesmas etapas.
    """
    tenant_id = get_tenant_id()
    if not tenant_id:
        return
    ficha = supabase_select("fichas_tecnicas", filters={"id": ficha_id, "tenant_id": tenant_id}, limit=1)
    if ficha.data:
        tipo = "pre_definido" if ficha.data[0].get("pipeline_personalizado") else "manual"
        supabase_update("vagas", {"pipeline_tipo": tipo}, filters={"id": vaga_id, "tenant_id": tenant_id})
    criar_etapas_padrao(vaga_id)


def get_etapas_da_vaga(vaga_id):
    return select_tenant("etapas_entrevista", filters={"vaga_id": vaga_id}, order_by="ordem", ascending=True)


def adicionar_etapa(vaga_id, titulo, descricao="", responsavel_papel=None):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return None
    ultima = supabase_select("etapas_entrevista", columns="ordem", filters={"vaga_id": vaga_id, "tenant_id": tenant_id}, order_by="ordem", ascending=False, limit=1)
    prox_ordem = (ultima.data[0]["ordem"] + 1) if ultima.data else 1
    payload = {
        "tenant_id": tenant_id,
        "vaga_id": vaga_id,
        "titulo": titulo,
        "descricao": descricao,
        "ordem": prox_ordem,
        "responsavel_papel": responsavel_papel,
    }
    result = supabase_insert("etapas_entrevista", payload)
    etapa = result.data[0] if result.data else None
    if etapa:
        # Quem já está em entrevistas ganha a etapa nova; sem isso nunca chegaria ao total de etapas aprovadas
        em_andamento = supabase_select("candidaturas", columns="id",
                                       filters={"vaga_id": vaga_id, "tenant_id": tenant_id, "status": "Em_Entrevistas"}).data or []
        if em_andamento:
            supabase_insert("entrevistas_candidato", [
                {"candidatura_id": c["id"], "etapa_id": etapa["id"], "tenant_id": tenant_id, "status": "pendente"}
                for c in em_andamento])
    return etapa


def remover_etapa(etapa_id):
    delete_tenant("etapas_entrevista", filters={"id": etapa_id})


def get_etapa_by_id(etapa_id):
    linhas = select_tenant("etapas_entrevista", filters={"id": etapa_id}, limit=1)
    return linhas[0] if linhas else None


def get_entrevista_com_vaga(entrevista_id):
    """Busca um registro de entrevistas_candidato com o vaga_id da etapa associada."""
    tenant_id = get_tenant_id()
    if not tenant_id:
        return None
    client = get_supabase_client()
    result = client.table("entrevistas_candidato").select("*, etapas_entrevista!entrevistas_candidato_etapa_id_fkey!inner(vaga_id)").eq("id", str(entrevista_id)).eq("tenant_id", tenant_id).limit(1).execute()
    return result.data[0] if result.data else None


def iniciar_entrevistas_candidato(candidatura_id, vaga_id, agendado_para=None):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return []
    client = get_supabase_client()
    cid = str(candidatura_id)
    vid = str(vaga_id)

    # Só quem foi selecionado (ou já está em entrevistas, para reagendar) entra: reprovado e contratado não voltam
    atual = client.table("candidaturas").select("status").eq("id", cid).eq("tenant_id", tenant_id).limit(1).execute()
    if not atual.data or atual.data[0]["status"] not in ("Selecionado", "Em_Entrevistas"):
        return []

    existentes = client.table("entrevistas_candidato").select("id, etapa_id, status").eq("candidatura_id", cid).eq("tenant_id", tenant_id).execute()
    if existentes.data:
        ids = [r["id"] for r in existentes.data]
        if agendado_para:
            primeiro = None
            for r in existentes.data:
                if r.get("status") in ("pendente", "agendado"):
                    primeiro = r
                    break
            if primeiro:
                client.table("entrevistas_candidato").update({
                    "status": "agendado",
                    "agendado_para": agendado_para,
                }).eq("id", primeiro["id"]).eq("tenant_id", tenant_id).execute()
        client.table("candidaturas").update({"status": "Em_Entrevistas", "updated_at": "now()"}).eq("id", cid).eq("tenant_id", tenant_id).execute()
        return ids

    etapas = client.table("etapas_entrevista").select("*").eq("vaga_id", vid).eq("tenant_id", tenant_id).order("ordem", desc=False).execute()
    if not etapas.data:
        criar_etapas_padrao(vid)
        etapas = client.table("etapas_entrevista").select("*").eq("vaga_id", vid).eq("tenant_id", tenant_id).order("ordem", desc=False).execute()

    client.table("entrevistas_candidato").delete().eq("candidatura_id", cid).eq("tenant_id", tenant_id).execute()

    ids = []
    for i, etapa in enumerate(etapas.data):
        payload = {
            "candidatura_id": cid,
            "etapa_id": etapa["id"],
            "tenant_id": tenant_id,
            "status": "agendado" if (agendado_para and i == 0) else "pendente",
        }
        if agendado_para and i == 0:
            payload["agendado_para"] = agendado_para
        result = client.table("entrevistas_candidato").insert(payload).execute()
        inserted_id = result.data[0]["id"] if result.data else None
        if inserted_id:
            ids.append(inserted_id)
        else:
            query = client.table("entrevistas_candidato").select("id").eq("candidatura_id", cid).eq("etapa_id", etapa["id"]).eq("tenant_id", tenant_id).limit(1).execute()
            if query.data:
                ids.append(query.data[0]["id"])

    if ids:
        client.table("candidaturas").update({"status": "Em_Entrevistas", "updated_at": "now()"}).eq("id", cid).eq("tenant_id", tenant_id).execute()

    return ids


def get_progresso_candidato(candidatura_id):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return []
    client = get_supabase_client()
    result = client.table("entrevistas_candidato").select("*, etapas_entrevista!entrevistas_candidato_etapa_id_fkey(titulo, ordem, responsavel_papel)").eq("candidatura_id", candidatura_id).eq("tenant_id", tenant_id).order("ordem", desc=False, foreign_table="etapas_entrevista").execute()
    return result.data if result.data else []


def _nome_candidato(client, candidatura_id, tenant_id):
    """Nome do candidato da candidatura (o nome fica na tabela candidatos), ou None se não existir."""
    r = (client.table("candidaturas").select("candidatos!candidaturas_candidato_id_fkey(nome)")
         .eq("id", candidatura_id).eq("tenant_id", tenant_id).limit(1).execute())
    if not r.data:
        return None
    return (r.data[0].get("candidatos") or {}).get("nome", "")


def avancar_etapa(entrevista_id, status, feedback="", entrevistador_id=None, agendado_para=None):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return
    client = get_supabase_client()
    
    # Busca dados atuais antes do update para saber vaga_id e candidatura_id
    entrevista_atual = client.table("entrevistas_candidato").select("*, etapas_entrevista!entrevistas_candidato_etapa_id_fkey!inner(vaga_id, ordem, titulo, responsavel_papel)").eq("id", entrevista_id).eq("tenant_id", tenant_id).limit(1).execute()
    if not entrevista_atual.data:
        logger.warning(f"Entrevista {entrevista_id} não encontrada para avançar.")
        return

    vaga_id = entrevista_atual.data[0]["etapas_entrevista"]["vaga_id"]
    candidatura_id = entrevista_atual.data[0]["candidatura_id"]
    ordem_atual = entrevista_atual.data[0]["etapas_entrevista"]["ordem"]

    payload = {
        "status": status,
        "realizado_em": "now()",
    }
    if feedback:
        payload["feedback"] = feedback
    if entrevistador_id:
        payload["entrevistador_id"] = entrevistador_id
    
    # 1. Atualiza a etapa atual
    client.table("entrevistas_candidato").update(payload).eq("id", entrevista_id).eq("tenant_id", tenant_id).execute()

    if status == "reprovado":
        client.table("candidaturas").update({"status": "Reprovado", "updated_at": "now()"}).eq("id", candidatura_id).eq("tenant_id", tenant_id).execute()
        from apps.notificacoes.models.notificacao import notificar_candidato_reprovado
        vaga_info = client.table("vagas").select("id, titulo").eq("id", vaga_id).eq("tenant_id", tenant_id).limit(1).execute()
        cand_nome = _nome_candidato(client, candidatura_id, tenant_id)
        if vaga_info.data and cand_nome is not None:
            notificar_candidato_reprovado(
                {"id": vaga_id, "titulo": vaga_info.data[0].get("titulo", "")},
                cand_nome,
                candidatura_id
            )
        return

    if status == "aprovado":
        # 2. Agendar próxima etapa se data fornecida
        if agendado_para:
            proxima_etapa = client.table("etapas_entrevista").select("id, titulo").eq("vaga_id", vaga_id).eq("tenant_id", tenant_id).gt("ordem", ordem_atual).order("ordem", desc=False).limit(1).execute()
            if proxima_etapa.data:
                proxima_etapa_id = proxima_etapa.data[0]["id"]
                prox_titulo = proxima_etapa.data[0]["titulo"]
                
                # Busca registro da próxima entrevista do candidato
                prox_res = client.table("entrevistas_candidato").select("id").eq("candidatura_id", candidatura_id).eq("etapa_id", proxima_etapa_id).eq("tenant_id", tenant_id).limit(1).execute()
                
                if prox_res.data:
                    prox_ent_id = prox_res.data[0]["id"]
                    client.table("entrevistas_candidato").update({
                        "status": "agendado", 
                        "agendado_para": agendado_para
                    }).eq("id", prox_ent_id).eq("tenant_id", tenant_id).execute()
                    
                    # Atualiza campo denormalizado na candidatura
                    client.table("candidaturas").update({
                        "etapa_entrevista": prox_titulo,
                        "updated_at": "now()"
                    }).eq("id", candidatura_id).eq("tenant_id", tenant_id).execute()

                    # NOTIFICAÇÃO: RH agendou com gestor (ou próxima etapa)
                    try:
                        from apps.notificacoes.models.notificacao import notificar_entrevista_agendada
                        from apps.vagas.models.vaga import get_vaga_by_id
                        vaga_obj = get_vaga_by_id(vaga_id)
                        cand_nome = _nome_candidato(client, candidatura_id, tenant_id)
                        if vaga_obj and cand_nome is not None:
                            notificar_entrevista_agendada(
                                vaga_obj, cand_nome, prox_ent_id, agendado_para, candidatura_id
                            )
                    except Exception as e:
                        logger.error(f"Erro ao notificar agendamento em avancar_etapa: {e}")

        # 3. Verifica se concluiu todas
        etapas = client.table("etapas_entrevista").select("id").eq("vaga_id", vaga_id).eq("tenant_id", tenant_id).order("ordem", desc=False).execute()
        total = len(etapas.data or [])
        
        aprovadas_res = client.table("entrevistas_candidato").select("id").eq("candidatura_id", candidatura_id).eq("tenant_id", tenant_id).eq("status", "aprovado").execute()
        if len(aprovadas_res.data or []) >= total:
            client.table("candidaturas").update({"status": "Aprovado_Entrevistas", "updated_at": "now()"}).eq("id", candidatura_id).eq("tenant_id", tenant_id).execute()
            from apps.notificacoes.models.notificacao import notificar_candidato_aprovado
            vaga_info = client.table("vagas").select("id, titulo").eq("id", vaga_id).eq("tenant_id", tenant_id).limit(1).execute()
            cand_nome = _nome_candidato(client, candidatura_id, tenant_id)
            if vaga_info.data and cand_nome is not None:
                notificar_candidato_aprovado(
                    {"id": vaga_id, "titulo": vaga_info.data[0].get("titulo", "")},
                    cand_nome,
                    candidatura_id
                )


STATUS_EM_ENTREVISTA = ("Em_Entrevistas", "Aprovado_Entrevistas")


def get_vagas_entrevistas_resumo():
    """Vagas com atividade de entrevista, já com as contagens que a lista exibe.

    Substitui um laço que fazia, por vaga, 3 consultas (e mais 1 por candidato
    para o progresso) só para contar. Aqui são 3 a 4 consultas no total,
    independentemente de quantas vagas e candidaturas existam.
    """
    from apps.core.conexao_supabase import supabase_select_all
    from apps.vagas.models.vaga import get_all_vagas_status

    tenant_id = get_tenant_id()
    if not tenant_id:
        return []

    # 1) Uma leitura leve das candidaturas relevantes (só vaga e status)
    cands = supabase_select_all(
        "candidaturas", columns="vaga_id,status",
        filters={"tenant_id": tenant_id},
        in_filters={"status": ["Selecionado", *STATUS_EM_ENTREVISTA]},
    )
    em_entrevista, selecionados = {}, {}
    for c in cands:
        vid = c.get("vaga_id")
        if not vid:
            continue
        alvo = selecionados if c["status"] == "Selecionado" else em_entrevista
        alvo[vid] = alvo.get(vid, 0) + 1

    # 2) Vagas: as "em entrevistas" + as que têm candidatos selecionados/em entrevista
    vagas = get_all_vagas_status(["em_entrevistas"])
    ids = {v["id"] for v in vagas}
    faltantes = [vid for vid in {*em_entrevista, *selecionados} if vid not in ids]
    for i in range(0, len(faltantes), 100):  # em blocos, para não estourar a URL
        extras = supabase_select(
            "vagas", filters={"tenant_id": tenant_id},
            in_filters={"id": faltantes[i:i + 100]},
        )
        vagas.extend(extras.data or [])

    # 3) Quantidade de etapas por vaga, numa só leitura
    etapas = {}
    for row in supabase_select_all("etapas_entrevista", columns="vaga_id", filters={"tenant_id": tenant_id}):
        etapas[row["vaga_id"]] = etapas.get(row["vaga_id"], 0) + 1

    for v in vagas:
        v["candidatos_entrevista"] = em_entrevista.get(v["id"], 0)
        v["candidatos_selecionados"] = selecionados.get(v["id"], 0)
        v["etapas"] = etapas.get(v["id"], 0)
        v["tem_selecionados"] = v["candidatos_selecionados"] > 0
    return vagas


def get_candidatos_selecionados(vaga_id):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return []
    result = supabase_select(
        "candidaturas",
        columns="*, candidatos!candidaturas_candidato_id_fkey(nome, email)",
        filters={"vaga_id": vaga_id, "tenant_id": tenant_id, "status": "Selecionado"},
        order_by="nota",
        ascending=False,
    )

    data = result.data if result.data else []
    for row in data:
        cand = row.pop("candidatos", {}) or {}
        row["nome"] = cand.get("nome", "")
        row["email"] = cand.get("email", "")
    return data

def get_candidatos_pipeline_por_vaga(vaga_id):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return {"etapas": [], "colunas": {}}
    client = get_supabase_client()

    etapas = client.table("etapas_entrevista").select("*").eq("vaga_id", vaga_id).eq("tenant_id", tenant_id).order("ordem", desc=False).execute()
    etapas = etapas.data or []

    candidaturas = client.table("candidaturas").select("*, candidatos!candidaturas_candidato_id_fkey(nome, email)").eq("vaga_id", vaga_id).eq("tenant_id", tenant_id).in_("status", ["Selecionado", "Em_Entrevistas", "Aprovado_Entrevistas", "Reprovado", "Contratado", "Banco_Talentos"]).order("nota", desc=True, nullsfirst=False).execute()
    candidaturas = candidaturas.data or []

    colunas = {}
    for etapa in etapas:
        colunas[f"etapa_{etapa['id']}"] = {"id": f"etapa_{etapa['id']}", "tipo": "etapa", "etapa": etapa, "candidatos": []}
    colunas["aprovado"] = {"id": "aprovado", "tipo": "final", "titulo": "Aprovado", "icone": "fa-check-circle", "cor": "emerald", "candidatos": []}
    colunas["reprovado"] = {"id": "reprovado", "tipo": "final", "titulo": "Reprovado", "icone": "fa-xmark-circle", "cor": "red", "candidatos": []}
    colunas["banco_talentos"] = {"id": "banco_talentos", "tipo": "final", "titulo": "Banco de Talentos", "icone": "fa-star", "cor": "amber", "candidatos": []}
    colunas["contratado"] = {"id": "contratado", "tipo": "final", "titulo": "Contratado", "icone": "fa-handshake", "cor": "blue", "candidatos": []}

    # Progresso de todos os candidatos em poucas consultas (em blocos, para a URL não estourar)
    progresso_por_candidatura = {}
    ids = [c["id"] for c in candidaturas]
    for i in range(0, len(ids), 100):
        linhas = client.table("entrevistas_candidato").select(
            "*, etapas_entrevista!entrevistas_candidato_etapa_id_fkey(titulo, ordem)"
        ).in_("candidatura_id", ids[i:i + 100]).eq("tenant_id", tenant_id).execute().data or []
        for p in linhas:
            progresso_por_candidatura.setdefault(p["candidatura_id"], []).append(p)

    for c in candidaturas:
        cand = c.pop("candidatos", {}) or {}
        c["nome"] = cand.get("nome", "")
        c["email"] = cand.get("email", "")

        # Na ordem das etapas: a "etapa atual" é a primeira que ainda não terminou
        c["progresso"] = sorted(progresso_por_candidatura.get(c["id"], []),
                                key=lambda p: (p.get("etapas_entrevista") or {}).get("ordem", 0))

        c["pendente_entrevista_id"] = None
        for p in c["progresso"]:
            if p["status"] in ("pendente", "agendado"):
                c["pendente_entrevista_id"] = p["id"]
                break

        coluna_id = None
        if c["status"] == "Selecionado":
            continue
        elif c["status"] == "Contratado":
            coluna_id = "contratado"
        elif c["status"] == "Reprovado":
            coluna_id = "reprovado"
        elif c["status"] == "Banco_Talentos":
            coluna_id = "banco_talentos"
        elif c["status"] == "Aprovado_Entrevistas":
            coluna_id = "aprovado"
        else:
            etapa_atual_id = None
            tem_reprovado = False
            for p in c["progresso"]:
                if p["status"] in ("pendente", "agendado", "realizado") and etapa_atual_id is None:
                    etapa_atual_id = p["etapa_id"]
                if p["status"] == "reprovado":
                    tem_reprovado = True
            if tem_reprovado:
                coluna_id = "reprovado"
            elif etapa_atual_id:
                coluna_id = f"etapa_{etapa_atual_id}"
            elif c["progresso"]:
                coluna_id = "aprovado"

        if coluna_id and coluna_id in colunas:
            colunas[coluna_id]["candidatos"].append(c)

    return {"etapas": etapas, "colunas": colunas}

def agendar_entrevista(entrevista_id, agendado_para):
    update_tenant("entrevistas_candidato", {"status": "agendado", "agendado_para": agendado_para}, filters={"id": entrevista_id})


def get_agendamentos():
    tenant_id = get_tenant_id()
    if not tenant_id:
        return []
    client = get_supabase_client()
    
    # Query otimizada com join para candidaturas e candidatos para evitar N+1 queries
    result = client.table("entrevistas_candidato") \
        .select("*, etapas_entrevista!entrevistas_candidato_etapa_id_fkey(*), candidaturas!entrevistas_candidato_candidatura_id_fkey!inner(vaga_id, vagas!candidaturas_vaga_id_fkey!inner(titulo), candidatos!candidaturas_candidato_id_fkey!inner(nome, email))") \
        .eq("tenant_id", tenant_id) \
        .eq("status", "agendado") \
        .not_.is_("agendado_para", "null") \
        .order("agendado_para", desc=False) \
        .execute()
        
    data = result.data or []
    out = []
    for row in data:
        etapa = row.pop("etapas_entrevista", {}) or {}
        cand_rel = row.pop("candidaturas", {}) or {}
        vaga_rel = cand_rel.pop("vagas", {}) or {}
        pessoal_rel = cand_rel.pop("candidatos", {}) or {}
        
        out.append({
            "id": row["id"],
            "candidatura_id": row["candidatura_id"],
            "status": row["status"],
            "feedback": row.get("feedback"),
            "agendado_para": row.get("agendado_para"),
            "realizado_em": row.get("realizado_em"),
            "entrevistador_id": row.get("entrevistador_id"),
            "etapa_titulo": etapa.get("titulo", ""),
            "etapa_ordem": etapa.get("ordem", 0),
            "responsavel_papel": etapa.get("responsavel_papel", ""),
            "candidato_nome": pessoal_rel.get("nome", cand_rel.get("nome", "")),
            "candidato_email": pessoal_rel.get("email", ""),
            "vaga_id": cand_rel.get("vaga_id", ""),
            "vaga_titulo": vaga_rel.get("titulo", ""),
        })
    return out


def reagendar_entrevista(entrevista_id, agendado_para):
    update_tenant("entrevistas_candidato", {
        "status": "agendado",
        "agendado_para": agendado_para,
    }, filters={"id": entrevista_id})
