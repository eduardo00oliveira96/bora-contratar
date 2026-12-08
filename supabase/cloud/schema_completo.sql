-- ===== 002_multi_tenant.sql =====
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ==============================
-- TENANTS (empresas/organizações)
-- ==============================
CREATE TABLE IF NOT EXISTS tenants (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    nome text NOT NULL,
    slug text UNIQUE NOT NULL,
    created_at timestamptz DEFAULT now()
);

-- ==============================
-- VAGAS (por tenant)
-- ==============================
CREATE TABLE IF NOT EXISTS vagas (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    titulo text NOT NULL,
    descricao text,
    local_trabalho text,
    tipo_contrato text,
    requisitos text,
    habilidades text,
    salario numeric,
    divulgar_salario boolean DEFAULT false,
    beneficios text,
    user_created text,
    ativo boolean DEFAULT true,
    created_at timestamptz DEFAULT now(),
    updated_at timestamptz DEFAULT now()
);

-- ==============================
-- CANDIDATOS (perfil do candidato, por tenant)
-- ==============================
CREATE TABLE IF NOT EXISTS candidatos (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    nome text NOT NULL,
    cpf text,
    telefone text,
    email text,
    created_at timestamptz DEFAULT now(),
    UNIQUE(tenant_id, cpf)
);

-- ==============================
-- CANDIDATURAS (relaciona candidato a uma vaga)
-- ==============================
CREATE TABLE IF NOT EXISTS candidaturas (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    vaga_id uuid NOT NULL REFERENCES vagas(id) ON DELETE CASCADE,
    candidato_id uuid REFERENCES candidatos(id) ON DELETE SET NULL,
    status text DEFAULT 'Em análise',
    nota numeric,
    resumo text,
    analise_detalhada text,
    pontos_fortes text,
    gaps_atencao text,
    recomendacao text,
    tags text,
    link_curriculo text,
    etapa_entrevista text,
    created_at timestamptz DEFAULT now(),
    updated_at timestamptz DEFAULT now()
);

-- ==============================
-- ÍNDICES
-- ==============================
CREATE INDEX IF NOT EXISTS idx_vagas_tenant ON vagas(tenant_id);
CREATE INDEX IF NOT EXISTS idx_candidatos_tenant ON candidatos(tenant_id);
CREATE INDEX IF NOT EXISTS idx_candidaturas_tenant ON candidaturas(tenant_id);
CREATE INDEX IF NOT EXISTS idx_candidaturas_vaga ON candidaturas(vaga_id);
CREATE INDEX IF NOT EXISTS idx_candidaturas_candidato ON candidaturas(candidato_id);

-- ===== 003_usuarios.sql =====
-- ==============================
-- USUARIOS (perfis vinculados ao Supabase Auth)
-- ==============================
CREATE TABLE IF NOT EXISTS usuarios (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    auth_user_id uuid UNIQUE,
    nome text NOT NULL,
    email text NOT NULL,
    papel text NOT NULL CHECK (papel IN ('superadmin', 'admin', 'rh', 'gestor')),
    ativo boolean DEFAULT true,
    created_at timestamptz DEFAULT now()
);

-- ==============================
-- ALTERACOES NA TABELA VAGAS
-- ==============================
ALTER TABLE vagas ADD COLUMN IF NOT EXISTS criado_por uuid REFERENCES usuarios(id);
ALTER TABLE vagas ADD COLUMN IF NOT EXISTS gestor_owner_id uuid REFERENCES usuarios(id);
ALTER TABLE vagas ADD COLUMN IF NOT EXISTS status_vaga text DEFAULT 'rascunho'
    CHECK (status_vaga IN ('rascunho', 'solicitada', 'publicada', 'encerrada'));

-- ==============================
-- INDICES
-- ==============================
CREATE INDEX IF NOT EXISTS idx_usuarios_tenant ON usuarios(tenant_id);
CREATE INDEX IF NOT EXISTS idx_usuarios_auth ON usuarios(auth_user_id);
CREATE INDEX IF NOT EXISTS idx_vagas_status ON vagas(status_vaga);
CREATE INDEX IF NOT EXISTS idx_vagas_gestor ON vagas(gestor_owner_id);

-- ===== 004_solicitacao_flow.sql =====
-- ==============================
-- NOVOS CAMPOS NA TABELA VAGAS
-- ==============================
ALTER TABLE vagas ADD COLUMN IF NOT EXISTS tipo_solicitacao text
    CHECK (tipo_solicitacao IN ('aumento_quadro', 'substituicao', 'temporario', 'estagio'));
