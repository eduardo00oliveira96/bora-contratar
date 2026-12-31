"""Admissão digital: link público com prazo, formulário copiado do modelo e log de acessos."""
import hashlib
import hmac
import logging
import re
import secrets
from datetime import date, datetime, timedelta, timezone

from apps.core.conexao_supabase import (
    get_tenant_id, select_tenant, supabase_delete, supabase_insert, supabase_select, supabase_select_all, supabase_update,
)
from apps.admissao.models.admissao_modelo import get_modelo, modelo_id_da_vaga
from apps.admissao.services.upload_documento import apagar_documentos, enviar_documento
from apps.core.validacao import cpf_valido

logger = logging.getLogger(__name__)

RETENCAO_DIAS = 30  # admissão não concluída é apagada este tempo depois de expirar
PRAZO_AJUSTES_DIAS = 7  # prazo mínimo que o candidato ganha ao receber um pedido de ajustes
MAX_TENTATIVAS = 5  # erros de CPF antes de bloquear o link (o RH reenvia para liberar)
AVISO_VERSAO = "2026-12-v1"  # mude ao alterar o texto do aviso de privacidade
EDITAVEL = ("enviada", "em_preenchimento", "revisao_solicitada")
STATUS_ROTULO = {
    "enviada": "Link enviado", "em_preenchimento": "Preenchendo", "enviada_ao_rh": "Aguardando análise",
    "revisao_solicitada": "Ajustes pedidos", "concluida": "Concluída", "cancelada": "Cancelada", "expirada": "Expirada",
}
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _agora():
    return datetime.now(timezone.utc)


def _novo_token(dias):
    token = secrets.token_urlsafe(32)
    expira = _agora() + timedelta(days=dias)
    return token, {
        "token_hash": _hash(token), "expira_em": expira.isoformat(),
        "purgar_em": (expira + timedelta(days=RETENCAO_DIAS)).isoformat(),
    }


def iniciar_admissao(candidatura_id, criado_por, dias=7):
    """Cria a admissão de um candidato contratado. Devolve (admissão, token); o token só existe agora."""
    tenant_id = get_tenant_id()
    cdt = select_tenant("candidaturas", filters={"id": candidatura_id}, limit=1)
    if not tenant_id or not cdt:
        raise ValueError("Candidatura não encontrada.")
    cdt = cdt[0]
    if cdt.get("status") != "Contratado":
        raise ValueError("A admissão só começa depois da contratação confirmada.")
    if select_tenant("admissoes", filters={"candidatura_id": candidatura_id}, columns="id", limit=1):
        raise ValueError("Esta candidatura já tem uma admissão. Use reenviar o link.")
    vaga = select_tenant("vagas", filters={"id": cdt["vaga_id"]}, limit=1)
    modelo = get_modelo(modelo_id_da_vaga(vaga[0])) if vaga else None
    if not modelo or not modelo.get("ativo"):
        raise ValueError("A vaga não tem formulário de documentação ativo.")

    token, prazo = _novo_token(max(1, min(int(dias), 30)))
    linha = supabase_insert("admissoes", {
        "tenant_id": tenant_id, "candidatura_id": candidatura_id, "campos": modelo["campos"],
        "criado_por": criado_por, **prazo,
    }).data[0]
    return linha, token


def reenviar_admissao(admissao_id, dias=7):
    """Novo link (o anterior deixa de valer). Não reabre admissão concluída. Devolve o token."""
    adm = get_admissao(admissao_id)
    if not adm or adm["status"] == "concluida":
        raise ValueError("Admissão não encontrada ou já concluída.")
    token, prazo = _novo_token(max(1, min(int(dias), 30)))
    supabase_update("admissoes", {**prazo, "status": "enviada", "tentativas": 0, "updated_at": "now()"},
                    filters={"id": admissao_id, "tenant_id": adm["tenant_id"]})
    return token


def get_admissao(admissao_id):
    linhas = select_tenant("admissoes", filters={"id": admissao_id}, limit=1)
    return linhas[0] if linhas else None


def listar_admissoes():
    return select_tenant("admissoes", order_by="created_at", ascending=False)


def obter_por_token(token):
    """Página pública (sem login): o tenant vem do próprio registro."""
    if not token or len(token) > 100:
        return None
    r = supabase_select("admissoes", filters={"token_hash": _hash(token)}, limit=1)
    return r.data[0] if r.data else None


