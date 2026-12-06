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
