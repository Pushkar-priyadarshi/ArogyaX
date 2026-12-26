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
  async function renderRecipient() {
    const u = user();
    if (!u || u.role === "ADMIN") { root.innerHTML = ""; return; }
    root.innerHTML =
      '<div class="ai-section-banner"><div><strong>AI Discovery &amp; Smart Matching</strong><span>Natural-language search, explainable match scores, and automated match alerts</span></div></div>' +
      card("Smart Equipment Search", "Natural language, English or हिंदी — understands terms like \"free\", \"under 5000\", city names, and equipment typos.",
        '<div class="ai-search-row"><input id="ai-q" type="text" placeholder="e.g. free wheelchair near Bhopal / oxygen under 7000" value="' + esc(lastQuery) + '"><button id="ai-search-btn" type="button">Search</button></div>' +
        '<div class="ai-quick-row"><span class="ai-muted">Try:</span>' +
        ["free wheelchair", "oxygen concentrator", "hospital bed", "walker Bhopal"]
          .map((sample) => '<button type="button" class="ai-chip-btn" data-sample-q="' + esc(sample) + '">' + esc(sample) + "</button>").join("") +
        '</div><div id="ai-search-results"></div>', "SEARCH") +
      card("Recommended For You", "Transparent 6-factor match scoring from your saved preferences and real exchange history. ML re-ranking activates after ≥40 real feedback events.",
        '<div id="ai-recs" class="ai-muted">Loading recommendations…</div>', "MATCH") +
      card("Match Preferences & Alerts", "Saved in MySQL. ArogyaX notifies you automatically when a newly approved listing scores ≥ 60%.",
        '<div id="ai-prefs">Loading…</div>', "ALERTS");

    document.getElementById("ai-search-btn").addEventListener("click", runSearch);
    document.getElementById("ai-q").addEventListener("keydown", (e) => { if (e.key === "Enter") runSearch(); });
    root.querySelectorAll("[data-sample-q]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.getElementById("ai-q").value = btn.dataset.sampleQ;
        runSearch();
      });
    });
    loadRecommendations();
    loadPreferences();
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
      document.getElementById("pf-msg").textContent = saved.ok ? "Saved ✓" : "Save failed.";
      if (saved.ok) loadRecommendations();
    });
  }

  /* ---------------- Seller ---------------- */
  let lastDraft = null;
  async function renderSeller() {
    const u = user();
    if (!u || u.role === "ADMIN") { root.innerHTML = ""; return; }
    root.innerHTML =
      '<div class="ai-section-banner"><div><strong>AI Listing Studio</strong><span>Draft clean descriptions, run OpenCV photo quality checks, and apply directly to the posting wizard</span></div></div>' +
      card("AI Listing Assistant", "Photo quality analysis (OpenCV + perceptual duplicate check) and factual description drafting. Nothing publishes without your review.",
        '<div class="ai-form-grid">' +
        '<label>Listing title<input id="ai-title" placeholder="e.g. Foldable wheelchair"></label>' +
        '<label>Brand (only if known)<input id="ai-brand" placeholder="Never invented by AI"></label>' +
        '<label>Condition<select id="ai-cond"><option>Good</option><option>Like New</option><option>New</option><option>Fair</option></select></label>' +
        '<label>Category<select id="ai-cat"></select></label>' +
        '<label class="ai-wide">Notes<input id="ai-notes" placeholder="Accessories, age, reason for selling…"></label>' +
        "</div>" +
        '<div class="ai-btn-row"><button id="ai-desc" class="ai-btn primary" type="button">Draft description</button>' +
        '<label class="ai-btn ghost ai-file">Analyse photo<input id="ai-photo" type="file" accept="image/png,image/jpeg,image/webp" hidden></label></div>' +
        '<div id="ai-desc-out"></div><div id="ai-img-out"></div>', "STUDIO");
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
    const fd = new FormData();
    fd.append("image", file);
    const res = await API.postForm("/api/ai/listing/analyse-image", fd);
    if (!res.ok) { out.innerHTML = '<p class="ai-error">' + esc((res.data && res.data.error) || "Analysis failed.") + "</p>"; return; }
    const d = res.data;
    const q = d.quality || {};
    const hasDraft = Boolean(d.draft && (d.draft.title || d.draft.description || d.draft.categoryId));
    out.innerHTML = '<div class="ai-result"><div class="ai-result-head"><strong>Photo Analysis</strong>' +
      '<span class="ai-chip ' + (d.vlm.available ? "ok" : "warn") + '">' + (d.vlm.available ? "Gemini vision" : "OpenCV quality · " + esc(d.vlm.reason || "")) + "</span></div>" +
      '<div class="ai-stats" style="margin-top:8px">' +
      "<div><strong>" + (q.width || "?") + "×" + (q.height || "?") + "</strong><span>Resolution</span></div>" +
      "<div><strong>" + (q.sharpness != null ? q.sharpness : "?") + "</strong><span>Sharpness (" + (q.isBlurry ? "blurry" : "sharp") + ")</span></div>" +
      "<div><strong>" + (q.brightness != null ? q.brightness : "?") + "</strong><span>Brightness</span></div></div>" +
      '<ul class="ai-facts">' +
      (d.warnings || []).map((w) => "<li>⚠ " + esc(w) + "</li>").join("") +
      "<li>Equipment detection: " + (d.detection.available ? (d.detection.labels || []).map((l) => esc(l.label) + " " + Math.round(l.confidence * 100) + "%").join(", ") : "skipped — " + esc(d.detection.reason || "")) + "</li>" +
      "<li>Damage: " + esc(d.damage || "not assessed") + "</li>" +
      "</ul>" +
      (hasDraft ? '<div class="ai-btn-row"><button type="button" class="ai-btn primary" id="ai-apply-photo">Apply Photo Draft to Wizard ↑</button></div>' : "") +
      (d.draft && d.draft.description ? '<p class="ai-muted">Suggested title: ' + esc(d.draft.title || "—") + '</p><textarea readonly rows="3">' + esc(d.draft.description) + "</textarea>" : "") +
      '<p class="ai-note">' + esc(d.note || "") + "</p></div>";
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
    root.innerHTML =
      '<div class="ai-section-banner"><div><strong>AI Operations &amp; Decision Intelligence</strong><span>Fraud review, shortage matrix, regional clustering, forecasting, and search telemetry</span></div></div>' +
      '<div class="ai-tabs">' +
      [
        ["ops", "Operations & Health"],
        ["fraud", "Fraud & Anomalies"],
        ["demand", "Demand & Shortages"],
        ["telemetry", "Search & ML Signals"]
      ].map(([id, lbl]) => '<button type="button" class="ai-tab ' + (adminSubTab === id ? "active" : "") + '" data-ai-tab="' + id + '">' + lbl + "</button>").join("") +
      "</div>" +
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
      "AI Operations & System Status",
      "Run integrity scans or rebuild the FAISS vector index from active MySQL listings.",
      '<div id="ai-status" class="ai-muted">Loading status…</div>' +
      '<div class="ai-btn-row">' +
      '<button id="ai-scan" class="ai-btn primary" type="button">Run full fraud scan</button>' +
      '<button id="ai-anom" class="ai-btn" type="button">Run Isolation Forest anomalies</button>' +
      '<button id="ai-rebuild" class="ai-btn ghost" type="button">Rebuild FAISS index</button>' +
      '</div><div id="ai-ops-out"></div>',
      "OPS"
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
      out.innerHTML = '<p class="ai-muted">Rebuilding FAISS index…</p>';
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
    const chip = (label, ok, detail) => '<span class="ai-chip ' + (ok ? "ok" : "warn") + '">' + esc(label) + ": " + esc(detail) + "</span>";
    box.innerHTML = '<div class="ai-chip-strip">' +
      chip("Gemini", d.gemini.configured, d.gemini.configured ? "configured" : "key not set") +
      chip("Embeddings", d.embeddingModel.available, d.embeddingModel.available ? d.embeddingModel.model : "keyword fallback") +
      chip("YOLO", d.yolo && d.yolo.available, (d.yolo && d.yolo.available) ? "weights loaded" : "not loaded") +
      chip("ML ranking", Array.isArray(d.mlRanking) ? d.mlRanking[0] : false, (Array.isArray(d.mlRanking) ? d.mlRanking[1] : 0) + "/40 feedback signals") +
      chip("Scheduler", d.schedulerActive, d.schedulerActive ? "active" : "manual") +
      "</div>";
  }

  function renderAdminFraud() {
    const host = document.getElementById("ai-admin-panel");
    host.innerHTML = card(
      "Fraud & Risk Review Queue",
      "Duplicate images (pHash), near-duplicate text, scam message patterns, and account heuristics. Suspensions remain human decisions.",
      '<div id="ai-flags">Loading…</div>',
      "SAFETY"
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
    box.innerHTML = '<div class="ai-table-wrap"><table class="ai-table"><thead><tr><th>Risk</th><th>Type</th><th>User</th><th>Evidence</th><th>Status</th><th>Review</th></tr></thead><tbody>' +
      flags.map((f) => '<tr><td><span class="ai-score">' + Math.round(f.riskScore) + "</span></td><td>" + esc(f.detectionType) +
        "</td><td>" + esc((users[f.userId] && users[f.userId].name) || f.userId || "—") + '</td><td class="ai-evidence">' + esc(f.evidence) +
        "</td><td>" + esc(f.status) + '</td><td><select data-flag="' + esc(f.id) + '" class="ai-select">' +
        ["OPEN", "REVIEWING", "DISMISSED", "ACTION_TAKEN"].map((st) => '<option value="' + st + '" ' + (f.status === st ? "selected" : "") + ">" + st + "</option>").join("") +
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
      card("Demand & Shortage Intelligence", "Live aggregation of real equipment requests, state×category shortage scores, K-Means regional clusters, and forecasting.",
        '<div id="ai-demand">Loading…</div>' +
        '<div class="ai-btn-row"><button id="ai-forecast" class="ai-btn primary" type="button">Run 3-month forecast</button></div>' +
        '<div id="ai-forecast-out"></div>', "DEMAND") +
      card("State × Category Shortage Matrix", "shortageScore = unfulfilled requests / (active supply + 1)", '<div id="ai-shortages">Loading…</div>', "SHORTAGES") +
      card("Regional K-Means Clusters", "Groups Indian states by request demand vs active supply.", '<div id="ai-regions">Loading…</div>', "CLUSTERS");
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
      '<div class="ai-stats"><div><strong>' + d.totalRequests + "</strong><span>total requests</span></div>" +
      "<div><strong>" + (d.topCategories || []).length + "</strong><span>categories with activity</span></div>" +
      "<div><strong>" + (d.unmetDemand || []).length + "</strong><span>states with unmet demand</span></div></div>" +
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
    box.innerHTML = '<div class="ai-table-wrap"><table class="ai-table"><thead><tr><th>State</th><th>Category</th><th>Demand</th><th>Unfulfilled</th><th>Active Supply</th><th>Shortage Score</th></tr></thead><tbody>' +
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
    out.innerHTML = '<div class="ai-table-wrap"><table class="ai-table"><thead><tr><th>Category</th><th>State</th><th>Period</th><th>Predicted</th><th>Method</th></tr></thead><tbody>' +
      d.forecasts.map((f) => "<tr><td>" + esc(f.categoryName) + "</td><td>" + esc(f.state) + "</td><td>" + esc(f.forecastPeriod) +
        "</td><td>" + f.predictedDemand + '</td><td><span class="ai-chip ' + (f.method === "xgboost" ? "ok" : "warn") + '">' + esc(f.method) + "</span></td></tr>").join("") +
      "</tbody></table></div>" +
      (d.limitations || []).map((l) => '<p class="ai-note">⚠ ' + esc(l) + "</p>").join("");
  }

  async function renderAdminTelemetry() {
    const host = document.getElementById("ai-admin-panel");
    host.innerHTML =
      card("Recommendation Feedback & ML Readiness", "Tracks real user signals (CLICK, REQUEST, COMPLETED, DISMISS) stored in MySQL.", '<div id="ai-fb-sum">Loading…</div>', "ML") +
      card("Recent Smart Searches", "Latest queries logged across English and Hindi.", '<div id="ai-searches">Loading…</div>', "SEARCH");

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
        (f.mlRankingEligible ? "Stage-2 LogisticRegression active" : "Waiting for 40 signals before Stage-2 ML activates") + "</span>";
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
  Store.subscribe(refresh);
  Store.init().then(refresh);
  refresh();
})();
