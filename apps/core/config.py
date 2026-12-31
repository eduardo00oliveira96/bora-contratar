import base64
import json
import os
from datetime import timedelta
from urllib.parse import urlparse
from dotenv import load_dotenv

load_dotenv()


def _papel_da_chave(chave):
    """Devolve o campo 'role' do payload JWT da chave do Supabase.

    Não valida a assinatura: a chave vem do próprio ambiente e aqui só
    interessa distinguir a service_role (backend) da anon (pública).
    """
    try:
        payload = chave.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        return json.loads(base64.urlsafe_b64decode(payload)).get("role")
    except Exception:
        return None


def _hosts_confiaveis():
    """Hosts aceitos no cabeçalho Host: TRUSTED_HOSTS (separados por vírgula), o domínio de APP_BASE_URL e, fora de produção, os locais."""
    hosts = [h.strip() for h in os.getenv("TRUSTED_HOSTS", "").split(",") if h.strip()]
    base = urlparse(os.getenv("APP_BASE_URL", "")).hostname
    if base:
        hosts.append(base)
    if os.getenv("APP_ENV", "").lower() != "production":
        hosts += ["localhost", "127.0.0.1"]
    return hosts


class Config:
    SECRET_KEY = os.environ["SECRET_KEY"]
    # Em produção (APP_ENV=production) o modo debug é ignorado, mesmo que DEBUG=True
    # tenha ficado no ambiente: o debugger do Werkzeug permite executar código.
    PRODUCAO = os.getenv("APP_ENV", "").lower() == "production"
    DEBUG = (os.getenv("DEBUG", "False").lower() == "true") and not PRODUCAO
    TRUSTED_HOSTS = _hosts_confiaveis()  # o Flask responde 400 a qualquer outro Host
    PORT = int(os.getenv("PORT", 5000))
    # CSP_REPORT_ONLY=true só registra violações no navegador, sem bloquear (útil para ajustar a política)
    CSP_REPORT_ONLY = os.getenv("CSP_REPORT_ONLY", "false").lower() == "true"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = not DEBUG
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # currículo (até 10 MB) mais o restante do formulário

    MAIL_SERVER = os.getenv("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.getenv("MAIL_PORT", 587))
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "true").lower() == "true"
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER", "noreply@boracontratar.com.br")
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_DEFAULT = os.getenv("RATELIMIT_DEFAULT", "200 per minute")


# Falha no boot, e não em produção, se as configurações críticas estiverem erradas.
if Config.PRODUCAO and _papel_da_chave(os.getenv("SUPABASE_KEY", "")) != "service_role":
    raise RuntimeError(
        "SUPABASE_KEY precisa ser a chave service_role em produção. A chave anon é "
        "pública (vai para o navegador) e, com o RLS habilitado nas tabelas, o app "
        "deixaria de enxergá-las ou dependeria do cliente para isolar os tenants."
    )

if Config.PRODUCAO and not Config.TRUSTED_HOSTS:
    raise RuntimeError(
        "Defina APP_BASE_URL ou TRUSTED_HOSTS em produção: sem a lista de hosts, o cabeçalho Host "
        "(que vem do cliente) poderia forjar os links enviados por e-mail."
    )

if Config.PRODUCAO and Config.RATELIMIT_STORAGE_URI.startswith("memory://"):
    raise RuntimeError(
        "RATELIMIT_STORAGE_URI não pode ser 'memory://' em produção: cada processo "
        "teria seu próprio contador e o limite de requisições (inclusive o do login) "
        "seria burlado distribuindo as tentativas entre workers ou reiniciando o app. "
        "Configure um backend compartilhado (ex.: redis://...)."
    )
