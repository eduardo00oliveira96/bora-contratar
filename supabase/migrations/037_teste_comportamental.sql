-- Teste comportamental (perfil tipo DISC) enviado ao candidato por link. Só informativo para o RH.
-- Configuração da empresa: 'desligado', 'manual' (o RH envia) ou 'automatico' (sai por e-mail quando a IA indica entrevistar).
ALTER TABLE empresas ADD COLUMN IF NOT EXISTS teste_comportamental text NOT NULL DEFAULT 'desligado'
    CHECK (teste_comportamental IN ('desligado', 'manual', 'automatico'));

-- Um teste por candidatura (reenviar renova o link). Só o hash do token fica no banco.
CREATE TABLE IF NOT EXISTS testes_comportamentais (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    candidatura_id uuid NOT NULL UNIQUE REFERENCES candidaturas(id) ON DELETE CASCADE,
    token_hash text NOT NULL UNIQUE,
    status text NOT NULL DEFAULT 'enviado' CHECK (status IN ('enviado', 'respondido')),
    enviado_em timestamptz NOT NULL DEFAULT now(),
    expira_em timestamptz NOT NULL,
    respondido_em timestamptz,
    respostas jsonb,
    resultado jsonb
);

ALTER TABLE testes_comportamentais ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE testes_comportamentais FROM anon, authenticated;
