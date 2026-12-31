# Colaboradores

Cadastro de colaboradores (criados a partir da admissão ou manualmente), convite de acesso e vínculo com usuário.

## Dependências

Usa: [`core`](../core/README.md), [`pdi`](../pdi/README.md), [`reunioes`](../reunioes/README.md), [`usuarios`](../usuarios/README.md)

## Models (regras de negócio e acesso a dados)

| Arquivo | Principais funções/classes |
|---|---|
| `models/colaborador.py` | `gestores_disponiveis`, `criar_da_admissao`, `criar_manual`, `get_colaborador`, `pode_ver`, `visiveis`, `listar_colaboradores`, `atualizar`, `desligar`, `reativar`, `do_candidatura`, `gerar_convite` … |

## Rotas

| Método | URL | Endpoint | Arquivo |
|---|---|---|---|
| GET | `/admin/colaboradores/` | `colaborador.listar` | `colaborador.py` |
| GET | `/admin/colaboradores/<uuid:id>` | `colaborador.detalhe` | `colaborador.py` |
| POST | `/admin/colaboradores/<uuid:id>/convidar` | `colaborador.convidar` | `colaborador.py` |
| POST | `/admin/colaboradores/<uuid:id>/desligar` | `colaborador.desligar_colaborador` | `colaborador.py` |
| POST | `/admin/colaboradores/<uuid:id>/editar` | `colaborador.editar` | `colaborador.py` |
| POST | `/admin/colaboradores/<uuid:id>/reativar` | `colaborador.reativar_colaborador` | `colaborador.py` |
| GET,POST | `/admin/colaboradores/novo` | `colaborador.novo` | `colaborador.py` |

## Templates

Ficam em `templates/` do módulo, com o mesmo caminho de antes (ex.: `render_template('admin/vagas.html')`):

- `admin/colaborador_convite.html`
- `admin/colaborador_detalhe.html`
- `admin/colaborador_form.html`
- `admin/colaboradores.html`

## Migrações (`supabase/migrations/`)

- `021_colaboradores.sql`
- `022_acesso_colaborador.sql`
