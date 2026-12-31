# Painel do RH

Tela inicial do painel (`/admin/`) com KPIs e gráficos, relatório de funil por período e a página de upgrade de plano.

## Dependências

Usa: [`core`](../core/README.md), [`vagas`](../vagas/README.md)

## Models (regras de negócio e acesso a dados)

| Arquivo | Principais funções/classes |
|---|---|
| `models/dashboard.py` | `get_kpis`, `get_vagas_por_status`, `get_candidatos_por_status`, `get_notas_distribuicao`, `get_vagas_por_mes`, `get_recentes` |
| `models/relatorios.py` | `calcular_funil`, `get_funil` |

## Rotas

| Método | URL | Endpoint | Arquivo |
|---|---|---|---|
| GET | `/admin/` | `painel.dashboard` | `painel.py` |
| GET | `/admin/relatorios` | `painel.relatorios` | `painel.py` |
| GET | `/admin/upgrade` | `painel.upgrade` | `painel.py` |

## Templates

Ficam em `templates/` do módulo, com o mesmo caminho de antes (ex.: `render_template('admin/vagas.html')`):

- `admin/dashboard.html`
- `admin/relatorios.html`
- `admin/upgrade.html`

## Testes

- `tests/test_relatorios.py`

Rodar só este módulo: `uv run pytest apps/painel`
