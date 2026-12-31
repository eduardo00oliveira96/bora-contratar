# Site público

Páginas sem login: landing, termos e privacidade, página de carreira da empresa, lista e detalhe de vagas (com busca por proximidade) e candidatura.

## Dependências

Usa: [`candidaturas`](../candidaturas/README.md), [`core`](../core/README.md), [`empresas`](../empresas/README.md), [`vagas`](../vagas/README.md)

## Rotas

| Método | URL | Endpoint | Arquivo |
|---|---|---|---|
| GET | `/` | `public.index` | `public.py` |
| POST | `/candidatura/<uuid:id>/reprocessar-ia` | `public.candidato_reprocessar_ia` | `public.py` |
| GET | `/empresa/<slug>` | `public.pagina_carreira` | `public.py` |
| POST | `/lista-de-espera` | `public.lista_espera` | `public.py` |
| GET | `/privacidade` | `public.privacidade` | `public.py` |
| GET | `/termos` | `public.termos` | `public.py` |
| GET | `/vaga/<uuid:id>` | `public.vaga_detalhes` | `public.py` |
| POST | `/vaga/<uuid:id>/apply` | `public.vaga_apply` | `public.py` |
| GET | `/vagas` | `public.listar_vagas` | `public.py` |

## Templates

Ficam em `templates/` do módulo, com o mesmo caminho de antes (ex.: `render_template('admin/vagas.html')`):

- `public/_landing_demo.html`
- `public/_landing_hero_card.html`
- `public/_legal.html`
- `public/_portal_base.html`
- `public/_vagas_lista.html`
- `public/carreira.html`
- `public/index.html`
- `public/landing.html`
- `public/privacidade.html`
- `public/termos.html`
- `public/vaga.html`
- `public/vagas.html`
