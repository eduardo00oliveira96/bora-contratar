from datetime import date

from flask import Blueprint, g, render_template, url_for

from apps.colaboradores.models.colaborador import RH, get_por_usuario
from apps.feedback.models.feedback import TIPO_ROTULO, pendentes as feedbacks_pendentes
from apps.espaco.models.mural import LEITORES, PRESENCAS, TIPOS, aniversarios, feed
from apps.pdi.models.pdi import resumo as resumo_pdi
from apps.pesquisas.models.pesquisa import pendentes as pesquisas_pendentes
from apps.reunioes.models.reuniao import resumo as resumo_reunioes
from apps.usuarios.models.usuario import buscar_usuario_por_id
from apps.core.decorators import role_required

espaco_bp = Blueprint('espaco', __name__, url_prefix='/espaco')


def _painel(usuario, colab, posts):
    """O que o colaborador precisa fazer agora e o resumo de cada área, para a tela inicial dele."""
    reunioes, pdi, fb = resumo_reunioes(usuario), resumo_pdi(colab["id"]) if colab else None, feedbacks_pendentes(usuario)
    tarefas = [{"icone": "fa-solid fa-envelope-open-text", "titulo": f"Confirmar leitura: {p['titulo']}", "detalhe": "O RH pediu a sua confirmação",
                "url": url_for('espaco.inicio', _anchor=f"post-{p['id']}")}
               for p in posts if p["exige_leitura"] and not p.get("li")]
    tarefas += [{"icone": "fa-solid fa-star-half-stroke", "titulo": f"{TIPO_ROTULO[a['tipo']]}" + (f": {a['colaborador_nome']}" if a["tipo"] == "gestor" else ""),
                 "detalhe": f"{a['ciclo']['titulo']} · até {a['ciclo']['prazo'][8:10]}/{a['ciclo']['prazo'][5:7]}", "url": url_for('feedback.avaliar', id=a["id"])} for a in fb]
    tarefas += [{"icone": "fa-solid fa-square-poll-horizontal", "titulo": f"Pesquisa: {p['titulo']}", "detalhe": "Resposta anônima",
                 "url": url_for('pesquisa.responder_pesquisa', id=p["id"])} for p in pesquisas_pendentes(usuario)]
    if reunioes["acoes_abertas"]:
        n = reunioes["acoes_abertas"]
        tarefas.append({"icone": "fa-solid fa-list-check", "titulo": f"{n} ação{'' if n == 1 else 'ões'} em aberto dos seus 1:1", "detalhe": "Combinados com o seu gestor",
                        "url": url_for('reuniao.listar_reunioes')})
    if pdi and pdi["atrasadas"]:
        n = pdi["atrasadas"]
        tarefas.append({"icone": "fa-solid fa-seedling", "titulo": f"{n} meta{'' if n == 1 else 's'} do PDI com prazo vencido", "detalhe": pdi["pdi"]["titulo"],
                        "url": url_for('pdi.detalhe', id=pdi["pdi"]["id"])})
    return {"tarefas": tarefas, "reunioes": reunioes, "pdi": pdi, "feedbacks": len(fb)}


@espaco_bp.route('/')
@role_required(*LEITORES)
def inicio():
    u = g.usuario
    colab = get_por_usuario(u["id"])
    gestor = buscar_usuario_por_id(colab["gestor_id"]) if colab and colab.get("gestor_id") else None
    posts = feed(u["id"], rh=u["papel"] in RH)
    datas = aniversarios()
    hoje = date.today()
    anos_de_casa = hoje.year - int(colab["data_inicio"][:4]) if colab and colab.get("data_inicio") else None
    aniversario_hoje = any(a["dia"] == datas["hoje"] and a["nome"] == u["nome"] for a in datas["aniversariantes"])
    return render_template('espaco/inicio.html', colab=colab, gestor=gestor, posts=posts, tipos=TIPOS, presencas=PRESENCAS, datas=datas,
                           rh=u["papel"] in RH, anos_de_casa=anos_de_casa, aniversario_hoje=aniversario_hoje,
                           painel=_painel(u, colab, posts) if u["papel"] == "colaborador" else None)
