/* Minha empresa: confere o CEP e sugere rua, bairro, cidade e UF oficiais (consulta feita pelo servidor). */
(function () {
  "use strict";
  var cep = document.getElementById("cep"), box = document.getElementById("cepSugestao");
  if (!cep || !box) return;
  var campos = { logradouro: "logradouro", bairro: "bairro", cidade: "cidade", estado: "estado" };
  var rotulos = { logradouro: "Rua", bairro: "Bairro", cidade: "Cidade", estado: "UF" };
  var ultimo = "";
  var norm = function (s) { return (s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").trim(); };

  function mostrar(html, ok) {
    box.innerHTML = "";
    var d = document.createElement("div");
    d.className = "rounded-xl border px-4 py-3 text-sm " + (ok ? "border-emerald-300 bg-emerald-50 text-emerald-900 dark:border-emerald-800 dark:bg-emerald-900/20 dark:text-emerald-200"
                                                              : "border-amber-300 bg-amber-50 text-amber-900 dark:border-amber-800 dark:bg-amber-900/20 dark:text-amber-200");
    d.appendChild(html);
    box.appendChild(d);
  }
  function texto(t) { var s = document.createElement("span"); s.textContent = t; return s; }

  function sugerir(d) {
    var difere = Object.keys(campos).filter(function (k) {
      var atual = document.getElementById(campos[k]).value;
      return d[k] && norm(atual) !== norm(d[k]);
    });
    var frag = document.createElement("div");
    frag.appendChild(texto("Endereço oficial deste CEP: " + [d.logradouro, d.bairro, d.cidade + " - " + d.estado].filter(Boolean).join(", ") + ". "));
    if (!difere.length) { frag.appendChild(texto("Confere com o que você preencheu.")); return mostrar(frag, true); }
    frag.appendChild(texto("Diferenças: " + difere.map(function (k) { return rotulos[k]; }).join(", ") + ". "));
    var b = document.createElement("button");
    b.type = "button"; b.className = "ml-1 underline font-semibold"; b.textContent = "Usar este endereço";
    b.addEventListener("click", function () {
      difere.forEach(function (k) { document.getElementById(campos[k]).value = d[k]; });
      mostrar(texto("Endereço atualizado. Confira o número e o complemento."), true);
    });
    frag.appendChild(b);
    mostrar(frag, false);
  }

  function consultar() {
    var digitos = cep.value.replace(/\D/g, "");
    if (digitos.length !== 8 || digitos === ultimo) { if (digitos.length !== 8) { box.innerHTML = ""; ultimo = ""; } return; }
    ultimo = digitos;
    fetch(box.dataset.url.replace("00000000", digitos), { headers: { Accept: "application/json" }, credentials: "same-origin" })
      .then(function (r) { return r.json().then(function (j) { return { s: r.status, j: j }; }); })
      .then(function (x) {
        if (x.s === 200) return sugerir(x.j);
        mostrar(texto(x.s === 404 ? "CEP não encontrado. Confira os dígitos." : "Não foi possível consultar o CEP agora. Preencha o endereço à mão."), false);
      })
      .catch(function () { mostrar(texto("Não foi possível consultar o CEP agora. Preencha o endereço à mão."), false); });
  }
  cep.addEventListener("input", consultar);
  cep.addEventListener("blur", consultar);
  consultar();
})();
