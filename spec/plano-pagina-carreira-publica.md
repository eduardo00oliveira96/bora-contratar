# Plano: Página de Carreira Pública da Empresa

Cada empresa inquilina (tenant) terá uma página de carreira pública e personalizada em `/empresa/<slug>`, exibindo sua marca, informações institucionais e vagas abertas.

---

## Fase 1 — Banco de Dados

### 1.1 Criar tabela `empresas`

Nova tabela no Supabase para armazenar o perfil público de cada empresa, desacoplada da `tenants` (que é mais técnica/operacional).

```sql
CREATE TABLE empresas (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    nome VARCHAR(255) NOT NULL,
    slug VARCHAR(255) NOT NULL UNIQUE,
    logo_url TEXT,
    banner_url TEXT,
    descricao_curta TEXT,
    descricao_completa TEXT,
    website VARCHAR(255),
    linkedin VARCHAR(255),
    setor VARCHAR(100), -- Ex: Tecnologia, Varejo, Saúde
    porte VARCHAR(50),  -- Ex: Micro, Pequena, Média, Grande
    cidade VARCHAR(100),
    estado VARCHAR(50),
    cor_primaria VARCHAR(7) DEFAULT '#2563eb',
    cor_secundaria VARCHAR(7) DEFAULT '#1e40af',
    ativo BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Trigger para updated_at
-- Trigger para criar registro em 'empresas' automaticamente quando um novo 'tenant' for inserido
```

### 1.2 População inicial

Script one-time que insere registro em `empresas` para cada `tenant` existente, usando `nome` e `slug` da tabela `tenants`.

### 1.3 Migração

Arquivo SQL versionado em `supabase/migrations/012_criar_empresas.sql`.

---

## Fase 2 — Model (`models/empresa.py`)

### 2.1 Funções necessárias

| Função | Descrição |
|---|---|
| `get_empresa_by_tenant_id(tenant_id)` | Busca perfil da empresa pelo tenant_id |
| `get_empresa_by_slug(slug)` | Busca perfil da empresa pelo slug público |
| `criar_empresa(data)` | Cria registro inicial da empresa |
| `atualizar_empresa(tenant_id, data)` | Atualiza dados do perfil (logo, descrição, etc.) |
| `get_vagas_da_empresa(tenant_id)` | Retorna lista de vagas publicadas da empresa |
| `get_setores_disponiveis()` | Retorna lista estática de setores para o formulário |
| `get_portes_disponiveis()` | Retorna lista estática de portes para o formulário |

---

## Fase 3 — Rota Pública (`routes/public.py`)

### 3.1 Nova rota

```python
@public_bp.route('/empresa/<slug>')
def pagina_carreira(slug):
    empresa = get_empresa_by_slug(slug)
    if not empresa or not empresa.get("ativo"):
        abort(404)
    vagas = get_vagas_da_empresa(empresa["tenant_id"])
    return render_template('public/carreira.html', empresa=empresa, vagas=vagas)
```

### 3.2 Metadados SEO

A rota deve passar informações para o `base.html` preencher tags `og:title`, `og:image` e `og:description` para que o compartilhamento em redes sociais exiba o branding da empresa.

---

## Fase 4 — Rota Admin (`routes/admin.py`)

### 4.1 Configuração do perfil

```python
@admin_bp.route('/empresa/config', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'superadmin')
def configurar_empresa():
    tenant_id = get_tenant_id() # Ajustar para ser dinâmico ou do usuário logado
    if request.method == 'POST':
        # ... lógica de salvamento e upload ...
        pass
    empresa = get_empresa_by_tenant_id(tenant_id)
    setores = get_setores_disponiveis()
    portes = get_portes_disponiveis()
    return render_template('admin/config_empresa.html', empresa=empresa, setores=setores, portes=portes)
```

### 4.2 Upload de imagens

Criar `services/upload_imagem.py` para gerenciar o bucket `empresas`.

---

## Fase 5 — Templates

### 5.1 `templates/public/carreira.html`
- **Branding Dinâmico**: Injetar `cor_primaria` via CSS variável no `<style>`.
- **Social Sharing**: Incluir bloco de meta tags dinâmicas.

### 5.2 `templates/admin/config_empresa.html`
- Formulário com preview de cores e imagens.
- Link direto para a página pública.

### 5.3 Ajustes em templates existentes
- **`vaga.html`**: Adicionar botão/link "Ver todas as vagas da [Empresa]" que volta para a página de carreira.
- **`vagas.html`**: Nome da empresa em cada card deve ser um link para sua página de carreira.

---

## Fase 6 — Navegação & Integração

### 6.1 Contexto de Navegação
Garantir que ao navegar de uma página de carreira para uma vaga, o sistema identifique o contexto da empresa para manter a identidade visual (se possível).

### 6.2 RBAC
- Configuração: `admin`/`superadmin` do tenant.
- Visualização: Pública.

---

## Checklist de Implementação Atualizado

- [ ] **Fase 1**: Migration `012_criar_empresas.sql` com Trigger de auto-criação.
- [ ] **Fase 2**: `models/empresa.py` com Enums de Setor/Porte.
- [ ] **Fase 3**: Rota pública dinâmica (resolução de tenant por slug).
- [ ] **Fase 4**: Service `upload_imagem.py` para bucket `empresas`.
- [ ] **Fase 5**: Template `carreira.html` com Meta Tags (SEO) e CSS Variables.
- [ ] **Fase 5**: Botão "Voltar para Empresa" em `vaga.html`.
- [ ] **Fase 6**: Links de integração em `vagas.html` e Dashboards.
- [ ] **Fase 7**: Testes de compartilhamento social (preview de link).
- [ ] **Fase 8**: Configuração de Bucket e RLS no Supabase.
