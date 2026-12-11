-- Coordenadas da empresa, preenchidas ao salvar o endereço (geocodificação). Servem ao filtro "Perto de mim".
ALTER TABLE empresas ADD COLUMN IF NOT EXISTS lat double precision;
ALTER TABLE empresas ADD COLUMN IF NOT EXISTS lng double precision;
