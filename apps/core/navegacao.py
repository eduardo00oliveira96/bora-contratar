"""Menu lateral do painel admin, definido como dados.

Cada item declara quais papéis o veem e quais endpoints o deixam "ativo",
em vez de comparar pedaços do nome do endpoint dentro do template.
"""
from dataclasses import dataclass

from apps.core.permissoes import permite

GESTAO = ("admin", "rh", "superadmin")
TODOS = ("admin", "rh", "superadmin", "gestor", "aprovador")
ADMINS = ("admin", "superadmin")


@dataclass(frozen=True)
class Item:
    rotulo: str
    icone: str                       # classe FontAwesome, ex.: "fa-solid fa-briefcase"
    endpoint: str | None = None      # None em grupos (só abrem o submenu)
    papeis: tuple = TODOS
    casa: tuple = ()                 # outros endpoints que mantêm este item ativo
    filhos: tuple = ()
    badge: str | None = None         # "notificacoes" | texto fixo iniciado em "="

    def corresponde(self, endpoint):
        if endpoint is None:
            return False
        if endpoint == self.endpoint or endpoint in self.casa:
            return True
        return any(f.corresponde(endpoint) for f in self.filhos)


@dataclass(frozen=True)
class Secao:
    titulo: str | None
    itens: tuple


MENU = (
    Secao(None, (
        Item("Dashboard", "fa-solid fa-gauge-high", "painel.dashboard", GESTAO),
        Item("Relatórios", "fa-solid fa-chart-line", "painel.relatorios", GESTAO),
        Item("Minhas solicitações", "fa-solid fa-list-check", "painel.dashboard", ("gestor",),
             casa=("solicitacao.detalhes", "solicitacao.ajustar")),
        Item("Aprovações pendentes", "fa-solid fa-clipboard-check", "painel.dashboard", ("aprovador",),
             casa=("solicitacao.detalhes",)),
    )),
    Secao("Recrutamento", (
        Item("Vagas", "fa-solid fa-briefcase", papeis=GESTAO, filhos=(
            Item("Todas as vagas", "fa-solid fa-list-ul", "vagas.vagas_listar", GESTAO,
                 casa=("vagas.vaga_editar", "vagas.vaga_candidatos", "vagas.vaga_comparar")),
            Item("Nova vaga", "fa-solid fa-circle-plus", "vagas.vaga_nova", GESTAO),
        )),
        Item("Candidaturas", "fa-solid fa-id-card", "candidaturas.candidaturas_listar", GESTAO,
             casa=("candidaturas.candidato_detalhes", "candidaturas.candidaturas_travadas")),
        Item("Admissões", "fa-solid fa-file-signature", "admissao.listar", GESTAO, casa=("admissao.detalhe",)),
        Item("Banco de talentos", "fa-solid fa-star", "candidaturas.banco_talentos", GESTAO),
        Item("Entrevistas", "fa-solid fa-comments", "entrevistas_admin.entrevistas_listar", GESTAO,
             casa=("entrevista.pipeline", "entrevista.candidato_progresso",
                   "entrevista.candidato_vista", "entrevista.candidato_curriculo")),
        Item("Agenda", "fa-solid fa-calendar-days", "entrevista.agenda", GESTAO),
        Item("Fichas técnicas", "fa-solid fa-file-lines", papeis=GESTAO, filhos=(
            Item("Fichas", "fa-solid fa-list-ul", "vagas.fichas_listar", GESTAO,
                 casa=("vagas.fichas_nova", "vagas.fichas_editar")),
            Item("Benefícios", "fa-solid fa-gift", "vagas.beneficios_listar", GESTAO,
                 casa=("vagas.beneficios_novo", "vagas.beneficios_editar")),
            Item("Formulários de admissão", "fa-solid fa-folder-open", "admissao.modelos_listar", GESTAO,
                 casa=("admissao.modelos_novo", "admissao.modelos_editar")),
        )),
    )),
    Secao("Pessoas", (
        Item("Colaboradores", "fa-solid fa-users", "colaborador.listar", GESTAO,
             casa=("colaborador.novo", "colaborador.detalhe")),
        Item("Meu time", "fa-solid fa-people-group", "colaborador.listar", ("gestor",),
             casa=("colaborador.detalhe",)),
        Item("Mural", "fa-solid fa-bullhorn", "espaco.inicio", (*GESTAO, "gestor"), casa=("mural.novo", "mural.editar")),
        Item("Reuniões 1:1", "fa-solid fa-comments", "reuniao.listar_reunioes", (*GESTAO, "gestor"),
             casa=("reuniao.nova", "reuniao.detalhe")),
        Item("PDI", "fa-solid fa-seedling", "pdi.listar_pdis", (*GESTAO, "gestor"), casa=("pdi.novo", "pdi.detalhe")),
        Item("Feedback", "fa-solid fa-star-half-stroke", "feedback.inicio", (*GESTAO, "gestor"),
             casa=("feedback.ciclo_novo", "feedback.ciclo_detalhe", "feedback.avaliar", "feedback.ver_resultado")),
        Item("Pesquisas", "fa-solid fa-square-poll-horizontal", "pesquisa.inicio", (*GESTAO, "gestor"),
             casa=("pesquisa.nova", "pesquisa.editar", "pesquisa.ver_resultados", "pesquisa.responder_pesquisa")),
    )),
    Secao(None, (
        Item("Meu espaço", "fa-solid fa-house-user", "espaco.inicio", ("colaborador",),
             casa=("mural.novo", "mural.editar")),
        Item("Meus 1:1", "fa-solid fa-comments", "reuniao.listar_reunioes", ("colaborador",),
             casa=("reuniao.detalhe",)),
        Item("Meu PDI", "fa-solid fa-seedling", "pdi.listar_pdis", ("colaborador",), casa=("pdi.detalhe",)),
        Item("Meu feedback", "fa-solid fa-star-half-stroke", "feedback.inicio", ("colaborador",),
             casa=("feedback.avaliar", "feedback.ver_resultado")),
        Item("Pesquisas", "fa-solid fa-square-poll-horizontal", "pesquisa.inicio", ("colaborador",),
             casa=("pesquisa.responder_pesquisa",)),
    )),
    Secao("Solicitações", (
        Item("Nova solicitação", "fa-solid fa-pen-to-square", "solicitacao.nova",
             ("admin", "rh", "superadmin", "gestor")),
        Item("Solicitações", "fa-solid fa-inbox", "solicitacoes_admin.solicitacoes_listar", GESTAO,
             casa=("solicitacao.detalhes", "solicitacao.ajustar", "solicitacao.triar")),
        Item("Notificações", "fa-solid fa-bell", "notificacao.listar", TODOS, badge="notificacoes"),
    )),
    Secao("Administração", (
        Item("Usuários", "fa-solid fa-user-gear", "auth.gerenciar_usuarios", ADMINS),
        Item("Grupos", "fa-solid fa-users-gear", "grupo.listar", ADMINS, casa=("grupo.novo", "grupo.editar")),
        Item("Minha empresa", "fa-solid fa-building", "empresas.configurar_empresa", ADMINS),
        Item("Plano", "fa-solid fa-crown", "painel.upgrade", ADMINS, badge="=Freemium"),
    )),
)

