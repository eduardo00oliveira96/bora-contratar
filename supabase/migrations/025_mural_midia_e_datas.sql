-- Mural: imagens e anexos nas publicações (bucket privado) e data de nascimento (aniversários).
-- Se o SQL Editor não aplicar tudo, rode o BLOCO 1 e depois o BLOCO 2.

-- ===== BLOCO 1 =====
INSERT INTO storage.buckets (id, name, public)
VALUES ('mural', 'mural', false)
ON CONFLICT (id) DO NOTHING;

ALTER TABLE colaboradores ADD COLUMN IF NOT EXISTS data_nascimento date;

CREATE TABLE IF NOT EXISTS mural_arquivos (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    post_id uuid NOT NULL,
    caminho text NOT NULL,
    nome text NOT NULL,
    mime text NOT NULL,
    tamanho int NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_mural_arquivos_post ON mural_arquivos(post_id, created_at);
ALTER TABLE mural_arquivos ENABLE ROW LEVEL SECURITY;

-- ===== BLOCO 2 =====
ALTER TABLE mural_arquivos ADD CONSTRAINT fk_mural_arquivos_post_tenant
    FOREIGN KEY (post_id, tenant_id) REFERENCES mural_posts (id, tenant_id) ON DELETE CASCADE;
