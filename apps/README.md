# Módulos (`apps/`)

Cada pasta é um módulo de domínio, no estilo dos apps do Django. Todo módulo tem o seu `README.md`.

## Layout de um módulo

```
apps/<modulo>/
├── README.md      # o que faz, dependências, rotas, templates, testes e migrações
├── models/        # regras de negócio e acesso ao banco (um arquivo por assunto)
├── routes/        # blueprints/rotas Flask
├── services/      # integrações e utilitários (upload, CEP, e-mail...)
├── templates/     # templates Jinja2 do módulo (mesmo caminho usado em render_template)
└── tests/         # testes do módulo (pytest)
```

Pastas só existem quando o módulo precisa delas.

## Módulos

| Módulo | Para que serve |
|---|---|
| [`core`](core/README.md) | Núcleo (infraestrutura compartilhada) |
| [`usuarios`](usuarios/README.md) | Usuários, acesso e grupos |
| [`empresas`](empresas/README.md) | Empresa (tenant) |
| [`painel`](painel/README.md) | Painel do RH |
| [`vagas`](vagas/README.md) | Vagas, fichas técnicas e benefícios |
| [`candidaturas`](candidaturas/README.md) | Candidatos e candidaturas |
| [`entrevistas`](entrevistas/README.md) | Entrevistas |
| [`solicitacoes`](solicitacoes/README.md) | Solicitações de contratação |
| [`admissao`](admissao/README.md) | Admissão digital |
| [`colaboradores`](colaboradores/README.md) | Colaboradores |
| [`espaco`](espaco/README.md) | Espaço do colaborador e mural |
| [`reunioes`](reunioes/README.md) | Reuniões 1:1 |
| [`pdi`](pdi/README.md) | PDI |
| [`feedback`](feedback/README.md) | Feedback e ciclos de avaliação |
| [`pesquisas`](pesquisas/README.md) | Pesquisas internas |
| [`testes`](testes/README.md) | Teste comportamental |
| [`notificacoes`](notificacoes/README.md) | Notificações |
| [`publico`](publico/README.md) | Site público |

## Regras

- **Dependência**: módulos de domínio podem importar de outros módulos e de `core`; `core` só depende de `usuarios` (ver `core/README.md`).
- **Templates**: `templates/` na raiz guarda só `base.html`, `admin_base.html`, `errors/` e partes compartilhadas do painel (`admin/_sidebar.html`, `_flatpickr.html`, `_rich_assets.html`). Os demais ficam no módulo dono; `app.py` registra todas as pastas `apps/*/templates` no Jinja.
- **Blueprints**: cada módulo expõe `BLUEPRINTS` em `routes/__init__.py` e o `app.py` registra a lista `MODULOS`. O `url_prefix` fica no construtor do blueprint (nunca em `register_blueprint`). O painel do RH (`/admin/...`) é repartido em um blueprint por módulo (`painel`, `vagas`, `candidaturas`, `empresas`, `entrevistas_admin`, `solicitacoes_admin`), todos com prefixo `/admin`.
- **Autorização**: blueprint com regra única de papel usa `proteger_blueprint` (em `core/decorators.py`); só rotas com regra diferente levam `@role_required`.
- **Testes**: específicos ficam em `apps/<modulo>/tests/`; os que cruzam vários módulos ficam em `tests/` na raiz. `uv run pytest` roda tudo.
- **Novo módulo**: crie `apps/<nome>/` com `__init__.py`, `README.md` e as pastas necessárias; crie `routes/__init__.py` com `BLUEPRINTS = [...]` e inclua o nome do módulo em `MODULOS` no `app.py`. As pastas `apps/*/templates` são carregadas automaticamente.
- **Migrações** ficam em `supabase/migrations/` (sequência única); o README de cada módulo lista as suas.
