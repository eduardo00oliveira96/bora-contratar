-- ==============================
-- ADMISSÃO DIGITAL
-- Modelo de formulário (por empresa) -> ficha técnica -> vaga -> admissão (cópia do modelo).
-- Sem policies: só a service_role (backend) acessa; o app filtra por tenant_id.
-- ==============================

CREATE TABLE IF NOT EXISTS admissao_modelos (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    nome text NOT NULL,
    campos jsonb NOT NULL DEFAULT '[]'::jsonb,
    ativo boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_admissao_modelos_tenant ON admissao_modelos(tenant_id);

-- Nulos no banco (fichas e vagas antigas); o app exige na criação e na edição.
ALTER TABLE fichas_tecnicas ADD COLUMN IF NOT EXISTS admissao_modelo_id uuid REFERENCES admissao_modelos(id);
ALTER TABLE vagas ADD COLUMN IF NOT EXISTS admissao_modelo_id uuid REFERENCES admissao_modelos(id);

CREATE TABLE IF NOT EXISTS admissoes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    candidatura_id uuid NOT NULL REFERENCES candidaturas(id) ON DELETE CASCADE,
    token_hash text NOT NULL,
    expira_em timestamptz NOT NULL,
    status text NOT NULL DEFAULT 'enviada'
        CHECK (status IN ('enviada', 'em_preenchimento', 'enviada_ao_rh', 'revisao_solicitada',
                          'concluida', 'cancelada', 'expirada')),
    campos jsonb NOT NULL DEFAULT '[]'::jsonb,      -- cópia do modelo no momento do envio
    respostas jsonb NOT NULL DEFAULT '{}'::jsonb,   -- {campo_id: valor}
    aviso_versao text,
    ciente_em timestamptz,
    tentativas int NOT NULL DEFAULT 0,
    purgar_em timestamptz,
    concluida_em timestamptz,
    criado_por uuid REFERENCES usuarios(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_admissoes_candidatura ON admissoes(candidatura_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_admissoes_token ON admissoes(token_hash);
CREATE INDEX IF NOT EXISTS idx_admissoes_tenant ON admissoes(tenant_id);
CREATE INDEX IF NOT EXISTS idx_admissoes_purgar ON admissoes(purgar_em) WHERE purgar_em IS NOT NULL;

CREATE TABLE IF NOT EXISTS admissao_documentos (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    admissao_id uuid NOT NULL REFERENCES admissoes(id) ON DELETE CASCADE,
    campo_id text NOT NULL,
    storage_path text NOT NULL,
    mime text NOT NULL,
    tamanho int NOT NULL,
    status text NOT NULL DEFAULT 'pendente' CHECK (status IN ('pendente', 'aprovado', 'rejeitado')),
    motivo text,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_admissao_docs_admissao ON admissao_documentos(admissao_id);

CREATE TABLE IF NOT EXISTS admissao_acessos (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    admissao_id uuid REFERENCES admissoes(id) ON DELETE SET NULL,  -- o log sobrevive à purga
    usuario_id uuid REFERENCES usuarios(id) ON DELETE SET NULL,
    acao text NOT NULL,
    campo_id text,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_admissao_acessos_admissao ON admissao_acessos(admissao_id);

ALTER TABLE admissao_modelos ENABLE ROW LEVEL SECURITY;
ALTER TABLE admissoes ENABLE ROW LEVEL SECURITY;
ALTER TABLE admissao_documentos ENABLE ROW LEVEL SECURITY;
ALTER TABLE admissao_acessos ENABLE ROW LEVEL SECURITY;

-- Bucket PRIVADO e sem policies: só o backend (service_role) lê e grava.
INSERT INTO storage.buckets (id, name, public)
VALUES ('admissoes', 'admissoes', false)
ON CONFLICT (id) DO NOTHING;
