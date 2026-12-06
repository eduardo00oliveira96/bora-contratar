"""Ponto de entrada para servidores de produção.

Exemplo (Linux):  APP_ENV=production gunicorn -w 3 -b 0.0.0.0:8000 wsgi:app
"""
from dotenv import load_dotenv

load_dotenv()

from app import create_app  # noqa: E402

app = create_app()
