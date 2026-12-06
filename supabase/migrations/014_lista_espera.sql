-- ==============================
-- LISTA DE ESPERA (interessados vindos da landing page)
-- ==============================
CREATE TABLE IF NOT EXISTS lista_espera (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email text NOT NULL,
    nome text,
    empresa text,
    consentimento boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- Um e-mail só entra uma vez (sem diferenciar maiúsculas/minúsculas)
CREATE UNIQUE INDEX IF NOT EXISTS uq_lista_espera_email ON lista_espera (lower(email));

-- Sem policies: só a service_role (backend) acessa.
ALTER TABLE lista_espera ENABLE ROW LEVEL SECURITY;
