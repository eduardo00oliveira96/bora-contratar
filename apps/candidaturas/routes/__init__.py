"""Rotas do módulo: um blueprint (`candidaturas`, em /admin) repartido em vários arquivos."""
from flask import Blueprint
from apps.core.decorators import proteger_blueprint

candidaturas_bp = Blueprint('candidaturas', __name__, url_prefix='/admin')
proteger_blueprint(candidaturas_bp, 'admin', 'rh', 'superadmin')

from apps.candidaturas.routes import candidaturas, candidatos  # noqa: E402,F401  (registram as rotas em candidaturas_bp)

BLUEPRINTS = [candidaturas_bp]
