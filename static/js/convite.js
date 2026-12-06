/* Criar acesso: mostrar/ocultar senha, regras ao vivo, força e conferência. O servidor valida de novo. */
(function () {
  "use strict";
  var form = document.querySelector("[data-convite]");
  if (!form) return;
  var senha = form.querySelector("#senha"), conf = form.querySelector("#confirmar"), enviar = form.querySelector("[data-enviar]");
  var meter = form.querySelector("[data-meter]"), forca = form.querySelector("[data-forca]"), casa = form.querySelector("[data-casa]");
  var regras = {
    tamanho: function (s) { return s.length >= 8; },
    maiuscula: function (s) { return /[A-Z]/.test(s); },
    minuscula: function (s) { return /[a-z]/.test(s); },
    numero: function (s) { return /\d/.test(s); },
    especial: function (s) { return /[!@#$%^&*(),.?":{}|<>_\-]/.test(s); }
  };
  var rotulos = ["", "Muito fraca", "Fraca", "Razoável", "Boa", "Forte"];

  Array.prototype.forEach.call(form.querySelectorAll("[data-olho]"), function (b) {
    b.addEventListener("click", function () {
      var campo = form.querySelector("#" + b.dataset.olho), ver = campo.type === "password";
      campo.type = ver ? "text" : "password";
      b.setAttribute("aria-pressed", ver ? "true" : "false");
      b.setAttribute("aria-label", ver ? "Ocultar senha" : "Mostrar senha");
      b.firstElementChild.className = ver ? "fa-regular fa-eye-slash" : "fa-regular fa-eye";
    });
  });

  function atualizar() {
    var v = senha.value, ok = 0, todas = true;
    Object.keys(regras).forEach(function (k) {
      var passou = regras[k](v), li = form.querySelector('[data-regra="' + k + '"]');
      li.dataset.ok = passou ? "1" : "0";
      li.firstElementChild.className = passou ? "fa-solid fa-circle-check" : "fa-regular fa-circle";
      if (passou) ok++; else todas = false;
    });
    meter.dataset.n = v ? ok : 0;
    forca.textContent = v ? rotulos[ok] : "";
    var igual = conf.value !== "" && conf.value === v;
    casa.dataset.ok = conf.value === "" ? "" : (igual ? "1" : "0");
    casa.lastElementChild.textContent = conf.value === "" ? "Repita a senha para confirmar" : (igual ? "As senhas são iguais" : "As senhas ainda não são iguais");
    casa.firstElementChild.className = igual ? "fa-solid fa-circle-check" : (conf.value === "" ? "fa-regular fa-circle" : "fa-solid fa-circle-xmark");
    conf.setAttribute("aria-invalid", conf.value !== "" && !igual ? "true" : "false");
    enviar.disabled = !(todas && igual);
  }
  senha.addEventListener("input", atualizar);
  conf.addEventListener("input", atualizar);
  form.addEventListener("submit", function () { enviar.disabled = true; enviar.firstElementChild.textContent = "Criando acesso…"; });
  atualizar();
})();
