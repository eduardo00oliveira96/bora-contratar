-- ==============================
-- RLS: fechar as tabelas que ainda estavam expostas
-- ==============================
-- O app acessa o Supabase sempre como service_role (que ignora RLS) e filtra
-- por tenant_id na aplicação. Essas tabelas não tinham RLS: com a chave anon
-- (que é pública por natureza e vai no front-end), qualquer um podia ler e
-- escrever direto na API REST do Supabase, sem passar pelo app.
--
-- Aqui a política é "só a service_role (backend) acessa": RLS habilitado sem
-- nenhuma policy = nega tudo para anon/authenticated. O REVOKE é defesa em
-- profundidade, caso alguém crie uma policy permissiva no futuro.
ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE vagas ENABLE ROW LEVEL SECURITY;
ALTER TABLE candidatos ENABLE ROW LEVEL SECURITY;
ALTER TABLE candidaturas ENABLE ROW LEVEL SECURITY;
ALTER TABLE usuarios ENABLE ROW LEVEL SECURITY;
ALTER TABLE aprovacoes_solicitacao ENABLE ROW LEVEL SECURITY;
ALTER TABLE fichas_tecnicas ENABLE ROW LEVEL SECURITY;
ALTER TABLE etapas_entrevista ENABLE ROW LEVEL SECURITY;
ALTER TABLE entrevistas_candidato ENABLE ROW LEVEL SECURITY;
ALTER TABLE beneficios ENABLE ROW LEVEL SECURITY;
ALTER TABLE ficha_beneficios ENABLE ROW LEVEL SECURITY;
ALTER TABLE notificacoes ENABLE ROW LEVEL SECURITY;
ALTER TABLE empresas ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE tenants FROM anon, authenticated;
REVOKE ALL ON TABLE vagas FROM anon, authenticated;
REVOKE ALL ON TABLE candidatos FROM anon, authenticated;
REVOKE ALL ON TABLE candidaturas FROM anon, authenticated;
REVOKE ALL ON TABLE usuarios FROM anon, authenticated;
REVOKE ALL ON TABLE aprovacoes_solicitacao FROM anon, authenticated;
REVOKE ALL ON TABLE fichas_tecnicas FROM anon, authenticated;
REVOKE ALL ON TABLE etapas_entrevista FROM anon, authenticated;
REVOKE ALL ON TABLE entrevistas_candidato FROM anon, authenticated;
REVOKE ALL ON TABLE beneficios FROM anon, authenticated;
REVOKE ALL ON TABLE ficha_beneficios FROM anon, authenticated;
REVOKE ALL ON TABLE notificacoes FROM anon, authenticated;
REVOKE ALL ON TABLE empresas FROM anon, authenticated;
