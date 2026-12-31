import logging
import time
from apps.core.conexao_supabase import select_tenant, update_tenant, get_tenant_id, supabase_select, supabase_insert
from flask import url_for, session
from apps.core.email_service import enviar_email, montar_corpo_email

logger = logging.getLogger(__name__)


def listar_notificacoes(usuario_id):
    return select_tenant(
        "notificacoes",
        filters={"usuario_id": usuario_id},
        order_by="created_at",
        ascending=False,
        limit=50,
    )


def notificacoes_nao_lidas(usuario_id):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return 0
    result = supabase_select(
        "notificacoes",
        columns="id",
        filters={"tenant_id": tenant_id, "usuario_id": usuario_id, "lida": False},
        count="exact",
        limit=1,  # só o total importa; evita trazer as linhas
    )
    return result.count or 0


_TTL_NAO_LIDAS = 60  # segundos


def nao_lidas_em_cache(usuario_id):
    """Contagem de não lidas guardada na sessão por até 60 s.

    Sem isso, toda página do admin pagava uma ida ao banco (90 a 250 ms na nuvem)
    só para desenhar o selo do menu.
    """
    agora = time.time()
    c = session.get("_notif")
    if c and c.get("u") == usuario_id and agora - c.get("t", 0) < _TTL_NAO_LIDAS:
        return c["n"]
    n = notificacoes_nao_lidas(usuario_id)
    session["_notif"] = {"u": usuario_id, "n": n, "t": agora}
    return n


def invalidar_nao_lidas():
    session.pop("_notif", None)


def marcar_como_lida(notificacao_id):
    update_tenant("notificacoes", {"lida": True}, filters={"id": notificacao_id})


def marcar_todas_como_lidas(usuario_id):
    update_tenant("notificacoes", {"lida": True}, filters={"usuario_id": usuario_id, "lida": False})


PAPEIS_EQUIPE = ("admin", "rh", "superadmin", "gestor")
PAPEIS_RH = ("admin", "rh", "superadmin")
ASSUNTO = "[Bora Contratar] "


def _avisar(usuarios, vaga_id, tipo, titulo, mensagem, link, vaga_titulo=""):
    """Grava uma notificação por pessoa numa só ida ao banco e enfileira os e-mails."""
    tenant_id = get_tenant_id()
    if not tenant_id or not usuarios:
        return
    try:
        supabase_insert("notificacoes", [
            {"tenant_id": tenant_id, "usuario_id": u["id"], "vaga_id": vaga_id,
             "tipo": tipo, "titulo": titulo, "mensagem": mensagem}
            for u in usuarios
        ])
    except Exception:
        # O aviso é secundário: a ação que o gerou (reprovar, agendar...) não pode falhar por causa dele
        logger.exception("Falha ao gravar notificações (%s)", tipo)
    corpo = montar_corpo_email(titulo, mensagem or "", vaga_titulo, link)
    for u in usuarios:
        if u.get("email"):
            enviar_email(u["email"], ASSUNTO + titulo, corpo)


def _equipe(papeis):
    from apps.usuarios.models.usuario import listar_usuarios_do_tenant
    tenant_id = get_tenant_id()
    if not tenant_id:
        return []
    return [u for u in listar_usuarios_do_tenant(tenant_id) if u.get("papel") in papeis and u.get("ativo", True)]


def _link_solicitacao(vaga_id):
    return url_for("solicitacao.detalhes", id=vaga_id, _external=True)


def _link_candidatura(candidatura_id):
    return url_for("entrevista.candidato_progresso", id=candidatura_id, _external=True)


def _data_legivel(valor):
    valor = (valor or "")[:16]
    return valor.replace("T", " às ")


def notificar_gestor(vaga, tipo, titulo, mensagem=None):
    from apps.usuarios.models.usuario import buscar_usuario_por_id

    gestor_id = vaga.get("criado_por")
    gestor = buscar_usuario_por_id(gestor_id) if gestor_id else None
    if gestor:
        _avisar([gestor], vaga.get("id"), tipo, titulo, mensagem, _link_solicitacao(vaga.get("id")))


def notificar_rh(vaga, tipo, titulo, mensagem=None):
    destinos = [u for u in _equipe(PAPEIS_RH) if u.get("id") != vaga.get("criado_por")]
    _avisar(destinos, vaga.get("id"), tipo, titulo, mensagem, _link_solicitacao(vaga.get("id")))


def notificar_aprovadores(vaga, tipo, titulo, mensagem=None):
    from apps.solicitacoes.models.solicitacao import get_aprovadores_da_solicitacao

    destinos = []
    for aprovacao in get_aprovadores_da_solicitacao(vaga.get("id")):
        if aprovacao.get("usuario_id"):
            dados = aprovacao.get("usuarios") or {}
            destinos.append({"id": aprovacao["usuario_id"], "email": dados.get("email")})
    _avisar(destinos, vaga.get("id"), tipo, titulo, mensagem, _link_solicitacao(vaga.get("id")), vaga.get("titulo", ""))


def _avisar_equipe_candidatura(vaga, candidatura_id, tipo, titulo, mensagem):
    _avisar(_equipe(PAPEIS_EQUIPE), vaga.get("id"), tipo, titulo, mensagem,
            _link_candidatura(candidatura_id), vaga.get("titulo", ""))


def notificar_entrevista_agendada(vaga, candidato_nome, entrevista_id, agendado_para, candidatura_id):
    _avisar_equipe_candidatura(vaga, candidatura_id, "entrevista_agendada", "Entrevista agendada",
                               f"{candidato_nome} — {_data_legivel(agendado_para)}")


def notificar_entrevista_reagendada(vaga, candidato_nome, entrevista_id, nova_data, candidatura_id):
    _avisar_equipe_candidatura(vaga, candidatura_id, "entrevista_reagendada", "Entrevista reagendada",
                               f"{candidato_nome} — nova data: {_data_legivel(nova_data)}")


def notificar_candidato_aprovado(vaga, candidato_nome, candidatura_id):
    _avisar_equipe_candidatura(vaga, candidatura_id, "candidato_aprovado", "Candidato aprovado nas entrevistas",
                               f"{candidato_nome} foi aprovado em todas as etapas de entrevista")


def notificar_candidato_reprovado(vaga, candidato_nome, candidatura_id):
    _avisar_equipe_candidatura(vaga, candidatura_id, "candidato_reprovado", "Candidato reprovado",
                               f"{candidato_nome} foi reprovado em uma etapa de entrevista")


def notificar_candidato_contratado(vaga, candidato_nome, candidatura_id):
    _avisar_equipe_candidatura(vaga, candidatura_id, "candidato_contratado", "Candidato contratado",
                               f"{candidato_nome} foi contratado para a vaga")
