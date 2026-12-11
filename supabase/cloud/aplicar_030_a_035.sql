-- ===== 030_rls_backend_only.sql =====
-- ==============================
-- RLS: fechar as tabelas que ainda estavam expostas
-- ==============================
-- O app acessa o Supabase sempre como service_role (que ignora RLS) e filtra
-- por tenant_id na aplicação. Essas tabelas não tinham RLS: com a chave anon
-- (que é pública por natureza e vai no front-end), qualquer um podia ler e
-- escrever direto na API REST do Supabase, sem passar pelo app.
--
-- Aqui a política é "só a service_role (backend) acessa": RLS habilitado sem
-- nenhuma policy = nega tudo para anon/authenticated. O REVOKE é defesa em
-- profundidade, caso alguém crie uma policy permissiva no futuro.
ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE vagas ENABLE ROW LEVEL SECURITY;
ALTER TABLE candidatos ENABLE ROW LEVEL SECURITY;
ALTER TABLE candidaturas ENABLE ROW LEVEL SECURITY;
ALTER TABLE usuarios ENABLE ROW LEVEL SECURITY;
ALTER TABLE aprovacoes_solicitacao ENABLE ROW LEVEL SECURITY;
ALTER TABLE fichas_tecnicas ENABLE ROW LEVEL SECURITY;
ALTER TABLE etapas_entrevista ENABLE ROW LEVEL SECURITY;
ALTER TABLE entrevistas_candidato ENABLE ROW LEVEL SECURITY;
ALTER TABLE beneficios ENABLE ROW LEVEL SECURITY;
ALTER TABLE ficha_beneficios ENABLE ROW LEVEL SECURITY;
ALTER TABLE notificacoes ENABLE ROW LEVEL SECURITY;
ALTER TABLE empresas ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE tenants FROM anon, authenticated;
REVOKE ALL ON TABLE vagas FROM anon, authenticated;
REVOKE ALL ON TABLE candidatos FROM anon, authenticated;
REVOKE ALL ON TABLE candidaturas FROM anon, authenticated;
REVOKE ALL ON TABLE usuarios FROM anon, authenticated;
REVOKE ALL ON TABLE aprovacoes_solicitacao FROM anon, authenticated;
REVOKE ALL ON TABLE fichas_tecnicas FROM anon, authenticated;
REVOKE ALL ON TABLE etapas_entrevista FROM anon, authenticated;
REVOKE ALL ON TABLE entrevistas_candidato FROM anon, authenticated;
REVOKE ALL ON TABLE beneficios FROM anon, authenticated;
REVOKE ALL ON TABLE ficha_beneficios FROM anon, authenticated;
REVOKE ALL ON TABLE notificacoes FROM anon, authenticated;
REVOKE ALL ON TABLE empresas FROM anon, authenticated;

-- ===== 031_modelos_email_recusa.sql =====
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

-- ===== 032_pesquisas.sql =====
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

-- ===== 033_area_e_publico_pesquisa.sql =====
-- Área do colaborador (texto livre, ex.: Vendas) e público da pesquisa por área.
-- publico_areas vazio = a pesquisa vai para todos.
ALTER TABLE colaboradores ADD COLUMN IF NOT EXISTS area text;
ALTER TABLE pesquisas ADD COLUMN IF NOT EXISTS publico_areas jsonb NOT NULL DEFAULT '[]';

-- ===== 034_endereco_empresa.sql =====
-- Endereço completo da empresa (cidade e estado já existiam). Aparece na página da vaga e na página de carreira.
ALTER TABLE empresas ADD COLUMN IF NOT EXISTS cep text;
ALTER TABLE empresas ADD COLUMN IF NOT EXISTS logradouro text;
ALTER TABLE empresas ADD COLUMN IF NOT EXISTS numero text;
ALTER TABLE empresas ADD COLUMN IF NOT EXISTS complemento text;
ALTER TABLE empresas ADD COLUMN IF NOT EXISTS bairro text;

-- ===== 035_coordenadas_empresa.sql =====
-- Coordenadas da empresa, preenchidas ao salvar o endereço (geocodificação). Servem ao filtro "Perto de mim".
ALTER TABLE empresas ADD COLUMN IF NOT EXISTS lat double precision;
ALTER TABLE empresas ADD COLUMN IF NOT EXISTS lng double precision;

