-- Mural da empresa: só o RH publica (avisos, eventos, datas); quem tem acesso comenta e curte.
-- Se o SQL Editor não aplicar tudo, rode o BLOCO 1 e depois o BLOCO 2.

-- ===== BLOCO 1: tabelas =====
CREATE TABLE IF NOT EXISTS mural_posts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    autor_id uuid REFERENCES usuarios(id) ON DELETE SET NULL,
    tipo text NOT NULL DEFAULT 'aviso' CHECK (tipo IN ('aviso', 'evento', 'data')),
    titulo text NOT NULL,
    corpo text NOT NULL DEFAULT '',
    data_evento date,
    local text,
    fixado boolean NOT NULL DEFAULT false,
    status text NOT NULL DEFAULT 'publicado' CHECK (status IN ('publicado', 'arquivado')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_mural_posts_id_tenant UNIQUE (id, tenant_id)
);
CREATE INDEX IF NOT EXISTS idx_mural_posts_feed ON mural_posts(tenant_id, status, fixado DESC, created_at DESC);

CREATE TABLE IF NOT EXISTS mural_comentarios (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    post_id uuid NOT NULL,
    parent_id uuid,
    usuario_id uuid NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    corpo text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_mural_comentarios_id_tenant UNIQUE (id, tenant_id)
);
CREATE INDEX IF NOT EXISTS idx_mural_comentarios_post ON mural_comentarios(post_id, created_at);

CREATE TABLE IF NOT EXISTS mural_curtidas (
    post_id uuid NOT NULL,
    usuario_id uuid NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (post_id, usuario_id)
);

ALTER TABLE mural_posts ENABLE ROW LEVEL SECURITY;
ALTER TABLE mural_comentarios ENABLE ROW LEVEL SECURITY;
ALTER TABLE mural_curtidas ENABLE ROW LEVEL SECURITY;

-- ===== BLOCO 2: integridade por empresa (padrão da 019) =====
ALTER TABLE mural_posts ADD CONSTRAINT fk_mural_posts_autor_tenant
    FOREIGN KEY (autor_id, tenant_id) REFERENCES usuarios (id, tenant_id);
ALTER TABLE mural_comentarios ADD CONSTRAINT fk_mural_comentarios_post_tenant
    FOREIGN KEY (post_id, tenant_id) REFERENCES mural_posts (id, tenant_id) ON DELETE CASCADE;
ALTER TABLE mural_comentarios ADD CONSTRAINT fk_mural_comentarios_parent_tenant
    FOREIGN KEY (parent_id, tenant_id) REFERENCES mural_comentarios (id, tenant_id) ON DELETE CASCADE;
ALTER TABLE mural_comentarios ADD CONSTRAINT fk_mural_comentarios_usuario_tenant
    FOREIGN KEY (usuario_id, tenant_id) REFERENCES usuarios (id, tenant_id);
ALTER TABLE mural_curtidas ADD CONSTRAINT fk_mural_curtidas_post_tenant
    FOREIGN KEY (post_id, tenant_id) REFERENCES mural_posts (id, tenant_id) ON DELETE CASCADE;
ALTER TABLE mural_curtidas ADD CONSTRAINT fk_mural_curtidas_usuario_tenant
    FOREIGN KEY (usuario_id, tenant_id) REFERENCES usuarios (id, tenant_id);
