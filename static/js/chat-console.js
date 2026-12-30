/* کنسول چت اپراتور */
"use strict";

(function () {
  const sessionsList = document.getElementById("sessions-list");
  const target = document.getElementById("chat-target");
  const messagesArea = document.getElementById("chat-messages-area");
  const form = document.getElementById("chat-op-form");
  const input = document.getElementById("chat-op-input");
  const cannedSelect = document.getElementById("canned-select");
  if (!sessionsList) return;

  let activeId = null;
  let lastId = 0;
  let pollTimer = null;

  function faTime(iso) {
    try {
      return IMAN.faDigits(new Date(iso).toLocaleTimeString("fa-IR", { hour: "2-digit", minute: "2-digit" }));
    } catch { return ""; }
  }

  function addMessage(message) {
    const bubble = document.createElement("div");
    bubble.className = "chat-bubble" + (message.operator ? " operator" : "");
    const author = document.createElement("div");
    author.style.cssText = "font-size:11px;opacity:.7;margin-bottom:2px";
    author.textContent = message.operator ? "شما (اپراتور)" : message.sender_name;
    const body = document.createElement("div");
    body.textContent = message.text;
    bubble.append(author, body);
    messagesArea.append(bubble);
    messagesArea.scrollTop = messagesArea.scrollHeight;
  }

  async function loadSessions() {
    try {
      const data = await IMAN.getJSON("/chat/operator/api/sessions/");
      if (!data.ok) return;
      sessionsList.innerHTML = "";
      document.getElementById("sessions-count").textContent = IMAN.faDigits(data.sessions.length);
      data.sessions.forEach((session) => {
        const item = document.createElement("div");
        item.className = "adm-session-item" + (session.id === activeId ? " active" : "");
        item.innerHTML = `<strong></strong>
          ${session.unread ? `<span class="unread-badge">${IMAN.faDigits(session.unread)}</span>` : ""}
          <span class="muted" style="font-size:11.5px"></span>`;
        item.querySelector("strong").textContent = session.user;
        item.querySelector(".muted").textContent = session.status_label + (session.order ? " · " + session.order : "");
        item.addEventListener("click", () => openSession(session.id));
        sessionsList.append(item);
      });
    } catch { /* تلاش مجدد در چرخه بعدی */ }
  }

  async function openSession(sessionId) {
    activeId = sessionId;
    lastId = 0;
    messagesArea.innerHTML = "";
    pollOnce(true);
    loadSessions();
  }

  async function pollOnce(opened = false) {
    if (!activeId) return;
    try {
      const data = await IMAN.getJSON(`/chat/operator/api/sessions/${activeId}/?since=${lastId}`);
      if (!data.ok) return;
      target.innerHTML = `<strong></strong>
        <div class="muted" style="font-size:12px"></div>`;
      target.querySelector("strong").textContent = data.session.user;
      target.querySelector(".muted").textContent =
        (data.session.email || "") + (data.session.order ? " · سفارش: " + data.session.order : "")
        + " · وضعیت: " + data.session.status;
      data.messages.forEach((message) => {
        addMessage(message);
        lastId = Math.max(lastId, message.id);
      });
    } catch { /* شبکه */ }
  }

  cannedSelect.addEventListener("change", () => {
    if (cannedSelect.value && window.CANNED_MAP[cannedSelect.value]) {
      input.value = window.CANNED_MAP[cannedSelect.value];
      cannedSelect.value = "";
      input.focus();
    }
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!activeId) return IMAN.toast("ابتدا یک جلسه را انتخاب کنید", "error");
    const text = input.value.trim();
    if (!text) return;
    input.value = "";
    const result = await IMAN.post(`/chat/operator/api/sessions/${activeId}/send/`, { text });
    if (result.ok) {
      addMessage(result.message);
      lastId = Math.max(lastId, result.message.id);
    } else {
      IMAN.toast(result.error || "ارسال نشد", "error");
    }
  });

  document.getElementById("chat-close-btn").addEventListener("click", async () => {
    if (!activeId || !confirm("این گفتگو بسته شود؟")) return;
    await IMAN.post(`/chat/operator/api/sessions/${activeId}/close/`, {});
    IMAN.toast("گفتگو بسته شد");
    activeId = null;
    messagesArea.innerHTML = "";
    target.innerHTML = "<strong>یک جلسه را انتخاب کنید</strong>";
    loadSessions();
  });

  function loop() {
    loadSessions();
    pollOnce();
    pollTimer = setTimeout(loop, 4000);
  }
  loop();
})();
