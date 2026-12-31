from datetime import datetime, timedelta, timezone

from apps.core.conexao_supabase import get_tenant_id, supabase_select_all

# Candidatos que passaram da triagem e foram para entrevistas (ou além). Quem foi reprovado
# depois de entrevistar volta a "Reprovado" no banco e não entra aqui: o funil subestima essa etapa.
ETAPA_ENTREVISTAS = ("Aprovado_Entrevistas", "Contratado")
PERIODOS = {"30": 30, "90": 90, "365": 365, "todos": None}


def _data(valor):
    return datetime.fromisoformat(valor.replace("Z", "+00:00")) if valor else None


def _pct(parte, total):
    return round(parte / total * 100, 1) if total else 0


def calcular_funil(vagas, candidaturas):
    """Funil geral e tabela por vaga, a partir das linhas já filtradas pelo período."""
    nota_ok = [c for c in candidaturas if c.get("nota") is not None]
    entrev = [c for c in candidaturas if c.get("status") in ETAPA_ENTREVISTAS]
    contrat = [c for c in candidaturas if c.get("status") == "Contratado"]
    total = len(candidaturas)
    etapas = [("Candidaturas recebidas", total), ("Avaliadas pela IA", len(nota_ok)),
              ("Chegaram às entrevistas", len(entrev)), ("Contratadas", len(contrat))]
    funil = [{"rotulo": r, "qtd": q, "pct": _pct(q, total)} for r, q in etapas]

    por_vaga = {}
    for c in candidaturas:
        por_vaga.setdefault(c["vaga_id"], []).append(c)
    linhas, dias_contratar = [], []
    for v in vagas:
        cs = por_vaga.get(v["id"], [])
        if not cs:
            continue
        notas = [float(c["nota"]) for c in cs if c.get("nota") is not None]
        dias = None
        if v.get("candidatura_contratada_id") and v.get("data_conclusao"):
            dias = max((_data(v["data_conclusao"]) - _data(v["created_at"])).days, 0)
            dias_contratar.append(dias)
        linhas.append({
            "titulo": v["titulo"], "id": v["id"], "candidaturas": len(cs),
            "entrevistas": sum(1 for c in cs if c.get("status") in ETAPA_ENTREVISTAS),
            "contratados": sum(1 for c in cs if c.get("status") == "Contratado"),
            "nota_media": round(sum(notas) / len(notas), 1) if notas else None,
            "dias_contratar": dias,
        })
    linhas.sort(key=lambda x: x["candidaturas"], reverse=True)
    return {
        "funil": funil, "vagas": linhas,
        "tempo_medio": round(sum(dias_contratar) / len(dias_contratar)) if dias_contratar else None,
        "reprovados": sum(1 for c in candidaturas if c.get("status") == "Reprovado"),
        "banco_talentos": sum(1 for c in candidaturas if c.get("status") == "Banco_Talentos"),
    }


def get_funil(periodo="90"):
    tenant_id = get_tenant_id()
    if not tenant_id:
        return calcular_funil([], [])
    filtros = {"tenant_id": tenant_id}
    vagas = supabase_select_all(
        "vagas", columns="id,titulo,created_at,data_conclusao,candidatura_contratada_id", filters=filtros)
    cands = supabase_select_all(
        "candidaturas", columns="id,vaga_id,status,nota,created_at", filters=filtros)
    dias = PERIODOS.get(periodo)
    if dias:
        corte = datetime.now(timezone.utc) - timedelta(days=dias)
        cands = [c for c in cands if _data(c["created_at"]) >= corte]
    return calcular_funil(vagas, cands)
