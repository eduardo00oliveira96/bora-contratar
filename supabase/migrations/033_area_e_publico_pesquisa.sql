-- Área do colaborador (texto livre, ex.: Vendas) e público da pesquisa por área.
-- publico_areas vazio = a pesquisa vai para todos.
ALTER TABLE colaboradores ADD COLUMN IF NOT EXISTS area text;
ALTER TABLE pesquisas ADD COLUMN IF NOT EXISTS publico_areas jsonb NOT NULL DEFAULT '[]';