PAPEIS_ROTULO = {
    "superadmin": "Super Admin", "admin": "Admin", "rh": "RH",
    "gestor": "Gestor", "aprovador": "Aprovador", "colaborador": "Colaborador",
}


def _visivel(item, papel, permissoes):
    # o papel mostra o item; as permissões de grupo somam (o item aparece se leva a uma tela liberada)
    if papel in item.papeis:
        return True
    return permite(permissoes, item.endpoint) or any(_visivel(f, papel, permissoes) for f in item.filhos)


def _item_para_dict(item, papel, endpoint, permissoes=()):
    filhos = [_item_para_dict(f, papel, endpoint, permissoes) for f in item.filhos if _visivel(f, papel, permissoes)]
    ativo = item.corresponde(endpoint)
    return {
        "rotulo": item.rotulo,
        "icone": item.icone,
        "endpoint": item.endpoint,
        "ativo": ativo,
        "aberto": bool(filhos) and ativo,   # grupo abre sozinho se um filho está ativo
        "badge": item.badge,
        "filhos": filhos,
        "id": item.rotulo.lower().replace(" ", "-"),
    }


def montar_menu(papel, endpoint, permissoes=()):
    """Menu já filtrado pelo papel, com item ativo e a página atual (para o breadcrumb)."""
    secoes, atual = [], None
    for secao in MENU:
        itens = [_item_para_dict(i, papel, endpoint, permissoes) for i in secao.itens if _visivel(i, papel, permissoes)]
        if not itens:
            continue
        secoes.append({"titulo": secao.titulo, "itens": itens})
        if atual is None:
            for it in itens:
                folha = next((f for f in it["filhos"] if f["ativo"]), None)
                if folha:
                    atual = {"secao": secao.titulo, "titulo": folha["rotulo"]}
                    break
                if it["ativo"] and not it["filhos"]:
                    atual = {"secao": secao.titulo, "titulo": it["rotulo"]}
                    break
    return {"secoes": secoes, "atual": atual}
