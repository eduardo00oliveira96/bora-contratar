-- Status da candidatura: só os valores que o código usa (um erro de digitação deixaria de entrar sem aviso)
ALTER TABLE candidaturas ALTER COLUMN status SET DEFAULT 'Pendente';
ALTER TABLE candidaturas DROP CONSTRAINT IF EXISTS candidaturas_status_check;
ALTER TABLE candidaturas ADD CONSTRAINT candidaturas_status_check CHECK (status IN (
    'Pendente', 'Avaliado', 'Erro na Avaliação', 'Selecionado', 'Em_Entrevistas',
    'Aprovado_Entrevistas', 'Reprovado', 'Contratado', 'Banco_Talentos'));
