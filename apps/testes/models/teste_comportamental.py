"""Teste comportamental tipo DISC: 15 perguntas de escolha forçada. O resultado é só informativo para o RH."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from apps.core.conexao_supabase import supabase_insert, supabase_select, supabase_update

VALIDADE_DIAS = 7
PERFIS = {"D": "Dominância", "I": "Influência", "S": "Estabilidade", "C": "Conformidade"}
DESCRICAO = {
    "D": "direto, competitivo, foca em resultado e decide rápido",
    "I": "comunicativo, persuasivo, motiva pessoas e gosta de interagir",
    "S": "paciente, leal, cooperativo e constante",
    "C": "analítico, preciso, segue regras e valoriza a qualidade",
}

# (enunciado, [(perfil, frase), ...]) — a ordem dos perfis varia para a posição não denunciar a resposta
QUESTOES = (
    ("Quando surge um problema no trabalho, eu…", [("D", "assumo o comando e resolvo rápido"), ("I", "reúno o time e busco ideias juntos"), ("S", "mantenho a calma e ajudo todos a seguir"), ("C", "analiso os dados antes de agir")]),
    ("Em uma reunião, costumo…", [("C", "levar números e fatos para embasar"), ("D", "ir direto ao ponto e propor a decisão"), ("I", "animar a conversa e envolver os outros"), ("S", "ouvir com atenção e só falar quando necessário")]),
    ("Diante de uma mudança de planos, eu…", [("S", "prefiro avisar com antecedência e me adaptar com calma"), ("C", "peço os detalhes para entender o impacto"), ("D", "encaro como desafio e já parto para a ação"), ("I", "vejo como oportunidade de tentar algo novo")]),
    ("O que mais me motiva é…", [("I", "reconhecimento e contato com pessoas"), ("S", "estabilidade e um bom ambiente"), ("D", "metas ousadas e autonomia"), ("C", "fazer o trabalho bem feito e sem erros")]),
    ("Quando recebo uma crítica, eu…", [("D", "rebato se achar injusta e sigo em frente"), ("C", "reviso o que fiz para achar o erro"), ("I", "converso para entender e manter a boa relação"), ("S", "guardo, reflito e tento melhorar sem alarde")]),
    ("Ao começar um projeto novo, eu…", [("C", "planejo cada etapa antes de começar"), ("I", "apresento a ideia e conquisto o time"), ("D", "defino o objetivo e dou o primeiro passo"), ("S", "organizo o ritmo para todos acompanharem")]),
    ("As pessoas dizem que sou…", [("S", "calmo e confiável"), ("D", "determinado e objetivo"), ("C", "detalhista e criterioso"), ("I", "simpático e comunicativo")]),
    ("Em um conflito entre colegas, eu…", [("I", "converso com os dois e busco um clima leve"), ("S", "escuto os lados e tento acalmar"), ("C", "levanto os fatos para ver quem tem razão"), ("D", "peço uma decisão rápida para encerrar")]),
    ("Meu ritmo de trabalho é…", [("D", "acelerado, gosto de entregar logo"), ("S", "constante, sem atropelos"), ("I", "variado, rendo mais com troca de ideias"), ("C", "cuidadoso, prefiro revisar antes de entregar")]),
    ("Se tenho que convencer alguém, eu…", [("C", "apresento evidências e comparativos"), ("I", "uso entusiasmo e boas histórias"), ("S", "construo confiança aos poucos"), ("D", "falo com firmeza e mostro o ganho")]),
    ("Sob pressão, eu costumo…", [("S", "me retrair e esperar a poeira baixar"), ("D", "ficar mais exigente e impaciente"), ("C", "me fixar nos detalhes e checar tudo de novo"), ("I", "falar mais e buscar apoio das pessoas")]),
    ("No dia a dia, prefiro um ambiente…", [("I", "dinâmico, com muito contato entre as pessoas"), ("C", "organizado, com regras claras"), ("D", "desafiador, com liberdade para decidir"), ("S", "previsível e harmonioso")]),
    ("Quando preciso decidir algo importante, eu…", [("D", "decido com o que sei e corrijo no caminho"), ("S", "consulto quem será afetado antes"), ("I", "ouço opiniões e confio na intuição"), ("C", "comparo as opções com critérios")]),
    ("Ao delegar uma tarefa, eu…", [("C", "explico o padrão esperado e confiro o resultado"), ("D", "digo o prazo e cobro o resultado"), ("S", "acompanho de perto e ajudo se precisar"), ("I", "motivo a pessoa e deixo à vontade")]),
    ("Meu maior medo no trabalho é…", [("I", "ser ignorado ou não ser ouvido"), ("C", "cometer erros e ser criticado por eles"), ("S", "mudanças bruscas e conflitos"), ("D", "perder o controle da situação")]),
)


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _agora():
    return datetime.now(timezone.utc)


def pontuar(escolhas):
    """escolhas: um índice (0-3) por pergunta. Devolve (letras escolhidas, contagem por perfil) ou None se algo for inválido."""
    if not isinstance(escolhas, (list, tuple)) or len(escolhas) != len(QUESTOES):
        return None
    letras = []
    for (_, opcoes), i in zip(QUESTOES, escolhas):
        if not isinstance(i, int) or isinstance(i, bool) or not 0 <= i < len(opcoes):
            return None
        letras.append(opcoes[i][0])
    return letras, {p: letras.count(p) for p in PERFIS}


def dominantes(resultado):
    """Perfis com a maior pontuação (pode haver empate)."""
    if not resultado:
        return []
    topo = max(resultado.values())
    return [p for p in PERFIS if resultado.get(p) == topo]


def do_candidato(candidatura_id, tenant_id):
    r = supabase_select("testes_comportamentais", filters={"candidatura_id": candidatura_id, "tenant_id": tenant_id}, limit=1).data
    return r[0] if r else None


def criar_ou_renovar(candidatura_id, tenant_id):
    """Cria o teste (ou renova o link de um não respondido). Devolve o token, ou None se já foi respondido."""
    token = secrets.token_urlsafe(32)
    dados = {"token_hash": _hash(token), "expira_em": (_agora() + timedelta(days=VALIDADE_DIAS)).isoformat()}
    existente = do_candidato(candidatura_id, tenant_id)
    if existente:
        if existente["status"] == "respondido":
            return None
        supabase_update("testes_comportamentais", {**dados, "enviado_em": _agora().isoformat()},
                        filters={"id": existente["id"], "tenant_id": tenant_id, "status": "enviado"})
        return token
    try:
        supabase_insert("testes_comportamentais", {**dados, "candidatura_id": candidatura_id, "tenant_id": tenant_id})
    except Exception:  # outra chamada criou ao mesmo tempo (UNIQUE): quem chegou primeiro envia
        return None
    return token


def por_token(token):
    """Teste em aberto (não respondido e dentro do prazo) com os dados para a página pública, ou None."""
    if not token or len(token) > 100:
        return None
    r = supabase_select("testes_comportamentais", filters={"token_hash": _hash(token)}, limit=1).data
    t = r[0] if r else None
    if not t or t["status"] != "enviado" or datetime.fromisoformat(t["expira_em"]) < _agora():
        return None
    return t


def responder(teste, escolhas):
    """Grava as respostas uma única vez. Devolve o resultado, ou None se inválido ou já respondido."""
    pontuado = pontuar(escolhas)
    if not pontuado:
        return None
    letras, resultado = pontuado
    gravou = supabase_update("testes_comportamentais",
                             {"status": "respondido", "respondido_em": _agora().isoformat(), "respostas": letras, "resultado": resultado},
                             filters={"id": teste["id"], "tenant_id": teste["tenant_id"], "status": "enviado"}).data
    return resultado if gravou else None
