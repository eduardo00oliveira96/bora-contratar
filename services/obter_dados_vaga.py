from models.vaga import get_vaga_by_id
from src.rich_text import para_texto

def obter_dados_vaga(id_vaga, tenant_id=None):
    vaga = get_vaga_by_id(id_vaga, tenant_id=tenant_id)
    if not vaga:
        return {"resumo_vaga": {}}
    resumo_vaga = {
        "resumo_vaga": {
            "titulo": vaga.get("titulo", ""),
            "descricao": para_texto(vaga.get("descricao", "")),
            "local_trabalho": vaga.get("local_trabalho", ""),
            "contrato_trabalho": vaga.get("tipo_contrato", ""),
            "requisitos": para_texto(vaga.get("requisitos", "")),
            "habilidades": para_texto(vaga.get("habilidades", "")),
            "salario": vaga.get("salario"),
        }
    }
    return resumo_vaga
