"""Rotas do módulo: `BLUEPRINTS` é o que o app.py registra."""
from apps.usuarios.routes.auth import auth_bp
from apps.usuarios.routes.convite import convite_bp
from apps.usuarios.routes.recuperacao import recuperar_bp
from apps.usuarios.routes.grupos import grupo_bp

BLUEPRINTS = [auth_bp, convite_bp, recuperar_bp, grupo_bp]
