import glob
import re

from app import montar_csp

TEMPLATES = glob.glob("templates/**/*.html", recursive=True) + glob.glob("apps/*/templates/**/*.html", recursive=True)


def test_style_src_sem_unsafe_inline_e_com_nonce():
    csp = montar_csp("abc")
    estilo = next(d for d in csp.split("; ") if d.startswith("style-src"))
    assert "'unsafe-inline'" not in estilo and "'nonce-abc'" in estilo
    assert "cdn.tailwindcss.com" not in csp


def test_templates_sem_style_inline():
    # style="" inline é bloqueado pela CSP: use classes do Tailwind ou data-w="NN" (largura em %)
    ruins = [p for p in TEMPLATES
             if re.search(r'<\w[^>]*\sstyle="', open(p, encoding="utf-8").read())]
    assert not ruins, ruins


def test_style_tags_tem_nonce():
    sem = [p for p in TEMPLATES
           if re.search(r"<style(?![^>]*nonce=)", open(p, encoding="utf-8").read())]
    assert not sem, sem
