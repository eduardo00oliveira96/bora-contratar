# Empresa (tenant)

Dados da empresa: configuração (logo, cores, setor, porte, endereço com busca de CEP e coordenadas geocodificadas) e leitura das vagas da empresa para a página de carreira.

## Dependências

Usa: [`core`](../core/README.md), [`vagas`](../vagas/README.md)

## Models (regras de negócio e acesso a dados)

| Arquivo | Principais funções/classes |
|---|---|
| `models/empresa.py` | `endereco_linha`, `get_empresa_by_tenant_id`, `get_empresa_by_slug`, `atualizar_empresa`, `get_vagas_da_empresa`, `get_setores_disponiveis`, `get_portes_disponiveis` |

## Services (integrações e utilitários)

| Arquivo | Principais funções/classes |
|---|---|
| `services/cep.py` | `buscar_cep` |
| `services/geocodificar.py` | `tentativas`, `geocodificar` |
| `services/upload_imagem.py` | `detectar_imagem`, `upload_imagem_empresa` |

## Rotas

| Método | URL | Endpoint | Arquivo |
|---|---|---|---|
| GET | `/admin/empresa/cep/<cep>` | `empresas.consultar_cep` | `empresa.py` |
| GET,POST | `/admin/empresa/config` | `empresas.configurar_empresa` | `empresa.py` |

## Templates

Ficam em `templates/` do módulo, com o mesmo caminho de antes (ex.: `render_template('admin/vagas.html')`):

- `admin/config_empresa.html`

## Testes

- `tests/test_cep.py`
- `tests/test_endereco.py`
- `tests/test_geocodificar.py`

Rodar só este módulo: `uv run pytest apps/empresas`

## Migrações (`supabase/migrations/`)

- `012_criar_empresas.sql`
- `013_storage_empresas.sql`
- `034_endereco_empresa.sql`
- `035_coordenadas_empresa.sql`
