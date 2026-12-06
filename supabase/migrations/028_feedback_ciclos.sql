-- Feedback em ciclos: o RH abre um ciclo; cada colaborador faz a autoavaliação e o gestor avalia o colaborador.
-- Se o SQL Editor não aplicar tudo, rode o BLOCO 1 e depois o BLOCO 2.

-- ===== BLOCO 1 =====
CREATE TABLE IF NOT EXISTS feedback_ciclos (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    titulo text NOT NULL,
    prazo date NOT NULL,
    status text NOT NULL DEFAULT 'aberto' CHECK (status IN ('aberto', 'encerrado')),
    criado_por uuid REFERENCES usuarios(id) ON DELETE SET NULL,
    encerrado_em timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_feedback_ciclos_id_tenant UNIQUE (id, tenant_id)
);

-- uma linha por avaliação a fazer: 'auto' (o colaborador sobre si) e 'gestor' (o gestor sobre o colaborador)
CREATE TABLE IF NOT EXISTS feedback_avaliacoes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    ciclo_id uuid NOT NULL,
    colaborador_id uuid NOT NULL,
    tipo text NOT NULL CHECK (tipo IN ('auto', 'gestor')),
    avaliador_id uuid REFERENCES usuarios(id) ON DELETE SET NULL,
    status text NOT NULL DEFAULT 'pendente' CHECK (status IN ('pendente', 'enviada')),
    nota int CHECK (nota BETWEEN 1 AND 5),
    pontos_fortes text NOT NULL DEFAULT '',
    a_desenvolver text NOT NULL DEFAULT '',
    comentario text NOT NULL DEFAULT '',
    enviada_em timestamptz,
    CONSTRAINT uq_feedback_avaliacao UNIQUE (ciclo_id, colaborador_id, tipo)
);
CREATE INDEX IF NOT EXISTS idx_feedback_avaliacoes_avaliador ON feedback_avaliacoes(avaliador_id, status);
CREATE INDEX IF NOT EXISTS idx_feedback_avaliacoes_colaborador ON feedback_avaliacoes(tenant_id, colaborador_id);

ALTER TABLE feedback_ciclos ENABLE ROW LEVEL SECURITY;
ALTER TABLE feedback_avaliacoes ENABLE ROW LEVEL SECURITY;

-- ===== BLOCO 2: integridade por empresa =====
ALTER TABLE feedback_ciclos ADD CONSTRAINT fk_feedback_ciclos_criado_por_tenant
    FOREIGN KEY (criado_por, tenant_id) REFERENCES usuarios (id, tenant_id);
ALTER TABLE feedback_avaliacoes ADD CONSTRAINT fk_feedback_avaliacoes_ciclo_tenant
    FOREIGN KEY (ciclo_id, tenant_id) REFERENCES feedback_ciclos (id, tenant_id) ON DELETE CASCADE;
ALTER TABLE feedback_avaliacoes ADD CONSTRAINT fk_feedback_avaliacoes_colaborador_tenant
    FOREIGN KEY (colaborador_id, tenant_id) REFERENCES colaboradores (id, tenant_id) ON DELETE CASCADE;
ALTER TABLE feedback_avaliacoes ADD CONSTRAINT fk_feedback_avaliacoes_avaliador_tenant
    FOREIGN KEY (avaliador_id, tenant_id) REFERENCES usuarios (id, tenant_id);
