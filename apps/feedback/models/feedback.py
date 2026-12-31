"""Feedback em ciclos: autoavaliação do colaborador e avaliação do gestor, com resultado liberado quando o RH encerra o ciclo."""
from datetime import date

from apps.core.conexao_supabase import (
    delete_tenant, get_tenant_id, select_tenant, supabase_insert, supabase_select_all, update_tenant,
)
from apps.colaboradores.models.colaborador import RH, _data, get_colaborador, visiveis

TIPO_ROTULO = {"auto": "Autoavaliação", "gestor": "Avaliação do gestor"}
NOTA_ROTULO = {1: "Precisa melhorar muito", 2: "Abaixo do esperado", 3: "Atende", 4: "Acima do esperado", 5: "Excelente"}


def criar_ciclo(usuario, data):
    """Abre o ciclo e já cria as avaliações de cada colaborador ativo (a lista é fixada neste momento)."""
    t = get_tenant_id()
    titulo = (data.get("titulo") or "").strip()[:150]
    prazo = _data(data.get("prazo"), "Prazo")
    if not titulo or not prazo:
        raise ValueError("Informe o título e o prazo do ciclo.")
    if prazo < date.today().isoformat():
        raise ValueError("O prazo não pode estar no passado.")
    colabs = [c for c in supabase_select_all("colaboradores", filters={"tenant_id": t, "status": "ativo"})]
    linhas = [(c["id"], "auto", c["usuario_id"]) for c in colabs if c.get("usuario_id")]
    linhas += [(c["id"], "gestor", c["gestor_id"]) for c in colabs if c.get("gestor_id")]
    if not linhas:
        raise ValueError("Nenhum colaborador elegível: é preciso ter colaboradores com acesso ao sistema ou com gestor.")
    ciclo = supabase_insert("feedback_ciclos", {"tenant_id": t, "titulo": titulo, "prazo": prazo, "criado_por": usuario["id"]}).data[0]
    try:
        supabase_insert("feedback_avaliacoes", [{"tenant_id": t, "ciclo_id": ciclo["id"], "colaborador_id": c, "tipo": tp, "avaliador_id": a} for c, tp, a in linhas])
    except Exception:
        delete_tenant("feedback_ciclos", filters={"id": ciclo["id"]})  # não deixa ciclo vazio
        raise
    return ciclo


def get_ciclo(ciclo_id):
    r = select_tenant("feedback_ciclos", filters={"id": ciclo_id}, limit=1)
    return r[0] if r else None


def encerrar_ciclo(ciclo):
    if ciclo["status"] != "aberto":
        raise ValueError("Este ciclo já foi encerrado.")
    update_tenant("feedback_ciclos", {"status": "encerrado", "encerrado_em": "now()"}, filters={"id": ciclo["id"]})


def editar_ciclo(ciclo, data):
    """Título e prazo, só enquanto o ciclo está aberto. A lista de avaliações não muda."""
    if ciclo["status"] != "aberto":
        raise ValueError("Ciclo encerrado não pode ser editado.")
    titulo = (data.get("titulo") or "").strip()[:150]
    prazo = _data(data.get("prazo"), "Prazo")
    if not titulo or not prazo:
        raise ValueError("Informe o título e o prazo do ciclo.")
    if prazo != ciclo["prazo"] and prazo < date.today().isoformat():
        raise ValueError("O prazo não pode estar no passado.")
    update_tenant("feedback_ciclos", {"titulo": titulo, "prazo": prazo}, filters={"id": ciclo["id"]})


def enviadas_do_ciclo(ciclo_id):
    return len(select_tenant("feedback_avaliacoes", columns="id", filters={"ciclo_id": ciclo_id, "status": "enviada"}))


def excluir_ciclo(ciclo):
    """Só ciclo aberto e sem nenhuma avaliação enviada (abertura por engano). Com respostas, o caminho é encerrar."""
    if ciclo["status"] != "aberto" or enviadas_do_ciclo(ciclo["id"]):
        raise ValueError("Só dá para excluir um ciclo aberto que ainda não recebeu nenhuma avaliação. Use Encerrar.")
    delete_tenant("feedback_avaliacoes", filters={"ciclo_id": ciclo["id"]})
    delete_tenant("feedback_ciclos", filters={"id": ciclo["id"]})


def listar_ciclos():
    """Ciclos da empresa com o andamento (avaliações enviadas / total)."""
    ciclos = select_tenant("feedback_ciclos", order_by="created_at")
    av = supabase_select_all("feedback_avaliacoes", columns="ciclo_id,status", filters={"tenant_id": get_tenant_id()}) if ciclos else []
    for c in ciclos:
        mine = [a for a in av if a["ciclo_id"] == c["id"]]
        c["total"], c["enviadas"] = len(mine), sum(1 for a in mine if a["status"] == "enviada")
    return ciclos


