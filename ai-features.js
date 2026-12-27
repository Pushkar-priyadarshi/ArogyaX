/* ArogyaX AI feature panels: recipient smart search + recommendations + preferences,
   seller AI listing assistant, admin fraud, anomaly, shortage & demand intelligence.
   Mounted in #ai-root so app.js re-renders never wipe it, and wired to window.ArogyaPortal. */
(function () {
  const API = window.ArogyaAPI;
  const Store = window.ArogyaStore;
  if (!API || !Store) return;

  const page = location.pathname.split("/").pop() || "index.html";
  if (!["recipient.html", "seller.html", "admin.html"].includes(page)) return;

  let root = document.getElementById("ai-root");
  if (!root) {
    root = document.createElement("div");
    root.id = "ai-root";
    document.body.appendChild(root);
  }

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  function inr(n) { return Number(n) > 0 ? "₹" + Number(n).toLocaleString("en-IN") : "Free"; }
  function user() { return Store.getLoggedInUser(); }
  function card(title, sub, inner, badgeText) {
    return '<section class="ai-card"><header class="ai-card-head"><div><h2>' + esc(title) +
      '</h2><p>' + esc(sub || "") + '</p></div><span class="ai-badge">' + esc(badgeText || "AI") +
      '</span></header><div class="ai-card-body">' + inner + "</div></section>";
  }
  function openListing(listingId) {
    if (window.ArogyaPortal && typeof window.ArogyaPortal.openListing === "function") {
      window.ArogyaPortal.openListing(listingId);
    }
  }
  function applyDraft(draft) {
    if (window.ArogyaPortal && typeof window.ArogyaPortal.applyAiDraft === "function") {
      window.ArogyaPortal.applyAiDraft(draft);
    }
  }

  /* ---------------- Recipient ---------------- */
  let lastQuery = "";

  function searchCardHtml() {
    return card("Smart Equipment Search", "Natural language, English or हिंदी — understands terms like \"free\", \"under 5000\", city names, and equipment typos.",
      '<div class="ai-search-row"><input id="ai-q" type="text" placeholder="e.g. free wheelchair near Bhopal / oxygen under 7000" value="' + esc(lastQuery) + '"><button id="ai-search-btn" type="button">Search</button></div>' +
      '<div class="ai-quick-row"><span class="ai-muted">Try:</span>' +
      ["free wheelchair", "oxygen concentrator", "hospital bed", "walker Bhopal"]
        .map((sample) => '<button type="button" class="ai-chip-btn" data-sample-q="' + esc(sample) + '">' + esc(sample) + "</button>").join("") +
      '</div><div id="ai-search-results"></div>', "SEARCH");
  }

  function wireSearch() {
    const btn = document.getElementById("ai-search-btn");
    const input = document.getElementById("ai-q");
    if (btn) btn.addEventListener("click", runSearch);
    if (input) input.addEventListener("keydown", (e) => { if (e.key === "Enter") runSearch(); });
    document.querySelectorAll("[data-sample-q]").forEach((btnSample) => {
      btnSample.addEventListener("click", () => {
        const inp = document.getElementById("ai-q");
        if (inp) inp.value = btnSample.dataset.sampleQ;
        runSearch();
      });
    });
  }

  /* Right-side "Recommendations" tag, sliding drawer and Preferences popup.
     These live on <body>, outside #app, so portal re-renders keep them. */
  let recsOpen = false;
  let prefOpen = false;

  function ensureSideUI() {
    if (!document.getElementById("ai-recs-tag")) {
      const tag = document.createElement("button");
      tag.id = "ai-recs-tag";
      tag.type = "button";
      tag.className = "recs-side-tag";
      tag.setAttribute("aria-controls", "ai-recs-drawer");
      tag.setAttribute("aria-expanded", "false");
      tag.innerHTML = '<span class="recs-side-star">★</span> Recommendations';
      tag.addEventListener("click", toggleRecs);
      tag.style.display = (user() && user().role !== "ADMIN" && activeRole() === "recipient") ? "" : "none";
      document.body.appendChild(tag);

      const overlay = document.createElement("div");
      overlay.id = "ai-recs-overlay";
      overlay.className = "recs-overlay";
      overlay.addEventListener("click", closeRecs);
      document.body.appendChild(overlay);

      const drawer = document.createElement("aside");
      drawer.id = "ai-recs-drawer";
      drawer.className = "recs-drawer";
      drawer.setAttribute("aria-label", "Recommended for you");
      drawer.innerHTML =
        '<header class="recs-drawer-head"><div><strong>Recommended For You</strong>' +
        '<span class="ai-muted">Matches from your saved preferences and exchange history.</span></div>' +
        '<button type="button" class="recs-close" id="ai-recs-close" aria-label="Close recommendations">✕</button></header>' +
        '<div class="recs-drawer-body"><div id="ai-recs" class="ai-muted">Loading recommendations…</div></div>';
      drawer.querySelector("#ai-recs-close").addEventListener("click", closeRecs);
      document.body.appendChild(drawer);
    }
    if (!document.getElementById("ai-pref-modal")) {
      const modal = document.createElement("div");
      modal.id = "ai-pref-modal";
      modal.className = "ai-pref-backdrop";
      modal.setAttribute("aria-hidden", "true");
      modal.innerHTML =
        '<div class="ai-pref-modal" role="dialog" aria-modal="true" aria-label="Preferences">' +
        '<header class="ai-pref-modal-head"><div><strong>Preferences</strong>' +
        '<span class="ai-muted">City, budget, categories and alerts used for your recommendations.</span></div>' +
        '<button type="button" class="recs-close" id="ai-pref-close" aria-label="Close preferences">✕</button></header>' +
        '<div class="ai-pref-modal-body"><div id="ai-prefs">Loading…</div></div></div>';
      modal.addEventListener("click", (e) => { if (e.target === modal) closePreferences(); });
      modal.querySelector("#ai-pref-close").addEventListener("click", closePreferences);
      document.body.appendChild(modal);
    }
    if (!window.__aiSideEscBound) {
      window.__aiSideEscBound = true;
      document.addEventListener("keydown", (e) => {
        if (e.key === "Escape") { closeRecs(); closePreferences(); }
      });
    }
  }

  function openRecs() {
    ensureSideUI();
    const d = document.getElementById("ai-recs-drawer");
    const o = document.getElementById("ai-recs-overlay");
    const t = document.getElementById("ai-recs-tag");
    if (!d) return;
    recsOpen = true;
    d.classList.add("open");
    if (o) o.classList.add("open");
    if (t) t.setAttribute("aria-expanded", "true");
    loadRecommendations();
  }
  function closeRecs() {
    recsOpen = false;
    const d = document.getElementById("ai-recs-drawer");
    const o = document.getElementById("ai-recs-overlay");
    const t = document.getElementById("ai-recs-tag");
    if (d) d.classList.remove("open");
    if (o) o.classList.remove("open");
    if (t) t.setAttribute("aria-expanded", "false");
  }
  function toggleRecs() { if (recsOpen) closeRecs(); else openRecs(); }

  function openPreferences() {
    ensureSideUI();
    const m = document.getElementById("ai-pref-modal");
    if (!m) return;
    prefOpen = true;
    m.classList.add("open");
    m.setAttribute("aria-hidden", "false");
    loadPreferences();
  }
  function closePreferences() {
    prefOpen = false;
    const m = document.getElementById("ai-pref-modal");
    if (!m) return;
    m.classList.remove("open");
    m.setAttribute("aria-hidden", "true");
  }

  function mountRecipient() {
    const u = user();
    const show = Boolean(u && u.role !== "ADMIN" && activeRole() === "recipient");
    const slot = document.getElementById("ai-search-slot");
    const tag = document.getElementById("ai-recs-tag");
    if (tag) tag.style.display = show ? "" : "none";
    if (!show) {
      if (slot) { slot.innerHTML = ""; slot.dataset.aiMounted = ""; }
      root.innerHTML = "";
      closeRecs();
      return;
    }
    ensureSideUI();
    const tag2 = document.getElementById("ai-recs-tag");
    if (tag2) tag2.style.display = "";
    root.innerHTML = "";
    if (!slot) return; // Smart search shows only on the Browse Equipment tab
    if (slot.dataset.aiMounted !== "1") {
      slot.dataset.aiMounted = "1";
      slot.innerHTML = searchCardHtml();
      wireSearch();
      if (lastQuery) runSearch();
    }
  }

  async function renderRecipient() {
    mountRecipient();
    if (recsOpen) loadRecommendations();
    if (prefOpen) loadPreferences();
  }

  async function runSearch() {
    const q = document.getElementById("ai-q").value.trim();
    lastQuery = q;
    const out = document.getElementById("ai-search-results");
    if (!q) { out.innerHTML = ""; return; }
    out.innerHTML = '<p class="ai-muted">Searching…</p>';
    const res = await API.post("/api/ai/search", { query: q, limit: 10 });
    if (!res.ok) { out.innerHTML = '<p class="ai-error">' + esc((res.data && res.data.error) || "Search failed.") + "</p>"; return; }
    const d = res.data;
    const hints = d.parsedHints || {};
    const hintChips = [];
    if (hints.freeOnly) hintChips.push('<span class="ai-chip ok">parsed: free only</span>');
    if (hints.maxPrice != null) hintChips.push('<span class="ai-chip ok">parsed: max ₹' + Number(hints.maxPrice).toLocaleString("en-IN") + "</span>");
    const tag = d.semantic
      ? '<span class="ai-chip ok">semantic · ' + esc(d.language) + "</span>"
      : '<span class="ai-chip warn">smart keyword · ' + esc(d.language) + "</span>";
    out.innerHTML = '<div class="ai-chip-strip">' + tag + hintChips.join("") + "</div>" +
      (d.items.length ? d.items.map((it) => listingRow(it.listing, it.score)).join("") : '<p class="ai-muted">No matching active listings right now.</p>');
    out.querySelectorAll("[data-ai-open]").forEach((btn) => {
      btn.addEventListener("click", () => openListing(btn.dataset.aiOpen));
    });
  }

  function listingRow(l, score) {
    const pct = score == null ? null : Math.round(score <= 1 ? score * 100 : score);
    return '<div class="ai-listing-row"><div><strong>' + esc(l.title) + '</strong><div class="ai-muted">' +
      esc(l.categoryName || "") + (l.brand ? " · " + esc(l.brand) : "") + " · " + esc(l.city) + ", " + esc(l.state) + " · <strong>" + inr(l.isFree ? 0 : l.price) +
      '</strong></div></div><div class="ai-row-actions">' +
      (pct != null ? '<span class="ai-score">' + pct + "%</span>" : "") +
      '<button type="button" class="ai-btn primary" data-ai-open="' + esc(l.id) + '">View &amp; Request</button></div></div>';
  }

  async function loadRecommendations() {
    const box = document.getElementById("ai-recs");
    if (!box) return;
    const res = await API.get("/api/ai/recommendations?limit=8");
    if (!res.ok) { box.innerHTML = '<p class="ai-error">' + esc((res.data && res.data.error) || "Could not load.") + "</p>"; return; }
    const meta = res.data.meta || {};
    const ml = meta.mlApplied
      ? '<span class="ai-chip ok">ML re-ranking active (' + meta.feedbackCount + " signals)</span>"
      : '<span class="ai-chip warn">rule-based scoring · ML activates at ' + (meta.mlThreshold || 40) + " signals (now " + (meta.feedbackCount || 0) + ")</span>";
    const items = res.data.items || [];
    box.innerHTML = '<div class="ai-chip-strip">' + ml + "</div>" + (items.length ? items.map((it) => {
      const pct = Math.max(0, Math.min(100, Math.round(it.score)));
      return '<div class="ai-listing-row"><div><strong>' + esc(it.listing.title) + '</strong><div class="ai-muted">' +
        esc(it.listing.city) + ", " + esc(it.listing.state) + " · <strong>" + inr(it.listing.isFree ? 0 : it.listing.price) +
        '</strong></div><div class="ai-reasons">' + (it.reasons || []).slice(0, 3).map(esc).join(" · ") +
        '</div><div class="ai-score-bar"><div class="ai-score-fill" style="width:' + pct + '%"></div></div></div>' +
        '<div class="ai-row-actions"><span class="ai-score">' + pct + '%</span>' +
        '<button type="button" class="ai-btn primary" data-ai-open="' + esc(it.listing.id) + '" data-fb="CLICK" data-id="' + esc(it.listing.id) + '" data-score="' + it.score + '">Inspect</button>' +
        '<button type="button" class="ai-btn" data-fb="CLICK" data-id="' + esc(it.listing.id) + '" data-score="' + it.score + '">👍 Save signal</button>' +
        '<button type="button" class="ai-btn ghost" data-fb="DISMISS" data-id="' + esc(it.listing.id) + '" data-score="' + it.score + '">✖</button></div></div>';
    }).join("") : '<p class="ai-muted">No active listings to recommend yet.</p>');

    box.querySelectorAll("[data-ai-open]").forEach((btn) => {
      btn.addEventListener("click", () => {
        API.post("/api/ai/feedback", { listingId: btn.dataset.id, feedbackType: "CLICK", matchScore: parseFloat(btn.dataset.score) || 0 });
        openListing(btn.dataset.aiOpen);
      });
    });
    box.querySelectorAll("[data-fb]:not([data-ai-open])").forEach((b) => b.addEventListener("click", async () => {
      await API.post("/api/ai/feedback", { listingId: b.dataset.id, feedbackType: b.dataset.fb, matchScore: parseFloat(b.dataset.score) || 0 });
      b.textContent = "Recorded ✓"; b.disabled = true;
    }));
  }

  async function loadPreferences() {
    const box = document.getElementById("ai-prefs");
    if (!box) return;
    const [res, cats] = [await API.get("/api/ai/preferences"), (Store.getState().categories || [])];
    if (!res.ok) { box.innerHTML = '<p class="ai-error">Could not load preferences.</p>'; return; }
    const p = res.data.preference || {};
    box.innerHTML =
      '<div class="ai-form-grid">' +
      '<label>State<input id="pf-state" value="' + esc(p.preferredState || "") + '"></label>' +
      '<label>City<input id="pf-city" value="' + esc(p.preferredCity || "") + '"></label>' +
      '<label>Max budget (₹, 0 = any)<input id="pf-budget" type="number" min="0" value="' + (p.maximumBudget || 0) + '"></label>' +
      '<label class="ai-check"><input id="pf-free" type="checkbox" ' + (p.freeEquipmentOnly ? "checked" : "") + "> Free equipment only</label>" +
      '<label class="ai-check"><input id="pf-verified" type="checkbox" ' + (p.verifiedDonorOnly ? "checked" : "") + "> Verified donors only</label>" +
      '<label class="ai-check"><input id="pf-alerts" type="checkbox" ' + (p.matchAlertsEnabled !== false ? "checked" : "") + "> Match alerts enabled</label>" +
      "</div>" +
      '<fieldset class="ai-cats"><legend>Preferred Equipment Categories</legend>' +
      cats.map((c) => '<label class="ai-check"><input type="checkbox" class="pf-cat" value="' + esc(c.id) + '" ' +
        ((p.preferredCategories || []).includes(c.id) ? "checked" : "") + "> " + esc(c.name) + "</label>").join("") +
      "</fieldset>" +
      '<fieldset class="ai-cats"><legend>Preferred Condition</legend>' +
      ["New", "Like New", "Good", "Fair"].map((cond) =>
        '<label class="ai-check"><input type="checkbox" class="pf-cond" value="' + esc(cond) + '" ' +
        ((p.preferredConditions || []).includes(cond) ? "checked" : "") + "> " + esc(cond) + "</label>").join("") +
      "</fieldset>" +
      '<div class="ai-btn-row"><button id="pf-save" class="ai-btn primary" type="button">Save preferences</button><span id="pf-msg" class="ai-muted"></span></div>';
    document.getElementById("pf-save").addEventListener("click", async () => {
      const payload = {
        preferredState: document.getElementById("pf-state").value,
        preferredCity: document.getElementById("pf-city").value,
        maximumBudget: parseFloat(document.getElementById("pf-budget").value || 0),
        freeEquipmentOnly: document.getElementById("pf-free").checked,
        verifiedDonorOnly: document.getElementById("pf-verified").checked,
        matchAlertsEnabled: document.getElementById("pf-alerts").checked,
        preferredCategories: [...document.querySelectorAll(".pf-cat:checked")].map((c) => c.value),
        preferredConditions: [...document.querySelectorAll(".pf-cond:checked")].map((c) => c.value)
      };
      const saved = await API.post("/api/ai/preferences", payload);
      const msg = document.getElementById("pf-msg");
      if (msg) msg.textContent = saved.ok ? "Saved ✓" : "Save failed.";
      if (saved.ok && recsOpen) loadRecommendations();
    });
  }

  /* ---------------- Seller ---------------- */
  let lastDraft = null;
  function sellerStudioHtml() {
    return '<section class="ai-card ai-studio">' +
      '<header class="ai-studio-head">' +
        '<span class="ai-studio-icon" aria-hidden="true">✦</span>' +
        '<div><strong>AI Listing Studio</strong>' +
        '<p>Write a clear listing in seconds. The AI drafts the description and checks your photo. Nothing is posted until you press the post button.</p></div>' +
        '<span class="ai-badge">AI</span>' +
      '</header>' +
      '<div class="ai-studio-body">' +
        '<div class="ai-studio-step"><span class="ai-step-num">1</span><div><h3>Describe the equipment</h3>' +
        '<p>Type what you know. Leave a field empty if you are not sure.</p></div></div>' +
        '<div class="ai-form-grid">' +
        '<label><span>Listing title</span><input id="ai-title" placeholder="e.g. Foldable wheelchair"></label>' +
        '<label><span>Brand (only if known)</span><input id="ai-brand" placeholder="Never invented by AI"></label>' +
        '<label><span>Condition</span><select id="ai-cond"><option>Good</option><option>Like New</option><option>New</option><option>Fair</option></select></label>' +
        '<label><span>Category</span><select id="ai-cat"></select></label>' +
        '<label class="ai-wide"><span>Notes</span><input id="ai-notes" placeholder="Accessories, age, reason for selling…"></label>' +
        '</div>' +
        '<div class="ai-btn-row"><button id="ai-desc" class="ai-btn primary" type="button">Draft description</button>' +
        '<span class="ai-muted">Uses Gemini when it is ready. Otherwise a simple fact-based template.</span></div>' +
        '<div id="ai-desc-out"></div>' +
        '<div class="ai-studio-step"><span class="ai-step-num">2</span><div><h3>Check the photo</h3>' +
        '<p>Upload one clear photo. The app checks sharpness, brightness, equipment type and damage.</p></div></div>' +
        '<label class="ai-upload-box"><input id="ai-photo" type="file" accept="image/png,image/jpeg,image/webp" hidden>' +
        '<span class="ai-upload-icon" aria-hidden="true">▣</span>' +
        '<span class="ai-upload-text"><strong>Choose a photo</strong><em>JPG, PNG or WebP · one image</em></span></label>' +
        '<div id="ai-img-out"></div>' +
      '</div></section>';
  }

  async function renderSeller() {
    const u = user();
    const slot = document.getElementById("ai-seller-slot");
    root.innerHTML = "";
    if (!u || u.role === "ADMIN" || !slot) return;
    const catSelNow = document.getElementById("ai-cat");
    const needsCats = !catSelNow || !catSelNow.options.length;
    if (slot.dataset.aiMounted === "1" && !needsCats) return;
    slot.dataset.aiMounted = "1";
    slot.innerHTML = sellerStudioHtml();
    const catSel = document.getElementById("ai-cat");
    catSel.innerHTML = (Store.getState().categories || []).map((c) => '<option value="' + esc(c.id) + '">' + esc(c.name) + "</option>").join("");
    document.getElementById("ai-desc").addEventListener("click", draftDescription);
    document.getElementById("ai-photo").addEventListener("change", analysePhoto);
  }

  async function draftDescription() {
    const out = document.getElementById("ai-desc-out");
    out.innerHTML = '<p class="ai-muted">Drafting…</p>';
    const title = document.getElementById("ai-title").value;
    const brand = document.getElementById("ai-brand").value;
    const condition = document.getElementById("ai-cond").value;
    const categoryId = document.getElementById("ai-cat").value;
    const notes = document.getElementById("ai-notes").value;
    const res = await API.post("/api/ai/listing/generate-description", {
      title, brand, condition, categoryId, notes
    });
    if (!res.ok) { out.innerHTML = '<p class="ai-error">' + esc((res.data && res.data.error) || "Failed.") + "</p>"; return; }
    const d = res.data;
    lastDraft = { title, brand, condition, categoryId, description: d.description };
    out.innerHTML = '<div class="ai-result"><div class="ai-result-head"><span class="ai-chip ' + (d.generatedBy === "gemini" ? "ok" : "warn") + '">' +
      (d.generatedBy === "gemini" ? "Gemini draft" : "factual template · " + esc(d.reason || "Gemini key not configured")) +
      '</span><div class="ai-row-actions"><button type="button" class="ai-btn" id="ai-copy">Copy</button>' +
      '<button type="button" class="ai-btn primary" id="ai-apply-draft">Apply to Posting Wizard ↑</button></div></div>' +
      '<textarea readonly rows="4">' + esc(d.description) + "</textarea></div>";
    document.getElementById("ai-copy").addEventListener("click", () => {
      navigator.clipboard.writeText(d.description).then(() => { document.getElementById("ai-copy").textContent = "Copied ✓"; });
    });
    document.getElementById("ai-apply-draft").addEventListener("click", () => applyDraft(lastDraft));
  }

  async function analysePhoto(ev) {
    const file = ev.target.files && ev.target.files[0];
    const out = document.getElementById("ai-img-out");
    if (!file) return;
    out.innerHTML = '<p class="ai-muted">Analysing image…</p>';
    const val = (id) => { const el = document.getElementById(id); return el ? el.value : ""; };
    const fd = new FormData();
    fd.append("image", file);
    fd.append("title", val("ai-title"));
    fd.append("brand", val("ai-brand"));
    fd.append("condition", val("ai-cond"));
    fd.append("categoryId", val("ai-cat"));
    fd.append("notes", val("ai-notes"));
    const res = await API.postForm("/api/ai/listing/analyse-image", fd);
    if (!res.ok) { out.innerHTML = '<p class="ai-error">' + esc((res.data && res.data.error) || "Analysis failed.") + "</p>"; return; }
    const d = res.data;
    const q = d.quality || {};
    const validity = d.validity || { valid: true, checked: false, issue: "" };
    const origin = d.origin || {};
    const originSignals = Array.isArray(origin.signals) ? origin.signals : [];
    const shortVisionReason = (reason) => {
      const r = String(reason || "");
      if (/503|UNAVAILABLE|high demand/i.test(r)) return "AI service is busy right now. Local photo checks ran.";
      if (/not configured|GEMINI_API_KEY/i.test(r)) return "AI vision is not set up. Local photo checks ran.";
      return r.length > 80 ? r.slice(0, 77) + "…" : r;
    };
    const labels = (d.detection.labels || []);
    const hasDraft = Boolean(d.draft && (d.draft.title || d.draft.description || d.draft.categoryId)) && validity.valid;
    const damageText = (d.vlm && d.vlm.damage) || d.damage || "not assessed";
    const detectionText = d.detection.available
      ? (labels.length ? labels.map((l) => esc(l.label) + " " + Math.round(l.confidence * 100) + "%").join(", ") : "no equipment detected")
      : "skipped — " + esc(d.detection.reason || "");
    out.innerHTML = '<div class="ai-result"><div class="ai-result-head"><strong>Photo Analysis</strong>' +
      (validity.checked && !validity.valid
        ? '<span class="ai-chip bad">Invalid photo</span>'
        : '<span class="ai-chip ' + (d.vlm.available ? "ok" : "warn") + '">' + (d.vlm.available ? "Gemini vision" : "OpenCV quality · " + esc(shortVisionReason(d.vlm.reason))) + "</span>") + "</div>" +
      (validity.checked || !validity.valid
        ? '<div class="ai-validity ' + (validity.valid ? "ok" : "bad") + '">' +
          (validity.valid
            ? "✓ Photo matches the given title, category and description."
            : "✗ Invalid equipment photo: " + esc(validity.issue || "The photo does not match the given title and category.")) + "</div>"
        : "") +
      '<div class="ai-stats" style="margin-top:8px">' +
      "<div><strong>" + (q.width || "?") + "×" + (q.height || "?") + "</strong><span>Resolution</span></div>" +
      "<div><strong>" + (q.sharpness != null ? q.sharpness : "?") + "</strong><span>Sharpness (" + (q.isBlurry ? "blurry" : "sharp") + ")</span></div>" +
      "<div><strong>" + (q.brightness != null ? q.brightness : "?") + "</strong><span>Brightness</span></div></div>" +
      '<ul class="ai-facts">' +
      (d.warnings || []).map((w) => "<li>⚠ " + esc(w) + "</li>").join("") +
      "<li>Equipment detection: " + detectionText + "</li>" +
      "<li>Damage: " + esc(damageText) + "</li>" +
      "<li>Photo source: " + (origin.isOriginal === false
        ? '<strong>rejected</strong> — ' + esc(origin.looksAIGenerated ? "looks AI-generated" : "looks downloaded from the internet")
        : "looks like your own original photo" + (origin.method ? " (" + esc(origin.method) + ")" : "")) + "</li>" +
      (originSignals.length ? "<li>Why: " + originSignals.map(esc).join(" ") + "</li>" : "") +
      "</ul>" +
      (hasDraft ? '<div class="ai-btn-row"><button type="button" class="ai-btn primary" id="ai-apply-photo">Apply Photo Draft to Wizard ↑</button></div>' : "") +
      (d.draft && d.draft.description ? '<p class="ai-muted">Suggested title: ' + esc(d.draft.title || "—") + '</p><textarea readonly rows="3">' + esc(d.draft.description) + "</textarea>" : "") +
      '<p class="ai-note">' + esc(d.note || "") + "</p></div>";
    if (!validity.valid) {
      const issue = validity.issue || "The photo does not match the given title and category. Upload a photo of the equipment.";
      if (window.ArogyaPortal && typeof window.ArogyaPortal.showAlert === "function") {
        window.ArogyaPortal.showAlert("Photo rejected", issue);
      }
    }
    const applyPhotoBtn = document.getElementById("ai-apply-photo");
    if (applyPhotoBtn) {
      applyPhotoBtn.addEventListener("click", () => applyDraft({
        title: d.draft.title,
        description: d.draft.description,
        categoryId: d.draft.categoryId
      }));
    }
  }

  /* ---------------- Admin ---------------- */
  let adminSubTab = "ops";
  async function renderAdmin() {
    const u = user();
    if (!u || u.role !== "ADMIN") { root.innerHTML = ""; return; }
    const adminTabs = [
      ["ops", "System Health", "Check that the AI services work", "<strong>System Health</strong> shows if each AI service is ready. Green = ready. Amber = the service uses a simple fallback. You can run checks with the buttons below."],
      ["fraud", "Suspicious Activity", "Review listings and accounts that look wrong", "<strong>Suspicious Activity</strong> lists possible fraud or scam cases. The system only marks them. It never blocks a user by itself. You choose the review status."],
      ["demand", "Demand & Shortages", "See where equipment is needed most", "<strong>Demand &amp; Shortages</strong> shows what people ask for, where supply is low, and a 3-month demand forecast."],
      ["telemetry", "Search & Feedback", "See what users search for", "<strong>Search &amp; Feedback</strong> shows recent search words and how users react to suggested listings. These signals train the ranking after 40 actions."]
    ];
    const activeTab = adminTabs.find((t) => t[0] === adminSubTab) || adminTabs[0];
    root.innerHTML =
      '<div class="ai-section-banner"><div><strong>AI Tools &amp; System Health</strong><span>Check AI services, review suspicious activity, see equipment shortages, and read search data.</span></div></div>' +
      '<div class="ai-tabs">' +
      adminTabs.map(([id, lbl, hint]) => '<button type="button" class="ai-tab ' + (adminSubTab === id ? "active" : "") + '" title="' + esc(hint) + '" data-ai-tab="' + id + '">' + lbl + "</button>").join("") +
      "</div>" +
      '<div class="ai-help">' + activeTab[3] + "</div>" +
      '<div id="ai-admin-panel"></div>';

    root.querySelectorAll("[data-ai-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        adminSubTab = btn.dataset.aiTab;
        renderAdmin();
      });
    });

    if (adminSubTab === "ops") renderAdminOps();
    else if (adminSubTab === "fraud") renderAdminFraud();
    else if (adminSubTab === "demand") renderAdminDemand();
    else renderAdminTelemetry();
  }

  function renderAdminOps() {
    const host = document.getElementById("ai-admin-panel");
    host.innerHTML = card(
      "AI System Status",
      "Each chip shows one AI service. Run a check with the buttons. A check changes nothing by itself.",
      '<div id="ai-status" class="ai-muted">Loading status…</div>' +
      '<div class="ai-action-grid">' +
      '<div class="ai-action"><button id="ai-scan" class="ai-btn primary" type="button">Scan for fraud</button><span>Check listings, accounts and messages for scam signs.</span></div>' +
      '<div class="ai-action"><button id="ai-anom" class="ai-btn" type="button">Check unusual accounts</button><span>Spot accounts with strange activity or duplicate contact details.</span></div>' +
      '<div class="ai-action"><button id="ai-rebuild" class="ai-btn ghost" type="button">Rebuild search index</button><span>Update the search data from active listings.</span></div>' +
      '</div><div id="ai-ops-out"></div>',
      "SYSTEM"
    );
    loadAiStatus();
    document.getElementById("ai-scan").addEventListener("click", async () => {
      const out = document.getElementById("ai-ops-out");
      out.innerHTML = '<p class="ai-muted">Scanning listings, accounts &amp; messages…</p>';
      const res = await API.post("/api/admin/ai/fraud-scan?scope=full", {});
      out.innerHTML = res.ok
        ? '<p class="ai-chip ok">Scan complete · new flags — listings: ' + (res.data.listings || 0) +
          ", accounts: " + (res.data.accounts || 0) + ", messages: " + (res.data.messages || 0) + "</p>"
        : '<p class="ai-error">Scan failed.</p>';
    });
    document.getElementById("ai-anom").addEventListener("click", async () => {
      const out = document.getElementById("ai-ops-out");
      out.innerHTML = '<p class="ai-muted">Scoring account activity…</p>';
      const res = await API.post("/api/admin/ai/fraud-scan?scope=anomalies", {});
      if (!res.ok) { out.innerHTML = '<p class="ai-error">Anomaly scan failed.</p>'; return; }
      out.innerHTML = res.data.available
        ? '<p class="ai-chip ok">Scored ' + (res.data.scores || []).length + " accounts</p>"
        : '<p class="ai-chip warn">' + esc(res.data.reason || "Insufficient account data") + "</p>";
    });
    document.getElementById("ai-rebuild").addEventListener("click", async () => {
      const out = document.getElementById("ai-ops-out");
      out.innerHTML = '<p class="ai-muted">Rebuilding search index…</p>';
      const res = await API.post("/api/admin/ai/embeddings/rebuild", {});
      out.innerHTML = res.ok
        ? '<p class="ai-chip ok">Indexed ' + (res.data.count || 0) + " active listings.</p>"
        : '<p class="ai-chip warn">Rebuild unavailable: ' + esc((res.data && res.data.error) || "embedding model cannot load") + "</p>";
    });
  }

  async function loadAiStatus() {
    const box = document.getElementById("ai-status");
    const res = await API.get("/api/ai/status");
    if (!res.ok || !box) return;
    const d = res.data;
    const chip = (label, ok, detail, tip) => '<span class="ai-chip ' + (ok ? "ok" : "warn") + '" title="' + esc(tip) + '">' + esc(label) + ": " + esc(detail) + "</span>";
    const mlOn = Array.isArray(d.mlRanking) ? d.mlRanking[0] : false;
    const mlCount = Array.isArray(d.mlRanking) ? d.mlRanking[1] : 0;
    box.innerHTML = '<div class="ai-chip-strip">' +
      chip("Gemini AI", d.gemini.configured, d.gemini.configured ? "Ready" : "Not set", "Powers the Assist chat and the photo and description tools.") +
      chip("Smart search", d.embeddingModel.available, d.embeddingModel.available ? "Ready" : "Basic keyword fallback", "Finds listings by meaning, not only by exact words.") +
      chip("Photo detector", d.yolo && d.yolo.available, (d.yolo && d.yolo.available) ? "Ready" : "Not loaded", "Checks uploaded photos for medical equipment.") +
      chip("Personalised ranking", mlOn, mlOn ? "Active" : "Learning (" + mlCount + " of 40 signals)", "Learns from user clicks and completed requests to rank listings.") +
      chip("Auto alerts", d.schedulerActive, d.schedulerActive ? "On timer" : "Manual only", "Sends saved-search alerts and runs checks on a timer.") +
      "</div>";
  }

  function renderAdminFraud() {
    const host = document.getElementById("ai-admin-panel");
    host.innerHTML = card(
      "Suspicious Activity for Review",
      "The system marks possible problems: same photo or text in many listings, scam words in messages, and strange account activity. It never suspends a user by itself. You decide the result.",
      '<div id="ai-flags">Loading…</div>',
      "REVIEW"
    );
    loadFlags();
  }

  async function loadFlags() {
    const box = document.getElementById("ai-flags");
    if (!box) return;
    const res = await API.get("/api/admin/ai/fraud-flags");
    if (!res.ok) { box.innerHTML = '<p class="ai-error">Could not load flags.</p>'; return; }
    const flags = res.data.flags || [];
    const users = res.data.users || {};
    if (!flags.length) { box.innerHTML = '<p class="ai-muted">No fraud flags. Clean queue ✓</p>'; return; }
    const typeLabel = (type) => ({
      DUPLICATE_IMAGE: "Same photo used again",
      SIMILAR_TEXT: "Similar listing text",
      SCAM_MESSAGE: "Scam words in message",
      ACCOUNT_PATTERN: "Unusual account activity"
    }[type] || type);
    const statusLabel = (st) => ({
      OPEN: "New — needs review",
      REVIEWING: "Under review",
      DISMISSED: "Dismissed — no problem",
      ACTION_TAKEN: "Action taken"
    }[st] || st);
    box.innerHTML = '<div class="ai-table-wrap"><table class="ai-table"><thead><tr><th>Risk score</th><th>What was found</th><th>Account</th><th>Details</th><th>Current status</th><th>Your decision</th></tr></thead><tbody>' +
      flags.map((f) => '<tr><td><span class="ai-score" title="Higher score means higher risk">' + Math.round(f.riskScore) + "</span></td><td>" + esc(typeLabel(f.detectionType)) +
        "</td><td>" + esc((users[f.userId] && users[f.userId].name) || f.userId || "—") + '</td><td class="ai-evidence">' + esc(f.evidence) +
        "</td><td>" + esc(statusLabel(f.status)) + '</td><td><select data-flag="' + esc(f.id) + '" class="ai-select" aria-label="Update review status">' +
        ["OPEN", "REVIEWING", "DISMISSED", "ACTION_TAKEN"].map((st) => '<option value="' + st + '" ' + (f.status === st ? "selected" : "") + ">" + esc(statusLabel(st)) + "</option>").join("") +
        "</select></td></tr>").join("") +
      "</tbody></table></div>";
    box.querySelectorAll("[data-flag]").forEach((sel) => sel.addEventListener("change", async () => {
      const upd = await API.put("/api/admin/ai/fraud-flags/" + encodeURIComponent(sel.dataset.flag) + "/review", { status: sel.value, notes: "Reviewed from AI console" });
      if (upd.ok) loadFlags();
    }));
  }

  function renderAdminDemand() {
    const host = document.getElementById("ai-admin-panel");
    host.innerHTML =
      card("Equipment Requests at a Glance", "Counts real equipment requests per category. Unmet demand means requests without enough active supply.",
        '<div id="ai-demand">Loading…</div>' +
        '<div class="ai-action-grid"><div class="ai-action"><button id="ai-forecast" class="ai-btn primary" type="button">Predict next 3 months</button><span>Estimates future demand from past requests.</span></div></div>' +
        '<div id="ai-forecast-out"></div>', "DEMAND") +
      card("Shortage by State and Category", "A higher score means more people ask for this item than the active supply can give. Score = unmet requests divided by (active supply + 1).", '<div id="ai-shortages">Loading…</div>', "SHORTAGES") +
      card("Region Groups", "Groups states that have a similar level of demand and supply.", '<div id="ai-regions">Loading…</div>', "REGIONS");
    loadDemand();
    loadShortages();
    loadRegions();
    document.getElementById("ai-forecast").addEventListener("click", runForecast);
  }

  async function loadDemand() {
    const box = document.getElementById("ai-demand");
    if (!box) return;
    const res = await API.get("/api/admin/ai/demand/overview");
    if (!res.ok) { box.innerHTML = '<p class="ai-error">Could not load demand data.</p>'; return; }
    const d = res.data;
    box.innerHTML =
      '<div class="ai-stats"><div><strong>' + d.totalRequests + "</strong><span>Total requests</span></div>" +
      "<div><strong>" + (d.topCategories || []).length + "</strong><span>Categories with requests</span></div>" +
      "<div><strong>" + (d.unmetDemand || []).length + "</strong><span>States with unmet demand</span></div></div>" +
      ((d.topCategories || []).length
        ? '<div class="ai-table-wrap"><table class="ai-table"><thead><tr><th>Category</th><th>Requests</th><th>Completed</th><th>Unfulfilled</th><th>Active listings</th></tr></thead><tbody>' +
          d.topCategories.map((c) => "<tr><td>" + esc(c.name) + "</td><td>" + c.requests + "</td><td>" + c.completed + "</td><td>" + c.unfulfilled + "</td><td>" + c.activeListings + "</td></tr>").join("") +
          "</tbody></table></div>"
        : '<p class="ai-muted">No request activity recorded yet.</p>') +
      ((d.unmetDemand || []).length ? '<p class="ai-note">Highest unmet demand: ' + d.unmetDemand.slice(0, 3).map((s) => esc(s.state) + " (" + s.unfulfilled + ")").join(", ") + "</p>" : "");
  }

  async function loadShortages() {
    const box = document.getElementById("ai-shortages");
    if (!box) return;
    const res = await API.get("/api/admin/ai/demand/shortages");
    if (!res.ok) { box.innerHTML = '<p class="ai-error">Could not load shortage matrix.</p>'; return; }
    const rows = (res.data.rows || []).slice(0, 15);
    if (!rows.length) { box.innerHTML = '<p class="ai-muted">No shortage records yet.</p>'; return; }
    box.innerHTML = '<div class="ai-table-wrap"><table class="ai-table"><thead><tr><th>State</th><th>Category</th><th>Requests</th><th>Not fulfilled</th><th>Active supply</th><th>Shortage score</th></tr></thead><tbody>' +
      rows.map((r) => "<tr><td>" + esc(r.state) + "</td><td>" + esc(r.categoryName) + "</td><td>" + r.demand + "</td><td>" + r.unfulfilled + "</td><td>" + r.activeSupply + '</td><td><span class="ai-score">' + r.shortageScore + "</span></td></tr>").join("") +
      "</tbody></table></div>";
  }

  async function loadRegions() {
    const box = document.getElementById("ai-regions");
    if (!box) return;
    const res = await API.get("/api/admin/ai/demand/regions");
    if (!res.ok) { box.innerHTML = '<p class="ai-error">Could not load regional clusters.</p>'; return; }
    if (!res.data.available) {
      box.innerHTML = '<p class="ai-chip warn">' + esc(res.data.reason || "K-Means unavailable") + "</p>";
      return;
    }
    box.innerHTML = (res.data.clusters || []).map((cl) =>
      '<div class="ai-listing-row"><div><strong>Cluster ' + cl.cluster + ": " + esc(cl.profile) +
      '</strong><div class="ai-muted">Avg unmet: ' + cl.avgUnfulfilled + " · Avg supply: " + cl.avgActiveListings +
      " · States: " + cl.states.map((s) => esc(s.state)).join(", ") + "</div></div></div>"
    ).join("");
  }

  async function runForecast() {
    const out = document.getElementById("ai-forecast-out");
    out.innerHTML = '<p class="ai-muted">Forecasting from real request history…</p>';
    const res = await API.post("/api/admin/ai/demand/forecast", { months: 3, persist: true });
    if (!res.ok) { out.innerHTML = '<p class="ai-error">Forecast failed.</p>'; return; }
    const d = res.data;
    if (!(d.forecasts || []).length) {
      out.innerHTML = '<p class="ai-chip warn">' + esc((d.limitations || ["No data"])[0]) + "</p>";
      return;
    }
    out.innerHTML = '<div class="ai-table-wrap"><table class="ai-table"><thead><tr><th>Category</th><th>State</th><th>Month</th><th>Expected requests</th><th>Method</th></tr></thead><tbody>' +
      d.forecasts.map((f) => "<tr><td>" + esc(f.categoryName) + "</td><td>" + esc(f.state) + "</td><td>" + esc(f.forecastPeriod) +
        "</td><td>" + f.predictedDemand + '</td><td><span class="ai-chip ' + (f.method === "xgboost" ? "ok" : "warn") + '">' + esc(f.method) + "</span></td></tr>").join("") +
      "</tbody></table></div>" +
      (d.limitations || []).map((l) => '<p class="ai-note">⚠ ' + esc(l) + "</p>").join("");
  }

  async function renderAdminTelemetry() {
    const host = document.getElementById("ai-admin-panel");
    host.innerHTML =
      card("User Feedback Signals", "Shows how users react to suggested listings: clicks, requests, completed handovers and dismissals. At 40 signals, the ranking starts to learn from them.", '<div id="ai-fb-sum">Loading…</div>', "FEEDBACK") +
      card("Recent Smart Searches", "Latest search words from users in English and Hindi.", '<div id="ai-searches">Loading…</div>', "SEARCH");

    const [fbRes, srRes] = await Promise.all([API.get("/api/admin/ai/feedback/summary"), API.get("/api/admin/ai/searches")]);
    const fbBox = document.getElementById("ai-fb-sum");
    if (fbRes.ok && fbBox) {
      const f = fbRes.data;
      const by = f.byType || {};
      fbBox.innerHTML =
        '<div class="ai-stats"><div><strong>' + (f.total || 0) + " / " + (f.mlThreshold || 40) + "</strong><span>Total signals</span></div>" +
        "<div><strong>" + (by.CLICK || 0) + "</strong><span>Clicks</span></div>" +
        "<div><strong>" + (by.REQUEST || 0) + "</strong><span>Requests</span></div>" +
        "<div><strong>" + (by.COMPLETED || 0) + "</strong><span>Completed</span></div></div>" +
        '<span class="ai-chip ' + (f.mlRankingEligible ? "ok" : "warn") + '">' +
        (f.mlRankingEligible ? "Learning is active" : "Waiting for 40 signals before learning starts") + "</span>";
    }
    const srBox = document.getElementById("ai-searches");
    if (srRes.ok && srBox) {
      const rows = (srRes.data.searches || []).slice(0, 20);
      srBox.innerHTML = rows.length
        ? '<div class="ai-table-wrap"><table class="ai-table"><thead><tr><th>Query</th><th>Lang</th><th>Results</th><th>When</th></tr></thead><tbody>' +
          rows.map((r) => "<tr><td>" + esc(r.searchQuery) + "</td><td>" + esc(r.language) + "</td><td>" + r.resultCount + "</td><td>" + esc((r.createdAt || "").slice(0, 16).replace("T", " ")) + "</td></tr>").join("") +
          "</tbody></table></div>"
        : '<p class="ai-muted">No logged searches yet.</p>';
    }
  }

  /* ---------------- mount ---------------- */
  const renderers = { recipient: renderRecipient, seller: renderSeller, admin: renderAdmin };
  let lastSig = null;
  function activeRole() {
    const container = document.querySelector(".container[data-role]");
    if (container && renderers[container.dataset.role]) return container.dataset.role;
    if (page === "seller.html") return "seller";
    if (page === "admin.html") return "admin";
    return "recipient";
  }
  function refresh() {
    const u = user();
    const role = activeRole();
    const sig = (u ? u.id : "anon") + "|" + role + "|" + (Store.getState().categories || []).length;
    if (sig !== lastSig) { lastSig = sig; renderers[role](); }
  }
  window.ArogyaAI = {
    openPreferences,
    openRecommendations: openRecs,
    onRender: () => {
      const role = activeRole();
      if (role === "recipient") mountRecipient();
      else if (role === "seller") renderSeller();
    }
  };
  Store.subscribe(refresh);
  Store.init().then(refresh);
  refresh();
})();
