"""Mural da empresa: o RH publica; todo mundo com acesso comenta, curte, vota e responde presença."""
from datetime import date
from uuid import UUID

from apps.core.conexao_supabase import (
    delete_tenant, get_supabase_client, get_tenant_id, select_tenant, supabase_insert, supabase_select, supabase_select_all,
    update_tenant,
)
from apps.colaboradores.models.colaborador import RH, _data
from apps.usuarios.models.usuario import listar_usuarios_do_tenant
from apps.espaco.services import upload_mural

TIPOS = {"aviso": "Aviso", "evento": "Evento", "data": "Data importante", "enquete": "Enquete"}
PRESENCAS = {"vou": "Vou", "talvez": "Talvez", "nao": "Não vou"}
MAX_OPCOES = 10
LEITORES = ("colaborador", "gestor", *RH)


def _texto(valor, limite, rotulo, obrigatorio=False):
    valor = (valor or "").strip()[:limite]
    if obrigatorio and not valor:
        raise ValueError(f"Informe {rotulo}.")
    return valor


def _campos(data):
    tipo = data.get("tipo") if data.get("tipo") in TIPOS else "aviso"
    campos = {"tipo": tipo, "titulo": _texto(data.get("titulo"), 150, "o título", True), "corpo": _texto(data.get("corpo"), 5000, "o texto"),
              "data_evento": _data(data.get("data_evento"), "Data"), "local": _texto(data.get("local"), 150, "") or None,
              "fixado": bool(data.get("fixado")), "exige_leitura": bool(data.get("exige_leitura")),
              "encerra_em": _data(data.get("encerra_em"), "Data de encerramento") if tipo == "enquete" else None}
    if tipo in ("evento", "data") and not campos["data_evento"]:
        raise ValueError("Eventos e datas precisam de uma data.")
    return campos


def _opcoes(texto):
    """Uma opção por linha, sem repetidas. Levanta ValueError se não der para votar (menos de 2) ou passar do limite."""
    ops = list(dict.fromkeys(l.strip()[:100] for l in (texto or "").splitlines() if l.strip()))
    if not 2 <= len(ops) <= MAX_OPCOES:
        raise ValueError(f"A enquete precisa de 2 a {MAX_OPCOES} opções, uma por linha.")
    return ops


def anexar(post, arquivos):
    """Envia os arquivos da publicação (até o limite). Devolve quantos foram aceitos e quantos foram recusados."""
    arquivos = [a for a in arquivos if a and a.filename]
    ja = len(select_tenant("mural_arquivos", filters={"post_id": post["id"]}, columns="id"))
    ok = 0
    for a in arquivos[:max(0, upload_mural.MAX_ARQUIVOS - ja)]:
        dados = upload_mural.enviar(a, post["tenant_id"], post["id"])
        if not dados:
            continue
        try:
            supabase_insert("mural_arquivos", {**dados, "tenant_id": post["tenant_id"], "post_id": post["id"]})
            ok += 1
        except Exception:
            upload_mural.apagar([dados["caminho"]])  # não deixa arquivo órfão no armazenamento
    return ok, len(arquivos) - ok


def get_arquivo(post_id, arquivo_id):
    r = select_tenant("mural_arquivos", filters={"id": arquivo_id, "post_id": post_id}, limit=1)
    return r[0] if r else None


def remover_arquivo(arquivo):
    delete_tenant("mural_arquivos", filters={"id": arquivo["id"]})
    upload_mural.apagar([arquivo["caminho"]])


def arquivos_do_post(post_id):
    return select_tenant("mural_arquivos", filters={"post_id": post_id}, order_by="created_at", ascending=True)


def aniversarios(hoje=None):
    """Aniversariantes e aniversários de casa do mês, só com dia e mês (a data completa não vai para o mural)."""
    hoje = hoje or date.today()
    # shortcut: lê todos os ativos e filtra o mês aqui; serve até alguns milhares, depois filtrar no banco
    linhas = supabase_select_all("colaboradores", columns="nome,data_nascimento,data_inicio",
                                 filters={"tenant_id": get_tenant_id(), "status": "ativo"})
    def do_mes(d):
        return bool(d) and int(d[5:7]) == hoje.month

    aniv = sorted(({"nome": c["nome"], "dia": int(c["data_nascimento"][8:10])} for c in linhas if do_mes(c.get("data_nascimento"))), key=lambda x: x["dia"])
    casa = sorted(({"nome": c["nome"], "dia": int(c["data_inicio"][8:10]), "anos": hoje.year - int(c["data_inicio"][:4])}
                   for c in linhas if do_mes(c.get("data_inicio")) and hoje.year > int(c["data_inicio"][:4])), key=lambda x: x["dia"])
    return {"aniversariantes": aniv, "tempo_de_casa": casa, "hoje": hoje.day, "mes": hoje.month}


