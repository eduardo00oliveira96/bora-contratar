# Usuários, acesso e grupos

Login/cadastro, usuários do tenant, convite com definição de senha, recuperação de senha por e-mail e grupos de permissões granulares que somam ao papel (`admin`, `rh`, `gestor`, `aprovador`, `colaborador`).

## Dependências

Usa: [`colaboradores`](../colaboradores/README.md), [`core`](../core/README.md), [`empresas`](../empresas/README.md)

## Models (regras de negócio e acesso a dados)

| Arquivo | Principais funções/classes |
|---|---|
| `models/grupo.py` | `listar_grupos`, `buscar_grupo`, `criar_grupo`, `editar_grupo`, `excluir_grupo`, `permissoes_do_usuario` |
| `models/recuperacao.py` | `gerar_token`, `usuario_do_token`, `encerrar` |
| `models/usuario.py` | `criar_usuario`, `buscar_usuario_por_auth`, `para_sessao`, `revalidar_usuario`, `listar_usuarios_do_tenant`, `buscar_usuario_por_id`, `listar_tenants`, `criar_tenant`, `atualizar_usuario`, `buscar_usuario_do_tenant` |

## Rotas

| Método | URL | Endpoint | Arquivo |
|---|---|---|---|
| GET,POST | `/auth/login` | `auth.login` | `auth.py` |
| GET | `/auth/logout` | `auth.logout` | `auth.py` |
| GET,POST | `/auth/register` | `auth.register` | `auth.py` |
| GET,POST | `/auth/usuarios` | `auth.gerenciar_usuarios` | `auth.py` |
| POST | `/auth/usuarios/<uuid:id>/<any(desativar,reativar):acao>` | `auth.usuario_ativar` | `auth.py` |
| POST | `/auth/usuarios/<uuid:id>/editar` | `auth.usuario_editar` | `auth.py` |
| GET,POST | `/convite/<string:token>` | `convite.aceitar` | `convite.py` |
| GET | `/grupos/` | `grupo.listar` | `grupos.py` |
| GET,POST | `/grupos/<uuid:id>/editar` | `grupo.editar` | `grupos.py` |
| POST | `/grupos/<uuid:id>/excluir` | `grupo.excluir` | `grupos.py` |
| GET,POST | `/grupos/novo` | `grupo.novo` | `grupos.py` |
| GET,POST | `/recuperar/` | `recuperar.esqueci` | `recuperacao.py` |
| GET,POST | `/recuperar/<string:token>` | `recuperar.redefinir` | `recuperacao.py` |

## Templates

Ficam em `templates/` do módulo, com o mesmo caminho de antes (ex.: `render_template('admin/vagas.html')`):

- `auth/login.html`
- `auth/register.html`
- `auth/usuarios.html`
- `convite/_campos_senha.html`
- `convite/definir_senha.html`
- `convite/erro.html`
- `grupos/form.html`
- `grupos/lista.html`
- `recuperar/esqueci.html`
- `recuperar/redefinir.html`

## Testes

- `tests/test_grupos.py`
- `tests/test_usuarios_crud.py`

Rodar só este módulo: `uv run pytest apps/usuarios`

## Migrações (`supabase/migrations/`)

- `003_usuarios.sql`
- `029_recuperacao_senha.sql`
- `036_grupos_permissoes.sql`
