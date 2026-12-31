import logging
from apps.core.json_utils import lista_de_texto
from apps.core.conexao_supabase import select_tenant, update_tenant, get_supabase_client, get_tenant_id, supabase_select, supabase_insert, supabase_update


logger = logging.getLogger(__name__)


def _sanitizar(valor):
    if isinstance(valor, str):
        return valor.replace("\x00", "").strip()
    return valor


def create_candidatura(data, tenant_id=None):
    tenant_id = tenant_id or get_tenant_id()
    if not tenant_id:
        return None
    payload = {
        "tenant_id": tenant_id,
        "vaga_id": data.get("vaga_id"),
        "candidato_id": data.get("candidato_id"),
        "resumo": _sanitizar(data.get("resumo", "")),
        "link_curriculo": data.get("link_curriculo", ""),
    }
    result = supabase_insert("candidaturas", payload)
    if result.data:
        return result.data[0]["id"]
    return None

def update_candidatura_ai_eval(candidatura_id, nota, analise, fortes, gaps, recomendacao, tags="", tenant_id=None):
    """Grava a avaliação. Devolve True se a candidatura ainda aguardava decisão: só aí o status vira "Avaliado"."""
    tenant_id = tenant_id or get_tenant_id()
    if not tenant_id:
        return False
    payload = {
        "nota": nota,
        "analise_detalhada": analise,
        "pontos_fortes": fortes,
        "gaps_atencao": gaps,
        "recomendacao": recomendacao,
        "tags": tags,
        "updated_at": "now()",
    }
    filtros = {"id": candidatura_id, "tenant_id": tenant_id}
    if supabase_update("candidaturas", {**payload, "status": "Avaliado", "etapa_entrevista": "Pré Análise com IA"}, filters=filtros,
                       in_filters={"status": list(STATUS_REPROCESSAVEIS)}).data:
        return True
    # O RH decidiu enquanto a IA analisava: guarda a análise, sem mexer no status
    supabase_update("candidaturas", payload, filters=filtros)
    return False

def get_candidaturas_by_vaga(vaga_id):
    return select_tenant(
        "candidaturas",
        columns="*, candidatos!candidaturas_candidato_id_fkey(*)",
        filters={"vaga_id": vaga_id},
        order_by="nota",
        ascending=False,
    )

def get_candidatura_by_id(candidatura_id, tenant_id=None):
    tenant_id = tenant_id or get_tenant_id()
    if not tenant_id:
        return None
    result = supabase_select(
        "candidaturas",
        columns="*, candidatos!candidaturas_candidato_id_fkey(*), vagas!candidaturas_vaga_id_fkey(titulo)",
        filters={"id": candidatura_id, "tenant_id": tenant_id},
        limit=1,
    )
    if result.data:
        row = result.data[0]
        candidato = row.pop("candidatos", {}) or {}
        vaga = row.pop("vagas", {}) or {}
        row["nome"] = candidato.get("nome", "")
        row["cpf"] = candidato.get("cpf", "")
        row["telefone"] = candidato.get("telefone", "")
        row["email"] = candidato.get("email", "")
        row["titulo_vaga"] = vaga.get("titulo", "")
        return row
    return None

# De onde cada ação manual pode partir: quem já foi reprovado, contratado ou está em entrevista não volta por aqui
STATUS_SELECIONAVEIS = ("Pendente", "Avaliado", "Erro na Avaliação", "Banco_Talentos")
STATUS_REPROCESSAVEIS = ("Pendente", "Avaliado", "Erro na Avaliação")

def selecionar_candidato(candidatura_id):
    tenant_id = get_tenant_id()
    if tenant_id:
        supabase_update("candidaturas", {"status": "Selecionado", "updated_at": "now()"},
                        filters={"id": candidatura_id, "tenant_id": tenant_id},
                        in_filters={"status": list(STATUS_SELECIONAVEIS)})

def update_candidatura_status(candidatura_id, status):
    update_tenant("candidaturas", {"status": status, "updated_at": "now()"}, filters={"id": candidatura_id})


