from flask import Blueprint, g, render_template

from models.colaborador import RH, get_por_usuario
from models.mural import LEITORES, PRESENCAS, TIPOS, aniversarios, feed
from models.usuario import buscar_usuario_por_id
from src.decorators import role_required

espaco_bp = Blueprint('espaco', __name__)


@espaco_bp.route('/')
@role_required(*LEITORES)
def inicio():
    colab = get_por_usuario(g.usuario["id"])
    gestor = buscar_usuario_por_id(colab["gestor_id"]) if colab and colab.get("gestor_id") else None
    return render_template('espaco/inicio.html', colab=colab, gestor=gestor, posts=feed(g.usuario["id"], rh=g.usuario["papel"] in RH), tipos=TIPOS, presencas=PRESENCAS, datas=aniversarios(),
                           rh=g.usuario["papel"] in RH)
