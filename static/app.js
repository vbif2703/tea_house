(() => {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const rub = n => n.toLocaleString("ru-RU") + " ₽";
  const items = DATA.items;
  const byId = Object.fromEntries(items.map(i => [i.id, i]));
  const KEY = "tea-town-menu-v1";

  const state = Object.assign({
    q: "", cat: "all", sort: "default", price: 4500, density: 280,
    stock: false, list: false, theme: "night", cart: {}
  }, load());

  function load() {
    try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; }
  }
  function save() {
    try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (e) { /* приватный режим */ }
  }

  const menu = $("#menu"), chips = $("#chips"), navLinks = $("#navLinks");
  const tray = $("#tray"), scrim = $("#scrim"), toasts = $("#toasts");
  let observer = null;

  function tagClass(t) {
    if (t === "хит") return "hit";
    if (t === "веган") return "veg";
    if (t === "острое") return "hot";
    return "";
  }

  function visible() {
    const q = state.q.trim().toLowerCase();
    let list = items.filter(i => {
      if (state.cat !== "all" && i.section !== state.cat) return false;
      if (i.price > state.price) return false;
      if (state.stock && !i.available) return false;
      if (!q) return true;
      return (i.name + " " + i.desc + " " + i.tags.join(" ") + " " + i.section).toLowerCase().includes(q);
    });
    const cmp = {
      "price-asc": (a, b) => a.price - b.price,
      "price-desc": (a, b) => b.price - a.price,
      "time": (a, b) => a.minutes - b.minutes,
      "name": (a, b) => a.name.localeCompare(b.name, "ru")
    }[state.sort];
    if (cmp) list = list.slice().sort(cmp);
    return list;
  }

  function cardHTML(i) {
    const qty = state.cart[i.id] ? state.cart[i.id].qty : 1;
    const tags = i.tags.map(t => `<span class="tag ${tagClass(t)}">${t}</span>`).join("");
    const note = i.available ? "" :
      `<div class="out-note">Нет ингредиентов: <b>${i.missing.join(", ")}</b></div>`;
    return `<article class="card ${i.available ? "" : "out"}" data-id="${i.id}">
      <div class="ph">
        <img src="${i.img}" alt="${i.name}" loading="lazy">
        <span class="time">${i.minutes} мин</span>
        <span class="price">${rub(i.price)}</span>
      </div>
      <div class="body">
        <h3>${i.name}</h3>
        <div class="tags">${tags}<span class="tag">${i.unit}</span></div>
        <p>${i.desc}</p>
        ${note}
        <div class="buy">
          <div class="step">
            <button type="button" data-step="-1" aria-label="Меньше">−</button>
            <span data-qty>${qty}</span>
            <button type="button" data-step="1" aria-label="Больше">+</button>
          </div>
          <button class="add" type="button" ${i.available ? "" : "disabled"}>
            ${i.available ? (i.ceremony ? "Забронировать" : "В заказ") : "Закончилось"}
          </button>
        </div>
      </div>
    </article>`;
  }

  function render() {
    const list = visible();
    $("#counter").textContent = list.length + " " + plural(list.length);
    menu.classList.toggle("list", state.list);
    document.documentElement.style.setProperty("--card-min", state.density + "px");

    if (!list.length) {
      menu.innerHTML = `<div class="empty">Ничего не нашлось. Смягчите фильтры или нажмите «Сбросить».</div>`;
      return;
    }
    const groups = new Map();
    list.forEach(i => {
      if (!groups.has(i.section)) groups.set(i.section, []);
      groups.get(i.section).push(i);
    });
    menu.innerHTML = [...groups].map(([section, rows]) => `
      <section id="${slug(section)}">
        <header class="section-head">
          <h2>${section}</h2><span class="rule"></span>
          <p>${rows.length} ${plural(rows.length)}${section === DATA.sections[0] ? " · цена за гостя" : ""}</p>
        </header>
        <div class="grid">${rows.map(cardHTML).join("")}</div>
      </section>`).join("");

    if (observer) observer.disconnect();
    observer = new IntersectionObserver(entries => {
      entries.forEach((e, k) => {
        if (e.isIntersecting) {
          setTimeout(() => e.target.classList.add("in"), k * 45);
          observer.unobserve(e.target);
        }
      });
    }, { rootMargin: "0px 0px -8% 0px" });
    $$(".card", menu).forEach(c => observer.observe(c));
    spy();
  }

  function plural(n) {
    const a = n % 10, b = n % 100;
    if (a === 1 && b !== 11) return "позиция";
    if (a >= 2 && a <= 4 && (b < 12 || b > 14)) return "позиции";
    return "позиций";
  }
  const slug = s => "s-" + s.replace(/[^a-zа-я0-9]+/gi, "-").toLowerCase();

  function buildNav() {
    const cats = ["all", ...DATA.sections];
    chips.innerHTML = cats.map(c =>
      `<button type="button" data-cat="${c}" class="${state.cat === c ? "on" : ""}">${c === "all" ? "Всё меню" : c}</button>`).join("");
    navLinks.innerHTML = DATA.sections.map(s => `<a href="#${slug(s)}" data-spy="${slug(s)}">${s}</a>`).join("");
  }

  function spy() {
    const links = $$("[data-spy]", navLinks);
    const tops = links.map(a => {
      const el = document.getElementById(a.dataset.spy);
      return { a, top: el ? el.getBoundingClientRect().top : Infinity };
    });
    let active = null;
    tops.forEach(t => { if (t.top < 220) active = t.a; });
    links.forEach(a => a.classList.toggle("on", a === active));
  }

  function toast(text, actionLabel, action) {
    const el = document.createElement("div");
    el.className = "toast";
    el.innerHTML = `<span>${text}</span>`;
    if (actionLabel) {
      const b = document.createElement("button");
      b.type = "button"; b.textContent = actionLabel;
      b.onclick = () => { action(); el.remove(); };
      el.appendChild(b);
    }
    toasts.appendChild(el);
    setTimeout(() => el.remove(), actionLabel ? 6000 : 2600);
  }

  function addToCart(id, qty) {
    const item = byId[id];
    if (!item.available) return;
    const row = state.cart[id] || { qty: 0 };
    row.qty = Math.min(50, row.qty + qty);
    state.cart[id] = row;
    save(); paintCart();
    toast(`${item.name} × ${qty} — в заказе`, "Открыть", openTray);
  }
  function setQty(id, qty) {
    if (qty <= 0) {
      const backup = state.cart[id];
      delete state.cart[id];
      toast(`${byId[id].name} убран`, "Вернуть", () => { state.cart[id] = backup; save(); paintCart(); });
    } else {
      state.cart[id].qty = Math.min(50, qty);
    }
    save(); paintCart();
  }
  const total = () => Object.entries(state.cart)
    .reduce((s, [id, r]) => s + byId[id].price * r.qty, 0);
  const count = () => Object.values(state.cart).reduce((s, r) => s + r.qty, 0);

  function paintCart() {
    $("#cartCount").textContent = count();
    $("#trayTotal").textContent = rub(total());
    const body = $("#trayBody");
    const rows = Object.entries(state.cart);
    if (!rows.length) {
      body.innerHTML = `<div class="empty">Пока пусто. Добавьте чай, выпечку или забронируйте церемонию.</div>`;
      return;
    }
    body.innerHTML = rows.map(([id, r]) => {
      const i = byId[id];
      return `<div class="line" data-id="${id}">
        <img src="${i.img}" alt="">
        <div>
          <b>${i.name}</b>
          <small>${rub(i.price)} / ${i.unit}${i.ceremony ? " · гостей" : ""}</small>
          <div class="step">
            <button type="button" data-cart="-1" aria-label="Меньше">−</button>
            <span>${r.qty}</span>
            <button type="button" data-cart="1" aria-label="Больше">+</button>
          </div>
        </div>
        <span class="sum">${rub(i.price * r.qty)}</span>
      </div>`;
    }).join("");
  }

  function openTray() { tray.classList.add("open"); tray.setAttribute("aria-hidden", "false"); scrim.hidden = false; document.body.classList.add("locked"); }
  function closeTray() { tray.classList.remove("open"); tray.setAttribute("aria-hidden", "true"); scrim.hidden = true; document.body.classList.remove("locked"); }

  function receiptText() {
    const now = new Date();
    const pad = n => String(n).padStart(2, "0");
    const stamp = `${pad(now.getDate())}.${pad(now.getMonth() + 1)}.${now.getFullYear()} ` +
                  `${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`;
    const id = "TEA-" + Math.floor(now.getTime() / 1000) + "-" + Math.floor(100000 + Math.random() * 899999);
    let out = `ЧЕК N ${id}\n${DATA.house.name.toUpperCase()}\nКЛИЕНТ: Гость\nВРЕМЯ: ${stamp}\n` + "-".repeat(34) + "\n";
    Object.entries(state.cart).forEach(([cid, r]) => {
      const i = byId[cid];
      out += `РАЗДЕЛ: ${i.section}\nПОЗИЦИЯ: ${i.name}\nКОЛИЧЕСТВО: ${r.qty} ${i.unit}\n` +
             `ЦЕНА: ${i.price} руб.\nИТОГО: ${i.price * r.qty} руб.\n` + "-".repeat(34) + "\n";
    });
    out += `ВСЕГО К ОПЛАТЕ: ${total()} руб.\nСТАТУС: ПРИНЯТО\nСпасибо! Заказ уйдёт на кухню.\n`;
    return out;
  }

  function checkout() {
    if (!count()) { toast("Сначала добавьте хотя бы одну позицию"); return; }
    const text = receiptText();
    $("#receiptText").textContent = text;
    $("#receipt").hidden = false;
    document.body.classList.add("locked");
    $("#downloadReceipt").onclick = () => {
      const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "tea-receipt.txt";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1500);
      toast("Чек сохранён");
    };
    $("#printReceipt").onclick = () => window.print();
  }
  function closeReceipt() { $("#receipt").hidden = true; document.body.classList.remove("locked"); }

  function applyTheme() {
    document.documentElement.dataset.theme = state.theme;
    const btn = $("#themeBtn");
    btn.textContent = state.theme === "night" ? "Фарфор" : "Ночь";
    btn.setAttribute("aria-pressed", String(state.theme === "porcelain"));
  }

  function syncInputs() {
    $("#q").value = state.q;
    $("#sort").value = state.sort;
    $("#price").value = state.price;
    $("#priceOut").textContent = rub(state.price);
    $("#density").value = state.density;
    $("#densityOut").textContent = state.density;
    $("#stock").checked = state.stock;
    $("#listView").checked = state.list;
    $$("#chips button").forEach(b => b.classList.toggle("on", b.dataset.cat === state.cat));
  }

  menu.addEventListener("click", e => {
    const card = e.target.closest(".card");
    if (!card) return;
    const id = card.dataset.id;
    const stepBtn = e.target.closest("[data-step]");
    if (stepBtn) {
      const out = $("[data-qty]", card);
      out.textContent = Math.max(1, Math.min(50, +out.textContent + +stepBtn.dataset.step));
      return;
    }
    if (e.target.closest(".add")) addToCart(id, +$("[data-qty]", card).textContent);
  });

  $("#trayBody").addEventListener("click", e => {
    const b = e.target.closest("[data-cart]");
    if (!b) return;
    const id = b.closest(".line").dataset.id;
    setQty(id, state.cart[id].qty + +b.dataset.cart);
  });

  chips.addEventListener("click", e => {
    const b = e.target.closest("[data-cat]");
    if (!b) return;
    state.cat = b.dataset.cat; save(); syncInputs(); render();
    document.getElementById("menu").scrollIntoView({ behavior: "smooth", block: "start" });
  });

  $("#q").addEventListener("input", e => { state.q = e.target.value; save(); render(); });
  $("#sort").addEventListener("change", e => { state.sort = e.target.value; save(); render(); });
  $("#price").addEventListener("input", e => {
    state.price = +e.target.value; $("#priceOut").textContent = rub(state.price); save(); render();
  });
  $("#density").addEventListener("input", e => {
    state.density = +e.target.value; $("#densityOut").textContent = state.density; save();
    document.documentElement.style.setProperty("--card-min", state.density + "px");
  });
  $("#stock").addEventListener("change", e => { state.stock = e.target.checked; save(); render(); });
  $("#listView").addEventListener("change", e => { state.list = e.target.checked; save(); render(); });
  $("#themeBtn").addEventListener("click", () => {
    state.theme = state.theme === "night" ? "porcelain" : "night"; save(); applyTheme();
  });
  $("#resetBtn").addEventListener("click", () => {
    Object.assign(state, { q: "", cat: "all", sort: "default", price: 4500, density: 280, stock: false, list: false });
    save(); syncInputs(); render(); toast("Фильтры сброшены");
  });
  $("#surprise").addEventListener("click", () => {
    const pool = items.filter(i => i.available);
    const picks = [];
    while (picks.length < 3 && pool.length) picks.push(pool.splice(Math.floor(Math.random() * pool.length), 1)[0]);
    picks.forEach(i => { state.cart[i.id] = { qty: i.ceremony ? 2 : 1 }; });
    save(); paintCart(); openTray(); toast("Собрали сет из трёх позиций");
  });

  $("#cartBtn").addEventListener("click", openTray);
  $("#trayClose").addEventListener("click", closeTray);
  scrim.addEventListener("click", closeTray);
  $("#checkout").addEventListener("click", checkout);
  $("#clearCart").addEventListener("click", () => {
    if (!count()) return;
    const backup = JSON.parse(JSON.stringify(state.cart));
    state.cart = {}; save(); paintCart();
    toast("Заказ очищен", "Вернуть", () => { state.cart = backup; save(); paintCart(); });
  });
  $("#receiptClose").addEventListener("click", closeReceipt);
  $("#receipt").addEventListener("click", e => { if (e.target.id === "receipt") closeReceipt(); });

  document.addEventListener("keydown", e => {
    if (e.key === "Escape") { closeReceipt(); closeTray(); }
    if (e.key === "/" && document.activeElement !== $("#q")) { e.preventDefault(); $("#q").focus(); }
  });
  window.addEventListener("scroll", spy, { passive: true });

  $("#hallGrid").innerHTML = DATA.halls.map(h => `
    <article class="hall">
      <h3>${h.name}</h3>
      <div class="seats">до ${h.seats} гостей</div>
      <p class="note">${h.note}</p>
      <span class="state ${h.state === "свободен" ? "free" : "busy"}">${h.state}</span>
    </article>`).join("");
  $("#photoStat").textContent = DATA.build.photos;
  $("#buildInfo").textContent =
    `Сборка ${DATA.build.time} · фото из сети: ${DATA.build.photos} · иллюстраций: ${DATA.build.vectors}`;

  buildNav(); applyTheme(); syncInputs(); render(); paintCart();
})();