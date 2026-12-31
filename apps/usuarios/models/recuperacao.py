"""Recuperação de senha: link de uso único com validade curta (só o hash do token fica no banco)."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from apps.core.conexao_supabase import get_supabase_client, supabase_select, supabase_update

VALIDADE_MIN = 60
INTERVALO_S = 60  # pedidos seguidos para o mesmo e-mail dentro deste prazo são ignorados


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _agora():
    return datetime.now(timezone.utc)


def gerar_token(email):
    """(usuario, token) para um usuário ativo com este e-mail e login criado, ou None.

    O chamador responde igual nos dois casos, para não revelar quem tem cadastro.
    """
    email = (email or "").strip().lower()
    if not email or len(email) > 254:
        return None
    padrao = email.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")  # ilike sem curingas: o e-mail vale literalmente
    achados = (get_supabase_client().table("usuarios").select("id,tenant_id,nome,email,auth_user_id,ativo,reset_expira_em")
               .ilike("email", padrao).eq("ativo", True).limit(1).execute().data)
    u = achados[0] if achados else None
    if not u or not u.get("auth_user_id"):
        return None
    if u.get("reset_expira_em"):
        pedido_em = datetime.fromisoformat(u["reset_expira_em"]) - timedelta(minutes=VALIDADE_MIN)
        if (_agora() - pedido_em).total_seconds() < INTERVALO_S:
            return None
    token = secrets.token_urlsafe(32)
    supabase_update("usuarios", {"reset_hash": _hash(token), "reset_expira_em": (_agora() + timedelta(minutes=VALIDADE_MIN)).isoformat()},
                    filters={"id": u["id"], "tenant_id": u["tenant_id"]})
    return u, token


def usuario_do_token(token):
    """Página pública: o tenant vem do próprio registro. Só devolve se o link ainda vale e o usuário segue ativo."""
    if not token or len(token) > 100:
        return None
    r = supabase_select("usuarios", columns="id,tenant_id,nome,email,auth_user_id,ativo,reset_expira_em",
                        filters={"reset_hash": _hash(token)}, limit=1).data
    u = r[0] if r else None
    if not u or not u.get("ativo") or not u.get("auth_user_id") or datetime.fromisoformat(u["reset_expira_em"]) <= _agora():
        return None
    return u


def encerrar(usuario):
    """Link gasto: não vale mais."""
    supabase_update("usuarios", {"reset_hash": None, "reset_expira_em": None},
                    filters={"id": usuario["id"], "tenant_id": usuario["tenant_id"]})
