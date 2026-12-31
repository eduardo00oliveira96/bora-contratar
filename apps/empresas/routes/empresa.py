from flask import Blueprint
from apps.core.decorators import proteger_blueprint
import logging
from flask import render_template, request, flash, redirect, url_for, g
from apps.core.validacao import url_http, cor_hex, uf as uf_valida, cep as cep_valido
from apps.empresas.services.geocodificar import geocodificar
from apps.empresas.services.cep import buscar_cep
import requests as _requests
from apps.empresas.models.empresa import get_empresa_by_tenant_id, atualizar_empresa, endereco_linha, get_setores_disponiveis, get_portes_disponiveis
from apps.empresas.services.upload_imagem import upload_imagem_empresa



logger = logging.getLogger(__name__)

empresas_bp = Blueprint('empresas', __name__, url_prefix='/admin')
proteger_blueprint(empresas_bp, 'admin', 'superadmin')


@empresas_bp.route('/empresa/cep/<cep>')
def consultar_cep(cep):
    """Endereço oficial de um CEP, para a tela da empresa sugerir rua, bairro, cidade e UF."""
    try:
        dados = buscar_cep(cep)
    except _requests.RequestException:
        return {"erro": "servico"}, 503
    return (dados, 200) if dados else ({"erro": "nao_encontrado"}, 404)


def _sem_acento(texto):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", (texto or "").casefold()) if unicodedata.category(c) != "Mn").strip()


@empresas_bp.route('/empresa/config', methods=['GET', 'POST'])
def configurar_empresa():
    tenant_id = g.usuario.get("tenant_id")
    if not tenant_id:
        flash("Erro: Tenant ID não encontrado para o seu usuário.", "danger")
        return redirect(url_for('painel.dashboard'))
    
    if request.method == 'POST':
        data = {
            "nome": request.form.get('nome'),
            "descricao_curta": request.form.get('descricao_curta'),
            "descricao_completa": request.form.get('descricao_completa'),
            "setor": request.form.get('setor'),
            "porte": request.form.get('porte'),
            "cidade": (request.form.get('cidade') or '').strip()[:100] or None,
            "logradouro": (request.form.get('logradouro') or '').strip()[:150] or None,
            "numero": (request.form.get('numero') or '').strip()[:20] or None,
            "complemento": (request.form.get('complemento') or '').strip()[:80] or None,
            "bairro": (request.form.get('bairro') or '').strip()[:80] or None,
            "ativo": request.form.get('ativo') == 'on'
        }
        # UF e CEP: formato válido ou vazio (vazio apaga); valor inválido não altera o que já estava salvo
        for campo, valido, dica in (("estado", uf_valida, "use a sigla, como SP"), ("cep", cep_valido, "use 8 dígitos")):
            bruto = (request.form.get(campo) or '').strip()
            if not bruto:
                data[campo] = None
            elif valido(bruto):
                data[campo] = valido(bruto)
            else:
                flash(f"O campo '{campo}' é inválido e não foi alterado ({dica}).", "warning")
        # Links e cores vão para href e CSS da página pública: só valores de formato seguro são gravados
        for campo, valido in (("website", url_http), ("linkedin", url_http),
                              ("cor_primaria", cor_hex), ("cor_secundaria", cor_hex)):
            bruto = (request.form.get(campo) or '').strip()
            if not bruto:
                data[campo] = None
            elif valido(bruto):
                data[campo] = bruto
            else:
                flash(f"O campo '{campo.replace('_', ' ')}' é inválido e não foi alterado "
                      "(links: comece com http:// ou https://; cores: #RRGGBB).", "warning")

        # Coordenadas para o filtro "Perto de mim": só recalcula se o endereço mudou (ou se ainda não há coordenadas)
        atual = get_empresa_by_tenant_id(tenant_id) or {}
        novo = {**atual, **data}
        # Confere o endereço com o CEP: avisa se a cidade/UF não bate e usa o nome oficial da rua na busca no mapa
        oficial = None
        if novo.get("cep"):
            try:
                oficial = buscar_cep(novo["cep"])
            except _requests.RequestException:
                oficial = None
            if novo.get("cep") and oficial is None and "cep" in data:
                flash("Não encontramos esse CEP. Confira os dígitos.", "warning")
            elif oficial and (_sem_acento(oficial["cidade"]) != _sem_acento(novo.get("cidade"))
                              or (oficial["estado"] or "").upper() != (novo.get("estado") or "").upper()):
                flash(f"Esse CEP é de {oficial['cidade']} - {oficial['estado']}, mas a cidade informada é "
                      f"{novo.get('cidade') or '(vazia)'} - {novo.get('estado') or '(vazia)'}. Confira o endereço.", "warning")
                oficial = None
        para_mapa = novo  # o que vai à busca no mapa; o endereço gravado continua como o admin digitou
        if oficial and oficial["logradouro"]:
            para_mapa = {**novo, "logradouro": oficial["logradouro"]}
        linha = endereco_linha(novo)
        if linha != atual.get("endereco_linha", "") or (linha and atual.get("lat") is None):
            if not linha:
                data["lat"] = data["lng"] = None
            else:
                lat, lng, precisao = geocodificar(para_mapa)
                data["lat"], data["lng"] = lat, lng
                if precisao in ("rua", "cep"):
                    flash("Achamos a " + ("rua" if precisao == "rua" else "região do CEP") + " no mapa, mas não o número exato: "
                          "a distância será calculada a partir dela.", "info")
                elif precisao == "cidade":
                    flash("Não achamos a rua nem o CEP no mapa: a distância será calculada pelo centro da cidade. "
                          "Confira se a rua e o CEP estão escritos como nos Correios.", "warning")
                elif not precisao:
                    flash("Não foi possível localizar o endereço no mapa. Confira rua, cidade e UF; "
                          "até lá, a empresa não aparece no filtro por distância.", "warning")

        modo_teste = request.form.get('teste_comportamental')
        if modo_teste in ('desligado', 'manual', 'automatico') and modo_teste != atual.get('teste_comportamental', 'desligado'):
            data["teste_comportamental"] = modo_teste  # só envia a coluna quando muda (antes da migração 037 ela não existe)

        logger.info(f"Tentando atualizar empresa para tenant {tenant_id}")
        
        logo = request.files.get('logo')
        if logo and logo.filename:
            logo_url = upload_imagem_empresa(logo, pasta="logos")
            if logo_url:
                data["logo_url"] = logo_url
                logger.info(f"Novo logo enviado: {logo_url}")
            else:
                flash("O logo não foi enviado: use uma imagem PNG, JPG ou WEBP de até 5 MB.", "warning")
                
        banner = request.files.get('banner')
        if banner and banner.filename:
            banner_url = upload_imagem_empresa(banner, pasta="banners")
            if banner_url:
                data["banner_url"] = banner_url
                logger.info(f"Novo banner enviado: {banner_url}")
            else:
                flash("O banner não foi enviado: use uma imagem PNG, JPG ou WEBP de até 5 MB.", "warning")
        
        try:
            atualizar_empresa(tenant_id, data)
            flash("Configurações da empresa atualizadas com sucesso!", "success")
        except Exception as e:
            logger.error(f"Erro ao atualizar empresa: {e}", exc_info=True)
            flash("Erro ao salvar as configurações. Tente novamente.", "error")
        
        return redirect(url_for('empresas.configurar_empresa'))

    empresa = get_empresa_by_tenant_id(tenant_id)
    setores = get_setores_disponiveis()
    portes = get_portes_disponiveis()
    return render_template('admin/config_empresa.html', empresa=empresa, setores=setores, portes=portes)
