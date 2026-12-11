import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from flask.json.tag import TaggedJSONSerializer
from flask.sessions import SecureCookieSessionInterface


class _SerializadorCifrado:
    """Cifra (Fernet: AES + HMAC) o JSON da sessão antes de o itsdangerous assiná-lo."""

    def __init__(self, secret_key):
        # chave de cifra derivada do SECRET_KEY, com rótulo próprio para não ser igual à de assinatura
        self._fernet = Fernet(base64.urlsafe_b64encode(hashlib.sha256(b"sessao-cifrada:" + secret_key.encode()).digest()))
        self._json = TaggedJSONSerializer()

    def dumps(self, valor):
        return self._fernet.encrypt(self._json.dumps(valor).encode()).decode()

    def loads(self, texto):
        try:
            return self._json.loads(self._fernet.decrypt(texto.encode()).decode())
        except InvalidToken:
            # Cookie antigo (assinado, mas não cifrado). O Flask só trata assinatura inválida, não payload inválido:
            # levantar erro aqui viraria 500. Sessão vazia = o usuário só faz login de novo.
            return {}


def sessao_cifrada(secret_key):
    interface = SecureCookieSessionInterface()
    interface.serializer = _SerializadorCifrado(secret_key)
    return interface
