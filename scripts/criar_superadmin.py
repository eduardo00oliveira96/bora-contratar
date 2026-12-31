"""
Cria o Superadmin do sistema Bora Contratar.
Use: python scripts/criar_superadmin.py
"""

import os
import sys
import getpass
import requests

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from dotenv import load_dotenv
load_dotenv(os.path.join(BASE_DIR, ".env"))

from apps.core.conexao_supabase import get_supabase_client, TENANT_SLUG_PADRAO

SUPABASE_URL = os.getenv("SUPABASE_URL", "http://localhost:8000")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

EMAIL = os.getenv("SUPERADMIN_EMAIL") or input("Email do superadmin: ").strip()
PASSWORD = os.getenv("SUPERADMIN_PASSWORD") or getpass.getpass("Senha do superadmin: ")


def main():
    client = get_supabase_client()

    tenants = client.table("tenants").select("id").eq("slug", TENANT_SLUG_PADRAO).execute()
    if tenants.data:
        tenant_id = tenants.data[0]["id"]
        print(f"Tenant encontrado: {tenant_id}")
    else:
        result = client.table("tenants").insert({
            "nome": "Bora Contratar",
            "slug": TENANT_SLUG_PADRAO,
        }).execute()
        tenant_id = result.data[0]["id"]
        print(f"Tenant criado: {tenant_id}")

    existing = client.table("usuarios").select("id").eq("email", EMAIL).limit(1).execute()
    if existing.data:
        print(f"Superadmin já existe: {existing.data[0]['id']}")
        return

    # API admin (exige service_role): cria o usuário já confirmado, ou
    # atualiza senha/confirmação se ele já existir no Auth.
    admin_headers = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
    }
    base = f"{SUPABASE_URL}/auth/v1/admin/users"

    auth_user_id = None
    page = 1
    while auth_user_id is None:
        lst = requests.get(base, params={"page": page, "per_page": 100}, headers=admin_headers)
        if lst.status_code != 200:
            print(f"Erro ao listar usuários auth: {lst.status_code} {lst.text}")
            return
        users = lst.json().get("users", [])
        for u in users:
            if (u.get("email") or "").lower() == EMAIL.lower():
                auth_user_id = u["id"]
                break
        if len(users) < 100:
            break
        page += 1

    payload = {"email": EMAIL, "password": PASSWORD, "email_confirm": True}
    if auth_user_id:
        print(f"Usuário auth já existe ({auth_user_id}); atualizando senha e confirmando e-mail...")
        resp = requests.put(f"{base}/{auth_user_id}", json=payload, headers=admin_headers)
    else:
        print(f"Criando usuário auth para {EMAIL}...")
        resp = requests.post(base, json=payload, headers=admin_headers)

    if resp.status_code not in (200, 201, 204):
        print(f"Erro ao criar/atualizar auth user: {resp.status_code} {resp.text}")
        return

    auth_user_id = auth_user_id or resp.json()["id"]
    print(f"Auth user pronto: {auth_user_id}")

    client.table("usuarios").insert({
        "tenant_id": tenant_id,
        "auth_user_id": auth_user_id,
        "nome": "Superadmin Bora Contratar",
        "email": EMAIL,
        "papel": "superadmin",
    }).execute()

    print("\nSuperadmin criado com sucesso!")
    print(f"  Email: {EMAIL}")
    print("  Papel: superadmin")


if __name__ == "__main__":
    main()
