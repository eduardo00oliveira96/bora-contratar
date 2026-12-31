import os
import re
import logging
from flask import Blueprint, render_template, request, flash, redirect, url_for, g, abort
from apps.vagas.models.vaga import get_all_vagas_public, get_vaga_public_by_id
from apps.candidaturas.models.candidatura import STATUS_REPROCESSAVEIS, create_candidatura, get_candidatura_by_cpf, reset_candidatura_ai_eval, get_candidatura_by_id
from apps.candidaturas.models.candidato import criar_ou_buscar_candidato
from apps.vagas.models.lista_espera import adicionar_lista_espera
from apps.empresas.models.empresa import get_empresa_by_slug, get_vagas_da_empresa
from apps.candidaturas.services.extrair_texto import extrair_texto_pdf
from apps.vagas.services.obter_dados_vaga import obter_dados_vaga
from apps.candidaturas.services.upload_curriculo import upload_curriculo
from apps.candidaturas.ia.agente_avaliar_cv import avaliar_em_segundo_plano
from apps.core.decorators import role_required
from apps.core.limiter import limiter
from apps.core.validacao import cpf_valido

public_bp = Blueprint('public', __name__)


logger = logging.getLogger(__name__)

def _legal():
    """Identificação nos textos jurídicos. CNPJ e foro vêm do ambiente (LEGAL_CNPJ, LEGAL_FORO): sem eles, o CNPJ some e o foro fica genérico."""
    return {
        "versao": "2026-12-v1", "atualizado": "7 de dezembro de 2026",  # mude os dois ao alterar os textos
        "razao_social": "Bora Contratar Tecnologia LTDA.", "cnpj": os.getenv("LEGAL_CNPJ", ""),
        "foro": os.getenv("LEGAL_FORO", "domicílio da empresa"),
        "dpo": "dpo@boracontratar.com.br", "contato": "contato@boracontratar.com.br",
    }


@public_bp.route('/privacidade')
def privacidade():
    return render_template('public/privacidade.html', legal=_legal())


@public_bp.route('/termos')
def termos():
    return render_template('public/termos.html', legal=_legal())

@public_bp.route('/')
def index():
    return render_template('public/landing.html')

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")


@public_bp.route('/lista-de-espera', methods=['POST'])
@limiter.limit("5 per minute; 20 per hour")
def lista_espera():
    # Campo isca: bots preenchem, pessoas não veem. Responde "ok" sem salvar.
    if request.form.get('website'):
        return redirect(url_for('public.index', lista='ok') + '#lista-espera')

    email = request.form.get('email', '').strip()
    nome = request.form.get('nome', '').strip()[:120]
    empresa = request.form.get('empresa', '').strip()[:120]

    if not email or len(email) > 254 or not _EMAIL_RE.match(email):
        return redirect(url_for('public.index', lista='invalido') + '#lista-espera')
    if not request.form.get('aceito_termos'):
        return redirect(url_for('public.index', lista='termos') + '#lista-espera')

    resultado = adicionar_lista_espera(email, nome, empresa)
    status = {'ok': 'ok', 'duplicado': 'duplicado'}.get(resultado, 'erro')
    return redirect(url_for('public.index', lista=status) + '#lista-espera')


@public_bp.route('/vagas')
def listar_vagas():
    vagas = get_all_vagas_public()
    return render_template('public/vagas.html', vagas=vagas)

@public_bp.route('/empresa/<slug>')
def pagina_carreira(slug):
    empresa = get_empresa_by_slug(slug)
    if not empresa or not empresa.get("ativo"):
        abort(404)
    vagas = get_vagas_da_empresa(empresa["tenant_id"])
    return render_template('public/carreira.html', empresa=empresa, vagas=vagas)

@public_bp.route('/vaga/<uuid:id>')
def vaga_detalhes(id):
    vaga = get_vaga_public_by_id(str(id))
    if not vaga:
        flash("Vaga não encontrada.", "error")
        return redirect(url_for('public.index'))

    from apps.empresas.models.empresa import get_empresa_by_tenant_id
    empresa = get_empresa_by_tenant_id(vaga["tenant_id"])

    from apps.vagas.models.beneficio import get_beneficios_da_vaga
    beneficios = [b["nome"] for b in get_beneficios_da_vaga(vaga["id"])]
    ref = request.args.get('ref')
    return render_template('public/vaga.html', vaga=vaga, beneficios=beneficios, empresa=empresa, ref=ref)