ALTER TABLE vagas ADD COLUMN IF NOT EXISTS justificativa text;
ALTER TABLE vagas ADD COLUMN IF NOT EXISTS centro_custo text;
ALTER TABLE vagas ADD COLUMN IF NOT EXISTS previsao_inicio date;
ALTER TABLE vagas ADD COLUMN IF NOT EXISTS parecer_rh text
    CHECK (parecer_rh IN ('validada', 'ajustes', 'reprovada_rh'));
ALTER TABLE vagas ADD COLUMN IF NOT EXISTS observacoes_rh text;

-- ==============================
-- TABELA DE APROVACOES (multi-aprovador)
-- ==============================
CREATE TABLE IF NOT EXISTS aprovacoes_solicitacao (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    vaga_id uuid NOT NULL REFERENCES vagas(id) ON DELETE CASCADE,
    usuario_id uuid NOT NULL REFERENCES usuarios(id),
    ordem_aprovacao int DEFAULT 1,
    parecer text DEFAULT 'pendente'
        CHECK (parecer IN ('pendente', 'aprovado', 'aprovado_ressalvas', 'reprovado')),
    observacoes text,
    criado_em timestamptz DEFAULT now(),
    respondido_em timestamptz,
    UNIQUE(vaga_id, usuario_id)
);

-- ==============================
-- ATUALIZA PAPEL DO USUARIO
-- ==============================
ALTER TABLE usuarios DROP CONSTRAINT IF EXISTS usuarios_papel_check;
ALTER TABLE usuarios ADD CONSTRAINT usuarios_papel_check
    CHECK (papel IN ('superadmin', 'admin', 'rh', 'gestor', 'aprovador'));

-- ==============================
-- ATUALIZA STATUS DA VAGA
-- ==============================
ALTER TABLE vagas DROP CONSTRAINT IF EXISTS vagas_status_vaga_check;
ALTER TABLE vagas ADD CONSTRAINT vagas_status_vaga_check
    CHECK (status_vaga IN (
        'rascunho', 'solicitada', 'em_triagem', 'aguardando_aprovacao',
        'aprovada', 'aprovada_ressalvas', 'em_recrutamento', 'publicada', 'encerrada'
    ));

-- ==============================
-- INDICES
-- ==============================
CREATE INDEX IF NOT EXISTS idx_aprovacoes_vaga ON aprovacoes_solicitacao(vaga_id);
CREATE INDEX IF NOT EXISTS idx_aprovacoes_usuario ON aprovacoes_solicitacao(usuario_id);
CREATE INDEX IF NOT EXISTS idx_vagas_tipo_solicitacao ON vagas(tipo_solicitacao);

