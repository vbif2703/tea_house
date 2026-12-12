(() => {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const rub = n => Number(n).toLocaleString("ru-RU") + " ₽";

  if (typeof DATA === "undefined" || !DATA.items) {
    $("#menu").innerHTML = '<div class="empty">Данные меню не загрузились.</div>';
    return;
  }

  const items = DATA.items;
  const byId = Object.fromEntries(items.map(i => [i.id, i]));
  const KEY = "tea-town-v5";

  const refs = {
    chips: $("#chips"), nav: $("#navLinks"), tray: $("#tray"), scrim: $("#scrim"),
    toasts: $("#toasts"), modal: $("#receipt"), cartCount: $("#cartCount"),
    trayBody: $("#trayBody"), trayTotal: $("#trayTotal"), counter: $("#counter"),
    priceOut: $("#priceOut"), densityOut: $("#densityOut"), q: $("#q"),
    sort: $("#sort"), price: $("#price"), density: $("#density"),
    stock: $("#stock"), list: $("#listView"), theme: $("#themeBtn"),
    menu: $("#menu")
  };

  const maxPrice = +refs.price.max || 4500;
  const minPrice = +refs.price.min || 140;

  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) {}

  const state = Object.assign({
    q: "", cat: "all", sort: "default", price: maxPrice, density: 280,
    stock: false, list: false, theme: "night", cart: {}, page: 1
  }, saved);

  if (!state.cart || typeof state.cart !== "object") state.cart = {};
  Object.keys(state.cart).forEach(id => {
    const r = state.cart[id];
    if (!byId[id] || !r || !(r.qty > 0)) delete state.cart[id];
    else r.qty = Math.min(50, Math.floor(r.qty));
  });
  if (state.cat !== "all" && !DATA.sections.includes(state.cat)) state.cat = "all";
  state.price = Math.min(maxPrice, Math.max(minPrice, +state.price || maxPrice));
  state.density = Math.min(420, Math.max(200, +state.density || 280));

  let saveTimer = 0;
  const save = () => {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => {
      try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (e) {}
    }, 250);
  };

  const slug = s => "s-" + s.replace(/[^a-zа-я0-9]+/gi, "-").toLowerCase();
  const tagClass = t => t === "хит" ? "hit" : t === "веган" ? "veg" : t === "острое" ? "hot" : "";
  const plural = n => {
    const a = n % 10, b = n % 100;
    if (a === 1 && b !== 11) return "позиция";
    if (a >= 2 && a <= 4 && (b < 12 || b > 14)) return "позиции";
    return "позиций";
  };

  let filteredCache = null;
  let filteredCacheKey = "";

  function getFiltered() {
    const key = `${state.q}|${state.cat}|${state.sort}|${state.price}|${state.stock}`;
    if (filteredCacheKey === key && filteredCache) return filteredCache;

    const q = state.q.trim().toLowerCase();
    let list = items.filter(i =>
      (state.cat === "all" || i.section === state.cat) &&
      i.price <= state.price &&
      (!state.stock || i.available) &&
      (!q || (i.name + " " + i.desc + " " + i.tags.join(" ") + " " + i.section).toLowerCase().includes(q)));

    const cmp = {
      "price-asc": (a, b) => a.price - b.price,
      "price-desc": (a, b) => b.price - a.price,
      "time": (a, b) => a.minutes - b.minutes,
      "name": (a, b) => a.name.localeCompare(b.name, "ru")
    }[state.sort];

    filteredCache = cmp ? list.sort(cmp) : list;
    filteredCacheKey = key;
    return filteredCache;
  }

  const PAGE_SIZE = 12;

  function cardHTML(i) {
    const qty = state.cart[i.id] ? state.cart[i.id].qty : 1;
    const tags = i.tags.map(t => `<span class="tag ${tagClass(t)}">${t}</span>`).join("");
    const sizes = `(max-width:900px) 50vw, ${state.density}px`;
    const srcset = i.srcset ? ` srcset="${i.srcset}" sizes="${sizes}"` : "";
    return `<article class="card${i.available ? "" : " out"}" data-id="${i.id}">
      <div class="ph">
        <img src="${i.img}"${srcset} alt="${i.name}" width="${i.w}" height="${i.h}" loading="lazy" decoding="async">
        <span class="time">${i.minutes} мин</span><span class="price">${rub(i.price)}</span>
      </div>
      <div class="body">
        <h3>${i.name}</h3>
        <div class="tags">${tags}<span class="tag">${i.unit}</span></div>
        <p>${i.desc}</p>
        ${i.available ? "" : `<div class="out-note">Нет ингредиентов: <b>${i.missing.join(", ")}</b></div>`}
        <div class="buy">
          <div class="step">
            <button type="button" data-step="-1" aria-label="Меньше">−</button>
            <span data-qty>${qty}</span>
            <button type="button" data-step="1" aria-label="Больше">+</button>
          </div>
          <button class="add" type="button"${i.available ? "" : " disabled"}>${i.available ? (i.ceremony ? "Забронировать" : "В заказ") : "Закончилось"}</button>
        </div>
      </div>
    </article>`;
  }

  let renderFrame = 0;
  let searchTimer = 0;

  function render() {
    const list = getFiltered();
    const totalPages = Math.ceil(list.length / PAGE_SIZE);
    const page = Math.min(state.page, totalPages) || 1;
    const start = (page - 1) * PAGE_SIZE;
    const pageItems = list.slice(start, start + PAGE_SIZE);

    refs.counter.textContent = `${list.length} ${plural(list.length)} · страница ${page} из ${totalPages || 1}`;
    refs.menu.classList.toggle("list", state.list);

    if (!pageItems.length) {
      refs.menu.innerHTML = '<div class="empty">Ничего не нашлось.</div>';
      return;
    }

    const groups = new Map();
    for (const i of pageItems) {
      let g = groups.get(i.section);
      if (!g) groups.set(i.section, g = []);
      g.push(i);
    }

    let html = "";
    for (const [section, rows] of groups) {
      html += `<section id="${slug(section)}"><header class="section-head"><h2>${section}</h2><span class="rule"></span><p>${rows.length} ${plural(rows.length)}</p></header><div class="grid">${rows.map(cardHTML).join("")}</div></section>`;
    }

    if (totalPages > 1) {
      html += '<div class="pagination">';
      for (let p = 1; p <= totalPages; p++) {
        html += `<button class="page-btn${p === page ? " active" : ""}" data-page="${p}">${p}</button>`;
      }
      html += '</div>';
    }

    refs.menu.innerHTML = html;

    requestAnimationFrame(() => {
      $$(".card", refs.menu).forEach((c, k) => {
        setTimeout(() => c.classList.add("in"), k * 30);
      });
    });
  }

  const scheduleRender = () => {
    if (renderFrame) return;
    renderFrame = requestAnimationFrame(() => {
      renderFrame = 0;
      render();
    });
  };

  function toast(text, label, action) {
    const el = document.createElement("div");
    el.className = "toast";
    const span = document.createElement("span");
    span.textContent = text;
    el.appendChild(span);
    if (label) {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = label;
      b.addEventListener("click", () => { action(); el.remove(); }, { once: true });
      el.appendChild(b);
    }
    refs.toasts.appendChild(el);
    setTimeout(() => el.remove(), label ? 6000 : 2400);
  }

  const total = () => Object.entries(state.cart).reduce((s, [id, r]) => s + byId[id].price * r.qty, 0);
  const count = () => Object.values(state.cart).reduce((s, r) => s + r.qty, 0);

  function paintCart() {
    refs.cartCount.textContent = count();
    refs.trayTotal.textContent = rub(total());
    const rows = Object.entries(state.cart);
    refs.trayBody.innerHTML = rows.length ? rows.map(([id, r]) => {
      const i = byId[id];
      return `<div class="line" data-id="${id}">
        <img src="${i.img}" alt="" width="64" height="56" loading="lazy">
        <div><b>${i.name}</b><small>${rub(i.price)} / ${i.unit}${i.ceremony ? " · гостей" : ""}</small>
          <div class="step"><button type="button" data-cart="-1" aria-label="Меньше">−</button><span>${r.qty}</span><button type="button" data-cart="1" aria-label="Больше">+</button></div>
        </div><span class="sum">${rub(i.price * r.qty)}</span></div>`;
    }).join("") : '<div class="empty">Пока пусто.</div>';
  }

  function addToCart(id, qty) {
    const i = byId[id];
    if (!i || !i.available) return;
    const row = state.cart[id] || { qty: 0 };
    row.qty = Math.min(50, row.qty + qty);
    state.cart[id] = row;
    save();
    paintCart();
    toast(`${i.name} × ${qty} — в заказе`, "Открыть", openTray);
  }

  function setQty(id, qty) {
    if (!state.cart[id]) return;
    if (qty <= 0) {
      const backup = state.cart[id];
      delete state.cart[id];
      toast(`${byId[id].name} убран`, "Вернуть", () => {
        state.cart[id] = backup;
        save();
        paintCart();
      });
    } else {
      state.cart[id].qty = Math.min(50, qty);
    }
    save();
    paintCart();
  }

  const syncLock = () => document.body.classList.toggle("locked", refs.tray.classList.contains("open") || !refs.modal.hidden);

  function openTray() {
    refs.tray.classList.add("open");
    refs.tray.setAttribute("aria-hidden", "false");
    refs.scrim.hidden = false;
    syncLock();
    $("#trayClose").focus({ preventScroll: true });
  }

  function closeTray() {
    refs.tray.classList.remove("open");
    refs.tray.setAttribute("aria-hidden", "true");
    refs.scrim.hidden = true;
    syncLock();
  }

  let lastReceipt = "", lastFocus = null;

  function closeReceipt() {
    if (refs.modal.hidden) return;
    refs.modal.hidden = true;
    syncLock();
    if (lastFocus && document.contains(lastFocus)) lastFocus.focus({ preventScroll: true });
  }

  function checkout() {
    if (!count()) { toast("Сначала добавьте хотя бы одну позицию"); return; }
    const now = new Date(), pad = n => String(n).padStart(2, "0"), rule = "-".repeat(34);
    const id = "TEA-" + Math.floor(now.getTime() / 1000) + "-" + Math.floor(100000 + Math.random() * 899999);
    let text = `ЧЕК N ${id}\n${DATA.house.name.toUpperCase()}\nКЛИЕНТ: Гость\nВРЕМЯ: ${pad(now.getDate())}.${pad(now.getMonth() + 1)}.${now.getFullYear()} ${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}\n${rule}\n`;
    for (const [cid, r] of Object.entries(state.cart)) {
      const i = byId[cid];
      text += `РАЗДЕЛ: ${i.section}\nПОЗИЦИЯ: ${i.name}\nКОЛИЧЕСТВО: ${r.qty} ${i.unit}\nЦЕНА: ${i.price} руб.\nИТОГО: ${i.price * r.qty} руб.\n${rule}\n`;
    }
    text += `ПОЗИЦИЙ: ${count()}\nВСЕГО К ОПЛАТЕ: ${total()} руб.\nСТАТУС: ПРИНЯТО\n`;
    lastReceipt = text;
    lastFocus = document.activeElement;
    $("#receiptText").textContent = text;
    refs.modal.hidden = false;
    syncLock();
    $("#receiptClose").focus({ preventScroll: true });
  }

  refs.menu.addEventListener("click", e => {
    const card = e.target.closest(".card");
    if (card) {
      const step = e.target.closest("[data-step]");
      if (step) {
        const out = $("[data-qty]", card);
        out.textContent = Math.max(1, Math.min(50, +out.textContent + +step.dataset.step));
        return;
      }
      if (e.target.closest(".add")) addToCart(card.dataset.id, +$("[data-qty]", card).textContent);
      return;
    }
    const pageBtn = e.target.closest(".page-btn");
    if (pageBtn) {
      state.page = +pageBtn.dataset.page;
      save();
      scheduleRender();
      refs.menu.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  });

  document.addEventListener("error", e => {
    const img = e.target;
    if (img.tagName !== "IMG" || img.dataset.fallback) return;
    img.dataset.fallback = "1";
    img.removeAttribute("srcset");
    img.src = "data:image/svg+xml," + encodeURIComponent(`<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 400 300'><rect width='400' height='300' fill='#103a31'/><text x='200' y='150' font-family='sans-serif' font-size='16' fill='#9fb3ac' text-anchor='middle'>${img.alt || "Чайный таун"}</text></svg>`);
  }, true);

  refs.trayBody.addEventListener("click", e => {
    const b = e.target.closest("[data-cart]");
    if (b) setQty(b.closest(".line").dataset.id, state.cart[b.closest(".line").dataset.id].qty + +b.dataset.cart);
  });

  refs.chips.addEventListener("click", e => {
    const b = e.target.closest("[data-cat]");
    if (!b) return;
    state.cat = b.dataset.cat;
    state.page = 1;
    filteredCache = null;
    save();
    syncInputs();
    scheduleRender();
  });

  refs.q.addEventListener("input", e => {
    state.q = e.target.value;
    state.page = 1;
    filteredCache = null;
    save();
    clearTimeout(searchTimer);
    searchTimer = setTimeout(scheduleRender, 200);
  });

  refs.sort.addEventListener("change", e => {
    state.sort = e.target.value;
    state.page = 1;
    filteredCache = null;
    save();
    scheduleRender();
  });

  refs.price.addEventListener("input", e => {
    state.price = +e.target.value;
    state.page = 1;
    refs.priceOut.textContent = rub(state.price);
    filteredCache = null;
    save();
    clearTimeout(searchTimer);
    searchTimer = setTimeout(scheduleRender, 150);
  });

  refs.density.addEventListener("input", e => {
    state.density = +e.target.value;
    refs.densityOut.textContent = state.density;
    document.documentElement.style.setProperty("--card-min", state.density + "px");
    save();
  });

  refs.stock.addEventListener("change", e => {
    state.stock = e.target.checked;
    state.page = 1;
    filteredCache = null;
    save();
    scheduleRender();
  });

  refs.list.addEventListener("change", e => {
    state.list = e.target.checked;
    save();
    scheduleRender();
  });

  refs.theme.addEventListener("click", () => {
    state.theme = state.theme === "night" ? "porcelain" : "night";
    save();
    applyTheme();
  });

  $("#resetBtn").addEventListener("click", () => {
    Object.assign(state, { q: "", cat: "all", sort: "default", price: maxPrice, density: 280, stock: false, list: false, page: 1 });
    filteredCache = null;
    save();
    syncInputs();
    scheduleRender();
    toast("Фильтры сброшены");
  });

  $("#surprise").addEventListener("click", () => {
    const pool = items.filter(i => i.available);
    if (!pool.length) { toast("Сейчас нет доступных позиций"); return; }
    for (let k = 0; k < 3 && pool.length; k++) {
      const i = pool.splice(Math.floor(Math.random() * pool.length), 1)[0];
      state.cart[i.id] = { qty: i.ceremony ? 2 : 1 };
    }
    save();
    paintCart();
    openTray();
    toast("Собрали сет из трёх позиций");
  });

  $("#cartBtn").addEventListener("click", openTray);
  $("#trayClose").addEventListener("click", closeTray);
  refs.scrim.addEventListener("click", closeTray);
  $("#checkout").addEventListener("click", checkout);
  $("#clearCart").addEventListener("click", () => {
    if (!count()) { toast("Заказ и так пуст"); return; }
    const backup = JSON.parse(JSON.stringify(state.cart));
    state.cart = {};
    save();
    paintCart();
    toast("Заказ очищен", "Вернуть", () => {
      state.cart = backup;
      save();
      paintCart();
    });
  });

  $("#receiptClose").addEventListener("click", closeReceipt);
  refs.modal.addEventListener("mousedown", e => {
    if (e.target === refs.modal) closeReceipt();
  });

  $("#downloadReceipt").addEventListener("click", () => {
    if (!lastReceipt) return;
    const url = URL.createObjectURL(new Blob([lastReceipt], { type: "text/plain;charset=utf-8" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = "tea-receipt.txt";
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
    toast("Чек сохранён");
  });

  $("#printReceipt").addEventListener("click", () => window.print());

  document.addEventListener("keydown", e => {
    if (e.key === "Escape") {
      if (!refs.modal.hidden) return closeReceipt();
      if (refs.tray.classList.contains("open")) closeTray();
    }
    if (e.key === "/" && document.activeElement !== refs.q) {
      e.preventDefault();
      refs.q.focus();
    }
  });

  const calm = () => document.body.classList.toggle("calm", document.hidden);
  document.addEventListener("visibilitychange", calm);

  function applyTheme() {
    document.documentElement.dataset.theme = state.theme;
    refs.theme.textContent = state.theme === "night" ? "Фарфор" : "Ночь";
    refs.theme.setAttribute("aria-pressed", String(state.theme === "porcelain"));
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.content = state.theme === "night" ? "#071c17" : "#f6efe3";
  }

  function syncInputs() {
    refs.q.value = state.q;
    refs.sort.value = state.sort;
    refs.price.value = state.price;
    refs.priceOut.textContent = rub(state.price);
    refs.density.value = state.density;
    refs.densityOut.textContent = state.density;
    refs.stock.checked = state.stock;
    refs.list.checked = state.list;
    document.documentElement.style.setProperty("--card-min", state.density + "px");
    $$("#chips button").forEach(b => b.classList.toggle("on", b.dataset.cat === state.cat));
  }

  refs.chips.innerHTML = ["all", ...DATA.sections].map(c =>
    `<button type="button" data-cat="${c}" class="${state.cat === c ? "on" : ""}">${c === "all" ? "Всё меню" : c}</button>`).join("");

  refs.nav.innerHTML = DATA.sections.map(s => `<a href="#${slug(s)}" data-spy="${slug(s)}">${s}</a>`).join("");

  $("#hallGrid").innerHTML = DATA.halls.map(h =>
    `<article class="hall"><h3>${h.name}</h3><div class="seats">до ${h.seats} гостей</div><p class="note">${h.note}</p><span class="state ${h.state === "свободен" ? "free" : "busy"}">${h.state}</span></article>`).join("");

  $("#photoStat").textContent = DATA.build.photos;
  $("#buildInfo").textContent = `Сборка ${DATA.build.time} · фото ${DATA.build.photos} · WebP ${DATA.build.webp} · иллюстраций ${DATA.build.vectors} · страница ${DATA.build.page_kb} КБ`;

  refs.modal.hidden = true;
  refs.scrim.hidden = true;

  applyTheme();
  syncInputs();
  paintCart();
  render();
  syncLock();
  calm();
})();