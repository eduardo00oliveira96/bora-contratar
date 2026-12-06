-- Colaboradores: quem foi contratado e concluiu a admissão (ou foi cadastrado à mão pelo RH).
-- O vínculo com recrutamento, vaga, gestor e login é sempre por ID; nome e e-mail são copiados uma vez
-- porque a admissão/candidatura pode ser apagada depois (LGPD) e o colaborador continua existindo.
CREATE TABLE IF NOT EXISTS colaboradores (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    candidatura_id uuid REFERENCES candidaturas(id) ON DELETE SET NULL,
    vaga_id uuid REFERENCES vagas(id) ON DELETE SET NULL,
    gestor_id uuid REFERENCES usuarios(id) ON DELETE SET NULL,
    usuario_id uuid REFERENCES usuarios(id) ON DELETE SET NULL,   -- login do colaborador (próxima fase)
    nome text NOT NULL,
    email text,
    cargo text,
    data_inicio date,
    status text NOT NULL DEFAULT 'ativo' CHECK (status IN ('ativo', 'desligado')),
    desligado_em date,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_colaboradores_candidatura ON colaboradores(candidatura_id) WHERE candidatura_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_colaboradores_usuario ON colaboradores(usuario_id) WHERE usuario_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_colaboradores_tenant ON colaboradores(tenant_id, status);
CREATE INDEX IF NOT EXISTS idx_colaboradores_gestor ON colaboradores(gestor_id);
CREATE INDEX IF NOT EXISTS idx_colaboradores_vaga ON colaboradores(vaga_id);

ALTER TABLE colaboradores ENABLE ROW LEVEL SECURITY;

-- Integridade por empresa (mesmo padrão da migração 019): o banco recusa apontar para outra empresa.
-- As chaves simples acima mantêm o ON DELETE SET NULL; estas são adicionais e compostas.
-- MATCH SIMPLE: coluna nula não é checada, então um colaborador sem gestor/vaga/login continua válido.
ALTER TABLE colaboradores ADD CONSTRAINT uq_colaboradores_id_tenant UNIQUE (id, tenant_id);
ALTER TABLE colaboradores ADD CONSTRAINT fk_colaboradores_candidatura_id_tenant
    FOREIGN KEY (candidatura_id, tenant_id) REFERENCES candidaturas (id, tenant_id);
ALTER TABLE colaboradores ADD CONSTRAINT fk_colaboradores_vaga_id_tenant
    FOREIGN KEY (vaga_id, tenant_id) REFERENCES vagas (id, tenant_id);
ALTER TABLE colaboradores ADD CONSTRAINT fk_colaboradores_gestor_id_tenant
    FOREIGN KEY (gestor_id, tenant_id) REFERENCES usuarios (id, tenant_id);
ALTER TABLE colaboradores ADD CONSTRAINT fk_colaboradores_usuario_id_tenant
    FOREIGN KEY (usuario_id, tenant_id) REFERENCES usuarios (id, tenant_id);
