/* Portal do candidato: filtro de vagas, máscaras, envio de currículo e estado de envio. */
(function () {
  "use strict";
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var MAX_MB = 10;

  /* ---------- Filtro da lista de vagas ---------- */
  function initFilters() {
    var box = $("[data-filters]"), list = $("[data-jobs]");
    if (!box || !list) return;
    var none = $("[data-none]");
    var norm = function (s) { return (s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, ""); };
    function apply() {
      var q = norm(($('[data-f="q"]', box) || {}).value);
      var local = ($('[data-f="local"]', box) || {}).value || "";
      var contrato = ($('[data-f="contrato"]', box) || {}).value || "";
      var shown = 0;
      $$("li", list).forEach(function (li) {
        var ok = (!q || norm(li.dataset.q).indexOf(q) !== -1) &&
                 (!local || li.dataset.local === local) &&
                 (!contrato || li.dataset.contrato === contrato);
        li.hidden = !ok;
        if (ok) shown++;
      });
      if (none) none.hidden = shown > 0;
    }
    box.addEventListener("input", apply);
    box.addEventListener("change", apply);
  }

  /* ---------- Máscaras ---------- */
  function maskCpf(v) {
    v = v.replace(/\D/g, "").slice(0, 11);
    return v.replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d{1,2})$/, "$1-$2");
  }
  function maskPhone(v) {
    v = v.replace(/\D/g, "").slice(0, 11);
    if (v.length > 10) return v.replace(/^(\d{2})(\d{5})(\d{0,4})$/, "($1) $2-$3");
    if (v.length > 6) return v.replace(/^(\d{2})(\d{4})(\d{0,4})$/, "($1) $2-$3");
    if (v.length > 2) return v.replace(/^(\d{2})(\d+)$/, "($1) $2");
    return v.length ? "(" + v : v;
  }
  function initMasks() {
    $$("[data-mask]").forEach(function (inp) {
      var fn = inp.dataset.mask === "cpf" ? maskCpf : maskPhone;
      inp.addEventListener("input", function () { inp.value = fn(inp.value); });
    });
  }

  /* ---------- Currículo: escolher ou arrastar ---------- */
  function initDrop() {
    var input = $("#curriculo"), drop = $("[data-drop]");
    if (!input || !drop) return;
    var txt = $("[data-drop-txt]", drop), hint = $("[data-drop-hint]", drop), icon = $("i", drop);
    var original = txt.innerHTML;

    function show() {
      var f = input.files && input.files[0];
      drop.classList.remove("has-file", "has-error");
      input.setCustomValidity("");
      if (!f) { txt.innerHTML = original; hint.textContent = "PDF, até " + MAX_MB + " MB"; icon.className = "fa-regular fa-file-pdf"; return; }
      var isPdf = f.type === "application/pdf" || /\.pdf$/i.test(f.name);
      var mb = f.size / 1048576;
      txt.textContent = f.name;
      if (!isPdf || mb > MAX_MB) {
        var msg = !isPdf ? "O arquivo precisa ser PDF." : "O arquivo passa de " + MAX_MB + " MB.";
        drop.classList.add("has-error"); hint.textContent = msg; icon.className = "fa-solid fa-circle-exclamation";
        input.setCustomValidity(msg);
      } else {
        drop.classList.add("has-file"); icon.className = "fa-solid fa-circle-check";
        hint.textContent = (mb < 1 ? Math.max(1, Math.round(f.size / 1024)) + " KB" : mb.toFixed(1).replace(".", ",") + " MB") + " · clique para trocar";
      }
    }
    input.addEventListener("change", show);
    ["dragenter", "dragover"].forEach(function (ev) {
      drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.add("is-over"); });
    });
    ["dragleave", "drop"].forEach(function (ev) {
      drop.addEventListener(ev, function () { drop.classList.remove("is-over"); });
    });
    drop.addEventListener("drop", function (e) {
      e.preventDefault();
      if (!e.dataTransfer || !e.dataTransfer.files.length) return;
      try {
        var dt = new DataTransfer(); dt.items.add(e.dataTransfer.files[0]);
        input.files = dt.files;
      } catch (err) { return; }
      show();
    });
    show();
  }

  /* ---------- Envio ---------- */
  function initSubmit() {
    var form = $("#candForm"), btn = $("#candSubmit");
    if (!form) return;
    form.addEventListener("submit", function (e) {
      var tel = $("#telefone_visual").value.replace(/\D/g, "");
      $("#telefone").value = tel ? "+55" + tel : "";
      if (!form.checkValidity()) { e.preventDefault(); form.reportValidity(); return; }
      btn.classList.add("is-busy");
      $("span", btn).textContent = "Enviando currículo";
      setTimeout(function () { btn.disabled = true; }, 0); // depois de o envio começar: evita envio duplo
    });
    window.addEventListener("pageshow", function () {
      btn.disabled = false; btn.classList.remove("is-busy"); $("span", btn).textContent = "Enviar candidatura";
    });
  }

  /* ---------- Botão fixo no celular some quando o formulário aparece ---------- */
  function initMobileCta() {
    var cta = $("[data-mobile-cta]"), target = $("#candidatura");
    if (!cta || !target || !("IntersectionObserver" in window)) return;
    new IntersectionObserver(function (es) {
      cta.classList.toggle("is-hidden", es[0].isIntersecting);
    }, { threshold: 0.05 }).observe(target);
  }

  function boot() { initFilters(); initMasks(); initDrop(); initSubmit(); initMobileCta(); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
