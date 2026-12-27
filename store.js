// ArogyaX Client Store — API-backed cache of the Flask/MySQL backend.
// The server is the source of truth; localStorage only retains theme/language preferences.
// Local domain checks (prohibited-medicine detection, etc.) are UX mirrors of server rules.

(function () {
  const API = window.ArogyaAPI;

  const PROHIBITED_TERMS = [
    "tablet", "capsule", "syrup", "medicine", "antibiotic", "insulin",
    "injection", "syringe", "needle", "bandage", "gauze", "gloves",
    "saline", "iv fluid", "consumable", "ointment", "drops", "paracetamol"
  ];

  let state = emptyState();
  const listeners = new Set();
  let initPromise = null;

  function emptyState() {
    return {
      categories: [],
      users: [],
      listings: [],
      requests: [],
      conversations: [],
      messages: [],
      wishlist: [],
      reports: [],
      notifications: [],
      savedSearches: [],
      myReviews: [],
      verificationRequests: [],
      adminVerifications: [],
      analytics: null,
      loggedInUserId: null,
      activePersonas: { recipient: null, seller: null, admin: null },
      backendError: null
    };
  }

  function notifyListeners() {
    listeners.forEach((fn) => fn(state));
  }

  function subscribe(fn) {
    listeners.add(fn);
    return () => listeners.delete(fn);
  }

  function normalizeConditionForApi(value) {
    const map = { NEW: "New", LIKE_NEW: "Like New", "LIKE NEW": "Like New", GOOD: "Good", FAIR: "Fair" };
    const raw = String(value || "").trim();
    return map[raw.toUpperCase()] || raw;
  }

  function errText(res) {
    if (res.status === 0) return res.data && res.data.error ? res.data.error : "Network error.";
    return (res.data && res.data.error) || `Request failed (HTTP ${res.status}).`;
  }

  function absolutizeListing(listing) {
    if (listing && Array.isArray(listing.images)) {
      listing.images.forEach((img) => {
        if (img.imageUrl && img.imageUrl.startsWith("/")) img.imageUrl = API.base + img.imageUrl;
      });
    }
    return listing;
  }

  function upsertListing(listing) {
    absolutizeListing(listing);
    const idx = state.listings.findIndex((l) => l.id === listing.id);
    if (idx >= 0) state.listings[idx] = listing;
    else state.listings.unshift(listing);
    if (listing.seller) cacheUser(listing.seller);
    return listing;
  }

  function cacheUser(profile) {
    if (!profile || !profile.id) return profile;
    const idx = state.users.findIndex((u) => u.id === profile.id);
    if (idx >= 0) state.users[idx] = Object.assign({}, state.users[idx], profile);
    else state.users.push(profile);
    return profile;
  }

  function replaceRequest(request) {
    const idx = state.requests.findIndex((r) => r.id === request.id);
    if (idx >= 0) state.requests[idx] = request;
    else state.requests.unshift(request);
    if (request.requester) cacheUser(request.requester);
  }

  // ---- Hydration ----
  function hydrate(data) {
    state.backendError = null;
    state.categories = data.categories || [];
    state.listings = (data.listings || []).map(absolutizeListing);
    state.requests = data.requests || [];
    state.wishlist = data.wishlist || [];
    state.conversations = data.conversations || [];
    state.messages = data.messages || [];
    state.notifications = data.notifications || [];
    state.savedSearches = data.savedSearches || [];
    state.myReviews = data.myReviews || [];
    state.verificationRequests = data.verificationRequests || [];
    state.adminVerifications = [];
    state.analytics = null;
    state.users = [];
    state.reports = [];
    if (data.me) {
      cacheUser(data.me);
      state.loggedInUserId = data.me.id;
      if (data.me.role === "ADMIN") state.activePersonas.admin = data.me.id;
      else {
        state.activePersonas.recipient = data.me.id;
        state.activePersonas.seller = data.me.id;
      }
    } else {
      state.loggedInUserId = null;
      state.activePersonas = { recipient: null, seller: null, admin: null };
    }
    (data.myListings || []).forEach((l) => upsertListing(l));
    state.listings.forEach((l) => l.seller && cacheUser(l.seller));
    state.requests.forEach((r) => r.requester && cacheUser(r.requester));
  }

  async function hydrateAdmin() {
    const [usersRes, listingsRes, reportsRes, verRes, analyticsRes] = await Promise.all([
      API.get("/api/admin/users"),
      API.get("/api/admin/listings"),
      API.get("/api/admin/reports"),
      API.get("/api/admin/verifications"),
      API.get("/api/admin/analytics")
    ]);
    if (usersRes.ok) state.users = usersRes.data.items;
    if (listingsRes.ok) state.listings = listingsRes.data.items.map(absolutizeListing);
    if (reportsRes.ok) state.reports = reportsRes.data.items;
    if (verRes.ok) state.adminVerifications = verRes.data.items || [];
    if (analyticsRes.ok) state.analytics = analyticsRes.data;
    const me = findUser(state.loggedInUserId);
    if (me) cacheUser(me);
  }

  async function hydrateUserReports() {
    const res = await API.get("/api/reports/mine");
    if (res.ok) state.reports = res.data.items || [];
  }

  async function init() {
    try {
      const res = await API.get("/api/bootstrap");
      if (!res.ok) throw new Error(errText(res));
      hydrate(res.data);
      if (state.loggedInUserId) {
        const me = findUser(state.loggedInUserId);
        if (me && me.role === "ADMIN") await hydrateAdmin();
        else await hydrateUserReports();
      }
    } catch (err) {
      state.backendError =
        "Cannot reach the ArogyaX API at " + API.base +
        ". Start the Flask server (python backend/run.py) and reload.";
      console.error("[ArogyaX]", err);
    }
    notifyListeners();
    return state;
  }

  // ---- Lookups (synchronous, cache-backed) ----
  function findUser(id) {
    return state.users.find((u) => u.id === id);
  }

  function findCategory(id) {
    return state.categories.find((c) => c.id === id);
  }

  function findListing(id) {
    return state.listings.find((l) => l.id === id);
  }

  function detectProhibitedMedicine(text) {
    const lower = (text || "").toLowerCase();
    return PROHIBITED_TERMS.find((term) => new RegExp(`\\b${term}s?\\b`, "i").test(lower)) || null;
  }

  function getLoggedInUser() {
    if (!state.loggedInUserId) return null;
    return findUser(state.loggedInUserId) || null;
  }

  // ---- Image helpers for the seller wizard ----
  async function dataUrlToBlob(url) {
    try {
      const res = await fetch(url);
      const blob = await res.blob();
      return blob && blob.type && blob.type !== "image/svg+xml" ? blob : null;
    } catch {
      return null;
    }
  }

  function svgThumbToPngBlob(dataUrl) {
    return new Promise((resolve) => {
      const img = new Image();
      img.onload = () => {
        try {
          const canvas = document.createElement("canvas");
          canvas.width = img.naturalWidth || 640;
          canvas.height = img.naturalHeight || 480;
          canvas.getContext("2d").drawImage(img, 0, 0);
          canvas.toBlob((blob) => resolve(blob), "image/png");
        } catch {
          resolve(null);
        }
      };
      img.onerror = () => resolve(null);
      img.src = dataUrl;
    });
  }

  function fallbackThumbBlob(payload) {
    const seed = window.AROGYAX_SEED;
    if (!seed || !seed.svgThumb) return Promise.resolve(null);
    const cat = findCategory(payload.categoryId);
    const icon = (seed.ICONS && (seed.ICONS[cat ? cat.icon : "other"] || seed.ICONS.other)) || "";
    const thumb = seed.svgThumb(
      String(payload.title || "Equipment").slice(0, 26),
      `${cat ? cat.name : "Equipment"} • ${payload.city || ""}`,
      "#0f766e",
      icon
    );
    return svgThumbToPngBlob(thumb);
  }

  async function collectImageBlobs(payload, isEdit) {
    const entries = (payload.images || []).slice(0, 5);
    entries.sort((a, b) => ((b && b.isCover ? 1 : 0) - (a && a.isCover ? 1 : 0)));
    const blobs = [];
    for (let i = 0; i < entries.length; i += 1) {
      const entry = entries[i];
      if (entry instanceof Blob) {
        blobs.push({ blob: entry, name: entry.name || `photo-${i + 1}.png` });
      } else if (entry && entry.file instanceof Blob) {
        blobs.push({ blob: entry.file, name: entry.name || entry.file.name || `photo-${i + 1}.png` });
      } else {
        const url = typeof entry === "string" ? entry : entry && entry.imageUrl;
        if (typeof url === "string" && url.startsWith("data:")) {
          const blob = await dataUrlToBlob(url);
          if (blob) {
            const ext = (blob.type.split("/")[1] || "png").replace("jpeg", "jpg");
            blobs.push({ blob, name: (entry && entry.name) || `photo-${i + 1}.${ext}` });
          }
        }
      }
    }
    return blobs;
  }

  // ---- Recipient actions ----
  function incrementListingView(listingId) {
    API.get(`/api/listings/${listingId}`)
      .then((res) => {
        if (res.ok && res.data.listing) {
          upsertListing(res.data.listing);
          notifyListeners();
        }
      })
      .catch(() => {});
  }

  async function toggleWishlist(userId, listingId) {
    const existing = state.wishlist.find((w) => w.userId === userId && w.listingId === listingId);
    const res = existing
      ? await API.del(`/api/wishlist/${listingId}`)
      : await API.post(`/api/wishlist/${listingId}`);
    if (!res.ok && !(existing && res.status === 404)) {
      notifyListeners();
      return Boolean(existing);
    }
    if (existing) {
      state.wishlist = state.wishlist.filter((w) => !(w.userId === userId && w.listingId === listingId));
    } else {
      const entry = (res.data && (res.data.wishlist || res.data.item)) || {
        userId,
        listingId,
        createdAt: new Date().toISOString()
      };
      state.wishlist.push(entry);
    }
    notifyListeners();
    return !existing;
  }

  async function submitRequest(requesterId, listingId, message) {
    const res = await API.post("/api/requests", { listingId, message: message || "" });
    if (!res.ok) return { ok: false, error: errText(res) };
    replaceRequest(res.data.request);
    notifyListeners();
    return { ok: true, request: res.data.request };
  }

  const TRANSITION_ACTIONS = {
    ACCEPTED: "accept",
    REJECTED: "reject",
    CANCELLED: "cancel",
    COMPLETED: "complete"
  };

  async function transitionRequest(requestId, actorId, nextStatus) {
    const action = TRANSITION_ACTIONS[nextStatus];
    if (!action) return { ok: false, error: "Invalid request transition." };
    const res = await API.put(`/api/requests/${requestId}/${action}`);
    if (!res.ok) return { ok: false, error: errText(res) };
    replaceRequest(res.data.request);
    if (nextStatus === "ACCEPTED") {
      const convRes = await API.get("/api/messages/conversations");
      if (convRes.ok) state.conversations = convRes.data.items || [];
    }
    notifyListeners();
    return { ok: true, request: res.data.request };
  }

  // ---- Handover, reviews, verification, saved searches ----
  async function startHandover(requestId) {
    const res = await API.post(`/api/requests/${requestId}/handover`);
    if (!res.ok) return { ok: false, error: errText(res) };
    if (res.data.request) replaceRequest(res.data.request);
    notifyListeners();
    return { ok: true, request: res.data.request, handover: res.data.handover };
  }

  async function confirmHandover(handoverId, code) {
    const res = await API.post(`/api/handovers/${handoverId}/confirm`, { code: code || "" });
    if (!res.ok) return { ok: false, error: errText(res) };
    const completed = res.data.handover && res.data.handover.status === "COMPLETED";
    if (completed) await init();
    else {
      if (res.data.request) replaceRequest(res.data.request);
      notifyListeners();
    }
    return { ok: true, request: res.data.request, handover: res.data.handover, completed };
  }

  async function cancelHandover(handoverId) {
    const res = await API.put(`/api/handovers/${handoverId}/cancel`);
    if (!res.ok) return { ok: false, error: errText(res) };
    if (res.data.request) replaceRequest(res.data.request);
    notifyListeners();
    return { ok: true };
  }

  async function submitReview(requestId, rating, comment) {
    const res = await API.post(`/api/requests/${requestId}/reviews`, {
      rating: Number(rating) || 0,
      comment: comment || ""
    });
    if (!res.ok) return { ok: false, error: errText(res) };
    state.myReviews.unshift(res.data.review);
    notifyListeners();
    return { ok: true, review: res.data.review };
  }

  async function submitVerification(docType, note, file) {
    if (!file) return { ok: false, error: "Please attach a document." };
    const form = new FormData();
    form.append("docType", docType || "OTHER");
    form.append("note", note || "");
    form.append("document", file, file.name || "document");
    const res = await API.postForm("/api/verification", form);
    if (!res.ok) return { ok: false, error: errText(res) };
    state.verificationRequests.unshift(res.data.verification);
    notifyListeners();
    return { ok: true, verification: res.data.verification };
  }

  async function saveSearch(name, filters) {
    const res = await API.post("/api/saved-searches", { name: name || "", filters: filters || {} });
    if (!res.ok) return { ok: false, error: errText(res) };
    state.savedSearches.unshift(res.data.savedSearch);
    notifyListeners();
    return { ok: true, savedSearch: res.data.savedSearch };
  }

  async function deleteSavedSearch(searchId) {
    const res = await API.del(`/api/saved-searches/${searchId}`);
    if (!res.ok) return { ok: false, error: errText(res) };
    state.savedSearches = state.savedSearches.filter((s) => s.id !== searchId);
    notifyListeners();
    return { ok: true };
  }

  async function ensureConversation(listingId, userA, userB) {
    const meId = state.loggedInUserId;
    const otherId = userA === meId ? userB : userA;
    const res = await API.post("/api/messages/ensure", { listingId, otherUserId: otherId });
    if (!res.ok || !res.data.conversation) return null;
    const conv = res.data.conversation;
    const idx = state.conversations.findIndex((c) => c.id === conv.id);
    if (idx >= 0) state.conversations[idx] = conv;
    else state.conversations.unshift(conv);
    notifyListeners();
    return conv;
  }

  async function sendMessage(conversationId, senderId, content) {
    const res = await API.post("/api/messages", { conversationId, content: content || "" });
    if (!res.ok) return { ok: false, error: errText(res) };
    state.messages.push(res.data.message);
    notifyListeners();
    return { ok: true, message: res.data.message };
  }

  async function markConversationRead(conversationId, userId) {
    state.messages.forEach((m) => {
      if (m.conversationId === conversationId && m.senderId !== userId && !m.isRead) m.isRead = true;
    });
    notifyListeners();
    await API.put(`/api/messages/conversation/${conversationId}/read`);
  }

  async function submitReport(reporterId, listingId, reason, description, reportedUserId) {
    const body = {
      listingId,
      reason,
      description: (description || "").trim()
    };
    if (reportedUserId) body.reportedUserId = reportedUserId;
    const res = await API.post("/api/reports", body);
    if (!res.ok) return { ok: false, error: errText(res) };
    const report = res.data.report;
    const me = getLoggedInUser();
    if (me && me.role === "ADMIN") state.reports.unshift(report);
    else state.reports.unshift(report);
    notifyListeners();
    return { ok: true, report };
  }

  async function markNotificationRead(notifId) {
    const n = state.notifications.find((x) => x.id === notifId);
    if (n) {
      n.isRead = true;
      notifyListeners();
    }
    await API.put(`/api/notifications/${notifId}/read`);
  }

  async function markAllNotificationsRead() {
    state.notifications.forEach((n) => {
      n.isRead = true;
    });
    notifyListeners();
    await API.put("/api/notifications/read-all");
  }

  // ---- Seller / donor actions ----
  async function saveListing(sellerId, payload, editId) {
    if (payload.isMedicineOrConsumable) {
      return {
        ok: false,
        error: "Medicines and consumables are prohibited under the Drugs and Cosmetics Act, 1940 & Medical Devices Rules, 2017."
      };
    }
    const prohibitedHit = detectProhibitedMedicine(`${payload.title || ""} ${payload.description || ""}`);
    if (prohibitedHit) {
      return {
        ok: false,
        error: `Blocked term "${prohibitedHit}": medicines and consumables cannot be listed under the Drugs and Cosmetics Act, 1940.`
      };
    }

    const fields = {
      title: String(payload.title || "").trim(),
      description: String(payload.description || "").trim(),
      brand: String(payload.brand || "").trim(),
      categoryId: payload.categoryId,
      condition: normalizeConditionForApi(payload.condition),
      quantity: String(Number(payload.quantity) || 1),
      isFree: payload.isFree ? "true" : "false",
      price: String(payload.isFree ? 0 : Math.max(0, Number(payload.price) || 0)),
      city: String(payload.city || "").trim(),
      state: String(payload.state || "").trim(),
      pincode: String(payload.pincode || ""),
      pickupOrDelivery: payload.pickupOrDelivery || "EITHER"
    };

    const blobs = await collectImageBlobs(payload, Boolean(editId));
    if ((!editId || blobs.length) && blobs.length < 4) {
      return { ok: false, error: "Minimum 4 photos are required. Add clear, original photos of the equipment." };
    }
    let res;
    if (blobs.length) {
      const form = new FormData();
      Object.keys(fields).forEach((key) => form.append(key, fields[key]));
      blobs.forEach((entry) => form.append("images", entry.blob, entry.name));
      res = editId
        ? await API.putForm(`/api/listings/${editId}`, form)
        : await API.postForm("/api/listings", form);
    } else {
      res = editId
        ? await API.put(`/api/listings/${editId}`, fields)
        : await API.post("/api/listings", fields);
    }
    if (!res.ok) return { ok: false, error: errText(res) };
    upsertListing(res.data.listing);
    notifyListeners();
    return { ok: true, listing: res.data.listing };
  }

  async function sellerUpdateListingStatus(sellerId, listingId, nextStatus) {
    const res = await API.put(`/api/listings/${listingId}/status`, { status: nextStatus });
    if (!res.ok) return { ok: false, error: errText(res) };
    upsertListing(res.data.listing);
    notifyListeners();
    return { ok: true, listing: res.data.listing };
  }

  // ---- Administrator actions ----
  async function adminModerateListing(listingId, decision, reason) {
    if (decision === "REJECT" && !(reason || "").trim()) {
      return { ok: false, error: "Please provide a clear rejection reason for the donor." };
    }
    const res =
      decision === "APPROVE"
        ? await API.put(`/api/admin/listings/${listingId}/approve`)
        : await API.put(`/api/admin/listings/${listingId}/reject`, { reason: (reason || "").trim() });
    if (!res.ok) return { ok: false, error: errText(res) };
    upsertListing(res.data.listing);
    notifyListeners();
    return { ok: true, listing: res.data.listing };
  }

  async function adminToggleUserActive(userId) {
    const user = findUser(userId);
    if (!user) return { ok: false, error: "User not found." };
    if (user.role === "ADMIN") return { ok: false, error: "Cannot suspend administrator account." };
    const action = user.isActive ? "suspend" : "reactivate";
    const res = await API.put(`/api/admin/users/${userId}/${action}`);
    if (!res.ok) return { ok: false, error: errText(res) };
    cacheUser(res.data.user);
    notifyListeners();
    return { ok: true, user: res.data.user };
  }

  async function adminToggleUserVerified(userId) {
    const res = await API.put(`/api/admin/users/${userId}/verify`);
    if (!res.ok) return { ok: false, error: errText(res) };
    cacheUser(res.data.user);
    notifyListeners();
    return { ok: true, user: res.data.user };
  }

  async function adminSaveCategory(catPayload, editId) {
    const name = (catPayload.name || "").trim();
    if (!name) return { ok: false, error: "Category name is required." };
    if (detectProhibitedMedicine(name)) {
      return { ok: false, error: "Medicines and consumables categories are disallowed under platform scope." };
    }
    const body = { name, description: (catPayload.description || "").trim() };
    if (catPayload.icon) body.icon = catPayload.icon;
    const res = editId
      ? await API.put(`/api/admin/categories/${editId}`, body)
      : await API.post("/api/admin/categories", body);
    if (!res.ok) return { ok: false, error: errText(res) };
    const category = res.data.category;
    const idx = state.categories.findIndex((c) => c.id === category.id);
    if (idx >= 0) state.categories[idx] = category;
    else state.categories.push(category);
    notifyListeners();
    return { ok: true, category };
  }

  async function adminDeleteCategory(catId) {
    const res = await API.del(`/api/admin/categories/${catId}`);
    if (!res.ok) return { ok: false, error: errText(res) };
    state.categories = state.categories.filter((c) => c.id !== catId);
    notifyListeners();
    return { ok: true };
  }

  async function adminBulkListings(ids, action, reason) {
    const res = await API.post("/api/admin/listings/bulk", {
      ids: ids || [],
      action: action || "",
      reason: (reason || "").trim()
    });
    if (!res.ok) return { ok: false, error: errText(res) };
    (res.data.items || []).forEach((l) => upsertListing(l));
    const analyticsRes = await API.get("/api/admin/analytics");
    if (analyticsRes.ok) state.analytics = analyticsRes.data;
    notifyListeners();
    return { ok: true, updated: res.data.updated || 0, skipped: res.data.skipped || 0 };
  }

  async function refreshAdminAnalytics() {
    const res = await API.get("/api/admin/analytics");
    if (res.ok) {
      state.analytics = res.data;
      notifyListeners();
    }
    return res.ok;
  }

  async function refreshAdminVerifications() {
    const res = await API.get("/api/admin/verifications");
    if (res.ok) {
      state.adminVerifications = res.data.items || [];
      notifyListeners();
    }
    return res.ok;
  }

  function replaceVerification(verification) {
    const idx = state.adminVerifications.findIndex((v) => v.id === verification.id);
    if (idx >= 0) state.adminVerifications[idx] = verification;
    else state.adminVerifications.unshift(verification);
  }

  async function adminApproveVerification(verificationId) {
    const res = await API.put(`/api/admin/verifications/${verificationId}/approve`);
    if (!res.ok) return { ok: false, error: errText(res) };
    replaceVerification(res.data.verification);
    if (res.data.user) cacheUser(Object.assign({}, res.data.user, { name: res.data.user.name || res.data.user.fullName }));
    notifyListeners();
    return { ok: true, verification: res.data.verification, user: res.data.user };
  }

  async function adminRejectVerification(verificationId, reason) {
    if (!(reason || "").trim()) return { ok: false, error: "Please give a reason so the user can fix the document." };
    const res = await API.put(`/api/admin/verifications/${verificationId}/reject`, { reason: reason.trim() });
    if (!res.ok) return { ok: false, error: errText(res) };
    replaceVerification(res.data.verification);
    notifyListeners();
    return { ok: true, verification: res.data.verification };
  }

  async function adminResolveReport(reportId, actionTaken, alsoRejectListing) {
    if (!(actionTaken || "").trim()) return { ok: false, error: "Please log the action taken." };
    const res = await API.put(`/api/admin/reports/${reportId}/resolve`, {
      actionTaken: actionTaken.trim(),
      alsoRejectListing: Boolean(alsoRejectListing)
    });
    if (!res.ok) return { ok: false, error: errText(res) };
    const report = res.data.report;
    const idx = state.reports.findIndex((r) => r.id === report.id);
    if (idx >= 0) state.reports[idx] = report;
    if (alsoRejectListing) {
      const listingsRes = await API.get("/api/admin/listings");
      if (listingsRes.ok) state.listings = listingsRes.data.items.map(absolutizeListing);
    }
    notifyListeners();
    return { ok: true, report };
  }

  // ---- Session ----
  function setPersona(roleKey, userId) {
    state.activePersonas[roleKey] = userId;
    notifyListeners();
  }

  async function loginUser(identifier, password, mode) {
    const idClean = (identifier || "").trim();
    if (!idClean || !password) {
      return { ok: false, error: "Please enter your email (or userId) and password." };
    }
    const res = await API.post("/api/auth/login", {
      identifier: idClean,
      password,
      mode: mode || "people"
    });
    if (!res.ok) return { ok: false, error: errText(res) };
    await init();
    return { ok: true, user: getLoggedInUser() || res.data.user };
  }

  async function registerUser(payload) {
    const res = await API.post("/api/auth/register", payload);
    if (!res.ok) return { ok: false, error: errText(res) };
    await init();
    return { ok: true, user: getLoggedInUser() || res.data.user };
  }

  async function resetPasswordDemo(identifier, newPassword) {
    const res = await API.post("/api/auth/forgot-password", {
      identifier: (identifier || "").trim(),
      newPassword: newPassword || ""
    });
    if (!res.ok) return { ok: false, error: errText(res) };
    return { ok: true, user: res.data.user };
  }

  async function updateProfile(payload) {
    const res = await API.put("/api/auth/profile", payload || {});
    if (!res.ok) return { ok: false, error: errText(res) };
    cacheUser(res.data.user);
    notifyListeners();
    return { ok: true, user: res.data.user };
  }

  async function uploadAvatar(file) {
    if (!file) return { ok: false, error: "Choose a photo first." };
    const form = new FormData();
    form.append("avatar", file, file.name || "avatar.jpg");
    const res = await API.postForm("/api/auth/profile/avatar", form);
    if (!res.ok) return { ok: false, error: errText(res) };
    cacheUser(res.data.user);
    notifyListeners();
    return { ok: true, user: res.data.user, avatarUrl: res.data.avatarUrl };
  }

  async function changePassword(currentPassword, newPassword) {
    const res = await API.put("/api/auth/profile/password", {
      currentPassword: currentPassword || "",
      newPassword: newPassword || ""
    });
    if (!res.ok) return { ok: false, error: errText(res) };
    return { ok: true };
  }

  async function logoutUser() {
    await API.post("/api/auth/logout");
    await init();
  }

  async function getGoogleAuthStatus() {
    const res = await API.get("/api/auth/google/status");
    return res.ok ? res.data : { oauthConfigured: false, smtpConfigured: false, ready: false };
  }

  async function verifyGoogleOtp(challengeId, otp) {
    const res = await API.post("/api/auth/google/verify-otp", {
      challengeId: (challengeId || "").trim(),
      otp: (otp || "").trim()
    });
    if (!res.ok) return { ok: false, error: errText(res) };
    await init();
    return {
      ok: true,
      isNew: Boolean(res.data && res.data.newAccount) || res.status === 201,
      user: getLoggedInUser() || res.data.user,
    };
  }

  async function completeSignup(username, password) {
    const res = await API.post("/api/auth/complete-signup", {
      username: (username || "").trim(),
      password: password || "",
    });
    if (!res.ok) return { ok: false, error: errText(res) };
    await init();
    return { ok: true, user: getLoggedInUser() || res.data.user };
  }

  async function resendGoogleOtp(challengeId) {
    const res = await API.post("/api/auth/google/resend-otp", {
      challengeId: (challengeId || "").trim()
    });
    if (!res.ok) return { ok: false, error: errText(res) };
    return { ok: true, maskedEmail: res.data && res.data.maskedEmail };
  }

  async function cancelGoogleOtp() {
    await API.post("/api/auth/google/cancel-otp", {});
  }

  function resetDemoData() {
    return init();
  }

  window.ArogyaStore = {
    init,
    getState: () => state,
    subscribe,
    resetDemoData,
    findUser,
    findCategory,
    findListing,
    detectProhibitedMedicine,
    markNotificationRead,
    markAllNotificationsRead,
    incrementListingView,
    toggleWishlist,
    submitRequest,
    transitionRequest,
    ensureConversation,
    sendMessage,
    markConversationRead,
    submitReport,
    startHandover,
    confirmHandover,
    cancelHandover,
    submitReview,
    submitVerification,
    updateProfile,
    uploadAvatar,
    changePassword,
    saveSearch,
    deleteSavedSearch,
    adminBulkListings,
    refreshAdminAnalytics,
    refreshAdminVerifications,
    adminApproveVerification,
    adminRejectVerification,
    saveListing,
    sellerUpdateListingStatus,
    adminModerateListing,
    adminToggleUserActive,
    adminToggleUserVerified,
    adminSaveCategory,
    adminDeleteCategory,
    adminResolveReport,
    setPersona,
    getLoggedInUser,
    loginUser,
    registerUser,
    resetPasswordDemo,
    logoutUser,
    getGoogleAuthStatus,
    verifyGoogleOtp,
    completeSignup,
    resendGoogleOtp,
    cancelGoogleOtp
  };
})();
