import logging
from apps.core.conexao_supabase import get_supabase_client

logger = logging.getLogger(__name__)


def adicionar_lista_espera(email, nome=None, empresa=None):
    """Registra um interessado. Retorna 'ok', 'duplicado' ou 'erro'."""
    email = email.strip().lower()
    client = get_supabase_client()
    try:
        client.table("lista_espera").insert({
            "email": email,
            "nome": nome or None,
            "empresa": empresa or None,
            "consentimento": True,
        }).execute()
        return "ok"
    except Exception as e:
        # O índice único de e-mail recusa o repetido
        if "duplicate" in str(e).lower() or "23505" in str(e):
            return "duplicado"
        logger.error("Erro ao salvar lista de espera: %s", e)
        return "erro"
