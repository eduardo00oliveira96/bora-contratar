-- Recuperação de senha: link de uso único, com validade curta. Só o hash do token é guardado.
-- Cada usuário tem no máximo um link ativo (pedir outro invalida o anterior).
ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS reset_hash text;
ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS reset_expira_em timestamptz;
CREATE UNIQUE INDEX IF NOT EXISTS uq_usuarios_reset ON usuarios(reset_hash) WHERE reset_hash IS NOT NULL;