def contratar_candidato(candidatura_id, vaga_id):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return False
    candidatura = supabase_select(
        "candidaturas",
        columns="status, vaga_id, candidatos!candidaturas_candidato_id_fkey(nome)",
        filters={"id": candidatura_id, "tenant_id": tenant_id},
        limit=1,
    )
    if not candidatura.data or candidatura.data[0]["status"] != "Aprovado_Entrevistas":
        return False
    if str(candidatura.data[0].get("vaga_id")) != str(vaga_id):  # a candidatura tem de ser desta vaga
        return False
    candidato_nome = (candidatura.data[0].get("candidatos") or {}).get("nome", "")
    # Uma contratação por vaga (o índice único do banco cobre a corrida entre dois cliques)
    if supabase_select("candidaturas", columns="id", filters={"vaga_id": vaga_id, "tenant_id": tenant_id, "status": "Contratado"}, limit=1).data:
        return False
    try:
        supabase_update("candidaturas", {"status": "Contratado", "updated_at": "now()"}, filters={"id": candidatura_id, "tenant_id": tenant_id})
    except Exception:
        logger.exception("Contratação recusada pelo banco (vaga %s já tem contratado?)", vaga_id)
        return False
    supabase_update("vagas", {
        "status_vaga": "concluida",
        "candidatura_contratada_id": candidatura_id,
        "data_conclusao": "now()",
        "ativo": False,
        "updated_at": "now()",
    }, filters={"id": vaga_id, "tenant_id": tenant_id})
    # O aviso é secundário: falha dele não desfaz a contratação
    try:
        from apps.notificacoes.models.notificacao import notificar_candidato_contratado
        from apps.vagas.models.vaga import get_vaga_by_id
        vaga = get_vaga_by_id(vaga_id)
        if vaga:
            notificar_candidato_contratado(
                {"id": vaga_id, "titulo": vaga.get("titulo", "")},
                candidato_nome,
                candidatura_id
            )
    except Exception:
        logger.exception("Falha ao notificar contratação %s", candidatura_id)
    return True

def get_candidatura_by_cpf(cpf, vaga_id=None, tenant_id=None):
    """Candidatura mais relevante de um CPF: a da vaga informada ou, na falta dela, a mais recente.

    Antes, quando o CPF não tinha candidatura na vaga, a função baixava TODAS as candidaturas
    do tenant (com o texto dos currículos) para comparar o CPF em Python. Isso rodava em um
    endpoint público e crescia com o banco. Agora são consultas diretas: o candidato é único
    por (tenant, CPF) e a candidatura é buscada pelo id dele.
    """
    tenant_id = tenant_id or get_tenant_id()
    if not tenant_id or not cpf:
        return None

    cand = supabase_select("candidatos", filters={"tenant_id": tenant_id, "cpf": cpf}, limit=1)
    if not cand.data:
        return None
    candidato = cand.data[0]

    def _montar(row):
        row["nome"] = candidato.get("nome", "")
        row["cpf"] = candidato.get("cpf", "")
        row["telefone"] = candidato.get("telefone", "")
        row["email"] = candidato.get("email", "")
        return row

    base = {"tenant_id": tenant_id, "candidato_id": candidato["id"]}
    if vaga_id:
        r = supabase_select("candidaturas", filters={**base, "vaga_id": vaga_id}, limit=1)
        if r.data:
            return _montar(r.data[0])
    r = supabase_select("candidaturas", filters=base, order_by="created_at", ascending=False, limit=1)
    return _montar(r.data[0]) if r.data else None


def update_candidatura_erro(candidatura_id, mensagem_erro="", tenant_id=None):
    tenant_id = tenant_id or get_tenant_id()
    if not tenant_id:
        return
    payload = {
        "status": "Erro na Avaliação",
        "analise_detalhada": mensagem_erro or "Falha na avaliação por IA.",
        "updated_at": "now()",
    }
    # Só quem ainda espera a análise: a falha não desfaz uma decisão do RH
    supabase_update("candidaturas", payload, filters={"id": candidatura_id, "tenant_id": tenant_id}, in_filters={"status": ["Pendente"]})

def reset_candidatura_ai_eval(candidatura_id, tenant_id=None):
    tenant_id = tenant_id or get_tenant_id()
    if not tenant_id:
        return
    payload = {
        "status": "Pendente",
        "nota": None,
        "analise_detalhada": None,
        "pontos_fortes": None,
        "gaps_atencao": None,
        "recomendacao": None,
        "tags": None,
        "updated_at": "now()",
    }
    # Só reinicia a análise de quem ainda não entrou no funil: reprocessar não pode tirar ninguém das entrevistas
    supabase_update("candidaturas", payload, filters={"id": candidatura_id, "tenant_id": tenant_id},
                    in_filters={"status": list(STATUS_REPROCESSAVEIS)})

def mover_banco_talentos(candidatura_id):
    update_tenant("candidaturas", {"status": "Banco_Talentos", "updated_at": "now()"}, filters={"id": candidatura_id})

def update_observacoes_rh(candidatura_id, texto):
    update_tenant("candidaturas", {"observacoes_rh": texto, "updated_at": "now()"}, filters={"id": candidatura_id})

LIMITE_BUSCA = 150

COLUNAS_LISTA = ("id,nota,status,created_at,candidato_id,vaga_id,"
                 "candidatos!candidaturas_candidato_id_fkey(nome,email,cpf),"
                 "vagas!candidaturas_vaga_id_fkey(titulo)")


