/* فروشگاه ایمان — رفتارهای پایه (بدون هیچ وابستگی بیرونی) */
"use strict";

/* --- ابزار سراسری ------------------------------------------------------------------ */
const IMAN = {
  /* CSRF برای درخواست‌های POST با fetch */
  getCookie(name) {
    const row = document.cookie.split("; ").find(c => c.startsWith(name + "="));
    return row ? decodeURIComponent(row.split("=").slice(1).join("=")) : null;
  },

  async post(url, data = {}) {
    const body = data instanceof FormData ? data : new URLSearchParams(data);
    const response = await fetch(url, {
      method: "POST",
      headers: {
        "X-Requested-With": "XMLHttpRequest",
        "X-CSRFToken": IMAN.getCookie("csrftoken") || "",
      },
      body,
    });
    return response.json().catch(() => ({ ok: false, error: "پاسخ نامعتبر از سرور" }));
  },

  async getJSON(url) {
    const response = await fetch(url, { headers: { "X-Requested-With": "XMLHttpRequest" } });
    return response.json();
  },

  faDigits(text) {
    return String(text).replace(/\d/g, d => "۰۱۲۳۴۵۶۷۸۹"[d]);
  },

  formatPrice(value) {
    return IMAN.faDigits(Number(value || 0).toLocaleString("en-US").replace(/,/g, "٬"));
  },

  toast(message, type = "success") {
    const area = document.querySelector(".flash-area") || (() => {
      const el = document.createElement("div");
      el.className = "container flash-area";
      document.querySelector("main").before(el);
      return el;
    })();
    const alert = document.createElement("div");
    alert.className = `alert alert-${type === "error" ? "error" : type}`;
    alert.dataset.autoclose = "";
    alert.innerHTML = `<span></span><button class="alert-close" aria-label="بستن پیام">×</button>`;
    alert.querySelector("span").textContent = message;
    alert.querySelector(".alert-close").onclick = () => alert.remove();
    area.append(alert);
    setTimeout(() => alert.remove(), 6000);
    alert.scrollIntoView({ block: "center", behavior: "smooth" });
  },
};

/* --- منوها و کشوی موبایل -------------------------------------------------------------- */
document.addEventListener("click", (event) => {
  const toggle = event.target.closest("[data-toggle]");
  if (toggle) {
    const target = document.getElementById(toggle.dataset.toggle);
    if (target) {
      target.hidden = !target.hidden;
      const expanded = toggle.getAttribute("aria-expanded") === "true";
      toggle.setAttribute("aria-expanded", String(!expanded));
    }
  }

  /* بستن کشو با کلیک بیرون یا دکمه */
  const mobileMenu = document.getElementById("mobile-menu");
  if (mobileMenu && !mobileMenu.hidden && !event.target.closest("#mobile-menu, .menu-toggle")) {
    mobileMenu.hidden = true;
  }
  const catMenu = document.getElementById("cat-menu");
  if (catMenu && !catMenu.hidden && !event.target.closest(".has-dropdown")) {
    catMenu.hidden = true;
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    const mobileMenu = document.getElementById("mobile-menu");
    const catMenu = document.getElementById("cat-menu");
    if (mobileMenu) mobileMenu.hidden = true;
    if (catMenu) catMenu.hidden = true;
  }
});

/* --- بستن خودکار پیام‌ها ------------------------------------------------------------------ */
document.querySelectorAll("[data-autoclose]").forEach((el) => {
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transition = "opacity .4s";
    setTimeout(() => el.remove(), 450);
  }, 6500);
});

/* --- دکمه بازگشت به بالا ------------------------------------------------------------------- */
const backToTop = document.getElementById("back-to-top");
if (backToTop) {
  window.addEventListener("scroll", () => {
    backToTop.hidden = window.scrollY < 600;
  });
  backToTop.addEventListener("click", () => window.scrollTo({ top: 0, behavior: "smooth" }));
}

/* --- نشانگر سبد خرید ----------------------------------------------------------------------- */
function updateCartCount(count) {
  const value = Number(count || 0);
  document.querySelectorAll(".cart-count").forEach((el) => {
    el.textContent = IMAN.faDigits(value);
    el.classList.toggle("empty", value === 0);
  });
}

/* --- افزودن به سبد (واگرایی روی کارت‌ها) --------------------------------------------------------- */
document.addEventListener("click", async (event) => {
  const btn = event.target.closest(".js-add-to-cart");
  if (!btn) return;
  event.preventDefault();
  btn.disabled = true;

  const data = {
    product_id: btn.dataset.productId,
    variant_id: btn.dataset.variantId || "",
    quantity: btn.dataset.quantity || 1,
  };
  if (!data.product_id) return;

  const result = await IMAN.post("/cart/add/", data);
  btn.disabled = false;
  if (result.ok) {
    updateCartCount(result.cart_count);
    IMAN.toast(result.message || "به سبد خرید اضافه شد");
  } else {
    IMAN.toast(result.message || result.error || "افزودن به سبد ممکن نشد", "error");
  }
});

/* --- دکمه علاقه‌مندی ------------------------------------------------------------------------- */
document.addEventListener("click", async (event) => {
  const btn = event.target.closest(".js-wishlist");
  if (!btn) return;
  event.preventDefault();
  if (btn.dataset.guest === "1") {
    window.location.href = "/accounts/login/";
    return;
  }
  const result = await IMAN.post(btn.dataset.url, {});
  if (result.ok) {
    btn.classList.toggle("added", result.added);
    if (btn.dataset.toggleText) {
      const [addText, removeText] = btn.dataset.toggleText.split("|");
      btn.querySelector("span").textContent = result.added ? removeText : addText;
    }
    IMAN.toast(result.added ? "به علاقه‌مندی‌ها اضافه شد" : "از علاقه‌مندی‌ها حذف شد");
  }
});