def criar_post(autor_id, data):
    t = get_tenant_id()
    campos = _campos(data)
    ops = _opcoes(data.get("opcoes")) if campos["tipo"] == "enquete" else []
    post = supabase_insert("mural_posts", {**campos, "tenant_id": t, "autor_id": autor_id}).data[0]
    if ops:
        try:
            supabase_insert("mural_opcoes", [{"tenant_id": t, "post_id": post["id"], "texto": o, "ordem": i} for i, o in enumerate(ops)])
        except Exception:
            delete_tenant("mural_posts", filters={"id": post["id"]})  # não deixa enquete sem opções
            raise
    return post


def get_post(post_id):
    r = select_tenant("mural_posts", filters={"id": post_id}, limit=1)
    return r[0] if r else None


def atualizar_post(post_id, data):
    """Edita o texto. As opções da enquete não mudam (os votos perderiam o sentido) e ela não vira outro tipo."""
    p = get_post(post_id)
    if not p:
        return
    if p["tipo"] == "enquete":
        data = {**data, "tipo": "enquete"}
    elif data.get("tipo") == "enquete":
        raise ValueError("Para criar uma enquete, publique uma nova.")
    update_tenant("mural_posts", {**_campos(data), "updated_at": "now()"}, filters={"id": post_id})


def arquivar_post(post_id):
    update_tenant("mural_posts", {"status": "arquivado", "fixado": False, "updated_at": "now()"}, filters={"id": post_id})


def alternar_fixado(post_id):
    p = get_post(post_id)
    if p:
        update_tenant("mural_posts", {"fixado": not p["fixado"]}, filters={"id": post_id})


def alternar_curtida(post_id, usuario_id):
    """Curte ou descurte. Devolve True se ficou curtido."""
    t = get_tenant_id()
    filtros = {"post_id": post_id, "usuario_id": usuario_id, "tenant_id": t}
    if supabase_select("mural_curtidas", filters=filtros, limit=1).data:
        delete_tenant("mural_curtidas", filters={"post_id": post_id, "usuario_id": usuario_id})
        return False
    try:
        supabase_insert("mural_curtidas", filtros)
    except Exception:  # duplo clique: a chave primária barra a segunda; o resultado é o mesmo
        pass
    return True


def comentar(post_id, usuario_id, corpo, parent_id=None):
    """Comentário no post; resposta vai sempre para o comentário raiz (uma única camada de resposta)."""
    t = get_tenant_id()
    corpo = _texto(corpo, 1000, "o comentário", True)
    if parent_id:
        pai = select_tenant("mural_comentarios", filters={"id": parent_id, "post_id": post_id}, limit=1)
        if not pai:
            raise ValueError("Comentário não encontrado.")
        parent_id = pai[0]["parent_id"] or pai[0]["id"]
    return supabase_insert("mural_comentarios", {"tenant_id": t, "post_id": post_id, "usuario_id": usuario_id,
                                                  "parent_id": parent_id, "corpo": corpo}).data[0]


def remover_comentario(comentario_id, usuario):
    """Autor ou RH. Devolve False se não achou ou não pode (as respostas somem junto)."""
    r = select_tenant("mural_comentarios", filters={"id": comentario_id}, limit=1)
    if not r or (r[0]["usuario_id"] != usuario["id"] and usuario.get("papel") not in RH):
        return False
    delete_tenant("mural_comentarios", filters={"id": comentario_id})
    return True


def _encerrada(post):
    return bool(post.get("encerra_em")) and date.today().isoformat() > post["encerra_em"]


def votar(post, usuario_id, opcao_id):
    """Voto único por pessoa; votar de novo troca. ValueError com a mensagem para quem votou."""
    if post["tipo"] != "enquete" or _encerrada(post):
        raise ValueError("Esta enquete não está recebendo votos.")
    try:
        UUID(opcao_id or "")
    except ValueError:
        raise ValueError("Escolha uma das opções.")
    if not select_tenant("mural_opcoes", filters={"id": opcao_id, "post_id": post["id"]}, limit=1):
        raise ValueError("Escolha uma das opções.")
    get_supabase_client().table("mural_votos").upsert(
        {"tenant_id": post["tenant_id"], "post_id": post["id"], "usuario_id": usuario_id, "opcao_id": opcao_id}, on_conflict="post_id,usuario_id").execute()