def link_valido(adm):
    return bool(adm) and adm["status"] not in ("concluida", "cancelada", "expirada") \
        and datetime.fromisoformat(adm["expira_em"]) > _agora()


def registrar_acesso(tenant_id, admissao_id, acao, usuario_id=None, campo_id=None):
    supabase_insert("admissao_acessos", {
        "tenant_id": tenant_id, "admissao_id": admissao_id, "usuario_id": usuario_id,
        "acao": acao, "campo_id": campo_id,
    })


# ---------- Página pública do candidato (sem login: o tenant vem sempre da própria admissão) ----------

def get_admissao_publica(admissao_id):
    r = supabase_select("admissoes", filters={"id": admissao_id}, limit=1)
    return r.data[0] if r.data else None


def get_documentos(admissao_id, tenant_id):
    return supabase_select("admissao_documentos", filters={"admissao_id": admissao_id, "tenant_id": tenant_id},
                           order_by="created_at", ascending=True).data or []


def dados_do_candidato(adm):
    """Nome, CPF, e-mail e vaga do candidato desta admissão (busca com o tenant da admissão)."""
    t = adm["tenant_id"]
    cdt = supabase_select("candidaturas", filters={"id": adm["candidatura_id"], "tenant_id": t}, limit=1).data
    if not cdt:
        return {}
    cand = supabase_select("candidatos", filters={"id": cdt[0]["candidato_id"], "tenant_id": t}, limit=1).data or [{}]
    vaga = supabase_select("vagas", columns="id,titulo", filters={"id": cdt[0]["vaga_id"], "tenant_id": t}, limit=1).data or [{}]
    return {**cand[0], "vaga_id": vaga[0].get("id"), "vaga_titulo": vaga[0].get("titulo")}


def bloqueada(adm):
    return adm["tentativas"] >= MAX_TENTATIVAS


def verificar_cpf(adm, cpf):
    """Confere o CPF digitado com o do candidato. Erro conta uma tentativa; ao passar do limite o link bloqueia."""
    if bloqueada(adm):
        return False
    esperado = "".join(c for c in (dados_do_candidato(adm).get("cpf") or "") if c.isdigit())
    digitado = "".join(c for c in (cpf or "") if c.isdigit())
    if esperado and hmac.compare_digest(esperado, digitado):
        return True
    supabase_update("admissoes", {"tentativas": adm["tentativas"] + 1},
                    filters={"id": adm["id"], "tenant_id": adm["tenant_id"]})
    return False


def registrar_ciencia(adm):
    supabase_update("admissoes", {"aviso_versao": AVISO_VERSAO, "ciente_em": _agora().isoformat()},
                    filters={"id": adm["id"], "tenant_id": adm["tenant_id"]})


def _validar(campo, bruto):
    """(valor limpo, erro) de um campo que não é anexo. Vazio é válido aqui; obrigatoriedade é checada no envio."""
    v = (bruto or "").strip()
    tipo = campo["tipo"]
    if not v:
        return "", None
    if tipo == "texto":
        return (v, None) if len(v) <= 300 else ("", "Máximo de 300 caracteres.")
    if tipo == "texto_longo":
        return (v, None) if len(v) <= 2000 else ("", "Máximo de 2000 caracteres.")
    if tipo == "numero":
        return (v.replace(",", "."), None) if re.fullmatch(r"-?\d{1,15}([.,]\d{1,6})?", v) else ("", "Digite um número.")
    if tipo == "data":
        try:
            return date.fromisoformat(v).isoformat(), None
        except ValueError:
            return "", "Data inválida."
    if tipo == "telefone":
        return (v, None) if 10 <= len(re.sub(r"\D", "", v)) <= 11 and len(v) <= 20 else ("", "Telefone inválido.")
    if tipo == "email":
        return (v, None) if len(v) <= 254 and _EMAIL.match(v) else ("", "E-mail inválido.")
    if tipo == "cpf":
        return (v, None) if cpf_valido(v) else ("", "CPF inválido.")
    if tipo == "selecao":
        return (v, None) if v in campo.get("opcoes", []) else ("", "Escolha uma das opções.")
    return "", "Campo inválido."


