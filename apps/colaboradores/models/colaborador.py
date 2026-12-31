"""Colaboradores: quem foi contratado (admissão concluída) ou cadastrado à mão pelo RH."""
import hashlib
import secrets
from datetime import date, datetime, timedelta, timezone

from apps.core.conexao_supabase import (
    get_tenant_id, select_tenant, supabase_insert, supabase_select, supabase_select_all, supabase_update, update_tenant,
)
from apps.usuarios.models.usuario import listar_usuarios_do_tenant

RH = ("admin", "rh", "superadmin")
PAPEIS_GESTOR = ("gestor", "rh", "admin")
STATUS_ROTULO = {"ativo": "Ativo", "desligado": "Desligado"}
CONVITE_DIAS = 7


def _data(valor, rotulo):
    """'AAAA-MM-DD' ou vazio (None). Qualquer outra coisa vira ValueError para o RH."""
    valor = (valor or "").strip()
    if not valor:
        return None
    try:
        return date.fromisoformat(valor).isoformat()
    except ValueError:
        raise ValueError(f"{rotulo} inválida.")


def _gestor_valido(gestor_id, tenant_id):
    """Id do gestor se for um usuário ativo desta empresa que pode liderar equipe; vazio vira None."""
    if not gestor_id:
        return None
    u = supabase_select("usuarios", columns="id,papel,ativo", filters={"id": gestor_id, "tenant_id": tenant_id}, limit=1).data
    if not u or u[0]["papel"] not in PAPEIS_GESTOR or not u[0].get("ativo", True):
        raise ValueError("Gestor inválido: escolha um usuário ativo da empresa.")
    return u[0]["id"]


def gestores_disponiveis():
    return [u for u in listar_usuarios_do_tenant(get_tenant_id()) if u["papel"] in PAPEIS_GESTOR and u.get("ativo", True)]


def criar_da_admissao(adm):
    """Cria o colaborador de uma admissão. Idempotente: se a candidatura já tem colaborador, devolve o existente."""
    t, cid = adm["tenant_id"], adm["candidatura_id"]

    def existente():
        r = supabase_select("colaboradores", filters={"candidatura_id": cid, "tenant_id": t}, limit=1).data
        return r[0] if r else None

    if existente():
        return existente()
    cdt = supabase_select("candidaturas", filters={"id": cid, "tenant_id": t}, limit=1).data
    if not cdt:
        raise ValueError("Candidatura da admissão não encontrada.")
    cdt = cdt[0]
    cand = (supabase_select("candidatos", columns="nome,email", filters={"id": cdt["candidato_id"], "tenant_id": t}, limit=1).data or [{}])[0]
    vaga = (supabase_select("vagas", columns="id,titulo,gestor_owner_id,previsao_inicio",
                            filters={"id": cdt["vaga_id"], "tenant_id": t}, limit=1).data or [{}])[0]
    try:
        return supabase_insert("colaboradores", {
            "tenant_id": t, "candidatura_id": cid, "vaga_id": vaga.get("id"), "gestor_id": vaga.get("gestor_owner_id"),
            "nome": cand.get("nome") or "Sem nome", "email": cand.get("email"), "cargo": vaga.get("titulo"),
            "data_inicio": vaga.get("previsao_inicio") or date.today().isoformat(),
        }).data[0]
    except Exception:
        # Duas conclusões ao mesmo tempo: o índice único barra a segunda, e ela só devolve a que já existe
        if existente():
            return existente()
        raise


def criar_manual(data):
    """Cadastro à mão (quem já trabalhava na empresa). Levanta ValueError com mensagem para o RH."""
    t = get_tenant_id()
    nome = (data.get("nome") or "").strip()[:120]
    if not t or not nome:
        raise ValueError("Informe o nome do colaborador.")
    return supabase_insert("colaboradores", {
        "tenant_id": t, "nome": nome, "email": (data.get("email") or "").strip()[:160] or None,
        "cargo": (data.get("cargo") or "").strip()[:120] or None,
        "area": (data.get("area") or "").strip()[:60] or None,
        "data_inicio": _data(data.get("data_inicio"), "Data de início"),
        "data_nascimento": _data(data.get("data_nascimento"), "Data de nascimento"),
        "gestor_id": _gestor_valido(data.get("gestor_id"), t),
    }).data[0]


def get_colaborador(colaborador_id):
    r = select_tenant("colaboradores", filters={"id": colaborador_id}, limit=1)
    return r[0] if r else None


def pode_ver(colab, usuario):
    """RH vê todos; gestor só quem é do time dele."""
    return usuario.get("papel") in RH or (usuario.get("papel") == "gestor" and colab.get("gestor_id") == usuario.get("id"))


def visiveis(usuario):
    """Colaboradores que o usuário enxerga nas áreas de 1:1 e PDI: o próprio, o time do gestor ou todos (RH)."""
    todos = supabase_select_all("colaboradores", columns="id,nome,gestor_id,usuario_id,status", filters={"tenant_id": get_tenant_id()})
    if usuario.get("papel") == "colaborador":
        return [c for c in todos if c["usuario_id"] == usuario["id"]]
    if usuario.get("papel") in RH:
        return todos
    return [c for c in todos if c["gestor_id"] == usuario["id"]]


