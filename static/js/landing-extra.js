/* Landing page: triagem animada, demo interativa, kanban e micro-interações.
   Todos os dados exibidos aqui são fictícios e identificados como exemplo. */
(function () {
  "use strict";

  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var sleep = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };
  var $ = function (sel, root) { return (root || document).querySelector(sel); };

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }

  function countTo(node, to, ms) {
    if (reduce || ms <= 0) { node.textContent = String(to); return Promise.resolve(); }
    return new Promise(function (resolve) {
      var t0 = performance.now();
      (function tick(now) {
        var p = Math.min(1, (now - t0) / ms);
        var eased = 1 - Math.pow(1 - p, 3);
        node.textContent = String(Math.round(to * eased));
        if (p < 1) setTimeout(function () { tick(performance.now()); }, 16); else resolve();
      })(t0);
    });
  }

  function whenVisible(node, cb, once) {
    if (!("IntersectionObserver" in window)) { cb(true); return; }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        cb(e.isIntersecting);
        if (once && e.isIntersecting) io.disconnect();
      });
    }, { threshold: 0.1 });
    io.observe(node);
  }

  var TONES = {
    emerald: "border-emerald-500/40 bg-emerald-500/10 text-emerald-300",
    amber: "border-amber-500/40 bg-amber-500/10 text-amber-300",
    slate: "border-slate-500/40 bg-slate-500/10 text-slate-300"
  };
  var BASE_REC = "chip-pop rounded-full px-4 py-1.5 text-[10px] font-black uppercase tracking-widest border ";

  function recFor(nota) {
    if (nota >= 75) return { txt: "Entrevistar", tone: "emerald" };
    if (nota >= 45) return { txt: "Banco de talentos", tone: "amber" };
    return { txt: "Não prosseguir", tone: "slate" };
  }

  /* ---------- Barra de progresso + spotlight ---------- */
  function initChrome() {
    var bar = document.createElement("div");
    bar.id = "scrollProgress";
    document.body.appendChild(bar);
    var ticking = false;
    function upd() {
      var h = document.documentElement.scrollHeight - window.innerHeight;
      bar.style.transform = "scaleX(" + (h > 0 ? Math.min(1, window.scrollY / h) : 0) + ")";
      ticking = false;
    }
    window.addEventListener("scroll", function () {
      if (!ticking) { ticking = true; requestAnimationFrame(upd); }
    }, { passive: true });
    upd();

    document.querySelectorAll(".glass-card").forEach(function (c) { c.classList.add("spot"); });
    document.addEventListener("pointermove", function (e) {
      var c = e.target.closest && e.target.closest(".spot");
      if (!c) return;
      var r = c.getBoundingClientRect();
      c.style.setProperty("--mx", (e.clientX - r.left) + "px");
      c.style.setProperty("--my", (e.clientY - r.top) + "px");
    }, { passive: true });
  }

  /* ---------- Hero: triagem em loop ---------- */
  var HERO = [
    { ini: "MA", nome: "Marina A.", nota: 92, fortes: ["Excel avançado", "5 anos em finanças", "Conciliação bancária"], rec: "Entrevistar", tone: "emerald" },
    { ini: "RT", nome: "Rafael T.", nota: 58, fortes: ["Tesouraria", "Excel intermediário", "Sem experiência com ERP"], rec: "Banco de talentos", tone: "amber" },
    { ini: "CL", nome: "Camila L.", nota: 31, fortes: ["Inglês fluente", "Outra área de atuação"], rec: "Não prosseguir", tone: "slate" }
  ];

  function initHero() {
    var root = $("#heroTriage");
    if (!root) return;
    var q = function (k) { return $('[data-t="' + k + '"]', root); };
    var head = q("head"), ini = q("ini"), nome = q("nome"), cv = q("cv"), scan = q("scan"),
        ring = q("ring"), nota = q("nota"), status = q("status"), chips = q("chips"), rec = q("rec");
    var lines = cv.querySelectorAll("span");

    function fill(c, final) {
      ini.textContent = c.ini; nome.textContent = c.nome;
      chips.textContent = "";
      c.fortes.forEach(function (f, i) {
        var neg = /^Sem |Outra /.test(f);
        var chip = el("span", "chip-pop rounded-full px-3 py-1.5 text-[11px] font-bold border " +
          (neg ? "border-amber-500/30 bg-amber-500/10 text-amber-300" : "border-orange-500/30 bg-orange-500/10 text-orange-300"), f);
        chips.appendChild(chip);
        if (final) chip.classList.add("in");
      });
      rec.className = BASE_REC + TONES[c.tone]; rec.textContent = c.rec;
      if (final) rec.classList.add("in");
    }

    function reset() {
      ring.style.strokeDashoffset = "264"; nota.textContent = "--";
      chips.textContent = ""; rec.className = BASE_REC + TONES.slate; rec.textContent = "--";
      lines.forEach(function (l) { l.classList.remove("hit"); });
      status.textContent = "Lendo currículo...";
    }

    if (reduce) {
      var c0 = HERO[0]; fill(c0, true);
      ring.style.strokeDashoffset = String(264 * (1 - c0.nota / 100));
      nota.textContent = String(c0.nota); status.textContent = "Pontos de destaque";
      return;
    }

    var token = 0, running = false;
    async function loop(my) {
      var i = 0;
      while (my === token) {
        var c = HERO[i % HERO.length]; i++;
        head.classList.add("out"); await sleep(250);
        reset(); fill(c, false);
        head.classList.remove("out");
        scan.classList.remove("run"); void scan.offsetWidth; scan.classList.add("run");
        await sleep(900);
        [1, 3, 4].forEach(function (k) { if (lines[k]) lines[k].classList.add("hit"); });
        await sleep(700);
        if (my !== token) return;
        status.textContent = "Pontos de destaque";
        ring.style.strokeDashoffset = String(264 * (1 - c.nota / 100));
        await countTo(nota, c.nota, 1200);
        var cs = chips.querySelectorAll(".chip-pop");
        for (var k = 0; k < cs.length; k++) { cs[k].classList.add("in"); await sleep(260); }
        rec.classList.add("in");
        await sleep(3200);
      }
    }
    whenVisible(root, function (vis) {
      if (vis && !running) { running = true; token++; loop(token); }
      else if (!vis && running) { running = false; token++; }
    });
  }

  /* ---------- Demo interativa ---------- */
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

  function initDemo() {
    var app = $("#demoApp");
    if (!app) return;
    var reqsList = $("#demoReqsList"), candsBox = $("#demoCands"), nomeEl = $("#demoNome"),
        cvEl = $("#demoCv"), reqsEl = $("#demoReqs"), ringEl = $("#demoRing"),
        notaEl = $("#demoNota"), recEl = $("#demoRec"), runBtn = $("#demoRun");
    var sel = 0, busy = false, interacted = false, runId = 0;

    REQS.forEach(function (r) {
      var li = el("li", "flex items-start gap-2");
      li.appendChild(el("i", "fa-solid fa-circle text-[5px] text-orange-500 mt-2"));
      li.appendChild(el("span", "", r));
      reqsList.appendChild(li);
    });

    CANDS.forEach(function (c, i) {
      var b = el("button", "cand-tab rounded-2xl border border-white/10 bg-white/5 p-4 text-center hover:border-orange-500/40");
      b.type = "button"; b.setAttribute("aria-pressed", "false");
      b.appendChild(el("div", "w-10 h-10 mx-auto mb-2 rounded-xl bg-orange-600/20 text-orange-400 font-black flex items-center justify-center text-sm", c.ini));
      b.appendChild(el("div", "text-xs font-black text-white truncate", c.nome));
      b.addEventListener("click", function () { if (!busy) { interacted = true; select(i); } });
      candsBox.appendChild(b);
    });

    function resetResult() {
      runId++;
      reqsEl.textContent = "";
      REQS.forEach(function (r) {
        var li = el("li", "req-row");
        var row = el("div", "flex items-center gap-3");
        var icon = el("span", "req-icon w-7 h-7 shrink-0 rounded-full border border-white/10 bg-white/5 flex items-center justify-center text-[11px] text-slate-600");
        icon.appendChild(el("i", "fa-solid fa-ellipsis"));
        row.appendChild(icon); row.appendChild(el("span", "text-sm font-bold text-slate-300", r));
        li.appendChild(row);
        li.appendChild(el("div", "req-evid pl-10 text-xs text-slate-500 font-medium", ""));
        reqsEl.appendChild(li);
      });
      ringEl.style.strokeDashoffset = "264"; notaEl.textContent = "--";
      recEl.className = BASE_REC + TONES.slate; recEl.textContent = "--";
    }

    function select(i) {
      sel = i;
      Array.prototype.forEach.call(candsBox.children, function (b, k) { b.setAttribute("aria-pressed", k === i ? "true" : "false"); });
      nomeEl.textContent = CANDS[i].nome;
      cvEl.textContent = "";
      CANDS[i].cv.forEach(function (t) {
        var li = el("li", "flex items-start gap-2");
        li.appendChild(el("i", "fa-solid fa-angle-right text-orange-500 text-xs mt-1.5"));
        li.appendChild(el("span", "", t));
        cvEl.appendChild(li);
      });
      resetResult();
      runBtn.querySelector("span").textContent = "Analisar com IA";
    }

    async function run() {
      if (busy) return;
      busy = true; runBtn.disabled = true;
      var my = ++runId; var c = CANDS[sel];
      resetResult(); my = runId;
      var rows = reqsEl.children, total = 0;
      for (var k = 0; k < REQS.length; k++) {
        if (my !== runId) return;
        await sleep(reduce ? 0 : 520);
        var v = c.res[k]; total += v;
        var row = rows[k], icon = row.querySelector(".req-icon i");
        row.classList.add(v === 1 ? "state-1" : v === 0.5 ? "state-half" : "state-0", "done");
        icon.className = "fa-solid " + (v === 1 ? "fa-check" : v === 0.5 ? "fa-minus" : "fa-xmark");
        row.querySelector(".req-evid").textContent = c.evid[k];
      }
      var nota = Math.round((total / REQS.length) * 100);
      ringEl.style.strokeDashoffset = String(264 * (1 - nota / 100));
      await countTo(notaEl, nota, 1100);
      var r = recFor(nota);
      recEl.className = BASE_REC + TONES[r.tone]; recEl.textContent = r.txt;
      void recEl.offsetWidth; recEl.classList.add("in");
      runBtn.querySelector("span").textContent = "Analisar de novo";
      busy = false; runBtn.disabled = false;
    }

    runBtn.addEventListener("click", function () { interacted = true; run(); });
    select(0);

    // Primeira vez na tela: roda sozinho para mostrar o que acontece
    whenVisible(app, function (vis) { if (vis && !interacted) { interacted = true; run(); } }, true);
  }

  /* ---------- Kanban animado ---------- */
  var COLS = ["Triagem por IA", "Entrevista RH", "Entrevista gestor", "Contratado"];
  var BASE_CARDS = [
    { id: "a", ini: "MA", nome: "Marina A.", nota: 92, col: 0 },
    { id: "b", ini: "RT", nome: "Rafael T.", nota: 58, col: 0 },
    { id: "g", ini: "DS", nome: "Diego S.", nota: 77, col: 0 },
    { id: "c", ini: "BS", nome: "Bruno S.", nota: 86, col: 1 },
    { id: "d", ini: "JM", nome: "Julia M.", nota: 81, col: 1 },
    { id: "e", ini: "PH", nome: "Pedro H.", nota: 88, col: 2 },
    { id: "f", ini: "LC", nome: "Lara C.", nota: 90, col: 3 }
  ];
  var MOVES = [["a", 1], ["c", 2], ["e", 3], ["d", 2], ["a", 2], ["c", 3]];

  function initKanban() {
    var board = $("#kanban");
    if (!board) return;
    var cards = BASE_CARDS.map(function (c) { return Object.assign({}, c); });

    function render(movedId) {
      var before = {};
      board.querySelectorAll(".kb-card").forEach(function (n) { before[n.dataset.id] = n.getBoundingClientRect(); });
      board.textContent = "";
      COLS.forEach(function (name, ci) {
        var col = el("div", "kb-col glass-card rounded-3xl p-4 hover:!transform-none");
        var h = el("div", "flex items-center justify-between mb-4");
        h.appendChild(el("span", "text-[10px] font-black uppercase tracking-[0.2em] " + (ci === 3 ? "text-emerald-400" : "text-slate-400"), name));
        var n = cards.filter(function (c) { return c.col === ci; });
        h.appendChild(el("span", "text-[10px] font-black text-slate-600 bg-white/5 rounded-full px-2 py-0.5", String(n.length)));
        col.appendChild(h);
        var stack = el("div", "space-y-3");
        n.forEach(function (c) {
          var k = el("div", "kb-card rounded-2xl bg-slate-800/80 border border-white/5 p-3 flex items-center gap-3" + (c.id === movedId ? " moved" : ""));
          k.dataset.id = c.id;
          k.appendChild(el("span", "w-9 h-9 shrink-0 rounded-xl bg-orange-600/20 text-orange-400 text-[11px] font-black flex items-center justify-center", c.ini));
          var tx = el("div", "min-w-0");
          tx.appendChild(el("div", "text-xs font-black text-white truncate", c.nome));
          tx.appendChild(el("div", "text-[10px] font-bold text-slate-500", "nota " + c.nota));
          k.appendChild(tx);
          stack.appendChild(k);
        });
        col.appendChild(stack); board.appendChild(col);
      });
      if (reduce) return;
      board.querySelectorAll(".kb-card").forEach(function (nn) {
        var b = before[nn.dataset.id]; if (!b) return;
        var a = nn.getBoundingClientRect();
        var dx = b.left - a.left, dy = b.top - a.top;
        if (!dx && !dy) return;
        nn.style.transition = "none"; nn.style.transform = "translate(" + dx + "px," + dy + "px)";
        void nn.offsetWidth;
        nn.style.transition = ""; nn.style.transform = "";
      });
    }

    render(null);
    if (reduce) return;

    var timer = null, step = 0;
    function tick() {
      if (step >= MOVES.length) {
        step = 0; cards = BASE_CARDS.map(function (c) { return Object.assign({}, c); }); render(null); return;
      }
      var m = MOVES[step++];
      cards.forEach(function (c) { if (c.id === m[0]) c.col = m[1]; });
      render(m[0]);
    }
    whenVisible(board, function (vis) {
      if (vis && !timer) timer = setInterval(tick, 2300);
      else if (!vis && timer) { clearInterval(timer); timer = null; }
    });
  }

  function boot() {
    initChrome(); initHero(); initDemo(); initKanban();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
