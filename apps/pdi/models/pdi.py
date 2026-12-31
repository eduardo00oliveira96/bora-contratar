"""PDI: plano de desenvolvimento individual, com metas que o gestor e o colaborador acompanham."""
from datetime import date

from apps.core.conexao_supabase import (
    delete_tenant, get_tenant_id, select_tenant, supabase_insert, supabase_select_all, update_tenant,
)
from apps.colaboradores.models.colaborador import RH, _data, visiveis

STATUS_ROTULO = {"ativo": "Ativo", "concluido": "Concluído", "cancelado": "Cancelado"}
META_ROTULO = {"pendente": "A fazer", "em_andamento": "Em andamento", "concluida": "Concluída"}


def papel_no_pdi(colab, usuario):
    """'colaborador' (o dono), 'gestor' (o gestor dele, ou o RH, que conduz o plano) ou None."""
    if usuario.get("papel") == "colaborador":
        return "colaborador" if colab.get("usuario_id") == usuario["id"] else None
    return "gestor" if usuario.get("papel") in RH or colab.get("gestor_id") == usuario["id"] else None


def _periodo(data):
    inicio, fim = _data(data.get("inicio"), "Início"), _data(data.get("fim"), "Fim")
    if not inicio or not fim:
        raise ValueError("Informe o início e o fim do plano.")
    if fim < inicio:
        raise ValueError("O fim do plano não pode ser antes do início.")
    return inicio, fim


def _campos(data):
    titulo = (data.get("titulo") or "").strip()[:150]
    if not titulo:
        raise ValueError("Informe o título do plano.")
    inicio, fim = _periodo(data)
    return {"titulo": titulo, "objetivo": (data.get("objetivo") or "").strip()[:3000], "inicio": inicio, "fim": fim}


def criar(colab, usuario, data):
    if colab["status"] != "ativo":
        raise ValueError("Colaborador desligado.")
    if papel_no_pdi(colab, usuario) != "gestor":
        raise ValueError("Só o gestor do colaborador ou o RH cria o PDI.")
    campos = _campos(data)
    if ativo_do_colaborador(colab["id"]):
        raise ValueError("Este colaborador já tem um PDI ativo. Encerre o atual antes de criar outro.")
    try:
        return supabase_insert("pdis", {**campos, "tenant_id": get_tenant_id(), "colaborador_id": colab["id"]}).data[0]
    except Exception:
        if ativo_do_colaborador(colab["id"]):  # dois cliques ao mesmo tempo: o índice único barrou o segundo
            raise ValueError("Este colaborador já tem um PDI ativo.")
        raise


def ativo_do_colaborador(colaborador_id):
    r = select_tenant("pdis", filters={"colaborador_id": colaborador_id, "status": "ativo"}, limit=1)
    return r[0] if r else None


def abrir(pdi_id, usuario):
    """(pdi, colaborador, papel) com as metas dentro do pdi, ou None se não existe ou o usuário não participa."""
    from apps.colaboradores.models.colaborador import get_colaborador
    r = select_tenant("pdis", filters={"id": pdi_id}, limit=1)
    colab = r and get_colaborador(r[0]["colaborador_id"])
    papel = colab and papel_no_pdi(colab, usuario)
    if not papel:
        return None
    pdi = r[0]
    pdi["metas"] = select_tenant("pdi_metas", filters={"pdi_id": pdi["id"]}, order_by="created_at", ascending=True)
    pdi["progresso"] = _progresso(pdi["metas"])
    return pdi, colab, papel


def _progresso(metas):
    return round(100 * sum(1 for m in metas if m["status"] == "concluida") / len(metas)) if metas else 0


def listar(usuario):
    """PDIs que o usuário pode ver, com nome do colaborador e progresso. Ativos primeiro."""
    colabs = visiveis(usuario)
    nomes = {c["id"]: c["nome"] for c in colabs}
    pdis = [p for p in supabase_select_all("pdis", filters={"tenant_id": get_tenant_id()}, order_by="created_at") if p["colaborador_id"] in nomes]
    metas = supabase_select_all("pdi_metas", columns="pdi_id,status", filters={"tenant_id": get_tenant_id()}, in_filters={"pdi_id": [p["id"] for p in pdis]}) if pdis else []
    for p in pdis:
        p["colaborador_nome"] = nomes[p["colaborador_id"]]
        p["progresso"] = _progresso([m for m in metas if m["pdi_id"] == p["id"]])
    return sorted(pdis, key=lambda p: p["status"] != "ativo")


def _ativo(pdi):
    if pdi["status"] != "ativo":
        raise ValueError("Este PDI está encerrado.")


def editar(pdi, data):
    _ativo(pdi)
    update_tenant("pdis", {**_campos(data), "updated_at": "now()"}, filters={"id": pdi["id"]})


def encerrar(pdi, concluido):
    _ativo(pdi)
    update_tenant("pdis", {"status": "concluido" if concluido else "cancelado", "encerrado_em": "now()", "updated_at": "now()"}, filters={"id": pdi["id"]})


def adicionar_meta(pdi, usuario_id, data):
    _ativo(pdi)
    titulo = (data.get("titulo") or "").strip()[:200]
    if not titulo:
        raise ValueError("Informe a meta.")
    supabase_insert("pdi_metas", {"tenant_id": pdi["tenant_id"], "pdi_id": pdi["id"], "titulo": titulo, "criada_por": usuario_id,
                                  "descricao": (data.get("descricao") or "").strip()[:2000], "prazo": _data(data.get("prazo"), "Prazo")})


def _meta(pdi, meta_id):
    m = next((m for m in pdi["metas"] if m["id"] == meta_id), None)
    if not m:
        raise ValueError("Meta não encontrada.")
    return m


def mudar_status_meta(pdi, meta_id, status):
    _ativo(pdi)
    _meta(pdi, meta_id)
    if status not in META_ROTULO:
        raise ValueError("Situação inválida.")
    update_tenant("pdi_metas", {"status": status, "concluida_em": "now()" if status == "concluida" else None}, filters={"id": meta_id})


def remover_meta(pdi, meta_id):
    _ativo(pdi)
    _meta(pdi, meta_id)
    delete_tenant("pdi_metas", filters={"id": meta_id})


def resumo(colaborador_id):
    """Para o painel do colaborador: PDI ativo, progresso e metas abertas/atrasadas. None se não há PDI ativo."""
    pdi = ativo_do_colaborador(colaborador_id)
    if not pdi:
        return None
    metas = select_tenant("pdi_metas", filters={"pdi_id": pdi["id"]})
    return {"pdi": pdi, "progresso": _progresso(metas), "abertas": sum(1 for m in metas if m["status"] != "concluida"),
            "atrasadas": sum(1 for m in metas if atrasada(m))}


def atrasada(meta, hoje=None):
    return bool(meta.get("prazo")) and meta["status"] != "concluida" and meta["prazo"] < (hoje or date.today()).isoformat()
