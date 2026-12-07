import logging
import os
import threading
from flask import g, session, has_request_context
from supabase import create_client, Client

logger = logging.getLogger(__name__)

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

_local = threading.local()  # um cliente por thread: o HTTP/2 compartilhado entre threads derruba conexões sob carga
_tenant_id_padrao_cache = None

def get_supabase_client() -> Client:
    if not hasattr(_local, "client"):
        _local.client = create_client(SUPABASE_URL, SUPABASE_KEY)
    return _local.client

TENANT_SLUG_PADRAO = "bora-contratar"

def get_tenant_id() -> str:
    """Retorna o tenant_id do usuário autenticado na sessão atual.

    Fora de um contexto de requisição autenticada (ex.: scripts, tarefas em
    background), cai de volta para o tenant padrão fixo por slug.
    """
    if has_request_context():
        usuario = getattr(g, "usuario", None) or session.get("user")
        if usuario and usuario.get("tenant_id"):
            return usuario["tenant_id"]

    return _get_tenant_id_padrao()

def _get_tenant_id_padrao() -> str:
    global _tenant_id_padrao_cache
    if _tenant_id_padrao_cache is not None:
        return _tenant_id_padrao_cache

    client = get_supabase_client()
    try:
        result = client.table("tenants").select("id").eq("slug", TENANT_SLUG_PADRAO).limit(1).execute()
        if result.data:
            _tenant_id_padrao_cache = result.data[0]["id"]
            return _tenant_id_padrao_cache
    except Exception as e:
        logger.error("Erro ao buscar tenant_id no Supabase: %s", e)
    return None

def _apply_filters(query, filters: dict = None, in_filters: dict = None):
    if filters:
        for key, value in filters.items():
            query = query.eq(key, value)
    if in_filters:
        for key, values in in_filters.items():
            query = query.in_(key, values)
    return query

def supabase_select(table: str, columns: str = "*", filters: dict = None, in_filters: dict = None,
                     order_by: str = None, ascending: bool = False, limit: int = None, count: str = None):
    client = get_supabase_client()
    query = client.table(table).select(columns, count=count) if count else client.table(table).select(columns)
    query = _apply_filters(query, filters, in_filters)
    if order_by:
        query = query.order(order_by, desc=not ascending)
    if limit is not None:
        query = query.limit(limit)
    return query.execute()

PAGE_SIZE = 1000  # limite de linhas por resposta do PostgREST/Supabase

def supabase_select_all(table: str, columns: str = "*", filters: dict = None, in_filters: dict = None,
                        order_by: str = None, ascending: bool = False) -> list:
    """Como supabase_select, mas lê todas as páginas.

    O Supabase corta cada resposta em 1000 linhas; sem paginar, totais e listas
    ficam silenciosamente incompletos quando a tabela passa disso.
    """
    client = get_supabase_client()
    rows, start = [], 0
    while True:
        query = _apply_filters(client.table(table).select(columns), filters, in_filters)
        if order_by:
            query = query.order(order_by, desc=not ascending)
        batch = query.range(start, start + PAGE_SIZE - 1).execute().data or []
        rows.extend(batch)
        if len(batch) < PAGE_SIZE:
            return rows
        start += PAGE_SIZE

def select_tenant(table: str, filters: dict = None, **kwargs) -> list:
    """Linhas do tenant atual (aceita os mesmos argumentos de supabase_select). Sem tenant, devolve []."""
    tenant_id = get_tenant_id()
    if not tenant_id:
        return []
    return supabase_select(table, filters={**(filters or {}), "tenant_id": tenant_id}, **kwargs).data or []

def update_tenant(table: str, data: dict, filters: dict = None):
    """Atualiza só linhas do tenant atual. Sem tenant, não faz nada."""
    tenant_id = get_tenant_id()
    if tenant_id:
        supabase_update(table, data, filters={**(filters or {}), "tenant_id": tenant_id})

def delete_tenant(table: str, filters: dict = None):
    """Apaga só linhas do tenant atual. Sem tenant, não faz nada."""
    tenant_id = get_tenant_id()
    if tenant_id:
        supabase_delete(table, filters={**(filters or {}), "tenant_id": tenant_id})

def supabase_insert(table: str, data: dict):
    client = get_supabase_client()
    return client.table(table).insert(data).execute()

def supabase_update(table: str, data: dict, filters: dict = None, in_filters: dict = None):
    client = get_supabase_client()
    query = client.table(table).update(data)
    query = _apply_filters(query, filters, in_filters)
    return query.execute()

def supabase_delete(table: str, filters: dict = None, in_filters: dict = None):
    client = get_supabase_client()
    query = client.table(table).delete()
    query = _apply_filters(query, filters, in_filters)
    return query.execute()
