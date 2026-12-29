(function () {
  "use strict";
  const $ = (s, r) => (r || document).querySelector(s);
  const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const VIEW_KEY = "gv_view_v1";

  window.GV = { isAdmin: document.body.dataset.admin === "1" };
  const gamesTag = document.getElementById("games-data");
  if (gamesTag) { try { window.GAMES = JSON.parse(gamesTag.textContent); } catch (e) { window.GAMES = []; } }
  const gameTag = document.getElementById("game-data");
  if (gameTag) { try { window.GAME = JSON.parse(gameTag.textContent); } catch (e) { window.GAME = null; } }

  document.addEventListener("error", e => {
    const t = e.target;
    if (!t || t.tagName !== "IMG") return;
    if (t.dataset.alt) { const alt = t.dataset.alt; t.removeAttribute("data-alt"); t.src = alt; return; }
    const box = t.closest(".game-cover, .review-cover, .similar-cover, .hero-poster");
    if (box) { t.remove(); if (!box.querySelector(".no-image") && !box.classList.contains("hero-poster")) box.insertAdjacentHTML("afterbegin", '<div class="no-image">🎮</div>'); }
  }, true);

  function toast(msg, opts = {}) {
    const box = $("#toasts"); if (!box) return;
    const t = document.createElement("div");
    t.className = "toast" + (opts.err ? " err" : "");
    t.innerHTML = `<span>${esc(msg)}</span>`;
    if (opts.action) {
      const b = document.createElement("button");
      b.textContent = opts.action;
      b.onclick = () => { opts.onAction && opts.onAction(); t.remove(); };
      t.appendChild(b);
    }
    box.appendChild(t);
    setTimeout(() => t.remove(), opts.action ? 9000 : 3500);
  }
  const busy = (btn, on, label) => {
    if (!btn) return;
    if (on) { btn.dataset.label = btn.textContent; btn.textContent = label || "Загрузка…"; btn.disabled = true; }
    else { btn.textContent = btn.dataset.label || btn.textContent; btn.disabled = false; }
  };
  const api = async (url, opts) => {
    const r = await fetch(url, opts);
    if (r.status === 401) { location.href = "/admin"; throw new Error("auth"); }
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.error || "Ошибка запроса");
    return data;
  };
  const jsonPost = (url, body, method) => api(url, {
    method: method || "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {})
  });

  /* header */
  const header = $("#siteHeader");
  if (header) {
    const onScroll = () => header.classList.toggle("scrolled", scrollY > 10);
    addEventListener("scroll", onScroll, { passive: true }); onScroll();
    const burger = $("#burger");
    if (burger) burger.addEventListener("click", () => header.classList.toggle("open"));
    $$(".main-nav a").forEach(a => a.addEventListener("click", () => header.classList.remove("open")));
  }

  const io = new IntersectionObserver(es => es.forEach(e => {
    if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
  }), { threshold: .12 });
  $$(".reveal").forEach(el => io.observe(el));

  /* hero */
  const hero = $("#hero");
  if (hero) {
    const slides = $$(".hero-slide", hero);
    const dotsBox = $("#heroDots"), count = $("#heroCount");
    const DUR = 7000;
    let idx = 0, paused = false, start = performance.now();

    slides.forEach((s, i) => {
      const d = document.createElement("button");
      d.className = "hero-dot";
      d.setAttribute("aria-label", s.dataset.name);
      d.innerHTML = '<span class="fill"></span>';
      d.addEventListener("click", () => go(i, i > idx ? "next" : "prev", true));
      dotsBox.appendChild(d);
    });
    const dots = $$(".hero-dot", dotsBox);

    function paint() {
      slides.forEach((s, i) => s.classList.toggle("active", i === idx));
      dots.forEach((d, i) => { d.classList.toggle("active", i === idx); $(".fill", d).style.width = "0%"; });
      hero.style.setProperty("--acc", slides[idx].dataset.acc || "#C231C9");
      count.textContent = String(idx + 1).padStart(2, "0") + " / " + String(slides.length).padStart(2, "0");
    }
    function go(i, dir, manual) {
      hero.dataset.dir = dir || "next";
      idx = (i + slides.length) % slides.length;
      start = performance.now(); paint();
      if (manual && paused) $(".fill", dots[idx]).style.width = "100%";
    }
    function loop(now) {
      if (!paused && !document.hidden) {
        const p = Math.min(1, (now - start) / DUR);
        $(".fill", dots[idx]).style.width = (p * 100) + "%";
        if (p >= 1) go(idx + 1, "next");
      } else { start = now - parseFloat($(".fill", dots[idx]).style.width || 0) / 100 * DUR; }
      requestAnimationFrame(loop);
    }
    paint();
    if (!reduced) requestAnimationFrame(loop);
    else $(".fill", dots[0]).style.width = "100%";

    $("#heroPrev").addEventListener("click", () => go(idx - 1, "prev", true));
    $("#heroNext").addEventListener("click", () => go(idx + 1, "next", true));
    const pauseBtn = $("#heroPause");
    pauseBtn.addEventListener("click", () => {
      paused = !paused;
      pauseBtn.textContent = paused ? "▶" : "⏸";
      pauseBtn.setAttribute("aria-pressed", paused);
    });
    addEventListener("keydown", e => {
      if (/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
      if (!$(".modal-backdrop:not([hidden])") && e.key === "ArrowLeft") go(idx - 1, "prev", true);
      if (!$(".modal-backdrop:not([hidden])") && e.key === "ArrowRight") go(idx + 1, "next", true);
    });
    if (!reduced && matchMedia("(pointer:fine)").matches) {
      hero.addEventListener("mousemove", e => {
        const r = hero.getBoundingClientRect();
        const dx = (e.clientX - r.left) / r.width - .5, dy = (e.clientY - r.top) / r.height - .5;
        const stage = $(".hero-slide.active .hero-stage"), copy = $(".hero-slide.active .hero-copy");
        if (stage) stage.style.transform = `translate(${dx * 16}px,${dy * 10}px)`;
        if (copy) copy.style.transform = `translate(${dx * -6}px,${dy * -4}px)`;
      });
      hero.addEventListener("mouseleave", () => {
        const s = $(".hero-slide.active .hero-stage"), c = $(".hero-slide.active .hero-copy");
        if (s) s.style.transform = ""; if (c) c.style.transform = "";
      });
    }
    $$(".char-upload input").forEach(inp => inp.addEventListener("change", async () => {
      const f = inp.files[0]; if (!f) return;
      const fd = new FormData(); fd.append("file", f);
      try {
        await api("/api/character/" + inp.dataset.slug, { method: "POST", body: fd });
        toast("PNG загружен ✅"); setTimeout(() => location.reload(), 600);
      } catch (err) { if (err.message !== "auth") toast(err.message, { err: true }); }
    }));
    $$(".char-remove").forEach(btn => btn.addEventListener("click", async () => {
      try { await api("/api/character/" + btn.dataset.slug, { method: "DELETE" }); toast("PNG убран"); setTimeout(() => location.reload(), 500); }
      catch (err) { if (err.message !== "auth") toast(err.message, { err: true }); }
    }));
  }

  /* catalog */
  const grid = $("#gamesGrid");
  let applyFilters = () => {};
  if (grid) {
    const search = $("#searchInput"), sort = $("#sortSelect"), chips = $$("#genreChips .chip");
    const countEl = $("#resultCount"), empty = $("#emptyState");
    let genre = "";
    try {
      const saved = JSON.parse(localStorage.getItem(VIEW_KEY) || "null");
      if (saved) {
        search.value = saved.q || "";
        if (saved.sort) sort.value = saved.sort;
        genre = saved.genre || "";
        chips.forEach(c => c.classList.toggle("active", c.dataset.genre === genre));
      }
    } catch (e) {}

    const saveView = () => { try { localStorage.setItem(VIEW_KEY, JSON.stringify({ q: search.value, genre, sort: sort.value })); } catch (e) {} };

    applyFilters = function () {
      const q = search.value.trim().toLowerCase();
      const cards = $$(".game-card", grid);
      if (sort.value !== "manual") {
        cards.slice().sort((a, b) => {
          if (sort.value === "name") return a.dataset.name.localeCompare(b.dataset.name, "ru");
          if (sort.value === "year") return (b.dataset.year || "").localeCompare(a.dataset.year || "");
          return parseFloat(b.dataset.my) - parseFloat(a.dataset.my);
        }).forEach(c => grid.appendChild(c));
      }
      let shown = 0;
      $$(".game-card", grid).forEach(c => {
        const ok = (!q || c.dataset.name.includes(q) || c.dataset.genres.includes(q)) &&
                   (!genre || c.dataset.genres.split(",").map(s => s.trim()).includes(genre));
        c.style.display = ok ? "" : "none"; if (ok) shown++;
      });
      countEl.textContent = `Показано ${shown} из ${cards.length}`;
      empty.hidden = shown !== 0;
      saveView();
      syncDrag();
    };
    search.addEventListener("input", applyFilters);
    sort.addEventListener("change", applyFilters);
    chips.forEach(ch => ch.addEventListener("click", () => {
      chips.forEach(c => c.classList.remove("active")); ch.classList.add("active");
      genre = ch.dataset.genre; applyFilters();
    }));
    $("#resetView").addEventListener("click", () => {
      search.value = ""; genre = ""; sort.value = "manual";
      chips.forEach(c => c.classList.toggle("active", !c.dataset.genre));
      try { localStorage.removeItem(VIEW_KEY); } catch (e) {}
      const order = (window.GAMES || []).map(g => g.id);
      order.forEach(id => { const c = $(`.game-card[data-id="${id}"]`, grid); if (c) grid.appendChild(c); });
      applyFilters(); toast("Вид сброшен");
    });
  }

  /* drag-to-reorder */
  let dragEl = null;
  function syncDrag() {
    if (!grid || !GV.isAdmin) return;
    const manual = $("#sortSelect").value === "manual";
    $$(".game-card", grid).forEach(c => {
      c.draggable = manual;
      const h = $(".drag-handle", c); if (h) h.style.display = manual ? "" : "none";
    });
  }
  if (grid && GV.isAdmin) {
    grid.addEventListener("dragstart", e => {
      const card = e.target.closest(".game-card"); if (!card || !card.draggable) return;
      dragEl = card; card.classList.add("dragging");
      e.dataTransfer.effectAllowed = "move";
      try { e.dataTransfer.setData("text/plain", card.dataset.id); } catch (err) {}
    });
    grid.addEventListener("dragover", e => {
      if (!dragEl) return;
      e.preventDefault();
      const after = [...grid.querySelectorAll(".game-card:not(.dragging)")].find(c => {
        const r = c.getBoundingClientRect();
        return e.clientY < r.top + r.height / 2 && e.clientX < r.right;
      });
      $$(".drop-target", grid).forEach(c => c.classList.remove("drop-target"));
      if (after) { after.classList.add("drop-target"); grid.insertBefore(dragEl, after); }
      else grid.appendChild(dragEl);
    });
    grid.addEventListener("drop", e => e.preventDefault());
    grid.addEventListener("dragend", async () => {
      if (!dragEl) return;
      dragEl.classList.remove("dragging"); dragEl = null;
      $$(".drop-target", grid).forEach(c => c.classList.remove("drop-target"));
      const ids = $$(".game-card", grid).map(c => c.dataset.id);
      window.GAMES = ids.map(id => (window.GAMES || []).find(g => g.id === id)).filter(Boolean);
      try { await jsonPost("/api/games/reorder", { ids }); toast("Порядок полки сохранён ✅"); }
      catch (err) { if (err.message !== "auth") toast(err.message, { err: true }); }
    });
  }

  /* bulk selection */
  const bulkBar = $("#bulkBar");
  const picked = new Set();
  function syncBulk() {
    if (!bulkBar) return;
    $("#bulkCount").textContent = `Выбрано ${picked.size}`;
    bulkBar.hidden = picked.size === 0;
  }
  if (grid && GV.isAdmin) {
    grid.addEventListener("change", e => {
      const cb = e.target.closest(".pick"); if (!cb) return;
      const card = cb.closest(".game-card");
      if (cb.checked) picked.add(cb.dataset.id); else picked.delete(cb.dataset.id);
      card.classList.toggle("picked", cb.checked);
      syncBulk();
    });
    $("#bulkClear").addEventListener("click", () => {
      picked.clear();
      $$(".pick", grid).forEach(c => { c.checked = false; c.closest(".game-card").classList.remove("picked"); });
      syncBulk();
    });
    $("#bulkDelete").addEventListener("click", async () => {
      const ids = [...picked]; if (!ids.length) return;
      if (!confirm(`Удалить выбранные игры (${ids.length})?`)) return;
      try {
        const data = await jsonPost("/api/games/bulk-delete", { ids });
        ids.forEach(id => {
          const c = $(`.game-card[data-id="${id}"]`, grid);
          if (c) { c.style.transition = "opacity .3s,transform .3s"; c.style.opacity = 0; c.style.transform = "scale(.9)"; setTimeout(() => c.remove(), 300); }
        });
        window.GAMES = (window.GAMES || []).filter(g => !ids.includes(g.id));
        picked.clear(); syncBulk(); setTimeout(applyFilters, 320);
        toast(`Удалено: ${data.removed.length}`, {
          action: "Отменить",
          onAction: async () => {
            try {
              const all = await jsonPost("/api/games/bulk-restore", { items: data.removed });
              window.GAMES = all;
              data.removed.forEach(it => grid.insertAdjacentHTML("afterbegin", cardHTML(it.game)));
              applyFilters(); toast("Восстановлено ✅");
            } catch (err) { toast(err.message, { err: true }); }
          }
        });
      } catch (err) { if (err.message !== "auth") toast(err.message, { err: true }); }
    });
  }

  function cardHTML(g) {
    const admin = GV.isAdmin;
    return `<article class="game-card in" data-id="${esc(g.id)}" data-name="${esc(g.name.toLowerCase())}" data-genres="${esc((g.genres || "").toLowerCase())}" data-my="${g.my_rating}" data-year="${esc(g.year)}">
      ${admin ? `<label class="card-check" title="Выбрать"><input type="checkbox" class="pick" data-id="${esc(g.id)}"><span></span></label><span class="drag-handle" title="Перетащи, чтобы изменить порядок">⠿</span>` : ""}
      <a class="game-cover" href="/review/${esc(g.id)}">
        ${g.cover ? `<img src="${esc(g.cover)}" alt="${esc(g.name)}" data-alt="${esc(g.cover_alt || "")}">` : `<div class="no-image">🎮</div>`}
        <span class="card-rating">★ ${g.my_rating}</span>
        ${g.req_source === "Steam" ? `<span class="card-steam">STEAM</span>` : ""}
      </a>
      <div class="game-info">
        <h3 class="game-title">${esc(g.name)}</h3>
        <p class="game-meta">${esc(g.genres)} · ${esc(g.year)}</p>
        <div class="card-actions">
          <a href="/review/${esc(g.id)}" class="game-btn">Подробнее</a>
          ${admin ? `<button class="icon-btn edit-btn" data-id="${esc(g.id)}" title="Редактировать">✎</button><button class="icon-btn del-btn" data-id="${esc(g.id)}" title="Удалить">🗑</button>` : ""}
        </div>
      </div>
    </article>`;
  }

  /* admin CRUD */
  if (GV.isAdmin) {
    const modal = $("#gameModal");
    const F = id => $("#" + id);
    const getGame = id => (window.GAMES || []).find(g => g.id === id) || (window.GAME && window.GAME.id === id ? window.GAME : null);

    function fillForm(g) {
      F("f_id").value = g ? g.id : "";
      F("f_name").value = g ? g.name : "";
      F("f_genres").value = g ? g.genres : "";
      F("f_year").value = g ? g.year : "";
      F("f_cover").value = g ? g.cover : "";
      F("f_rating").value = g ? g.rating : 0;
      F("f_my").value = g ? g.my_rating : 8;
      F("f_steam").value = g && g.steam_appid ? g.steam_appid : "";
      F("f_quote").value = g ? (g.quote || "") : "";
      F("f_desc").value = g ? g.description : "";
      F("f_pros").value = g ? (g.pros || []).join("\n") : "";
      F("f_reqmin").value = g ? (g.req_min || "") : "";
      F("f_reqrec").value = g ? (g.req_rec || "") : "";
    }
    function openModal(game) {
      $("#modalTitle").textContent = game ? "Редактирование: " + game.name : "Новая игра";
      fillForm(game);
      modal.hidden = false; F("f_name").focus();
    }
    const closeModal = () => { modal.hidden = true; };
    $("#cancelModal").addEventListener("click", closeModal);
    modal.addEventListener("click", e => { if (e.target === modal) closeModal(); });
    addEventListener("keydown", e => { if (e.key === "Escape" && !modal.hidden) closeModal(); });

    document.addEventListener("click", e => {
      const add = e.target.closest("#addGame");
      const edit = e.target.closest(".edit-btn");
      const editPage = e.target.closest("#editGame");
      const del = e.target.closest(".del-btn");
      if (add) openModal(null);
      if (edit) openModal(getGame(edit.dataset.id));
      if (editPage) openModal(window.GAME);
      if (del) removeGame(del.dataset.id);
    });

    $("#rawgFill").addEventListener("click", async () => {
      const q = F("f_name").value.trim();
      if (!q) return toast("Сначала впиши название игры", { err: true });
      const btn = $("#rawgFill"); busy(btn, true, "Ищу в RAWG…");
      try {
        const g = await api("/api/rawg?q=" + encodeURIComponent(q));
        F("f_name").value = g.name; F("f_genres").value = g.genres;
        F("f_year").value = g.year; F("f_rating").value = g.rating;
        if (g.steam) { F("f_steam").value = g.steam; if (!F("f_cover").value) F("f_cover").value = `https://cdn.cloudflare.steamstatic.com/steam/apps/${g.steam}/library_600x900_2x.jpg`; }
        else if (!F("f_cover").value) F("f_cover").value = g.cover;
        toast("Данные подтянуты из RAWG ⚡");
      } catch (err) { if (err.message !== "auth") toast("В RAWG не найдено — заполни вручную", { err: true }); }
      finally { busy(btn, false); }
    });

    $("#steamFill").addEventListener("click", async () => {
      const id = F("f_id").value;
      if (!id) return toast("Сначала сохрани игру, потом подтяни требования", { err: true });
      const btn = $("#steamFill"); busy(btn, true, "Читаю Steam…");
      try {
        const g = await jsonPost(`/api/games/${id}/steam`, { steam: F("f_steam").value });
        fillForm(g);
        if (window.GAME && window.GAME.id === g.id) updateReview(g);
        if (grid) updateCard(g);
        toast("Требования загружены из Steam 🎮");
      } catch (err) { if (err.message !== "auth") toast(err.message, { err: true }); }
      finally { busy(btn, false); }
    });

    $("#saveGame").addEventListener("click", async () => {
      const id = F("f_id").value;
      const payload = {
        name: F("f_name").value, genres: F("f_genres").value, year: F("f_year").value,
        cover: F("f_cover").value, rating: F("f_rating").value, my_rating: F("f_my").value,
        steam: F("f_steam").value, quote: F("f_quote").value, description: F("f_desc").value,
        pros: F("f_pros").value, req_min: F("f_reqmin").value, req_rec: F("f_reqrec").value
      };
      if (!payload.name.trim() || !payload.description.trim())
        return toast("Название и описание обязательны", { err: true });
      const btn = $("#saveGame"); busy(btn, true, "Сохраняю…");
      try {
        const g = await jsonPost(id ? "/api/games/" + id : "/api/games", payload);
        closeModal(); toast(id ? "Обновлено ✅" : "Игра добавлена 🎮");
        if (window.GAME && window.GAME.id === g.id) updateReview(g);
        if (grid) id ? updateCard(g) : prependCard(g);
      } catch (err) { if (err.message !== "auth") toast(err.message, { err: true }); }
      finally { busy(btn, false); }
    });

    async function removeGame(id) {
      const g = getGame(id); if (!g) return;
      if (!confirm(`Удалить «${g.name}» с полки?`)) return;
      try {
        const data = await api("/api/games/" + id, { method: "DELETE" });
        const card = grid && $(`.game-card[data-id="${id}"]`, grid);
        if (card) { card.style.transition = "opacity .3s,transform .3s"; card.style.opacity = 0; card.style.transform = "scale(.9)"; setTimeout(() => { card.remove(); applyFilters(); }, 300); }
        window.GAMES = (window.GAMES || []).filter(x => x.id !== id);
        picked.delete(id); syncBulk();
        toast(`«${g.name}» удалена`, {
          action: "Отменить",
          onAction: async () => {
            try { const gg = await jsonPost("/api/games/restore", data); prependCard(gg, data.index); toast("Восстановлено ✅"); }
            catch (err) { toast(err.message, { err: true }); }
          }
        });
      } catch (err) { if (err.message !== "auth") toast(err.message, { err: true }); }
    }

    function prependCard(g, index) {
      if (!grid) return;
      window.GAMES = window.GAMES || [];
      window.GAMES.splice(index ?? 0, 0, g);
      grid.insertAdjacentHTML("afterbegin", cardHTML(g));
      applyFilters();
    }
    function updateCard(g) {
      const i = (window.GAMES || []).findIndex(x => x.id === g.id);
      if (i > -1) window.GAMES[i] = g;
      if (!grid) return;
      const card = $(`.game-card[data-id="${g.id}"]`, grid); if (!card) return;
      const fresh = document.createElement("div");
      fresh.innerHTML = cardHTML(g);
      const node = fresh.firstElementChild;
      node.classList.add("in");
      card.replaceWith(node);
      applyFilters();
    }

    const sync = $("#steamSync");
    if (sync) sync.addEventListener("click", async () => {
      busy(sync, true, "Опрашиваю Steam…");
      try {
        const res = await jsonPost("/api/steam/sync", {});
        window.GAMES = res.games;
        res.games.forEach(g => { const c = $(`.game-card[data-id="${g.id}"]`, grid); if (c) { const d = document.createElement("div"); d.innerHTML = cardHTML(g); d.firstElementChild.classList.add("in"); c.replaceWith(d.firstElementChild); } });
        applyFilters();
        toast(`Steam: обновлено ${res.ok}, без данных ${res.fail}`);
      } catch (err) { if (err.message !== "auth") toast(err.message, { err: true }); }
      finally { busy(sync, false); }
    });

    const pull = $("#steamPull");
    if (pull) pull.addEventListener("click", async () => {
      busy(pull, true, "Читаю Steam…");
      try {
        const g = await jsonPost(`/api/games/${window.GAME.id}/steam`, {});
        updateReview(g); toast("Требования обновлены из Steam 🎮");
      } catch (err) { if (err.message !== "auth") toast(err.message, { err: true }); }
      finally { busy(pull, false); }
    });
  }

  /* системные требования: полный разбор строк + чипы ОЗУ / Диск / VRAM */
  function specRender(text) {
    const lines = String(text || "").split("\n").map(l => l.trim()).filter(Boolean);
    const specs = { ram: "", disk: "", vram: "" };
    if (!lines.length) return { html: '<div class="spec-note muted">Данные не загружены</div>', specs };
    const html = lines.map(l => {
      const i = l.indexOf(":");
      if (i > 0 && i < 40) {
        const k = l.slice(0, i).trim(), v = l.slice(i + 1).trim(), kl = k.toLowerCase();
        if ((kl.includes("память") || kl === "memory" || kl === "ram") && !specs.ram)
          specs.ram = v.replace(/\s*(ОЗУ|RAM)\s*$/i, "").trim();
        if ((kl.includes("диске") || kl.includes("storage") || kl.includes("hard")) && !specs.disk)
          specs.disk = v.replace(/\s*(available space|доступного места)\s*$/i, "").trim();
        if ((kl.includes("видеокарта") || kl.includes("graphics") || kl.includes("video")) && !specs.vram) {
          const m = v.match(/(\d+(?:[.,]\d+)?)\s*(GB|ГБ|MB|МБ)\s*(?:of\s+)?(?:Video\s*RAM|VRAM|видеопамяти)/i)
                 || v.match(/with\s+(\d+(?:[.,]\d+)?)\s*(GB|ГБ|MB|МБ)/i)
                 || v.match(/(\d+)\s*(GB|ГБ)\b/);
          if (m) specs.vram = m[1] + " " + m[2].toUpperCase();
        }
        return `<div class="spec-row"><span class="spec-k">${esc(k)}</span><span class="spec-v">${esc(v)}</span></div>`;
      }
      return `<div class="spec-note">${esc(l)}</div>`;
    }).join("");
    return { html, specs };
  }
  function chipsHTML(s) {
    const c = [];
    if (s.ram) c.push(`<span class="spec-chip"><b>ОЗУ</b>${esc(s.ram)}</span>`);
    if (s.disk) c.push(`<span class="spec-chip"><b>Диск</b>${esc(s.disk)}</span>`);
    if (s.vram) c.push(`<span class="spec-chip"><b>VRAM</b>${esc(s.vram)}</span>`);
    return c.join("");
  }
  function updateReview(g) {
    window.GAME = g;
    const set = (f, v) => { const el = $(`[data-f="${f}"]`); if (el) el.textContent = v; };
    set("name", g.name); set("genres", g.genres); set("year", g.year);
    set("rating", g.rating); set("my_rating", g.my_rating); set("description", g.description);
    set("quote", g.quote ? "«" + g.quote + "»" : "");
    document.title = g.name + " — GameVault";
    const cover = $("#reviewCover");
    if (cover) cover.innerHTML = g.cover ? `<img src="${esc(g.cover)}" alt="${esc(g.name)}" data-alt="${esc(g.cover_alt || "")}">` : `<div class="no-image">🎮</div>`;
    const link = $("#steamLink");
    if (link) { link.hidden = !g.steam_appid; if (g.steam_appid) link.href = `https://store.steampowered.com/app/${g.steam_appid}/`; }
    const pros = $("#prosList");
    if (pros) { pros.innerHTML = (g.pros || []).map(p => `<li>✅ ${esc(p)}</li>`).join(""); $("#prosSection").hidden = !(g.pros || []).length; }
    const min = specRender(g.req_min), rec = specRender(g.req_rec);
    const rmin = $("#reqMin"), rrec = $("#reqRec"), rminC = $("#reqMinChips"), rrecC = $("#reqRecChips"), src = $("#reqSource");
    if (rmin) rmin.innerHTML = min.html;
    if (rrec) rrec.innerHTML = rec.html;
    if (rminC) rminC.innerHTML = chipsHTML(min.specs);
    if (rrecC) rrecC.innerHTML = chipsHTML(rec.specs);
    if (src) src.textContent = g.req_source ? `Источник: ${g.req_source}${g.req_updated ? " · " + g.req_updated : ""}` : "";
    const rt = $("#ratingText");
    if (rt) rt.textContent = g.my_rating >= 9.5 ? "Шедевр! Обязательно к прохождению."
      : g.my_rating >= 8 ? "Отличная игра, рекомендую."
      : g.my_rating >= 6 ? "Хорошая игра, стоит попробовать." : "Неплохо, но есть варианты лучше.";
  }

  if (grid) { applyFilters(); syncBulk(); }
})();

