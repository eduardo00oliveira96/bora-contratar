-- PDI (plano de desenvolvimento individual): um plano ativo por colaborador, com metas que os dois acompanham.
-- Se o SQL Editor não aplicar tudo, rode o BLOCO 1 e depois o BLOCO 2.

-- ===== BLOCO 1 =====
CREATE TABLE IF NOT EXISTS pdis (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    colaborador_id uuid NOT NULL,
    titulo text NOT NULL,
    objetivo text NOT NULL DEFAULT '',
    inicio date NOT NULL,
    fim date NOT NULL,
    status text NOT NULL DEFAULT 'ativo' CHECK (status IN ('ativo', 'concluido', 'cancelado')),
    encerrado_em timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pdis_periodo CHECK (fim >= inicio),
    CONSTRAINT uq_pdis_id_tenant UNIQUE (id, tenant_id)
);
CREATE INDEX IF NOT EXISTS idx_pdis_colaborador ON pdis(tenant_id, colaborador_id, status);
-- um plano ativo por colaborador (o banco barra dois ao mesmo tempo)
CREATE UNIQUE INDEX IF NOT EXISTS uq_pdis_ativo_por_colaborador ON pdis(colaborador_id) WHERE status = 'ativo';

CREATE TABLE IF NOT EXISTS pdi_metas (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    pdi_id uuid NOT NULL,
    titulo text NOT NULL,
    descricao text NOT NULL DEFAULT '',
    prazo date,
    status text NOT NULL DEFAULT 'pendente' CHECK (status IN ('pendente', 'em_andamento', 'concluida')),
    criada_por uuid REFERENCES usuarios(id) ON DELETE SET NULL,
    concluida_em timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_pdi_metas_pdi ON pdi_metas(pdi_id, created_at);

ALTER TABLE pdis ENABLE ROW LEVEL SECURITY;
ALTER TABLE pdi_metas ENABLE ROW LEVEL SECURITY;

-- ===== BLOCO 2: integridade por empresa =====
ALTER TABLE pdis ADD CONSTRAINT fk_pdis_colaborador_tenant
    FOREIGN KEY (colaborador_id, tenant_id) REFERENCES colaboradores (id, tenant_id) ON DELETE CASCADE;
ALTER TABLE pdi_metas ADD CONSTRAINT fk_pdi_metas_pdi_tenant
    FOREIGN KEY (pdi_id, tenant_id) REFERENCES pdis (id, tenant_id) ON DELETE CASCADE;
ALTER TABLE pdi_metas ADD CONSTRAINT fk_pdi_metas_criada_por_tenant
    FOREIGN KEY (criada_por, tenant_id) REFERENCES usuarios (id, tenant_id);
