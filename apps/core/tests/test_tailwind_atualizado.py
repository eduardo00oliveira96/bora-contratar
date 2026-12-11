import os
import shutil
import subprocess
import tempfile

import pytest


@pytest.mark.skipif(not os.path.isdir("node_modules/tailwindcss"), reason="npm install não rodou")
def test_tailwind_css_commitado_esta_atualizado():
    # esqueceu de rodar `npm run css` depois de criar/trocar classes: elas não existiriam em produção
    saida = os.path.join(tempfile.mkdtemp(), "tw.css")
    subprocess.run("npx --no-install tailwindcss -c tailwind.config.js -i static/css/tailwind.src.css -o " + saida + " --minify",
                   shell=True, check=True, capture_output=True)
    novo = open(saida, "rb").read().replace(b"\r\n", b"\n")
    atual = open("static/css/tailwind.css", "rb").read().replace(b"\r\n", b"\n")
    shutil.rmtree(os.path.dirname(saida))
    assert novo == atual, "rode `npm run css` e commite static/css/tailwind.css"
