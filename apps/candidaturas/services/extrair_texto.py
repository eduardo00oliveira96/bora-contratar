import fitz
import logging

logger = logging.getLogger(__name__)

def limpar_texto(texto):
    if not texto:
        return ""
    return texto.replace("\u0000", "").strip()

def extrair_texto_pdf(origem):
    """Texto do PDF. `origem` é um caminho ou os bytes do arquivo."""
    texto = ""
    doc = None
    try:
        doc = fitz.open(stream=origem, filetype="pdf") if isinstance(origem, bytes) else fitz.open(origem)
        for pagina in doc:
            texto += pagina.get_text()
    except Exception as e:
        logger.error("Erro ao abrir ou extrair texto do PDF: %s", e, exc_info=True)
    finally:
        if doc:
            try:
                doc.close()
            except Exception:
                pass
    return limpar_texto(texto)