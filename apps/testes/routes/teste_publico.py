"""Página pública do teste comportamental: o candidato abre o link recebido e responde sem login."""
from flask import Blueprint, render_template, request

from apps.empresas.models.empresa import get_empresa_by_tenant_id
from apps.testes.models.teste_comportamental import QUESTOES, por_token, responder
from apps.core.limiter import limiter

teste_bp = Blueprint('teste', __name__, url_prefix='/teste')


@teste_bp.after_request
def cabecalhos(resp):
    """O token está na URL: nada de cache, indexação ou vazamento pelo Referer."""
    resp.headers['Cache-Control'] = 'no-store'
    resp.headers['X-Robots-Tag'] = 'noindex, nofollow'
    resp.headers['Referrer-Policy'] = 'no-referrer'
    return resp


def _invalido():
    return render_template('convite/erro.html', empresa=None,
                           mensagem="Este link expirou ou o teste já foi respondido. Se precisar, peça um novo à empresa."), 410


@teste_bp.route('/<string:token>', methods=['GET', 'POST'])
@limiter.limit("20 per minute")
def abrir(token):
    teste = por_token(token)
    if not teste:
        return _invalido()
    empresa = get_empresa_by_tenant_id(teste["tenant_id"])
    erro = None
    if request.method == 'POST':
        escolhas = []
        for i in range(len(QUESTOES)):
            v = request.form.get(f"q{i}", "")
            escolhas.append(int(v) if v.isdigit() else None)
        if responder(teste, escolhas):
            return render_template('teste/obrigado.html', empresa=empresa)
        erro = "Responda todas as perguntas para enviar."
    return render_template('teste/responder.html', empresa=empresa, questoes=QUESTOES, erro=erro,
                           marcadas={f"q{i}": request.form.get(f"q{i}") for i in range(len(QUESTOES))})