-- ===== 005_fichas_tecnicas.sql =====
-- ==============================
-- FICHAS TECNICAS (templates de cargo)
-- ==============================
CREATE TABLE IF NOT EXISTS fichas_tecnicas (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    titulo text NOT NULL,
    descricao text,
    local_trabalho text,
    tipo_contrato text,
    requisitos text,
    habilidades text,
    salario numeric,
    beneficios text,
    ativo boolean DEFAULT true,
    created_at timestamptz DEFAULT now(),
    updated_at timestamptz DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_fichas_tenant ON fichas_tecnicas(tenant_id);

-- ==============================
-- REFERENCIA NA TABELA VAGAS
-- ==============================
ALTER TABLE vagas ADD COLUMN IF NOT EXISTS ficha_tecnica_id uuid REFERENCES fichas_tecnicas(id);

-- ===== 006_entrevistas_fluxo.sql =====
-- ==============================
-- ETAPAS DE ENTREVISTA POR VAGA
-- ==============================
CREATE TABLE IF NOT EXISTS etapas_entrevista (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    vaga_id uuid NOT NULL REFERENCES vagas(id) ON DELETE CASCADE,
    titulo text NOT NULL,
    descricao text,
    ordem int NOT NULL,
    responsavel_papel text,
    created_at timestamptz DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_etapas_vaga ON etapas_entrevista(vaga_id);
CREATE INDEX IF NOT EXISTS idx_etapas_ordem ON etapas_entrevista(vaga_id, ordem);

-- ==============================
-- PROGRESSO DO CANDIDATO NAS ETAPAS
-- ==============================
CREATE TABLE IF NOT EXISTS entrevistas_candidato (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    candidatura_id uuid NOT NULL REFERENCES candidaturas(id) ON DELETE CASCADE,
    etapa_id uuid NOT NULL REFERENCES etapas_entrevista(id) ON DELETE CASCADE,
    status text DEFAULT 'pendente'
        CHECK (status IN ('pendente', 'agendado', 'realizado', 'aprovado', 'reprovado')),
    feedback text,
    agendado_para timestamptz,
    realizado_em timestamptz,
    entrevistador_id uuid REFERENCES usuarios(id),
    created_at timestamptz DEFAULT now(),
    UNIQUE(candidatura_id, etapa_id)
);

CREATE INDEX IF NOT EXISTS idx_entrevistas_candidatura ON entrevistas_candidato(candidatura_id);

-- ==============================
-- PIPELINE NA FICHA TECNICA
-- ==============================
ALTER TABLE fichas_tecnicas ADD COLUMN IF NOT EXISTS pipeline_personalizado BOOLEAN DEFAULT false;

-- ==============================
-- CAMPOS NA VAGA
-- ==============================
ALTER TABLE vagas ADD COLUMN IF NOT EXISTS pipeline_tipo text DEFAULT 'manual'
    CHECK (pipeline_tipo IN ('manual', 'pre_definido'));
ALTER TABLE vagas ADD COLUMN IF NOT EXISTS candidatura_contratada_id uuid REFERENCES candidaturas(id);
ALTER TABLE vagas ADD COLUMN IF NOT EXISTS data_conclusao timestamptz;

-- ==============================
-- NOVOS STATUS DA VAGA
-- ==============================
ALTER TABLE vagas DROP CONSTRAINT IF EXISTS vagas_status_vaga_check;
ALTER TABLE vagas ADD CONSTRAINT vagas_status_vaga_check
    CHECK (status_vaga IN (
        'rascunho', 'solicitada', 'em_triagem', 'ajustes_pendentes', 'aguardando_aprovacao',
        'aprovada', 'aprovada_ressalvas', 'em_recrutamento',
        'publicada', 'em_entrevistas', 'concluida', 'encerrada'
    ));

-- ===== 007_beneficios.sql =====
CREATE TABLE beneficios (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    nome TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX idx_beneficios_tenant ON beneficios(tenant_id);

CREATE TABLE ficha_beneficios (
    ficha_id UUID NOT NULL REFERENCES fichas_tecnicas(id) ON DELETE CASCADE,
    beneficio_id UUID NOT NULL REFERENCES beneficios(id) ON DELETE CASCADE,
    PRIMARY KEY (ficha_id, beneficio_id)
);

INSERT INTO beneficios (tenant_id, nome)
SELECT t.id, v.nome
FROM tenants t
CROSS JOIN (
    VALUES
        ('Vale Refeição'),
        ('Vale Transporte'),
        ('Plano de Saúde'),
        ('Plano Odontológico'),
        ('Auxílio Home Office'),
        ('Gympass')
) AS v(nome);

-- ===== 008_remove_centro_custo.sql =====
ALTER TABLE vagas DROP COLUMN IF EXISTS centro_custo;

-- ===== 009_notificacoes.sql =====
CREATE TABLE notificacoes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    usuario_id UUID NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    vaga_id UUID REFERENCES vagas(id) ON DELETE SET NULL,
    tipo VARCHAR(50) NOT NULL,
    titulo TEXT NOT NULL,
    mensagem TEXT,
    lida BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_notificacoes_usuario ON notificacoes(usuario_id, lida, created_at DESC);

-- ===== 010_add_tenant_id_entrevistas.sql =====
-- ==============================
-- ADD TENANT_ID TO ENTREVISTAS_CANDIDATO
-- ==============================

-- 1. Add column nullable first
ALTER TABLE entrevistas_candidato ADD COLUMN tenant_id uuid REFERENCES tenants(id) ON DELETE CASCADE;

-- 2. Backfill via etapas_entrevista -> vagas -> tenant_id
UPDATE entrevistas_candidato ec
SET tenant_id = v.tenant_id
FROM etapas_entrevista ee
JOIN vagas v ON v.id = ee.vaga_id
WHERE ec.etapa_id = ee.id;

-- 3. Make NOT NULL after backfill
ALTER TABLE entrevistas_candidato ALTER COLUMN tenant_id SET NOT NULL;

-- 4. Index
CREATE INDEX IF NOT EXISTS idx_entrevistas_candidato_tenant ON entrevistas_candidato(tenant_id);

-- 5. Add to unique constraint if needed (candidatura_id, etapa_id) should be unique per tenant
--    Not adding cross-tenant uniqueness since UUIDs are globally unique

-- ===== 011_add_observacoes_rh_candidaturas.sql =====
ALTER TABLE candidaturas ADD COLUMN IF NOT EXISTS observacoes_rh TEXT DEFAULT '';

-- ===== 012_criar_empresas.sql =====
-- ==============================
-- EMPRESAS (Perfil público da empresa/tenant)
-- ==============================
CREATE TABLE IF NOT EXISTS empresas (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    nome VARCHAR(255) NOT NULL,
    slug VARCHAR(255) NOT NULL UNIQUE,
    logo_url TEXT,
    banner_url TEXT,
    descricao_curta TEXT,
    descricao_completa TEXT,
    website VARCHAR(255),
    linkedin VARCHAR(255),
    setor VARCHAR(100), -- Ex: Tecnologia, Varejo, Saúde
    porte VARCHAR(50),  -- Ex: Micro, Pequena, Média, Grande
    cidade VARCHAR(100),
    estado VARCHAR(50),
    cor_primaria VARCHAR(7) DEFAULT '#2563eb',
    cor_secundaria VARCHAR(7) DEFAULT '#1e40af',
    ativo BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Trigger para updated_at
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'update_empresas_updated_at') THEN
        CREATE TRIGGER update_empresas_updated_at
            BEFORE UPDATE ON empresas
            FOR EACH ROW
            EXECUTE PROCEDURE update_updated_at_column();
    END IF;
END $$;

-- Trigger para criar registro em 'empresas' automaticamente quando um novo 'tenant' for inserido
CREATE OR REPLACE FUNCTION public.handle_new_tenant()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO public.empresas (tenant_id, nome, slug)
    VALUES (NEW.id, NEW.nome, NEW.slug)
    ON CONFLICT (slug) DO NOTHING;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'on_tenant_created') THEN
        CREATE TRIGGER on_tenant_created
            AFTER INSERT ON public.tenants
            FOR EACH ROW EXECUTE PROCEDURE public.handle_new_tenant();
    END IF;
END $$;

-- População inicial para tenants existentes
INSERT INTO public.empresas (tenant_id, nome, slug)
SELECT id, nome, slug FROM public.tenants
ON CONFLICT (slug) DO NOTHING;

-- ===== 013_storage_empresas.sql =====
-- ==============================
-- STORAGE BUCKET: empresas
-- ==============================

-- Criar o bucket se não existir
INSERT INTO storage.buckets (id, name, public)
VALUES ('empresas', 'empresas', true)
ON CONFLICT (id) DO NOTHING;

-- Políticas de Acesso
-- 1. Acesso Público para Visualização
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies 
        WHERE tablename = 'objects' AND policyname = 'Public Access Empresas'
    ) THEN
        CREATE POLICY "Public Access Empresas"
        ON storage.objects FOR SELECT
        USING ( bucket_id = 'empresas' );
    END IF;
END $$;

-- 2. Upload para usuários autenticados
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies 
        WHERE tablename = 'objects' AND policyname = 'Authenticated Upload Empresas'
    ) THEN
        CREATE POLICY "Authenticated Upload Empresas"
        ON storage.objects FOR INSERT
        WITH CHECK ( bucket_id = 'empresas' AND auth.role() = 'authenticated' );
    END IF;
