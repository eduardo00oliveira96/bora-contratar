"""Catálogo de permissões dos grupos.

Cada permissão libera um conjunto de endpoints (padrões fnmatch). Elas SOMAM ao papel do usuário:
o `role_required` deixa passar quem tem o papel OU alguma permissão que cubra o endpoint.
Não são concedíveis por grupo (ficam só para admin): gerenciar usuários, grupos e papéis.
"""
from dataclasses import dataclass
from fnmatch import fnmatchcase


@dataclass(frozen=True)
class Permissao:
    chave: str
    modulo: str
    rotulo: str
    endpoints: tuple


CATALOGO = (
    Permissao("vagas.gerenciar", "Vagas", "Criar, editar e encerrar vagas",
              ("vagas.vagas_listar", "vagas.vaga_nova", "vagas.vaga_editar", "vagas.vaga_encerrar")),
    Permissao("vagas.excluir", "Vagas", "Excluir vagas sem candidaturas", ("vagas.vagas_listar", "vagas.vaga_excluir")),
    Permissao("fichas.gerenciar", "Vagas", "Fichas técnicas e benefícios", ("vagas.fichas_*", "vagas.beneficios_*")),
    Permissao("solicitacoes.triar", "Vagas", "Triar e publicar solicitações de vaga",
              ("solicitacoes_admin.solicitacoes_listar", "solicitacao.triar", "solicitacao.recusar",
               "solicitacao.iniciar_recrutamento", "solicitacao.publicar")),
    Permissao("candidatos.ver", "Candidatos", "Ver candidaturas, currículos e comparativos",
              ("candidaturas.candidato_detalhes", "candidaturas.candidaturas_listar", "candidaturas.candidaturas_exportar",
               "candidaturas.download_cv", "candidaturas.banco_talentos", "candidaturas.candidaturas_travadas", "vagas.vaga_candidatos",
               "vagas.vaga_comparar", "entrevista.candidato_curriculo", "entrevista.candidato_progresso",
               "entrevista.candidato_vista")),
    Permissao("candidatos.decidir", "Candidatos", "Mudar status, recusar, contratar e usar o banco de talentos",
              ("candidaturas.candidato_status", "candidaturas.candidato_selecionar", "candidaturas.candidato_observacoes",
               "candidaturas.banco_talentos_vincular", "candidaturas.reprocessar_candidatura", "candidaturas.candidaturas_recusar*",
               "public.candidato_reprocessar_ia", "candidaturas.candidato_teste_enviar", "entrevista.contratar")),
    Permissao("candidatos.anonimizar", "Candidatos", "Anonimizar candidato (LGPD)", ("candidaturas.candidato_anonimizar",)),
    Permissao("entrevistas.gerenciar", "Entrevistas", "Agenda, etapas e avaliação das entrevistas",
              ("entrevistas_admin.entrevistas_listar", "entrevista.agenda", "entrevista.pipeline", "entrevista.configurar",
               "entrevista.agendar_entrevista_route", "entrevista.reagendar_entrevista_route",
               "entrevista.avancar_etapa_route", "entrevista.iniciar_por_candidato", "entrevista.kanban_mover")),
    Permissao("admissao.gerenciar", "Pessoas", "Admissão digital e formulários", ("admissao.*",)),
    Permissao("colaboradores.gerenciar", "Pessoas", "Cadastro de colaboradores", ("colaborador.*",)),
    Permissao("feedback.gerenciar", "Pessoas", "Ciclos de feedback e resultados",
              ("feedback.ciclo_*", "feedback.ver_resultado")),
    Permissao("pesquisas.gerenciar", "Pessoas", "Criar pesquisas e ver resultados",
              ("pesquisa.editar", "pesquisa.nova", "pesquisa.pergunta_*", "pesquisa.publicar_pesquisa",
               "pesquisa.encerrar_pesquisa", "pesquisa.excluir_pesquisa", "pesquisa.publico_salvar",
               "pesquisa.ver_resultados")),
    # o dashboard é aberto a todos e muda o conteúdo pelo papel; só o relatório de funil é liberável por grupo
    Permissao("relatorios.ver", "Gestão", "Relatórios do funil", ("painel.relatorios",)),
    Permissao("empresa.configurar", "Gestão", "Dados da empresa e plano",
              ("empresas.configurar_empresa", "empresas.consultar_cep", "painel.upgrade")),
)
POR_CHAVE = {p.chave: p for p in CATALOGO}


def chaves_validas(chaves):
    return sorted({c for c in chaves if c in POR_CHAVE})


def permite(chaves, endpoint):
    """True se alguma permissão em `chaves` cobre o endpoint."""
    if not endpoint:
        return False
    return any(fnmatchcase(endpoint, padrao)
               for c in chaves or () if c in POR_CHAVE for padrao in POR_CHAVE[c].endpoints)


def tem(usuario, chave):
    """True se algum grupo do usuário dá a permissão. Para telas que decidem o que mostrar pelo papel."""
    return chave in ((usuario or {}).get("permissoes") or ())


def modulos():
    """Catálogo agrupado por módulo, para a tela."""
    grupos = {}
    for p in CATALOGO:
        grupos.setdefault(p.modulo, []).append(p)
    return grupos
