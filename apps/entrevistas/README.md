# Entrevistas

Pipeline de etapas por candidato (kanban, agenda, avaliação de cada etapa), etapas copiadas da ficha da vaga e visão do entrevistador.

## Dependências

Usa: [`candidaturas`](../candidaturas/README.md), [`core`](../core/README.md), [`notificacoes`](../notificacoes/README.md), [`vagas`](../vagas/README.md)

## Models (regras de negócio e acesso a dados)

| Arquivo | Principais funções/classes |
|---|---|
| `models/entrevista.py` | `criar_etapas_padrao`, `copiar_etapas_da_ficha`, `get_etapas_da_vaga`, `adicionar_etapa`, `remover_etapa`, `get_etapa_by_id`, `get_entrevista_com_vaga`, `iniciar_entrevistas_candidato`, `get_progresso_candidato`, `avancar_etapa`, `get_vagas_entrevistas_resumo`, `get_candidatos_selecionados` … |

## Rotas

| Método | URL | Endpoint | Arquivo |
|---|---|---|---|
| GET | `/admin/entrevistas` | `entrevistas_admin.entrevistas_listar` | `admin.py` |
| GET | `/entrevistas/agenda` | `entrevista.agenda` | `entrevista.py` |
| POST | `/entrevistas/api/mover` | `entrevista.kanban_mover` | `entrevista.py` |
| GET | `/entrevistas/candidatura/<uuid:id>` | `entrevista.candidato_progresso` | `entrevista.py` |
| GET | `/entrevistas/candidatura/<uuid:id>/curriculo` | `entrevista.candidato_curriculo` | `entrevista.py` |
| POST | `/entrevistas/candidatura/<uuid:id>/iniciar` | `entrevista.iniciar_por_candidato` | `entrevista.py` |
| GET | `/entrevistas/candidatura/<uuid:id>/vista` | `entrevista.candidato_vista` | `entrevista.py` |
| POST | `/entrevistas/entrevista/<uuid:id>/agendar` | `entrevista.agendar_entrevista_route` | `entrevista.py` |
| POST | `/entrevistas/entrevista/<uuid:id>/avancar` | `entrevista.avancar_etapa_route` | `entrevista.py` |
| POST | `/entrevistas/entrevista/<uuid:id>/reagendar` | `entrevista.reagendar_entrevista_route` | `entrevista.py` |
| GET | `/entrevistas/vaga/<uuid:id>` | `entrevista.pipeline` | `entrevista.py` |
| POST | `/entrevistas/vaga/<uuid:id>/configurar` | `entrevista.configurar` | `entrevista.py` |
| POST | `/entrevistas/vaga/<uuid:id>/contratar/<uuid:candidatura_id>` | `entrevista.contratar` | `entrevista.py` |

## Templates

Ficam em `templates/` do módulo, com o mesmo caminho de antes (ex.: `render_template('admin/vagas.html')`):

- `admin/entrevistas/agenda.html`
- `admin/entrevistas/candidato.html`
- `admin/entrevistas/candidato_vista.html`
- `admin/entrevistas/kanban.html`
- `admin/entrevistas/lista.html`
- `admin/entrevistas/pipeline.html`
- `admin/entrevistas/pipeline.html.bak`

## Testes

- `tests/test_kanban_mover.py`

Rodar só este módulo: `uv run pytest apps/entrevistas`

## Migrações (`supabase/migrations/`)

- `006_entrevistas_fluxo.sql`
- `010_add_tenant_id_entrevistas.sql`
