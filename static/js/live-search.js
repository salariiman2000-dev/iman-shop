/* جستجوی زنده (Live Search) با debounce و پیمایش با کیبورد */
"use strict";

(function () {
  const input = document.getElementById("header-search-input");
  const panel = document.getElementById("live-search");
  if (!input || !panel) return;

  let timer = null;
  let items = [];
  let activeIndex = -1;

  function hidePanel() {
    panel.hidden = true;
    activeIndex = -1;
  }

  function starSVG(rating) {
    return rating
      ? `<span class="stars">★ ${IMAN.faDigits(rating)}</span>`
      : "";
  }

  function render(data) {
    items = [];
    const html = [];
    const product = (p) => `
      <a class="ls-item" href="${p.url}">
        ${p.image ? `<img src="${p.image}" alt="" loading="lazy">`
                  : `<img src="/static/img/placeholder.png" alt="">`}
        <span class="ls-item-name"></span>
        <span class="ls-item-price">${p.in_stock ? IMAN.formatPrice(p.price) + " تومان" : "ناموجود"}</span>
      </a>`;
    // متن نام به‌صورت امن درج می‌شود (textContent در ادامه)
    if (data.products && data.products.length) {
      html.push('<div class="ls-section-title">محصولات</div>');
      data.products.forEach((p, i) => {
        const wrap = document.createElement("div");
        wrap.innerHTML = product(p);
        wrap.querySelector(".ls-item-name").textContent = p.name;
        items.push(wrap.firstElementChild);
        html.push("<!--item-->");
      });
    }
    if (data.categories && data.categories.length) {
      html.push('<div class="ls-section-title">دسته‌بندی‌ها</div>');
      data.categories.forEach((c) => {
        html.push(`<a class="ls-item-cat" href="${c.url}">${c.name}</a>`);
      });
    }
    if (data.brands && data.brands.length) {
      html.push('<div class="ls-section-title">برندها</div>');
      data.brands.forEach((b) => {
        html.push(`<a class="ls-item-cat" href="${b.url}">${b.name}</a>`);
      });
    }
    if (!data.products || !data.products.length) {
      html.push(data.correction
        ? `<div class="ls-suggest">منظورتان «${data.correction}» بود؟</div>`
        : `<div class="ls-empty">محصولی یافت نشد</div>`);
    }

    panel.innerHTML = html.join("");
    // جایگذاری امن نام محصولات
    if (data.products) {
      const placeholders = panel.querySelectorAll("a.ls-item");
      data.products.forEach((p, i) => {
        if (placeholders[i]) placeholders[i].querySelector(".ls-item-name").textContent = p.name;
      });
    }
    panel.hidden = false;
  }

  input.addEventListener("input", () => {
    clearTimeout(timer);
    const query = input.value.trim();
    if (query.length < 2) {
      hidePanel();
      return;
    }
    timer = setTimeout(async () => {
      try {
        const data = await IMAN.getJSON(`/search/api/suggest/?q=${encodeURIComponent(query)}`);
        if (data.ok) render(data);
      } catch { /* شبکه در دسترس نیست */ }
    }, 260);
  });

  input.addEventListener("keydown", (event) => {
    const links = panel.querySelectorAll("a");
    if (panel.hidden || !links.length) return;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      activeIndex += event.key === "ArrowDown" ? 1 : -1;
      if (activeIndex >= links.length) activeIndex = 0;
      if (activeIndex < 0) activeIndex = links.length - 1;
      links.forEach((link, i) => link.classList.toggle("active", i === activeIndex));
      links[activeIndex].focus({ preventScroll: true });
    }
  });

  document.addEventListener("click", (event) => {
    if (!event.target.closest(".header-search")) hidePanel();
  });
})();
