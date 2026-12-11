/* Navegação AJAX com skeleton (estilo Turbo Drive), para o sistema todo.
 * - Clique em link / envio de formulário do mesmo site: busca a página por fetch e troca só o <body>, sem recarregar.
 * - Durante a busca de um link, a área principal mostra um skeleton; nos formulários, ela fica esmaecida + barra de progresso.
 * - Estilos do <head> são trocados junto; se os scripts do <head> diferem (<meta name="head-sig">), ou em qualquer falha,
 *   cai no carregamento normal do navegador.
 * - Scripts do <body> são reexecutados com o nonce da página atual; ouvintes que eles puseram em document/window
 *   são removidos antes da próxima troca, para não acumular.
 * Opt-out: data-no-ajax no link ou no formulário. */
(function () {
  "use strict";

  /* ---------- Ações declarativas (a CSP bloqueia onclick/onchange inline) ----------
   * data-call="função" [data-args='["a", "@this", "@value"]']  chama window[função] ao clicar
   * data-onchange="função" [data-args]                          idem, ao mudar o valor
   * data-show="id" / data-hide="id"                             tira/põe a classe "hidden" do elemento
   * data-overlay="função" / data-overlay-hide                   clique no próprio fundo (não nos filhos): chama a função / esconde
   * data-alert="texto"                                          avisa e cancela o clique (botão desativado de propósito)
   * data-back                                                   volta no histórico
   * Fica fora da navegação AJAX: usa o addEventListener original, então a troca de página não o remove. */
  var ouvirOriginal = EventTarget.prototype.addEventListener;
  function argsDe(el) {
    var l; try { l = JSON.parse(el.getAttribute("data-args") || "[]"); } catch (e) { l = []; }
    return l.map(function (a) { return a === "@this" ? el : a === "@value" ? el.value : a; });
  }
  function chamar(nome, el) {
    var f = nome.split(".").reduce(function (o, k) { return o && o[k]; }, window);
    if (typeof f === "function") f.apply(el, argsDe(el)); else console.error("data-call: função não encontrada:", nome);
  }
  function porId(id) { return document.getElementById(id); }
  ouvirOriginal.call(document, "click", function (e) {
    var el = e.target.closest && e.target.closest("[data-call],[data-show],[data-hide],[data-back],[data-alert],[data-overlay],[data-overlay-hide]");
    if (!el) return;
    if (el.hasAttribute("data-overlay") || el.hasAttribute("data-overlay-hide")) {
      if (e.target !== el) return;
      if (el.hasAttribute("data-overlay-hide")) el.classList.add("hidden"); else chamar(el.getAttribute("data-overlay"), el);
      return;
    }
    if (el.hasAttribute("data-alert")) { e.preventDefault(); window.alert(el.getAttribute("data-alert")); return; }
    if (el.hasAttribute("data-back")) { history.back(); return; }
    if (el.hasAttribute("data-show") && porId(el.getAttribute("data-show"))) porId(el.getAttribute("data-show")).classList.remove("hidden");
    if (el.hasAttribute("data-hide") && porId(el.getAttribute("data-hide"))) porId(el.getAttribute("data-hide")).classList.add("hidden");
    if (el.hasAttribute("data-call")) chamar(el.getAttribute("data-call"), el);
  });
  ouvirOriginal.call(document, "change", function (e) {
    var el = e.target.closest && e.target.closest("[data-onchange]");
    if (el) chamar(el.getAttribute("data-onchange"), el);
  });
  // formulário com data-loading="texto": desativa o botão e mostra o texto enquanto envia
  ouvirOriginal.call(document, "submit", function (e) {
    var f = e.target, b = f.hasAttribute && f.hasAttribute("data-loading") && f.querySelector("button[type=submit],button:not([type])");
    if (b && !e.defaultPrevented) { b.disabled = true; b.innerHTML = '<i class="fa-solid fa-spinner fa-spin mr-2" aria-hidden="true"></i> ' + f.getAttribute("data-loading"); }
  });

  if (window.__ajaxNav || !window.fetch || !window.DOMParser || !history.pushState) return;
  window.__ajaxNav = true;

  var me = document.currentScript;
  var submitNativo = HTMLFormElement.prototype.submit;
  // form.submit() não dispara o evento "submit"; com requestSubmit() o envio passa por aqui (e valida os campos)
  HTMLFormElement.prototype.submit = function () { if (this.hasAttribute("data-no-ajax")) submitNativo.call(this); else this.requestSubmit(); };
  var swapping = false, queue = [], recorded = [], ctl = null, bar = null, barTimer = null;
  var nonceEl = null;
  var carregados = {}; // scripts de outra origem (CDN) já carregados: não carregar de novo

  /* ---------- ouvintes de document/window: registrar para poder limpar, e rodar DOMContentLoaded/load tardios ---------- */
  function envolver(alvo) {
    var orig = alvo.addEventListener;
    alvo.addEventListener = function (tipo, fn, opts) {
      var cs = document.currentScript;
      var tardio = (tipo === "DOMContentLoaded" || tipo === "load") && document.readyState === "complete" && typeof fn === "function";
      if (tardio) { // depois do carregamento, esses eventos não disparam mais: o script da página nova espera por eles
        queue.push(function () { fn.call(alvo, new Event(tipo)); });
        if (!swapping) setTimeout(function () { queue.splice(0).forEach(function (f) { f(); }); }, 0);
        return;
      }
      var meu = cs === me, externo = cs && cs.src && cs.src.indexOf(location.origin) !== 0;
      if ((document.readyState !== "complete" || swapping) && !meu && !externo) recorded.push([alvo, tipo, fn, opts]);
      return orig.apply(this, arguments);
    };
    return orig;
  }
  envolver(document);
  envolver(window);
  var ouvir = Window.prototype.addEventListener || window.addEventListener;

  function limparOuvintes() {
    recorded.splice(0).forEach(function (r) { r[0].removeEventListener(r[1], r[2], r[3]); });
  }

  /* ---------- aparência: barra de progresso e skeleton ---------- */
  var css = document.createElement("style");
  css.textContent =
    "#ajax-bar{position:fixed;top:0;left:0;height:3px;width:0;background:#f97316;z-index:2147483000;opacity:0;pointer-events:none;transition:width .3s ease,opacity .25s ease}" +
    ".sk{display:block;border-radius:.5rem;background:linear-gradient(90deg,#e2e8f0 25%,#f1f5f9 37%,#e2e8f0 63%);background-size:400% 100%;animation:sk 1.4s ease infinite}" +
    "@media (prefers-color-scheme:dark){.sk{background:linear-gradient(90deg,#1e293b 25%,#334155 37%,#1e293b 63%);background-size:400% 100%}}" +
    "@keyframes sk{0%{background-position:100% 50%}100%{background-position:0 50%}}" +
    "@media (prefers-reduced-motion:reduce){.sk{animation:none}#ajax-bar{transition:none}}" +
    ".sk-wrap{max-width:72rem;margin:0 auto;padding:.5rem 0}.sk-h{height:2rem;width:40%;margin-bottom:1.5rem}" +
    ".sk-grid{display:grid;gap:1rem;grid-template-columns:repeat(auto-fit,minmax(14rem,1fr));margin-bottom:1.5rem}.sk-card{height:6.5rem}" +
    ".sk-line{height:1rem;margin-bottom:.75rem}.sk-sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}" +
    "main[aria-busy=true].ajax-busy{opacity:.55;pointer-events:none;transition:opacity .15s}";
  document.head.appendChild(css);

  var SKELETON =
    '<div class="sk-wrap" role="status" aria-live="polite"><span class="sk-sr">Carregando…</span>' +
    '<span class="sk sk-h"></span>' +
    '<div class="sk-grid"><span class="sk sk-card"></span><span class="sk sk-card"></span><span class="sk sk-card"></span></div>' +
    '<span class="sk sk-line" style="width:92%"></span><span class="sk sk-line" style="width:78%"></span>' +
    '<span class="sk sk-line" style="width:85%"></span><span class="sk sk-line" style="width:60%"></span>' +
    '<span class="sk sk-line" style="width:88%"></span><span class="sk sk-line" style="width:70%"></span></div>';

  function principal() { return document.getElementById("conteudo") || document.querySelector("main"); }

  function iniciarBarra() {
    if (!bar) { bar = document.createElement("div"); bar.id = "ajax-bar"; bar.setAttribute("aria-hidden", "true"); document.documentElement.appendChild(bar); }
    clearTimeout(barTimer);
    bar.style.transition = "none"; bar.style.width = "0"; bar.style.opacity = "1";
    void bar.offsetWidth;
    bar.style.transition = ""; bar.style.width = "70%";
  }
  function terminarBarra() {
    if (!bar) return;
    bar.style.width = "100%";
    barTimer = setTimeout(function () { bar.style.opacity = "0"; }, 200);
  }
  function mostrarSkeleton() {
    var m = principal();
    if (!m) return;
    m.setAttribute("aria-busy", "true");
    m.innerHTML = SKELETON;
  }
  function esmaecer() {
    var m = principal();
    if (m) { m.setAttribute("aria-busy", "true"); m.classList.add("ajax-busy"); }
  }
  function desfazerEstado() {
    var m = principal();
    if (m) { m.removeAttribute("aria-busy"); m.classList.remove("ajax-busy"); }
    terminarBarra();
  }

  /* ---------- troca de página ---------- */
  function sigDe(doc) { var m = doc.querySelector('meta[name="head-sig"]'); return m ? m.content : null; }

  function executarScripts() {
    var nonce = nonceEl ? nonceEl.nonce : "";
    var lista = Array.prototype.slice.call(document.body.querySelectorAll("script"));
    return lista.reduce(function (p, velho) {
      return p.then(function () {
        var externo = velho.src && velho.src.indexOf(location.origin) !== 0;
        if (externo && carregados[velho.src]) { velho.remove(); return; }
        return new Promise(function (ok) {
          var s = document.createElement("script");
          Array.prototype.forEach.call(velho.attributes, function (a) { if (a.name !== "nonce") s.setAttribute(a.name, a.value); });
          s.async = false;
          if (nonce) s.nonce = nonce;
          if (velho.src) { carregados[velho.src] = 1; s.onload = s.onerror = ok; } else { s.textContent = velho.textContent; }
          velho.replaceWith(s);
          if (!velho.src) ok();
        });
      });
    }, Promise.resolve());
  }

  /* Estilos do <head> (marcados data-srv pelo servidor): põe os da página nova, tira os da antiga. Espera os <link> novos. */
  function sincronizarEstilos(doc) {
    var chave = function (el) { return el.tagName + (el.tagName === "LINK" ? el.getAttribute("href") : el.textContent.trim()); };
    var atuais = {}, manter = {}, espera = [];
    Array.prototype.forEach.call(document.head.querySelectorAll("[data-srv]"), function (el) { atuais[chave(el)] = el; });
    Array.prototype.forEach.call(doc.head.querySelectorAll("link[data-srv],style[data-srv]"), function (n) {
      var k = chave(n);
      if (atuais[k]) { manter[k] = 1; return; }
      var c = document.importNode(n, true);
      c.removeAttribute("nonce");
      if (c.tagName === "LINK") espera.push(new Promise(function (ok) { c.onload = c.onerror = ok; setTimeout(ok, 3000); }));
      document.head.appendChild(c);
    });
    Object.keys(atuais).forEach(function (k) { if (!manter[k]) atuais[k].remove(); });
    return Promise.all(espera);
  }

  function trocar(html, url, push, mesmaUrl, rolagem) {
    var doc = new DOMParser().parseFromString(html, "text/html");
    return sincronizarEstilos(doc).then(function () { return trocarCorpo(doc, url, push, mesmaUrl, rolagem); });
  }

  function trocarCorpo(doc, url, push, mesmaUrl, rolagem) {
    swapping = true;
    limparOuvintes();
    document.title = doc.title || document.title;
    document.body.className = doc.body.className;
    // copia a lista antes: childNodes é "viva" e adoptNode tira cada nó dela
    document.body.replaceChildren.apply(document.body, Array.prototype.slice.call(doc.body.childNodes).map(function (n) { return document.adoptNode(n); }));
    if (push) history.pushState({ ajax: 1 }, "", url);
    ultima = new URL(url).pathname + new URL(url).search;
    return executarScripts().then(function () {
      queue.splice(0).forEach(function (f) { try { f(); } catch (e) { console.error(e); } });
      swapping = false;
      var m = principal();
      var h = new URL(url).hash;
      if (h && document.getElementById(h.slice(1))) document.getElementById(h.slice(1)).scrollIntoView();
      else if (mesmaUrl) { window.scrollTo(0, rolagem.janela); if (m) m.scrollTop = rolagem.main; }
      else { window.scrollTo(0, 0); if (m) m.scrollTop = 0; }
      if (m) { m.setAttribute("tabindex", "-1"); m.focus({ preventScroll: true }); }
      document.dispatchEvent(new CustomEvent("ajax:load"));
      terminarBarra();
    });
  }

  function baixar(resp) {
    var cd = resp.headers.get("content-disposition") || "";
    var nome = (/filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(cd) || [])[1] || "arquivo";
    return resp.blob().then(function (b) {
      var a = document.createElement("a");
      a.href = URL.createObjectURL(b); a.download = decodeURIComponent(nome);
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(function () { URL.revokeObjectURL(a.href); }, 5000);
      desfazerEstado();
    });
  }

  /* url: destino; init: opções do fetch; o: {push, post, form, skeleton} */
  function ir(url, init, o) {
    if (ctl) ctl.abort();
    var meuCtl = ctl = new AbortController();
    var antes = location.pathname + location.search;
    var rolagem = { janela: window.scrollY, main: principal() ? principal().scrollTop : 0 };
    iniciarBarra();
    if (o.skeleton) mostrarSkeleton(); else esmaecer();
    var opts = Object.assign({ credentials: "same-origin", signal: meuCtl.signal, headers: { "X-Requested-With": "fetch", "Accept": "text/html" } }, init);
    var falhar = function () { desfazerEstado(); if (o.post) { if (o.form && o.form.isConnected) submitNativo.call(o.form); } else location.href = url; };
    return fetch(url, opts).then(function (r) {
      if (meuCtl.signal.aborted) return;
      var final = new URL(r.url);
      if (final.origin !== location.origin) throw new Error("origem");
      if (!/text\/html/.test(r.headers.get("content-type") || "")) {
        if (o.post) return baixar(r);
        return void (location.href = url);
      }
      return r.text().then(function (html) {
        var sigNova = sigDe(new DOMParser().parseFromString(html, "text/html"));
        if (sigNova !== sigDe(document) && !(o.post && !r.redirected)) { location.href = r.url; return; }
        return trocar(html, r.url, o.push, final.pathname + final.search === antes, rolagem);
      });
    }).catch(function (e) {
      if (e && e.name === "AbortError") return;
      console.warn("ajax-nav: usando carregamento normal", e);
      swapping = false;
      falhar();
    });
  }

  /* ---------- captura de cliques e envios (em window, depois dos ouvintes da própria página) ---------- */
  function mesmoSite(u) { return u.origin === location.origin && !/^\/static\//.test(u.pathname); }

  ouvir.call(window, "click", function (e) {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target.closest && e.target.closest("a[href]");
    if (!a || a.hasAttribute("download") || a.hasAttribute("data-no-ajax") || (a.target && a.target !== "_self")) return;
    var bruto = a.getAttribute("href");
    if (!bruto || bruto.charAt(0) === "#") return;
    var u = new URL(a.href, location.href);
    if (!/^https?:$/.test(u.protocol) || !mesmoSite(u)) return;
    if (u.pathname === location.pathname && u.search === location.search && u.hash) return; // âncora na mesma página
    e.preventDefault();
    ir(u.href, {}, { push: true, skeleton: true });
  });

  ouvir.call(window, "submit", function (e) {
    var f = e.target;
    if (e.defaultPrevented || !(f instanceof HTMLFormElement) || f.hasAttribute("data-no-ajax") || (f.target && f.target !== "_self")) return;
    var metodo = (e.submitter && e.submitter.getAttribute("formmethod") || f.method || "get").toLowerCase();
    if (metodo === "dialog") return;
    var u = new URL((e.submitter && e.submitter.getAttribute("formaction")) || f.getAttribute("action") || location.href, location.href);
    if (!/^https?:$/.test(u.protocol) || !mesmoSite(u)) return;
    e.preventDefault();
    var dados = new FormData(f, e.submitter || undefined);
    if (e.submitter) { e.submitter.disabled = true; }
    if (metodo === "get") {
      u.search = new URLSearchParams(dados).toString();
      ir(u.href, {}, { push: true, skeleton: true });
    } else {
      ir(u.href, { method: "POST", body: dados }, { push: true, post: true, form: f, skeleton: false });
    }
  });

  var ultima = location.pathname + location.search;
  // data-confirm="texto" em botão/link ou formulário: pede confirmação (os onclick/onsubmit inline são bloqueados pela CSP).
  // Em fase de captura, para valer antes de qualquer envio, inclusive o AJAX.
  ouvir.call(window, "click", function (e) {
    var el = e.target.closest && e.target.closest("[data-confirm]");
    if (el && el.tagName !== "FORM" && !window.confirm(el.getAttribute("data-confirm"))) { e.preventDefault(); e.stopImmediatePropagation(); }
  }, true);
  ouvir.call(window, "submit", function (e) {
    var f = e.target;
    if (f instanceof HTMLFormElement && f.hasAttribute("data-confirm") && !window.confirm(f.getAttribute("data-confirm"))) { e.preventDefault(); e.stopImmediatePropagation(); }
  }, true);

  // <select data-auto-submit>: envia o formulário ao mudar (os onchange inline são bloqueados pela CSP)
  ouvir.call(window, "change", function (e) {
    var t = e.target;
    if (t && t.form && t.hasAttribute && t.hasAttribute("data-auto-submit")) t.form.requestSubmit();
  });

  ouvir.call(window, "popstate", function () {
    if (location.pathname + location.search === ultima) return; // só mudou a âncora
    ir(location.href, {}, { push: false, skeleton: true });
  });

  nonceEl = document.querySelector("script[nonce]");
  Array.prototype.forEach.call(document.scripts, function (s) { if (s.src && s.src.indexOf(location.origin) !== 0) carregados[s.src] = 1; });
  history.replaceState({ ajax: 1 }, "");
})();
