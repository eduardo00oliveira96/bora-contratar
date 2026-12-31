"""Pesquisas internas (clima etc.). As respostas são anônimas: ver supabase/migrations/032_pesquisas.sql."""
from collections import Counter
from datetime import date

from apps.core.conexao_supabase import (
    delete_tenant, get_tenant_id, select_tenant, supabase_insert, supabase_select_all, update_tenant,
)
from apps.colaboradores.models.colaborador import RH, _data, get_por_usuario

PARTICIPANTES = ("colaborador", "gestor", *RH)
ESCALA = {1: "Discordo totalmente", 2: "Discordo", 3: "Neutro", 4: "Concordo", 5: "Concordo totalmente"}
TIPO_ROTULO = {"escala": "Escala de 1 a 5", "escolha": "Escolha uma opção", "texto": "Texto livre"}
MIN_RESPOSTAS = 5  # com menos participantes o resultado deixa a pessoa identificável: não é mostrado
MAX_PERGUNTAS = 40

MODELO_CLIMA = (
    "Sinto orgulho de trabalhar nesta empresa.",
    "Entendo como o meu trabalho contribui para os resultados da empresa.",
    "Tenho as ferramentas e os recursos de que preciso para fazer um bom trabalho.",
    "Recebo feedback útil do meu gestor com regularidade.",
    "Confio nas decisões da liderança da empresa.",
    "Posso ser eu mesmo(a) e dar a minha opinião sem medo de represálias.",
    "Vejo oportunidades reais de crescimento aqui.",
    "A minha carga de trabalho é sustentável.",
    "Recomendaria esta empresa a um amigo como lugar para trabalhar.",
)


def _chave(area):
    return (area or "").strip().casefold()


def listar_areas():
    """Áreas dos colaboradores ativos (sem repetir por maiúscula/minúscula), em ordem alfabética."""
    vistas = {}
    for c in supabase_select_all("colaboradores", columns="area", filters={"tenant_id": get_tenant_id(), "status": "ativo"}):
        if c.get("area") and _chave(c["area"]) not in vistas:
            vistas[_chave(c["area"])] = c["area"].strip()
    return sorted(vistas.values(), key=str.casefold)


def no_publico(pesquisa, area):
    """Sem áreas escolhidas, a pesquisa vai para todos; com áreas, só para quem tem uma delas."""
    areas = {_chave(a) for a in (pesquisa.get("publico_areas") or [])}
    return not areas or _chave(area) in areas


def _area_do(usuario):
    c = get_por_usuario(usuario["id"])
    return c.get("area") if c else None


def _areas_escolhidas(data):
    existentes = {_chave(a): a for a in listar_areas()}
    escolhidas = data.getlist("areas") if hasattr(data, "getlist") else (data.get("areas") or [])
    return list(dict.fromkeys(existentes[_chave(a)] for a in escolhidas if _chave(a) in existentes))  # só áreas que existem


def atualizar_publico(pesquisa, data):
    if pesquisa["status"] != "rascunho":
        raise ValueError("O público só pode ser mudado enquanto a pesquisa é rascunho.")
    update_tenant("pesquisas", {"publico_areas": _areas_escolhidas(data)}, filters={"id": pesquisa["id"], "status": "rascunho"})


def criar_pesquisa(usuario, data):
    titulo = (data.get("titulo") or "").strip()[:150]
    if not titulo:
        raise ValueError("Informe o título da pesquisa.")
    prazo = _data(data.get("prazo"), "Prazo")
    if prazo and prazo < date.today().isoformat():
        raise ValueError("O prazo não pode estar no passado.")
    t = get_tenant_id()
    areas = _areas_escolhidas(data)
    p = supabase_insert("pesquisas", {"tenant_id": t, "titulo": titulo, "descricao": (data.get("descricao") or "").strip()[:1000],
                                      "prazo": prazo, "criado_por": usuario["id"], "publico_areas": areas}).data[0]
    if data.get("modelo") == "clima":
        supabase_insert("pesquisa_perguntas", [
            {"tenant_id": t, "pesquisa_id": p["id"], "ordem": i, "texto": q, "tipo": "escala", "opcoes": []}
            for i, q in enumerate(MODELO_CLIMA, 1)]
            + [{"tenant_id": t, "pesquisa_id": p["id"], "ordem": len(MODELO_CLIMA) + 1, "tipo": "texto", "opcoes": [],
                "texto": "O que a empresa poderia fazer para melhorar o seu dia a dia?"}])
    return p


