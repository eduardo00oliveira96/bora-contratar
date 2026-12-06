import os
import sys
from pathlib import Path

import pytest
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
load_dotenv(RAIZ / ".env")
os.environ.setdefault("SECRET_KEY", "teste")


def pytest_collection_modifyitems(config, items):
    """Os testes de integração usam o banco do .env (criam e apagam uma empresa temporária): só rodam se pedido."""
    if os.getenv("RODAR_INTEGRACAO") == "1":
        return
    pular = pytest.mark.skip(reason="defina RODAR_INTEGRACAO=1 para rodar contra o banco do .env")
    for item in items:
        if "integracao" in item.keywords:
            item.add_marker(pular)


@pytest.fixture(autouse=True, scope="session")
def sem_email_de_verdade():
    """O .env tem SMTP real: nenhum teste pode mandar e-mail (os endereços de teste não são nossos).

    Sessão inteira, sem desfazer a cada teste: o worker de e-mail roda em outra thread e pode
    processar a fila depois que o teste termina.
    """
    import services.email_service as es

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(es, "_enviar_email_sync", lambda *a, **k: None)
        yield