def listar_colaboradores(usuario, busca="", status="ativo"):
    """Colaboradores da empresa (gestor: só o time dele), com o nome do gestor. A busca por nome é feita aqui."""
    t = get_tenant_id()
    filtros = {"tenant_id": t}
    if status in STATUS_ROTULO:
        filtros["status"] = status
    if usuario.get("papel") not in RH:
        filtros["gestor_id"] = usuario["id"]
    # shortcut: filtra o nome em Python, serve até alguns milhares de colaboradores; depois, ilike no banco
    linhas = supabase_select_all("colaboradores", filters=filtros, order_by="nome", ascending=True)
    busca = (busca or "").strip().lower()
    if busca:
        linhas = [c for c in linhas if busca in (c["nome"] or "").lower() or busca in (c.get("cargo") or "").lower()]
    nomes = {u["id"]: u["nome"] for u in listar_usuarios_do_tenant(t)}
    for c in linhas:
        c["gestor_nome"] = nomes.get(c.get("gestor_id"))
    return linhas


def atualizar(colaborador_id, data):
    t = get_tenant_id()
    campos = {
        "cargo": (data.get("cargo") or "").strip()[:120] or None,
        "area": (data.get("area") or "").strip()[:60] or None,
        "email": (data.get("email") or "").strip()[:160] or None,
        "data_inicio": _data(data.get("data_inicio"), "Data de início"),
        "data_nascimento": _data(data.get("data_nascimento"), "Data de nascimento"),
        "gestor_id": _gestor_valido(data.get("gestor_id"), t),
        "updated_at": "now()",
    }
    nome = (data.get("nome") or "").strip()[:120]
    if not nome:
        raise ValueError("Informe o nome do colaborador.")
    update_tenant("colaboradores", {**campos, "nome": nome}, filters={"id": colaborador_id})


def desligar(colaborador_id, data_desligamento=None):
    """Desliga: o login (se houver) é desativado e um convite pendente deixa de valer."""
    colab = get_colaborador(colaborador_id)
    update_tenant("colaboradores", {"status": "desligado", "desligado_em": _data(data_desligamento, "Data de desligamento") or date.today().isoformat(),
                                    "convite_hash": None, "convite_expira_em": None, "updated_at": "now()"}, filters={"id": colaborador_id})
    if colab and colab.get("usuario_id"):
        update_tenant("usuarios", {"ativo": False}, filters={"id": colab["usuario_id"]})


def reativar(colaborador_id):
    colab = get_colaborador(colaborador_id)
    update_tenant("colaboradores", {"status": "ativo", "desligado_em": None, "updated_at": "now()"}, filters={"id": colaborador_id})
    if colab and colab.get("usuario_id"):
        update_tenant("usuarios", {"ativo": True}, filters={"id": colab["usuario_id"]})


def do_candidatura(candidatura_id):
    """Colaborador criado a partir desta candidatura, ou None (usado para ligar a admissão à ficha dele)."""
    r = select_tenant("colaboradores", filters={"candidatura_id": candidatura_id}, columns="id", limit=1)
    return r[0] if r else None


# ---------- Acesso ao sistema: convite de uso único ----------

def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def gerar_convite(colaborador_id, dias=CONVITE_DIAS):
    """Novo convite (o anterior deixa de valer). Devolve o token, que só existe agora."""
    colab = get_colaborador(colaborador_id)
    if not colab or colab["status"] != "ativo":
        raise ValueError("Colaborador não encontrado ou desligado.")
    if colab.get("usuario_id"):
        raise ValueError("Este colaborador já tem acesso ao sistema.")
    if not colab.get("email"):
        raise ValueError("Cadastre o e-mail do colaborador antes: ele é o login.")
    token = secrets.token_urlsafe(32)
    expira = datetime.now(timezone.utc) + timedelta(days=max(1, min(int(dias), 30)))
    update_tenant("colaboradores", {"convite_hash": _hash(token), "convite_expira_em": expira.isoformat(), "updated_at": "now()"},
                  filters={"id": colaborador_id})
    return token


def colaborador_do_convite(token):
    """Página pública (sem login): o tenant vem do próprio registro. Só devolve se o convite ainda vale."""
    if not token or len(token) > 100:
        return None
    r = supabase_select("colaboradores", filters={"convite_hash": _hash(token)}, limit=1).data
    c = r[0] if r else None
    if not c or c["status"] != "ativo" or c.get("usuario_id") or datetime.fromisoformat(c["convite_expira_em"]) <= datetime.now(timezone.utc):
        return None
    return c


def vincular_usuario(colab, usuario_id):
    """Liga o login ao colaborador e encerra o convite (uso único)."""
    supabase_update("colaboradores", {"usuario_id": usuario_id, "convite_hash": None, "convite_expira_em": None, "updated_at": "now()"},
                    filters={"id": colab["id"], "tenant_id": colab["tenant_id"]})


def get_por_usuario(usuario_id):
    """Registro de colaborador de quem está logado (None para quem não é colaborador)."""
    r = select_tenant("colaboradores", filters={"usuario_id": usuario_id}, limit=1)
    return r[0] if r else None
