import os
import time
from functools import wraps
from flask import session, redirect, url_for, request, g, flash
import jwt as pyjwt
from models.usuario import revalidar_usuario
from src.permissoes import permite

REVALIDAR_A_CADA = 300  # segundos

JWT_SECRET = os.environ.get("SUPABASE_JWT_SECRET", "")

_jwks = None


def _jwks_client():
    global _jwks
    if _jwks is None:
        url = os.environ["SUPABASE_URL"].rstrip("/") + "/auth/v1/.well-known/jwks.json"
        _jwks = pyjwt.PyJWKClient(url, cache_keys=True, lifespan=3600)
    return _jwks


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user" not in session:
            return redirect(url_for("auth.login", next=request.url))

        def encerrar(msg):
            session.clear()
            flash(msg, "warning")
            return redirect(url_for("auth.login"))

        # Sessões antigas guardavam o token no cookie: confere como antes e descarta o token
        legado = session.pop("access_token", None)
        if legado and not verificar_jwt(legado):
            return encerrar("Sessão expirada. Faça login novamente.")
        exp = session.get("token_exp")
        if exp and exp < time.time():
            return encerrar("Sessão expirada. Faça login novamente.")

        # A cada 5 minutos relê o usuário: desativação e mudança de papel passam a valer rápido
        agora = time.time()
        if agora - session.get("revalidado_em", 0) > REVALIDAR_A_CADA:
            u = session["user"]
            atual = revalidar_usuario(u.get("id"), u.get("tenant_id"))
            if not atual or not atual.get("ativo"):
                return encerrar("Seu acesso foi desativado. Contate o administrador.")
            session["user"] = atual
            session["revalidado_em"] = agora

        g.usuario = session["user"]
        return f(*args, **kwargs)
    return decorated_function


def role_required(*papeis_permitidos):
    def decorator(f):
        @wraps(f)
        @login_required
        def decorated_function(*args, **kwargs):
            if (g.usuario.get("papel") not in papeis_permitidos
                    and not permite(g.usuario.get("permissoes"), request.endpoint)):
                return redirect(url_for("admin.dashboard"))
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def verificar_jwt(token):
    try:
        alg = pyjwt.get_unverified_header(token).get("alg")
        if alg not in ("HS256", "ES256", "RS256"):
            return None
        if alg == "HS256":
            # Supabase local / projetos com segredo legado
            if not JWT_SECRET:
                return None
            key = JWT_SECRET
        else:
            # Projetos com JWT Signing Keys assimétricas (ES256/RS256): chave pública via JWKS
            key = _jwks_client().get_signing_key_from_jwt(token).key
        return pyjwt.decode(
            token,
            key,
            algorithms=[alg],
            audience="authenticated",
            options={"require": ["sub", "exp"]}
        )
    except pyjwt.ExpiredSignatureError:
        return None
    except (pyjwt.InvalidTokenError, pyjwt.PyJWKClientError):
        return None
