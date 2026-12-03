/* Tiệm Nhà Juney — homepage behaviour: menus, search, hero slides, sliders, tabs. */
(() => {
  const $ = (sel, el = document) => el.querySelector(sel);
  const $$ = (sel, el = document) => Array.from(el.querySelectorAll(sel));
  const canHover = window.matchMedia("(hover: hover) and (pointer: fine)");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const hero = $("[data-hero]");

  /* ------------------------------------------------------------ menus */
  const items = $$(".nav__item");
  let openId = null;
  let closeTimer = null;

  function setOpen(id) {
    clearTimeout(closeTimer);
    if (openId === id) return;
    openId = id;
    items.forEach((it) => {
      const on = it.dataset.menu === id;
      it.classList.toggle("is-open", on);
      $(".nav__btn", it).setAttribute("aria-expanded", String(on));
    });
    if (id) closeSearch();
  }

  items.forEach((it) => {
    const btn = $(".nav__btn", it);
    it.addEventListener("mouseenter", () => { if (canHover.matches) setOpen(it.dataset.menu); });
    it.addEventListener("mouseleave", () => {
      if (!canHover.matches) return;
      clearTimeout(closeTimer);
      closeTimer = setTimeout(() => setOpen(null), 160);
    });
    btn.addEventListener("click", () => {
      const id = it.dataset.menu;
      setOpen(openId === id && !canHover.matches ? null : id);
    });
    btn.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        setOpen(it.dataset.menu);
        const first = $("a", it);
        if (first) first.focus();
      }
    });
    it.addEventListener("focusout", (e) => {
      if (!it.contains(e.relatedTarget) && openId === it.dataset.menu) setOpen(null);
    });
  });

  document.addEventListener("click", (e) => {
    if (openId && !e.target.closest(".nav__item")) setOpen(null);
  });

  /* ------------------------------------------------------------ search */
  const search = $("#search");
  const toggle = $(".search-toggle");
  const input = $(".search__input");
  const results = $(".search__results");
  let index = [];
  try { index = JSON.parse($("#search-index").textContent); } catch (_) { /* no index */ }

  const norm = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "")
    .replace(/[đĐ]/g, "d").toLowerCase();

  function openSearch() {
    setOpen(null);
    search.hidden = false;
    toggle.setAttribute("aria-expanded", "true");
    input.focus();
  }
  function closeSearch() {
    if (!search || search.hidden) return;
    search.hidden = true;
    toggle.setAttribute("aria-expanded", "false");
  }
  function esc(s) {
    return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  function render(q) {
    const words = norm(q.trim()).split(/\s+/).filter(Boolean);
    if (!words.length) { results.hidden = true; results.innerHTML = ""; return; }
    const seen = new Set();
    const hits = index.filter((it) => {
      const key = it.n + "|" + it.p + "|" + it.i;
      if (seen.has(key)) return false;
      const ok = words.every((w) => norm(it.n).includes(w));
      if (ok) seen.add(key);
      return ok;
    }).slice(0, 8);
    results.innerHTML = hits.length
      ? hits.map((it) => `<li><a href="${esc(it.l)}">${it.i ? `<img src="${esc(it.i)}" alt="">` : '<span class="ph"></span>'}<span>${esc(it.n)}</span>${it.p ? `<span class="price">${esc(it.p)}</span>` : ""}</a></li>`).join("")
      : `<li class="none">${esc(results.dataset.empty || "")}</li>`;
    results.hidden = false;
  }
  if (search) {
    toggle.addEventListener("click", () => (search.hidden ? openSearch() : closeSearch()));
    $(".search__close").addEventListener("click", () => {
      input.value = "";
      render("");
      closeSearch();
      toggle.focus();
    });
    input.addEventListener("input", () => render(input.value));
    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        const first = $("a", results);
        if (first) window.location.href = first.href;
      }
    });
  }

  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (openId) {
      const btn = $(`.nav__item[data-menu="${openId}"] .nav__btn`);
      setOpen(null);
      if (btn) btn.focus();
    } else if (search && !search.hidden) {
      closeSearch();
      toggle.focus();
    }
  });

  /* ------------------------------------------------------------ hero slides */
  const slides = $$("[data-slide]");
  const dots = $$("[data-dot]");
  let current = 0;
  let timer = null;

  function go(i) {
    if (slides.length < 2) return;
    slides[current].classList.remove("is-active");
    slides[current].setAttribute("aria-hidden", "true");
    if (dots[current]) { dots[current].classList.remove("is-active"); dots[current].setAttribute("aria-current", "false"); }
    current = (i + slides.length) % slides.length;
    slides[current].classList.add("is-active");
    slides[current].setAttribute("aria-hidden", "false");
    if (dots[current]) { dots[current].classList.add("is-active"); dots[current].setAttribute("aria-current", "true"); }
  }
  function play() {
    stop();
    if (slides.length > 1 && !reducedMotion.matches) timer = setInterval(() => go(current + 1), 5000);
  }
  function stop() { clearInterval(timer); timer = null; }
  dots.forEach((d) => d.addEventListener("click", () => { go(Number(d.dataset.dot)); play(); }));
  if (hero) {
    hero.addEventListener("mouseenter", stop);
    hero.addEventListener("mouseleave", play);
    hero.addEventListener("focusin", stop);
  }
  document.addEventListener("visibilitychange", () => (document.hidden ? stop() : play()));
  play();

  /* ------------------------------------------------------------ sliders */
  $$("[data-slider]").forEach((slider) => {
    const track = $("[data-track]", slider);
    const step = () => {
      const card = track.firstElementChild;
      if (!card) return 0;
      const gap = parseFloat(getComputedStyle(track).columnGap) || 0;
      return card.getBoundingClientRect().width + gap;
    };
    const behavior = () => (reducedMotion.matches ? "auto" : "smooth");
    $("[data-next]", slider).addEventListener("click", () => {
      const atEnd = track.scrollLeft + track.clientWidth >= track.scrollWidth - 2;
      if (atEnd) track.scrollTo({ left: 0, behavior: behavior() });
      else track.scrollBy({ left: step(), behavior: behavior() });
    });
    $("[data-prev]", slider).addEventListener("click", () => {
      if (track.scrollLeft <= 2) track.scrollTo({ left: track.scrollWidth, behavior: behavior() });
      else track.scrollBy({ left: -step(), behavior: behavior() });
    });
  });

  /* ------------------------------------------------------------ tabs */
  const tabs = $$('[role="tab"]');
  const tabLink = $("[data-tab-link]");
  function selectTab(i, focus) {
    tabs.forEach((t, j) => {
      const on = i === j;
      t.classList.toggle("is-active", on);
      t.setAttribute("aria-selected", String(on));
      t.tabIndex = on ? 0 : -1;
      document.getElementById(t.getAttribute("aria-controls")).hidden = !on;
    });
    if (tabLink) tabLink.href = tabs[i].dataset.link || "#";
    if (focus) tabs[i].focus();
  }
  tabs.forEach((t, i) => {
    t.addEventListener("click", () => selectTab(i));
    t.addEventListener("keydown", (e) => {
      if (e.key === "ArrowRight") selectTab((i + 1) % tabs.length, true);
      if (e.key === "ArrowLeft") selectTab((i - 1 + tabs.length) % tabs.length, true);
    });
  });
})();