END $$;

-- 3. Update/Delete para usuários autenticados
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies 
        WHERE tablename = 'objects' AND policyname = 'Authenticated Update Empresas'
    ) THEN
        CREATE POLICY "Authenticated Update Empresas"
        ON storage.objects FOR UPDATE
        USING ( bucket_id = 'empresas' AND auth.role() = 'authenticated' );
    END IF;
END $$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies 
        WHERE tablename = 'objects' AND policyname = 'Authenticated Delete Empresas'
    ) THEN
        CREATE POLICY "Authenticated Delete Empresas"
        ON storage.objects FOR DELETE
        USING ( bucket_id = 'empresas' AND auth.role() = 'authenticated' );
    END IF;
END $$;


-- ===== 016_admissao_digital.sql =====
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

-- ===== 017_admissao_observacao.sql =====
-- Recado do RH ao candidato quando pede ajustes na admissão (aparece no formulário do link).
ALTER TABLE admissoes ADD COLUMN IF NOT EXISTS observacao_rh text;

-- ===== 018_beneficios_e_contratacao.sql =====
-- Benefícios da vaga por ID (antes: nomes separados por vírgula em vagas.beneficios)
-- e uma única contratação por vaga, garantida pelo banco.

CREATE TABLE IF NOT EXISTS vaga_beneficios (
    vaga_id uuid NOT NULL REFERENCES vagas(id) ON DELETE CASCADE,
    beneficio_id uuid NOT NULL REFERENCES beneficios(id) ON DELETE CASCADE,
    PRIMARY KEY (vaga_id, beneficio_id)
);
CREATE INDEX IF NOT EXISTS idx_vaga_beneficios_beneficio ON vaga_beneficios(beneficio_id);
-- Sem policies: só a service_role (backend) acessa; o app filtra por tenant_id.
ALTER TABLE vaga_beneficios ENABLE ROW LEVEL SECURITY;

