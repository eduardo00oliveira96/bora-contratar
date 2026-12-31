# Candidatos e candidaturas

Candidatos, candidaturas e seu status; currículo (upload, extração de texto), avaliação por IA do currículo contra a vaga (`ia/`), recusa em lote com modelos de e-mail, banco de talentos, exportação CSV e anonimização (LGPD).

## Dependências

Usa: [`admissao`](../admissao/README.md), [`core`](../core/README.md), [`empresas`](../empresas/README.md), [`notificacoes`](../notificacoes/README.md), [`testes`](../testes/README.md), [`vagas`](../vagas/README.md)

## Models (regras de negócio e acesso a dados)

| Arquivo | Principais funções/classes |
|---|---|
| `models/candidato.py` | `criar_ou_buscar_candidato`, `anonimizar_candidato` |
| `models/candidatura.py` | `create_candidatura`, `update_candidatura_ai_eval`, `get_candidaturas_by_vaga`, `get_candidatura_by_id`, `selecionar_candidato`, `update_candidatura_status`, `contratar_candidato`, `get_candidatura_by_cpf`, `update_candidatura_erro`, `reset_candidatura_ai_eval`, `mover_banco_talentos`, `update_observacoes_rh` … |
| `models/recusa.py` | `renderizar`, `carregar_recusaveis`, `recusar_em_lote`, `listar_modelos`, `salvar_modelo`, `excluir_modelo` |

## Services (integrações e utilitários)

| Arquivo | Principais funções/classes |
|---|---|
| `services/extrair_texto.py` | `limpar_texto`, `extrair_texto_pdf` |
| `services/upload_curriculo.py` | `upload_curriculo`, `get_curriculo_url`, `remover_curriculos` |

## IA (avaliação de currículo)

| Arquivo | Principais funções/classes |
|---|---|
| `ia/agente_avaliar_cv.py` | `AvaliacaoCV`, `recomendar`, `avaliar_cv`, `avaliar_em_segundo_plano`, `aquecer`, `recuperar_pendentes`, `iniciar_recuperacao` |
| `ia/prompt_avaliar_cv.py` | `prompt_avaliar_cv` |

## Rotas

| Método | URL | Endpoint | Arquivo |
|---|---|---|---|
| GET | `/admin/banco-de-talentos` | `candidaturas.banco_talentos` | `candidaturas.py` |
| POST | `/admin/banco-de-talentos/vincular` | `candidaturas.banco_talentos_vincular` | `candidaturas.py` |
| GET | `/admin/candidato/<uuid:id>` | `candidaturas.candidato_detalhes` | `candidatos.py` |
| POST | `/admin/candidato/<uuid:id>/anonimizar` | `candidaturas.candidato_anonimizar` | `candidatos.py` |
| GET | `/admin/candidato/<uuid:id>/curriculo` | `candidaturas.download_cv` | `candidatos.py` |
| POST | `/admin/candidato/<uuid:id>/observacoes` | `candidaturas.candidato_observacoes` | `candidatos.py` |
| POST | `/admin/candidato/<uuid:id>/selecionar` | `candidaturas.candidato_selecionar` | `candidatos.py` |
| POST | `/admin/candidato/<uuid:id>/status` | `candidaturas.candidato_status` | `candidatos.py` |
| POST | `/admin/candidato/<uuid:id>/teste` | `candidaturas.candidato_teste_enviar` | `candidatos.py` |
| GET | `/admin/candidaturas` | `candidaturas.candidaturas_listar` | `candidaturas.py` |
| GET | `/admin/candidaturas-travadas` | `candidaturas.candidaturas_travadas` | `candidaturas.py` |
| GET | `/admin/candidaturas/exportar.csv` | `candidaturas.candidaturas_exportar` | `candidaturas.py` |
| POST | `/admin/candidaturas/recusar` | `candidaturas.candidaturas_recusar` | `candidaturas.py` |
| POST | `/admin/candidaturas/recusar/confirmar` | `candidaturas.candidaturas_recusar_confirmar` | `candidaturas.py` |
| POST | `/admin/candidaturas/recusar/modelos/<uuid:modelo_id>/excluir` | `candidaturas.candidaturas_recusar_modelo_excluir` | `candidaturas.py` |
| POST | `/admin/reprocessar-candidatura/<candidatura_id>` | `candidaturas.reprocessar_candidatura` | `candidaturas.py` |

## Templates

Ficam em `templates/` do módulo, com o mesmo caminho de antes (ex.: `render_template('admin/vagas.html')`):

- `admin/banco_talentos.html`
- `admin/candidato_detalhes.html`
- `admin/candidaturas.html`
- `admin/candidaturas_travadas.html`
- `admin/recusar_lote.html`

## Testes

- `tests/test_anonimizar.py`
- `tests/test_recusa.py`

Rodar só este módulo: `uv run pytest apps/candidaturas`

## Migrações (`supabase/migrations/`)

- `011_add_observacoes_rh_candidaturas.sql`
- `020_status_candidatura.sql`
- `031_modelos_email_recusa.sql`
