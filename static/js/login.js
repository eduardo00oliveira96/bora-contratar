/* Login: saudação, senha visível, aviso de Caps Lock, estado de envio e prévia animada do painel. */
(function () {
  "use strict";
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function initForm() {
    var h = new Date().getHours();
    $("#lgSaudacao").textContent = h < 5 ? "Boa noite" : h < 12 ? "Bom dia" : h < 18 ? "Boa tarde" : "Boa noite";

    var pass = $("#password"), eye = $("#lgEye"), caps = $("#lgCaps");
    eye.addEventListener("click", function () {
      var show = pass.type === "password";
      pass.type = show ? "text" : "password";
      eye.setAttribute("aria-pressed", String(show));
      eye.setAttribute("aria-label", show ? "Ocultar senha" : "Mostrar senha");
      $("i", eye).className = show ? "fa-regular fa-eye-slash" : "fa-regular fa-eye";
      pass.focus();
    });
    ["keydown", "keyup"].forEach(function (ev) {
      pass.addEventListener(ev, function (e) { if (e.getModifierState) caps.hidden = !e.getModifierState("CapsLock"); });
    });
    pass.addEventListener("blur", function () { caps.hidden = true; });

    var form = $("#lgForm"), btn = $("#lgSubmit");
    form.addEventListener("submit", function () {
      if (btn.classList.contains("is-busy")) return;
      btn.classList.add("is-busy");
      $(".lg-submit__txt", btn).textContent = "Entrando...";
      setTimeout(function () { btn.disabled = true; }, 0); // depois de o envio começar: evita duplo clique
    });
    // Ao voltar pelo histórico, o botão não pode ficar travado
    window.addEventListener("pageshow", function () {
      btn.disabled = false; btn.classList.remove("is-busy"); $(".lg-submit__txt", btn).textContent = "Entrar";
    });
  }

  function initMotion() {
    if (!window.gsap) return;
    var root = $(".lg");
    root.classList.add("js");
    var ins = $$(".lg-in");

    if (reduce) { gsap.to(ins, { autoAlpha: 1, y: 0, duration: 0.3 }); return; }

    gsap.to(ins, { autoAlpha: 1, y: 0, duration: 0.8, ease: "power3.out", stagger: 0.07, delay: 0.1 });
    gsap.from(".lg-preview", { y: 40, scale: 0.96, autoAlpha: 0, duration: 1.1, ease: "power3.out", delay: 0.2 });
    gsap.from(".lg-float--card", { x: -30, autoAlpha: 0, duration: 0.9, ease: "power3.out", delay: 0.7 });
    gsap.from(".lg-float--mail", { y: -24, autoAlpha: 0, duration: 0.9, ease: "power3.out", delay: 0.9 });

    // Prévia: os currículos se embaralham numa pilha e se ordenam de novo, em loop
    var board = $("#lgBoard");
    var stage = $(".lg-stage");
    if (board && getComputedStyle(stage).display !== "none") {
      var cards = $$(".lp-cv", board), n = cards.length;
      var scores = $$(".lp-score", board), heads = $$(".lp-lane__head", board), read = $("#lgRead");
      var rank = cards.map(function (c) { var s = +$(".lp-score", c).textContent; return cards.filter(function (o) { return +$(".lp-score", o).textContent > s; }).length; });
      var rnd = function (i, k) { var x = Math.sin(i * 12.9898 + k * 78.233) * 43758.5453; return x - Math.floor(x) - 0.5; };
      var dx = function (i, t) { return board.offsetWidth / 2 - (t.offsetLeft + t.offsetWidth / 2) + rnd(i, 1) * board.offsetWidth * 0.35; };
      var dy = function (i, t) { return board.offsetHeight / 2 - (t.offsetTop + t.offsetHeight / 2) + rnd(i, 2) * 60; };
      var count = { v: n };

      var tl = gsap.timeline({ repeat: -1, repeatDelay: 2.2, delay: 2.4, repeatRefresh: false });
      tl.to(scores, { autoAlpha: 0, duration: 0.25 }, 0)
        .to(heads, { autoAlpha: 0.25, duration: 0.3 }, 0)
        .to(count, { v: 0, duration: 0.4, onUpdate: function () { read.textContent = Math.round(count.v); } }, 0)
        .to(cards, { x: dx, y: dy, rotation: function (i) { return rnd(i, 3) * 30; }, duration: 0.8, ease: "power3.inOut", stagger: 0.03 }, 0.1)
        .to(cards, { x: 0, y: 0, rotation: 0, duration: 0.8, ease: "power3.inOut", stagger: function (i) { return rank[i] * 0.06; } }, 1.9)
        .to(count, { v: n, duration: 0.9, ease: "none", onUpdate: function () { read.textContent = Math.round(count.v); } }, 1.9)
        .to(scores, { autoAlpha: 1, duration: 0.3, stagger: function (i) { return rank[i] * 0.06; } }, 2.3)
        .to(heads, { autoAlpha: 1, duration: 0.3 }, 2.4);
      // Medidas mudam com a janela: recomeça limpo
      var t;
      window.addEventListener("resize", function () { clearTimeout(t); t = setTimeout(function () { tl.invalidate().restart(); }, 200); });
    }

    // O ponteiro move o palco em camadas
    if (window.matchMedia("(hover: hover) and (pointer: fine)").matches) {
      var planes = $$("[data-depth]").map(function (n) {
        return { d: +n.getAttribute("data-depth"), x: gsap.quickTo(n, "x", { duration: 0.9, ease: "power3" }), y: gsap.quickTo(n, "y", { duration: 0.9, ease: "power3" }) };
      });
      window.addEventListener("pointermove", function (e) {
        var nx = e.clientX / innerWidth - 0.5, ny = e.clientY / innerHeight - 0.5;
        planes.forEach(function (p) { p.x(nx * 30 * p.d); p.y(ny * 20 * p.d); });
      }, { passive: true });
    }
  }

  function boot() { initForm(); initMotion(); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
