/* چت مشتری — polling و ارسال */
"use strict";

(function () {
  const messagesEl = document.getElementById("chat-messages");
  const form = document.getElementById("chat-form");
  const input = document.getElementById("chat-text");
  const statusEl = document.getElementById("chat-status");
  const operatorEl = document.getElementById("chat-operator-name");
  if (!messagesEl) return;

  let lastId = 0;
  let pollTimer = null;

  function scrollDown() {
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function addMessage(message) {
    const bubble = document.createElement("div");
    bubble.className = "chat-bubble" + (message.operator ? " operator" : "");
    const author = document.createElement("div");
    author.style.cssText = "font-size:11px;opacity:.7;margin-bottom:2px";
    author.textContent = message.operator ? "پشتیبانی ایمان" : "شما";
    const body = document.createElement("div");
    body.textContent = message.text;
    const time = document.createElement("span");
    time.className = "chat-time";
    time.textContent = message.time || "";
    bubble.append(author, body, time);
    if (message.attachment) {
      const link = document.createElement("a");
      link.href = message.attachment;
      link.textContent = "📎 پیوست";
      link.style.fontSize = "12px";
      bubble.append(link);
    }
    messagesEl.append(bubble);
    scrollDown();
  }

  async function poll() {
    try {
      const data = await IMAN.getJSON(`/chat/api/poll/?since=${lastId}`);
      if (data.ok) {
        data.messages.forEach((message) => {
          addMessage(message);
          lastId = Math.max(lastId, message.id);
        });
        if (data.operator_name && operatorEl) operatorEl.textContent = "اپراتور: " + data.operator_name;
        if (statusEl) {
          statusEl.textContent = data.status === "open"
            ? "در گفتگو با اپراتور"
            : data.status === "waiting" ? "در انتظار اتصال اپراتور…" : "گفتگو بسته شد";
        }
      }
    } catch { /* شبکه موقتاً قطع است */ }
    pollTimer = setTimeout(poll, 3500);
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const text = input.value.trim();
    if (!text) return;
    input.value = "";
    input.disabled = true;
    const result = await IMAN.post("/chat/api/send/", { text });
    input.disabled = false;
    input.focus();
    if (result.ok) {
      addMessage(result.message);
      lastId = Math.max(lastId, result.message.id);
    } else {
      IMAN.toast(result.error || "ارسال نشد؛ دوباره تلاش کنید", "error");
    }
  });

  const closeBtn = document.getElementById("chat-close-btn");
  if (closeBtn) {
    closeBtn.addEventListener("click", async () => {
      if (!confirm("گفتگو بسته شود؟")) return;
      await IMAN.post("/chat/api/close/", {});
      clearTimeout(pollTimer);
      IMAN.toast("گفتگو بسته شد");
      statusEl.textContent = "گفتگو بسته شد";
    });
  }

  poll();
})();
