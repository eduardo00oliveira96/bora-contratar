"""Rotas do módulo: `BLUEPRINTS` é o que o app.py registra."""
from apps.notificacoes.routes.notificacao import notificacao_bp

BLUEPRINTS = [notificacao_bp]
