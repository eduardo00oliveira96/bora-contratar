"""Rate limit compartilhado: os módulos importam `limiter` daqui e o `app.py` o inicializa."""
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from apps.core.config import Config

limiter = Limiter(key_func=get_remote_address, storage_uri=Config.RATELIMIT_STORAGE_URI)
