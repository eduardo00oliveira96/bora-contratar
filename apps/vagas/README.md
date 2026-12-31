# Vagas, fichas técnicas e benefícios

Ciclo de vida da vaga (criar, editar, encerrar, excluir se não houver candidaturas), lista de candidatos e comparativo por vaga, fichas técnicas reutilizáveis (modelo de vaga), catálogo de benefícios e lista de espera.

## Dependências

Usa: [`admissao`](../admissao/README.md), [`candidaturas`](../candidaturas/README.md), [`core`](../core/README.md)

## Models (regras de negócio e acesso a dados)

| Arquivo | Principais funções/classes |
|---|---|
| `models/beneficio.py` | `listar_beneficios`, `get_beneficio_by_id`, `criar_beneficio`, `atualizar_beneficio`, `excluir_beneficio`, `get_beneficios_da_vaga`, `set_beneficios_da_vaga`, `copiar_beneficios_da_ficha` |
| `models/ficha_tecnica.py` | `listar_fichas`, `get_ficha_by_id`, `criar_ficha`, `atualizar_ficha`, `arquivar_ficha`, `get_ficha_beneficios`, `set_ficha_beneficios` |
| `models/lista_espera.py` | `adicionar_lista_espera` |
| `models/vaga.py` | `get_all_vagas`, `get_vaga_by_id`, `get_vaga_public_by_id`, `create_vaga`, `update_vaga`, `close_vaga`, `excluir_vaga`, `publicar_vaga`, `get_all_vagas_public`, `get_vagas_solicitadas`, `criar_solicitacao`, `preencher_ficha_tecnica`, `triar_solicitacao` … |

## Services (integrações e utilitários)

| Arquivo | Principais funções/classes |
|---|---|
| `services/obter_dados_vaga.py` | `obter_dados_vaga` |

## Rotas

| Método | URL | Endpoint | Arquivo |
|---|---|---|---|
| GET | `/admin/beneficios` | `vagas.beneficios_listar` | `beneficios.py` |
| GET,POST | `/admin/beneficios/<uuid:id>/editar` | `vagas.beneficios_editar` | `beneficios.py` |
| POST | `/admin/beneficios/<uuid:id>/excluir` | `vagas.beneficios_excluir` | `beneficios.py` |
| GET,POST | `/admin/beneficios/novo` | `vagas.beneficios_novo` | `beneficios.py` |
| GET | `/admin/fichas` | `vagas.fichas_listar` | `fichas.py` |
| POST | `/admin/fichas/<uuid:id>/arquivar` | `vagas.fichas_arquivar` | `fichas.py` |
| GET,POST | `/admin/fichas/<uuid:id>/editar` | `vagas.fichas_editar` | `fichas.py` |
| GET,POST | `/admin/fichas/nova` | `vagas.fichas_nova` | `fichas.py` |
| GET | `/admin/vaga/<uuid:id>/candidatos` | `vagas.vaga_candidatos` | `vagas.py` |
| GET | `/admin/vaga/<uuid:id>/comparar` | `vagas.vaga_comparar` | `vagas.py` |
| GET,POST | `/admin/vaga/<uuid:id>/editar` | `vagas.vaga_editar` | `vagas.py` |
| POST | `/admin/vaga/<uuid:id>/encerrar` | `vagas.vaga_encerrar` | `vagas.py` |
| POST | `/admin/vaga/<uuid:id>/excluir` | `vagas.vaga_excluir` | `vagas.py` |
| GET,POST | `/admin/vaga/nova` | `vagas.vaga_nova` | `vagas.py` |
| GET | `/admin/vagas` | `vagas.vagas_listar` | `vagas.py` |

## Templates

Ficam em `templates/` do módulo, com o mesmo caminho de antes (ex.: `render_template('admin/vagas.html')`):

- `admin/beneficio_form.html`
- `admin/beneficios.html`
- `admin/candidatos.html`
- `admin/comparativo.html`
- `admin/ficha_form.html`
- `admin/fichas.html`
- `admin/vaga_form.html`
- `admin/vagas.html`

## Migrações (`supabase/migrations/`)

- `005_fichas_tecnicas.sql`
- `007_beneficios.sql`
- `008_remove_centro_custo.sql`
- `014_lista_espera.sql`
- `015_status_vaga_ajustes.sql`
- `018_beneficios_e_contratacao.sql`