def salvar(adm, form, files, finalizar):
    """Valida e grava as respostas e os anexos. Devolve {campo_id: mensagem}; com erro, nada é gravado.

    Rascunho (finalizar=False) aceita campos vazios; o envio exige os obrigatórios.
    """
    t = adm["tenant_id"]
    docs = {d["campo_id"]: d for d in get_documentos(adm["id"], t)}
    respostas = dict(adm["respostas"] or {})
    novos, erros = {}, {}
    for c in adm["campos"]:
        cid = c["id"]
        if c["tipo"] == "anexo":
            arq = files.get("a_" + cid)
            enviou = bool(arq and arq.filename)
            if enviou and docs.get(cid, {}).get("status") != "aprovado":  # documento aprovado não se troca
                novos[cid] = arq
            tem = enviou or (cid in docs and docs[cid]["status"] != "rejeitado")
            if finalizar and c.get("obrigatorio") and not tem:
                erros[cid] = "Envie este documento."
            continue
        valor, erro = _validar(c, form.get("c_" + cid))
        if erro:
            erros[cid] = erro
        elif finalizar and c.get("obrigatorio") and not valor:
            erros[cid] = "Preencha este campo."
        else:
            respostas[cid] = valor
    if erros:
        return erros

    gravados = {}
    for cid, arq in novos.items():
        r = enviar_documento(arq, t, adm["id"])
        if not r:
            apagar_documentos([g[0] for g in gravados.values()])
            return {cid: "Arquivo inválido. Envie PDF, JPG ou PNG de até 5 MB."}
        gravados[cid] = r
    for cid, (caminho, mime, tamanho) in gravados.items():
        if cid in docs:
            apagar_documentos([docs[cid]["storage_path"]])
            supabase_delete("admissao_documentos", filters={"id": docs[cid]["id"], "tenant_id": t})
        supabase_insert("admissao_documentos", {
            "tenant_id": t, "admissao_id": adm["id"], "campo_id": cid,
            "storage_path": caminho, "mime": mime, "tamanho": tamanho,
        })
    dados = {"respostas": respostas, "status": "enviada_ao_rh" if finalizar else "em_preenchimento", "updated_at": "now()"}
    if finalizar:  # o RH ganha o prazo de retenção inteiro para analisar, senão a purga apagaria o que ele ainda não viu
        dados["purgar_em"] = max(datetime.fromisoformat(adm["purgar_em"]), _agora() + timedelta(days=RETENCAO_DIAS)).isoformat()
    supabase_update("admissoes", dados, filters={"id": adm["id"], "tenant_id": t})
    return {}


def notificar_envio(adm):
    """Avisa o RH da empresa (com o tenant da admissão, nunca o da sessão) que o candidato enviou tudo."""
    from flask import url_for
    from apps.usuarios.models.usuario import listar_usuarios_do_tenant
    from apps.core.email_service import enviar_email, montar_corpo_email

    try:
        c = dados_do_candidato(adm)
        titulo = "Admissão enviada para análise"
        msg = f"{c.get('nome', 'O candidato')} enviou os dados e documentos da admissão."
        rh = [u for u in listar_usuarios_do_tenant(adm["tenant_id"])
              if u.get("papel") in ("admin", "rh", "superadmin") and u.get("ativo", True)]
        if not rh:
            return
        supabase_insert("notificacoes", [
            {"tenant_id": adm["tenant_id"], "usuario_id": u["id"], "vaga_id": c.get("vaga_id"),
             "tipo": "admissao_enviada", "titulo": titulo, "mensagem": msg} for u in rh])
        corpo = montar_corpo_email(titulo, msg, c.get("vaga_titulo") or "",
                                   url_for("admissao.detalhe", id=adm["id"], _external=True))
        for u in rh:
            if u.get("email"):
                enviar_email(u["email"], "[Bora Contratar] " + titulo, corpo)
    except Exception:
        logger.exception("Falha ao avisar o RH sobre a admissão enviada")


# ---------- Telas do RH ----------

def get_admissao_da_candidatura(candidatura_id):
    linhas = select_tenant("admissoes", filters={"candidatura_id": candidatura_id}, limit=1)
    return linhas[0] if linhas else None


