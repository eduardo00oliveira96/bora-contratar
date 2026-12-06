"""Texto rico (descrição, requisitos e habilidades de fichas e vagas).

O editor do navegador envia HTML. Nada que vem do navegador é confiável, então:
  - ao salvar, o HTML passa por `sanitizar` (lista fechada de tags e atributos);
  - ao exibir, o filtro `rich` sanitiza de novo (dados antigos ou gravados por outro caminho);
  - para a IA, `para_texto` devolve texto simples.

Valores antigos, sem nenhuma tag (texto puro com quebras de linha), continuam válidos.
"""
import re
from html.parser import HTMLParser

import nh3
from markupsafe import Markup, escape

TAGS = {"p", "br", "strong", "b", "em", "i", "u", "s", "ul", "ol", "li", "h2", "h3", "blockquote", "a"}
ATRIBUTOS = {"a": {"href"}}
ESQUEMAS = {"http", "https", "mailto"}
_TAG = re.compile(r"</?[a-zA-Z][^>]*>")

CAMPOS_RICOS = ("descricao", "requisitos", "habilidades")


def tem_html(valor):
    return bool(valor) and bool(_TAG.search(valor))


class _ParaTexto(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.partes = []

    def handle_starttag(self, tag, attrs):
        if tag == "li":
            self.partes.append("\n- ")
        elif tag in ("p", "br", "h2", "h3", "blockquote", "ul", "ol"):
            self.partes.append("\n")

    def handle_endtag(self, tag):
        if tag in ("p", "h2", "h3", "blockquote", "ul", "ol"):
            self.partes.append("\n")

    def handle_data(self, data):
        self.partes.append(data)


def para_texto(valor):
    """HTML (ou texto) -> texto simples, com listas como '- item' e parágrafos separados."""
    if not valor:
        return ""
    if not tem_html(valor):
        return str(valor)
    # Limpa antes: o conteúdo de <script> e <style> é descartado, não vira texto
    valor = nh3.clean(str(valor), tags=TAGS, attributes=ATRIBUTOS, url_schemes=ESQUEMAS)
    p = _ParaTexto()
    p.feed(valor)
    p.close()
    texto = re.sub(r"[ \t]+\n", "\n", "".join(p.partes))
    return re.sub(r"\n{3,}", "\n\n", texto).strip()


def sanitizar(valor):
    """Devolve o valor pronto para gravar. Texto puro passa direto; HTML é limpo."""
    if valor is None:
        return None
    valor = str(valor)
    if not tem_html(valor):
        return valor.strip()
    limpo = nh3.clean(
        valor, tags=TAGS, attributes=ATRIBUTOS, url_schemes=ESQUEMAS,
        link_rel="noopener noreferrer nofollow",
    )
    limpo = limpo.replace("&nbsp;", " ").replace("\xa0", " ")  # editores trocam espaços por nbsp
    # O editor vazio entrega "<p><br></p>": isso conta como vazio.
    return limpo if para_texto(limpo).strip() else ""


def rich(valor):
    """Filtro Jinja: HTML seguro para exibir. Texto puro é escapado e mantém as quebras de linha."""
    if not valor:
        return Markup("")
    valor = str(valor)
    if tem_html(valor):
        return Markup(sanitizar(valor))
    return Markup(str(escape(valor)).replace("\r\n", "\n").replace("\n", "<br>"))


def sanitizar_campos(dados, campos=CAMPOS_RICOS):
    """Sanitiza, num dicionário, apenas os campos de texto rico presentes."""
    for c in campos:
        if c in dados and dados[c] is not None:
            dados[c] = sanitizar(dados[c])
    return dados
