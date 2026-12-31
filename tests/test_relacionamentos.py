"""Tabelas com duas chaves para o mesmo pai (id e id+tenant_id): a consulta precisa dizer qual usar, senão o PostgREST responde PGRST201."""
import ast
import glob
import re

# Pais das chaves compostas (migrações 019 e seguintes)
PAIS = "vagas|fichas_tecnicas|admissao_modelos|beneficios|candidatos|candidaturas|usuarios|etapas_entrevista|admissoes|colaboradores"
SEM_CHAVE = re.compile(rf"(?<![\w!])({PAIS})(!inner|!left)?\(")


def test_juncoes_indicam_a_chave():
    ruins = []
    for p in glob.glob("apps/**/*.py", recursive=True):
        for no in ast.walk(ast.parse(open(p, encoding="utf-8").read())):
            if isinstance(no, ast.Constant) and isinstance(no.value, str) and SEM_CHAVE.search(no.value):
                ruins.append(f"{p}:{no.lineno}")
    assert not ruins, ruins
    assert SEM_CHAVE.search("*, candidaturas!inner(vaga_id)") and not SEM_CHAVE.search("candidaturas!x_fkey!inner(vaga_id)")