def get_pesquisa(pesquisa_id):
    r = select_tenant("pesquisas", filters={"id": pesquisa_id}, limit=1)
    return r[0] if r else None


def perguntas(pesquisa_id):
    return select_tenant("pesquisa_perguntas", filters={"pesquisa_id": pesquisa_id}, order_by="ordem", ascending=True)


def limpar_opcoes(texto):
    """Uma opção por linha, sem vazias nem repetidas."""
    vistas = []
    for linha in (texto or "").splitlines():
        o = linha.strip()[:100]
        if o and o not in vistas:
            vistas.append(o)
    return vistas


def adicionar_pergunta(pesquisa, data):
    if pesquisa["status"] != "rascunho":
        raise ValueError("Só dá para mudar as perguntas enquanto a pesquisa é rascunho.")
    texto, tipo = (data.get("texto") or "").strip()[:300], data.get("tipo")
    if not texto or tipo not in TIPO_ROTULO:
        raise ValueError("Escreva a pergunta e escolha o tipo.")
    opcoes = limpar_opcoes(data.get("opcoes")) if tipo == "escolha" else []
    if tipo == "escolha" and not 2 <= len(opcoes) <= 10:
        raise ValueError("Uma pergunta de escolha precisa de 2 a 10 opções, uma por linha.")
    atuais = perguntas(pesquisa["id"])
    if len(atuais) >= MAX_PERGUNTAS:
        raise ValueError(f"Máximo de {MAX_PERGUNTAS} perguntas por pesquisa.")
    supabase_insert("pesquisa_perguntas", {"tenant_id": get_tenant_id(), "pesquisa_id": pesquisa["id"], "texto": texto,
                                           "tipo": tipo, "opcoes": opcoes, "ordem": max((q["ordem"] for q in atuais), default=0) + 1})


def remover_pergunta(pesquisa, pergunta_id):
    if pesquisa["status"] == "rascunho":
        delete_tenant("pesquisa_perguntas", filters={"id": pergunta_id, "pesquisa_id": pesquisa["id"]})


def publicar(pesquisa):
    if pesquisa["status"] != "rascunho":
        raise ValueError("Esta pesquisa já foi publicada.")
    if not perguntas(pesquisa["id"]):
        raise ValueError("Adicione ao menos uma pergunta antes de publicar.")
    update_tenant("pesquisas", {"status": "aberta"}, filters={"id": pesquisa["id"], "status": "rascunho"})


def encerrar(pesquisa):
    if pesquisa["status"] != "aberta":
        raise ValueError("Só uma pesquisa aberta pode ser encerrada.")
    update_tenant("pesquisas", {"status": "encerrada"}, filters={"id": pesquisa["id"]})


def excluir(pesquisa):
    delete_tenant("pesquisas", filters={"id": pesquisa["id"]})  # perguntas, respostas e participações saem em cascata


def _participou(pesquisa_id, usuario_id):
    return bool(select_tenant("pesquisa_participacoes", columns="usuario_id",
                              filters={"pesquisa_id": pesquisa_id, "usuario_id": usuario_id}, limit=1))


def aberta_para(pesquisa, usuario):
    """Pode responder agora? (aberta, no prazo, ainda não respondeu e é um papel participante)"""
    return bool(pesquisa and pesquisa["status"] == "aberta" and usuario["papel"] in PARTICIPANTES
                and not (pesquisa.get("prazo") and pesquisa["prazo"] < date.today().isoformat())
                and no_publico(pesquisa, _area_do(usuario))
                and not _participou(pesquisa["id"], usuario["id"]))


def pendentes(usuario):
    """Pesquisas abertas que o usuário ainda não respondeu."""
    if usuario["papel"] not in PARTICIPANTES:
        return []
    abertas = select_tenant("pesquisas", filters={"status": "aberta"}, order_by="created_at")
    feitas = {p["pesquisa_id"] for p in select_tenant("pesquisa_participacoes", filters={"usuario_id": usuario["id"]})}
    hoje = date.today().isoformat()
    area = _area_do(usuario) if any(p.get("publico_areas") for p in abertas) else None
    return [p for p in abertas if p["id"] not in feitas and not (p.get("prazo") and p["prazo"] < hoje) and no_publico(p, area)]


