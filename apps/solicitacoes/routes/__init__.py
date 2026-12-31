"""Rotas do módulo: `BLUEPRINTS` é o que o app.py registra."""
from apps.solicitacoes.routes.solicitacao import solicitacao_bp
from apps.solicitacoes.routes.admin import solicitacoes_admin_bp

BLUEPRINTS = [solicitacao_bp, solicitacoes_admin_bp]
