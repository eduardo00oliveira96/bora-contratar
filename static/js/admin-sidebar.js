/* Sidebar do painel admin: mobile (abre/fecha), recolher no desktop, grupos e tooltip. */
(function () {
  "use strict";

  var KEY_COLLAPSE = "sidebar_collapsed";
  var KEY_GROUP = "sidebar_group_";
  var sidebar = document.getElementById("sidebar");
  if (!sidebar) return;

  var backdrop = document.getElementById("sidebar-backdrop");
  var openBtn = document.querySelector("[data-sidebar-open]");
  var tip = document.getElementById("sidebar-tooltip");
  var collapseBtn = document.getElementById("sidebar-collapse");
  var isDesktop = function () { return window.matchMedia("(min-width: 768px)").matches; };

  function store(key, val) { try { localStorage.setItem(key, val); } catch (e) { /* modo privado */ } }
  function load(key) { try { return localStorage.getItem(key); } catch (e) { return null; } }

  /* ---------- Mobile ---------- */
  function setMobileOpen(open) {
    sidebar.classList.toggle("-translate-x-full", !open);
    if (backdrop) backdrop.classList.toggle("hidden", !open);
    if (openBtn) openBtn.setAttribute("aria-expanded", String(open));
    document.body.style.overflow = open ? "hidden" : "";
    if (open) {
      var first = sidebar.querySelector("a[href], button");
      if (first) first.focus();
    } else if (openBtn) {
      openBtn.focus();
    }
  }
  function mobileOpen() { return !sidebar.classList.contains("-translate-x-full"); }

  if (openBtn) openBtn.addEventListener("click", function () { setMobileOpen(true); });
  if (backdrop) backdrop.addEventListener("click", function () { setMobileOpen(false); });
  sidebar.querySelectorAll("[data-sidebar-close]").forEach(function (b) {
    b.addEventListener("click", function () { setMobileOpen(false); });
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !isDesktop() && mobileOpen()) setMobileOpen(false);
  });
  window.addEventListener("resize", function () {
    if (isDesktop() && mobileOpen()) setMobileOpen(false);
  });

  /* ---------- Recolher (desktop) ---------- */
  function setCollapsed(on, persist) {
    sidebar.classList.toggle("collapsed", on);
    if (collapseBtn) {
      collapseBtn.setAttribute("aria-pressed", String(on));
      collapseBtn.setAttribute("aria-label", on ? "Expandir menu" : "Recolher menu");
    }
    if (persist) store(KEY_COLLAPSE, on ? "1" : "0");
    hideTip();
  }
  if (collapseBtn) collapseBtn.addEventListener("click", function () {
    setCollapsed(!sidebar.classList.contains("collapsed"), true);
  });
  setCollapsed(load(KEY_COLLAPSE) === "1", false);

  /* ---------- Grupos ---------- */
  sidebar.querySelectorAll(".group-toggle[data-group]").forEach(function (btn) {
    var key = KEY_GROUP + btn.getAttribute("data-group");
    var saved = load(key);
    // Um grupo com item ativo fica aberto sempre; senão vale o que o usuário deixou
    if (saved !== null && btn.getAttribute("aria-expanded") !== "true") {
      btn.setAttribute("aria-expanded", saved);
    }
    btn.addEventListener("click", function () {
      if (sidebar.classList.contains("collapsed") && isDesktop()) {
        // No modo recolhido não há submenu: expande o menu e abre o grupo
        setCollapsed(false, true);
        btn.setAttribute("aria-expanded", "true");
        store(key, "true");
        return;
      }
      var next = btn.getAttribute("aria-expanded") !== "true";
      btn.setAttribute("aria-expanded", String(next));
      store(key, String(next));
    });
  });

  /* ---------- Tooltip (menu recolhido) ---------- */
  function hideTip() { if (tip) tip.classList.add("hidden"); }
  function showTip(el) {
    if (!tip || !isDesktop() || !sidebar.classList.contains("collapsed")) return;
    var text = el.getAttribute("data-tooltip");
    if (!text) return;
    tip.textContent = text;
    tip.classList.remove("hidden");
    var r = el.getBoundingClientRect();
    tip.style.left = (r.right + 10) + "px";
    tip.style.top = (r.top + r.height / 2 - tip.offsetHeight / 2) + "px";
  }
  sidebar.addEventListener("mouseover", function (e) {
    var el = e.target.closest("[data-tooltip]"); if (el) showTip(el);
  });
  sidebar.addEventListener("mouseout", function (e) {
    if (e.target.closest("[data-tooltip]")) hideTip();
  });
  sidebar.addEventListener("focusin", function (e) {
    var el = e.target.closest("[data-tooltip]"); if (el) showTip(el);
  });
  sidebar.addEventListener("focusout", hideTip);
  var nav = sidebar.querySelector("nav");
  if (nav) nav.addEventListener("scroll", hideTip, { passive: true });
})();
