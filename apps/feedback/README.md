# Feedback e ciclos de avaliação

Ciclos de feedback (avaliações entre pessoas) com resultados consolidados.

## Dependências

Usa: [`colaboradores`](../colaboradores/README.md), [`core`](../core/README.md)

## Models (regras de negócio e acesso a dados)

| Arquivo | Principais funções/classes |
|---|---|
| `models/feedback.py` | `criar_ciclo`, `get_ciclo`, `encerrar_ciclo`, `editar_ciclo`, `enviadas_do_ciclo`, `excluir_ciclo`, `listar_ciclos`, `avaliacoes_do_ciclo`, `pendentes`, `resultados`, `abrir_avaliacao`, `enviar` … |

## Rotas

| Método | URL | Endpoint | Arquivo |
|---|---|---|---|
| GET | `/feedback/` | `feedback.inicio` | `feedback.py` |
| GET,POST | `/feedback/avaliacao/<uuid:id>` | `feedback.avaliar` | `feedback.py` |
| GET | `/feedback/ciclos/<uuid:id>` | `feedback.ciclo_detalhe` | `feedback.py` |
| GET,POST | `/feedback/ciclos/<uuid:id>/editar` | `feedback.ciclo_editar` | `feedback.py` |
| POST | `/feedback/ciclos/<uuid:id>/encerrar` | `feedback.ciclo_encerrar` | `feedback.py` |
| POST | `/feedback/ciclos/<uuid:id>/excluir` | `feedback.ciclo_excluir` | `feedback.py` |
| GET,POST | `/feedback/ciclos/novo` | `feedback.ciclo_novo` | `feedback.py` |
| GET | `/feedback/resultado/<uuid:ciclo_id>/<uuid:colaborador_id>` | `feedback.ver_resultado` | `feedback.py` |

## Templates

Ficam em `templates/` do módulo, com o mesmo caminho de antes (ex.: `render_template('admin/vagas.html')`):

- `feedback/avaliar.html`
- `feedback/ciclo_detalhe.html`
- `feedback/ciclo_novo.html`
- `feedback/inicio.html`
- `feedback/resultado.html`

## Migrações (`supabase/migrations/`)

- `028_feedback_ciclos.sql`
