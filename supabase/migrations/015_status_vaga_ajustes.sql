-- ==============================
-- status_vaga: inclui 'ajustes_pendentes'
-- O app grava esse status quando o RH devolve a solicitação ao gestor para ajustes,
-- mas a lista permitida (migration 006) não o continha e o banco recusava a gravação.
-- ==============================
ALTER TABLE vagas DROP CONSTRAINT IF EXISTS vagas_status_vaga_check;
ALTER TABLE vagas ADD CONSTRAINT vagas_status_vaga_check
    CHECK (status_vaga IN (
        'rascunho', 'solicitada', 'em_triagem', 'ajustes_pendentes', 'aguardando_aprovacao',
        'aprovada', 'aprovada_ressalvas', 'em_recrutamento',
        'publicada', 'em_entrevistas', 'concluida', 'encerrada'
    ));
