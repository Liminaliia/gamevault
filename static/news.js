/* ===== Лента новостей GameVault ===== */
(function () {
  "use strict";
  const page = document.getElementById("newsPage");
  if (!page) return;

  const $ = s => page.querySelector(s);
  const $$ = s => Array.from(page.querySelectorAll(s));
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const isAdmin = document.body.dataset.admin === "1";

  const feed = $("#newsFeed"), feedEmpty = $("#newsEmpty");
  const salesRow = $("#salesRow"), salesEmpty = $("#salesEmpty");
  const search = $("#newsSearch"), onlyUnread = $("#onlyUnread");
  const chips = $$("#newsFilters .chip");
  const statusEl = $("#checkStatus");
  const checkBtn = $("#checkPrices"), markAllBtn = $("#markAll"), clearBtn = $("#clearEvents");

  const ICONS = { sale: "🏷", price: "💰", sale_end: "⏳", create: "✨", update: "✎", delete: "🗑",
                  restore: "↩", bulk_delete: "🧹", steam: "⚙", character: "🖼" };
  const LABELS = { sale: "Скидка", price: "Цена", sale_end: "Скидка закончилась", create: "Добавление",
                   update: "Изменение", delete: "Удаление", restore: "Восстановление",
                   bulk_delete: "Массовое удаление", steam: "Steam", character: "Персонаж" };

  let state = { events: [], unread: 0, sales: [], total: 0, checked: 0, status: {} };
  try {
    const tag = document.getElementById("news-data");
    if (tag) state = Object.assign(state, JSON.parse(tag.textContent));
  } catch (e) {}

  let kind = "";
  let pollTimer = null;
  let busy = false;

  function toast(msg, err) {
    const box = document.getElementById("toasts");
    if (!box) return;
    const t = document.createElement("div");
    t.className = "toast" + (err ? " err" : "");
    t.innerHTML = `<span>${esc(msg)}</span>`;
    box.appendChild(t);
    setTimeout(() => t.remove(), 3500);
  }

  function plural(n, one, few, many) {
    const v = Math.abs(n) % 100, v1 = v % 10;
    if (v > 10 && v < 20) return many;
    if (v1 > 1 && v1 < 5) return few;
    return v1 === 1 ? one : many;
  }

  function ago(ts) {
    const d = Math.max(0, Math.floor(Date.now() / 1000 - ts));
    if (d < 60) return "только что";
    if (d < 3600) { const m = Math.floor(d / 60); return `${m} ${plural(m, "минуту", "минуты", "минут")} назад`; }
    if (d < 86400) { const h = Math.floor(d / 3600); return `${h} ${plural(h, "час", "часа", "часов")} назад`; }
    if (d < 604800) { const n = Math.floor(d / 86400); return `${n} ${plural(n, "день", "дня", "дней")} назад`; }
    const dt = new Date(ts * 1000);
    return dt.toLocaleDateString("ru-RU");
  }

  function when(ts) {
    return new Date(ts * 1000).toLocaleString("ru-RU", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
  }

  function eventHTML(e) {
    const m = e.meta || {};
    const label = e.label || LABELS[e.kind] || "Событие";
    const fields = (m.fields && (e.kind === "update" || e.kind === "steam"))
      ? `<div class="news-fields">${m.fields.map(f => `<span class="news-field">${esc(f)}</span>`).join("")}</div>` : "";
    const price = (["sale", "price", "sale_end"].includes(e.kind) && m.new_text)
      ? `<div class="news-price">
           ${m.discount ? `<span class="news-off">−${esc(m.discount)}%</span>` : ""}
           ${m.old_text ? `<span class="news-old">${esc(m.old_text)}</span>` : ""}
           <span class="news-new">${esc(m.new_text)}</span>
         </div>` : "";
    const thumb = e.cover
      ? `<a class="news-thumb" href="/review/${esc(e.game_id)}"><img src="${esc(e.cover)}" alt="${esc(e.game_name)}" loading="lazy" data-alt="${esc(e.cover_alt || "")}"></a>` : "";
    return `<li class="news-item kind-${esc(e.kind)} ${e.read ? "" : "unread"}" data-id="${esc(e.id)}" data-kind="${esc(e.kind)}">
      <span class="news-node" aria-hidden="true"></span>
      <article class="news-card">
        <div class="news-icon" aria-hidden="true">${ICONS[e.kind] || "🖼"}</div>
        ${thumb}
        <div class="news-body">
          <div class="news-top">
            <span class="news-kind">${esc(label)}</span>
            <time class="news-time" data-ts="${e.ts}" title="${esc(when(e.ts))}">${esc(ago(e.ts))}</time>
          </div>
          <h4 class="news-title">${esc(e.title)}</h4>
          ${e.text ? `<p class="news-text">${esc(e.text)}</p>` : ""}
          ${fields}${price}
          <div class="news-actions">
            ${e.steam_appid ? `<a class="steam-chip" href="https://store.steampowered.com/app/${esc(e.steam_appid)}/" target="_blank" rel="noopener">В Steam ↗</a>` : ""}
            ${e.game_id ? `<a class="news-link" href="/review/${esc(e.game_id)}">Открыть обзор</a>` : ""}
            ${e.read ? "" : `<button class="news-mini news-read" type="button">Прочитано</button>`}
            ${isAdmin ? `<button class="news-mini danger news-del" type="button" title="Удалить событие">✕</button>` : ""}
          </div>
        </div>
      </article>
    </li>`;
  }

  function saleHTML(s) {
    const p = s.price || {};
    return `<article class="sale-card">
      <a class="sale-cover" href="/review/${esc(s.id)}">
        ${s.cover ? `<img src="${esc(s.cover)}" alt="${esc(s.name)}" loading="lazy" data-alt="${esc(s.cover_alt || "")}">` : `<div class="no-image">🎮</div>`}
        <span class="sale-off">−${esc(p.discount)}%</span>
      </a>
      <div class="sale-body">
        <h4 class="sale-name">${esc(s.name)}</h4>
        <div class="sale-prices">
          <span class="sale-old">${esc(p.initial_text)}</span>
          <span class="sale-new">${esc(p.final_text)}</span>
        </div>
        <a class="steam-chip full" href="https://store.steampowered.com/app/${esc(s.steam_appid)}/" target="_blank" rel="noopener">Купить в Steam ↗</a>
      </div>
    </article>`;
  }

  function renderFeed() {
    const q = search.value.trim().toLowerCase();
    const list = state.events.filter(e => {
      if (kind && e.kind !== kind) {
        if (kind === "sale" && (e.kind === "price" || e.kind === "sale_end")) { /* входит в группу скидок */ }
        else if (kind === "delete" && e.kind === "bulk_delete") { /* входит */ }
        else if (kind === "create" && e.kind === "restore") { /* входит */ }
        else return false;
      }
      if (onlyUnread.checked && e.read) return false;
      if (q) {
        const hay = `${e.title} ${e.text || ""} ${e.game_name || ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
    feed.innerHTML = list.map(eventHTML).join("");
    feedEmpty.hidden = list.length > 0;
    feedEmpty.textContent = state.events.length
      ? "Под этот фильтр ничего не подошло. Попробуй сбросить поиск или выбрать «Все»."
      : "Пока тихо. Добавь или измени игру в каталоге — событие появится здесь.";
  }

  function renderSales() {
    salesRow.innerHTML = state.sales.map(saleHTML).join("");
    salesEmpty.hidden = state.sales.length > 0;
    salesRow.hidden = state.sales.length === 0;
  }

  function renderStats() {
    $("#statTotal").textContent = state.total;
    $("#statUnread").textContent = state.unread;
    $("#statSales").textContent = state.sales.length;
    $("#statChecked").textContent = state.checked;
    const badge = document.getElementById("navBadge");
    const link = Array.from(document.querySelectorAll(".main-nav a")).find(a => a.getAttribute("href") === "/news");
    if (state.unread > 0) {
      if (badge) badge.textContent = state.unread;
      else if (link) {
        const b = document.createElement("span");
        b.className = "nav-badge"; b.id = "navBadge"; b.textContent = state.unread;
        link.appendChild(b);
      }
    } else if (badge) badge.remove();

    const st = state.status || {};
    if (st.running) {
      statusEl.className = "news-status busy";
      statusEl.textContent = `Проверяю цены в Steam… ${st.checked || 0} из ${st.total || 0}`;
      if (checkBtn) { checkBtn.disabled = true; checkBtn.textContent = "⏳ Проверяю…"; }
    } else {
      statusEl.className = "news-status";
      statusEl.textContent = st.last
        ? `Последняя проверка: ${when(st.last)}`
        : "Цены ещё не проверялись";
      if (checkBtn) { checkBtn.disabled = false; checkBtn.textContent = "🔎 Проверить скидки"; }
    }
  }

  function renderAll() { renderStats(); renderSales(); renderFeed(); }

  async function api(url, opts) {
    const r = await fetch(url, opts);
    if (r.status === 401) { location.href = "/admin"; throw new Error("auth"); }
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.error || "Ошибка запроса");
    return data;
  }
  const post = (url, body) => api(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });

  async function refresh(silent) {
    if (busy) return;
    busy = true;
    try {
      const data = await api("/api/events");
      const before = state.events.length;
      state = Object.assign(state, data);
      renderAll();
      if (!silent && data.events.length > before) toast("Появились новые события");
      schedule(data.status && data.status.running ? 2000 : 15000);
    } catch (e) {
      if (e.message !== "auth") schedule(20000);
    } finally { busy = false; }
  }

  function schedule(ms) {
    clearTimeout(pollTimer);
    pollTimer = setTimeout(() => { if (!document.hidden) refresh(true); else schedule(15000); }, ms);
  }

  search.addEventListener("input", renderFeed);
  onlyUnread.addEventListener("change", renderFeed);
  chips.forEach(c => c.addEventListener("click", () => {
    chips.forEach(x => x.classList.remove("active"));
    c.classList.add("active");
    kind = c.dataset.kind;
    renderFeed();
  }));

  feed.addEventListener("click", async ev => {
    const item = ev.target.closest(".news-item");
    if (!item) return;
    const id = item.dataset.id;
    if (ev.target.closest(".news-del")) {
      if (!confirm("Удалить это событие из ленты?")) return;
      try {
        await api("/api/events/" + id, { method: "DELETE" });
        state.events = state.events.filter(e => e.id !== id);
        state.total = state.events.length;
        state.unread = state.events.filter(e => !e.read).length;
        renderAll();
        toast("Событие удалено");
      } catch (e) { if (e.message !== "auth") toast(e.message, true); }
      return;
    }
    if (ev.target.closest(".news-read") || (!ev.target.closest("a") && !ev.target.closest("button"))) {
      const e = state.events.find(x => x.id === id);
      if (!e || e.read) return;
      e.read = true;
      state.unread = Math.max(0, state.unread - 1);
      renderAll();
      try { await post("/api/events/read", { ids: [id] }); } catch (err) {}
    }
  });

  markAllBtn.addEventListener("click", async () => {
    if (!state.unread) { toast("Новых событий нет"); return; }
    state.events.forEach(e => { e.read = true; });
    state.unread = 0;
    renderAll();
    try { await post("/api/events/read", { all: true }); toast("Все события отмечены прочитанными"); }
    catch (e) { if (e.message !== "auth") toast(e.message, true); }
  });

  if (clearBtn) clearBtn.addEventListener("click", async () => {
    if (!state.events.length) { toast("Лента уже пуста"); return; }
    if (!confirm("Очистить всю ленту событий? Отменить это будет нельзя.")) return;
    try {
      await post("/api/events/clear", {});
      state.events = []; state.total = 0; state.unread = 0;
      renderAll(); toast("Лента очищена");
    } catch (e) { if (e.message !== "auth") toast(e.message, true); }
  });

  if (checkBtn) checkBtn.addEventListener("click", async () => {
    checkBtn.disabled = true;
    try {
      const r = await post("/api/prices/check", {});
      state.status = Object.assign({}, state.status, { running: true, checked: 0, total: state.checked || 0 });
      renderStats();
      toast(r.started ? "Проверяю цены в Steam…" : "Проверка уже идёт");
      schedule(1500);
    } catch (e) {
      checkBtn.disabled = false;
      if (e.message !== "auth") toast(e.message, true);
    }
  });

  document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(true); });
  setInterval(() => {
    $$(".news-time").forEach(t => { const ts = parseFloat(t.dataset.ts); if (ts) t.textContent = ago(ts); });
  }, 30000);

  renderAll();
  schedule(state.status && state.status.running ? 1500 : 15000);
})();