def confirmar_leitura(post, usuario_id):
    if not post["exige_leitura"]:
        raise ValueError("Esta publicação não pede confirmação de leitura.")
    get_supabase_client().table("mural_leituras").upsert(
        {"tenant_id": post["tenant_id"], "post_id": post["id"], "usuario_id": usuario_id}, on_conflict="post_id,usuario_id", ignore_duplicates=True).execute()


def responder_presenca(post, usuario_id, resposta):
    if post["tipo"] != "evento" or resposta not in PRESENCAS:
        raise ValueError("Não foi possível registrar a presença.")
    get_supabase_client().table("mural_presencas").upsert(
        {"tenant_id": post["tenant_id"], "post_id": post["id"], "usuario_id": usuario_id, "resposta": resposta,
         "updated_at": "now()"}, on_conflict="post_id,usuario_id").execute()


def feed(usuario_id, rh=False, limite=30):
    """Posts publicados (fixados primeiro) com autor, curtidas, comentários, enquete, leitura e presença.
    Poucas consultas no total (uma por tabela), sem N+1. O RH também recebe quem leu e quem respondeu."""
    t = get_tenant_id()
    cliente = get_supabase_client()
    posts = (cliente.table("mural_posts").select("*").eq("tenant_id", t).eq("status", "publicado")
             .order("fixado", desc=True).order("created_at", desc=True).limit(limite).execute().data or [])
    if not posts:
        return []
    ids = [p["id"] for p in posts]

    def tabela(nome, ordem=None):
        return supabase_select_all(nome, filters={"tenant_id": t}, in_filters={"post_id": ids}, order_by=ordem, ascending=True)

    usuarios = {u["id"]: u for u in listar_usuarios_do_tenant(t)}
    nome = lambda uid, padrao: (usuarios.get(uid) or {}).get("nome", padrao)  # noqa: E731
    comentarios, curtidas = tabela("mural_comentarios", "created_at"), tabela("mural_curtidas")
    opcoes = tabela("mural_opcoes", "ordem") if any(p["tipo"] == "enquete" for p in posts) else []
    votos = tabela("mural_votos") if opcoes else []
    leituras = tabela("mural_leituras") if any(p["exige_leitura"] for p in posts) else []
    presencas = tabela("mural_presencas") if any(p["tipo"] == "evento" for p in posts) else []
    arquivos = tabela("mural_arquivos", "created_at")
    publico = [u for u in usuarios.values() if u["papel"] == "colaborador" and u.get("ativo", True)]  # quem deve confirmar leitura
    for c in comentarios:
        c["autor_nome"] = nome(c["usuario_id"], "Ex-colaborador")
    for p in posts:
        pid = p["id"]
        p["autor_nome"] = nome(p["autor_id"], "RH")
        p["arquivos"] = [a for a in arquivos if a["post_id"] == pid]
        p["curtidas"] = sum(1 for c in curtidas if c["post_id"] == pid)
        p["curti"] = any(c["post_id"] == pid and c["usuario_id"] == usuario_id for c in curtidas)
        raiz = [c for c in comentarios if c["post_id"] == pid and not c["parent_id"]]
        for c in raiz:
            c["respostas"] = [r for r in comentarios if r["parent_id"] == c["id"]]
        p["comentarios"] = raiz
        p["total_comentarios"] = sum(1 + len(c["respostas"]) for c in raiz)
        if p["tipo"] == "enquete":
            vs = [v for v in votos if v["post_id"] == pid]
            p["encerrada"] = _encerrada(p)
            p["total_votos"] = len(vs)
            p["meu_voto"] = next((v["opcao_id"] for v in vs if v["usuario_id"] == usuario_id), None)
            p["opcoes"] = [{**o, "votos": n, "pct": round(100 * n / len(vs)) if vs else 0}
                           for o in opcoes if o["post_id"] == pid for n in [sum(1 for v in vs if v["opcao_id"] == o["id"])]]
        if p["exige_leitura"]:
            quem = {l["usuario_id"] for l in leituras if l["post_id"] == pid}
            p["li"] = usuario_id in quem
            if rh:
                p["leram"] = len(quem & {u["id"] for u in publico})
                p["pendentes"] = sorted(u["nome"] for u in publico if u["id"] not in quem)
        if p["tipo"] == "evento":
            rs = [r for r in presencas if r["post_id"] == pid]
            p["minha_presenca"] = next((r["resposta"] for r in rs if r["usuario_id"] == usuario_id), None)
            p["presencas"] = {k: sum(1 for r in rs if r["resposta"] == k) for k in PRESENCAS}
            if rh:
                p["presenca_nomes"] = {k: sorted(nome(r["usuario_id"], "?") for r in rs if r["resposta"] == k) for k in PRESENCAS}
    return posts
