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
