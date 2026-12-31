# Admissão digital

Contratação do candidato selecionado: modelos de formulário de admissão, link com token e verificação, coleta pública de dados e documentos, revisão pelo RH e conclusão (que cria o colaborador).

## Dependências

Usa: [`colaboradores`](../colaboradores/README.md), [`core`](../core/README.md), [`empresas`](../empresas/README.md), [`usuarios`](../usuarios/README.md)

## Models (regras de negócio e acesso a dados)

| Arquivo | Principais funções/classes |
|---|---|
| `models/admissao.py` | `iniciar_admissao`, `reenviar_admissao`, `get_admissao`, `listar_admissoes`, `obter_por_token`, `link_valido`, `registrar_acesso`, `get_admissao_publica`, `get_documentos`, `dados_do_candidato`, `bloqueada`, `verificar_cpf` … |
| `models/admissao_modelo.py` | `normalizar_campos`, `campos_padrao`, `listar_modelos`, `get_modelo`, `exigir_modelo`, `criar_modelo`, `atualizar_modelo`, `uso_do_modelo`, `arquivar_modelo`, `modelo_id_da_vaga` |

## Services (integrações e utilitários)

| Arquivo | Principais funções/classes |
|---|---|
| `services/upload_documento.py` | `detectar_documento`, `enviar_documento`, `url_assinada`, `apagar_documentos` |

## Rotas

| Método | URL | Endpoint | Arquivo |
|---|---|---|---|
| GET | `/admin/admissao/` | `admissao.listar` | `admissao.py` |
| GET | `/admin/admissao/<uuid:id>` | `admissao.detalhe` | `admissao.py` |
| POST | `/admin/admissao/<uuid:id>/ajustes` | `admissao.ajustes` | `admissao.py` |
| POST | `/admin/admissao/<uuid:id>/cancelar` | `admissao.cancelar_admissao` | `admissao.py` |
| POST | `/admin/admissao/<uuid:id>/concluir` | `admissao.concluir_admissao` | `admissao.py` |
| GET | `/admin/admissao/<uuid:id>/documento/<uuid:doc_id>` | `admissao.documento` | `admissao.py` |
| POST | `/admin/admissao/<uuid:id>/documento/<uuid:doc_id>/revisar` | `admissao.documento_revisar` | `admissao.py` |
| POST | `/admin/admissao/<uuid:id>/excluir` | `admissao.excluir` | `admissao.py` |
| GET | `/admin/admissao/<uuid:id>/exportar` | `admissao.exportar` | `admissao.py` |
| POST | `/admin/admissao/<uuid:id>/reenviar` | `admissao.reenviar` | `admissao.py` |
| POST | `/admin/admissao/iniciar/<uuid:candidatura_id>` | `admissao.iniciar` | `admissao.py` |
| GET | `/admin/admissao/modelos` | `admissao.modelos_listar` | `admissao.py` |
| POST | `/admin/admissao/modelos/<uuid:id>/arquivar` | `admissao.modelos_arquivar` | `admissao.py` |
| GET,POST | `/admin/admissao/modelos/<uuid:id>/editar` | `admissao.modelos_editar` | `admissao.py` |
| GET,POST | `/admin/admissao/modelos/novo` | `admissao.modelos_novo` | `admissao.py` |
| POST | `/admin/admissao/modelos/padrao` | `admissao.modelos_padrao` | `admissao.py` |
| GET | `/admissao/<string:token>` | `admissao_publica.abrir` | `admissao_publica.py` |
| GET,POST | `/admissao/formulario` | `admissao_publica.formulario` | `admissao_publica.py` |
| GET,POST | `/admissao/verificar` | `admissao_publica.verificar` | `admissao_publica.py` |

## Templates

Ficam em `templates/` do módulo, com o mesmo caminho de antes (ex.: `render_template('admin/vagas.html')`):

- `admin/_admissao_modelo_select.html`
- `admin/admissao_detalhe.html`
- `admin/admissao_link.html`
- `admin/admissao_modelo_form.html`
- `admin/admissao_modelos.html`
- `admin/admissoes.html`
- `admissao/_aviso.html`
- `admissao/_base.html`
- `admissao/enviado.html`
- `admissao/erro.html`
- `admissao/formulario.html`
- `admissao/verificar.html`

## Migrações (`supabase/migrations/`)

- `016_admissao_digital.sql`
- `017_admissao_observacao.sql`
