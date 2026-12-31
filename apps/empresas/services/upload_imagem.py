import logging
import time
import uuid
from apps.core.conexao_supabase import get_supabase_client

logger = logging.getLogger(__name__)

BUCKET_NAME = "empresas"
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB

# Tipos aceitos, identificados pelo CONTEÚDO do arquivo (os primeiros bytes),
# e não pelo nome ou pelo Content-Type enviado pelo navegador, que o usuário controla.
# SVG fica de fora de propósito: pode carregar scripts.
def detectar_imagem(conteudo: bytes):
    """Devolve (content_type, extensão) se os bytes forem PNG, JPEG ou WEBP; senão None."""
    if conteudo.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", "png"
    if conteudo.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", "jpg"
    if conteudo[:4] == b"RIFF" and conteudo[8:12] == b"WEBP":
        return "image/webp", "webp"
    return None


def upload_imagem_empresa(file_storage, pasta="logos"):
    """
    Faz upload de uma imagem para o bucket 'empresas' e retorna a URL pública.
    Retorna None se o arquivo não for uma imagem PNG/JPEG/WEBP válida ou passar de 5 MB.
    """
    if not file_storage or file_storage.filename == '':
        return None

    conteudo = file_storage.read(MAX_FILE_SIZE + 1)
    if len(conteudo) > MAX_FILE_SIZE:
        return None

    tipo = detectar_imagem(conteudo)
    if not tipo:
        return None
    content_type, ext = tipo

    # Nome gerado pelo servidor: o nome enviado não entra no caminho
    pasta = pasta if pasta in ("logos", "banners") else "logos"
    caminho = f"{pasta}/{int(time.time())}_{uuid.uuid4().hex}.{ext}"

    try:
        client = get_supabase_client()
        # Nota: O bucket 'empresas' deve estar configurado como público no Supabase
        client.storage.from_(BUCKET_NAME).upload(
            path=caminho,
            file=conteudo,
            file_options={"content-type": content_type},
        )
        return client.storage.from_(BUCKET_NAME).get_public_url(caminho)
    except Exception as e:
        logger.error("Erro ao fazer upload de imagem para Supabase Storage: %s", e)
        return None