def validar_respostas(qs, form):
    """[(pergunta_id, valor)] ou ValueError. Escala e escolha são obrigatórias; texto livre pode ficar vazio."""
    saida = []
    for q in qs:
        bruto = (form.get(f"q_{q['id']}") or "").strip()
        if q["tipo"] == "texto":
            if bruto:
                saida.append((q["id"], bruto[:2000]))
            continue
        if q["tipo"] == "escala":
            ok = bruto.isdigit() and int(bruto) in ESCALA
        else:
            ok = bruto in (q["opcoes"] or [])
        if not ok:
            raise ValueError(f"Responda a pergunta: {q['texto']}")
        saida.append((q["id"], bruto))
    return saida


def responder(pesquisa, usuario, form):
    qs = perguntas(pesquisa["id"])
    respostas = validar_respostas(qs, form)
    t = get_tenant_id()
    # A chave primária (pesquisa, usuário) barra a segunda resposta mesmo com dois cliques simultâneos.
    try:
        supabase_insert("pesquisa_participacoes", {"tenant_id": t, "pesquisa_id": pesquisa["id"], "usuario_id": usuario["id"]})
    except Exception:
        raise ValueError("Você já respondeu esta pesquisa.")
    if respostas:
        supabase_insert("pesquisa_respostas", [{"tenant_id": t, "pesquisa_id": pesquisa["id"], "pergunta_id": q, "valor": v} for q, v in respostas])


def agregar(qs, respostas):
    """Resumo por pergunta: escala com média, distribuição e % favorável; escolha com contagem; texto com a lista."""
    por_pergunta = {}
    for r in respostas:
        por_pergunta.setdefault(r["pergunta_id"], []).append(r["valor"])
    saida = []
    for q in qs:
        vals = por_pergunta.get(q["id"], [])
        item = {"texto": q["texto"], "tipo": q["tipo"], "total": len(vals)}
        if q["tipo"] == "escala":
            notas = [int(v) for v in vals]
            cont = Counter(notas)
            item["media"] = round(sum(notas) / len(notas), 2) if notas else None
            item["favoravel"] = round(sum(1 for n in notas if n >= 4) / len(notas) * 100) if notas else None
            item["dist"] = [{"nota": n, "rotulo": ESCALA[n], "qtd": cont[n], "pct": round(cont[n] / len(notas) * 100) if notas else 0} for n in range(5, 0, -1)]
        elif q["tipo"] == "escolha":
            cont = Counter(vals)
            item["dist"] = [{"rotulo": o, "qtd": cont[o], "pct": round(cont[o] / len(vals) * 100) if vals else 0} for o in q["opcoes"]]
        else:
            item["textos"] = sorted(vals)  # ordem alfabética: a ordem de chegada não pode identificar ninguém
        saida.append(item)
    return saida


def resultados(pesquisa):
    """Participação e resumo por pergunta. O resumo só aparece com MIN_RESPOSTAS participantes."""
    t = get_tenant_id()
    if pesquisa.get("publico_areas"):
        elegiveis = sum(1 for c in supabase_select_all("colaboradores", columns="usuario_id,area", filters={"tenant_id": t, "status": "ativo"})
                        if c.get("usuario_id") and no_publico(pesquisa, c.get("area")))
    else:
        elegiveis = len(supabase_select_all("usuarios", columns="id", filters={"tenant_id": t, "ativo": True},
                                            in_filters={"papel": list(PARTICIPANTES)}))
    participantes = len(supabase_select_all("pesquisa_participacoes", columns="usuario_id", filters={"tenant_id": t, "pesquisa_id": pesquisa["id"]}))
    base = {"participantes": participantes, "elegiveis": elegiveis, "taxa": round(participantes / elegiveis * 100) if elegiveis else 0,
            "minimo": MIN_RESPOSTAS, "itens": None}
    if participantes >= MIN_RESPOSTAS:
        resp = supabase_select_all("pesquisa_respostas", columns="pergunta_id,valor", filters={"tenant_id": t, "pesquisa_id": pesquisa["id"]})
        base["itens"] = agregar(perguntas(pesquisa["id"]), resp)
    return base


def listar_com_andamento():
    """Pesquisas da empresa para o RH, com o nº de participantes."""
    ps = select_tenant("pesquisas", order_by="created_at")
    if not ps:
        return ps
    part = Counter(p["pesquisa_id"] for p in supabase_select_all("pesquisa_participacoes", columns="pesquisa_id", filters={"tenant_id": get_tenant_id()}))
    for p in ps:
        p["participantes"] = part[p["id"]]
    return ps