@public_bp.route('/vaga/<uuid:id>/apply', methods=['POST'])
@limiter.limit("5 per minute; 30 per hour")
def vaga_apply(id):
    vaga = get_vaga_public_by_id(str(id))
    if not vaga:
        flash("Vaga não encontrada.", "error")
        return redirect(url_for('public.index'))

    nome = request.form.get('nome')
    cpf = request.form.get('cpf')
    telefone = request.form.get('telefone')
    email = request.form.get('email')
    curriculo = request.files.get('curriculo')
    aceito_termos = request.form.get('aceito_termos')

    if not aceito_termos:
        flash("Você precisa aceitar a Política de Privacidade para se candidatar.", "warning")
        return redirect(url_for('public.vaga_detalhes', id=id))

    if not cpf_valido(cpf):
        flash("CPF inválido. Confira o número digitado.", "warning")
        return redirect(url_for('public.vaga_detalhes', id=id))

    if not (nome and telefone and email):
        flash("Preencha todos os campos obrigatórios.", "warning")
        return redirect(url_for('public.vaga_detalhes', id=id))

    if not curriculo or curriculo.filename == '':
        flash("Nenhum currículo selecionado.", "warning")
        return redirect(url_for('public.vaga_detalhes', id=id))

    # Sempre no formato 000.000.000-00, o mesmo que o formulário envia, para achar o cadastro existente
    d = "".join(c for c in cpf if c.isdigit())
    cpf = f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}"

    tenant_id = vaga["tenant_id"]
    # Sem login não dá para provar que quem digita é o dono do CPF: não se altera candidatura existente
    existente = get_candidatura_by_cpf(cpf, str(id), tenant_id=tenant_id)
    if existente and existente.get('vaga_id') == str(id):
        flash("Já existe uma candidatura com este CPF para esta vaga.", "warning")
        return redirect(url_for('public.vaga_detalhes', id=id))

    try:
        texto_extraido = ""
        curriculo_path = upload_curriculo(curriculo)
        if not curriculo_path:
            flash("Não foi possível enviar o currículo. Use um arquivo PDF de até 10 MB.", "warning")
            return redirect(url_for('public.vaga_detalhes', id=id))
        curriculo.seek(0)
        texto_extraido = extrair_texto_pdf(curriculo.read())  # direto da memória, sem arquivo temporário

        candidato_id = criar_ou_buscar_candidato({
            "nome": nome, "cpf": cpf,
            "telefone": telefone, "email": email
        }, tenant_id=tenant_id)

        candidatura_data = {
            "vaga_id": str(id),
            "candidato_id": candidato_id,
            "resumo": texto_extraido,
            "link_curriculo": curriculo_path or "",
        }

        candidatura_id = create_candidatura(candidatura_data, tenant_id=tenant_id)
        flash("Candidatura enviada com sucesso! Boa sorte!", "success")

        # Sem texto (PDF escaneado) também passa por aqui: a candidatura vira "Erro na Avaliação" e o RH vê o motivo
        vaga_info = obter_dados_vaga(str(id), tenant_id=tenant_id)
        avaliar_em_segundo_plano(texto_extraido, vaga_info, candidatura_id, tenant_id)

    except Exception as e:
        logger.error(f"Erro ao processar candidatura: {e}", exc_info=True)
        flash("Ocorreu um erro ao processar sua candidatura. Tente novamente.", "error")

    return redirect(url_for('public.vaga_detalhes', id=id))


@public_bp.route('/candidatura/<uuid:id>/reprocessar-ia', methods=['POST'])
@role_required('admin', 'rh', 'superadmin')
def candidato_reprocessar_ia(id):
    candidatura = get_candidatura_by_id(str(id))
    if not candidatura:
        flash("Candidatura não encontrada.", "error")
        return redirect(url_for('painel.dashboard'))

    if candidatura.get("status") not in STATUS_REPROCESSAVEIS:
        flash("Esta candidatura já está em andamento e não pode ser reprocessada.", "warning")
        return redirect(url_for('candidaturas.candidato_detalhes', id=id))

    resumo = candidatura.get("resumo", "")
    vaga_id = candidatura.get("vaga_id")

    if not resumo or not resumo.strip():
        flash("Não há texto extraído do currículo para reprocessar. O candidato precisa reenviar o currículo.", "warning")
        return redirect(url_for('candidaturas.candidato_detalhes', id=id))

    if not vaga_id:
        flash("Candidatura sem vaga associada.", "error")
        return redirect(url_for('candidaturas.candidato_detalhes', id=id))

    tenant_id = g.usuario.get("tenant_id")
    reset_candidatura_ai_eval(str(id), tenant_id=tenant_id)

    vaga_info = obter_dados_vaga(vaga_id, tenant_id=tenant_id)
    avaliar_em_segundo_plano(resumo, vaga_info, str(id), tenant_id)

    flash("Reprocessamento da análise por IA iniciado em segundo plano.", "info")
    return redirect(url_for('candidaturas.candidato_detalhes', id=id))
