# Solicitações de contratação

Fluxo de solicitação de vaga pelo gestor: triagem do RH, ajustes, aprovação e virada em vaga publicada.

## Dependências

Usa: [`core`](../core/README.md), [`entrevistas`](../entrevistas/README.md), [`notificacoes`](../notificacoes/README.md), [`vagas`](../vagas/README.md)

## Models (regras de negócio e acesso a dados)

| Arquivo | Principais funções/classes |
|---|---|
| `models/solicitacao.py` | `adicionar_aprovador`, `get_aprovadores_da_solicitacao`, `registrar_parecer_aprovador`, `verificar_status_aprovacao`, `get_aprovacao_pendente`, `listar_aprovadores_disponiveis` |

## Rotas

| Método | URL | Endpoint | Arquivo |
|---|---|---|---|
| GET | `/admin/solicitacoes` | `solicitacoes_admin.solicitacoes_listar` | `admin.py` |
| GET | `/solicitacao/<uuid:id>` | `solicitacao.detalhes` | `solicitacao.py` |
| GET,POST | `/solicitacao/<uuid:id>/ajustar` | `solicitacao.ajustar` | `solicitacao.py` |
| POST | `/solicitacao/<uuid:id>/aprovar` | `solicitacao.aprovar` | `solicitacao.py` |
| POST | `/solicitacao/<uuid:id>/cancelar` | `solicitacao.cancelar` | `solicitacao.py` |
| POST | `/solicitacao/<uuid:id>/publicar` | `solicitacao.publicar` | `solicitacao.py` |
| POST | `/solicitacao/<uuid:id>/recrutar` | `solicitacao.iniciar_recrutamento` | `solicitacao.py` |
| POST | `/solicitacao/<uuid:id>/recusar` | `solicitacao.recusar` | `solicitacao.py` |
| GET,POST | `/solicitacao/<uuid:id>/triar` | `solicitacao.triar` | `solicitacao.py` |
| GET,POST | `/solicitacao/nova` | `solicitacao.nova` | `solicitacao.py` |

## Templates

Ficam em `templates/` do módulo, com o mesmo caminho de antes (ex.: `render_template('admin/vagas.html')`):

- `admin/solicitacoes.html`
- `admin/solicitacoes_tabela.html`
- `solicitacao/ajustar.html`
- `solicitacao/detalhes.html`
- `solicitacao/form.html`
- `solicitacao/triagem.html`

## Migrações (`supabase/migrations/`)

- `004_solicitacao_flow.sql`
