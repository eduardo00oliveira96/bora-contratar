# Notificações

Notificações in-app (sino no painel) e por e-mail para os eventos do fluxo de solicitação e entrevistas. Detalhes em [docs/notificacoes.md](../../docs/notificacoes.md).

## Dependências

Usa: [`core`](../core/README.md), [`solicitacoes`](../solicitacoes/README.md), [`usuarios`](../usuarios/README.md)

## Models (regras de negócio e acesso a dados)

| Arquivo | Principais funções/classes |
|---|---|
| `models/notificacao.py` | `listar_notificacoes`, `notificacoes_nao_lidas`, `nao_lidas_em_cache`, `invalidar_nao_lidas`, `marcar_como_lida`, `marcar_todas_como_lidas`, `notificar_gestor`, `notificar_rh`, `notificar_aprovadores`, `notificar_entrevista_agendada`, `notificar_entrevista_reagendada`, `notificar_candidato_aprovado` … |

## Rotas

| Método | URL | Endpoint | Arquivo |
|---|---|---|---|
| GET | `/notificacoes` | `notificacao.listar` | `notificacao.py` |
| POST | `/notificacoes/<uuid:id>/ler` | `notificacao.ler` | `notificacao.py` |
| POST | `/notificacoes/ler-todas` | `notificacao.ler_todas` | `notificacao.py` |
| GET | `/notificacoes/nao-lidas` | `notificacao.nao_lidas` | `notificacao.py` |

## Templates

Ficam em `templates/` do módulo, com o mesmo caminho de antes (ex.: `render_template('admin/vagas.html')`):

- `notificacoes.html`

## Migrações (`supabase/migrations/`)

- `009_notificacoes.sql`
