"""CEP -> endereço oficial (ViaCEP). Só o CEP, que é público, sai do sistema."""
import requests

from apps.core.validacao import cep as cep_formatado

URL = "https://viacep.com.br/ws/{}/json/"


def buscar_cep(valor):
    """{'cep','logradouro','bairro','cidade','estado'} ou None se o CEP é inválido ou não existe.
    Levanta requests.RequestException se o serviço estiver fora do ar (o chamador decide o que fazer)."""
    c = cep_formatado(valor)
    if not c:
        return None
    r = requests.get(URL.format(c.replace("-", "")), timeout=5)
    r.raise_for_status()
    d = r.json()
    if not isinstance(d, dict) or d.get("erro"):
        return None
    return {"cep": c, "logradouro": d.get("logradouro") or "", "bairro": d.get("bairro") or "",
            "cidade": d.get("localidade") or "", "estado": d.get("uf") or ""}
