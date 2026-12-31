import logging

from apps.candidaturas.models.candidatura import get_candidatura_by_id, update_candidatura_status
from apps.core.email_service import enviar_email, montar_corpo_email

logger = logging.getLogger(__name__)

LIMITE_LOTE = 50  # uma consulta por candidatura: acima disso a requisição demora demais
NAO_RECUSAVEIS = ("Reprovado", "Contratado")

MENSAGEM_PADRAO = (
    "Olá, {nome}!\n\n"
    "Agradecemos o seu interesse na vaga de {vaga} na {empresa} e o tempo dedicado ao processo.\n\n"
    "Depois de avaliar todas as candidaturas, seguiremos com outros perfis neste momento. "
    "Guardamos o seu contato e desejamos sucesso na sua trajetória.\n\n"
    "Um abraço,\nEquipe {empresa}"
)


def renderizar(mensagem, nome, vaga, empresa):
    """Troca só os três campos conhecidos; qualquer outra chave entre chaves fica como o RH escreveu."""
    for chave, valor in (("{nome}", nome), ("{vaga}", vaga), ("{empresa}", empresa)):
        mensagem = mensagem.replace(chave, valor or "")
    return mensagem


def carregar_recusaveis(ids):
    """Candidaturas do tenant atual que ainda podem ser recusadas, na ordem recebida (sem repetir)."""
    vistos, achadas = set(), []
    for i in ids[:LIMITE_LOTE]:
        if i in vistos:
            continue
        vistos.add(i)
        c = get_candidatura_by_id(i)  # já filtra por tenant: id de outra empresa volta None
        if c and c.get("status") not in NAO_RECUSAVEIS:
            achadas.append(c)
    return achadas


def recusar_em_lote(ids, mensagem, empresa, enviar=True):
    """Marca como Reprovado e, se pedido, avisa cada candidato. Devolve (recusados, sem_email)."""
    recusados, sem_email = 0, 0
    for c in carregar_recusaveis(ids):
        update_candidatura_status(c["id"], "Reprovado")
        recusados += 1
        if not enviar:
            continue
        if not c.get("email"):
            sem_email += 1
            continue
        corpo = montar_corpo_email("Atualização sobre a sua candidatura",
                                   renderizar(mensagem, c.get("nome"), c.get("titulo_vaga"), empresa),
                                   c.get("titulo_vaga") or "", None)
        enviar_email(c["email"], f"Sua candidatura: {c.get('titulo_vaga') or 'vaga'}", corpo)
    return recusados, sem_email


# ---- Modelos salvos por empresa (tabela modelos_email_recusa, migração 031) ----
from apps.core.conexao_supabase import get_tenant_id, select_tenant, supabase_insert, update_tenant, delete_tenant  # noqa: E402

TABELA = "modelos_email_recusa"


def listar_modelos():
    return select_tenant(TABELA, columns="id,nome,corpo", order_by="nome", ascending=True)


def salvar_modelo(nome, corpo):
    """Cria o modelo ou, se já existe um com este nome na empresa, atualiza o texto."""
    nome, corpo = (nome or "").strip()[:60], (corpo or "").strip()[:3000]
    tenant_id = get_tenant_id()
    if not (tenant_id and nome and corpo):
        return False
    if select_tenant(TABELA, columns="id", filters={"nome": nome}, limit=1):
        update_tenant(TABELA, {"corpo": corpo, "updated_at": "now()"}, filters={"nome": nome})
    else:
        supabase_insert(TABELA, {"tenant_id": tenant_id, "nome": nome, "corpo": corpo})
    return True


def excluir_modelo(modelo_id):
    delete_tenant(TABELA, filters={"id": modelo_id})
