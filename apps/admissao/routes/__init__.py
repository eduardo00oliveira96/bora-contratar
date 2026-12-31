"""Rotas do módulo: `BLUEPRINTS` é o que o app.py registra."""
from apps.admissao.routes.admissao import admissao_bp
from apps.admissao.routes.admissao_publica import admissao_publica_bp

BLUEPRINTS = [admissao_bp, admissao_publica_bp]
