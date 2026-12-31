# Espaço do colaborador e mural

Área do colaborador (`/espaco`) e mural interno: publicações com mídia, reações/comentários e aniversários.

## Dependências

Usa: [`admissao`](../admissao/README.md), [`colaboradores`](../colaboradores/README.md), [`core`](../core/README.md), [`empresas`](../empresas/README.md), [`feedback`](../feedback/README.md), [`pdi`](../pdi/README.md), [`pesquisas`](../pesquisas/README.md), [`reunioes`](../reunioes/README.md), [`usuarios`](../usuarios/README.md)

## Models (regras de negócio e acesso a dados)

| Arquivo | Principais funções/classes |
|---|---|
| `models/mural.py` | `anexar`, `get_arquivo`, `remover_arquivo`, `arquivos_do_post`, `aniversarios`, `criar_post`, `get_post`, `atualizar_post`, `arquivar_post`, `alternar_fixado`, `alternar_curtida`, `comentar` … |

## Services (integrações e utilitários)

| Arquivo | Principais funções/classes |
|---|---|
| `services/upload_mural.py` | `nome_para_exibir`, `enviar`, `url_assinada`, `apagar` |

## Rotas

| Método | URL | Endpoint | Arquivo |
|---|---|---|---|
| GET | `/espaco/` | `espaco.inicio` | `espaco.py` |
| POST | `/mural/<uuid:id>/arquivar` | `mural.arquivar` | `mural.py` |
| GET | `/mural/<uuid:id>/arquivos/<uuid:arquivo_id>` | `mural.arquivo` | `mural.py` |
| POST | `/mural/<uuid:id>/arquivos/<uuid:arquivo_id>/remover` | `mural.arquivo_remover` | `mural.py` |
| POST | `/mural/<uuid:id>/comentar` | `mural.comentar_post` | `mural.py` |
| POST | `/mural/<uuid:id>/comentarios/<uuid:comentario_id>/remover` | `mural.remover_comentario_post` | `mural.py` |
| POST | `/mural/<uuid:id>/curtir` | `mural.curtir` | `mural.py` |
| GET,POST | `/mural/<uuid:id>/editar` | `mural.editar` | `mural.py` |
| POST | `/mural/<uuid:id>/fixar` | `mural.fixar` | `mural.py` |
| POST | `/mural/<uuid:id>/ler` | `mural.ler` | `mural.py` |
| POST | `/mural/<uuid:id>/presenca` | `mural.presenca` | `mural.py` |
| POST | `/mural/<uuid:id>/votar` | `mural.votar_enquete` | `mural.py` |
| GET,POST | `/mural/novo` | `mural.novo` | `mural.py` |

## Templates

Ficam em `templates/` do módulo, com o mesmo caminho de antes (ex.: `render_template('admin/vagas.html')`):

- `espaco/inicio.html`
- `espaco/mural_form.html`

## Migrações (`supabase/migrations/`)

- `023_mural.sql`
- `024_mural_interacao.sql`
- `025_mural_midia_e_datas.sql`
