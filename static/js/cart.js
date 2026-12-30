/* رفتارهای صفحه سبد خرید: تغییر تعداد، حذف و کد تخفیف بدون رفرش صفحه */
"use strict";

(function () {
  /* --- تغییر تعداد --------------------------------------------------------- */
  async function updateQuantity(itemId, quantity) {
    const result = await IMAN.post("/cart/update/", { item_id: itemId, quantity });
    if (result.ok) {
      const line = document.querySelector(`[data-line="${itemId}"]`);
      if (line && result.line_total != null) line.textContent = IMAN.formatPrice(result.line_total);
      updateSummary(result);
      IMAN.toast(result.message || "بروزرسانی شد");
    } else {
      IMAN.toast(result.message || result.error || "خطا در بروزرسانی", "error");
    }
  }

  function updateSummary(data) {
    const set = (id, value) => {
      const el = document.getElementById(id);
      if (el) el.textContent = IMAN.formatPrice(value);
    };
    set("sum-subtotal", data.subtotal);
    set("sum-discount", data.discount);
    set("sum-tax", data.tax);
    set("sum-shipping", data.shipping);
    const total = document.getElementById("sum-total");
    if (total) total.textContent = IMAN.formatPrice(data.total) + " تومان";
    updateCartCount(data.cart_count);
  }

  document.querySelectorAll(".js-qty").forEach((button) => {
    button.addEventListener("click", () => {
      const itemId = button.dataset.item;
      const input = document.querySelector(`.js-qty-input[data-item="${itemId}"]`);
      const value = Math.max(1, Number(input.value || 1) + Number(button.dataset.step));
      input.value = value;
      updateQuantity(itemId, value);
    });
  });

  document.querySelectorAll(".js-qty-input").forEach((input) => {
    input.addEventListener("change", () => {
      const value = Math.max(1, Number(input.value || 1));
      input.value = value;
      updateQuantity(input.dataset.item, value);
    });
  });

  /* --- حذف قلم ------------------------------------------------------------ */
  document.querySelectorAll(".js-remove").forEach((button) => {
    button.addEventListener("click", async () => {
      const result = await IMAN.post("/cart/remove/", { item_id: button.dataset.item });
      if (result.ok) {
        const row = document.querySelector(`[data-item-row="${button.dataset.item}"]`);
        if (row) row.remove();
        updateSummary(result);
        if (result.cart_count === 0) window.location.reload();
        IMAN.toast("از سبد حذف شد");
      }
    });
  });

  /* --- کد تخفیف با AJAX ----------------------------------------------------- */
  const couponForm = document.querySelector(".js-coupon-form");
  if (couponForm) {
    couponForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const formData = new FormData(couponForm);
      const result = await IMAN.post("/cart/coupon/", {
        code: formData.get("code") || "",
      });
      updateSummary(result);
      IMAN.toast(result.message || "انجام شد", result.ok ? "success" : "error");
    });
  }
})();
