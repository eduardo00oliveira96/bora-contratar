# Pesquisas internas

Criação de pesquisas, público-alvo por área, resposta pelo colaborador e resultados agregados.

## Dependências

Usa: [`colaboradores`](../colaboradores/README.md), [`core`](../core/README.md)

## Models (regras de negócio e acesso a dados)

| Arquivo | Principais funções/classes |
|---|---|
| `models/pesquisa.py` | `listar_areas`, `no_publico`, `atualizar_publico`, `criar_pesquisa`, `get_pesquisa`, `perguntas`, `limpar_opcoes`, `adicionar_pergunta`, `remover_pergunta`, `publicar`, `encerrar`, `excluir` … |

## Rotas

| Método | URL | Endpoint | Arquivo |
|---|---|---|---|
| GET | `/pesquisas/` | `pesquisa.inicio` | `pesquisa.py` |
| GET | `/pesquisas/<uuid:id>/editar` | `pesquisa.editar` | `pesquisa.py` |
| POST | `/pesquisas/<uuid:id>/encerrar` | `pesquisa.encerrar_pesquisa` | `pesquisa.py` |
| POST | `/pesquisas/<uuid:id>/excluir` | `pesquisa.excluir_pesquisa` | `pesquisa.py` |
| POST | `/pesquisas/<uuid:id>/perguntas` | `pesquisa.pergunta_nova` | `pesquisa.py` |
| POST | `/pesquisas/<uuid:id>/perguntas/<uuid:pergunta_id>/remover` | `pesquisa.pergunta_remover` | `pesquisa.py` |
| POST | `/pesquisas/<uuid:id>/publicar` | `pesquisa.publicar_pesquisa` | `pesquisa.py` |
| POST | `/pesquisas/<uuid:id>/publico` | `pesquisa.publico_salvar` | `pesquisa.py` |
| GET,POST | `/pesquisas/<uuid:id>/responder` | `pesquisa.responder_pesquisa` | `pesquisa.py` |
| GET | `/pesquisas/<uuid:id>/resultados` | `pesquisa.ver_resultados` | `pesquisa.py` |
| GET,POST | `/pesquisas/nova` | `pesquisa.nova` | `pesquisa.py` |

## Templates

Ficam em `templates/` do módulo, com o mesmo caminho de antes (ex.: `render_template('admin/vagas.html')`):

- `pesquisa/editar.html`
- `pesquisa/inicio.html`
- `pesquisa/nova.html`
- `pesquisa/responder.html`
- `pesquisa/resultados.html`

## Testes

- `tests/test_pesquisa.py`

Rodar só este módulo: `uv run pytest apps/pesquisas`

## Migrações (`supabase/migrations/`)

- `032_pesquisas.sql`
- `033_area_e_publico_pesquisa.sql`
