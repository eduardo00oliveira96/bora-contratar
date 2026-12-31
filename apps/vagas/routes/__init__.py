"""Rotas do módulo: um blueprint (`vagas`, em /admin) repartido em vários arquivos."""
from flask import Blueprint
from apps.core.decorators import proteger_blueprint

vagas_bp = Blueprint('vagas', __name__, url_prefix='/admin')
proteger_blueprint(vagas_bp, 'admin', 'rh', 'superadmin')

from apps.vagas.routes import vagas, fichas, beneficios  # noqa: E402,F401  (registram as rotas em vagas_bp)

BLUEPRINTS = [vagas_bp]