-- Nomes antigos que não existem no catálogo da empresa viram benefícios do catálogo
INSERT INTO beneficios (tenant_id, nome)
SELECT DISTINCT v.tenant_id, trim(n)
FROM vagas v, unnest(string_to_array(v.beneficios, ',')) AS n
WHERE trim(n) <> ''
  AND trim(n) !~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
  AND NOT EXISTS (SELECT 1 FROM beneficios b WHERE b.tenant_id = v.tenant_id AND lower(b.nome) = lower(trim(n)));

-- Vagas antigas: o texto (ids ou nomes) vira vínculo por ID
INSERT INTO vaga_beneficios (vaga_id, beneficio_id)
SELECT DISTINCT v.id, b.id
FROM vagas v
CROSS JOIN LATERAL unnest(string_to_array(v.beneficios, ',')) AS n
JOIN beneficios b ON b.tenant_id = v.tenant_id AND (b.id::text = trim(n) OR lower(b.nome) = lower(trim(n)))
ON CONFLICT DO NOTHING;

COMMENT ON COLUMN vagas.beneficios IS 'OBSOLETO: use vaga_beneficios';
COMMENT ON COLUMN fichas_tecnicas.beneficios IS 'OBSOLETO: use ficha_beneficios';

-- Uma contratação por vaga
CREATE UNIQUE INDEX IF NOT EXISTS uq_candidatura_contratada_por_vaga ON candidaturas(vaga_id) WHERE status = 'Contratado';

-- CPF vazio é "sem CPF" (NULL), senão dois candidatos sem CPF colidem no UNIQUE(tenant_id, cpf)
UPDATE candidatos SET cpf = NULL WHERE cpf = '';

-- ===== 019_integridade_por_empresa.sql =====
-- Integridade entre empresas no banco: um registro só pode apontar para outro DA MESMA empresa.
-- Antes só o código filtrava por tenant_id; agora o banco recusa o vínculo cruzado.
-- As chaves estrangeiras antigas (só por id) continuam como estão (mesmos nomes, mesmos ON DELETE);
-- as novas são adicionais e compostas (id, tenant_id). Se algum dado antigo cruzar empresas, a migração falha e diz qual.

-- 1) Tabelas de ligação passam a carregar o tenant_id (preenchido a partir do pai)
ALTER TABLE ficha_beneficios ADD COLUMN IF NOT EXISTS tenant_id uuid;
ALTER TABLE vaga_beneficios ADD COLUMN IF NOT EXISTS tenant_id uuid;
ALTER TABLE aprovacoes_solicitacao ADD COLUMN IF NOT EXISTS tenant_id uuid;

UPDATE ficha_beneficios x SET tenant_id = f.tenant_id FROM fichas_tecnicas f WHERE f.id = x.ficha_id AND x.tenant_id IS NULL;
UPDATE vaga_beneficios x SET tenant_id = v.tenant_id FROM vagas v WHERE v.id = x.vaga_id AND x.tenant_id IS NULL;
UPDATE aprovacoes_solicitacao x SET tenant_id = v.tenant_id FROM vagas v WHERE v.id = x.vaga_id AND x.tenant_id IS NULL;

ALTER TABLE ficha_beneficios ALTER COLUMN tenant_id SET NOT NULL;
ALTER TABLE vaga_beneficios ALTER COLUMN tenant_id SET NOT NULL;
ALTER TABLE aprovacoes_solicitacao ALTER COLUMN tenant_id SET NOT NULL;

-- O código não precisa informar o tenant_id dessas tabelas: o banco copia do pai
CREATE OR REPLACE FUNCTION tenant_da_vaga() RETURNS trigger AS $$
BEGIN
    IF NEW.tenant_id IS NULL THEN SELECT tenant_id INTO NEW.tenant_id FROM vagas WHERE id = NEW.vaga_id; END IF;
    RETURN NEW;
END $$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION tenant_da_ficha() RETURNS trigger AS $$
BEGIN
    IF NEW.tenant_id IS NULL THEN SELECT tenant_id INTO NEW.tenant_id FROM fichas_tecnicas WHERE id = NEW.ficha_id; END IF;
    RETURN NEW;
END $$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_vaga_beneficios_tenant ON vaga_beneficios;
CREATE TRIGGER trg_vaga_beneficios_tenant BEFORE INSERT ON vaga_beneficios FOR EACH ROW EXECUTE FUNCTION tenant_da_vaga();
DROP TRIGGER IF EXISTS trg_aprovacoes_tenant ON aprovacoes_solicitacao;
CREATE TRIGGER trg_aprovacoes_tenant BEFORE INSERT ON aprovacoes_solicitacao FOR EACH ROW EXECUTE FUNCTION tenant_da_vaga();
DROP TRIGGER IF EXISTS trg_ficha_beneficios_tenant ON ficha_beneficios;
CREATE TRIGGER trg_ficha_beneficios_tenant BEFORE INSERT ON ficha_beneficios FOR EACH ROW EXECUTE FUNCTION tenant_da_ficha();

