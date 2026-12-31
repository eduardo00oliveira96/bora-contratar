"""Imagens e anexos do mural no bucket PRIVADO 'mural'. Tipo e nome no armazenamento são decididos aqui, pelo conteúdo."""
import logging
import re
import uuid

from apps.core.conexao_supabase import get_supabase_client
from apps.admissao.services.upload_documento import detectar_documento
from apps.empresas.services.upload_imagem import detectar_imagem

logger = logging.getLogger(__name__)

BUCKET = "mural"
MAX_BYTES = 3 * 1024 * 1024
MAX_ARQUIVOS = 4  # por publicação; 4 x 3 MB cabe no limite de 16 MB da requisição


def _tipo(conteudo):
    return detectar_imagem(conteudo) or detectar_documento(conteudo)  # PNG, JPEG, WEBP ou PDF


def nome_para_exibir(nome):
    """Só para mostrar: sem pasta, sem caracteres de controle, curto. Nunca entra no caminho do armazenamento."""
    nome = re.sub(r"[\x00-\x1f\x7f]", "", (nome or "").replace("\\", "/").rsplit("/", 1)[-1]).strip()
    return nome[:80] or "arquivo"


def enviar(file_storage, tenant_id, post_id):
    """Grava em {tenant}/{post}/{uuid}.ext. Devolve dict para a tabela ou None se o arquivo for inválido."""
    if not file_storage or not file_storage.filename:
        return None
    conteudo = file_storage.read(MAX_BYTES + 1)
    tipo = _tipo(conteudo)
    if not tipo or len(conteudo) > MAX_BYTES:
        return None
    mime, ext = tipo
    caminho = f"{tenant_id}/{post_id}/{uuid.uuid4().hex}.{ext}"
    try:
        get_supabase_client().storage.from_(BUCKET).upload(path=caminho, file=conteudo, file_options={"content-type": mime})
    except Exception:
        logger.exception("Falha ao enviar arquivo do mural")
        return None
    return {"caminho": caminho, "nome": nome_para_exibir(file_storage.filename), "mime": mime, "tamanho": len(conteudo)}


def url_assinada(caminho, tenant_id, segundos=120):
    if not caminho.startswith(f"{tenant_id}/"):
        return None
    return get_supabase_client().storage.from_(BUCKET).create_signed_url(caminho, segundos).get("signedURL")


def apagar(caminhos):
    if caminhos:
        get_supabase_client().storage.from_(BUCKET).remove(list(caminhos))
