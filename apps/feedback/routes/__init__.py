"""Rotas do módulo: `BLUEPRINTS` é o que o app.py registra."""
from apps.feedback.routes.feedback import feedback_bp

BLUEPRINTS = [feedback_bp]
