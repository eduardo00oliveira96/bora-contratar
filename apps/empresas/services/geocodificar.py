"""Endereço -> coordenadas, via Nominatim (OpenStreetMap). Só é chamado quando o admin salva o endereço da empresa."""
import logging
import os
import time

import requests

logger = logging.getLogger(__name__)
URL = "https://nominatim.openstreetmap.org/search"
# A política do Nominatim exige um User-Agent que identifique o app; configure GEOCODER_USER_AGENT com o contato do operador.
USER_AGENT = os.getenv("GEOCODER_USER_AGENT", "app-geocoder/1.0")
PAUSA = 1.1  # política de uso: no máximo 1 requisição por segundo

ESTADOS = {
    "AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia", "CE": "Ceará", "DF": "Distrito Federal",
    "ES": "Espírito Santo", "GO": "Goiás", "MA": "Maranhão", "MT": "Mato Grosso", "MS": "Mato Grosso do Sul", "MG": "Minas Gerais",
    "PA": "Pará", "PB": "Paraíba", "PR": "Paraná", "PE": "Pernambuco", "PI": "Piauí", "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte",
    "RS": "Rio Grande do Sul", "RO": "Rondônia", "RR": "Roraima", "SC": "Santa Catarina", "SP": "São Paulo", "SE": "Sergipe", "TO": "Tocantins",
}


def _buscar(**params):
    r = requests.get(URL, params={**params, "format": "jsonv2", "limit": 1, "countrycodes": "br"},
                     headers={"User-Agent": USER_AGENT}, timeout=6)
    r.raise_for_status()
    achados = r.json()
    if not achados:
        return None
    lat, lng = float(achados[0]["lat"]), float(achados[0]["lon"])
    return (lat, lng) if -34.0 <= lat <= 6.0 and -75.0 <= lng <= -28.0 else None  # fora do Brasil = resultado duvidoso


def tentativas(e):
    """Buscas do mais preciso ao menos, como (precisão, parâmetros). Busca estruturada acerta mais que texto corrido."""
    rua = (e.get("logradouro") or "").strip()
    numero = (e.get("numero") or "").strip()
    cidade = (e.get("cidade") or "").strip()
    uf = (e.get("estado") or "").strip().upper()
    estado = ESTADOS.get(uf, uf)
    cep = (e.get("cep") or "").strip()
    base = {k: v for k, v in (("city", cidade), ("state", estado), ("country", "Brasil")) if v}
    saida = []
    if rua and numero:
        saida.append(("endereco", {**base, "street": f"{numero} {rua}"}))
    if rua:
        saida.append(("rua", {**base, "street": rua}))
    if cep:
        saida.append(("cep", {"postalcode": cep, "country": "Brasil"}))
    if cidade:
        saida.append(("cidade", base))
    return saida


def geocodificar(e):
    """(lat, lng, precisao) com precisao 'endereco' | 'rua' | 'cep' | 'cidade'; (None, None, None) se nada foi achado ou o serviço falhou.
    `e` é o dict da empresa (logradouro, numero, cidade, estado, cep)."""
    primeira = True
    for precisao, params in tentativas(e):
        if not primeira:
            time.sleep(PAUSA)
        primeira = False
        try:
            achou = _buscar(**params)
        except (requests.RequestException, ValueError, KeyError, IndexError) as erro:
            logger.warning("Geocodificação falhou (%s): %s", precisao, erro)
            return None, None, None  # o serviço está fora: insistir só atrasaria o salvamento
        if achou:
            return (*achou, precisao)
    return None, None, None
