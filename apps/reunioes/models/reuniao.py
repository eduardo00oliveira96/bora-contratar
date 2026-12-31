"""Reuniões 1:1 entre gestor e colaborador."""
from datetime import date

from apps.core.conexao_supabase import (
    delete_tenant, get_tenant_id, select_tenant, supabase_insert, supabase_select_all, update_tenant,
)
from apps.colaboradores.models.colaborador import RH, _data, get_colaborador, get_por_usuario, visiveis

STATUS_ROTULO = {"agendada": "Agendada", "realizada": "Realizada", "cancelada": "Cancelada"}
RESPONSAVEIS = {"gestor": "Gestor", "colaborador": "Colaborador"}


def _hora(valor):
    valor = (valor or "").strip()
    if not valor:
        return None
    try:
        h, m = valor.split(":")[:2]
        if not (0 <= int(h) < 24 and 0 <= int(m) < 60):
            raise ValueError
    except ValueError:
        raise ValueError("Horário inválido.")
    return f"{int(h):02d}:{int(m):02d}"


def papel_na_reuniao(reuniao, colab, usuario):
    """'gestor' (quem conduz), 'colaborador' (o próprio), 'rh' (só leitura) ou None."""
    uid = usuario["id"]
    if usuario.get("papel") == "colaborador":
        return "colaborador" if colab.get("usuario_id") == uid else None
    if reuniao.get("gestor_id") == uid or colab.get("gestor_id") == uid:
        return "gestor"
    return "rh" if usuario.get("papel") in RH else None


def agendar(colab, usuario, data):
    """Só o gestor do colaborador (ou o RH, em nome dele) agenda. ValueError com mensagem para quem agenda."""
    if colab["status"] != "ativo":
        raise ValueError("Colaborador desligado.")
    if usuario.get("papel") not in RH and colab.get("gestor_id") != usuario["id"]:
        raise ValueError("Só o gestor do colaborador agenda o 1:1.")
    dia = _data(data.get("data"), "Data")
    if not dia:
        raise ValueError("Informe a data.")
    return supabase_insert("reunioes", {
        "tenant_id": get_tenant_id(), "colaborador_id": colab["id"], "gestor_id": colab.get("gestor_id") or usuario["id"],
        "data": dia, "hora": _hora(data.get("hora")), "pauta": (data.get("pauta") or "").strip()[:3000],
    }).data[0]


def get_reuniao(reuniao_id):
    r = select_tenant("reunioes", filters={"id": reuniao_id}, limit=1)
    return r[0] if r else None


def abrir(reuniao_id, usuario):
    """(reunião, colaborador, papel) para quem pode ver; None para os demais. As notas privadas só chegam ao gestor da reunião."""
    r = get_reuniao(reuniao_id)
    colab = r and get_colaborador(r["colaborador_id"])
    papel = colab and papel_na_reuniao(r, colab, usuario)
    if not papel:
        return None
    if r.get("gestor_id") != usuario["id"]:
        r = {**r, "notas_privadas": ""}
    r["acoes"] = select_tenant("reuniao_acoes", filters={"reuniao_id": r["id"]}, order_by="created_at", ascending=True)
    return r, colab, papel


def listar(usuario, colaborador_id=None):
    """1:1 que o usuário pode ver, com o nome do colaborador. Próximas primeiro, depois as passadas."""
    filtros = {"tenant_id": get_tenant_id()}
    if colaborador_id:
        filtros["colaborador_id"] = colaborador_id
    colabs = visiveis(usuario)
    ids, nomes = {c["id"] for c in colabs}, {c["id"]: c["nome"] for c in colabs}
    linhas = [r for r in supabase_select_all("reunioes", filters=filtros, order_by="data", ascending=False) if r["colaborador_id"] in ids]
    for r in linhas:
        r["colaborador_nome"] = nomes.get(r["colaborador_id"])
    hoje = date.today().isoformat()
    proximas = sorted((r for r in linhas if r["status"] == "agendada" and r["data"] >= hoje), key=lambda r: (r["data"], r["hora"] or ""))
    return proximas + [r for r in linhas if r not in proximas]


def resumo(usuario):
    """Para o painel do colaborador: próximo 1:1 agendado e quantas ações dele estão em aberto."""
    reunioes = listar(usuario)
    hoje = date.today().isoformat()
    proximo = next((r for r in reunioes if r["status"] == "agendada" and r["data"] >= hoje), None)
    ids = [r["id"] for r in reunioes if r["status"] != "cancelada"]
    acoes = supabase_select_all("reuniao_acoes", columns="id", filters={"tenant_id": get_tenant_id(), "responsavel": "colaborador", "concluida": False},
                                in_filters={"reuniao_id": ids}) if ids else []
    return {"proximo": proximo, "acoes_abertas": len(acoes)}


def meu_colaborador(usuario):
    return get_por_usuario(usuario["id"])


def _editavel(reuniao):
    if reuniao["status"] != "agendada":
        raise ValueError("Esta reunião não está mais agendada.")


def salvar_pauta(reuniao, pauta):
    _editavel(reuniao)
    update_tenant("reunioes", {"pauta": (pauta or "").strip()[:3000], "updated_at": "now()"}, filters={"id": reuniao["id"]})


def reagendar(reuniao, data):
    _editavel(reuniao)
    dia = _data(data.get("data"), "Data")
    if not dia:
        raise ValueError("Informe a data.")
    update_tenant("reunioes", {"data": dia, "hora": _hora(data.get("hora")), "updated_at": "now()"}, filters={"id": reuniao["id"]})


def concluir(reuniao, notas, notas_privadas):
    _editavel(reuniao)
    update_tenant("reunioes", {"status": "realizada", "notas": (notas or "").strip()[:5000], "notas_privadas": (notas_privadas or "").strip()[:5000],
                               "concluida_em": "now()", "updated_at": "now()"}, filters={"id": reuniao["id"]})


def cancelar(reuniao):
    _editavel(reuniao)
    update_tenant("reunioes", {"status": "cancelada", "updated_at": "now()"}, filters={"id": reuniao["id"]})


def adicionar_acao(reuniao, texto, responsavel):
    texto = (texto or "").strip()[:300]
    if not texto or responsavel not in RESPONSAVEIS or reuniao["status"] == "cancelada":
        raise ValueError("Escreva a ação e escolha quem é o responsável.")
    supabase_insert("reuniao_acoes", {"tenant_id": reuniao["tenant_id"], "reuniao_id": reuniao["id"], "texto": texto, "responsavel": responsavel})


def alternar_acao(reuniao, acao_id):
    a = next((a for a in reuniao["acoes"] if a["id"] == acao_id), None)
    if not a:
        raise ValueError("Ação não encontrada.")
    update_tenant("reuniao_acoes", {"concluida": not a["concluida"]}, filters={"id": acao_id})


def remover_acao(reuniao, acao_id):
    if any(a["id"] == acao_id for a in reuniao["acoes"]):
        delete_tenant("reuniao_acoes", filters={"id": acao_id})
