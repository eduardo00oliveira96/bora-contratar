"""Envio do link do teste comportamental ao candidato (e-mail automático ou manual; WhatsApp por link wa.me)."""
import html
import logging
import os
import re
from urllib.parse import quote

from flask import has_request_context, request

from apps.candidaturas.models.candidatura import get_candidatura_by_id
from apps.empresas.models.empresa import get_empresa_by_tenant_id
from apps.testes.models.teste_comportamental import VALIDADE_DIAS, criar_ou_renovar
from apps.core.email_service import enviar_email

logger = logging.getLogger(__name__)


def _link(token):
    """APP_BASE_URL fixa o domínio do link; sem ela, só dá para montar numa requisição (usa o host da própria requisição)."""
    base = os.getenv("APP_BASE_URL", "").rstrip("/")
    if not base and has_request_context():
        base = request.host_url.rstrip("/")
    return f"{base}/teste/{token}" if base else None


def _mensagem(nome, vaga, empresa):
    return (f"Olá, {nome}! Você avançou no processo seletivo para {vaga} na {empresa}. "
            f"O próximo passo é um teste de perfil comportamental, rápido (uns 5 minutos). O link vale por {VALIDADE_DIAS} dias.")


def _corpo(nome, texto, link):
    return (f'<!DOCTYPE html><html><body style="font-family:Arial,sans-serif;background:#f4f4f4;padding:20px"><div style="max-width:560px;margin:auto;'
            f'background:#fff;border-radius:8px;padding:28px"><h2 style="margin:0 0 12px;color:#222">Olá, {html.escape(nome)}</h2>'
            f'<p style="color:#444;line-height:1.6">{html.escape(texto)}</p>'
            f'<p style="margin:20px 0"><a href="{html.escape(link, quote=True)}" style="background:#c2410c;color:#fff;padding:12px 22px;border-radius:8px;'
            f'text-decoration:none;font-weight:bold;display:inline-block">Fazer o teste</a></p>'
            f'<p style="color:#666;font-size:13px">Se o botão não abrir, copie este endereço no navegador:<br>{html.escape(link)}</p></div></body></html>')


def _telefone_wa(telefone):
    digitos = re.sub(r"\D", "", telefone or "")
    if not digitos:
        return None
    return digitos if digitos.startswith("55") and len(digitos) >= 12 else "55" + digitos


def enviar_teste(candidatura_id, tenant_id, por_email=True):
    """Gera (ou renova) o link e envia por e-mail. Devolve (ok, mensagem, link_whatsapp).

    link_whatsapp é o wa.me com a mensagem pronta, para o RH abrir e enviar. Nada é enviado antes de o link existir.
    """
    cand = get_candidatura_by_id(candidatura_id, tenant_id)
    if not cand:
        return False, "Candidatura não encontrada.", None
    token = criar_ou_renovar(str(candidatura_id), tenant_id)
    if not token:
        return False, "O candidato já respondeu o teste ou o envio já está em andamento.", None
    link = _link(token)
    if not link:
        return False, "Defina APP_BASE_URL no servidor para enviar o link fora de uma requisição.", None
    nome = (cand.get("nome") or "candidato").split(" ")[0]
    vaga = cand.get("titulo_vaga") or "a vaga"
    empresa = (get_empresa_by_tenant_id(tenant_id) or {}).get("nome") or "nossa empresa"
    texto = _mensagem(nome, vaga, empresa)
    avisos = []
    if por_email and cand.get("email"):
        enviar_email(cand["email"], f"Próximo passo: teste de perfil — {vaga}", _corpo(nome, texto, link))
        avisos.append("e-mail enviado")
    tel = _telefone_wa(cand.get("telefone"))
    wa = f"https://wa.me/{tel}?text=" + quote(f"{texto} {link}", safe="") if tel else None
    if not avisos and not wa:
        return False, "O candidato não tem e-mail nem telefone cadastrados.", None
    return True, ", ".join(avisos) or "link gerado", wa


def disparar_automatico(candidatura_id, tenant_id):
    """Chamado quando a IA indica entrevistar. Só age se a empresa ligou o modo automático; nunca derruba a avaliação."""
    try:
        empresa = get_empresa_by_tenant_id(tenant_id) or {}
        if empresa.get("teste_comportamental") != "automatico":
            return
        ok, msg, _ = enviar_teste(candidatura_id, tenant_id)
        logger.info("Teste comportamental automático da candidatura %s: %s (%s)", candidatura_id, "enviado" if ok else "não enviado", msg)
    except Exception:
        logger.exception("Falha ao enviar o teste comportamental da candidatura %s", candidatura_id)