-- 2) Alvo das chaves compostas: (id, tenant_id) único em cada tabela referenciada
DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['vagas', 'fichas_tecnicas', 'admissao_modelos', 'beneficios', 'candidatos', 'candidaturas',
                             'usuarios', 'etapas_entrevista', 'admissoes']
    LOOP
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'uq_' || t || '_id_tenant') THEN
            EXECUTE format('ALTER TABLE %I ADD CONSTRAINT %I UNIQUE (id, tenant_id)', t, 'uq_' || t || '_id_tenant');
        END IF;
    END LOOP;
END $$;

-- 3) Chaves compostas: tabela filha | coluna | tabela pai
DO $$
DECLARE d text[]; nome text;
BEGIN
    FOREACH d SLICE 1 IN ARRAY ARRAY[
        ['vagas', 'ficha_tecnica_id', 'fichas_tecnicas'],
        ['vagas', 'admissao_modelo_id', 'admissao_modelos'],
        ['vagas', 'criado_por', 'usuarios'],
        ['vagas', 'gestor_owner_id', 'usuarios'],
        ['vagas', 'candidatura_contratada_id', 'candidaturas'],
        ['fichas_tecnicas', 'admissao_modelo_id', 'admissao_modelos'],
        ['candidaturas', 'vaga_id', 'vagas'],
        ['candidaturas', 'candidato_id', 'candidatos'],
        ['etapas_entrevista', 'vaga_id', 'vagas'],
        ['entrevistas_candidato', 'candidatura_id', 'candidaturas'],
        ['entrevistas_candidato', 'etapa_id', 'etapas_entrevista'],
        ['entrevistas_candidato', 'entrevistador_id', 'usuarios'],
        ['admissoes', 'candidatura_id', 'candidaturas'],
        ['admissao_documentos', 'admissao_id', 'admissoes'],
        ['ficha_beneficios', 'ficha_id', 'fichas_tecnicas'],
        ['ficha_beneficios', 'beneficio_id', 'beneficios'],
        ['vaga_beneficios', 'vaga_id', 'vagas'],
        ['vaga_beneficios', 'beneficio_id', 'beneficios'],
        ['aprovacoes_solicitacao', 'vaga_id', 'vagas'],
        ['aprovacoes_solicitacao', 'usuario_id', 'usuarios'],
        ['notificacoes', 'usuario_id', 'usuarios'],
        ['notificacoes', 'vaga_id', 'vagas']
    ]
    LOOP
        nome := 'fk_' || d[1] || '_' || d[2] || '_tenant';
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = nome) THEN
            EXECUTE format('ALTER TABLE %I ADD CONSTRAINT %I FOREIGN KEY (%I, tenant_id) REFERENCES %I (id, tenant_id)',
                           d[1], nome, d[2], d[3]);
        END IF;
    END LOOP;
END $$;

-- 4) Índices nas colunas que ganharam vínculo
CREATE INDEX IF NOT EXISTS idx_vagas_ficha ON vagas(ficha_tecnica_id);
CREATE INDEX IF NOT EXISTS idx_vagas_modelo ON vagas(admissao_modelo_id);
CREATE INDEX IF NOT EXISTS idx_fichas_modelo ON fichas_tecnicas(admissao_modelo_id);
CREATE INDEX IF NOT EXISTS idx_vagas_contratada ON vagas(candidatura_contratada_id);
CREATE INDEX IF NOT EXISTS idx_aprovacoes_tenant ON aprovacoes_solicitacao(tenant_id);
CREATE INDEX IF NOT EXISTS idx_admissao_docs_tenant ON admissao_documentos(tenant_id);

-- Status da candidatura: só os valores que o código usa (um erro de digitação deixaria de entrar sem aviso)
ALTER TABLE candidaturas ALTER COLUMN status SET DEFAULT 'Pendente';
ALTER TABLE candidaturas DROP CONSTRAINT IF EXISTS candidaturas_status_check;
ALTER TABLE candidaturas ADD CONSTRAINT candidaturas_status_check CHECK (status IN (
    'Pendente', 'Avaliado', 'Erro na Avaliação', 'Selecionado', 'Em_Entrevistas',
    'Aprovado_Entrevistas', 'Reprovado', 'Contratado', 'Banco_Talentos'));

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

-- 022_acesso_colaborador
ALTER TABLE usuarios DROP CONSTRAINT IF EXISTS usuarios_papel_check;
ALTER TABLE usuarios ADD CONSTRAINT usuarios_papel_check
    CHECK (papel IN ('superadmin', 'admin', 'rh', 'gestor', 'aprovador', 'colaborador'));
