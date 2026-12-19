/* Tiệm Nhà Juney — menus, search, hero slides, sliders, tabs, category filters, product gallery. */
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
  // search-index.json is loaded the first time the search box opens; its links are relative to the site root
  const indexUrl = search ? search.dataset.index : "";
  const base = indexUrl.replace(/search-index\.json$/, "");
  const abs = (u) => (!u || /^([a-z][a-z0-9+.-]*:|\/\/|\/|#)/i.test(u) ? u || "#" : base + u);
  let index = null;
  let loading = null;
  function loadIndex() {
    if (!loading) {
      loading = fetch(indexUrl).then((r) => (r.ok ? r.json() : [])).catch(() => []).then((d) => { index = d; });
    }
    return loading;
  }

  const norm = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "")
    .replace(/[đĐ]/g, "d").toLowerCase();

  function openSearch() {
    setOpen(null);
    search.hidden = false;
    toggle.setAttribute("aria-expanded", "true");
    input.focus();
    loadIndex();
  }
  function closeSearch() {
    if (!search || search.hidden) return;
    search.hidden = true;
    toggle.setAttribute("aria-expanded", "false");
  }
  function esc(s) {
    return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  function render(q) {
    const words = norm(q.trim()).split(/\s+/).filter(Boolean);
    if (!words.length) { results.hidden = true; results.innerHTML = ""; return; }
    if (!index) { loadIndex().then(() => render(input.value)); return; }
    const seen = new Set();
    const hits = index.filter((it) => {
      const key = it.l && it.l !== "#" ? it.l : it.n + "|" + it.p + "|" + it.i;
      if (seen.has(key)) return false;
      const hay = norm(it.n + " " + (it.k || ""));
      const ok = words.every((w) => hay.includes(w));
      if (ok) seen.add(key);
      return ok;
    }).slice(0, 8);
    results.innerHTML = hits.length
      ? hits.map((it) => `<li><a href="${esc(abs(it.l))}">${it.i ? `<img src="${esc(abs(it.i))}" alt="">` : '<span class="ph"></span>'}<span>${esc(it.n)}</span>${it.p ? `<span class="price">${esc(it.p)}</span>` : ""}</a></li>`).join("")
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
    if (!$("[data-next]", slider)) return;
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

  /* ------------------------------------------------------------ category page: filters, sort, columns, pages */
  const catalog = $("[data-catalog]");
  const grid = catalog && $("[data-grid]", catalog);
  if (grid) {
    const original = $$("[data-item]", grid);       // server order = newest first, sold last
    const pager = $("[data-pager]", catalog);
    const empty = $("[data-empty]", catalog);
    const filters = $("#filters", catalog);
    const filterBtn = $("[data-filter-toggle]", catalog);
    const sortBtn = $("[data-sort-toggle]", catalog);
    const sortMenu = $("#sort-menu", catalog);
    const colBtns = $$("[data-cols]", catalog);
    const groups = $$(".fgroup", catalog);
    const nextIcon = ($("[data-next-icon]", catalog) || {}).innerHTML || "";
    const mobile = window.matchMedia("(max-width: 899px)");
    const SORTS = ["moi-nhat", "gia-tang", "gia-giam"];
    const state = { sort: "moi-nhat", page: 1, cols: 3, open: false, sel: {} };

    const params = new URLSearchParams(location.search);
    groups.forEach((g) => {
      const v = params.get(g.dataset.param);
      if (v) state.sel[g.dataset.param] = new Set(v.split(",").filter(Boolean));
    });
    if (SORTS.includes(params.get("sap-xep"))) state.sort = params.get("sap-xep");
    state.page = Math.max(1, parseInt(params.get("trang"), 10) || 1);
    let saved = null;
    try { saved = localStorage.getItem("juney-cols"); } catch (_) { /* storage blocked */ }
    if ([2, 3, 4].includes(Number(saved))) state.cols = Number(saved);
    state.open = Object.values(state.sel).some((s) => s.size > 0);
    groups.forEach((g) => {
      $$("input", g).forEach((inp) => {
        inp.checked = Boolean(state.sel[g.dataset.param] && state.sel[g.dataset.param].has(inp.value));
        if (inp.checked) {
          g.open = true;
          if (inp.closest("[data-extra]")) showMore(g);
        }
      });
    });

    const perPage = () => (mobile.matches ? 12 : state.cols * 3);
    const anySelected = () => Object.values(state.sel).some((s) => s.size > 0);

    function matches(card) {
      return groups.every((g) => {
        const set = state.sel[g.dataset.param];
        if (!set || !set.size) return true;
        const vals = (card.getAttribute("data-" + g.dataset.field.replace(/_/g, "-")) || "").split("|");
        return vals.some((v) => set.has(v));
      });
    }
    function sorted(list) {
      if (state.sort === "moi-nhat") return list;
      const dir = state.sort === "gia-tang" ? 1 : -1;
      return list.slice().sort((a, b) => (a.dataset.sold - b.dataset.sold)
        || dir * (a.dataset.price - b.dataset.price) || (b.dataset.num - a.dataset.num));
    }
    function pagerButton(html, page, cls, label) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = cls;
      b.innerHTML = html;
      b.dataset.page = page;
      if (label) b.setAttribute("aria-label", label);
      return b;
    }
    function renderPager(pages) {
      pager.innerHTML = "";
      if (pages < 2) return;
      const p = state.page;
      if (p > 1) pager.append(pagerButton(nextIcon + "<span>Trang trước</span>", p - 1, "pager__step pager__step--prev"));
      let nums = [];
      for (let n = 1; n <= pages; n += 1) {
        if (pages <= 7 || n === 1 || n === pages || Math.abs(n - p) <= 1) nums.push(n);
        else if (nums[nums.length - 1] !== 0) nums.push(0);
      }
      nums.forEach((n) => {
        if (n === 0) {
          const gap = document.createElement("span");
          gap.className = "pager__gap";
          gap.textContent = "…";
          pager.append(gap);
          return;
        }
        const b = pagerButton(String(n), n, "pager__n", "Trang " + n);
        if (n === p) { b.classList.add("is-current"); b.setAttribute("aria-current", "page"); }
        pager.append(b);
      });
      if (p < pages) pager.append(pagerButton("<span>Trang sau</span>" + nextIcon, p + 1, "pager__step"));
    }
    function writeUrl() {
      const q = new URLSearchParams();
      groups.forEach((g) => {
        const s = state.sel[g.dataset.param];
        if (s && s.size) q.set(g.dataset.param, Array.from(s).join(","));
      });
      if (state.sort !== "moi-nhat") q.set("sap-xep", state.sort);
      if (state.page > 1) q.set("trang", state.page);
      const str = q.toString().replace(/%2C/g, ",");
      try { history.replaceState(null, "", str ? "?" + str : location.pathname); } catch (_) { /* file:// */ }
    }
    function apply(scroll) {
      const hits = sorted(original.filter(matches));
      const size = perPage();
      const pages = Math.max(1, Math.ceil(hits.length / size));
      state.page = Math.min(state.page, pages);
      const shown = new Set(hits.slice((state.page - 1) * size, state.page * size));
      const hitSet = new Set(hits);
      const frag = document.createDocumentFragment();
      hits.concat(original.filter((c) => !hitSet.has(c))).forEach((c) => {
        c.hidden = !shown.has(c);
        frag.appendChild(c);
      });
      grid.appendChild(frag);
      grid.classList.add("is-ready");
      grid.style.setProperty("--cols", state.cols);
      grid.dataset.cols = state.cols;
      empty.hidden = hits.length > 0;
      renderPager(pages);
      catalog.classList.toggle("is-filter-open", state.open);
      if (filters) filters.hidden = !state.open;
      if (filterBtn) filterBtn.setAttribute("aria-expanded", String(state.open));
      colBtns.forEach((b) => b.setAttribute("aria-pressed", String(Number(b.dataset.cols) === state.cols)));
      $$("[data-sort]", catalog).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.sort === state.sort)));
      const clear = $(".filters__clear", catalog);
      if (clear) clear.hidden = !anySelected();
      writeUrl();
      if (scroll) catalog.scrollIntoView({ behavior: reducedMotion.matches ? "auto" : "smooth", block: "start" });
    }
    function showMore(g) {
      $$("[data-extra]", g).forEach((li) => { li.hidden = false; });
      const more = $("[data-more]", g);
      if (more) more.hidden = true;
    }
    function closeSort() {
      if (!sortMenu.hidden) {
        sortMenu.hidden = true;
        sortBtn.setAttribute("aria-expanded", "false");
      }
    }

    if (filterBtn) filterBtn.addEventListener("click", () => { state.open = !state.open; apply(); });
    sortBtn.addEventListener("click", () => {
      sortMenu.hidden = !sortMenu.hidden;
      sortBtn.setAttribute("aria-expanded", String(!sortMenu.hidden));
    });
    $$("[data-sort]", catalog).forEach((b) => b.addEventListener("click", () => {
      state.sort = b.dataset.sort;
      state.page = 1;
      closeSort();
      sortBtn.focus();
      apply();
    }));
    document.addEventListener("click", (e) => { if (!e.target.closest(".tools__sort, .sort-menu")) closeSort(); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeSort(); });
    colBtns.forEach((b) => b.addEventListener("click", () => {
      const first = (state.page - 1) * perPage();
      state.cols = Number(b.dataset.cols);
      state.page = Math.floor(first / perPage()) + 1;
      try { localStorage.setItem("juney-cols", String(state.cols)); } catch (_) { /* storage blocked */ }
      apply();
    }));
    groups.forEach((g) => {
      $$("input", g).forEach((inp) => inp.addEventListener("change", () => {
        const set = state.sel[g.dataset.param] || (state.sel[g.dataset.param] = new Set());
        if (inp.checked) set.add(inp.value); else set.delete(inp.value);
        state.page = 1;
        apply();
      }));
      const more = $("[data-more]", g);
      if (more) more.addEventListener("click", () => showMore(g));
    });
    $$("[data-clear]", catalog).forEach((b) => b.addEventListener("click", () => {
      state.sel = {};
      $$(".fgroup input", catalog).forEach((inp) => { inp.checked = false; });
      state.page = 1;
      apply();
    }));
    pager.addEventListener("click", (e) => {
      const b = e.target.closest("button[data-page]");
      if (!b) return;
      state.page = Number(b.dataset.page);
      apply(true);
    });
    mobile.addEventListener("change", () => apply());
    apply();
  }

  /* ------------------------------------------------------------ product page: photo gallery */
  const gallery = $("[data-gallery]");
  if (gallery) {
    const main = $("[data-main]", gallery);
    const photo = $(".pd__photo", gallery);
    const thumbs = $$(".pd__thumb", gallery);
    let cur = 0;
    const show = (i) => {
      if (!main || thumbs.length < 2) return;
      cur = (i + thumbs.length) % thumbs.length;
      main.src = thumbs[cur].dataset.src;
      thumbs.forEach((t, j) => {
        t.classList.toggle("is-active", j === cur);
        t.setAttribute("aria-pressed", String(j === cur));
      });
    };
    thumbs.forEach((t, i) => {
      t.addEventListener("click", () => show(i));
      t.addEventListener("pointerenter", () => { new Image().src = t.dataset.src; }, { once: true });
    });
    let x0 = null;
    photo.addEventListener("touchstart", (e) => { x0 = e.touches[0].clientX; }, { passive: true });
    photo.addEventListener("touchend", (e) => {
      if (x0 === null) return;
      const dx = e.changedTouches[0].clientX - x0;
      if (Math.abs(dx) > 40) show(cur + (dx < 0 ? 1 : -1));
      x0 = null;
    });
  }
})();