def listar_admissoes_com_candidato():
    """Admissões da empresa com nome do candidato e título da vaga, em poucas consultas."""
    adms = listar_admissoes()
    if not adms:
        return []
    t = get_tenant_id()
    cdts = {c["id"]: c for c in supabase_select_all("candidaturas", columns="id,candidato_id,vaga_id", filters={"tenant_id": t},
                                                    in_filters={"id": [a["candidatura_id"] for a in adms]})}
    cands = {c["id"]: c for c in supabase_select_all("candidatos", columns="id,nome", filters={"tenant_id": t},
                                                     in_filters={"id": [c["candidato_id"] for c in cdts.values()]})}
    vagas = {v["id"]: v for v in supabase_select_all("vagas", columns="id,titulo", filters={"tenant_id": t},
                                                     in_filters={"id": [c["vaga_id"] for c in cdts.values()]})}
    for a in adms:
        c = cdts.get(a["candidatura_id"], {})
        a["candidato_nome"] = cands.get(c.get("candidato_id"), {}).get("nome", "—")
        a["vaga_titulo"] = vagas.get(c.get("vaga_id"), {}).get("titulo", "—")
        a["expirou"] = not link_valido(a) and a["status"] in EDITAVEL
    return adms


def get_documento(adm, doc_id):
    d = supabase_select("admissao_documentos", filters={"id": doc_id, "admissao_id": adm["id"], "tenant_id": adm["tenant_id"]}, limit=1).data
    return d[0] if d else None


def revisar_documento(adm, doc_id, aprovar, motivo=""):
    """Aprova ou rejeita um documento do candidato (a rejeição pede um motivo)."""
    motivo = (motivo or "").strip()[:300]
    if not aprovar and not motivo:
        raise ValueError("Informe o motivo da rejeição.")
    if adm["status"] != "enviada_ao_rh" or not get_documento(adm, doc_id):
        raise ValueError("Este documento não pode ser revisado agora.")
    supabase_update("admissao_documentos", {"status": "aprovado" if aprovar else "rejeitado", "motivo": None if aprovar else motivo},
                    filters={"id": doc_id, "admissao_id": adm["id"], "tenant_id": adm["tenant_id"]})


def pedir_ajustes(adm, observacao=""):
    """Devolve ao candidato: ele reabre o mesmo link e corrige o que foi rejeitado."""
    if adm["status"] != "enviada_ao_rh":
        raise ValueError("Só dá para pedir ajustes depois que o candidato enviar.")
    docs = get_documentos(adm["id"], adm["tenant_id"])
    observacao = (observacao or "").strip()[:500]
    if not observacao and not any(d["status"] == "rejeitado" for d in docs):
        raise ValueError("Rejeite algum documento ou escreva o que precisa ser ajustado.")
    # O candidato precisa de tempo para corrigir: o prazo nunca fica abaixo de PRAZO_AJUSTES_DIAS a partir de agora
    expira = max(datetime.fromisoformat(adm["expira_em"]), _agora() + timedelta(days=PRAZO_AJUSTES_DIAS))
    supabase_update("admissoes", {"status": "revisao_solicitada", "observacao_rh": observacao or None, "expira_em": expira.isoformat(),
                                  "purgar_em": (expira + timedelta(days=RETENCAO_DIAS)).isoformat(), "updated_at": "now()"},
                    filters={"id": adm["id"], "tenant_id": adm["tenant_id"]})


def concluir(adm):
    """Conclui a admissão: exige tudo enviado e os documentos aprovados. O link deixa de valer."""
    if adm["status"] != "enviada_ao_rh":
        raise ValueError("A admissão ainda não foi enviada pelo candidato.")
    docs = get_documentos(adm["id"], adm["tenant_id"])
    por_campo = {d["campo_id"]: d for d in docs}
    for c in adm["campos"]:
        if c["tipo"] == "anexo" and c.get("obrigatorio") and c["id"] not in por_campo:
            raise ValueError(f"Falta o documento «{c['rotulo']}».")
    if any(d["status"] != "aprovado" for d in docs):
        raise ValueError("Aprove todos os documentos antes de concluir (ou peça ajustes).")
    from apps.colaboradores.models.colaborador import criar_da_admissao
    criar_da_admissao(adm)  # antes de concluir: se falhar, a admissão segue aberta e dá para tentar de novo
    # Concluída: sem purga automática; o prazo de guarda legal é decisão da empresa
    supabase_update("admissoes", {"status": "concluida", "concluida_em": _agora().isoformat(), "purgar_em": None, "updated_at": "now()"},
                    filters={"id": adm["id"], "tenant_id": adm["tenant_id"]})


def cancelar(adm):
    if adm["status"] == "concluida":
        raise ValueError("Admissão concluída não pode ser cancelada.")
    supabase_update("admissoes", {"status": "cancelada", "purgar_em": (_agora() + timedelta(days=RETENCAO_DIAS)).isoformat(),
                                  "updated_at": "now()"}, filters={"id": adm["id"], "tenant_id": adm["tenant_id"]})


