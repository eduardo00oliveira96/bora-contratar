# Reuniões 1:1

Agendamento e acompanhamento de reuniões 1:1 entre líder e colaborador.

## Dependências

Usa: [`colaboradores`](../colaboradores/README.md), [`core`](../core/README.md), [`pdi`](../pdi/README.md)

## Models (regras de negócio e acesso a dados)

| Arquivo | Principais funções/classes |
|---|---|
| `models/reuniao.py` | `papel_na_reuniao`, `agendar`, `get_reuniao`, `abrir`, `listar`, `resumo`, `meu_colaborador`, `salvar_pauta`, `reagendar`, `concluir`, `cancelar`, `adicionar_acao` … |

## Rotas

| Método | URL | Endpoint | Arquivo |
|---|---|---|---|
| GET | `/reunioes/` | `reuniao.listar_reunioes` | `reuniao.py` |
| GET | `/reunioes/<uuid:id>` | `reuniao.detalhe` | `reuniao.py` |
| POST | `/reunioes/<uuid:id>/acoes` | `reuniao.acao_nova` | `reuniao.py` |
| POST | `/reunioes/<uuid:id>/acoes/<uuid:acao_id>/alternar` | `reuniao.acao_alternar` | `reuniao.py` |
| POST | `/reunioes/<uuid:id>/acoes/<uuid:acao_id>/remover` | `reuniao.acao_remover` | `reuniao.py` |
| POST | `/reunioes/<uuid:id>/cancelar` | `reuniao.cancelar_reuniao` | `reuniao.py` |
| POST | `/reunioes/<uuid:id>/concluir` | `reuniao.concluir_reuniao` | `reuniao.py` |
| POST | `/reunioes/<uuid:id>/pauta` | `reuniao.pauta` | `reuniao.py` |
| POST | `/reunioes/<uuid:id>/reagendar` | `reuniao.reagendar_reuniao` | `reuniao.py` |
| GET,POST | `/reunioes/nova/<uuid:colaborador_id>` | `reuniao.nova` | `reuniao.py` |

## Templates

Ficam em `templates/` do módulo, com o mesmo caminho de antes (ex.: `render_template('admin/vagas.html')`):

- `reuniao/detalhe.html`
- `reuniao/lista.html`
- `reuniao/nova.html`

## Migrações (`supabase/migrations/`)

- `026_reunioes_1a1.sql`
