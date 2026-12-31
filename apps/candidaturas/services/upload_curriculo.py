import logging
import os
import time
import uuid
from werkzeug.utils import secure_filename
from apps.core.conexao_supabase import get_supabase_client

logger = logging.getLogger(__name__)

BUCKET_NAME = "curriculos"
ALLOWED_EXTENSIONS = {'.pdf'}
MAX_FILE_SIZE = 10 * 1024 * 1024


def upload_curriculo(file_storage):
    if not file_storage or file_storage.filename == '':
        return None

    ext = os.path.splitext(file_storage.filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return None

    file_content = file_storage.read()
    if len(file_content) > MAX_FILE_SIZE:
        return None

    if file_content[:4] != b'%PDF':
        return None

    file_storage.seek(0)

    filename = secure_filename(file_storage.filename)
    safe_filename = f"{int(time.time())}_{uuid.uuid4().hex[:8]}_{filename}"

    try:
        client = get_supabase_client()
        client.storage.from_(BUCKET_NAME).upload(
            path=safe_filename,
            file=file_content,
            file_options={"content-type": "application/pdf"}
        )
        return safe_filename
    except Exception as e:
        logger.error("Erro ao fazer upload para Supabase Storage: %s", e)
        return None


def get_curriculo_url(file_path, expires_in=3600):
    if not file_path:
        return None
    try:
        client = get_supabase_client()
        result = client.storage.from_(BUCKET_NAME).create_signed_url(
            file_path,
            expires_in
        )
        return result.get("signedURL")
    except Exception as e:
        logger.error("Erro ao gerar URL signed: %s", e)
        return None



def remover_curriculos(caminhos):
    """Apaga os arquivos do armazenamento. Devolve os caminhos que falharam (lista vazia = tudo removido)."""
    falhas = []
    for caminho in caminhos:
        try:
            get_supabase_client().storage.from_(BUCKET_NAME).remove([caminho])
        except Exception as e:
            logger.error("Erro ao remover currículo %s: %s", caminho, e)
            falhas.append(caminho)
    return falhas
