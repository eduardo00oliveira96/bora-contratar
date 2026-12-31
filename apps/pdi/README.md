# PDI

Plano de Desenvolvimento Individual: planos por colaborador e acompanhamento das ações.

## Dependências

Usa: [`colaboradores`](../colaboradores/README.md), [`core`](../core/README.md)

## Models (regras de negócio e acesso a dados)

| Arquivo | Principais funções/classes |
|---|---|
| `models/pdi.py` | `papel_no_pdi`, `criar`, `ativo_do_colaborador`, `abrir`, `listar`, `editar`, `encerrar`, `adicionar_meta`, `mudar_status_meta`, `remover_meta`, `resumo`, `atrasada` |

## Rotas

| Método | URL | Endpoint | Arquivo |
|---|---|---|---|
| GET | `/pdi/` | `pdi.listar_pdis` | `pdi.py` |
| GET | `/pdi/<uuid:id>` | `pdi.detalhe` | `pdi.py` |
| POST | `/pdi/<uuid:id>/editar` | `pdi.editar_pdi` | `pdi.py` |
| POST | `/pdi/<uuid:id>/encerrar` | `pdi.encerrar_pdi` | `pdi.py` |
| POST | `/pdi/<uuid:id>/metas` | `pdi.meta_nova` | `pdi.py` |
| POST | `/pdi/<uuid:id>/metas/<uuid:meta_id>/remover` | `pdi.meta_remover` | `pdi.py` |
| POST | `/pdi/<uuid:id>/metas/<uuid:meta_id>/situacao` | `pdi.meta_situacao` | `pdi.py` |
| GET,POST | `/pdi/novo/<uuid:colaborador_id>` | `pdi.novo` | `pdi.py` |

## Templates

Ficam em `templates/` do módulo, com o mesmo caminho de antes (ex.: `render_template('admin/vagas.html')`):

- `pdi/detalhe.html`
- `pdi/lista.html`
- `pdi/novo.html`

## Migrações (`supabase/migrations/`)

- `027_pdi.sql`
