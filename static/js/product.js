/* صفحه محصول: گالری و زوم، انتخاب تنوع، تب‌ها، امتیازدهی و نظرات */
"use strict";

(function () {
  /* --- گالری: تعویض تصویر و بزرگ‌نمایی ---------------------------------- */
  const mainImage = document.getElementById("main-image");
  const zoomLens = document.getElementById("zoom-lens");
  const galleryMain = document.getElementById("gallery-main");

  document.querySelectorAll(".gallery-thumb").forEach((thumb) => {
    thumb.addEventListener("click", () => {
      document.querySelectorAll(".gallery-thumb").forEach((t) => t.classList.remove("active"));
      thumb.classList.add("active");
      if (mainImage) mainImage.src = thumb.dataset.src;
    });
  });

  if (galleryMain && mainImage && zoomLens) {
    galleryMain.addEventListener("mousemove", (event) => {
      const rect = galleryMain.getBoundingClientRect();
      const x = ((event.clientX - rect.left) / rect.width) * 100;
      const y = ((event.clientY - rect.top) / rect.height) * 100;
      zoomLens.style.backgroundImage = `url("${mainImage.src}")`;
      zoomLens.style.backgroundPosition = `${x}% ${y}%`;
    });
    galleryMain.addEventListener("mouseleave", () => {
      zoomLens.style.backgroundImage = "none";
    });
  }

  /* --- انتخاب تنوع (محصول متغیر) ---------------------------------------- */
  const selector = document.getElementById("variant-selector");
  const variantsData = JSON.parse(
    (document.getElementById("variants-data") || {}).textContent || "null"
  );
  const axesData = JSON.parse(
    (document.getElementById("variant-axes-data") || {}).textContent || "null"
  );

  const priceEl = document.getElementById("product-price");
  const stockEl = document.getElementById("product-stock");
  const variantInput = document.getElementById("variant-id-input");
  const addBtn = document.getElementById("add-to-cart-btn");

  function refreshVariantUI(selected) {
    const match = variantsData.find((variant) => {
      if (variant.stock <= 0) return false;
      return Object.entries(variant.attributes).every(
        ([axisId, valueId]) => !selected[axisId] || String(selected[axisId]) === String(valueId)
      );
    });
    if (!match) return;
    variantInput.value = match.id;
    if (priceEl) {
      priceEl.dataset.price = match.effective_price;
      priceEl.innerHTML = `${IMAN.formatPrice(match.effective_price)} <small>تومان</small>`;
    }
    if (stockEl) {
      stockEl.textContent = match.stock > 0
        ? match.stock <= 3 ? `تنها ${IMAN.faDigits(match.stock)} عدد در انبار!` : "موجود در انبار"
        : "ناموجود";
    }
    if (match.discount_price && priceEl) {
      priceEl.insertAdjacentHTML(
        "afterbegin",
        `<del class="price-old">${IMAN.formatPrice(match.price)}</del>`
      );
    }
    if (addBtn) {
      addBtn.disabled = match.stock <= 0;
      addBtn.dataset.variantId = match.id;
    }
  }

  if (selector && variantsData && axesData) {
    const selected = {};
    axesData.forEach((axis) => {
      const group = document.createElement("div");
      group.className = "variant-group";
      const label = document.createElement("div");
      label.className = "variant-label";
      label.textContent = axis.title;
      const chips = document.createElement("div");
      chips.className = "variant-chips";
      axis.values.forEach((value) => {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "variant-chip";
        chip.dataset.axisId = axis.id;
        chip.dataset.valueId = value.id;
        chip.textContent = value.label;
        if (value.color_hex) {
          const dot = document.createElement("span");
          dot.className = "color-dot";
          dot.style.background = value.color_hex;
          chip.append(dot);
        }
        chip.addEventListener("click", () => {
          chips.querySelectorAll(".variant-chip").forEach((c) => c.classList.remove("selected"));
          chip.classList.add("selected");
          selected[axis.id] = value.id;
          refreshVariantUI(selected);
        });
        chips.append(chip);
      });
      group.append(label, chips);
      selector.append(group);
    });

    // انتخاب خودکار تنوع پیش‌فرض
    const preferred = variantsData.find((v) => v.is_default && v.stock > 0)
      || variantsData.find((v) => v.stock > 0);
    if (preferred) {
      Object.entries(preferred.attributes).forEach(([axisId, valueId]) => {
        selected[axisId] = valueId;
      });
      selector.querySelectorAll(".variant-chip").forEach((chip) => {
        if (preferred.attributes[chip.dataset.axisId] == chip.dataset.valueId) {
          chip.classList.add("selected");
        }
      });
      refreshVariantUI(selected);
    }
  }

  /* --- استپر تعداد ------------------------------------------------------- */
  const qtyInput = document.getElementById("quantity-input");
  document.querySelectorAll(".qty-stepper button").forEach((button) => {
    button.addEventListener("click", () => {
      if (!qtyInput) return;
      let value = Number(qtyInput.value || 1) + Number(button.dataset.step);
      value = Math.max(1, Math.min(20, value));
      qtyInput.value = value;
      if (addBtn) addBtn.dataset.quantity = value;
    });
  });

  /* --- تب‌ها --------------------------------------------------------------- */
  document.querySelectorAll(".tab-link").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".tab-link").forEach((t) => t.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => (p.hidden = true));
      tab.classList.add("active");
      const panel = document.querySelector(`.tab-panel[data-panel="${tab.dataset.tab}"]`);
      if (panel) panel.hidden = false;
    });
  });

  /* --- امتیاز ستاره‌ای در فرم نظر -------------------------------------------- */
  const ratingInput = document.getElementById("review-rating-input");
  const starsBox = document.getElementById("rating-stars");
  if (starsBox && ratingInput) {
    starsBox.querySelectorAll("svg").forEach((star, index, all) => {
      star.addEventListener("click", () => {
        ratingInput.value = index + 1;
        all.forEach((s, i) => s.classList.toggle("on", i <= index));
      });
      star.addEventListener("mouseenter", () => {
        all.forEach((s, i) => s.classList.toggle("on", i <= index));
      });
    });
    starsBox.addEventListener("mouseleave", () => {
      starsBox.querySelectorAll("svg").forEach((s, i) =>
        s.classList.toggle("on", i < Number(ratingInput.value)));
    });
  }

  /* --- رأی مفید بود و گزارش نظر --------------------------------------------- */
  document.addEventListener("click", async (event) => {
    const helpful = event.target.closest(".js-helpful");
    if (helpful) {
      const result = await IMAN.post(helpful.dataset.url, {});
      if (result.ok) IMAN.toast(result.added ? "رأی شما ثبت شد" : "رأی شما برداشته شد");
      else if (result.error === "login") window.location.href = "/accounts/login/";
      return;
    }
    const report = event.target.closest(".js-report");
    if (report) {
      if (!confirm("این نظر را نامناسب گزارش می‌کنید؟")) return;
      const result = await IMAN.post(report.dataset.url, {});
      if (result.ok) {
        report.textContent = "گزارش شد";
        report.disabled = true;
      }
    }
  });
})();