/* ===== Страница «Подбор игр»: живой подбор через C++-модуль ===== */
(function () {
  "use strict";
  const page = document.getElementById("pickPage");
  if (!page) return;

  const $ = s => page.querySelector(s);
  const $$ = s => Array.from(page.querySelectorAll(s));
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  const grid = $("#pickGrid"), empty = $("#pickEmpty");
  const countEl = $("#pickCount"), engineEl = $("#pickEngine");
  const chips = $$("#pickGenres .pick-chip");
  const minInput = $("#pickMin"), minVal = $("#pickMinVal");
  const segs = $$("#pickK button");
  const runBtn = $("#pickRun"), resetBtn = $("#pickReset");

  let selected = new Set();
  let minimum = 0;
  let k = 6;
  let seq = 0;
  let controller = null;
  let timer = null;

  // восстановление состояния из адреса страницы
  const params = new URLSearchParams(location.search);
  (params.get("genres") || "").split(",").map(s => s.trim()).filter(Boolean).forEach(g => selected.add(g));
  if (params.get("min")) minimum = Math.max(0, Math.min(10, parseFloat(params.get("min")) || 0));
  if (params.get("k")) k = Math.max(1, Math.min(12, parseInt(params.get("k"), 10) || 6));

  function syncUI() {
    chips.forEach(c => c.classList.toggle("active", selected.has(c.dataset.genre)));
    minInput.value = String(minimum);
    minVal.textContent = String(minimum);
    segs.forEach(b => b.classList.toggle("active", parseInt(b.dataset.k, 10) === k));
  }

  function cardHTML(g) {
    const pct = Math.round((g.score || 0) * 100);
    return `<article class="game-card pick-card">
      <a class="game-cover" href="/review/${esc(g.id)}">
        ${g.cover ? `<img src="${esc(g.cover)}" alt="${esc(g.name)}" loading="lazy" data-alt="${esc(g.cover_alt || "")}">` : `<div class="no-image">🎮</div>`}
        <span class="card-rating">★ ${esc(g.my_rating)}</span>
      </a>
      <div class="game-info">
        <h3 class="game-title">${esc(g.name)}</h3>
        <p class="game-meta">${esc(g.genres)} · ${esc(g.year)}</p>
        <span class="match-score">совпадение ${pct}%</span>
        <div class="card-actions"><a class="game-btn" href="/review/${esc(g.id)}">Подробнее</a></div>
      </div>
    </article>`;
  }

  async function run() {
    const my = ++seq;
    if (controller) controller.abort();
    controller = new AbortController();
    grid.classList.add("is-loading");
    runBtn.disabled = true;

    const qs = new URLSearchParams();
    qs.set("genres", Array.from(selected).join(","));
    qs.set("min", String(minimum));
    qs.set("k", String(k));

    try {
      const r = await fetch("/api/pick?" + qs.toString(), { signal: controller.signal });
      const data = await r.json();
      if (my !== seq) return;
      const games = data.games || [];
      grid.innerHTML = games.map(cardHTML).join("");
      empty.hidden = games.length > 0;
      countEl.textContent = `Найдено ${games.length} из ${data.total}`;
      const eng = data.engine || {};
      const isCpp = eng.engine === "cpp";
      engineEl.classList.toggle("cpp", isCpp);
      engineEl.classList.toggle("py", !isCpp);
      engineEl.textContent = isCpp
        ? `⚙ рассчитано на C++ · ${eng.ms} мс`
        : `🐍 резервный Python · ${eng.ms} мс`;
      history.replaceState(null, "", "/pick?" + qs.toString());
    } catch (e) {
      if (e.name === "AbortError" || my !== seq) return;
      countEl.textContent = "Не удалось получить подбор — попробуй ещё раз";
    } finally {
      if (my === seq) { grid.classList.remove("is-loading"); runBtn.disabled = false; }
    }
  }

  function schedule() { clearTimeout(timer); timer = setTimeout(run, 260); }

  chips.forEach(c => c.addEventListener("click", () => {
    const g = c.dataset.genre;
    if (selected.has(g)) selected.delete(g); else selected.add(g);
    syncUI(); schedule();
  }));

  minInput.addEventListener("input", () => {
    minimum = parseFloat(minInput.value) || 0;
    minVal.textContent = String(minimum);
    schedule();
  });

  segs.forEach(b => b.addEventListener("click", () => {
    k = parseInt(b.dataset.k, 10);
    syncUI(); schedule();
  }));

  $$(".pick-preset").forEach(b => b.addEventListener("click", () => {
    selected = new Set((b.dataset.genres || "").split(",").map(s => s.trim()).filter(Boolean));
    minimum = parseFloat(b.dataset.min) || 0;
    syncUI(); run();
  }));

  runBtn.addEventListener("click", run);
  resetBtn.addEventListener("click", () => {
    selected.clear(); minimum = 0; k = 6;
    syncUI(); run();
  });

  syncUI();
  if (location.search) run();
})();