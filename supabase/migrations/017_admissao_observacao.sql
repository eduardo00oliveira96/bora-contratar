-- Recado do RH ao candidato quando pede ajustes na admissão (aparece no formulário do link).
ALTER TABLE admissoes ADD COLUMN IF NOT EXISTS observacao_rh text;
