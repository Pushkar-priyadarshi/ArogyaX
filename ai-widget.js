/* ArogyaX Assist - floating AI chatbot widget (all portals).
   Talks only to the Flask backend; supports quick actions, clear history, and local search fallback. */
(function () {
  const API = window.ArogyaAPI;
  if (!API) return;

  const SESSION_KEY = "arogyax_chat_session_v1";

  function sessionId() {
    let sid = sessionStorage.getItem(SESSION_KEY);
    if (!sid) {
      const user = window.ArogyaStore && window.ArogyaStore.getLoggedInUser
        ? window.ArogyaStore.getLoggedInUser()
        : null;
      sid = user && user.id ? "chat-" + user.id : "chat-guest-" + Math.random().toString(36).slice(2, 8);
      sessionStorage.setItem(SESSION_KEY, sid);
    }
    return sid;
  }

  function currentLang() {
    try { return localStorage.getItem("arogyax_lang_v1") === "hi" ? "hi" : "en"; }
    catch (e) { return "en"; }
  }

  let geminiConfigured = null;
  let open = false;
  let historyLoaded = false;

  const bubble = document.createElement("button");
  bubble.className = "ai-chat-bubble";
  bubble.type = "button";
  bubble.setAttribute("aria-label", "Open ArogyaX Assist");
  bubble.setAttribute("aria-expanded", "false");
  bubble.innerHTML =
    '<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/></svg>' +
    '<span class="ai-chat-bubble-label">Assist</span>';

  const panel = document.createElement("div");
  panel.className = "ai-chat-panel";
  panel.hidden = true;
  panel.style.display = "none";
  panel.innerHTML =
    '<div class="ai-chat-head">' +
      '<div><strong>ArogyaX Assist</strong><span class="ai-chat-sub">आरोग्यएक्स सहायक &middot; EN / हिंदी</span></div>' +
      '<span class="ai-chat-status" data-role="status"></span>' +
      '<button type="button" class="ai-chat-clear" title="Clear conversation" aria-label="Clear conversation">&#8635;</button>' +
      '<button type="button" class="ai-chat-close" aria-label="Close">&times;</button>' +
    '</div>' +
    '<div class="ai-chat-body" data-role="body"></div>' +
    '<div class="ai-quick-chips" data-role="chips">' +
      '<button type="button" data-quick-search="wheelchair">Find Wheelchair</button>' +
      '<button type="button" data-quick-search="oxygen">Oxygen</button>' +
      '<button type="button" data-quick-help="request">How requests work</button>' +
    '</div>' +
    '<div class="ai-chat-foot">' +
      '<input type="text" data-role="input" maxlength="1000" placeholder="Ask or search equipment…" />' +
      '<button type="button" data-role="send">Send</button>' +
    '</div>';

  const body = panel.querySelector('[data-role="body"]');
  const input = panel.querySelector('[data-role="input"]');
  const statusEl = panel.querySelector('[data-role="status"]');

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function addMessage(role, text, meta) {
    const row = document.createElement("div");
    row.className = "ai-msg ai-msg-" + role;
    row.innerHTML = '<div class="ai-msg-bubble">' + esc(text).replace(/\n/g, "<br>") +
      (meta ? '<div class="ai-msg-meta">' + esc(meta) + "</div>" : "") + "</div>";
    body.appendChild(row);
    body.scrollTop = body.scrollHeight;
    return row;
  }

  function addWelcome() {
    addMessage("assistant",
      currentLang() === "hi"
        ? "नमस्ते! मैं ArogyaX Assist हूँ। उपकरण खोजने, अनुरोध भेजने और मैसेजिंग में मदद कर सकता/सकती हूँ। मैं चिकित्सा सलाह नहीं दे सकता।"
        : "Hi! I'm ArogyaX Assist. Ask a question, or tap a quick button below to search active equipment.");
  }

  function setStatus() {
    if (geminiConfigured === true) { statusEl.textContent = "online"; statusEl.className = "ai-chat-status on"; }
    else if (geminiConfigured === false) { statusEl.textContent = "search mode"; statusEl.className = "ai-chat-status off"; }
    else { statusEl.textContent = "checking…"; statusEl.className = "ai-chat-status"; }
  }

  async function checkStatus() {
    const res = await API.get("/api/ai/status");
    geminiConfigured = !!(res.ok && res.data.gemini && res.data.gemini.configured);
    setStatus();
  }

  async function loadHistory() {
    if (historyLoaded) return;
    historyLoaded = true;
    const res = await API.get("/api/ai/chat/history?sessionId=" + encodeURIComponent(sessionId()));
    const msgs = res.ok ? res.data.messages || [] : [];
    if (!msgs.length) {
      addWelcome();
      return;
    }
    msgs.forEach((m) => addMessage(m.role === "user" ? "user" : "assistant", m.content));
  }

  async function runQuickSearch(query) {
    addMessage("user", "Search: " + query);
    const thinking = addMessage("assistant", "…");
    const res = await API.post("/api/ai/search", { query, limit: 4 });
    thinking.remove();
    if (!res.ok) {
      addMessage("assistant", "⚠ Search failed.");
      return;
    }
    const items = (res.data && res.data.items) || [];
    if (!items.length) {
      addMessage("assistant", 'No active listings matched "' + query + '".');
      return;
    }
    const summary = items
      .map((it) => "• " + it.listing.title + " (" + it.listing.city + ", " + (it.listing.isFree ? "Free" : "₹" + it.listing.price) + ")")
      .join("\n");
    addMessage("assistant", "Found " + items.length + " matching listing(s):\n" + summary, "Smart Search");
  }

  async function send() {
    const text = input.value.trim();
    if (!text) return;
    input.value = "";
    addMessage("user", text);
    const thinking = addMessage("assistant", "…");
    const res = await API.post("/api/ai/chat", {
      message: text,
      sessionId: sessionId(),
      language: currentLang()
    });
    thinking.remove();
    if (res.ok && res.data.reply) {
      const tools = (res.data.toolCalls || []).map((t) => t.name).join(", ");
      addMessage("assistant", res.data.reply, tools ? "tools used: " + tools : "");
    } else if (res.status === 503 && geminiConfigured === false) {
      const searchRes = await API.post("/api/ai/search", { query: text, limit: 4 });
      const items = (searchRes.ok && searchRes.data && searchRes.data.items) || [];
      if (items.length) {
        const list = items.map((it) => "• " + it.listing.title + " — " + it.listing.city + " (" + (it.listing.isFree ? "Free" : "₹" + it.listing.price) + ")").join("\n");
        addMessage("assistant", "Gemini LLM is not configured, so I ran a Smart Equipment Search for you:\n" + list, "Smart Search fallback");
      } else {
        const note = (res.data && (res.data.note || res.data.error)) || "Chatbot unavailable.";
        addMessage("assistant", "⚠ " + note);
      }
    } else {
      const note = (res.data && (res.data.note || res.data.error)) ||
        "The assistant could not respond. The backend may be unreachable.";
      addMessage("assistant", "⚠ " + note);
    }
  }

  function setOpen(next) {
    open = Boolean(next);
    panel.hidden = !open;
    panel.style.display = open ? "flex" : "none";
    bubble.classList.toggle("active", open);
    bubble.setAttribute("aria-expanded", String(open));
    if (open) { loadHistory(); input.focus(); }
  }

  bubble.addEventListener("click", () => setOpen(!open));
  panel.querySelector(".ai-chat-close").addEventListener("click", () => setOpen(false));
  panel.querySelector(".ai-chat-clear").addEventListener("click", async () => {
    await API.del("/api/ai/chat/history?sessionId=" + encodeURIComponent(sessionId()));
    body.innerHTML = "";
    addWelcome();
  });
  panel.querySelectorAll("[data-quick-search]").forEach((btn) => {
    btn.addEventListener("click", () => runQuickSearch(btn.dataset.quickSearch));
  });
  panel.querySelectorAll("[data-quick-help]").forEach((btn) => {
    btn.addEventListener("click", () => {
      addMessage("user", "How do equipment requests work?");
      addMessage("assistant", "Open any listing → click Request Equipment → submit your note. Once the seller accepts, direct messaging unlocks automatically so you can arrange pickup or delivery.");
    });
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && open) setOpen(false);
  });
  panel.querySelector('[data-role="send"]').addEventListener("click", send);
  input.addEventListener("keydown", (e) => { if (e.key === "Enter") send(); });

  document.body.appendChild(panel);
  document.body.appendChild(bubble);
  setStatus();
  checkStatus();
})();