def enviar_ao_candidato(adm, titulo, mensagem, token=None, botao="Abrir admissão"):
    """E-mail ao candidato. Com token, leva o link novo; sem ele, só o aviso (o link anterior continua valendo)."""
    from flask import url_for
    from apps.core.email_service import enviar_email, montar_corpo_email

    c = dados_do_candidato(adm)
    if not c.get("email"):
        return False
    link = url_for("admissao_publica.abrir", token=token, _external=True) if token else None  # sem token: só o aviso
    enviar_email(c["email"], "[Bora Contratar] " + titulo, montar_corpo_email(titulo, mensagem, c.get("vaga_titulo") or "", link, botao))
    return True


# ---------- LGPD: exportar, excluir e purgar (direitos do titular e retenção) ----------

def exportar_admissao(adm):
    """Cópia dos dados do titular em dicionário (os arquivos entram só como lista; baixe-os pela tela)."""
    t = adm["tenant_id"]
    cand = dados_do_candidato(adm)
    return {
        "candidato": {k: cand.get(k) for k in ("nome", "cpf", "email", "telefone")},
        "vaga": cand.get("vaga_titulo"), "status": adm["status"], "criada_em": adm["created_at"],
        "ciente_em": adm.get("ciente_em"), "aviso_versao": adm.get("aviso_versao"),
        "respostas": [{"campo": c["rotulo"], "sensivel": bool(c.get("sensivel")), "valor": (adm["respostas"] or {}).get(c["id"])}
                      for c in adm["campos"] if c["tipo"] != "anexo"],
        "documentos": [{"campo": next((c["rotulo"] for c in adm["campos"] if c["id"] == d["campo_id"]), d["campo_id"]),
                        "tipo": d["mime"], "bytes": d["tamanho"], "status": d["status"], "enviado_em": d["created_at"]}
                       for d in get_documentos(adm["id"], t)],
        "acessos": [{"acao": a["acao"], "campo": a["campo_id"], "em": a["created_at"]}
                    for a in supabase_select("admissao_acessos", columns="acao,campo_id,created_at",
                                             filters={"admissao_id": adm["id"], "tenant_id": t}, order_by="created_at", ascending=True).data or []],
    }


def excluir_admissao(adm, usuario_id=None, acao="excluir"):
    """Apaga arquivos e dados. O log fica (a FK vira NULL) e guarda o id apagado em campo_id. Se o bucket falhar, nada é apagado."""
    t = adm["tenant_id"]
    registrar_acesso(t, adm["id"], acao, usuario_id, str(adm["id"]))
    apagar_documentos([d["storage_path"] for d in get_documentos(adm["id"], t)])
    supabase_delete("admissoes", filters={"id": adm["id"], "tenant_id": t})


def purgar_vencidas():
    """Apaga as admissões cujo prazo de retenção acabou. Devolve quantas apagou; uma falha não trava as demais."""
    from apps.core.conexao_supabase import get_supabase_client
    vencidas = get_supabase_client().table("admissoes").select("*").lt("purgar_em", _agora().isoformat()).execute().data or []
    apagadas = 0
    for adm in vencidas:
        try:
            excluir_admissao(adm, acao="purgar")
            apagadas += 1
        except Exception:
            logger.exception("Falha ao purgar a admissão %s", adm["id"])
    return apagadas


def varrer_orfaos(idade_horas=24):
    """Apaga do bucket arquivos sem registro no banco (upload que não chegou a ser gravado). Ignora os recentes."""
    from apps.core.conexao_supabase import get_supabase_client
    from apps.admissao.services.upload_documento import BUCKET
    bucket = get_supabase_client().storage.from_(BUCKET)
    corte = _agora() - timedelta(hours=idade_horas)
    orfaos = []
    for tenant in bucket.list("", {"limit": 1000}):
        for pasta in bucket.list(tenant["name"], {"limit": 1000}):
            for arq in bucket.list(f"{tenant['name']}/{pasta['name']}", {"limit": 1000}):
                if not arq.get("id") or datetime.fromisoformat(arq["created_at"].replace("Z", "+00:00")) > corte:
                    continue
                caminho = f"{tenant['name']}/{pasta['name']}/{arq['name']}"
                if not supabase_select("admissao_documentos", columns="id", filters={"storage_path": caminho}, limit=1).data:
                    orfaos.append(caminho)
    apagar_documentos(orfaos)
    return len(orfaos)