ALTER TABLE colaboradores ADD COLUMN IF NOT EXISTS convite_hash text;
ALTER TABLE colaboradores ADD COLUMN IF NOT EXISTS convite_expira_em timestamptz;
CREATE UNIQUE INDEX IF NOT EXISTS uq_colaboradores_convite ON colaboradores(convite_hash) WHERE convite_hash IS NOT NULL;

-- 023_mural
-- Se o SQL Editor não aplicar tudo, rode o BLOCO 1 e depois o BLOCO 2.

-- ===== BLOCO 1: tabelas =====
CREATE TABLE IF NOT EXISTS mural_posts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    autor_id uuid REFERENCES usuarios(id) ON DELETE SET NULL,
    tipo text NOT NULL DEFAULT 'aviso' CHECK (tipo IN ('aviso', 'evento', 'data')),
    titulo text NOT NULL,
    corpo text NOT NULL DEFAULT '',
    data_evento date,
    local text,
    fixado boolean NOT NULL DEFAULT false,
    status text NOT NULL DEFAULT 'publicado' CHECK (status IN ('publicado', 'arquivado')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_mural_posts_id_tenant UNIQUE (id, tenant_id)
);
CREATE INDEX IF NOT EXISTS idx_mural_posts_feed ON mural_posts(tenant_id, status, fixado DESC, created_at DESC);

CREATE TABLE IF NOT EXISTS mural_comentarios (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    post_id uuid NOT NULL,
    parent_id uuid,
    usuario_id uuid NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    corpo text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_mural_comentarios_id_tenant UNIQUE (id, tenant_id)
);
CREATE INDEX IF NOT EXISTS idx_mural_comentarios_post ON mural_comentarios(post_id, created_at);

CREATE TABLE IF NOT EXISTS mural_curtidas (
    post_id uuid NOT NULL,
    usuario_id uuid NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (post_id, usuario_id)
);

ALTER TABLE mural_posts ENABLE ROW LEVEL SECURITY;
ALTER TABLE mural_comentarios ENABLE ROW LEVEL SECURITY;
ALTER TABLE mural_curtidas ENABLE ROW LEVEL SECURITY;

-- ===== BLOCO 2: integridade por empresa (padrão da 019) =====
ALTER TABLE mural_posts ADD CONSTRAINT fk_mural_posts_autor_tenant
    FOREIGN KEY (autor_id, tenant_id) REFERENCES usuarios (id, tenant_id);
ALTER TABLE mural_comentarios ADD CONSTRAINT fk_mural_comentarios_post_tenant
    FOREIGN KEY (post_id, tenant_id) REFERENCES mural_posts (id, tenant_id) ON DELETE CASCADE;
ALTER TABLE mural_comentarios ADD CONSTRAINT fk_mural_comentarios_parent_tenant
    FOREIGN KEY (parent_id, tenant_id) REFERENCES mural_comentarios (id, tenant_id) ON DELETE CASCADE;
ALTER TABLE mural_comentarios ADD CONSTRAINT fk_mural_comentarios_usuario_tenant
    FOREIGN KEY (usuario_id, tenant_id) REFERENCES usuarios (id, tenant_id);
ALTER TABLE mural_curtidas ADD CONSTRAINT fk_mural_curtidas_post_tenant
    FOREIGN KEY (post_id, tenant_id) REFERENCES mural_posts (id, tenant_id) ON DELETE CASCADE;
ALTER TABLE mural_curtidas ADD CONSTRAINT fk_mural_curtidas_usuario_tenant
    FOREIGN KEY (usuario_id, tenant_id) REFERENCES usuarios (id, tenant_id);

-- 024_mural_interacao
-- Se o SQL Editor não aplicar tudo, rode o BLOCO 1 e depois o BLOCO 2.

-- ===== BLOCO 1: colunas e tabelas =====
ALTER TABLE mural_posts DROP CONSTRAINT IF EXISTS mural_posts_tipo_check;
ALTER TABLE mural_posts ADD CONSTRAINT mural_posts_tipo_check CHECK (tipo IN ('aviso', 'evento', 'data', 'enquete'));
ALTER TABLE mural_posts ADD COLUMN IF NOT EXISTS exige_leitura boolean NOT NULL DEFAULT false;
ALTER TABLE mural_posts ADD COLUMN IF NOT EXISTS encerra_em date;

CREATE TABLE IF NOT EXISTS mural_opcoes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    post_id uuid NOT NULL,
    texto text NOT NULL,
    ordem int NOT NULL DEFAULT 0,
    CONSTRAINT uq_mural_opcoes_id_post UNIQUE (id, post_id)
);
CREATE INDEX IF NOT EXISTS idx_mural_opcoes_post ON mural_opcoes(post_id, ordem);

