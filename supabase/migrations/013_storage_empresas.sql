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
