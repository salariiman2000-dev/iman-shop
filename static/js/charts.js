/* نمودار فروش — رسم خالص Canvas بدون کتابخانه بیرونی */
"use strict";

(function () {
  const canvas = document.getElementById("sales-chart") || document.getElementById("finance-chart");
  if (!canvas) return;

  const url = window.FINANCE_CHART_URL || "/manage/charts/";
  const ctx = canvas.getContext("2d");

  function formatToman(value) {
    if (value >= 1_000_000) return IMAN.faDigits((value / 1_000_000).toFixed(1)) + " م";
    if (value >= 1000) return IMAN.faDigits(Math.round(value / 1000)) + " هزار";
    return IMAN.faDigits(value);
  }

  function draw(data) {
    const dpr = window.devicePixelRatio || 1;
    const width = canvas.parentElement.clientWidth - 10;
    const height = 220;
    canvas.width = width * dpr;
    canvas.height = height * dpr;
    canvas.style.width = width + "px";
    canvas.style.height = height + "px";
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, width, height);

    const values = data.revenue;
    if (!values.length) return;
    const max = Math.max(...values, 1) * 1.15;
    const padding = { top: 16, right: 12, bottom: 26, left: 52 };
    const plotW = width - padding.left - padding.right;
    const plotH = height - padding.top - padding.bottom;
    const step = plotW / values.length;

    /* خطوط راهنما */
    ctx.strokeStyle = "#e4e7eb";
    ctx.fillStyle = "#9aa4ae";
    ctx.font = "11px Vazirmatn, Tahoma";
    ctx.textAlign = "left";
    for (let i = 0; i <= 4; i++) {
      const y = padding.top + (plotH / 4) * i;
      ctx.beginPath();
      ctx.moveTo(padding.left, y);
      ctx.lineTo(width - padding.right, y);
      ctx.stroke();
      ctx.fillText(formatToman(max - (max / 4) * i), 4, y + 4);
    }

    /* ناحیه زیر نمودار */
    const gradient = ctx.createLinearGradient(0, padding.top, 0, height);
    gradient.addColorStop(0, "rgba(13,107,87,.25)");
    gradient.addColorStop(1, "rgba(13,107,87,0)");
    ctx.beginPath();
    ctx.moveTo(padding.left, height - padding.bottom);
    values.forEach((value, i) => {
      const x = padding.left + step * i + step / 2;
      const y = padding.top + plotH - (value / max) * plotH;
      ctx.lineTo(x, y);
    });
    ctx.lineTo(width - padding.right, height - padding.bottom);
    ctx.closePath();
    ctx.fillStyle = gradient;
    ctx.fill();

    /* خط اصلی */
    ctx.beginPath();
    values.forEach((value, i) => {
      const x = padding.left + step * i + step / 2;
      const y = padding.top + plotH - (value / max) * plotH;
      i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    });
    ctx.strokeStyle = "#0d6b57";
    ctx.lineWidth = 2.2;
    ctx.stroke();

    /* نقطه‌ها */
    values.forEach((value, i) => {
      const x = padding.left + step * i + step / 2;
      const y = padding.top + plotH - (value / max) * plotH;
      ctx.beginPath();
      ctx.arc(x, y, 3, 0, Math.PI * 2);
      ctx.fillStyle = "#0d6b57";
      ctx.fill();
    });

    /* برچسب‌های محور افقی (هر چند روز یکی) */
    ctx.fillStyle = "#9aa4ae";
    ctx.textAlign = "center";
    const every = Math.ceil(values.length / 6);
    data.labels.forEach((label, i) => {
      if (i % every === 0) {
        const x = padding.left + step * i + step / 2;
        ctx.fillText(label.slice(5), x, height - 8);
      }
    });
  }

  fetch(url, { headers: { "X-Requested-With": "XMLHttpRequest" } })
    .then((response) => response.json())
    .then(draw)
    .catch(() => {
      canvas.parentElement.insertAdjacentHTML(
        "beforeend",
        '<p class="muted" style="font-size:12px">داده نمودار در دسترس نیست.</p>'
      );
    });

  let resizeTimer;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => fetch(url).then((r) => r.json()).then(draw), 250);
  });
})();
