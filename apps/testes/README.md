# Teste comportamental

Teste de perfil comportamental (tipo DISC) enviado ao candidato por link com token e validade; resultado aparece na ficha do candidato.

## Dependências

Usa: [`candidaturas`](../candidaturas/README.md), [`core`](../core/README.md), [`empresas`](../empresas/README.md)

## Models (regras de negócio e acesso a dados)

| Arquivo | Principais funções/classes |
|---|---|
| `models/teste_comportamental.py` | `pontuar`, `dominantes`, `do_candidato`, `criar_ou_renovar`, `por_token`, `responder` |

## Services (integrações e utilitários)

| Arquivo | Principais funções/classes |
|---|---|
| `services/teste_comportamental.py` | `enviar_teste`, `disparar_automatico` |

## Rotas

| Método | URL | Endpoint | Arquivo |
|---|---|---|---|
| GET,POST | `/teste/<string:token>` | `teste.abrir` | `teste_publico.py` |

## Templates

Ficam em `templates/` do módulo, com o mesmo caminho de antes (ex.: `render_template('admin/vagas.html')`):

- `teste/obrigado.html`
- `teste/responder.html`

## Testes

- `tests/test_teste_comportamental.py`

Rodar só este módulo: `uv run pytest apps/testes`

## Migrações (`supabase/migrations/`)

- `037_teste_comportamental.sql`
