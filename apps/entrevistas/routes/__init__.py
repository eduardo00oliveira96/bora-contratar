"""Rotas do módulo: `BLUEPRINTS` é o que o app.py registra."""
from apps.entrevistas.routes.entrevista import entrevista_bp
from apps.entrevistas.routes.admin import entrevistas_admin_bp

BLUEPRINTS = [entrevista_bp, entrevistas_admin_bp]
