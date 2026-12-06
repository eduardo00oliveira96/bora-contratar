-- Acesso do colaborador ao sistema: novo papel e o convite (link de uso único que o RH gera).
-- O link nunca é guardado, só o hash; o colaborador define a própria senha ao aceitar.
ALTER TABLE usuarios DROP CONSTRAINT IF EXISTS usuarios_papel_check;
ALTER TABLE usuarios ADD CONSTRAINT usuarios_papel_check
    CHECK (papel IN ('superadmin', 'admin', 'rh', 'gestor', 'aprovador', 'colaborador'));

ALTER TABLE colaboradores ADD COLUMN IF NOT EXISTS convite_hash text;
ALTER TABLE colaboradores ADD COLUMN IF NOT EXISTS convite_expira_em timestamptz;
CREATE UNIQUE INDEX IF NOT EXISTS uq_colaboradores_convite ON colaboradores(convite_hash) WHERE convite_hash IS NOT NULL;
