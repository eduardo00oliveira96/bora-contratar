"""Ponto de entrada para servidores de produção.

Exemplo (Linux):  APP_ENV=production gunicorn -w 3 -b 0.0.0.0:8000 wsgi:app
Exemplo (Windows): waitress-serve --listen=127.0.0.1:8000 --ident= wsgi:app
"""
from dotenv import load_dotenv

load_dotenv()

from app import create_app  # noqa: E402
from apps.candidaturas.ia.agente_avaliar_cv import aquecer, iniciar_recuperacao  # noqa: E402

app = create_app()
aquecer()
iniciar_recuperacao(app)
