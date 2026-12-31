"""Rotas do módulo: `BLUEPRINTS` é o que o app.py registra."""
from apps.espaco.routes.espaco import espaco_bp
from apps.espaco.routes.mural import mural_bp

BLUEPRINTS = [espaco_bp, mural_bp]