def _termo_seguro(texto, limite=60):
    """Deixa só o que é seguro dentro de um filtro `ilike` do PostgREST (sem vírgula, parênteses, curingas)."""
    texto = (texto or "").strip()[:limite]
    proibidos = set(",()*%_:\"'\\\n\r\t")
    return "".join(ch for ch in texto if ch not in proibidos).strip()


def _filtro_candidaturas(client, tenant_id, busca="", status=""):
    """Monta a consulta de listagem. Devolve (consulta, vazio, truncada).

    vazio: a busca não achou ninguém. truncada: a busca casou com mais de LIMITE_BUSCA candidatos ou vagas
    e só os primeiros entram no filtro (mais que isso estoura o tamanho da URL): a tela avisa para refinar.
    """
    q = client.table("candidaturas").select(COLUNAS_LISTA, count="exact").eq("tenant_id", tenant_id)
    truncada = False
    if status:
        q = q.eq("status", status)
    termo = _termo_seguro(busca)
    if termo:
        # A busca olha candidato (nome, e-mail, CPF) e título da vaga. Resolve primeiro os ids
        # (limitado) e depois filtra as candidaturas por eles.
        cands = (client.table("candidatos").select("id").eq("tenant_id", tenant_id)
                 .or_(f"nome.ilike.*{termo}*,email.ilike.*{termo}*,cpf.ilike.*{termo}*").limit(LIMITE_BUSCA + 1).execute().data or [])
        vagas = (client.table("vagas").select("id").eq("tenant_id", tenant_id)
                 .ilike("titulo", f"*{termo}*").limit(LIMITE_BUSCA + 1).execute().data or [])
        truncada = len(cands) > LIMITE_BUSCA or len(vagas) > LIMITE_BUSCA
        cands, vagas = cands[:LIMITE_BUSCA], vagas[:LIMITE_BUSCA]
        partes = []
        if cands:
            partes.append("candidato_id.in.(" + ",".join(c["id"] for c in cands) + ")")
        if vagas:
            partes.append("vaga_id.in.(" + ",".join(v["id"] for v in vagas) + ")")
        if not partes:
            return q, True, False
        q = q.or_(",".join(partes))
    return q, False, truncada


def _achatar_candidatura(row):
    cand = row.pop("candidatos", None) or {}
    vg = row.pop("vagas", None) or {}
    row["nome"] = cand.get("nome", "")
    row["cpf"] = cand.get("cpf", "")
    row["email_candidato"] = cand.get("email", "")
    row["titulo_vaga"] = vg.get("titulo", "—")
    return row


def listar_candidaturas_pagina(pagina=1, por_pagina=25, busca="", status=""):
    """Uma página de candidaturas, já filtrada. Devolve (linhas, total, busca_truncada).

    Só as colunas que a tabela mostra: antes vinha tudo (inclusive o texto inteiro do
    currículo) de todas as candidaturas, e a página passava de 700 KB com 300 registros.
    """
    tenant_id = get_tenant_id()
    if not tenant_id:
        return [], 0
    client = get_supabase_client()
    q, vazio, truncada = _filtro_candidaturas(client, tenant_id, busca, status)
    if vazio:
        return [], 0, False
    pagina = max(1, int(pagina))
    ini = (pagina - 1) * por_pagina
    try:
        res = q.order("created_at", desc=True).range(ini, ini + por_pagina - 1).execute()
    except Exception as e:
        if "PGRST103" not in str(e):  # "faixa fora do total": a página pedida passa do fim
            raise
        # Só o total, para a rota poder levar o usuário à última página
        q2, _, _ = _filtro_candidaturas(client, tenant_id, busca, status)
        return [], (q2.limit(1).execute().count or 0), truncada
    return [_achatar_candidatura(r) for r in (res.data or [])], (res.count or 0), truncada


def iterar_candidaturas(busca="", status="", tenant_id=None):
    """Todas as candidaturas do filtro, página a página (para exportar sem estourar o limite de 1000).

    `tenant_id` deve ser passado por quem chama: este gerador roda depois de a resposta ser
    montada, quando o contexto da requisição já não existe e get_tenant_id() cairia no tenant padrão.
    """
    if not tenant_id:
        return
    client = get_supabase_client()
    q, vazio, _ = _filtro_candidaturas(client, tenant_id, busca, status)
    if vazio:
        return
    ini, passo = 0, 1000
    while True:
        lote = q.order("created_at", desc=True).range(ini, ini + passo - 1).execute().data or []
        for r in lote:
            yield _achatar_candidatura(r)
        if len(lote) < passo:
            return
        ini += passo


