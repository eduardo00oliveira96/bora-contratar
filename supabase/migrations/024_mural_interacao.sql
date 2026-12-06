-- Mural: enquetes com votação, confirmação de leitura e presença em eventos.
-- Se o SQL Editor não aplicar tudo, rode o BLOCO 1 e depois o BLOCO 2.

-- ===== BLOCO 1: colunas e tabelas =====
ALTER TABLE mural_posts DROP CONSTRAINT IF EXISTS mural_posts_tipo_check;
ALTER TABLE mural_posts ADD CONSTRAINT mural_posts_tipo_check CHECK (tipo IN ('aviso', 'evento', 'data', 'enquete'));
ALTER TABLE mural_posts ADD COLUMN IF NOT EXISTS exige_leitura boolean NOT NULL DEFAULT false;
ALTER TABLE mural_posts ADD COLUMN IF NOT EXISTS encerra_em date;

CREATE TABLE IF NOT EXISTS mural_opcoes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    post_id uuid NOT NULL,
    texto text NOT NULL,
    ordem int NOT NULL DEFAULT 0,
    CONSTRAINT uq_mural_opcoes_id_post UNIQUE (id, post_id)
);
CREATE INDEX IF NOT EXISTS idx_mural_opcoes_post ON mural_opcoes(post_id, ordem);

-- um voto por pessoa e enquete (votar de novo troca o voto)
CREATE TABLE IF NOT EXISTS mural_votos (
    post_id uuid NOT NULL,
    usuario_id uuid NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    opcao_id uuid NOT NULL,
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (post_id, usuario_id)
);

CREATE TABLE IF NOT EXISTS mural_leituras (
    post_id uuid NOT NULL,
    usuario_id uuid NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    lido_em timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (post_id, usuario_id)
);

CREATE TABLE IF NOT EXISTS mural_presencas (
    post_id uuid NOT NULL,
    usuario_id uuid NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    resposta text NOT NULL CHECK (resposta IN ('vou', 'talvez', 'nao')),
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (post_id, usuario_id)
);

ALTER TABLE mural_opcoes ENABLE ROW LEVEL SECURITY;
ALTER TABLE mural_votos ENABLE ROW LEVEL SECURITY;
ALTER TABLE mural_leituras ENABLE ROW LEVEL SECURITY;
ALTER TABLE mural_presencas ENABLE ROW LEVEL SECURITY;

-- ===== BLOCO 2: integridade por empresa =====
ALTER TABLE mural_opcoes ADD CONSTRAINT fk_mural_opcoes_post_tenant
    FOREIGN KEY (post_id, tenant_id) REFERENCES mural_posts (id, tenant_id) ON DELETE CASCADE;
ALTER TABLE mural_votos ADD CONSTRAINT fk_mural_votos_post_tenant
    FOREIGN KEY (post_id, tenant_id) REFERENCES mural_posts (id, tenant_id) ON DELETE CASCADE;
-- a opção tem de ser desta enquete
ALTER TABLE mural_votos ADD CONSTRAINT fk_mural_votos_opcao_post
    FOREIGN KEY (opcao_id, post_id) REFERENCES mural_opcoes (id, post_id) ON DELETE CASCADE;
ALTER TABLE mural_votos ADD CONSTRAINT fk_mural_votos_usuario_tenant
    FOREIGN KEY (usuario_id, tenant_id) REFERENCES usuarios (id, tenant_id);
ALTER TABLE mural_leituras ADD CONSTRAINT fk_mural_leituras_post_tenant
    FOREIGN KEY (post_id, tenant_id) REFERENCES mural_posts (id, tenant_id) ON DELETE CASCADE;
ALTER TABLE mural_leituras ADD CONSTRAINT fk_mural_leituras_usuario_tenant
    FOREIGN KEY (usuario_id, tenant_id) REFERENCES usuarios (id, tenant_id);
ALTER TABLE mural_presencas ADD CONSTRAINT fk_mural_presencas_post_tenant
    FOREIGN KEY (post_id, tenant_id) REFERENCES mural_posts (id, tenant_id) ON DELETE CASCADE;
ALTER TABLE mural_presencas ADD CONSTRAINT fk_mural_presencas_usuario_tenant
    FOREIGN KEY (usuario_id, tenant_id) REFERENCES usuarios (id, tenant_id);
