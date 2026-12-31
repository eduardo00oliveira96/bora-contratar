"""Dados extras dos formulários de vaga e de ficha técnica (catálogo de benefícios e modelos de admissão)."""
from apps.admissao.models.admissao_modelo import listar_modelos
from apps.vagas.models.beneficio import listar_beneficios, get_beneficios_da_vaga


def beneficios_do_form(vaga):
    """Catálogo da empresa e os ids já marcados na vaga (o vínculo é por id em vaga_beneficios)."""
    marcados = {b["id"] for b in get_beneficios_da_vaga(vaga["id"])} if vaga else set()
    return {"beneficios_opcoes": listar_beneficios(), "beneficios_marcados": marcados}


def modelos_do_form(selecionado=None):
    return {"modelos": listar_modelos(), "modelo_selecionado": selecionado}
