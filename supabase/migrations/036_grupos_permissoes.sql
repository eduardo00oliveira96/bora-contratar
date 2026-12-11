-- Grupos de permissões por empresa. As permissões do grupo SOMAM às do papel do usuário (o papel continua valendo).
-- O catálogo de permissões fica no código (src/permissoes.py); aqui só se guarda a chave escolhida.
CREATE TABLE IF NOT EXISTS grupos (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    nome text NOT NULL,
    descricao text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_grupos_id_tenant UNIQUE (id, tenant_id),
    CONSTRAINT uq_grupos_nome UNIQUE (tenant_id, nome)
);

CREATE TABLE IF NOT EXISTS grupo_permissoes (
    grupo_id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    permissao text NOT NULL,
    PRIMARY KEY (grupo_id, permissao),
    CONSTRAINT fk_gp_grupo FOREIGN KEY (grupo_id, tenant_id) REFERENCES grupos (id, tenant_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS usuario_grupos (
    grupo_id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    usuario_id uuid NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    PRIMARY KEY (grupo_id, usuario_id),
    CONSTRAINT fk_ug_grupo FOREIGN KEY (grupo_id, tenant_id) REFERENCES grupos (id, tenant_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_usuario_grupos_usuario ON usuario_grupos(usuario_id);

-- Só o backend (service_role) acessa, como nas demais tabelas.
ALTER TABLE grupos ENABLE ROW LEVEL SECURITY;
ALTER TABLE grupo_permissoes ENABLE ROW LEVEL SECURITY;
ALTER TABLE usuario_grupos ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE grupos FROM anon, authenticated;
REVOKE ALL ON TABLE grupo_permissoes FROM anon, authenticated;
REVOKE ALL ON TABLE usuario_grupos FROM anon, authenticated;
