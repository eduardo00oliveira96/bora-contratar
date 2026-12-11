-- Modelos de e-mail de recusa, por empresa. O app acessa como service_role e filtra por tenant_id;
-- RLS sem policy + REVOKE fecha o acesso direto pela API pública (mesmo padrão da 030).
CREATE TABLE IF NOT EXISTS modelos_email_recusa (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    nome text NOT NULL,
    corpo text NOT NULL,
    created_at timestamptz DEFAULT now(),
    updated_at timestamptz DEFAULT now(),
    UNIQUE (tenant_id, nome)
);
ALTER TABLE modelos_email_recusa ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE modelos_email_recusa FROM anon, authenticated;
