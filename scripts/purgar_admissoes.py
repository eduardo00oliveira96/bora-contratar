"""Rotina diária (agendador do servidor): apaga admissões vencidas e arquivos órfãos do bucket.
Use: python scripts/purgar_admissoes.py"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from dotenv import load_dotenv
load_dotenv(os.path.join(BASE_DIR, ".env"))

from apps.admissao.models.admissao import purgar_vencidas, varrer_orfaos

print(f"Admissões apagadas: {purgar_vencidas()} | arquivos órfãos apagados: {varrer_orfaos()}")
