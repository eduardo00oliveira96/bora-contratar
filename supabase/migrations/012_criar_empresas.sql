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
