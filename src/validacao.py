"""Validação de valores que o admin da empresa digita e a página pública usa em links e CSS."""
import re
from urllib.parse import urlparse

_COR = re.compile(r"^#[0-9a-fA-F]{6}$")
_PROIBIDOS = set(" \t\r\n<>\"'\\")


def url_http(valor):
    """O próprio valor se for um endereço http(s) com domínio; senão None. Bloqueia javascript:, data: etc."""
    valor = (valor or "").strip()
    if not valor or len(valor) > 300 or _PROIBIDOS & set(valor):
        return None
    p = urlparse(valor)
    return valor if p.scheme in ("http", "https") and p.netloc else None


def cor_hex(valor):
    """O próprio valor se for #RRGGBB; senão None."""
    valor = (valor or "").strip()
    return valor if _COR.match(valor) else None


def cpf_valido(cpf):
    """Valida CPF (11 dígitos + dígitos verificadores), aceitando máscara."""
    digitos = "".join(c for c in (cpf or "") if c.isdigit())
    if len(digitos) != 11 or digitos == digitos[0] * 11:
        return False
    for i in (9, 10):
        soma = sum(int(digitos[j]) * (i + 1 - j) for j in range(i))
        if (soma * 10 % 11) % 10 != int(digitos[i]):
            return False
    return True
