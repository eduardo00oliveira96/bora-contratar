import logging

from apps.core.conexao_supabase import (
    get_supabase_client, get_tenant_id, supabase_select, supabase_select_all, supabase_insert, supabase_update,
)
from apps.candidaturas.services.upload_curriculo import remover_curriculos

logger = logging.getLogger(__name__)

NOME_ANONIMO = "Candidato anonimizado"
# Dados pessoais (ou derivados do currículo) de cada candidatura. Ficam status, nota, vaga e datas, para os relatórios do funil.
CAMPOS_PESSOAIS = {"link_curriculo": None, "observacoes_rh": "", "resumo": None, "analise_detalhada": None,
                   "pontos_fortes": None, "gaps_atencao": None, "recomendacao": None, "tags": None}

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


def _limpar_notificacoes(tenant_id, nome):
    """As notificações trazem o nome do candidato dentro do texto e não apontam para ele: troca o nome pelo texto anônimo."""
    if not nome or nome == NOME_ANONIMO:
        return
    cli = get_supabase_client()
    padrao = nome.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    for n in cli.table("notificacoes").select("id, titulo, mensagem").eq("tenant_id", tenant_id).ilike("mensagem", f"%{padrao}%").execute().data or []:
        cli.table("notificacoes").update({"mensagem": n["mensagem"].replace(nome, NOME_ANONIMO)}).eq("id", n["id"]).eq("tenant_id", tenant_id).execute()


def anonimizar_candidato(candidatura_id):
    """Direito de apagar (LGPD): remove os dados pessoais do candidato desta candidatura e de todas as outras dele na empresa.
    Devolve (ok, mensagem). Recusa quem foi contratado: o cadastro do colaborador é tratado em Colaboradores/Admissões."""
    tenant_id = get_tenant_id()
    if not tenant_id:
        return False, "Sessão inválida."
    base = supabase_select("candidaturas", columns="id, candidato_id", filters={"id": candidatura_id, "tenant_id": tenant_id}, limit=1).data
    if not base or not base[0].get("candidato_id"):
        return False, "Candidato não encontrado."
    candidato_id = base[0]["candidato_id"]
    nome = (supabase_select("candidatos", columns="nome", filters={"id": candidato_id, "tenant_id": tenant_id}, limit=1).data or [{}])[0].get("nome")
    todas = supabase_select_all("candidaturas", columns="id, status, link_curriculo", filters={"candidato_id": candidato_id, "tenant_id": tenant_id})
    if any(c.get("status") == "Contratado" for c in todas):
        return False, "Este candidato foi contratado. Os dados dele seguem o cadastro de colaborador e não podem ser apagados por aqui."
    ids = [c["id"] for c in todas]
    arquivos = [c["link_curriculo"] for c in todas if c.get("link_curriculo")]

    supabase_update("candidaturas", CAMPOS_PESSOAIS, filters={"tenant_id": tenant_id}, in_filters={"id": ids})
    supabase_update("entrevistas_candidato", {"feedback": None}, in_filters={"candidatura_id": ids})  # ids já são desta empresa
    supabase_update("candidatos", {"nome": NOME_ANONIMO, "cpf": None, "telefone": None, "email": None},
                    filters={"id": candidato_id, "tenant_id": tenant_id})
    _limpar_notificacoes(tenant_id, nome)
    falhas = remover_curriculos(arquivos)
    logger.info("Candidato anonimizado (candidato %s, tenant %s, %d candidaturas, %d arquivos com falha)", candidato_id, tenant_id, len(ids), len(falhas))
    if falhas:
        return True, f"Dados apagados, mas {len(falhas)} arquivo(s) de currículo não puderam ser removidos do armazenamento. Avise o administrador do sistema."
    return True, "Dados pessoais do candidato apagados. O histórico anônimo continua nos relatórios."
