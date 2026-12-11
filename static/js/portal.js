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
    var none = $("[data-none]"), msg = $("[data-near-msg]"), pos = null;
    var itens = $$("li", list);
    itens.forEach(function (li, i) { li.dataset.ord = i; });
    function km(a, b) { // distância em linha reta (haversine)
      var r = Math.PI / 180, dLat = (b.lat - a.lat) * r, dLng = (b.lng - a.lng) * r;
      var h = Math.sin(dLat / 2) * Math.sin(dLat / 2) + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(dLng / 2) * Math.sin(dLng / 2);
      return 6371 * 2 * Math.asin(Math.sqrt(h));
    }
    var norm = function (s) { return (s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, ""); };
    function apply() {
      var q = norm(($('[data-f="q"]', box) || {}).value);
      var local = ($('[data-f="local"]', box) || {}).value || "";
      var contrato = ($('[data-f="contrato"]', box) || {}).value || "";
      var cidade = ($('[data-f="cidade"]', box) || {}).value || "";
      var remoto = ($('[data-f="remoto"]', box) || {}).checked;
      var raio = Number(($('[data-f="raio"]', box) || {}).value) || 50;
      var caixa = $("[data-remoto-box]", box); if (caixa) caixa.hidden = !(cidade || pos);
      var raioBox = $("[data-raio-box]", box); if (raioBox) raioBox.hidden = !pos;
      var semCoord = 0;
      try { if ($('[data-f="cidade"]', box)) localStorage.setItem("pt-cidade", cidade); } catch (e) { /* modo privado */ }
      var shown = 0;
      var ehRemoto = function (li) { return norm(li.dataset.local) === "remoto"; };
      itens.forEach(function (li) {
        var d = null, ok;
        if (pos && li.dataset.lat) d = km(pos, { lat: Number(li.dataset.lat), lng: Number(li.dataset.lng) });
        li._d = d;
        ok = (!q || norm(li.dataset.q).indexOf(q) !== -1) &&
             (!local || li.dataset.local === local) &&
             (!contrato || li.dataset.contrato === contrato) &&
             (!cidade || li.dataset.cidade === cidade || (remoto && ehRemoto(li))) &&
             (!pos || (d !== null && d <= raio) || (remoto && ehRemoto(li)));
        if (pos && d === null && !ehRemoto(li)) semCoord++;
        li.hidden = !ok;
        var etiqueta = $(".pt-job__km", li);
        if (etiqueta) etiqueta.remove();
        if (ok && d !== null) {
          var s = document.createElement("span"); s.className = "pt-job__km";
          s.textContent = "a " + (d < 1 ? "menos de 1" : Math.round(d)) + " km";
          $(".pt-job__meta", li).appendChild(s);
        }
        if (ok) shown++;
      });
      // com a localização ativa, as mais próximas vêm primeiro; sem ela, volta a ordem original
      itens.slice().sort(function (a, b) {
        if (!pos) return a.dataset.ord - b.dataset.ord;
        var da = a._d === null ? Infinity : a._d, db = b._d === null ? Infinity : b._d;
        return da - db || a.dataset.ord - b.dataset.ord;
      }).forEach(function (li) { list.appendChild(li); });
      if (none) none.hidden = shown > 0;
      if (msg) {
        msg.hidden = !pos;
        if (pos) msg.textContent = "Mostrando vagas a até " + raio + " km de você, da mais perto para a mais longe. Sua localização fica só no seu navegador."
          + (semCoord ? " " + semCoord + " vaga(s) de empresas sem localização no mapa não entram neste filtro." : "");
      }
    }
    box.addEventListener("input", apply);
    box.addEventListener("change", apply);
    var perto = $("[data-near]", box);
    if (perto) perto.addEventListener("click", function () {
      if (pos) { pos = null; perto.setAttribute("aria-pressed", "false"); perto.classList.remove("is-on"); apply(); return; }
      if (!navigator.geolocation) { if (msg) { msg.hidden = false; msg.textContent = "Seu navegador não oferece localização. Escolha uma cidade no filtro."; } return; }
      perto.disabled = true;
      navigator.geolocation.getCurrentPosition(function (p) {
        pos = { lat: p.coords.latitude, lng: p.coords.longitude };
        perto.disabled = false; perto.setAttribute("aria-pressed", "true"); perto.classList.add("is-on"); apply();
      }, function () {
        perto.disabled = false;
        if (msg) { msg.hidden = false; msg.textContent = "Não foi possível obter sua localização (permissão negada?). Escolha uma cidade no filtro."; }
      }, { timeout: 10000, maximumAge: 300000 });
    });
    // lembra a cidade escolhida na última visita (só se ela ainda existir na lista)
    var selCidade = $('[data-f="cidade"]', box);
    if (selCidade) {
      try {
        var salva = localStorage.getItem("pt-cidade");
        if (salva && $$("option", selCidade).some(function (o) { return o.value === salva; })) { selCidade.value = salva; apply(); }
      } catch (e) { /* sem localStorage */ }
    }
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

  /* ---------- Candidatura em passos ---------- */
  function initWizard() {
    var form = $("#candForm");
    if (!form) return;
    var steps = $$("[data-step]", form), dots = $$("[data-dot]", form), nav = $("[data-nav]", form);
    var live = $("[data-step-live]", form), nomes = ["Currículo", "Seus dados", "Conferir e enviar"];
    var atual = 0;
    form.classList.add("is-wizard"); nav.hidden = false;
    function campos(i) { return $$("input", steps[i]); }
    function resumo() {
      $$("[data-sum]", form).forEach(function (el) {
        var k = el.dataset.sum;
        el.textContent = k === "curriculo" ? (($("#curriculo").files[0] || {}).name || "—") : ($("#" + k).value || "—");
      });
    }
    function ir(i, foco) {
      atual = i;
      steps.forEach(function (s, n) { s.classList.toggle("is-current", n === i); });
      dots.forEach(function (d, n) { d.classList.toggle("is-current", n === i); d.classList.toggle("is-done", n < i); if (n === i) d.setAttribute("aria-current", "step"); else d.removeAttribute("aria-current"); });
      nav.classList.toggle("is-first", i === 0); nav.classList.toggle("is-last", i === steps.length - 1);
      if (i === steps.length - 1) resumo();
      live.textContent = "Passo " + (i + 1) + " de " + steps.length + ": " + nomes[i];
      if (foco) { var f = campos(i)[0]; if (f && f.type !== "file") f.focus(); }
    }
    function valido(i) {
      var ok = true;
      campos(i).some(function (c) { if (!c.checkValidity()) { c.reportValidity(); ok = false; return true; } return false; });
      return ok;
    }
    $("[data-next]", form).addEventListener("click", function () { if (valido(atual)) ir(atual + 1, true); });
    $("[data-prev]", form).addEventListener("click", function () { ir(atual - 1, true); });
    form.addEventListener("keydown", function (e) { // Enter no meio do caminho avança em vez de enviar
      if (e.key === "Enter" && atual < steps.length - 1 && e.target.tagName === "INPUT" && e.target.type !== "file") {
        e.preventDefault(); if (valido(atual)) ir(atual + 1, true);
      }
    });
    // se o envio falhar na validação, mostra o passo do primeiro campo inválido
    form.addEventListener("submit", function (e) {
      var i = steps.findIndex(function (s, n) { return campos(n).some(function (c) { return !c.checkValidity(); }); });
      if (i !== -1 && i !== atual) { e.preventDefault(); ir(i, false); form.reportValidity(); }
    }, true);
    ir(0, false);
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

  function boot() { initFilters(); initMasks(); initDrop(); initWizard(); initSubmit(); initMobileCta(); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