-- um voto por pessoa e enquete (votar de novo troca o voto)
CREATE TABLE IF NOT EXISTS mural_votos (
    post_id uuid NOT NULL,
    usuario_id uuid NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    opcao_id uuid NOT NULL,
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (post_id, usuario_id)
);

CREATE TABLE IF NOT EXISTS mural_leituras (
    post_id uuid NOT NULL,
    usuario_id uuid NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    lido_em timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (post_id, usuario_id)
);

CREATE TABLE IF NOT EXISTS mural_presencas (
    post_id uuid NOT NULL,
    usuario_id uuid NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    resposta text NOT NULL CHECK (resposta IN ('vou', 'talvez', 'nao')),
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (post_id, usuario_id)
);

ALTER TABLE mural_opcoes ENABLE ROW LEVEL SECURITY;
ALTER TABLE mural_votos ENABLE ROW LEVEL SECURITY;
ALTER TABLE mural_leituras ENABLE ROW LEVEL SECURITY;
ALTER TABLE mural_presencas ENABLE ROW LEVEL SECURITY;

-- ===== BLOCO 2: integridade por empresa =====
ALTER TABLE mural_opcoes ADD CONSTRAINT fk_mural_opcoes_post_tenant
    FOREIGN KEY (post_id, tenant_id) REFERENCES mural_posts (id, tenant_id) ON DELETE CASCADE;
ALTER TABLE mural_votos ADD CONSTRAINT fk_mural_votos_post_tenant
    FOREIGN KEY (post_id, tenant_id) REFERENCES mural_posts (id, tenant_id) ON DELETE CASCADE;
-- a opção tem de ser desta enquete
ALTER TABLE mural_votos ADD CONSTRAINT fk_mural_votos_opcao_post
    FOREIGN KEY (opcao_id, post_id) REFERENCES mural_opcoes (id, post_id) ON DELETE CASCADE;
ALTER TABLE mural_votos ADD CONSTRAINT fk_mural_votos_usuario_tenant
    FOREIGN KEY (usuario_id, tenant_id) REFERENCES usuarios (id, tenant_id);
ALTER TABLE mural_leituras ADD CONSTRAINT fk_mural_leituras_post_tenant
    FOREIGN KEY (post_id, tenant_id) REFERENCES mural_posts (id, tenant_id) ON DELETE CASCADE;
ALTER TABLE mural_leituras ADD CONSTRAINT fk_mural_leituras_usuario_tenant
    FOREIGN KEY (usuario_id, tenant_id) REFERENCES usuarios (id, tenant_id);
ALTER TABLE mural_presencas ADD CONSTRAINT fk_mural_presencas_post_tenant
    FOREIGN KEY (post_id, tenant_id) REFERENCES mural_posts (id, tenant_id) ON DELETE CASCADE;
ALTER TABLE mural_presencas ADD CONSTRAINT fk_mural_presencas_usuario_tenant
    FOREIGN KEY (usuario_id, tenant_id) REFERENCES usuarios (id, tenant_id);

-- 025_mural_midia_e_datas
-- Se o SQL Editor não aplicar tudo, rode o BLOCO 1 e depois o BLOCO 2.

-- ===== BLOCO 1 =====
INSERT INTO storage.buckets (id, name, public)
VALUES ('mural', 'mural', false)
ON CONFLICT (id) DO NOTHING;

ALTER TABLE colaboradores ADD COLUMN IF NOT EXISTS data_nascimento date;

CREATE TABLE IF NOT EXISTS mural_arquivos (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    post_id uuid NOT NULL,
    caminho text NOT NULL,
    nome text NOT NULL,
    mime text NOT NULL,
    tamanho int NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_mural_arquivos_post ON mural_arquivos(post_id, created_at);
ALTER TABLE mural_arquivos ENABLE ROW LEVEL SECURITY;

-- ===== BLOCO 2 =====
ALTER TABLE mural_arquivos ADD CONSTRAINT fk_mural_arquivos_post_tenant
    FOREIGN KEY (post_id, tenant_id) REFERENCES mural_posts (id, tenant_id) ON DELETE CASCADE;

-- 026_reunioes_1a1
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

-- 027_pdi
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

-- 028_feedback_ciclos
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

-- ===== 029: recuperacao de senha =====
-- Cada usuário tem no máximo um link ativo (pedir outro invalida o anterior).
ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS reset_hash text;
ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS reset_expira_em timestamptz;
CREATE UNIQUE INDEX IF NOT EXISTS uq_usuarios_reset ON usuarios(reset_hash) WHERE reset_hash IS NOT NULL;
