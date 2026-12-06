/* Landing Bora Contratar. Todos os dados exibidos são fictícios e identificados como exemplo.
   Sem GSAP ou com movimento reduzido, a página fica no estado final (filas já ordenadas). */
(function () {
  "use strict";

  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var reduceMq = window.matchMedia("(prefers-reduced-motion: reduce)");
  var sleep = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function countTo(node, to, ms) {
    if (reduceMq.matches || ms <= 0) { node.textContent = String(to); return Promise.resolve(); }
    return new Promise(function (resolve) {
      var t0 = performance.now(), from = parseInt(node.textContent, 10) || 0;
      (function tick() {
        var p = Math.min(1, (performance.now() - t0) / ms);
        node.textContent = String(Math.round(from + (to - from) * (1 - Math.pow(1 - p, 3))));
        if (p < 1) requestAnimationFrame(tick); else resolve();
      })();
    });
  }
  function onVisible(node, cb) {
    if (!("IntersectionObserver" in window)) { cb(true); return; }
    new IntersectionObserver(function (es) { es.forEach(function (e) { cb(e.isIntersecting); }); }, { threshold: 0.15 }).observe(node);
  }
  var RING = 264;
  function ringTo(ring, nota) { ring.style.strokeDashoffset = String(RING * (1 - nota / 100)); }
  function rec(nota) {
    if (nota >= 75) return { txt: "Entrevistar", cls: "lp-chip lp-chip--good" };
    if (nota >= 45) return { txt: "Banco de talentos", cls: "lp-chip lp-chip--mid" };
    return { txt: "Não prosseguir", cls: "lp-chip lp-chip--low" };
  }

  /* ---------- Herói: caixa de entrada viva + cartão de nota ---------- */
  var POOL = [["LR", "Lívia R.", 55], ["DS", "Diego S.", 76], ["FA", "Felipe A.", 37], ["JM", "Julia M.", 81], ["TR", "Tiago R.", 66], ["LC", "Lara C.", 78]];
  var HERO = [["MA", "Marina A.", 90], ["RT", "Rafael T.", 50], ["CL", "Camila L.", 30]];

  function initHero() {
    var inbox = $("#heroInbox"), count = $("#heroCount"), card = $("#heroCard");
    if (!inbox || !card) return;
    var q = function (k) { return $('[data-h="' + k + '"]', card); };
    var ini = q("ini"), nome = q("nome"), ring = q("ring"), nota = q("nota"), recEl = q("rec");
    var total = 5, p = 0, h = 0, timer = null;

    function arrive() {
      var c = POOL[p++ % POOL.length];
      var tone = c[2] >= 75 ? "good" : c[2] >= 45 ? "mid" : "low";
      var li = el("li", "is-new");
      li.appendChild(el("span", "lp-av", c[0]));
      li.appendChild(el("span", "lp-inbox__name", c[1]));
      li.appendChild(el("span", "lp-score lp-score--" + tone, String(c[2])));
      li.appendChild(el("span", "lp-inbox__time", "agora"));
      var times = ["2 min", "6 min", "11 min", "18 min"];
      $$("li", inbox).forEach(function (n, i) { n.classList.remove("is-new"); var t = $(".lp-inbox__time", n); if (t && times[i]) t.textContent = times[i]; });
      inbox.insertBefore(li, inbox.firstChild);
      if (inbox.children.length > 5) inbox.removeChild(inbox.lastElementChild);
      total++; count.textContent = total + " recebidas";
      if (window.gsap) {
        gsap.fromTo(inbox, { y: -li.offsetHeight }, { y: 0, duration: 0.5, ease: "power3.out" });
        gsap.fromTo(li, { autoAlpha: 0 }, { autoAlpha: 1, duration: 0.4, delay: 0.1 });
      }
    }
    function score() {
      var c = HERO[++h % HERO.length], r = rec(c[2]);
      ini.textContent = c[0]; nome.textContent = c[1];
      recEl.className = r.cls; recEl.textContent = r.txt;
      ringTo(ring, c[2]); countTo(nota, c[2], 1000);
    }
    if (reduceMq.matches) return;
    var tick = 0;
    onVisible(inbox, function (vis) {
      if (vis && !timer) timer = setInterval(function () { tick++ % 2 ? score() : arrive(); }, 2400);
      else if (!vis && timer) { clearInterval(timer); timer = null; }
    });
  }

  /* ---------- Demo de análise ---------- */
  var REQS = ["Excel avançado", "3+ anos em rotinas financeiras", "Conciliação bancária", "Experiência com ERP", "Inglês intermediário"];
  var CANDS = [
    { ini: "MA", nome: "Marina A.",
      cv: ["5 anos em contas a pagar, contas a receber e fluxo de caixa.", "Conciliação bancária diária e fechamento mensal.", "Excel avançado: tabelas dinâmicas e macros em VBA.", "Usou TOTVS Protheus. Inglês técnico para leitura."],
      res: [1, 1, 1, 1, 0.5],
      evid: ["Cita tabelas dinâmicas e VBA", "5 anos na área", "Conciliação diária citada", "TOTVS Protheus citado", "Inglês apenas para leitura"] },
    { ini: "RT", nome: "Rafael T.",
      cv: ["2 anos em tesouraria de uma distribuidora.", "Conciliação bancária e programação de pagamentos.", "Excel com tabelas dinâmicas e PROCV.", "Não cita sistemas de gestão nem idiomas."],
      res: [1, 0.5, 1, 0, 0],
      evid: ["Tabelas dinâmicas e PROCV", "2 anos, abaixo dos 3 pedidos", "Conciliação citada", "Nenhum ERP citado", "Inglês não citado"] },
    { ini: "CL", nome: "Camila L.",
      cv: ["Formada em Marketing, 3 anos em mídia social.", "Relatórios simples em planilhas.", "Inglês fluente, com vivência no exterior.", "Busca transição de carreira para finanças."],
      res: [0.5, 0, 0, 0, 1],
      evid: ["Apenas planilhas simples", "Experiência em outra área", "Sem rotina financeira citada", "Nenhum ERP citado", "Inglês fluente"] }
  ];
  var demo = { select: function () {}, run: function () {} };

  function initDemo() {
    var app = $("#demoApp");
    if (!app) return;
    var candsBox = $("#demoCands"), nomeEl = $("#demoNome"), cvEl = $("#demoCv"), reqsEl = $("#demoReqs"),
        ringEl = $("#demoRing"), notaEl = $("#demoNota"), recEl = $("#demoRec"), runBtn = $("#demoRun");
    var sel = 0, busy = false, runId = 0, ran = false;

    REQS.forEach(function (r) { $("#demoReqsList").appendChild(el("li", "", r)); });
    CANDS.forEach(function (c, i) {
      var b = el("button", "lp-cand");
      b.type = "button"; b.setAttribute("aria-pressed", "false");
      b.appendChild(el("span", "lp-av", c.ini));
      b.appendChild(el("span", "", c.nome));
      b.addEventListener("click", function () { if (!busy) { select(i); run(); } });
      candsBox.appendChild(b);
    });

    function reset() {
      runId++;
      reqsEl.textContent = "";
      REQS.forEach(function (r) {
        var li = el("li", "lp-req"), row = el("div", "lp-req__row"), icon = el("span", "lp-req__icon");
        icon.appendChild(el("i", "fa-solid fa-ellipsis"));
        row.appendChild(icon); row.appendChild(el("span", "", r));
        li.appendChild(row); li.appendChild(el("div", "lp-req__evid", ""));
        reqsEl.appendChild(li);
      });
      ringEl.style.strokeDashoffset = String(RING); notaEl.textContent = "--";
      recEl.className = "lp-chip"; recEl.textContent = "--";
    }
    function select(i) {
      sel = i;
      $$("button", candsBox).forEach(function (b, k) { b.setAttribute("aria-pressed", k === i ? "true" : "false"); });
      nomeEl.textContent = CANDS[i].nome;
      cvEl.textContent = "";
      CANDS[i].cv.forEach(function (t) { cvEl.appendChild(el("li", "", t)); });
      reset();
      $("span", runBtn).textContent = "Analisar com IA";
    }
    async function run() {
      if (busy) return;
      busy = true; runBtn.disabled = true; ran = true;
      $$("button", candsBox).forEach(function (b) { b.disabled = true; });
      reset();
      var my = runId, c = CANDS[sel], rows = reqsEl.children, total = 0;
      for (var k = 0; k < REQS.length; k++) {
        await sleep(reduceMq.matches ? 0 : 420);
        if (my !== runId) break;
        var v = c.res[k]; total += v;
        rows[k].classList.add(v === 1 ? "s-1" : v === 0.5 ? "s-half" : "s-0", "is-done");
        $("i", rows[k]).className = "fa-solid " + (v === 1 ? "fa-check" : v === 0.5 ? "fa-minus" : "fa-xmark");
        $(".lp-req__evid", rows[k]).textContent = c.evid[k];
      }
      var nota = Math.round((total / REQS.length) * 100), r = rec(nota);
      ringTo(ringEl, nota);
      await countTo(notaEl, nota, 900);
      recEl.className = r.cls; recEl.textContent = r.txt;
      $("span", runBtn).textContent = "Analisar de novo";
      busy = false; runBtn.disabled = false;
      $$("button", candsBox).forEach(function (b) { b.disabled = false; });
    }

    runBtn.addEventListener("click", run);
    select(0);
    demo.select = select; demo.run = run;
    // Primeira vez na tela: roda sozinha para mostrar o resultado
    onVisible(app, function (vis) { if (vis && !ran) run(); });
  }

  /* ---------- A pilha: cards da triagem abrem a análise ---------- */
  function initSortLinks() {
    $$("#sortBoard [data-demo]").forEach(function (b) {
      b.addEventListener("click", function () {
        var i = parseInt(b.getAttribute("data-demo"), 10);
        var app = $("#demoApp");
        demo.select(i);
        app.scrollIntoView({ behavior: reduceMq.matches ? "auto" : "smooth", block: "center" });
        app.classList.remove("is-flash"); void app.offsetWidth; app.classList.add("is-flash");
        setTimeout(function () { demo.run(); }, reduceMq.matches ? 0 : 700);
      });
    });
  }

  /* ---------- GSAP: herói em camadas, pilha, pipeline, revelações ---------- */
  function initMotion() {
    if (!window.gsap || !window.ScrollTrigger) return;
    gsap.registerPlugin(ScrollTrigger);
    var mm = gsap.matchMedia();

    mm.add({
      motion: "(prefers-reduced-motion: no-preference)",
      wide: "(min-width: 961px)",
      fine: "(hover: hover) and (pointer: fine)"
    }, function (ctx) {
      var c = ctx.conditions;
      if (!c.motion) return;

      /* Herói: entrada, camadas que se separam na saída, ponteiro move o mundo */
      var hero = $("#inbox");
      gsap.from(".lp-hero__copy > *", { y: 18, autoAlpha: 0, duration: 0.8, ease: "power3.out", stagger: 0.07 });
      gsap.from(".lp-win", { y: 40, autoAlpha: 0, duration: 1, ease: "power3.out", delay: 0.15 });
      gsap.from(".lp-scorecard", { y: 60, autoAlpha: 0, duration: 1, ease: "power3.out", delay: 0.35 });
      gsap.from(".lp-toast", { y: -20, autoAlpha: 0, duration: 0.8, ease: "power3.out", delay: 0.6 });

      var exit = gsap.timeline({ scrollTrigger: { trigger: hero, start: "top top", end: "bottom top", scrub: 0.5 } });
      exit.to(".lp-win", { yPercent: -8, ease: "none" }, 0)
          .to(".lp-scorecard", { yPercent: -70, ease: "none" }, 0)
          .to(".lp-toast", { yPercent: -260, ease: "none" }, 0)
          .to(".lp-hero__copy", { yPercent: -12, autoAlpha: 0.2, ease: "none" }, 0);

      if (c.fine) {
        var planes = $$("[data-depth]", hero).map(function (n) {
          return { d: parseFloat(n.getAttribute("data-depth")), x: gsap.quickTo(n, "x", { duration: 0.8, ease: "power3" }), y: gsap.quickTo(n, "y", { duration: 0.8, ease: "power3" }) };
        });
        var move = function (e) {
          var nx = e.clientX / window.innerWidth - 0.5, ny = e.clientY / window.innerHeight - 0.5;
          planes.forEach(function (p) { p.x(nx * 34 * p.d); p.y(ny * 22 * p.d); });
        };
        hero.addEventListener("pointermove", move);
        ctx.add(function () { return function () { hero.removeEventListener("pointermove", move); }; });
      }

      /* A pilha (pico): currículos caem numa pilha, silêncio, e se ordenam em filas */
      var sort = $("#triagem"), board = $("#sortBoard");
      sort.classList.add("is-anim");
      var cards = $$(".lp-cv", board), n = cards.length;
      var scores = cards.map(function (cd) { return parseInt($(".lp-score", cd).textContent, 10); });
      var rank = scores.map(function (s) { return scores.filter(function (o) { return o > s; }).length; });
      var seed = function (i, k) { var x = Math.sin(i * 12.9898 + k * 78.233) * 43758.5453; return x - Math.floor(x) - 0.5; };
      var dx = function (i, t) { return board.offsetWidth / 2 - (t.offsetLeft + t.offsetWidth / 2) + seed(i, 1) * board.offsetWidth * 0.42; };
      var dy = function (i, t) { return board.offsetHeight * 0.42 - (t.offsetTop + t.offsetHeight / 2) + seed(i, 2) * 150; };
      var rot = function (i) { return seed(i, 3) * 34; };
      var lines = { pile: $('[data-line="pile"]', sort), quiet: $('[data-line="quiet"]', sort), sorted: $('[data-line="sorted"]', sort) };
      var heads = $$(".lp-lane__head", board), scoreEls = $$(".lp-score", board);
      var countEl = $("#sortCount"), readEl = $("#sortRead");

      gsap.set(lines.pile, { autoAlpha: 1 });
      gsap.set([lines.quiet, lines.sorted], { autoAlpha: 0 });

      var tl = gsap.timeline({
        defaults: { ease: "power2.out" },
        scrollTrigger: {
          trigger: sort, start: "top top", end: "+=260%", pin: ".lp-sort__stage", scrub: 0.6,
          anticipatePin: 1, invalidateOnRefresh: true
        },
        onUpdate: function () {
          var t = tl.time();
          countEl.textContent = String(Math.round(gsap.utils.clamp(0, 1, t / 1.6) * n));
          readEl.textContent = String(Math.round(gsap.utils.clamp(0, 1, (t - tl.labels.sort) / 1.4) * n));
        }
      });
      tl.fromTo(cards,
          { x: dx, y: function (i, t) { return dy(i, t) - 320; }, rotation: function (i) { return rot(i) * 1.8; }, autoAlpha: 0 },
          { x: dx, y: dy, rotation: rot, autoAlpha: 1, duration: 0.5, stagger: 1.1 / n }, 0)
        .fromTo(scoreEls, { autoAlpha: 0 }, { autoAlpha: 0, duration: 0.01 }, 0)
        .fromTo(heads, { autoAlpha: 0 }, { autoAlpha: 0, duration: 0.01 }, 0)
        .to(lines.pile, { autoAlpha: 0, duration: 0.3 }, 1.9)
        .to(lines.quiet, { autoAlpha: 1, duration: 0.3 }, 2.15)
        .to(lines.quiet, { autoAlpha: 0, duration: 0.3 }, 2.9)
        .addLabel("sort", 3.1)
        .to(cards, { x: 0, y: 0, rotation: 0, duration: 0.7, ease: "power3.inOut", stagger: function (i) { return rank[i] * 0.03; } }, "sort")
        .to(scoreEls, { autoAlpha: 1, duration: 0.3, stagger: function (i) { return rank[i] * 0.03; } }, "sort+=0.45")
        .to(heads, { autoAlpha: 1, duration: 0.3, stagger: 0.08 }, "sort+=0.2")
        .to(lines.sorted, { autoAlpha: 1, duration: 0.4 }, "sort+=1.1")
        .to({}, { duration: 0.8 });
      ctx.add(function () { return function () { sort.classList.remove("is-anim"); }; });

      /* Pipeline: a vaga anda de lado pelas quatro etapas (só em tela larga) */
      if (c.wide) {
        var flow = $("#pipeline"), track = $("#flowTrack");
        flow.classList.add("is-pan");
        var dist = function () { return Math.max(0, track.scrollWidth - window.innerWidth); };
        var pan = gsap.timeline({
          scrollTrigger: { trigger: ".lp-flow__pin", start: "top top", end: function () { return "+=" + dist(); }, pin: true, scrub: 0.6, invalidateOnRefresh: true, anticipatePin: 1 }
        });
        pan.to(track, { x: function () { return -dist(); }, ease: "none", duration: 1 }, 0)
           .fromTo("#flowBar", { scaleX: 0.25 }, { scaleX: 1, ease: "none", duration: 1 }, 0);
        $$(".lp-flow__steps li").forEach(function (li, i, all) {
          pan.fromTo(li, { color: i === 0 ? "#eef2f7" : "#6f7b8f" }, { color: "#eef2f7", duration: 0.01 }, i / (all.length - 1) - 0.01);
        });
        ctx.add(function () { return function () { flow.classList.remove("is-pan"); }; });
      }

      /* Revelações discretas nas seções informativas */
      document.documentElement.classList.add("is-rv");
      ScrollTrigger.batch(".lp-rv", {
        start: "top 88%", once: true,
        onEnter: function (b) { gsap.to(b, { autoAlpha: 1, y: 0, duration: 0.6, ease: "power3.out", stagger: 0.06, overwrite: true }); }
      });
      return function () { document.documentElement.classList.remove("is-rv"); };
    });

    /* Abas da barra acompanham a seção atual (com ou sem movimento) */
    var tabs = $$(".lp-tabs a");
    tabs.forEach(function (a) {
      var sec = document.getElementById(a.getAttribute("data-tab"));
      if (!sec) return;
      ScrollTrigger.create({
        trigger: sec, start: "top 45%", end: "bottom 45%",
        onToggle: function (self) {
          a.classList.toggle("is-on", self.isActive);
          if (self.isActive) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current");
        }
      });
    });

    if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { ScrollTrigger.refresh(); });
  }

  function boot() { initHero(); initDemo(); initSortLinks(); initMotion(); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
