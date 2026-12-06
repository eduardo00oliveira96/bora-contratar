/* Transforma <textarea data-rich> em editor de texto rico (Quill).
   O <textarea> continua sendo o campo enviado no formulário (com HTML).
   Se o Quill não carregar (CDN fora do ar), o textarea simples continua funcionando. */
(function () {
  "use strict";

  var TOOLBAR = [
    ["bold", "italic", "underline"],
    [{ header: 2 }, { header: 3 }],
    [{ list: "ordered" }, { list: "bullet" }],
    ["link", "clean"]
  ];
  var FORMATS = ["bold", "italic", "underline", "header", "list", "link"];

  function escapar(t) {
    return t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  // Valor salvo antes do editor existir é texto puro: cada linha vira um parágrafo.
  function paraHtml(valor) {
    if (!valor) return "";
    if (/<\/?[a-z][^>]*>/i.test(valor)) return valor;
    return valor.replace(/\r\n/g, "\n").split("\n").map(function (l) {
      return "<p>" + (escapar(l) || "<br>") + "</p>";
    }).join("");
  }

  function iniciar(area) {
    var exigido = area.hasAttribute("required");
    area.removeAttribute("required"); // campo escondido não pode bloquear o envio
    area.classList.add("hidden");

    var caixa = document.createElement("div");
    caixa.className = "rich-editor";
    var alvo = document.createElement("div");
    caixa.appendChild(alvo);
    area.parentNode.insertBefore(caixa, area.nextSibling);

    var erro = document.createElement("p");
    erro.className = "rich-error hidden";
    erro.setAttribute("role", "alert");
    erro.textContent = "Preencha este campo.";
    caixa.parentNode.insertBefore(erro, caixa.nextSibling);

    var q = new Quill(alvo, {
      theme: "snow",
      modules: { toolbar: TOOLBAR },
      formats: FORMATS,
      placeholder: area.getAttribute("data-placeholder") || ""
    });
    q.setContents(q.clipboard.convert({ html: paraHtml(area.value) }), "silent");

    function vazio() { return q.getText().trim().length === 0; }
    function sincronizar() {
      // O Quill troca espaços por &nbsp;, o que impede a quebra de linha do texto exibido
      area.value = vazio() ? "" : q.getSemanticHTML().replace(/&nbsp;/g, " ");
      if (!vazio()) { caixa.classList.remove("has-error"); erro.classList.add("hidden"); }
    }
    q.on("text-change", sincronizar);
    sincronizar();

    // O rótulo do campo passa o foco ao editor
    if (area.id) {
      var rot = document.querySelector('label[for="' + area.id + '"]');
      if (rot) rot.addEventListener("click", function (e) { e.preventDefault(); q.focus(); });
    }

    var form = area.form;
    if (form) form.addEventListener("submit", function (e) {
      sincronizar();
      if (exigido && vazio()) {
        e.preventDefault();
        caixa.classList.add("has-error");
        erro.classList.remove("hidden");
        q.focus();
        caixa.scrollIntoView({ block: "center", behavior: "smooth" });
      }
    });
  }

  function boot() {
    if (typeof Quill === "undefined") return; // mantém o textarea simples
    document.querySelectorAll("textarea[data-rich]").forEach(iniciar);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
