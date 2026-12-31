"""Modelos de formulário de admissão (por empresa). Cada campo é um dict dentro de `campos` (jsonb)."""
import uuid

from apps.core.conexao_supabase import (
    get_tenant_id, select_tenant, supabase_insert, supabase_select, update_tenant,
)

TIPOS = {
    "texto": "Texto curto", "texto_longo": "Texto longo", "numero": "Número", "data": "Data",
    "telefone": "Telefone", "email": "E-mail", "cpf": "CPF", "selecao": "Seleção", "anexo": "Anexo (PDF/JPG/PNG)",
}
MAX_CAMPOS = 40

# Atalhos para o RH não começar do zero (ao criar o modelo padrão ou adicionar um campo pronto)
CAMPOS_PRONTOS = [
    {"rotulo": "CPF (anexo)", "tipo": "anexo", "obrigatorio": True},
    {"rotulo": "RG (anexo)", "tipo": "anexo", "obrigatorio": True},
    {"rotulo": "Comprovante de residência", "tipo": "anexo", "obrigatorio": True},
    {"rotulo": "Foto 3x4", "tipo": "anexo", "obrigatorio": True},
    {"rotulo": "Carteira de trabalho (CTPS)", "tipo": "anexo", "obrigatorio": False},
    {"rotulo": "Título de eleitor", "tipo": "anexo", "obrigatorio": False},
    {"rotulo": "Certidão de estado civil", "tipo": "anexo", "obrigatorio": False},
    {"rotulo": "Dados bancários (comprovante)", "tipo": "anexo", "obrigatorio": False},
    {"rotulo": "Telefone secundário", "tipo": "telefone", "obrigatorio": False},
]
PADRAO = ["CPF (anexo)", "RG (anexo)", "Comprovante de residência", "Foto 3x4", "Dados bancários (comprovante)"]


def normalizar_campos(campos):
    """Valida e limpa a lista de campos vinda do construtor. Levanta ValueError com mensagem para o RH."""
    if not isinstance(campos, list) or not campos:
        raise ValueError("Adicione pelo menos um campo ao formulário.")
    if len(campos) > MAX_CAMPOS:
        raise ValueError(f"Máximo de {MAX_CAMPOS} campos por formulário.")
    limpos, ids = [], set()
    for c in campos:
        if not isinstance(c, dict):
            raise ValueError("Campo inválido.")
        rotulo = str(c.get("rotulo") or "").strip()[:80]
        tipo = c.get("tipo")
        if not rotulo:
            raise ValueError("Todo campo precisa de um nome.")
        if tipo not in TIPOS:
            raise ValueError(f"Tipo inválido no campo «{rotulo}».")
        opcoes = []
        if tipo == "selecao":
            opcoes = [str(o).strip()[:80] for o in (c.get("opcoes") or []) if str(o).strip()]
            if len(opcoes) < 2:
                raise ValueError(f"O campo «{rotulo}» precisa de pelo menos 2 opções.")
        cid = str(c.get("id") or "")
        if not (cid.isalnum() and len(cid) <= 16) or cid in ids:
            cid = uuid.uuid4().hex[:8]
        ids.add(cid)
        limpos.append({
            "id": cid, "rotulo": rotulo, "tipo": tipo,
            "obrigatorio": bool(c.get("obrigatorio")), "sensivel": bool(c.get("sensivel")),
            "ajuda": str(c.get("ajuda") or "").strip()[:200], "opcoes": opcoes,
        })
    return limpos


def campos_padrao():
    return normalizar_campos([c for c in CAMPOS_PRONTOS if c["rotulo"] in PADRAO])


def listar_modelos(apenas_ativos=True):
    filtros = {"ativo": True} if apenas_ativos else None
    return select_tenant("admissao_modelos", filters=filtros, order_by="nome", ascending=True)


def get_modelo(modelo_id, tenant_id=None):
    tenant_id = tenant_id or get_tenant_id()
    if not tenant_id or not modelo_id:
        return None
    r = supabase_select("admissao_modelos", filters={"id": modelo_id, "tenant_id": tenant_id}, limit=1)
    return r.data[0] if r.data else None


def exigir_modelo(modelo_id):
    """Id do modelo se for desta empresa e estiver ativo; senão ValueError (o formulário da ficha/vaga é obrigatório)."""
    modelo = get_modelo(modelo_id)
    if not modelo or not modelo.get("ativo"):
        raise ValueError("Escolha o formulário de documentação (admissão).")
    return modelo["id"]


def criar_modelo(nome, campos):
    tenant_id = get_tenant_id()
    nome = (nome or "").strip()[:120]
    if not tenant_id or not nome:
        raise ValueError("Informe o nome do formulário.")
    r = supabase_insert("admissao_modelos", {"tenant_id": tenant_id, "nome": nome, "campos": normalizar_campos(campos)})
    return r.data[0] if r.data else None


def atualizar_modelo(modelo_id, nome, campos):
    nome = (nome or "").strip()[:120]
    if not nome:
        raise ValueError("Informe o nome do formulário.")
    update_tenant("admissao_modelos", {"nome": nome, "campos": normalizar_campos(campos), "updated_at": "now()"},
                  filters={"id": modelo_id})


def uso_do_modelo(modelo_id):
    """Quantas fichas e vagas desta empresa usam o modelo."""
    filtro = {"admissao_modelo_id": modelo_id}
    return len(select_tenant("fichas_tecnicas", filters={**filtro, "ativo": True}, columns="id")) + \
        len(select_tenant("vagas", filters=filtro, columns="id"))


def arquivar_modelo(modelo_id):
    em_uso = uso_do_modelo(modelo_id)
    if em_uso:
        raise ValueError(f"Este formulário está em uso em {em_uso} ficha(s)/vaga(s). Troque-o antes de arquivar.")
    update_tenant("admissao_modelos", {"ativo": False, "updated_at": "now()"}, filters={"id": modelo_id})


def modelo_id_da_vaga(vaga):
    """Modelo da vaga: o dela (vaga criada direto) ou o da ficha técnica de origem."""
    if vaga.get("admissao_modelo_id"):
        return vaga["admissao_modelo_id"]
    if vaga.get("ficha_tecnica_id"):
        ficha = select_tenant("fichas_tecnicas", filters={"id": vaga["ficha_tecnica_id"]}, columns="admissao_modelo_id", limit=1)
        return ficha[0]["admissao_modelo_id"] if ficha else None
    return None
