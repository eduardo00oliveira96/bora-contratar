-- Reuniões 1:1 entre gestor e colaborador: pauta compartilhada, notas compartilhadas, notas só do gestor e ações combinadas.
-- Se o SQL Editor não aplicar tudo, rode o BLOCO 1 e depois o BLOCO 2.

-- ===== BLOCO 1 =====
CREATE TABLE IF NOT EXISTS reunioes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    colaborador_id uuid NOT NULL,
    gestor_id uuid REFERENCES usuarios(id) ON DELETE SET NULL,
    data date NOT NULL,
    hora time,
    status text NOT NULL DEFAULT 'agendada' CHECK (status IN ('agendada', 'realizada', 'cancelada')),
    pauta text NOT NULL DEFAULT '',
    notas text NOT NULL DEFAULT '',            -- compartilhadas com o colaborador
    notas_privadas text NOT NULL DEFAULT '',   -- só o gestor da reunião lê
    concluida_em timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_reunioes_id_tenant UNIQUE (id, tenant_id)
);
CREATE INDEX IF NOT EXISTS idx_reunioes_colaborador ON reunioes(tenant_id, colaborador_id, data DESC);
CREATE INDEX IF NOT EXISTS idx_reunioes_gestor ON reunioes(gestor_id, data DESC);

CREATE TABLE IF NOT EXISTS reuniao_acoes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    reuniao_id uuid NOT NULL,
    texto text NOT NULL,
    responsavel text NOT NULL CHECK (responsavel IN ('gestor', 'colaborador')),
    concluida boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_reuniao_acoes_reuniao ON reuniao_acoes(reuniao_id, created_at);

ALTER TABLE reunioes ENABLE ROW LEVEL SECURITY;
ALTER TABLE reuniao_acoes ENABLE ROW LEVEL SECURITY;

-- ===== BLOCO 2: integridade por empresa =====
ALTER TABLE reunioes ADD CONSTRAINT fk_reunioes_colaborador_tenant
    FOREIGN KEY (colaborador_id, tenant_id) REFERENCES colaboradores (id, tenant_id) ON DELETE CASCADE;
ALTER TABLE reunioes ADD CONSTRAINT fk_reunioes_gestor_tenant
    FOREIGN KEY (gestor_id, tenant_id) REFERENCES usuarios (id, tenant_id);
ALTER TABLE reuniao_acoes ADD CONSTRAINT fk_reuniao_acoes_reuniao_tenant
    FOREIGN KEY (reuniao_id, tenant_id) REFERENCES reunioes (id, tenant_id) ON DELETE CASCADE;