def avaliacoes_do_ciclo(ciclo_id):
    """Quadro do RH: uma linha por colaborador, com a situação da auto e da avaliação do gestor."""
    av = select_tenant("feedback_avaliacoes", filters={"ciclo_id": ciclo_id})
    nomes = {c["id"]: c["nome"] for c in supabase_select_all("colaboradores", columns="id,nome", filters={"tenant_id": get_tenant_id()})}
    quadro = {}
    for a in av:
        linha = quadro.setdefault(a["colaborador_id"], {"colaborador_id": a["colaborador_id"], "nome": nomes.get(a["colaborador_id"], "?"), "auto": None, "gestor": None})
        linha[a["tipo"]] = a["status"]
    return sorted(quadro.values(), key=lambda x: x["nome"])


def pendentes(usuario):
    """Avaliações que o usuário ainda precisa fazer, em ciclos abertos."""
    meus = select_tenant("feedback_avaliacoes", filters={"avaliador_id": usuario["id"], "status": "pendente"})
    if not meus:
        return []
    abertos = {c["id"]: c for c in select_tenant("feedback_ciclos", filters={"status": "aberto"})}
    nomes = {c["id"]: c["nome"] for c in supabase_select_all("colaboradores", columns="id,nome", filters={"tenant_id": get_tenant_id()})}
    for a in meus:
        a["ciclo"], a["colaborador_nome"] = abertos.get(a["ciclo_id"]), nomes.get(a["colaborador_id"])
    return [a for a in meus if a["ciclo"]]


def resultados(usuario):
    """Resultados já liberados (ciclos encerrados) que o usuário pode abrir: (ciclo, colaborador)."""
    encerrados = {c["id"]: c for c in select_tenant("feedback_ciclos", filters={"status": "encerrado"}, order_by="created_at")}
    colabs = {c["id"]: c for c in visiveis(usuario)}
    if not encerrados or not colabs:
        return []
    vistos = {(a["ciclo_id"], a["colaborador_id"]) for a in
              supabase_select_all("feedback_avaliacoes", columns="ciclo_id,colaborador_id", filters={"tenant_id": get_tenant_id(), "status": "enviada"})}
    return [{"ciclo": encerrados[c], "colaborador": colabs[k]} for c in encerrados for k in colabs if (c, k) in vistos]


def abrir_avaliacao(av_id, usuario):
    """(avaliação, ciclo, colaborador) só para quem é o avaliador."""
    r = select_tenant("feedback_avaliacoes", filters={"id": av_id}, limit=1)
    if not r or r[0]["avaliador_id"] != usuario["id"]:
        return None
    return r[0], get_ciclo(r[0]["ciclo_id"]), get_colaborador(r[0]["colaborador_id"])


def enviar(av, ciclo, data):
    if ciclo["status"] != "aberto":
        raise ValueError("Este ciclo já foi encerrado.")
    if av["status"] == "enviada":
        raise ValueError("Esta avaliação já foi enviada.")
    try:
        nota = int(data.get("nota"))
    except (TypeError, ValueError):
        nota = None
    if nota not in NOTA_ROTULO:
        raise ValueError("Escolha uma nota de 1 a 5.")
    update_tenant("feedback_avaliacoes", {
        "nota": nota, "status": "enviada", "enviada_em": "now()",
        "pontos_fortes": (data.get("pontos_fortes") or "").strip()[:3000], "a_desenvolver": (data.get("a_desenvolver") or "").strip()[:3000],
        "comentario": (data.get("comentario") or "").strip()[:3000]}, filters={"id": av["id"], "status": "pendente"})


def resultado(ciclo_id, colaborador_id, usuario):
    """(ciclo, colaborador, auto, gestor) com o que o usuário pode ler, ou None se não pode abrir.
    Colaborador: a própria; a do gestor só com o ciclo encerrado. Gestor: a do colaborador só depois de enviar a dele (ou no encerramento).
    RH lê tudo que foi enviado."""
    ciclo, colab = get_ciclo(ciclo_id), get_colaborador(colaborador_id)
    if not ciclo or not colab:
        return None
    papel = usuario.get("papel")
    eu_colab = papel == "colaborador" and colab.get("usuario_id") == usuario["id"]
    eu_gestor = papel != "colaborador" and colab.get("gestor_id") == usuario["id"]
    if not (eu_colab or eu_gestor or papel in RH):
        return None
    envs = {a["tipo"]: a for a in select_tenant("feedback_avaliacoes", filters={"ciclo_id": ciclo_id, "colaborador_id": colaborador_id}) if a["status"] == "enviada"}
    encerrado = ciclo["status"] == "encerrado"
    if papel in RH:
        return ciclo, colab, envs.get("auto"), envs.get("gestor")
    if eu_colab:
        return ciclo, colab, envs.get("auto"), envs.get("gestor") if encerrado else None
    return ciclo, colab, envs.get("auto") if (encerrado or "gestor" in envs) else None, envs.get("gestor")
