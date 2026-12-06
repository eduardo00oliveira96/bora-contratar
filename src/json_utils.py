"""Leitura tolerante de listas gravadas como texto (JSON ou repr de Python)."""
import ast
import json


def lista_de_texto(valor):
    """Converte `valor` em lista; devolve [] se vazio ou ilegível."""
    if not valor:
        return []
    if isinstance(valor, list):
        return valor
    for parse in (json.loads, ast.literal_eval):
        try:
            resultado = parse(valor)
        except (ValueError, SyntaxError, TypeError):
            continue
        return resultado if isinstance(resultado, list) else []
    return []
