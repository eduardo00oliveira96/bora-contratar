-- Pesquisas internas (clima etc.): o RH monta as perguntas, os colaboradores respondem de forma ANÔNIMA.
-- Anonimato: pesquisa_participacoes guarda QUEM respondeu (para não responder duas vezes) e
-- pesquisa_respostas guarda O QUE foi respondido, sem usuário nem data. Nada liga uma à outra.
CREATE TABLE IF NOT EXISTS pesquisas (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    titulo text NOT NULL,
    descricao text NOT NULL DEFAULT '',
    prazo date,
    status text NOT NULL DEFAULT 'rascunho' CHECK (status IN ('rascunho', 'aberta', 'encerrada')),
    criado_por uuid REFERENCES usuarios(id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_pesquisas_id_tenant UNIQUE (id, tenant_id)
);

CREATE TABLE IF NOT EXISTS pesquisa_perguntas (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL,
    pesquisa_id uuid NOT NULL,
    ordem int NOT NULL,
    texto text NOT NULL,
    tipo text NOT NULL CHECK (tipo IN ('escala', 'escolha', 'texto')),
    opcoes jsonb NOT NULL DEFAULT '[]',
    CONSTRAINT fk_pergunta_pesquisa FOREIGN KEY (pesquisa_id, tenant_id) REFERENCES pesquisas (id, tenant_id) ON DELETE CASCADE,
    CONSTRAINT uq_pergunta_id_pesquisa UNIQUE (id, pesquisa_id)
);
CREATE INDEX IF NOT EXISTS idx_pesquisa_perguntas ON pesquisa_perguntas(pesquisa_id, ordem);

CREATE TABLE IF NOT EXISTS pesquisa_participacoes (
    pesquisa_id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    usuario_id uuid NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    respondido_em timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (pesquisa_id, usuario_id),
    CONSTRAINT fk_participacao_pesquisa FOREIGN KEY (pesquisa_id, tenant_id) REFERENCES pesquisas (id, tenant_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS pesquisa_respostas (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL,
    pesquisa_id uuid NOT NULL,
    pergunta_id uuid NOT NULL,
    valor text NOT NULL,
    CONSTRAINT fk_resposta_pergunta FOREIGN KEY (pergunta_id, pesquisa_id) REFERENCES pesquisa_perguntas (id, pesquisa_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_pesquisa_respostas ON pesquisa_respostas(pesquisa_id, pergunta_id);

ALTER TABLE pesquisas ENABLE ROW LEVEL SECURITY;
ALTER TABLE pesquisa_perguntas ENABLE ROW LEVEL SECURITY;
ALTER TABLE pesquisa_participacoes ENABLE ROW LEVEL SECURITY;
ALTER TABLE pesquisa_respostas ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE pesquisas, pesquisa_perguntas, pesquisa_participacoes, pesquisa_respostas FROM anon, authenticated;
