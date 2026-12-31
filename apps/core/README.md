# Núcleo (infraestrutura compartilhada)

Código sem domínio próprio, usado por todos os outros módulos: configuração, conexão com o Supabase, autenticação/autorização, menu, catálogo de permissões, validações, sessão cifrada, rate limit (`limiter`) e envio de e-mail. **Não tem rotas nem templates.**

## Dependências

Usa: [`usuarios`](../usuarios/README.md)

## Testes

- `tests/test_blueprints.py`
- `tests/test_csp_estilos.py`
- `tests/test_sessao_cifrada.py`
- `tests/test_tailwind_atualizado.py`

Rodar só este módulo: `uv run pytest apps/core`

## Migrações (`supabase/migrations/`)

- `002_multi_tenant.sql`
- `019_integridade_por_empresa.sql`
- `030_rls_backend_only.sql`

## Convenções

- `decorators.proteger_blueprint(bp, *papeis)` registra um `before_request` que exige login e o papel (ou permissão de grupo) em **todas** as rotas do blueprint. Use-o quando o blueprint inteiro tem a mesma regra; rotas com regra mais estreita ainda podem usar `@role_required`.
- `core` quase não depende de outros módulos. A única importação é `decorators.py` → `usuarios.models.usuario.revalidar_usuario` (reler o usuário a cada 5 min); as demais referências são **nomes de endpoint em texto** (`navegacao.py`, `permissoes.py`, redirecionamento para `painel.dashboard`); `test_blueprints.py` e `test_grupos.py` garantem que esses endpoints existem.