def get_banco_talentos():
    tenant_id = get_tenant_id()
    if not tenant_id:
        return []
    # Candidaturas com status 'Banco_Talentos'. Só as colunas que a tela usa (sem o texto do
    # currículo) e todas as páginas, para não truncar em 1000 linhas.
    from apps.core.conexao_supabase import supabase_select_all
    data = supabase_select_all(
        "candidaturas",
        columns="id,nota,tags,status,updated_at,candidato_id,vaga_id,"
                "candidatos!candidaturas_candidato_id_fkey(nome,cpf,telefone,email),"
                "vagas!candidaturas_vaga_id_fkey(titulo)",
        filters={"tenant_id": tenant_id, "status": "Banco_Talentos"},
        order_by="updated_at",
        ascending=False,
    )
    for row in data:
        cand = row.pop("candidatos", {}) or {}
        vg = row.pop("vagas", {}) or {}
        row["nome"] = cand.get("nome", "")
        row["cpf"] = cand.get("cpf", "")
        row["telefone"] = cand.get("telefone", "")
        row["email_candidato"] = cand.get("email", "")
        row["titulo_vaga"] = vg.get("titulo", "—")

        # Faz parse das tags que vêm como string "['Python', 'Django']" do Supabase
        row["tags_lista"] = lista_de_texto(row.get("tags"))
    return data


def vincular_candidato_a_vaga(candidatura_id, nova_vaga_id):
    """Inscreve o candidato em outra vaga. Devolve (id, criada); (None, False) se não deu.

    A nota não vai junto: ela vale para a vaga antiga. Quem chama manda avaliar a candidatura criada.
    """
    tenant_id = get_tenant_id()
    if not tenant_id:
        return None, False

    # Busca a candidatura de origem no banco de talentos
    old_cand = get_candidatura_by_id(candidatura_id)
    if not old_cand:
        return None, False

    # Garante que a vaga de destino pertence ao mesmo tenant (evita vincular
    # um candidato a uma vaga de outro tenant via IDOR).
    from apps.vagas.models.vaga import get_vaga_by_id
    if not get_vaga_by_id(nova_vaga_id):
        return None, False

    # Evita duplicidade de candidatura para o mesmo candidato na mesma vaga
    existing = supabase_select(
        "candidaturas",
        columns="id",
        filters={"tenant_id": tenant_id, "vaga_id": nova_vaga_id, "candidato_id": old_cand.get("candidato_id")},
        limit=1,
    )
    if existing.data:
        return existing.data[0]["id"], False

    payload = {
        "tenant_id": tenant_id,
        "vaga_id": nova_vaga_id,
        "candidato_id": old_cand.get("candidato_id"),
        "resumo": old_cand.get("resumo", ""),
        "link_curriculo": old_cand.get("link_curriculo", ""),
        "status": "Pendente",
    }

    result = supabase_insert("candidaturas", payload)
    if result.data:
        return result.data[0]["id"], True
    return None, False


def reivindicar_pendentes(minutos=10):
    """Análises paradas há mais de `minutos`, de todas as empresas. Uso interno do servidor, nunca de uma rota.

    O próprio UPDATE reserva as linhas (updated_at = agora): com vários processos no ar, só um pega cada uma.
    """
    from datetime import datetime, timedelta, timezone
    limite = (datetime.now(timezone.utc) - timedelta(minutes=minutos)).isoformat()
    return (get_supabase_client().table("candidaturas").update({"updated_at": "now()"})
            .eq("status", "Pendente").not_.is_("resumo", "null").lt("updated_at", limite).execute().data or [])


def get_candidaturas_pendentes_reprocessar(horas=2):
    """Candidaturas em Pendente, com currículo extraído, há mais de `horas`: a avaliação de IA morreu."""
    tenant_id = get_tenant_id()
    if not tenant_id:
        return []
    from datetime import datetime, timedelta, timezone
    # O PostgREST não avalia expressões SQL como "now() - interval": o limite é calculado aqui.
    limite = (datetime.now(timezone.utc) - timedelta(hours=horas)).isoformat()
    client = get_supabase_client()
    try:
        result = client.table("candidaturas") \
            .select("*, candidatos!candidaturas_candidato_id_fkey(nome, email), vagas!candidaturas_vaga_id_fkey(titulo)") \
            .eq("tenant_id", tenant_id) \
            .eq("status", "Pendente") \
            .not_.is_("resumo", "null") \
            .lt("created_at", limite) \
            .order("created_at", desc=False) \
            .execute()
        data = result.data if result.data else []
        for row in data:
            cand = row.pop("candidatos", {}) or {}
            vg = row.pop("vagas", {}) or {}
            row["nome"] = cand.get("nome", "")
            row["email_candidato"] = cand.get("email", "")
            row["titulo_vaga"] = vg.get("titulo", "?")
        return data
    except Exception as e:
        logger.error(f"Erro ao buscar candidaturas pendentes: {e}", exc_info=True)
        return []
