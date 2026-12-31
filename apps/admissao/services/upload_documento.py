"""Documentos de admissão no bucket PRIVADO 'admissoes'. O nome do arquivo e o tipo são decididos aqui, nunca pelo usuário."""
import logging
import uuid

from apps.core.conexao_supabase import get_supabase_client

logger = logging.getLogger(__name__)

BUCKET = "admissoes"
MAX_BYTES = 5 * 1024 * 1024


def detectar_documento(conteudo: bytes):
    """(content_type, extensão) se os bytes forem PDF, JPEG ou PNG; senão None."""
    if conteudo.startswith(b"%PDF-"):
        return "application/pdf", "pdf"
    if conteudo.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", "jpg"
    if conteudo.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", "png"
    return None


def enviar_documento(file_storage, tenant_id, admissao_id):
    """Grava o arquivo em {tenant}/{admissão}/{uuid}.ext. Devolve (caminho, mime, tamanho) ou None se inválido."""
    if not file_storage or not file_storage.filename:
        return None
    conteudo = file_storage.read(MAX_BYTES + 1)
    tipo = detectar_documento(conteudo)
    if not tipo or len(conteudo) > MAX_BYTES:
        return None
    mime, ext = tipo
    caminho = f"{tenant_id}/{admissao_id}/{uuid.uuid4().hex}.{ext}"
    try:
        get_supabase_client().storage.from_(BUCKET).upload(
            path=caminho, file=conteudo, file_options={"content-type": mime})
    except Exception:
        logger.exception("Falha ao enviar documento de admissão")
        return None
    return caminho, mime, len(conteudo)


def url_assinada(caminho, tenant_id, segundos=60):
    """Link temporário de download. Recusa caminho de outra empresa."""
    if not caminho.startswith(f"{tenant_id}/"):
        return None
    return get_supabase_client().storage.from_(BUCKET).create_signed_url(caminho, segundos).get("signedURL")


def apagar_documentos(caminhos):
    if caminhos:
        get_supabase_client().storage.from_(BUCKET).remove(list(caminhos))
