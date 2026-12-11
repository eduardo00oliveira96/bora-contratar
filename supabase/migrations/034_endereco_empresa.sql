-- Endereço completo da empresa (cidade e estado já existiam). Aparece na página da vaga e na página de carreira.
ALTER TABLE empresas ADD COLUMN IF NOT EXISTS cep text;
ALTER TABLE empresas ADD COLUMN IF NOT EXISTS logradouro text;
ALTER TABLE empresas ADD COLUMN IF NOT EXISTS numero text;
ALTER TABLE empresas ADD COLUMN IF NOT EXISTS complemento text;
ALTER TABLE empresas ADD COLUMN IF NOT EXISTS bairro text;
