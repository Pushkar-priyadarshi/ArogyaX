// ArogyaX Frontend UI Controller for Recipient, Seller/Donor, and Administrator Portals

(function () {
  const Store = window.ArogyaStore;
  const I18n = window.ArogyaI18n;
  const t = (key, vars) => I18n.t(key, vars);

  const CONDITION_LABELS = {
    NEW: "New",
    LIKE_NEW: "Like New",
    GOOD: "Good",
    FAIR: "Fair"
  };

  const HANDOVER_LABELS = {
    PICKUP: "Pickup Only",
    DELIVERY: "Local Delivery",
    PICKUP_OR_DELIVERY: "Pickup or Delivery"
  };

  const STATUS_BADGE = {
    ACTIVE: "badge-green",
    PENDING: "badge-amber",
    REJECTED: "badge-red",
    COMPLETED: "badge-blue",
    UNAVAILABLE: "badge-slate",
    ACCEPTED: "badge-green",
    CANCELLED: "badge-slate",
    OPEN: "badge-red",
    RESOLVED: "badge-green"
  };

  const ui = {
    role: window.AROGYAX_DEFAULT_ROLE || detectInitialRole(),
    recTab: "browse",
    selTab: "listings",
    admTab: "overview",
    notifOpen: false,
    a11yOpen: false,
    admSelected: [],
    filtersOpen: false,
    activeChatId: null,
    modal: null, // { type: 'detail' | 'report' | 'reject' | 'resolve', id, imgIndex }

    // Recipient browse filters & pagination
    filters: {
      q: "",
      categoryId: "",
      state: "",
      city: "",
      minPrice: "",
      maxPrice: "",
      pricing: "all", // all | free | paid
      condition: "",
      verifiedOnly: false,
      distanceKm: "",
      sort: "newest",
      page: 1,
      pageSize: 12
    },

    // Seller listing status filter & 4-step wizard state
    selStatusFilter: "ALL",
    wizard: createEmptyWizard(),

    // Admin filters
    admListingFilter: "PENDING",
    admUserQ: "",
    admUserType: "",
    admReportFilter: "OPEN",
    catEditId: null
  };

  function detectInitialRole() {
    const hash = (window.location.hash || "").replace("#", "");
    if (["recipient", "seller", "admin"].includes(hash)) return hash;
    return "recipient";
  }

  function createEmptyWizard(existing) {
    if (existing) {
      return {
        step: 1,
        editId: existing.id,
        isMedicineBlocked: false,
        categoryId: existing.categoryId,
        title: existing.title,
        brand: existing.brand,
        condition: existing.condition,
        quantity: existing.quantity,
        description: existing.description,
        isFree: existing.isFree,
        price: existing.price,
        city: existing.city,
        state: existing.state,
        pickupOrDelivery: existing.pickupOrDelivery,
        images: JSON.parse(JSON.stringify(existing.images || [])),
        safetyConfirmed: true
      };
    }
    return {
      step: 1,
      editId: null,
      isMedicineBlocked: false,
      categoryId: "cat-1",
      title: "",
      brand: "",
      condition: "GOOD",
      quantity: 1,
      description: "",
      isFree: true,
      price: 0,
      city: "Bhopal",
      state: "Madhya Pradesh",
      pickupOrDelivery: "PICKUP_OR_DELIVERY",
      images: [],
      safetyConfirmed: false
    };
  }

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtDate(iso) {
    try {
      return new Date(iso).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
    } catch {
      return iso;
    }
  }

  function toast(msg, kind) {
    let stack = document.getElementById("toast-stack");
    if (!stack) {
      stack = document.createElement("div");
      stack.id = "toast-stack";
      stack.className = "toast-stack";
      document.body.appendChild(stack);
    }
    const el = document.createElement("div");
    el.className = `toast ${kind || ""}`;
    el.textContent = msg;
    stack.appendChild(el);
    setTimeout(() => el.remove(), 3800);
  }

  function currentUser() {
    return Store.getLoggedInUser();
  }

  function renderAuthGate(title, message, portalParam) {
    return `
      <div class="card card-pad" style="max-width:560px;margin:28px auto;text-align:center">
        <span class="badge badge-teal">${esc(t("auth_req"))}</span>
        <h2 style="margin:10px 0 6px">${esc(title)}</h2>
        <p class="muted" style="margin:0 0 18px">${esc(message)}</p>
        <div class="row" style="justify-content:center">
          <a class="btn btn-primary" href="${esc(I18n.withLangParam("login.html?portal=" + encodeURIComponent(portalParam)))}">${esc(t("go_login"))}</a>
          <a class="btn btn-secondary" href="${esc(I18n.withLangParam("recipient.html"))}">${esc(t("browse_public"))}</a>
        </div>
      </div>
    `;
  }

  function coverUrl(listing) {
    if (!listing.images || !listing.images.length) return "";
    const cov = listing.images.find((i) => i.isCover) || listing.images[0];
    return cov.imageUrl;
  }

  function userTypeBadge(user) {
    if (!user) return "";
    const cls = user.userType === "NGO" ? "badge-purple" : user.userType === "ORGANISATION" ? "badge-blue" : "badge-slate";
    return `<span class="badge ${cls}">${esc(I18n.tUserType(user.userType))}</span>`;
  }

  function statusBadge(status) {
    const cls = STATUS_BADGE[status] || "badge-slate";
    return `<span class="badge ${cls}">${esc(I18n.tStatus(status))}</span>`;
  }

  function ratingBadge(user) {
    if (!user || !user.ratingCount) return "";
    return `<span class="badge badge-amber" title="${esc(t("rating_lbl"))}">&#9733; ${esc(Number(user.ratingAverage || 0).toFixed(1))} (${user.ratingCount})</span>`;
  }

  function handoverControls(r, user) {
    if (!user || r.status !== "ACCEPTED") return "";
    const h = r.handover;
    if (!h) {
      return `<button class="btn btn-sm btn-primary" data-start-handover="${esc(r.id)}">${esc(t("start_handover"))}</button>`;
    }
    const isRecipient = user.id === r.requesterId;
    const confirmed = isRecipient ? h.recipientConfirmed : h.sellerConfirmed;
    return `<div class="handover-box">
      <div class="between" style="gap:8px">
        <span class="muted" style="font-size:0.75rem">${esc(t("handover_code"))}</span>
        <strong class="code-chip" title="${esc(t("handover_hint"))}">${esc(h.code)}</strong>
      </div>
      <div class="muted" style="font-size:0.74rem">${esc(confirmed ? t("handover_you_confirmed") : t("handover_waiting"))}</div>
      <div class="row" style="gap:6px">
        ${
          confirmed
            ? `<span class="badge badge-green">&#10003; ${esc(t("handover_you_confirmed"))}</span>`
            : `<button class="btn btn-sm btn-success" data-confirm-handover="${esc(h.id)}" data-handover-code="${esc(h.code)}">${esc(t("confirm_handover"))}</button>`
        }
        <button class="btn btn-sm btn-danger-outline" data-cancel-handover="${esc(h.id)}">${esc(t("cancel_handover"))}</button>
      </div>
    </div>`;
  }

  function reviewControl(r, user) {
    if (!user || r.status !== "COMPLETED") return "";
    const reviewed = Store.getState().myReviews.some((rv) => rv.requestId === r.id);
    if (reviewed) return `<span class="badge badge-green">&#10003; ${esc(t("review_done"))}</span>`;
    const isRecipient = user.id === r.requesterId;
    const other = isRecipient ? Store.findUser(r.sellerId) : Store.findUser(r.requesterId);
    return `<button class="btn btn-sm btn-secondary" data-review-request="${esc(r.id)}" data-review-name="${esc(other ? other.name : "")}">&#9733; ${esc(t("rate_exchange"))}</button>`;
  }

  function cityCoords(city) {
    const map = window.INDIA_CITY_COORDS || {};
    if (!city) return null;
    const key = Object.keys(map).find((k) => k.toLowerCase() === String(city).trim().toLowerCase());
    return key ? map[key] : null;
  }

  function distanceKm(a, b) {
    if (!a || !b) return null;
    const R = 6371;
    const dLat = ((b[0] - a[0]) * Math.PI) / 180;
    const dLng = ((b[1] - a[1]) * Math.PI) / 180;
    const lat1 = (a[0] * Math.PI) / 180;
    const lat2 = (b[1] * Math.PI) / 180;
    const h = Math.sin(dLat / 2) ** 2 + Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLng / 2) ** 2;
    return Math.round(2 * R * Math.asin(Math.sqrt(h)));
  }

  let listingDistances = {};
  let nearCityLabel = "";

  function currentNearCity() {
    const u = currentUser();
    return ui.filters.city || (u && u.city) || "";
  }

  function readA11y() {
    try {
      return JSON.parse(localStorage.getItem("arogyax_a11y_v1") || "{}");
    } catch {
      return {};
    }
  }

  function applyA11y() {
    const a = readA11y();
    const scale = Math.min(1.25, Math.max(0.9, Number(a.scale) || 1));
    document.documentElement.style.fontSize = Math.round(16 * scale) + "px";
    if (a.contrast) document.documentElement.setAttribute("data-contrast", "high");
    else document.documentElement.removeAttribute("data-contrast");
  }

  function saveA11y(patch) {
    const next = Object.assign(readA11y(), patch);
    try {
      localStorage.setItem("arogyax_a11y_v1", JSON.stringify(next));
    } catch {}
    applyA11y();
  }

  function unreadNotifCount(userId) {
    return Store.getState().notifications.filter((n) => n.userId === userId && !n.isRead).length;
  }

  function unreadMessageCount(userId) {
    const s = Store.getState();
    const myConvIds = new Set(
      s.conversations.filter((c) => c.participantA === userId || c.participantB === userId).map((c) => c.id)
    );
    return s.messages.filter((m) => myConvIds.has(m.conversationId) && m.senderId !== userId && !m.isRead).length;
  }

  // ---- Top Navigation Shell ----
  function renderTopbar() {
    const s = Store.getState();
    const user = currentUser();
    const notifs = user ? s.notifications.filter((n) => n.userId === user.id) : [];
    const unreadNotifs = user ? unreadNotifCount(user.id) : 0;
    const lang = I18n.getLang();
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";

    return `
      <header class="topbar">
        <div class="topbar-inner">
          <div class="brand">
            <div class="brand-mark"><img src="logo.svg" alt="ArogyaX logo" /></div>
            <div>
              <span class="brand-hi">आरोग्य</span>
              <div class="brand-title">Arogya<span class="brand-x">X</span></div>
              <span class="brand-sub">${esc(t("brand_sub"))}</span>
            </div>
          </div>

          <div class="topbar-actions">
            <div class="lang-toggle" role="group" aria-label="Language switcher">
              <button type="button" class="lang-btn ${lang === "en" ? "active" : ""}" data-set-lang="en">English</button>
              <button type="button" class="lang-btn ${lang === "hi" ? "active" : ""}" data-set-lang="hi">हिंदी</button>
            </div>
            <button class="icon-btn icon-only" id="theme-toggle" type="button" aria-label="${esc(t("theme_toggle"))}" title="${esc(t("theme_toggle"))}">
              ${isDark ? "&#9728;" : "&#9790;"}
            </button>
            <button class="icon-btn" id="a11y-toggle" type="button" aria-label="${esc(t("a11y"))}" title="${esc(t("a11y"))}" aria-expanded="${ui.a11yOpen}">Aa</button>
            ${user && user.role !== "ADMIN" ? `<button class="icon-btn icon-only" id="settings-open" type="button" aria-label="${esc(t("tab_settings"))}" title="${esc(t("tab_settings"))}">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.85 1 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>
            </button>` : ""}
            ${
              user
                ? `<span class="user-pill" title="${esc(user.userId)}">
                    <span class="avatar-dot ${user.role === "ADMIN" ? "admin" : ""}">${user.avatarUrl
                      ? `<img src="${esc(user.avatarUrl)}" alt="" />`
                      : esc(
                          user.name
                            .split(/\s+/)
                            .slice(0, 2)
                            .map((w) => w[0])
                            .join("")
                            .toUpperCase()
                        )}</span>
                    <span>${esc(user.name)}</span>
                    <span class="badge ${user.role === "ADMIN" ? "badge-purple" : "badge-teal"}">${user.role === "ADMIN" ? "ADMIN" : esc(I18n.tUserType(user.userType))}</span>
                  </span>
                  <button class="icon-btn" id="notif-toggle" type="button" aria-label="Notifications">
                    ${esc(t("alerts"))}
                    ${unreadNotifs > 0 ? `<span class="badge-count">${unreadNotifs}</span>` : ""}
                  </button>
                  <button class="icon-btn" id="logout-btn" type="button">${esc(t("logout"))}</button>`
                : `<a class="btn btn-primary btn-sm" href="${esc(I18n.withLangParam("login.html?portal=" + encodeURIComponent(ui.role)))}">${esc(t("login_register"))}</a>`
            }

            ${
              user && ui.notifOpen
                ? `<div class="notif-popover">
                    <div class="between" style="padding:10px 14px;border-bottom:1px solid var(--border);background:var(--surface-alt);">
                      <strong>${esc(t("notifications"))} (${unreadNotifs} ${esc(t("unread"))})</strong>
                      <button class="btn btn-sm btn-secondary" id="mark-all-notifs">${esc(t("mark_all_read"))}</button>
                    </div>
                    ${
                      notifs.length
                        ? notifs
                            .slice(0, 10)
                            .map(
                              (n) => `
                          <div class="notif-item ${n.isRead ? "" : "unread"}" data-notif-id="${esc(n.id)}">
                            <div class="between">
                              <strong>${esc(n.title)}</strong>
                              <span class="muted" style="font-size:0.72rem">${fmtDate(n.createdAt)}</span>
                            </div>
                            <div class="muted" style="margin-top:2px">${esc(n.message)}</div>
                          </div>`
                            )
                            .join("")
                        : `<div class="notif-item muted">${esc(t("no_notifs"))}</div>`
                    }
                  </div>`
                : ""
            }
            ${ui.a11yOpen ? renderA11yPopover() : ""}
          </div>
        </div>
      </header>
    `;
  }

  function renderA11yPopover() {
    const a = readA11y();
    const scalePct = Math.round((Number(a.scale) || 1) * 100);
    return `<div class="notif-popover a11y-popover">
      <div class="between" style="padding:10px 14px;border-bottom:1px solid var(--border);background:var(--surface-alt);">
        <strong>${esc(t("a11y"))}</strong>
        <span class="muted" style="font-size:0.75rem">${esc(t("a11y_scale", { n: scalePct }))}</span>
      </div>
      <div class="a11y-row">
        <span>${esc(t("a11y_text_size"))}</span>
        <div class="row" style="gap:6px">
          <button class="btn btn-sm btn-secondary" type="button" data-text-scale="down" aria-label="Smaller text">A&minus;</button>
          <button class="btn btn-sm btn-secondary" type="button" data-text-scale="reset">A</button>
          <button class="btn btn-sm btn-secondary" type="button" data-text-scale="up" aria-label="Larger text">A+</button>
        </div>
      </div>
      <label class="checkbox-row" style="margin:4px 8px">
        <input id="contrast-toggle" type="checkbox" ${a.contrast ? "checked" : ""} />
        <span>${esc(t("a11y_contrast"))}</span>
      </label>
    </div>`;
  }

  // ---- RECIPIENT PORTAL ----
  function getFilteredListings() {
    const s = Store.getState();
    const f = ui.filters;
    let items = s.listings.filter((l) => l.status === "ACTIVE");

    if (f.q.trim()) {
      const q = f.q.trim().toLowerCase();
      items = items.filter(
        (l) =>
          l.title.toLowerCase().includes(q) ||
          l.description.toLowerCase().includes(q) ||
          l.brand.toLowerCase().includes(q)
      );
    }
    if (f.categoryId) items = items.filter((l) => l.categoryId === f.categoryId);
    if (f.state) items = items.filter((l) => l.state === f.state);
    if (f.city) items = items.filter((l) => l.city === f.city);
    if (f.pricing === "free") items = items.filter((l) => l.isFree);
    if (f.pricing === "paid") items = items.filter((l) => !l.isFree);
    if (f.minPrice !== "") items = items.filter((l) => l.price >= Number(f.minPrice));
    if (f.maxPrice !== "") items = items.filter((l) => l.price <= Number(f.maxPrice));
    if (f.condition) items = items.filter((l) => l.condition === f.condition);
    if (f.verifiedOnly) {
      items = items.filter((l) => {
        const u = Store.findUser(l.sellerId);
        return u && u.isVerified;
      });
    }

    listingDistances = {};
    nearCityLabel = currentNearCity();
    const nearCoords = cityCoords(nearCityLabel);
    if (nearCoords) {
      items.forEach((l) => {
        const c = cityCoords(l.city);
        if (c) listingDistances[l.id] = distanceKm(nearCoords, c);
      });
    }
    if (f.distanceKm !== "" && nearCoords) {
      const maxKm = Number(f.distanceKm);
      items = items.filter((l) => listingDistances[l.id] !== undefined && listingDistances[l.id] <= maxKm);
    }

    if (f.sort === "nearest" && nearCoords) {
      items.sort((a, b) => (listingDistances[a.id] ?? 1e9) - (listingDistances[b.id] ?? 1e9));
    } else if (f.sort === "price_asc") items.sort((a, b) => a.price - b.price);
    else if (f.sort === "price_desc") items.sort((a, b) => b.price - a.price);
    else if (f.sort === "most_viewed") items.sort((a, b) => b.views - a.views);
    else items.sort((a, b) => new Date(b.createdAt) - new Date(a.createdAt));

    return items;
  }

  function renderListingCard(l, opts) {
    const s = Store.getState();
    const user = currentUser();
    const seller = Store.findUser(l.sellerId);
    const cat = Store.findCategory(l.categoryId);
    const isSaved = user ? s.wishlist.some((w) => w.userId === user.id && w.listingId === l.id) : false;
    const imgUrl = coverUrl(l);

    return `
      <article class="listing-card">
        <div class="listing-thumb${imgUrl ? "" : " no-img"}">
          <div class="thumb-placeholder" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="34" height="34" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="3"/><circle cx="8.5" cy="9.5" r="1.5"/><path d="M21 15l-4.5-4.5L7 20"/></svg>
            <span>${esc(t("no_photo_yet"))}</span>
          </div>
          ${imgUrl ? `<img src="${esc(imgUrl)}" alt="${esc(I18n.tListingTitle(l))}" loading="lazy" onerror="this.parentNode.classList.add('no-img');this.remove()" />` : ""}
          <div class="thumb-top-left">
            <span class="badge ${l.isFree ? "badge-green" : "badge-blue"}">${esc(l.isFree ? t("free_badge") : t("low_cost_badge"))}</span>
            <span class="badge badge-slate">${esc(I18n.tCond(l.condition))}</span>
            ${
              l.equipment
                ? `<span class="badge ${l.equipment.safetyStatus === "VERIFIED" ? "badge-green" : l.equipment.safetyStatus === "QUARANTINED" ? "badge-red" : "badge-amber"}">${esc(l.equipment.safetyStatus === "VERIFIED" && l.equipment.reliabilityScore != null ? "Verified · " + l.equipment.reliabilityScore + "/100" : l.equipment.safetyStatus.replace(/_/g, " "))}</span>`
                : ""
            }
          </div>
          ${
            opts && opts.hideWishlist
              ? ""
              : `<div class="thumb-top-right">
                  <button class="wishlist-btn ${isSaved ? "saved" : ""}" data-wishlist="${esc(l.id)}" aria-label="${esc(isSaved ? t("wishlist_saved_lbl") : t("wishlist_save_lbl"))}">
                    ${isSaved ? "&#9829;" : "&#9825;"}
                  </button>
                </div>`
          }
        </div>
        <div class="listing-body">
          <div class="between listing-top">
            <span class="badge badge-teal">${esc(cat ? I18n.tCat(cat) : "")}</span>
            <span class="listing-views">${l.views} ${esc(t("views_lbl"))}</span>
          </div>
          <h3 class="listing-title">${esc(I18n.tListingTitle(l))}</h3>
          <div class="listing-meta">
            <span class="meta-item"><svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 21s7-6.1 7-11a7 7 0 1 0-14 0c0 4.9 7 11 7 11z"/><circle cx="12" cy="10" r="2.4"/></svg>${esc(l.city)}, ${esc(l.state)}</span>
            <span class="meta-item">${esc(t("qty_lbl"))}: ${l.quantity}</span>
            ${listingDistances[l.id] !== undefined ? `<span class="badge badge-blue">${esc(t("km_away", { km: listingDistances[l.id] }))}</span>` : ""}
          </div>
          <div class="row listing-trust" style="gap:6px">
            ${userTypeBadge(seller)}
            ${seller && seller.isVerified ? `<span class="badge badge-green">${esc(t("verified_donor"))}</span>` : `<span class="badge badge-slate">${esc(t("unverified"))}</span>`}
            ${ratingBadge(seller)}
          </div>
          <div class="listing-footer">
            <div class="listing-price">
              <span class="price-tag ${l.isFree ? "price-free" : ""}">${l.isFree ? esc(t("free_donation")) : "₹" + Number(l.price).toLocaleString("en-IN")}</span>
              <span class="listing-price-note">${esc(l.isFree ? t("free_price_note") : t("paid_price_note"))}</span>
            </div>
            <button class="btn btn-primary btn-sm" data-open-listing="${esc(l.id)}">${esc(t("view_details"))}</button>
          </div>
        </div>
      </article>
    `;
  }

  function renderRecipientPortal() {
    const s = Store.getState();
    const user = currentUser();
    const myRequests = user ? s.requests.filter((r) => r.requesterId === user.id) : [];
    const myWishlistIds = user ? new Set(s.wishlist.filter((w) => w.userId === user.id).map((w) => w.listingId)) : new Set();
    const mySavedListings = s.listings.filter((l) => myWishlistIds.has(l.id) && l.status === "ACTIVE");
    const msgUnread = user ? unreadMessageCount(user.id) : 0;

    const activeListings = s.listings.filter((l) => l.status === "ACTIVE");
    const indiaMap = window.INDIA_LOCATIONS || {};
    const states = [...new Set([...Object.keys(indiaMap), ...activeListings.map((l) => l.state)])].sort();
    const stateCities = ui.filters.state
      ? (indiaMap[ui.filters.state] || [])
      : Object.values(indiaMap).flat();
    const listingCities = activeListings
      .filter((l) => !ui.filters.state || l.state === ui.filters.state)
      .map((l) => l.city);
    const cities = [...new Set([...stateCities, ...listingCities])].sort();
    const nearLabel = currentNearCity();
    const nearCoords = cityCoords(nearLabel);

    let bodyHtml = "";

    if (ui.recTab === "browse") {
      const filtered = getFilteredListings();
      const total = filtered.length;
      const activeFilterCount = [
        ui.filters.q.trim(),
        ui.filters.categoryId,
        ui.filters.state,
        ui.filters.city,
        ui.filters.minPrice === "" ? "" : "min",
        ui.filters.maxPrice === "" ? "" : "max",
        ui.filters.pricing === "all" ? "" : ui.filters.pricing,
        ui.filters.condition,
        ui.filters.verifiedOnly ? "verified" : "",
        ui.filters.distanceKm === "" ? "" : "dist"
      ].filter(Boolean).length;
      const totalPages = Math.max(1, Math.ceil(total / ui.filters.pageSize));
      if (ui.filters.page > totalPages) ui.filters.page = 1;
      const start = (ui.filters.page - 1) * ui.filters.pageSize;
      const pageItems = filtered.slice(start, start + ui.filters.pageSize);

      bodyHtml = `
        <div class="banner banner-info">
          <div>${esc(t("safety_advisory"))}</div>
        </div>

        <div class="browse-layout">
          <aside class="filter-panel ${ui.filtersOpen ? "open" : ""}" id="filter-panel" aria-label="Equipment Filters">
            <div class="between" style="margin-bottom:12px">
              <strong>${esc(t("filter_title"))}</strong>
              <button class="btn btn-sm btn-secondary" id="clear-filters">${esc(t("reset_btn"))}</button>
            </div>

            <div class="filter-group">
              <label for="f-q">${esc(t("f_kw"))}</label>
              <input id="f-q" class="input" type="search" placeholder="${esc(t("f_kw_ph"))}" value="${esc(ui.filters.q)}" />
            </div>

            <div class="filter-group">
              <label for="f-cat">${esc(t("f_cat"))}</label>
              <select id="f-cat" class="select">
                <option value="">${esc(t("all_8_cats"))}</option>
                ${s.categories.map((c) => `<option value="${esc(c.id)}" ${ui.filters.categoryId === c.id ? "selected" : ""}>${esc(I18n.tCat(c))}</option>`).join("")}
              </select>
            </div>

            <div class="filter-group row-2">
              <div>
                <label for="f-state">${esc(t("f_state"))}</label>
                <select id="f-state" class="select">
                  <option value="">${esc(t("all_36_states"))}</option>
                  ${states.map((st) => `<option value="${esc(st)}" ${ui.filters.state === st ? "selected" : ""}>${esc(st)}</option>`).join("")}
                </select>
              </div>
              <div>
                <label for="f-city">${esc(t("f_city"))}</label>
                <select id="f-city" class="select">
                  <option value="">${esc(t("all_cities"))}</option>
                  ${cities.map((ct) => `<option value="${esc(ct)}" ${ui.filters.city === ct ? "selected" : ""}>${esc(ct)}</option>`).join("")}
                </select>
              </div>
            </div>

            <div class="filter-group">
              <label for="f-pricing">${esc(t("f_pricing"))}</label>
              <select id="f-pricing" class="select">
                <option value="all" ${ui.filters.pricing === "all" ? "selected" : ""}>${esc(t("all_listings"))}</option>
                <option value="free" ${ui.filters.pricing === "free" ? "selected" : ""}>${esc(t("free_only"))}</option>
                <option value="paid" ${ui.filters.pricing === "paid" ? "selected" : ""}>${esc(t("paid_only"))}</option>
              </select>
            </div>

            <div class="filter-group row-2">
              <div>
                <label for="f-min">${esc(t("f_min"))}</label>
                <input id="f-min" class="input" type="number" min="0" placeholder="0" value="${esc(ui.filters.minPrice)}" />
              </div>
              <div>
                <label for="f-max">${esc(t("f_max"))}</label>
                <input id="f-max" class="input" type="number" min="0" placeholder="10000" value="${esc(ui.filters.maxPrice)}" />
              </div>
            </div>

            <div class="filter-group">
              <label for="f-cond">${esc(t("f_cond"))}</label>
              <select id="f-cond" class="select">
                <option value="">${esc(t("any_cond"))}</option>
                ${Object.keys(CONDITION_LABELS)
                  .map((k) => `<option value="${k}" ${ui.filters.condition === k ? "selected" : ""}>${esc(I18n.tCond(k))}</option>`)
                  .join("")}
              </select>
            </div>

            <div class="filter-group" style="margin-bottom:12px">
              <label class="checkbox-row" style="text-transform:none;font-size:0.86rem">
                <input id="f-verified" type="checkbox" ${ui.filters.verifiedOnly ? "checked" : ""} />
                <span>${esc(t("f_verified"))}</span>
              </label>
            </div>

            <div class="filter-group">
              <label for="f-dist">${esc(t("f_distance"))}</label>
              <select id="f-dist" class="select">
                <option value="" ${ui.filters.distanceKm === "" ? "selected" : ""}>${esc(t("dist_any"))}</option>
                ${[25, 50, 100, 250, 500]
                  .map((km) => `<option value="${km}" ${String(ui.filters.distanceKm) === String(km) ? "selected" : ""}>${esc(t("dist_km_opt", { km }))}</option>`)
                  .join("")}
              </select>
              <div class="muted" style="font-size:0.72rem;margin-top:5px">
                ${esc(nearCoords ? t("f_distance_hint", { city: nearLabel }) : t("f_distance_no_city"))}
              </div>
            </div>

            <button class="btn btn-secondary btn-sm" id="save-search-btn" type="button" style="width:100%">
              ${esc(t("save_search_btn"))}
            </button>
          </aside>

          <section>
            <div class="results-toolbar">
              <div class="row">
                <button class="btn btn-secondary btn-sm filters-toggle" id="filters-toggle" type="button" aria-expanded="${ui.filtersOpen}" aria-controls="filter-panel">
                  ${esc(t("show_filters"))}${activeFilterCount ? ` <span class="pill-num">${activeFilterCount}</span>` : ""}
                </button>
                <div class="muted">${esc(t("showing_of", { shown: pageItems.length, total }))}</div>
              </div>
              <div class="row">
                <label class="muted" for="f-sort">${esc(t("sort_lbl"))}</label>
                <select id="f-sort" class="select" style="width:auto">
                  <option value="newest" ${ui.filters.sort === "newest" ? "selected" : ""}>${esc(t("sort_newest"))}</option>
                  <option value="nearest" ${ui.filters.sort === "nearest" ? "selected" : ""}>${esc(t("sort_nearest"))}</option>
                  <option value="price_asc" ${ui.filters.sort === "price_asc" ? "selected" : ""}>${esc(t("sort_p_asc"))}</option>
                  <option value="price_desc" ${ui.filters.sort === "price_desc" ? "selected" : ""}>${esc(t("sort_p_desc"))}</option>
                  <option value="most_viewed" ${ui.filters.sort === "most_viewed" ? "selected" : ""}>${esc(t("sort_views"))}</option>
                </select>
              </div>
            </div>

            ${
              pageItems.length
                ? `<div class="cards-grid">${pageItems.map((l) => renderListingCard(l)).join("")}</div>`
                : `<div class="empty-state">${esc(t("no_match_filters"))}</div>`
            }

            ${
              totalPages > 1
                ? `<div class="pagination">
                    <button class="btn btn-secondary btn-sm" data-page="${ui.filters.page - 1}" ${ui.filters.page <= 1 ? "disabled" : ""}>${esc(t("prev_btn"))}</button>
                    <span class="muted">${esc(t("page_of", { page: ui.filters.page, total: totalPages }))}</span>
                    <button class="btn btn-secondary btn-sm" data-page="${ui.filters.page + 1}" ${ui.filters.page >= totalPages ? "disabled" : ""}>${esc(t("next_btn"))}</button>
                  </div>`
                : ""
            }
          </section>
        </div>
      `;
    } else if (ui.recTab === "requests") {
      if (!user) {
        bodyHtml = renderAuthGate(t("gate_rec_req_t"), t("gate_rec_req_d"), "recipient");
      } else {
        bodyHtml = `
        <div class="card card-pad">
          <div class="between" style="margin-bottom:14px">
            <div>
              <h2 style="margin:0;font-size:1.15rem">${esc(t("my_req_title"))}</h2>
              <p class="muted" style="margin:2px 0 0">${esc(t("my_req_sub"))}</p>
            </div>
          </div>
          ${
            myRequests.length
              ? `<div class="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>${esc(t("col_equipment"))}</th>
                        <th>${esc(t("col_donor"))}</th>
                        <th>${esc(t("col_note"))}</th>
                        <th>${esc(t("col_status"))}</th>
                        <th>${esc(t("col_actions"))}</th>
                      </tr>
                    </thead>
                    <tbody>
                      ${myRequests
                        .map((r) => {
                          const lst = Store.findListing(r.listingId);
                          const sel = Store.findUser(r.sellerId);
                          return `
                            <tr>
                              <td>
                                <strong>${esc(lst ? I18n.tListingTitle(lst) : "")}</strong>
                                <div class="muted">${lst ? `${esc(lst.city)} • ${lst.isFree ? esc(t("free_badge")) : "₹" + lst.price}` : ""}</div>
                              </td>
                              <td>
                                ${esc(sel ? sel.name : "")}
                                <div class="row" style="margin-top:3px;gap:4px">${userTypeBadge(sel)}${ratingBadge(sel)}</div>
                              </td>
                              <td style="max-width:260px">${esc(r.message)}</td>
                              <td>${statusBadge(r.status)}<div class="muted" style="font-size:0.75rem;margin-top:3px">${fmtDate(r.createdAt)}</div></td>
                              <td>
                                <div class="row">
                                  ${
                                    r.status === "PENDING"
                                      ? `<button class="btn btn-sm btn-danger-outline" data-req-action="CANCELLED" data-req-id="${esc(r.id)}">${esc(t("cancel_btn"))}</button>`
                                      : ""
                                  }
                                  ${
                                    r.status === "ACCEPTED"
                                      ? `<button class="btn btn-sm btn-success" data-req-action="COMPLETED" data-req-id="${esc(r.id)}">${esc(t("mark_completed"))}</button>
                                         <button class="btn btn-sm btn-secondary" data-open-chat-listing="${esc(r.listingId)}" data-open-chat-other="${esc(r.sellerId)}">${esc(t("msg_donor"))}</button>
                                         ${handoverControls(r, user)}`
                                      : ""
                                  }
                                  ${r.status === "COMPLETED" ? reviewControl(r, user) : ""}
                                </div>
                              </td>
                            </tr>`;
                        })
                        .join("")}
                    </tbody>
                  </table>
                </div>`
              : `<div class="empty-state">${esc(t("empty_requests"))}</div>`
          }
        </div>
      `;
      }
    } else if (ui.recTab === "wishlist") {
      if (!user) {
        bodyHtml = renderAuthGate(t("gate_rec_wish_t"), t("gate_rec_wish_d"), "recipient");
      } else {
        bodyHtml = `
        <div class="card card-pad">
          <h2 style="margin:0 0 14px;font-size:1.15rem">${esc(t("saved_wishlist"))} (${mySavedListings.length})</h2>
          ${
            mySavedListings.length
              ? `<div class="cards-grid">${mySavedListings.map((l) => renderListingCard(l)).join("")}</div>`
              : `<div class="empty-state">${esc(t("empty_wishlist"))}</div>`
          }
        </div>
      `;
      }
    } else if (ui.recTab === "saved") {
      if (!user) {
        bodyHtml = renderAuthGate(t("gate_rec_wish_t"), t("gate_rec_wish_d"), "recipient");
      } else {
        const saved = s.savedSearches;
        bodyHtml = `
        <div class="card card-pad">
          <h2 style="margin:0 0 14px;font-size:1.15rem">${esc(t("tab_saved"))} (${saved.length})</h2>
          ${
            saved.length
              ? `<div class="stack">${saved
                  .map((sr) => {
                    const parts = Object.entries(sr.filters || {})
                      .filter(([, v]) => v !== "" && v != null && v !== false)
                      .map(([k, v]) => `${k === "verifiedOnly" ? t("f_verified") : k === "categoryId" ? (Store.findCategory(v) ? I18n.tCat(Store.findCategory(v)) : v) : k === "pricing" ? (v === "free" ? t("free_only") : t("paid_only")) : k === "condition" ? I18n.tCond(v) : v}`);
                    return `
                      <div class="card card-pad" style="background:var(--surface-alt)">
                        <div class="between" style="gap:12px;flex-wrap:wrap">
                          <div>
                            <strong>${esc(sr.name)}</strong>
                            <div class="muted" style="font-size:0.8rem;margin-top:2px">${esc(parts.join(" • "))}</div>
                            <span class="badge badge-green" style="margin-top:5px">${esc(t("alerts_on"))}</span>
                          </div>
                          <div class="row">
                            <button class="btn btn-sm btn-primary" data-apply-search="${esc(sr.id)}">${esc(t("apply_btn"))}</button>
                            <button class="btn btn-sm btn-danger-outline" data-del-search="${esc(sr.id)}">${esc(t("delete_btn"))}</button>
                          </div>
                        </div>
                      </div>`;
                  })
                  .join("")}</div>`
              : `<div class="empty-state">${esc(t("saved_empty"))}</div>`
          }
        </div>`;
      }
    } else if (ui.recTab === "messages") {
      bodyHtml = user
        ? renderMessagesView(user.id)
        : renderAuthGate(t("gate_rec_msg_t"), t("gate_rec_msg_d"), "recipient");
    } else if (ui.recTab === "settings") {
      bodyHtml = user
        ? renderSettingsView(user)
        : renderAuthGate(t("gate_rec_msg_t"), t("gate_rec_msg_d"), "recipient");
    }

    return `
      <div class="portal-header">
        <div>
          <h1>${esc(t("rec_title"))}</h1>
          <p>${
            user
              ? `${esc(t("signed_in_as"))} <strong>${esc(user.name)}</strong> (${esc(user.userId)} • ${esc(user.city)}, ${esc(user.state)})`
              : esc(t("guest_browse"))
          }</p>
        </div>
        <div class="row">
          ${user ? userTypeBadge(user) : `<span class="badge badge-slate">${esc(t("guest_visitor"))}</span>`}
          ${user && user.isVerified ? `<span class="badge badge-green">${esc(t("verified_account"))}</span>` : ""}
          ${user && user.role !== "ADMIN" ? `<a class="btn btn-secondary btn-sm" href="${esc(I18n.withLangParam("seller.html?uid=" + encodeURIComponent(user.id)))}">${esc(t("donate_post_btn"))}</a>` : ""}
        </div>
      </div>

      <div class="subtabs">
        <button class="subtab ${ui.recTab === "browse" ? "active" : ""}" data-rec-tab="browse">
          ${esc(t("tab_browse"))} <span class="pill-num">${activeListings.length}</span>
        </button>
        <button class="subtab ${ui.recTab === "requests" ? "active" : ""}" data-rec-tab="requests">
          ${esc(t("tab_my_requests"))} <span class="pill-num">${myRequests.length}</span>
        </button>
        <button class="subtab ${ui.recTab === "wishlist" ? "active" : ""}" data-rec-tab="wishlist">
          ${esc(t("tab_wishlist"))} <span class="pill-num">${mySavedListings.length}</span>
        </button>
        <button class="subtab ${ui.recTab === "saved" ? "active" : ""}" data-rec-tab="saved">
          ${esc(t("tab_saved"))} <span class="pill-num">${user ? s.savedSearches.length : 0}</span>
        </button>
        <button class="subtab ${ui.recTab === "messages" ? "active" : ""}" data-rec-tab="messages">
          ${esc(t("tab_messages"))} ${msgUnread > 0 ? `<span class="badge-count">${msgUnread}</span>` : `<span class="pill-num">${user ? s.conversations.filter((c) => c.participantA === user.id || c.participantB === user.id).length : 0}</span>`}
        </button>
      </div>

      ${user && ui.recTab === "browse" ? `<div id="ai-search-slot" class="ai-search-slot"></div>` : ""}

      ${bodyHtml}
    `;
  }

  // ---- SELLER / DONOR PORTAL ----
  function renderSellerPortal() {
    const s = Store.getState();
    const user = currentUser();
    if (!user || user.role === "ADMIN") {
      return renderAuthGate(t("gate_sel_t"), t("gate_sel_d"), "seller");
    }
    const myListings = s.listings.filter((l) => l.sellerId === user.id);
    const incomingReqs = s.requests.filter((r) => r.sellerId === user.id);
    const pendingReqsCount = incomingReqs.filter((r) => r.status === "PENDING").length;
    const msgUnread = unreadMessageCount(user.id);

    const activeCount = myListings.filter((l) => l.status === "ACTIVE").length;
    const pendingModCount = myListings.filter((l) => l.status === "PENDING").length;
    const completedCount = incomingReqs.filter((r) => r.status === "COMPLETED").length;

    let bodyHtml = "";

    if (ui.selTab === "wizard") {
      bodyHtml = renderSellerWizard(user);
    } else if (ui.selTab === "listings") {
      const filtered = ui.selStatusFilter === "ALL" ? myListings : myListings.filter((l) => l.status === ui.selStatusFilter);
      bodyHtml = `
        <div class="card card-pad">
          <div class="between" style="margin-bottom:14px">
            <div>
              <h2 style="margin:0;font-size:1.15rem">${esc(t("tab_my_listings"))}</h2>
              <p class="muted" style="margin:2px 0 0">${esc(t("my_listings_sub"))}</p>
            </div>
            <div class="row">
              <select id="sel-status-filter" class="select" style="width:auto">
                <option value="ALL" ${ui.selStatusFilter === "ALL" ? "selected" : ""}>${esc(t("all_statuses"))} (${myListings.length})</option>
                <option value="ACTIVE" ${ui.selStatusFilter === "ACTIVE" ? "selected" : ""}>${esc(I18n.tStatus("ACTIVE"))}</option>
                <option value="PENDING" ${ui.selStatusFilter === "PENDING" ? "selected" : ""}>${esc(I18n.tStatus("PENDING"))}</option>
                <option value="REJECTED" ${ui.selStatusFilter === "REJECTED" ? "selected" : ""}>${esc(I18n.tStatus("REJECTED"))}</option>
                <option value="COMPLETED" ${ui.selStatusFilter === "COMPLETED" ? "selected" : ""}>${esc(I18n.tStatus("COMPLETED"))}</option>
                <option value="UNAVAILABLE" ${ui.selStatusFilter === "UNAVAILABLE" ? "selected" : ""}>${esc(I18n.tStatus("UNAVAILABLE"))}</option>
              </select>
              <button class="btn btn-primary btn-sm" id="start-new-listing">${esc(t("post_eq_btn"))}</button>
            </div>
          </div>

          ${
            filtered.length
              ? `<div class="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>${esc(t("col_item"))}</th>
                        <th>${esc(t("col_cat_price"))}</th>
                        <th>${esc(t("col_mod_status"))}</th>
                        <th>${esc(t("col_lifecycle"))}</th>
                      </tr>
                    </thead>
                    <tbody>
                      ${filtered
                        .map((l) => {
                          const cat = Store.findCategory(l.categoryId);
                          const canTransition = ["ACTIVE", "COMPLETED", "UNAVAILABLE"].includes(l.status);
                          return `
                            <tr>
                              <td>
                                <div class="row" style="flex-wrap:nowrap">
                                  <img src="${esc(coverUrl(l))}" alt="" style="width:58px;height:44px;object-fit:cover;border-radius:6px;border:1px solid var(--border)" />
                                  <div>
                                    <strong>${esc(I18n.tListingTitle(l))}</strong>
                                    <div class="muted">${esc(l.brand)} • ${esc(I18n.tCond(l.condition))} • ${esc(t("qty_lbl"))} ${l.quantity}</div>
                                  </div>
                                </div>
                              </td>
                              <td>
                                <span class="badge badge-teal">${esc(cat ? I18n.tCat(cat) : "")}</span>
                                <div style="margin-top:4px;font-weight:700">${l.isFree ? esc(t("free_donation")) : "₹" + l.price}</div>
                              </td>
                              <td>
                                ${statusBadge(l.status)}
                                ${
                                  l.status === "REJECTED" && l.rejectionReason
                                    ? `<div class="banner banner-danger" style="margin:6px 0 0;padding:6px 9px;font-size:0.78rem">${esc(l.rejectionReason)}</div>`
                                    : ""
                                }
                                ${
                                  l.status === "PENDING"
                                    ? `<div class="muted" style="font-size:0.76rem;margin-top:4px">${esc(t("hidden_pending"))}</div>`
                                    : ""
                                }
                              </td>
                              <td>
                                <div class="row">
                                  <button class="btn btn-sm btn-secondary" data-edit-listing="${esc(l.id)}">${esc(t("edit_btn"))}</button>
                                  ${
                                    canTransition
                                      ? `<select class="select" style="width:auto;padding:4px 8px;font-size:0.8rem" data-donor-status="${esc(l.id)}">
                                          <option value="ACTIVE" ${l.status === "ACTIVE" ? "selected" : ""}>${esc(I18n.tStatus("ACTIVE"))}</option>
                                          <option value="COMPLETED" ${l.status === "COMPLETED" ? "selected" : ""}>${esc(I18n.tStatus("COMPLETED"))}</option>
                                          <option value="UNAVAILABLE" ${l.status === "UNAVAILABLE" ? "selected" : ""}>${esc(I18n.tStatus("UNAVAILABLE"))}</option>
                                         </select>`
                                      : `<span class="muted" style="font-size:0.76rem">${esc(t("locked_until_app"))}</span>`
                                  }
                                </div>
                              </td>
                            </tr>`;
                        })
                        .join("")}
                    </tbody>
                  </table>
                </div>`
              : `<div class="empty-state">${esc(t("empty_sel_listings"))}</div>`
          }
        </div>
      `;
    } else if (ui.selTab === "requests") {
      bodyHtml = `
        <div class="card card-pad">
          <h2 style="margin:0 0 14px;font-size:1.15rem">${esc(t("incoming_req_title"))}</h2>
          ${
            incomingReqs.length
              ? `<div class="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>${esc(t("col_equipment"))}</th>
                        <th>${esc(t("col_requester"))}</th>
                        <th>${esc(t("col_need"))}</th>
                        <th>${esc(t("col_status"))}</th>
                        <th>${esc(t("col_actions"))}</th>
                      </tr>
                    </thead>
                    <tbody>
                      ${incomingReqs
                        .map((r) => {
                          const lst = Store.findListing(r.listingId);
                          const reqUser = Store.findUser(r.requesterId);
                          return `
                            <tr>
                              <td><strong>${esc(lst ? I18n.tListingTitle(lst) : "")}</strong></td>
                              <td>
                                <strong>${esc(reqUser ? reqUser.name : "")}</strong>
                                <div class="muted">${reqUser ? `${esc(reqUser.userId)} • ${esc(reqUser.city)}` : ""}</div>
                                <div style="margin-top:3px">${ratingBadge(reqUser)}</div>
                              </td>
                              <td style="max-width:260px">${esc(r.message)}</td>
                              <td>${statusBadge(r.status)}</td>
                              <td>
                                <div class="row">
                                  ${
                                    r.status === "PENDING"
                                      ? `<button class="btn btn-sm btn-success" data-req-action="ACCEPTED" data-req-id="${esc(r.id)}">${esc(t("accept_btn"))}</button>
                                         <button class="btn btn-sm btn-danger-outline" data-req-action="REJECTED" data-req-id="${esc(r.id)}">${esc(t("reject_btn"))}</button>`
                                      : ""
                                  }
                                  ${
                                    r.status === "ACCEPTED"
                                      ? `<button class="btn btn-sm btn-primary" data-req-action="COMPLETED" data-req-id="${esc(r.id)}">${esc(t("mark_completed"))}</button>
                                         <button class="btn btn-sm btn-secondary" data-open-chat-listing="${esc(r.listingId)}" data-open-chat-other="${esc(r.requesterId)}">${esc(t("message_btn"))}</button>
                                         ${handoverControls(r, user)}`
                                      : ""
                                  }
                                  ${r.status === "COMPLETED" ? reviewControl(r, user) : ""}
                                </div>
                              </td>
                            </tr>`;
                        })
                        .join("")}
                    </tbody>
                  </table>
                </div>`
              : `<div class="empty-state">${esc(t("empty_incoming"))}</div>`
          }
        </div>
      `;
    } else if (ui.selTab === "equipment") {
      bodyHtml = `<div id="equipment-seller-root"></div>`;
    } else if (ui.selTab === "verification") {
      bodyHtml = renderVerificationPanel(user);
    } else if (ui.selTab === "messages") {
      bodyHtml = renderMessagesView(user.id);
    } else if (ui.selTab === "settings") {
      bodyHtml = renderSettingsView(user);
    }

    return `
      <div class="portal-header">
        <div>
          <h1>${esc(t("sel_title"))}</h1>
          <p>${esc(t("acting_as"))} <strong>${esc(user.name)}</strong> (${esc(user.userId)}) &mdash; ${esc(user.city)}, ${esc(user.state)}</p>
        </div>
        <div class="row">
          ${userTypeBadge(user)}
          ${user.isVerified ? `<span class="badge badge-green">${esc(t("verified_donor"))}</span>` : `<span class="badge badge-amber">${esc(t("verif_pending"))}</span>`}
          <a class="btn btn-secondary btn-sm" href="${esc(I18n.withLangParam("recipient.html?uid=" + encodeURIComponent(user.id)))}">${esc(t("browse_eq_btn"))}</a>
          <button class="btn btn-primary" id="quick-post-btn">${esc(t("post_eq_btn"))}</button>
        </div>
      </div>

      <div class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-label">${esc(t("kpi_my_listings"))}</div>
          <div class="kpi-value">${myListings.length}</div>
          <div class="kpi-sub">${esc(t("active_pending_sub", { a: activeCount, p: pendingModCount }))}</div>
        </div>
        <div class="kpi-card amber">
          <div class="kpi-label">${esc(t("kpi_incoming_req"))}</div>
          <div class="kpi-value">${incomingReqs.length}</div>
          <div class="kpi-sub">${esc(t("awaiting_decision", { n: pendingReqsCount }))}</div>
        </div>
        <div class="kpi-card purple">
          <div class="kpi-label">${esc(t("kpi_completed_handovers"))}</div>
          <div class="kpi-value">${completedCount}</div>
          <div class="kpi-sub">${esc(t("tracked_exchanges"))}</div>
        </div>
      </div>

      <div class="subtabs">
        <button class="subtab ${ui.selTab === "listings" ? "active" : ""}" data-sel-tab="listings">
          ${esc(t("tab_my_listings"))} <span class="pill-num">${myListings.length}</span>
        </button>
        <button class="subtab ${ui.selTab === "wizard" ? "active" : ""}" data-sel-tab="wizard">
          ${esc(ui.wizard.editId ? t("tab_edit_wizard") : t("tab_wizard"))}
        </button>
        <button class="subtab ${ui.selTab === "requests" ? "active" : ""}" data-sel-tab="requests">
          ${esc(t("tab_incoming_req"))} <span class="pill-num">${pendingReqsCount}</span>
        </button>
        <button class="subtab ${ui.selTab === "equipment" ? "active" : ""}" data-sel-tab="equipment">
          Equipment Reliability
        </button>
        <button class="subtab ${ui.selTab === "verification" ? "active" : ""}" data-sel-tab="verification">
          ${esc(t("tab_verification"))} ${user.isVerified ? `<span class="badge badge-green">&#10003;</span>` : `<span class="pill-num">${s.verificationRequests.filter((v) => v.status === "PENDING").length}</span>`}
        </button>
        <button class="subtab ${ui.selTab === "messages" ? "active" : ""}" data-sel-tab="messages">
          ${esc(t("tab_messages"))} ${msgUnread > 0 ? `<span class="badge-count">${msgUnread}</span>` : `<span class="pill-num">${s.conversations.filter((c) => c.participantA === user.id || c.participantB === user.id).length}</span>`}
        </button>
      </div>

      ${ui.selTab === "wizard" ? `<div id="ai-seller-slot" class="ai-search-slot"></div>` : ""}

      ${bodyHtml}
    `;
  }

  function renderSellerWizard(user) {
    const s = Store.getState();
    const w = ui.wizard;
    const cat = Store.findCategory(w.categoryId);
    const prohibitedTerm = Store.detectProhibitedMedicine(`${w.title} ${w.description}`);
    const blocked = w.isMedicineBlocked || Boolean(prohibitedTerm);

    return `
      <div class="card card-pad">
        <div class="between" style="margin-bottom:14px">
          <div>
            <h2 style="margin:0;font-size:1.2rem">${esc(w.editId ? t("wiz_edit_title") : t("wiz_title"))}</h2>
            <p class="muted" style="margin:2px 0 0">${esc(t("wiz_sub"))}</p>
          </div>
          ${w.editId ? `<button class="btn btn-sm btn-secondary" id="wizard-cancel-edit">${esc(t("cancel_edit"))}</button>` : ""}
        </div>

        <div class="wizard-steps">
          ${[
            [1, t("wiz_s1")],
            [2, t("wiz_s2")],
            [3, t("wiz_s3")],
            [4, t("wiz_s4")]
          ]
            .map(
              ([num, label]) => `
              <div class="wizard-step ${w.step === num ? "active" : w.step > num ? "done" : ""}">
                <span class="step-num">${w.step > num ? "&#10003;" : num}</span>
                <span>${esc(label)}</span>
              </div>`
            )
            .join("")}
        </div>

        ${
          w.step === 1
            ? `<div class="stack">
                <div class="banner ${blocked ? "banner-danger" : "banner-warning"}" style="margin-bottom:4px">
                  <div>
                    <strong>${esc(t("reg_check_lbl"))}</strong>
                    ${esc(blocked ? t("reg_halted") : t("reg_warn"))}
                  </div>
                </div>

                <div class="row-2">
                  <div>
                    <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("wiz_cat_lbl"))}</label>
                    <select id="wiz-cat" class="select">
                      ${s.categories.map((c) => `<option value="${esc(c.id)}" ${!w.isMedicineBlocked && w.categoryId === c.id ? "selected" : ""}>${esc(I18n.tCat(c))}</option>`).join("")}
                      <option value="__MEDICINE__" ${w.isMedicineBlocked ? "selected" : ""}>${esc(t("wiz_med_opt"))}</option>
                    </select>
                  </div>
                  <div>
                    <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("wiz_cond_lbl"))}</label>
                    <select id="wiz-cond" class="select">
                      ${Object.keys(CONDITION_LABELS).map((k) => `<option value="${k}" ${w.condition === k ? "selected" : ""}>${esc(I18n.tCond(k))}</option>`).join("")}
                    </select>
                  </div>
                </div>

                <div>
                  <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("wiz_title_lbl"))}</label>
                  <input id="wiz-title" class="input" type="text" placeholder="Karma Folding Wheelchair 18-inch" value="${esc(w.title)}" />
                </div>

                <div class="row-2">
                  <div>
                    <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("wiz_brand_lbl"))}</label>
                    <input id="wiz-brand" class="input" type="text" placeholder="Karma, Philips, Omron" value="${esc(w.brand)}" />
                  </div>
                  <div>
                    <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("wiz_qty_lbl"))}</label>
                    <input id="wiz-qty" class="input" type="number" min="1" max="50" value="${esc(w.quantity)}" />
                  </div>
                </div>

                <div>
                  <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("wiz_desc_lbl"))}</label>
                  <textarea id="wiz-desc" class="textarea" rows="3">${esc(w.description)}</textarea>
                </div>

                <div class="between" style="margin-top:6px">
                  <span class="muted">${esc(t("step_1_of_4"))}</span>
                  <button class="btn btn-primary" id="wiz-next-1" ${blocked ? "disabled" : ""}>${esc(t("cont_pricing"))}</button>
                </div>
              </div>`
            : ""
        }

        ${
          w.step === 2
            ? `<div class="stack">
                <label class="checkbox-row" style="padding:12px;background:var(--surface-alt);border:1px solid var(--border);border-radius:var(--radius-sm)">
                  <input id="wiz-isfree" type="checkbox" ${w.isFree ? "checked" : ""} />
                  <span><strong>${esc(t("offer_free_lbl"))}</strong></span>
                </label>

                <div class="row-2">
                  <div>
                    <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("low_cost_price"))}</label>
                    <input id="wiz-price" class="input" type="number" min="0" ${w.isFree ? "disabled" : ""} value="${w.isFree ? 0 : esc(w.price)}" />
                  </div>
                  <div>
                    <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("handover_pref"))}</label>
                    <select id="wiz-handover" class="select">
                      ${Object.keys(HANDOVER_LABELS).map((k) => `<option value="${k}" ${w.pickupOrDelivery === k ? "selected" : ""}>${esc(I18n.tHandover(k))}</option>`).join("")}
                    </select>
                  </div>
                </div>

                <div class="row-2">
                  <div>
                    <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("reg_state"))}</label>
                    <select id="wiz-state" class="select">
                      ${Object.keys(window.INDIA_LOCATIONS || { "Madhya Pradesh": ["Bhopal"] })
                        .sort()
                        .map((st) => `<option value="${esc(st)}" ${w.state === st ? "selected" : ""}>${esc(st)}</option>`)
                        .join("")}
                    </select>
                  </div>
                  <div>
                    <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("reg_city"))}</label>
                    <input id="wiz-city" class="input" type="text" list="wiz-city-list" value="${esc(w.city)}" />
                    <datalist id="wiz-city-list">
                      ${((window.INDIA_LOCATIONS && window.INDIA_LOCATIONS[w.state]) || [])
                        .map((ct) => `<option value="${esc(ct)}"></option>`)
                        .join("")}
                    </datalist>
                  </div>
                </div>

                <div class="between" style="margin-top:6px">
                  <button class="btn btn-secondary" data-wiz-goto="1">${esc(t("back_btn"))}</button>
                  <button class="btn btn-primary" id="wiz-next-2">${esc(t("cont_photos"))}</button>
                </div>
              </div>`
            : ""
        }

        ${
          w.step === 3
            ? `<div class="stack">
                <div class="row">
                  <label class="btn btn-secondary">
                    ${esc(t("upload_photos"))}
                    <input id="wiz-files" type="file" accept="image/jpeg,image/png,image/webp" multiple style="display:none" />
                  </label>
                  <span class="muted">${esc(t("images_added", { n: w.images.length }))} · ${esc(t("min_photos_hint"))}</span>
                </div>

                ${
                  w.images.length
                    ? `<div class="upload-grid">
                        ${w.images
                          .map(
                            (img, idx) => `
                          <div class="upload-slot">
                            <img src="${esc(img.imageUrl)}" alt="Photo ${idx + 1}" />
                            <div class="upload-slot-actions">
                              <button class="btn btn-sm ${img.isCover ? "btn-primary" : "btn-secondary"}" data-wiz-cover="${idx}">
                                ${esc(img.isCover ? t("cover_lbl") : t("set_cover"))}
                              </button>
                              <button class="btn btn-sm btn-danger-outline" data-wiz-delimg="${idx}">&times;</button>
                            </div>
                          </div>`
                          )
                          .join("")}
                      </div>`
                    : `<div class="empty-state">${esc(t("images_added", { n: 0 }))}</div>`
                }

                <div class="between" style="margin-top:6px">
                  <button class="btn btn-secondary" data-wiz-goto="2">${esc(t("back_btn"))}</button>
                  <button class="btn btn-primary" data-wiz-goto="4" ${w.images.length < 4 ? "disabled" : ""}>${esc(t("preview_listing"))}</button>
                </div>
              </div>`
            : ""
        }

        ${
          w.step === 4
            ? `<div class="stack">
                <div class="card card-pad" style="background:var(--surface-alt)">
                  <div class="between">
                    <span class="badge badge-teal">${esc(cat ? I18n.tCat(cat) : "")}</span>
                    <span class="badge badge-amber">${esc(t("will_enter_pending"))}</span>
                  </div>
                  <h3 style="margin:8px 0 4px">${esc(w.title)}</h3>
                  <p class="muted" style="margin:0 0 10px">${esc(w.description)}</p>
                  <div class="row muted">
                    <span><strong>${esc(t("wiz_cond_lbl"))}:</strong> ${esc(I18n.tCond(w.condition))}</span>
                    <span><strong>${esc(t("qty_lbl"))}:</strong> ${w.quantity}</span>
                    <span>${w.isFree ? esc(t("free_donation")) : "₹" + w.price}</span>
                    <span>${esc(w.city)}, ${esc(w.state)}</span>
                    <span>${esc(I18n.tHandover(w.pickupOrDelivery))}</span>
                  </div>
                </div>

                <label class="checkbox-row">
                  <input id="wiz-confirm" type="checkbox" ${w.safetyConfirmed ? "checked" : ""} />
                  <span>${esc(t("wiz_confirm"))} (${esc(user.name)})</span>
                </label>

                <div class="between">
                  <button class="btn btn-secondary" data-wiz-goto="3">${esc(t("back_btn"))}</button>
                  <button class="btn btn-success" id="wiz-submit">${esc(w.editId ? t("wiz_resubmit") : t("wiz_submit"))}</button>
                </div>
              </div>`
            : ""
        }
      </div>
    `;
  }

  // ---- Seller verification panel ----
  function renderSettingsView(user) {
    const initial = String(user.name || "U")
      .split(/\s+/)
      .slice(0, 2)
      .map((w) => w[0])
      .join("").toUpperCase();
    const avatar = user.avatarUrl
      ? `<img src="${esc(user.avatarUrl)}" alt="Profile photo" />`
      : `<span>${esc(initial)}</span>`;
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    const lang = I18n.getLang();
    const orgField = `<label class="field wide">Organisation name (for Organisation / NGO accounts)<input id="settings-org" class="input" maxlength="160" value="${esc(user.organisationName || "")}" /></label>`;
    return `
      <div class="settings-grid">
        <section class="card card-pad">
          <h2 class="settings-title">Profile &amp; account</h2>
          <div class="settings-avatar-row">
            <div class="settings-avatar">${avatar}</div>
            <div>
              <p class="muted" style="margin:0 0 8px">Upload a clear profile photo (JPG, PNG or WebP, up to 5 MB).</p>
              <label class="btn btn-secondary btn-sm ai-file">Upload photo<input id="settings-avatar-file" type="file" accept="image/jpeg,image/png,image/webp" hidden /></label>
            </div>
          </div>
          <div class="settings-meta">
            <div><span class="muted">User ID</span><strong>${esc(user.userId)}</strong></div>
            <div><span class="muted">Email</span><strong>${esc(user.email || "—")}</strong></div>
            <div><span class="muted">Account type</span><strong>${esc(I18n.tUserType(user.userType))}</strong></div>
            <div><span class="muted">Status</span><strong>${user.isVerified ? "Verified ✓" : "Not verified yet"}</strong></div>
            <div><span class="muted">Member since</span><strong>${user.createdAt ? esc(fmtDate(user.createdAt)) : "—"}</strong></div>
            <div><span class="muted">Rating</span><strong>${Number(user.ratingAverage || 0).toFixed(1)} ★ (${user.ratingCount || 0})</strong></div>
          </div>
        </section>

        <section class="card card-pad">
          <h2 class="settings-title">Personal information</h2>
          <form id="settings-profile-form" class="settings-form-grid">
            <label class="field">Full name<input id="settings-name" class="input" maxlength="120" value="${esc(user.name || "")}" required /></label>
            <label class="field">Email (sign-in ID)<input class="input" value="${esc(user.email || "")}" disabled /></label>
            <label class="field">Mobile<input id="settings-mobile" class="input" maxlength="24" value="${esc(user.mobile || "")}" /></label>
            <label class="field">City<input id="settings-city" class="input" maxlength="80" value="${esc(user.city || "")}" /></label>
            <label class="field">State<input id="settings-state" class="input" maxlength="80" value="${esc(user.state || "")}" /></label>
            <label class="field">Pincode<input id="settings-pincode" class="input" maxlength="10" value="${esc(user.pincode || "")}" /></label>
            <label class="field wide">Address<input id="settings-address" class="input" maxlength="255" value="${esc(user.address || "")}" /></label>
            ${orgField}
            <div class="wide row" style="justify-content:flex-end"><button class="btn btn-primary" type="submit">Save changes</button></div>
          </form>
        </section>

        <section class="card card-pad">
          <h2 class="settings-title">Change password</h2>
          <form id="settings-password-form" class="settings-form-grid">
            <label class="field wide">Current password<input id="settings-current-password" class="input" type="password" autocomplete="current-password" required /></label>
            <label class="field">New password<input id="settings-new-password" class="input" type="password" minlength="6" autocomplete="new-password" required /></label>
            <label class="field">Confirm new password<input id="settings-confirm-password" class="input" type="password" minlength="6" autocomplete="new-password" required /></label>
            <div class="wide row" style="justify-content:space-between;align-items:center">
              <span id="settings-password-msg" class="muted"></span>
              <button class="btn btn-primary" type="submit">Update password</button>
            </div>
          </form>
        </section>

        <section class="card card-pad">
          <h2 class="settings-title">Display preferences</h2>
          <div class="settings-pref-row">
            <div>
              <strong>Language</strong>
              <p class="muted" style="margin:2px 0 0">Choose the language for the interface.</p>
            </div>
            <div class="lang-toggle" role="group" aria-label="Language switcher">
              <button type="button" class="lang-btn ${lang === "en" ? "active" : ""}" data-set-lang="en">English</button>
              <button type="button" class="lang-btn ${lang === "hi" ? "active" : ""}" data-set-lang="hi">हिंदी</button>
            </div>
          </div>
          <div class="settings-pref-row">
            <div>
              <strong>Theme</strong>
              <p class="muted" style="margin:2px 0 0">Switch between light and dark mode.</p>
            </div>
            <button class="btn btn-secondary btn-sm" type="button" id="settings-theme-toggle">${isDark ? "Light mode" : "Dark mode"}</button>
          </div>
          <div class="settings-pref-row">
            <div>
              <strong>Preferences</strong>
              <p class="muted" style="margin:2px 0 0">Choose your city, budget, equipment categories and match alerts for recommendations.</p>
            </div>
            <button class="btn btn-secondary btn-sm" type="button" id="settings-prefs-open">Open preferences</button>
          </div>
        </section>
      </div>
    `;
  }

  function renderVerificationPanel(user) {
    const s = Store.getState();
    const pending = s.verificationRequests.find((v) => v.status === "PENDING");
    const history = s.verificationRequests;
    const docTypes = ["NGO_CERTIFICATE", "GST_CERTIFICATE", "CLINIC_LICENSE", "ID_PROOF", "OTHER"];
    return `
      <div class="card card-pad">
        <h2 style="margin:0 0 4px;font-size:1.15rem">${esc(t("ver_title"))}</h2>
        <p class="muted" style="margin:0 0 14px">${esc(t("ver_sub"))}</p>
        ${
          user.isVerified
            ? `<div class="banner banner-info" style="margin:0 0 12px"><div>&#10003; ${esc(t("ver_already"))}</div></div>`
            : pending
            ? `<div class="banner banner-warning" style="margin:0 0 12px"><div><strong>${esc(pending.docType.replace(/_/g, " "))}</strong> &bull; ${esc(t("ver_pending_note"))}</div></div>`
            : `<form id="verification-form" class="stack" style="max-width:520px">
                <div>
                  <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("ver_doc_type"))}</label>
                  <select id="ver-doctype" class="select">
                    ${docTypes.map((k) => `<option value="${k}">${esc(t("ver_type_" + k))}</option>`).join("")}
                  </select>
                </div>
                <div>
                  <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("ver_file_lbl"))}</label>
                  <input id="ver-file" class="input" type="file" accept="image/jpeg,image/png,image/webp,application/pdf" required />
                </div>
                <div>
                  <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("ver_note_lbl"))}</label>
                  <textarea id="ver-note" class="textarea" rows="2" maxlength="500"></textarea>
                </div>
                <div class="row">
                  <button class="btn btn-primary" type="submit">${esc(t("ver_submit"))}</button>
                </div>
              </form>`
        }
        ${
          history.length
            ? `<h3 style="margin:18px 0 8px;font-size:0.95rem">${esc(t("ver_title"))}</h3>
               <div class="stack" style="gap:8px">
                 ${history
                   .map(
                     (v) => `<div class="activity-item">
                       <div>
                         <strong>${esc(t("ver_type_" + v.docType))}</strong>
                         <div class="muted" style="font-size:0.78rem">${fmtDate(v.createdAt)}${v.status === "REJECTED" && v.adminNotes ? " • " + esc(t("ver_rejected_note", { reason: v.adminNotes })) : ""}</div>
                       </div>
                       <span class="badge ${v.status === "APPROVED" ? "badge-green" : v.status === "REJECTED" ? "badge-red" : "badge-amber"}">${esc(v.status)}</span>
                     </div>`
                   )
                   .join("")}
               </div>`
            : ""
        }
      </div>`;
  }

  // ---- ADMINISTRATOR PORTAL ----
  function renderAdminPortal() {
    const s = Store.getState();
    const user = currentUser();
    if (!user || user.role !== "ADMIN") {
      return renderAuthGate(t("gate_adm_t"), t("gate_adm_d"), "admin");
    }
    const activeListings = s.listings.filter((l) => l.status === "ACTIVE");
    const pendingListings = s.listings.filter((l) => l.status === "PENDING");
    const rejectedListings = s.listings.filter((l) => l.status === "REJECTED");
    const openReports = s.reports.filter((r) => r.status === "OPEN");
    const completedExchanges = s.requests.filter((r) => r.status === "COMPLETED").length;
    const pendingVerCount = s.adminVerifications.filter((v) => v.status === "PENDING").length;

    let bodyHtml = "";

    if (ui.admTab === "overview") {
      const maxCatCount = Math.max(
        1,
        ...s.categories.map((c) => activeListings.filter((l) => l.categoryId === c.id).length)
      );

      bodyHtml = `
        <div class="overview-grid">
          <div class="card card-pad">
            <div class="between" style="margin-bottom:16px">
              <h2 style="margin:0;font-size:1.12rem">${esc(t("cat_dist_title"))}</h2>
              <span class="badge badge-teal">${activeListings.length} ${esc(t("live_items"))}</span>
            </div>
            ${s.categories
              .map((c) => {
                const count = activeListings.filter((l) => l.categoryId === c.id).length;
                const pct = Math.round((count / maxCatCount) * 100);
                return `
                  <div class="dist-row">
                    <span>${esc(I18n.tCat(c))}</span>
                    <div class="dist-track"><div class="dist-fill" style="width:${pct}%"></div></div>
                    <strong style="text-align:right">${count}</strong>
                  </div>`;
              })
              .join("")}
          </div>

          <div class="card card-pad">
            <div class="between" style="margin-bottom:16px">
              <h2 style="margin:0;font-size:1.12rem">${esc(t("mod_snap_title"))}</h2>
              <span class="badge badge-slate">${esc(t("live_queue"))}</span>
            </div>
            <div class="stack" style="gap:10px">
              ${pendingListings
                .slice(0, 3)
                .map(
                  (l) => `
                <div class="activity-item">
                  <div>
                    <strong>${esc(I18n.tListingTitle(l))}</strong>
                    <div class="muted" style="font-size:0.78rem">${esc(l.city)} &bull; ${l.isFree ? esc(t("free_badge")) : "₹" + l.price}</div>
                  </div>
                  ${statusBadge("PENDING")}
                </div>`
                )
                .join("")}
              ${openReports
                .slice(0, 2)
                .map(
                  (r) => `
                <div class="activity-item">
                  <div>
                    <strong>${esc(r.reason)}</strong>
                    <div class="muted" style="font-size:0.78rem">${esc(r.description.slice(0, 68))}${r.description.length > 68 ? "..." : ""}</div>
                  </div>
                  ${statusBadge("OPEN")}
                </div>`
                )
                .join("")}
              ${
                pendingListings.length === 0 && openReports.length === 0
                  ? `<div class="empty-state" style="padding:20px">${esc(t("all_up_to_date"))}</div>`
                  : ""
              }
            </div>
          </div>
        </div>
      `;
    } else if (ui.admTab === "moderation") {
      // Moderation queue: filter and bulk actions stay the same, the guide above explains the page.
      const list =
        ui.admListingFilter === "ALL"
          ? s.listings
          : s.listings.filter((l) => l.status === ui.admListingFilter);

      bodyHtml = `
        <div class="card card-pad">
          <div class="between" style="margin-bottom:14px">
            <div>
              <h2 style="margin:0;font-size:1.15rem">${esc(t("mod_queue_title"))}</h2>
              <p class="muted" style="margin:2px 0 0">${esc(t("mod_queue_sub"))}</p>
            </div>
            <select id="adm-listing-filter" class="select" style="width:auto">
              <option value="PENDING" ${ui.admListingFilter === "PENDING" ? "selected" : ""}>${esc(I18n.tStatus("PENDING"))} (${pendingListings.length})</option>
              <option value="REJECTED" ${ui.admListingFilter === "REJECTED" ? "selected" : ""}>${esc(I18n.tStatus("REJECTED"))} (${rejectedListings.length})</option>
              <option value="ACTIVE" ${ui.admListingFilter === "ACTIVE" ? "selected" : ""}>${esc(I18n.tStatus("ACTIVE"))} (${activeListings.length})</option>
              <option value="ALL" ${ui.admListingFilter === "ALL" ? "selected" : ""}>${esc(t("all_statuses"))} (${s.listings.length})</option>
            </select>
          </div>

          ${
            ui.admSelected.length
              ? `<div class="between bulk-bar">
                  <strong>${esc(t("mod_bulk_selected", { n: ui.admSelected.length }))}</strong>
                  <div class="row">
                    <button class="btn btn-sm btn-success" id="adm-bulk-approve" type="button">${esc(t("mod_bulk_approve"))}</button>
                    <button class="btn btn-sm btn-danger-outline" id="adm-bulk-reject" type="button">${esc(t("mod_bulk_reject"))}</button>
                    <button class="btn btn-sm btn-secondary" id="adm-bulk-clear" type="button">${esc(t("cancel_btn"))}</button>
                  </div>
                </div>`
              : ""
          }

          ${
            list.length
              ? `<div class="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th style="width:34px"><input type="checkbox" id="adm-select-all" aria-label="${esc(t("select_all"))}" ${list.every((l) => ui.admSelected.includes(l.id)) ? "checked" : ""} /></th>
                        <th>${esc(t("col_listing"))}</th>
                        <th>${esc(t("col_donor"))}</th>
                        <th>${esc(t("col_cond_price"))}</th>
                        <th>${esc(t("col_status"))}</th>
                        <th>${esc(t("col_mod_actions"))}</th>
                      </tr>
                    </thead>
                    <tbody>
                      ${list
                        .map((l) => {
                          const seller = Store.findUser(l.sellerId);
                          const cat = Store.findCategory(l.categoryId);
                          const flag = Store.detectProhibitedMedicine(`${l.title} ${l.description}`);
                          return `
                            <tr>
                              <td><input type="checkbox" data-adm-select="${esc(l.id)}" aria-label="${esc(t("select_all"))}" ${ui.admSelected.includes(l.id) ? "checked" : ""} /></td>
                              <td style="max-width:300px">
                                <strong>${esc(I18n.tListingTitle(l))}</strong>
                                <div class="muted">${esc(cat ? I18n.tCat(cat) : "")} &bull; ${esc(l.city)}, ${esc(l.state)}</div>
                                <div class="muted" style="font-size:0.78rem;margin-top:3px">${esc(l.description)}</div>
                                ${flag ? `<div class="badge badge-red" style="margin-top:5px">${esc(flag)}</div>` : ""}
                              </td>
                              <td>
                                <strong>${esc(seller ? seller.name : "")}</strong>
                                <div style="margin-top:3px">${userTypeBadge(seller)} ${seller && seller.isVerified ? `<span class="badge badge-green">${esc(t("verified_donor"))}</span>` : ""}</div>
                              </td>
                              <td>
                                <div>${esc(I18n.tCond(l.condition))}</div>
                                <strong>${l.isFree ? esc(t("free_badge")) : "₹" + l.price}</strong>
                              </td>
                              <td>
                                ${statusBadge(l.status)}
                                ${l.rejectionReason ? `<div class="muted" style="font-size:0.76rem;margin-top:4px">${esc(l.rejectionReason)}</div>` : ""}
                              </td>
                              <td>
                                <div class="row">
                                  ${
                                    l.status === "PENDING"
                                      ? `<button class="btn btn-sm btn-success" data-adm-approve="${esc(l.id)}">${esc(t("approve_btn"))}</button>
                                         <button class="btn btn-sm btn-danger-outline" data-adm-reject="${esc(l.id)}">${esc(t("reject_btn"))}</button>`
                                      : ""
                                  }
                                  ${
                                    l.status === "REJECTED"
                                      ? `<button class="btn btn-sm btn-primary" data-adm-approve="${esc(l.id)}">${esc(t("reverse_reject"))}</button>`
                                      : ""
                                  }
                                  ${
                                    l.status === "ACTIVE"
                                      ? `<button class="btn btn-sm btn-danger-outline" data-adm-reject="${esc(l.id)}">${esc(t("revoke_reject"))}</button>`
                                      : ""
                                  }
                                </div>
                              </td>
                            </tr>`;
                        })
                        .join("")}
                    </tbody>
                  </table>
                </div>`
              : `<div class="empty-state">${esc(t("empty_sel_listings"))}</div>`
          }
        </div>
      `;
    } else if (ui.admTab === "users") {
      let users = s.users.slice();
      if (ui.admUserQ.trim()) {
        const q = ui.admUserQ.trim().toLowerCase();
        users = users.filter(
          (u) =>
            u.name.toLowerCase().includes(q) ||
            u.userId.toLowerCase().includes(q) ||
            u.email.toLowerCase().includes(q) ||
            u.city.toLowerCase().includes(q)
        );
      }
      if (ui.admUserType) users = users.filter((u) => u.userType === ui.admUserType);

      bodyHtml = `
        <div class="card card-pad">
          <div class="between" style="margin-bottom:14px">
            <h2 style="margin:0;font-size:1.15rem">${esc(t("user_mgmt_title"))}</h2>
            <div class="row">
              <input id="adm-user-q" class="input" style="width:220px" type="search" placeholder="${esc(t("search_users_ph"))}" value="${esc(ui.admUserQ)}" />
              <select id="adm-user-type" class="select" style="width:auto">
                <option value="">${esc(t("all_user_types"))}</option>
                <option value="INDIVIDUAL" ${ui.admUserType === "INDIVIDUAL" ? "selected" : ""}>${esc(I18n.tUserType("INDIVIDUAL"))}</option>
                <option value="ORGANISATION" ${ui.admUserType === "ORGANISATION" ? "selected" : ""}>${esc(I18n.tUserType("ORGANISATION"))}</option>
                <option value="NGO" ${ui.admUserType === "NGO" ? "selected" : ""}>${esc(I18n.tUserType("NGO"))}</option>
              </select>
            </div>
          </div>

          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>${esc(t("col_user_id"))}</th>
                  <th>${esc(t("col_type_role"))}</th>
                  <th>${esc(t("col_location"))}</th>
                  <th>${esc(t("col_status"))}</th>
                  <th>${esc(t("col_admin_ctrl"))}</th>
                </tr>
              </thead>
              <tbody>
                ${users
                  .map(
                    (u) => `
                    <tr>
                      <td>
                        <strong>${esc(u.name)}</strong>
                        <div class="muted">${esc(u.userId)} &bull; ${esc(u.email)}</div>
                      </td>
                      <td>${userTypeBadge(u)} <span class="badge badge-slate">${esc(u.role)}</span></td>
                      <td>${esc(u.city)}, ${esc(u.state)}</td>
                      <td>
                        ${u.isActive ? `<span class="badge badge-green">${esc(I18n.tStatus("ACTIVE"))}</span>` : `<span class="badge badge-red">${esc(t("suspend_btn"))}</span>`}
                        ${u.isVerified ? `<span class="badge badge-teal">${esc(t("verified_donor"))}</span>` : `<span class="badge badge-slate">${esc(t("unverified"))}</span>`}
                      </td>
                      <td>
                        <div class="row">
                          <button class="btn btn-sm btn-secondary" data-adm-verify="${esc(u.id)}">${esc(u.isVerified ? t("unverify_btn") : t("verify_btn"))}</button>
                          ${
                            u.role !== "ADMIN"
                              ? `<button class="btn btn-sm ${u.isActive ? "btn-danger-outline" : "btn-success"}" data-adm-suspend="${esc(u.id)}">${esc(u.isActive ? t("suspend_btn") : t("reactivate_btn"))}</button>`
                              : `<span class="muted">${esc(t("protected_lbl"))}</span>`
                          }
                        </div>
                      </td>
                    </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>
      `;
    } else if (ui.admTab === "categories") {
      const editCat = ui.catEditId ? Store.findCategory(ui.catEditId) : null;
      bodyHtml = `
        <div class="browse-layout" style="grid-template-columns:320px 1fr">
          <div class="card card-pad">
            <h3 style="margin:0 0 10px">${esc(editCat ? t("edit_cat_title") : t("add_cat_title"))}</h3>
            <div class="stack">
              <div>
                <label style="display:block;font-size:0.82rem;font-weight:600;margin-bottom:4px">${esc(t("cat_name_lbl"))}</label>
                <input id="cat-name" class="input" type="text" value="${esc(editCat ? editCat.name : "")}" />
              </div>
              <div>
                <label style="display:block;font-size:0.82rem;font-weight:600;margin-bottom:4px">${esc(t("cat_desc_lbl"))}</label>
                <textarea id="cat-desc" class="textarea" rows="3">${esc(editCat ? editCat.description : "")}</textarea>
              </div>
              <div class="row">
                <button class="btn btn-primary" id="cat-save-btn">${esc(editCat ? t("update_cat_btn") : t("create_cat_btn"))}</button>
                ${editCat ? `<button class="btn btn-secondary" id="cat-cancel-btn">${esc(t("cancel_btn"))}</button>` : ""}
              </div>
            </div>
          </div>

          <div class="card card-pad">
            <h2 style="margin:0 0 14px;font-size:1.15rem">${esc(t("seeded_cats_title"))} (${s.categories.length})</h2>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>${esc(t("cat_name_lbl"))}</th>
                    <th>${esc(t("cat_desc_lbl"))}</th>
                    <th>${esc(t("tab_my_listings"))}</th>
                    <th>${esc(t("col_actions"))}</th>
                  </tr>
                </thead>
                <tbody>
                  ${s.categories
                    .map((c) => {
                      const count = s.listings.filter((l) => l.categoryId === c.id).length;
                      return `
                        <tr>
                          <td><strong>${esc(I18n.tCat(c))}</strong><div class="muted">${esc(c.slug)}</div></td>
                          <td class="muted">${esc(c.description)}</td>
                          <td><strong>${count}</strong></td>
                          <td>
                            <div class="row">
                              <button class="btn btn-sm btn-secondary" data-cat-edit="${esc(c.id)}">${esc(t("edit_btn"))}</button>
                              <button class="btn btn-sm btn-danger-outline" data-cat-del="${esc(c.id)}" ${count > 0 ? "disabled" : ""}>${esc(t("delete_btn"))}</button>
                            </div>
                          </td>
                        </tr>`;
                    })
                    .join("")}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      `;
    } else if (ui.admTab === "reports") {
      const reps = ui.admReportFilter === "ALL" ? s.reports : s.reports.filter((r) => r.status === ui.admReportFilter);
      bodyHtml = `
        <div class="card card-pad">
          <div class="between" style="margin-bottom:14px">
            <h2 style="margin:0;font-size:1.15rem">${esc(t("safety_reports_title"))}</h2>
            <select id="adm-report-filter" class="select" style="width:auto">
              <option value="OPEN" ${ui.admReportFilter === "OPEN" ? "selected" : ""}>${esc(I18n.tStatus("OPEN"))} (${openReports.length})</option>
              <option value="RESOLVED" ${ui.admReportFilter === "RESOLVED" ? "selected" : ""}>${esc(I18n.tStatus("RESOLVED"))}</option>
              <option value="ALL" ${ui.admReportFilter === "ALL" ? "selected" : ""}>${esc(t("all_statuses"))} (${s.reports.length})</option>
            </select>
          </div>
          ${
            reps.length
              ? `<div class="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>${esc(t("col_rep_listing"))}</th>
                        <th>${esc(t("col_rep_reason"))}</th>
                        <th>${esc(t("col_details"))}</th>
                        <th>${esc(t("col_action_log"))}</th>
                        <th>${esc(t("col_review"))}</th>
                      </tr>
                    </thead>
                    <tbody>
                      ${reps
                        .map((r) => {
                          const lst = Store.findListing(r.listingId);
                          const repBy = Store.findUser(r.reporterId);
                          return `
                            <tr>
                              <td><strong>${esc(lst ? I18n.tListingTitle(lst) : "")}</strong><div>${lst ? statusBadge(lst.status) : ""}</div></td>
                              <td>
                                <strong>${esc(r.reason)}</strong>
                                <div class="muted">${esc(repBy ? repBy.name : "")} &bull; ${fmtDate(r.createdAt)}</div>
                              </td>
                              <td style="max-width:240px">${esc(r.description)}</td>
                              <td style="max-width:240px">
                                ${statusBadge(r.status)}
                                ${r.actionTaken ? `<div class="muted" style="margin-top:4px">${esc(r.actionTaken)}</div>` : ""}
                              </td>
                              <td>
                                ${
                                  r.status === "OPEN"
                                    ? `<button class="btn btn-sm btn-primary" data-adm-resolve="${esc(r.id)}">${esc(t("resolve_log_btn"))}</button>`
                                    : `<span class="muted">${esc(t("logged_lbl"))}</span>`
                                }
                              </td>
                            </tr>`;
                        })
                        .join("")}
                    </tbody>
                  </table>
                </div>`
              : `<div class="empty-state">${esc(t("empty_sel_listings"))}</div>`
          }
        </div>
      `;
    } else if (ui.admTab === "analytics") {
      const an = s.analytics;
      const bars = (rows, labelKey) => {
        const max = Math.max(1, ...rows.map((r) => r.count));
        return rows
          .map(
            (r) => `<div class="dist-row">
              <span>${esc(r[labelKey])}</span>
              <div class="dist-track"><div class="dist-fill" style="width:${Math.round((r.count / max) * 100)}%"></div></div>
              <strong style="text-align:right">${r.count}</strong>
            </div>`
          )
          .join("");
      };
      const none = `<div class="muted">${esc(t("an_no_data"))}</div>`;
      bodyHtml = an
        ? `<div class="overview-grid">
            <div class="card card-pad">
              <h2 style="margin:0 0 14px;font-size:1.08rem">${esc(t("an_listings_by_cat"))}</h2>
              ${an.listingsByCategory.some((r) => r.count > 0) ? bars(an.listingsByCategory, "name") : none}
            </div>
            <div class="card card-pad">
              <h2 style="margin:0 0 14px;font-size:1.08rem">${esc(t("an_listings_by_state"))}</h2>
              ${an.listingsByState.length ? bars(an.listingsByState, "name") : none}
            </div>
            <div class="card card-pad">
              <h2 style="margin:0 0 14px;font-size:1.08rem">${esc(t("an_listings_by_month"))}</h2>
              ${bars(an.listingsByMonth || [], "month")}
            </div>
            <div class="card card-pad">
              <h2 style="margin:0 0 14px;font-size:1.08rem">${esc(t("an_users_by_month"))}</h2>
              ${bars(an.usersByMonth || [], "month")}
            </div>
            <div class="card card-pad">
              <h2 style="margin:0 0 14px;font-size:1.08rem">${esc(t("an_req_status"))}</h2>
              <div class="row" style="gap:8px;flex-wrap:wrap">
                ${Object.keys(an.requestsByStatus || {})
                  .map((k) => `<span class="badge badge-slate">${esc(I18n.tStatus(k))}: <strong>${an.requestsByStatus[k]}</strong></span>`)
                  .join("") || none}
              </div>
              <div style="margin-top:16px">
                <h3 style="margin:0 0 8px;font-size:0.95rem">${esc(t("an_reviews"))}</h3>
                <div class="kpi-value">&#9733; ${esc(Number((an.reviews || {}).average || 0).toFixed(1))}</div>
                <div class="muted">${esc(t("an_reviews_sub", { avg: Number((an.reviews || {}).average || 0).toFixed(1), n: (an.reviews || {}).count || 0 }))}</div>
              </div>
            </div>
            <div class="card card-pad">
              <h2 style="margin:0 0 14px;font-size:1.08rem">${esc(t("an_top_viewed"))}</h2>
              ${
                (an.topViewed || []).length
                  ? `<div class="stack" style="gap:8px">${an.topViewed
                      .map(
                        (l) => `<div class="activity-item"><div><strong>${esc(l.title)}</strong><div class="muted" style="font-size:0.78rem">${esc(l.city)}</div></div><span class="badge badge-teal">${l.views} ${esc(t("views_lbl"))}</span></div>`
                      )
                      .join("")}</div>`
                  : none
              }
            </div>
          </div>`
        : `<div class="empty-state">${esc(t("an_no_data"))}</div>`;
    } else if (ui.admTab === "equipment") {
      bodyHtml = `<div id="equipment-admin-root"></div>`;
    } else if (ui.admTab === "verifications") {
      const vers = s.adminVerifications;
      bodyHtml = `
        <div class="card card-pad">
          <div class="between" style="margin-bottom:14px">
            <div>
              <h2 style="margin:0;font-size:1.15rem">${esc(t("ver_queue_title"))}</h2>
              <p class="muted" style="margin:2px 0 0">${esc(t("ver_queue_sub"))}</p>
            </div>
          </div>
          ${
            vers.length
              ? `<div class="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>${esc(t("col_requester"))}</th>
                        <th>${esc(t("ver_doc_type"))}</th>
                        <th>${esc(t("col_status"))}</th>
                        <th>${esc(t("col_actions"))}</th>
                      </tr>
                    </thead>
                    <tbody>
                      ${vers
                        .map((v) => {
                          const docHref = (v.docUrl || "").startsWith("/") && window.ArogyaAPI ? window.ArogyaAPI.base + v.docUrl : v.docUrl || "#";
                          const cls = v.status === "APPROVED" ? "badge-green" : v.status === "REJECTED" ? "badge-red" : "badge-amber";
                          return `
                            <tr>
                              <td>
                                <strong>${esc(v.userName || "")}</strong>
                                <div class="muted">${esc(v.userCode || "")} &bull; ${esc(v.userEmail || "")}</div>
                                ${v.userVerified ? `<span class="badge badge-green">${esc(t("verified_donor"))}</span>` : ""}
                              </td>
                              <td>
                                <strong>${esc(t("ver_type_" + v.docType))}</strong>
                                <div class="muted" style="font-size:0.78rem">${fmtDate(v.createdAt)}</div>
                                ${v.note ? `<div class="muted" style="font-size:0.78rem">${esc(t("ver_user_note", { note: v.note }))}</div>` : ""}
                                <a class="btn btn-sm btn-secondary" style="margin-top:5px" href="${esc(docHref)}" target="_blank" rel="noopener">${esc(t("ver_open_doc"))}</a>
                              </td>
                              <td>
                                <span class="badge ${cls}">${esc(v.status)}</span>
                                ${v.adminNotes ? `<div class="muted" style="font-size:0.76rem;margin-top:4px">${esc(v.adminNotes)}</div>` : ""}
                              </td>
                              <td>
                                ${
                                  v.status === "PENDING"
                                    ? `<div class="row">
                                         <button class="btn btn-sm btn-success" data-ver-approve="${esc(v.id)}">${esc(t("ver_approve_btn"))}</button>
                                         <button class="btn btn-sm btn-danger-outline" data-ver-reject="${esc(v.id)}">${esc(t("ver_reject_btn"))}</button>
                                       </div>`
                                    : `<span class="muted">${v.reviewedAt ? fmtDate(v.reviewedAt) : ""}</span>`
                                }
                              </td>
                            </tr>`;
                        })
                        .join("")}
                    </tbody>
                  </table>
                </div>`
              : `<div class="empty-state">${esc(t("ver_empty"))}</div>`
          }
        </div>`;
    }

    return `
      <div class="portal-header">
        <div>
          <h1>${esc(t("adm_title"))}</h1>
          <p>${esc(t("signed_in_as"))} <strong>${esc(user.name)}</strong> (${esc(user.userId)}) &mdash; ${esc(t("adm_sub"))}</p>
        </div>
        <span class="badge badge-purple">ROLE: ADMIN</span>
      </div>

      <div class="kpi-grid">
        <div class="kpi-card purple">
          <div class="kpi-label">${esc(t("kpi_reg_users"))}</div>
          <div class="kpi-value">${s.users.length}</div>
          <div class="kpi-sub">${esc(t("verified_accounts_sub", { n: s.users.filter((u) => u.isVerified).length }))}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">${esc(t("kpi_active_listings"))}</div>
          <div class="kpi-value">${activeListings.length}</div>
          <div class="kpi-sub">${esc(t("across_cats_sub", { n: s.categories.length }))}</div>
        </div>
        <div class="kpi-card amber">
          <div class="kpi-label">${esc(t("kpi_pending_mod"))}</div>
          <div class="kpi-value">${pendingListings.length}</div>
          <div class="kpi-sub">${esc(t("rejected_items_sub", { n: rejectedListings.length }))}</div>
        </div>
        <div class="kpi-card rose">
          <div class="kpi-label">${esc(t("kpi_open_reports"))}</div>
          <div class="kpi-value">${openReports.length}</div>
          <div class="kpi-sub">${esc(t("completed_handovers_sub", { n: completedExchanges }))}</div>
        </div>
      </div>

      <div class="subtabs">
        <button class="subtab ${ui.admTab === "overview" ? "active" : ""}" data-adm-tab="overview">${esc(t("tab_overview"))}</button>
        <button class="subtab ${ui.admTab === "moderation" ? "active" : ""}" data-adm-tab="moderation">
          ${esc(t("tab_mod_queue"))} ${pendingListings.length > 0 ? `<span class="badge-count">${pendingListings.length}</span>` : ""}
        </button>
        <button class="subtab ${ui.admTab === "users" ? "active" : ""}" data-adm-tab="users">${esc(t("tab_users"))} <span class="pill-num">${s.users.length}</span></button>
        <button class="subtab ${ui.admTab === "categories" ? "active" : ""}" data-adm-tab="categories">${esc(t("tab_categories"))} <span class="pill-num">${s.categories.length}</span></button>
        <button class="subtab ${ui.admTab === "reports" ? "active" : ""}" data-adm-tab="reports">
          ${esc(t("tab_reports"))} ${openReports.length > 0 ? `<span class="badge-count">${openReports.length}</span>` : ""}
        </button>
        <button class="subtab ${ui.admTab === "equipment" ? "active" : ""}" data-adm-tab="equipment">Equipment Safety</button>
        <button class="subtab ${ui.admTab === "verifications" ? "active" : ""}" data-adm-tab="verifications">
          ${esc(t("tab_verifications"))} ${pendingVerCount > 0 ? `<span class="badge-count">${pendingVerCount}</span>` : ""}
        </button>
        <button class="subtab ${ui.admTab === "analytics" ? "active" : ""}" data-adm-tab="analytics">${esc(t("tab_analytics"))}</button>
      </div>

      <div class="adm-guide" role="note">
        <span class="adm-guide-icon" aria-hidden="true">i</span>
        <div>
          <strong>${esc(t("adm_guide_label"))}</strong>
          <p>${esc(t("adm_guide_" + ui.admTab))}</p>
        </div>
      </div>

      ${bodyHtml}
    `;
  }

  // ---- Shared Messaging View (Participant-Only Threads) ----
  function renderMessagesView(userId) {
    const s = Store.getState();
    const myConvs = s.conversations.filter((c) => c.participantA === userId || c.participantB === userId);
    if (!myConvs.length) {
      return `<div class="empty-state">${esc(t("empty_chats"))}</div>`;
    }
    if (!ui.activeChatId || !myConvs.some((c) => c.id === ui.activeChatId)) {
      ui.activeChatId = myConvs[0].id;
    }
    const activeConv = myConvs.find((c) => c.id === ui.activeChatId);
    const activeMessages = s.messages.filter((m) => m.conversationId === activeConv.id);
    const otherId = activeConv.participantA === userId ? activeConv.participantB : activeConv.participantA;
    const otherUser = Store.findUser(otherId);
    const activeListing = Store.findListing(activeConv.listingId);

    return `
      <div class="chat-layout">
        <div class="chat-list">
          ${myConvs
            .map((c) => {
              const oth = Store.findUser(c.participantA === userId ? c.participantB : c.participantA);
              const lst = Store.findListing(c.listingId);
              const unread = s.messages.filter((m) => m.conversationId === c.id && m.senderId !== userId && !m.isRead).length;
              return `
                <button class="chat-thread-item ${c.id === activeConv.id ? "active" : ""}" data-chat-id="${esc(c.id)}">
                  <div class="between">
                    <strong>${esc(oth ? oth.name : "")}</strong>
                    ${unread > 0 ? `<span class="badge-count">${unread}</span>` : ""}
                  </div>
                  <div class="muted" style="font-size:0.78rem">${esc(lst ? I18n.tListingTitle(lst) : "")}</div>
                </button>`;
            })
            .join("")}
        </div>

        <div class="chat-box">
          <div class="chat-header">
            <div>
              <strong>${esc(otherUser ? otherUser.name : "")}</strong>
              <div class="muted" style="font-size:0.78rem">${esc(activeListing ? I18n.tListingTitle(activeListing) : "")}</div>
              <div class="row" style="gap:5px;margin-top:3px">${userTypeBadge(otherUser)}${ratingBadge(otherUser)}</div>
            </div>
            <button class="btn btn-sm btn-danger-outline" type="button" data-report-chat="${esc(activeConv.id)}">${esc(t("report_user"))}</button>
          </div>
          <div class="chat-messages">
            ${activeMessages
              .map(
                (m) => `
                <div class="msg-bubble ${m.senderId === userId ? "mine" : ""}">
                  <div>${esc(m.content)}</div>
                  <div class="msg-meta">${fmtDate(m.createdAt)} ${m.senderId === userId ? (m.isRead ? "• " + esc(t("read_lbl")) : "• " + esc(t("sent_lbl"))) : ""}</div>
                </div>`
              )
              .join("")}
          </div>
          <form class="chat-compose" id="chat-form">
            <input id="chat-input" class="input" type="text" placeholder="${esc(t("chat_ph"))}" required />
            <button class="btn btn-primary" type="submit">${esc(t("send_btn"))}</button>
          </form>
        </div>
      </div>
    `;
  }

  // ---- Modals (Detail / Report / Reject / Resolve Report) ----
  function renderModal() {
    if (!ui.modal) return "";
    const user = currentUser();

    if (ui.modal.type === "alert") {
      return `
        <div class="modal-backdrop" id="modal-backdrop">
          <div class="modal modal-alert" role="alertdialog" aria-modal="true">
            <div class="modal-header">
              <strong>${esc(ui.modal.title || "Invalid equipment")}</strong>
            </div>
            <div class="modal-body stack">
              <div class="modal-alert-icon">!</div>
              <p class="modal-alert-msg">${esc(ui.modal.message || "")}</p>
              <div class="row" style="justify-content:flex-end">
                <button class="btn btn-primary" type="button" id="modal-close-2">${esc(t("close_btn"))}</button>
              </div>
            </div>
          </div>
        </div>`;
    }

    if (ui.modal.type === "detail") {
      const l = Store.findListing(ui.modal.id);
      if (!l) return "";
      const seller = Store.findUser(l.sellerId);
      const cat = Store.findCategory(l.categoryId);
      const imgs = l.images || [];
      const activeIdx = Math.min(ui.modal.imgIndex || 0, Math.max(0, imgs.length - 1));

      return `
        <div class="modal-backdrop" id="modal-backdrop">
          <div class="modal" role="dialog" aria-modal="true">
            <div class="modal-header">
              <strong>${esc(I18n.tListingTitle(l))}</strong>
              <button class="btn btn-sm btn-secondary" id="modal-close">${esc(t("close_btn"))}</button>
            </div>
            <div class="modal-body stack">
              ${
                imgs.length
                  ? `<div>
                      <img class="gallery-main" src="${esc(imgs[activeIdx].imageUrl)}" alt="${esc(I18n.tListingTitle(l))}" />
                      ${
                        imgs.length > 1
                          ? `<div class="gallery-thumbs">
                              ${imgs.map((im, i) => `<img src="${esc(im.imageUrl)}" class="${i === activeIdx ? "active" : ""}" data-modal-thumb="${i}" alt="Thumb ${i + 1}" />`).join("")}
                             </div>`
                          : ""
                      }
                    </div>`
                  : ""
              }

              <div class="between">
                <div class="row">
                  <span class="badge badge-teal">${esc(cat ? I18n.tCat(cat) : "")}</span>
                  <span class="badge badge-slate">${esc(I18n.tCond(l.condition))}</span>
                  <span class="badge ${l.isFree ? "badge-green" : "badge-blue"}">${l.isFree ? esc(t("free_donation")) : "₹" + l.price}</span>
                </div>
                <span class="muted">${l.views} ${esc(t("views_lbl"))} &bull; ${esc(t("qty_lbl"))} ${l.quantity}</span>
              </div>

              <p style="margin:0">${esc(l.description)}</p>

              <div class="card card-pad" style="background:var(--surface-alt)">
                <div class="between">
                  <div>
                    <strong>${esc(t("donor_lbl"))}: ${esc(seller ? seller.name : "")}</strong> (${esc(seller ? seller.userId : "")})
                    <div class="muted">${esc(l.city)}, ${esc(l.state)} &bull; ${esc(I18n.tHandover(l.pickupOrDelivery))}</div>
                  </div>
                  <div class="row">
                    ${userTypeBadge(seller)}
                    ${seller && seller.isVerified ? `<span class="badge badge-green">${esc(t("verified_donor"))}</span>` : ""}
                    ${ratingBadge(seller)}
                  </div>
                </div>
              </div>

              <div id="equipment-listing-slot" data-listing-id="${esc(l.id)}"></div>

              <div class="banner banner-warning" style="margin:0">
                <div>${esc(t("suitability_notice"))}</div>
              </div>

              <div class="row">
                <button class="btn btn-secondary btn-sm" type="button" data-share-listing="${esc(l.id)}">${esc(t("share_listing"))}</button>
                <a class="btn btn-secondary btn-sm" target="_blank" rel="noopener" href="https://wa.me/?text=${encodeURIComponent((I18n.tListingTitle(l) || "") + " - ArogyaX " + window.location.origin + "/recipient.html?listing=" + l.id)}">WhatsApp</a>
              </div>

              <form id="request-form" class="stack">
                <label style="font-weight:600;font-size:0.86rem">${esc(t("req_from"))} ${esc(seller ? seller.name : "")}</label>
                <textarea id="req-msg" class="textarea" rows="2" placeholder="${esc(t("req_ph"))}"></textarea>
                <div class="between">
                  <button class="btn btn-danger-outline btn-sm" type="button" data-open-report="${esc(l.id)}">${esc(t("report_listing"))}</button>
                  ${
                    user
                      ? `<button class="btn btn-primary" type="submit">${esc(t("submit_request"))} (${esc(user.name)})</button>`
                      : `<a class="btn btn-primary" href="${esc(I18n.withLangParam("login.html?portal=recipient"))}">${esc(t("sign_in_request"))}</a>`
                  }
                </div>
              </form>
            </div>
          </div>
        </div>
      `;
    }

    if (ui.modal.type === "report") {
      const l = Store.findListing(ui.modal.id);
      return `
        <div class="modal-backdrop" id="modal-backdrop">
          <div class="modal" style="max-width:520px">
            <div class="modal-header">
              <strong>${esc(t("report_listing"))}</strong>
              <button class="btn btn-sm btn-secondary" id="modal-close">${esc(t("close_btn"))}</button>
            </div>
            <form id="report-form" class="modal-body stack">
              <div class="muted">${esc(t("reporting_lbl"))}: <strong>${esc(l ? I18n.tListingTitle(l) : "")}</strong></div>
              ${ui.modal.reportedName ? `<div class="muted">${esc(t("report_user_lbl", { name: ui.modal.reportedName }))}</div>` : ""}
              <div>
                <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("reason_lbl"))}</label>
                <select id="rep-reason" class="select">
                  <option value="PROHIBITED_MEDICINE">Prohibited Medicine / Consumable (Drugs &amp; Cosmetics Act, 1940)</option>
                  <option value="UNSAFE_EQUIPMENT">Unsafe or Damaged Medical Equipment</option>
                  <option value="MISLEADING_INFO">Misleading Condition / Pricing</option>
                  <option value="SPAM_OR_FRAUD">Spam or Suspicious Account</option>
                  <option value="USER_CONDUCT">${esc(t("reason_user_conduct"))}</option>
                </select>
              </div>
              <div>
                <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("desc_lbl"))}</label>
                <textarea id="rep-desc" class="textarea" rows="3" required></textarea>
              </div>
              <div class="between">
                <button class="btn btn-secondary" type="button" id="modal-close-2">${esc(t("cancel_btn"))}</button>
                <button class="btn btn-danger" type="submit">${esc(t("submit_report"))}</button>
              </div>
            </form>
          </div>
        </div>
      `;
    }

    if (ui.modal.type === "reject") {
      const l = Store.findListing(ui.modal.id);
      return `
        <div class="modal-backdrop" id="modal-backdrop">
          <div class="modal" style="max-width:520px">
            <div class="modal-header">
              <strong>${esc(t("reject_listing"))}</strong>
              <button class="btn btn-sm btn-secondary" id="modal-close">${esc(t("close_btn"))}</button>
            </div>
            <form id="reject-form" class="modal-body stack">
              <div class="muted">${esc(t("col_listing"))}: <strong>${esc(l ? I18n.tListingTitle(l) : "")}</strong></div>
              <div>
                <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("rej_reason_lbl"))}</label>
                <textarea id="rej-reason" class="textarea" rows="3" required></textarea>
              </div>
              <div class="between">
                <button class="btn btn-secondary" type="button" id="modal-close-2">${esc(t("cancel_btn"))}</button>
                <button class="btn btn-danger" type="submit">${esc(t("confirm_reject"))}</button>
              </div>
            </form>
          </div>
        </div>
      `;
    }

    if (ui.modal.type === "resolve") {
      return `
        <div class="modal-backdrop" id="modal-backdrop">
          <div class="modal" style="max-width:520px">
            <div class="modal-header">
              <strong>${esc(t("resolve_report"))}</strong>
              <button class="btn btn-sm btn-secondary" id="modal-close">${esc(t("close_btn"))}</button>
            </div>
            <form id="resolve-form" class="modal-body stack">
              <div>
                <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("action_log_lbl"))}</label>
                <textarea id="res-action" class="textarea" rows="3" required></textarea>
              </div>
              <label class="checkbox-row">
                <input id="res-reject-listing" type="checkbox" />
                <span>${esc(t("also_reject_lbl"))}</span>
              </label>
              <div class="between">
                <button class="btn btn-secondary" type="button" id="modal-close-2">${esc(t("cancel_btn"))}</button>
                <button class="btn btn-primary" type="submit">${esc(t("log_resolution"))}</button>
              </div>
            </form>
          </div>
        </div>
      `;
    }

    if (ui.modal.type === "review") {
      return `
        <div class="modal-backdrop" id="modal-backdrop">
          <div class="modal" style="max-width:480px">
            <div class="modal-header">
              <strong>${esc(t("review_title"))}</strong>
              <button class="btn btn-sm btn-secondary" id="modal-close">${esc(t("close_btn"))}</button>
            </div>
            <form id="review-form" class="modal-body stack">
              <div class="muted">${esc(t("review_about", { name: ui.modal.revieweeName || "" }))}</div>
              <div>
                <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("review_rating_lbl"))}</label>
                <select id="rev-rating" class="select">
                  ${[5, 4, 3, 2, 1].map((n) => `<option value="${n}">${"\u2605".repeat(n)}${"\u2606".repeat(5 - n)} (${n}/5)</option>`).join("")}
                </select>
              </div>
              <div>
                <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("review_comment_lbl"))}</label>
                <textarea id="rev-comment" class="textarea" rows="3" maxlength="500"></textarea>
              </div>
              <div class="between">
                <button class="btn btn-secondary" type="button" id="modal-close-2">${esc(t("cancel_btn"))}</button>
                <button class="btn btn-primary" type="submit">${esc(t("review_submit"))}</button>
              </div>
            </form>
          </div>
        </div>`;
    }

    if (ui.modal.type === "save-search") {
      return `
        <div class="modal-backdrop" id="modal-backdrop">
          <div class="modal" style="max-width:480px">
            <div class="modal-header">
              <strong>${esc(t("save_search_title"))}</strong>
              <button class="btn btn-sm btn-secondary" id="modal-close">${esc(t("close_btn"))}</button>
            </div>
            <form id="save-search-form" class="modal-body stack">
              <div class="muted" style="font-size:0.84rem">${esc(t("save_search_hint"))}</div>
              <div>
                <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("save_search_lbl"))}</label>
                <input id="save-search-name" class="input" type="text" maxlength="120" placeholder="${esc(t("save_search_ph"))}" value="${esc(ui.modal.defaultName || "")}" required />
              </div>
              <div class="between">
                <button class="btn btn-secondary" type="button" id="modal-close-2">${esc(t("cancel_btn"))}</button>
                <button class="btn btn-primary" type="submit">${esc(t("save_search_submit"))}</button>
              </div>
            </form>
          </div>
        </div>`;
    }

    if (ui.modal.type === "bulk-reject") {
      return `
        <div class="modal-backdrop" id="modal-backdrop">
          <div class="modal" style="max-width:520px">
            <div class="modal-header">
              <strong>${esc(t("mod_bulk_reject_title"))}</strong>
              <button class="btn btn-sm btn-secondary" id="modal-close">${esc(t("close_btn"))}</button>
            </div>
            <form id="bulk-reject-form" class="modal-body stack">
              <div class="muted">${esc(t("mod_bulk_selected", { n: (ui.admSelected || []).length }))}</div>
              <div>
                <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("mod_bulk_reason_lbl"))}</label>
                <textarea id="bulk-reject-reason" class="textarea" rows="3" required></textarea>
              </div>
              <div class="between">
                <button class="btn btn-secondary" type="button" id="modal-close-2">${esc(t("cancel_btn"))}</button>
                <button class="btn btn-danger" type="submit">${esc(t("mod_bulk_confirm"))}</button>
              </div>
            </form>
          </div>
        </div>`;
    }

    if (ui.modal.type === "ver-reject") {
      return `
        <div class="modal-backdrop" id="modal-backdrop">
          <div class="modal" style="max-width:520px">
            <div class="modal-header">
              <strong>${esc(t("ver_reject_title"))}</strong>
              <button class="btn btn-sm btn-secondary" id="modal-close">${esc(t("close_btn"))}</button>
            </div>
            <form id="ver-reject-form" class="modal-body stack">
              <div>
                <label style="display:block;font-weight:600;font-size:0.85rem;margin-bottom:5px">${esc(t("ver_reject_reason_lbl"))}</label>
                <textarea id="ver-reject-reason" class="textarea" rows="3" required></textarea>
              </div>
              <div class="between">
                <button class="btn btn-secondary" type="button" id="modal-close-2">${esc(t("cancel_btn"))}</button>
                <button class="btn btn-danger" type="submit">${esc(t("ver_reject_confirm"))}</button>
              </div>
            </form>
          </div>
        </div>`;
    }

    return "";
  }

  // ---- Main Render & Event Wiring ----
  function render() {
    const root = document.getElementById("app");
    if (!root) return;

    const active = document.activeElement;
    const activeId = active && active.id ? active.id : null;
    const selStart = active && typeof active.selectionStart === "number" ? active.selectionStart : null;
    const selEnd = active && typeof active.selectionEnd === "number" ? active.selectionEnd : null;

    let portalHtml = "";
    if (ui.role === "recipient") portalHtml = renderRecipientPortal();
    else if (ui.role === "seller") portalHtml = renderSellerPortal();
    else portalHtml = renderAdminPortal();

    root.innerHTML = `
      <a class="skip-link" href="#portal-main">${esc(t("skip_to_content"))}</a>
      ${renderTopbar()}
      <main class="container" id="portal-main" data-role="${esc(ui.role)}">${portalHtml}</main>
      <footer class="footer">
        <span><strong>${esc(t("footer_left"))}</strong></span>
        <span>${esc(t("footer_right"))}</span>
      </footer>
      ${renderModal()}
    `;

    bindEvents();
    if (window.ArogyaAI && typeof window.ArogyaAI.onRender === "function") window.ArogyaAI.onRender();
    if (window.ArogyaEquipment && typeof window.ArogyaEquipment.onRender === "function") window.ArogyaEquipment.onRender();

    if (activeId) {
      const nextActive = document.getElementById(activeId);
      if (nextActive && typeof nextActive.focus === "function") {
        nextActive.focus();
        if (selStart !== null && typeof nextActive.setSelectionRange === "function") {
          try {
            nextActive.setSelectionRange(selStart, selEnd);
          } catch {
            // Ignore input types that do not support selection ranges
          }
        }
      }
    }
  }

  function bindEvents() {
    document.querySelectorAll("[data-set-lang]").forEach((btn) => {
      btn.addEventListener("click", () => I18n.setLang(btn.dataset.setLang));
    });

    const themeBtn = document.getElementById("theme-toggle");
    if (themeBtn) {
      themeBtn.addEventListener("click", () => {
        const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
        if (next === "dark") document.documentElement.setAttribute("data-theme", "dark");
        else document.documentElement.removeAttribute("data-theme");
        try { localStorage.setItem("arogyax_theme_v1", next); } catch {}
        render();
      });
    }

    const a11yBtn = document.getElementById("a11y-toggle");
    if (a11yBtn) {
      a11yBtn.addEventListener("click", () => {
        ui.a11yOpen = !ui.a11yOpen;
        ui.notifOpen = false;
        render();
      });
    }
    document.querySelectorAll("[data-text-scale]").forEach((b) =>
      b.addEventListener("click", () => {
        const cur = Number(readA11y().scale) || 1;
        const mode = b.dataset.textScale;
        const next =
          mode === "up"
            ? Math.min(1.25, Math.round((cur + 0.0625) * 10000) / 10000)
            : mode === "down"
            ? Math.max(0.9, Math.round((cur - 0.0625) * 10000) / 10000)
            : 1;
        saveA11y({ scale: next });
        render();
      })
    );
    const contrastEl = document.getElementById("contrast-toggle");
    if (contrastEl) {
      contrastEl.addEventListener("change", (e) => {
        saveA11y({ contrast: e.target.checked });
        render();
      });
    }

    const filtersToggle = document.getElementById("filters-toggle");
    if (filtersToggle) {
      filtersToggle.addEventListener("click", () => {
        ui.filtersOpen = !ui.filtersOpen;
        render();
      });
    }

    const logoutBtn = document.getElementById("logout-btn");
    if (logoutBtn) {
      logoutBtn.addEventListener("click", async () => {
        await Store.logoutUser();
        window.location.href = I18n.withLangParam("login.html");
      });
    }

    // Settings tab (gear icon in the top bar)
    const settingsOpen = document.getElementById("settings-open");
    if (settingsOpen) {
      settingsOpen.addEventListener("click", () => {
        if (ui.role === "seller") ui.selTab = "settings";
        else ui.recTab = "settings";
        render();
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    }
    const settingsAvatar = document.getElementById("settings-avatar-file");
    if (settingsAvatar) {
      settingsAvatar.addEventListener("change", async (e) => {
        const file = e.target.files && e.target.files[0];
        if (!file) return;
        const res = await Store.uploadAvatar(file);
        if (!res.ok) toast(res.error || "Photo upload failed.", "error");
        else toast("Profile photo updated.");
      });
    }
    const settingsPrefs = document.getElementById("settings-prefs-open");
    if (settingsPrefs) {
      settingsPrefs.addEventListener("click", () => {
        if (window.ArogyaAI && typeof window.ArogyaAI.openPreferences === "function") window.ArogyaAI.openPreferences();
      });
    }
    const settingsTheme = document.getElementById("settings-theme-toggle");
    if (settingsTheme) {
      settingsTheme.addEventListener("click", () => {
        const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
        if (next === "dark") document.documentElement.setAttribute("data-theme", "dark");
        else document.documentElement.removeAttribute("data-theme");
        try { localStorage.setItem("arogyax_theme_v1", next); } catch {}
        render();
      });
    }
    const settingsProfile = document.getElementById("settings-profile-form");
    if (settingsProfile) {
      settingsProfile.addEventListener("submit", async (e) => {
        e.preventDefault();
        const val = (id) => { const el = document.getElementById(id); return el ? el.value : ""; };
        const res = await Store.updateProfile({
          name: val("settings-name"),
          mobile: val("settings-mobile"),
          city: val("settings-city"),
          state: val("settings-state"),
          pincode: val("settings-pincode"),
          address: val("settings-address"),
          organisationName: val("settings-org")
        });
        if (!res.ok) toast(res.error || "Could not save profile.", "error");
        else toast("Profile information saved.");
      });
    }
    const settingsPassword = document.getElementById("settings-password-form");
    if (settingsPassword) {
      settingsPassword.addEventListener("submit", async (e) => {
        e.preventDefault();
        const msg = document.getElementById("settings-password-msg");
        const current = document.getElementById("settings-current-password").value;
        const next = document.getElementById("settings-new-password").value;
        const confirm = document.getElementById("settings-confirm-password").value;
        if (next !== confirm) {
          if (msg) msg.textContent = "New password and confirm password do not match.";
          return;
        }
        const res = await Store.changePassword(current, next);
        if (!res.ok) {
          if (msg) msg.textContent = res.error || "Could not update password.";
        } else {
          settingsPassword.reset();
          if (msg) msg.textContent = "Password updated ✓";
          toast("Password updated.");
        }
      });
    }

    // Notifications popover
    const notifToggle = document.getElementById("notif-toggle");
    if (notifToggle) {
      notifToggle.addEventListener("click", () => {
        ui.notifOpen = !ui.notifOpen;
        ui.a11yOpen = false;
        render();
      });
    }
    const markAll = document.getElementById("mark-all-notifs");
    if (markAll) {
      markAll.addEventListener("click", () => Store.markAllNotificationsRead(currentUser().id));
    }
    document.querySelectorAll("[data-notif-id]").forEach((el) => {
      el.addEventListener("click", () => Store.markNotificationRead(el.dataset.notifId));
    });

    // Recipient tabs & filters
    document.querySelectorAll("[data-rec-tab]").forEach((b) =>
      b.addEventListener("click", () => {
        ui.recTab = b.dataset.recTab;
        render();
      })
    );
    const bindFilter = (id, key, isNumOrBool) => {
      const el = document.getElementById(id);
      if (!el) return;
      const evt = el.type === "search" || el.type === "number" ? "input" : "change";
      el.addEventListener(evt, (e) => {
        ui.filters[key] = isNumOrBool === "bool" ? e.target.checked : e.target.value;
        if (key === "state") {
          const allowed = (window.INDIA_LOCATIONS && window.INDIA_LOCATIONS[ui.filters.state]) || [];
          if (ui.filters.state && !allowed.includes(ui.filters.city)) {
            ui.filters.city = "";
          }
        }
        ui.filters.page = 1;
        render();
      });
    };
    bindFilter("f-q", "q");
    bindFilter("f-cat", "categoryId");
    bindFilter("f-state", "state");
    bindFilter("f-city", "city");
    bindFilter("f-pricing", "pricing");
    bindFilter("f-min", "minPrice");
    bindFilter("f-max", "maxPrice");
    bindFilter("f-cond", "condition");
    bindFilter("f-verified", "verifiedOnly", "bool");
    bindFilter("f-dist", "distanceKm");
    bindFilter("f-sort", "sort");

    const clearFilters = document.getElementById("clear-filters");
    if (clearFilters) {
      clearFilters.addEventListener("click", () => {
        ui.filters = {
          q: "", categoryId: "", state: "", city: "", minPrice: "", maxPrice: "",
          pricing: "all", condition: "", verifiedOnly: false, distanceKm: "", sort: "newest", page: 1, pageSize: 12
        };
        render();
      });
    }

    const saveSearchBtn = document.getElementById("save-search-btn");
    if (saveSearchBtn) {
      saveSearchBtn.addEventListener("click", () => {
        const u = currentUser();
        if (!u) {
          toast("Please sign in to save a search.", "warn");
          return;
        }
        const f = ui.filters;
        const snapshot = {
          q: f.q, categoryId: f.categoryId, state: f.state, city: f.city, pricing: f.pricing,
          minPrice: f.minPrice, maxPrice: f.maxPrice, condition: f.condition, verifiedOnly: f.verifiedOnly
        };
        const hasAny = Object.values(snapshot).some((v) => v !== "" && v !== "all" && v !== false && v != null);
        if (!hasAny) {
          toast("Set at least one filter before saving the search.", "warn");
          return;
        }
        ui.modal = { type: "save-search", snapshot, defaultName: "" };
        render();
      });
    }
    document.querySelectorAll("[data-apply-search]").forEach((b) =>
      b.addEventListener("click", () => {
        const sr = Store.getState().savedSearches.find((x) => x.id === b.dataset.applySearch);
        if (!sr) return;
        ui.filters = Object.assign(
          { q: "", categoryId: "", state: "", city: "", minPrice: "", maxPrice: "", pricing: "all", condition: "", verifiedOnly: false, distanceKm: "", sort: "newest", page: 1, pageSize: 12 },
          sr.filters || {}
        );
        if (!ui.filters.pricing) ui.filters.pricing = "all";
        if (ui.filters.pricing !== "all" && ui.filters.pricing !== "free" && ui.filters.pricing !== "paid") ui.filters.pricing = "all";
        ui.recTab = "browse";
        render();
      })
    );
    document.querySelectorAll("[data-del-search]").forEach((b) =>
      b.addEventListener("click", async () => {
        const res = await Store.deleteSavedSearch(b.dataset.delSearch);
        if (!res.ok) toast(res.error, "error");
        else toast("Saved search removed.");
      })
    );
    document.querySelectorAll("[data-page]").forEach((b) =>
      b.addEventListener("click", () => {
        ui.filters.page = Number(b.dataset.page);
        render();
      })
    );

    // Wishlist & Listing details
    document.querySelectorAll("[data-wishlist]").forEach((b) =>
      b.addEventListener("click", async () => {
        const u = currentUser();
        if (!u) {
          toast("Please sign in on the Login page to save items to your wishlist.", "warn");
          return;
        }
        const added = await Store.toggleWishlist(u.id, b.dataset.wishlist);
        toast(added ? "Saved to your wishlist." : "Removed from wishlist.");
      })
    );
    document.querySelectorAll("[data-open-listing]").forEach((b) =>
      b.addEventListener("click", () => {
        Store.incrementListingView(b.dataset.openListing);
        ui.modal = { type: "detail", id: b.dataset.openListing, imgIndex: 0 };
        render();
      })
    );

    // Request transitions (both Recipient and Seller)
    document.querySelectorAll("[data-req-action]").forEach((b) =>
      b.addEventListener("click", async () => {
        const res = await Store.transitionRequest(b.dataset.reqId, currentUser().id, b.dataset.reqAction);
        if (!res.ok) toast(res.error, "error");
        else toast(`Request updated to ${b.dataset.reqAction}.`);
      })
    );

    // Handover confirmation & reviews
    document.querySelectorAll("[data-start-handover]").forEach((b) =>
      b.addEventListener("click", async () => {
        const res = await Store.startHandover(b.dataset.startHandover);
        if (!res.ok) toast(res.error, "error");
        else toast("Handover started. Share the code with the other side.");
      })
    );
    document.querySelectorAll("[data-confirm-handover]").forEach((b) =>
      b.addEventListener("click", async () => {
        const res = await Store.confirmHandover(b.dataset.confirmHandover, b.dataset.handoverCode);
        if (!res.ok) toast(res.error, "error");
        else toast(res.completed ? "Handover completed by both sides!" : "Handover confirmed. Waiting for the other side.");
      })
    );
    document.querySelectorAll("[data-cancel-handover]").forEach((b) =>
      b.addEventListener("click", async () => {
        const res = await Store.cancelHandover(b.dataset.cancelHandover);
        if (!res.ok) toast(res.error, "error");
        else toast("Handover cancelled.");
      })
    );
    document.querySelectorAll("[data-review-request]").forEach((b) =>
      b.addEventListener("click", () => {
        ui.modal = { type: "review", id: b.dataset.reviewRequest, revieweeName: b.dataset.reviewName || "" };
        render();
      })
    );

    document.querySelectorAll("[data-open-chat-listing]").forEach((b) =>
      b.addEventListener("click", async () => {
        const conv = await Store.ensureConversation(b.dataset.openChatListing, currentUser().id, b.dataset.openChatOther);
        if (!conv) {
          toast("Messaging opens after your equipment request is accepted.", "warn");
          return;
        }
        ui.activeChatId = conv.id;
        if (ui.role === "recipient") ui.recTab = "messages";
        if (ui.role === "seller") ui.selTab = "messages";
        Store.markConversationRead(conv.id, currentUser().id);
        render();
      })
    );

    // Chat thread switching & sending
    document.querySelectorAll("[data-chat-id]").forEach((b) =>
      b.addEventListener("click", () => {
        ui.activeChatId = b.dataset.chatId;
        Store.markConversationRead(ui.activeChatId, currentUser().id);
        render();
      })
    );
    document.querySelectorAll("[data-report-chat]").forEach((b) =>
      b.addEventListener("click", () => {
        const conv = Store.getState().conversations.find((c) => c.id === b.dataset.reportChat);
        const u = currentUser();
        if (!conv || !u) return;
        const otherId = conv.participantA === u.id ? conv.participantB : conv.participantA;
        const other = Store.findUser(otherId);
        ui.modal = { type: "report", id: conv.listingId, reportedUserId: otherId, reportedName: other ? other.name : "" };
        render();
      })
    );
    const chatForm = document.getElementById("chat-form");
    if (chatForm) {
      chatForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const input = document.getElementById("chat-input");
        const res = await Store.sendMessage(ui.activeChatId, currentUser().id, input.value);
        if (!res.ok) toast(res.error, "error");
      });
    }

    // Seller tabs & actions
    document.querySelectorAll("[data-sel-tab]").forEach((b) =>
      b.addEventListener("click", () => {
        ui.selTab = b.dataset.selTab;
        render();
      })
    );
    const selFilter = document.getElementById("sel-status-filter");
    if (selFilter) {
      selFilter.addEventListener("change", (e) => {
        ui.selStatusFilter = e.target.value;
        render();
      });
    }
    ["start-new-listing", "quick-post-btn"].forEach((id) => {
      const btn = document.getElementById(id);
      if (btn) {
        btn.addEventListener("click", () => {
          const u = currentUser();
          ui.wizard = createEmptyWizard();
          ui.wizard.city = u.city;
          ui.wizard.state = u.state;
          ui.selTab = "wizard";
          render();
        });
      }
    });
    document.querySelectorAll("[data-edit-listing]").forEach((b) =>
      b.addEventListener("click", () => {
        const lst = Store.findListing(b.dataset.editListing);
        if (lst) {
          ui.wizard = createEmptyWizard(lst);
          ui.selTab = "wizard";
          render();
        }
      })
    );
    document.querySelectorAll("[data-donor-status]").forEach((sel) =>
      sel.addEventListener("change", async (e) => {
        const res = await Store.sellerUpdateListingStatus(currentUser().id, sel.dataset.donorStatus, e.target.value);
        if (!res.ok) toast(res.error, "error");
        else toast(`Listing status changed to ${e.target.value}.`);
      })
    );

    // Seller verification upload
    const verForm = document.getElementById("verification-form");
    if (verForm) {
      verForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const docType = document.getElementById("ver-doctype").value;
        const note = document.getElementById("ver-note").value;
        const fileInput = document.getElementById("ver-file");
        const file = fileInput.files && fileInput.files[0];
        if (!file) {
          toast("Please choose a document file.", "warn");
          return;
        }
        if (file.size > 5 * 1024 * 1024) {
          toast("Document must be 5 MB or smaller.", "error");
          return;
        }
        const res = await Store.submitVerification(docType, note, file);
        if (!res.ok) toast(res.error, "error");
        else toast("Verification request submitted for admin review.");
      });
    }

    // Seller 4-Step Wizard bindings
    bindWizardEvents();

    // Admin tabs & actions
    document.querySelectorAll("[data-adm-tab]").forEach((b) =>
      b.addEventListener("click", () => {
        ui.admTab = b.dataset.admTab;
        ui.admSelected = [];
        if (ui.admTab === "analytics") Store.refreshAdminAnalytics();
        if (ui.admTab === "verifications") Store.refreshAdminVerifications();
        render();
      })
    );
    const admLF = document.getElementById("adm-listing-filter");
    if (admLF) admLF.addEventListener("change", (e) => { ui.admListingFilter = e.target.value; ui.admSelected = []; render(); });

    // Moderation bulk selection
    document.querySelectorAll("[data-adm-select]").forEach((cb) =>
      cb.addEventListener("change", () => {
        const id = cb.dataset.admSelect;
        if (cb.checked) {
          if (!ui.admSelected.includes(id)) ui.admSelected.push(id);
        } else {
          ui.admSelected = ui.admSelected.filter((x) => x !== id);
        }
        render();
      })
    );
    const selAll = document.getElementById("adm-select-all");
    if (selAll) {
      selAll.addEventListener("change", () => {
        const ids = Array.from(document.querySelectorAll("[data-adm-select]")).map((cb) => cb.dataset.admSelect);
        ui.admSelected = selAll.checked ? ids.slice() : [];
        render();
      });
    }
    const bulkApprove = document.getElementById("adm-bulk-approve");
    if (bulkApprove) {
      bulkApprove.addEventListener("click", async () => {
        if (!ui.admSelected.length) return;
        const res = await Store.adminBulkListings(ui.admSelected.slice(), "APPROVE");
        if (!res.ok) toast(res.error, "error");
        else {
          toast(`${res.updated} listings approved.`);
          ui.admSelected = [];
          render();
        }
      });
    }
    const bulkReject = document.getElementById("adm-bulk-reject");
    if (bulkReject) bulkReject.addEventListener("click", () => { ui.modal = { type: "bulk-reject" }; render(); });
    const bulkClear = document.getElementById("adm-bulk-clear");
    if (bulkClear) bulkClear.addEventListener("click", () => { ui.admSelected = []; render(); });

    // Admin verification queue
    document.querySelectorAll("[data-ver-approve]").forEach((b) =>
      b.addEventListener("click", async () => {
        const res = await Store.adminApproveVerification(b.dataset.verApprove);
        if (!res.ok) toast(res.error, "error");
        else toast("Verification approved. User is now verified.");
      })
    );
    document.querySelectorAll("[data-ver-reject]").forEach((b) =>
      b.addEventListener("click", () => {
        ui.modal = { type: "ver-reject", id: b.dataset.verReject };
        render();
      })
    );

    document.querySelectorAll("[data-adm-approve]").forEach((b) =>
      b.addEventListener("click", async () => {
        const res = await Store.adminModerateListing(b.dataset.admApprove, "APPROVE");
        if (!res.ok) toast(res.error, "error");
        else toast("Listing approved and published to Recipient Browse.");
      })
    );
    document.querySelectorAll("[data-adm-reject]").forEach((b) =>
      b.addEventListener("click", () => {
        ui.modal = { type: "reject", id: b.dataset.admReject };
        render();
      })
    );

    const admUQ = document.getElementById("adm-user-q");
    if (admUQ) admUQ.addEventListener("input", (e) => { ui.admUserQ = e.target.value; render(); });
    const admUT = document.getElementById("adm-user-type");
    if (admUT) admUT.addEventListener("change", (e) => { ui.admUserType = e.target.value; render(); });

    document.querySelectorAll("[data-adm-verify]").forEach((b) =>
      b.addEventListener("click", async () => {
        const res = await Store.adminToggleUserVerified(b.dataset.admVerify);
        if (res.ok) toast(`${res.user.name} is now ${res.user.isVerified ? "Verified" : "Unverified"}.`);
      })
    );
    document.querySelectorAll("[data-adm-suspend]").forEach((b) =>
      b.addEventListener("click", async () => {
        const res = await Store.adminToggleUserActive(b.dataset.admSuspend);
        if (!res.ok) toast(res.error, "error");
        else toast(`${res.user.name} account ${res.user.isActive ? "reactivated" : "suspended"}.`);
      })
    );

    const catSave = document.getElementById("cat-save-btn");
    if (catSave) {
      catSave.addEventListener("click", async () => {
        const name = document.getElementById("cat-name").value;
        const description = document.getElementById("cat-desc").value;
        const res = await Store.adminSaveCategory({ name, description }, ui.catEditId);
        if (!res.ok) toast(res.error, "error");
        else {
          toast(ui.catEditId ? "Category updated." : "Category created.");
          ui.catEditId = null;
          render();
        }
      });
    }
    const catCancel = document.getElementById("cat-cancel-btn");
    if (catCancel) catCancel.addEventListener("click", () => { ui.catEditId = null; render(); });
    document.querySelectorAll("[data-cat-edit]").forEach((b) =>
      b.addEventListener("click", () => { ui.catEditId = b.dataset.catEdit; render(); })
    );
    document.querySelectorAll("[data-cat-del]").forEach((b) =>
      b.addEventListener("click", async () => {
        const res = await Store.adminDeleteCategory(b.dataset.catDel);
        if (!res.ok) toast(res.error, "error");
        else toast("Category deleted.");
      })
    );

    const admRF = document.getElementById("adm-report-filter");
    if (admRF) admRF.addEventListener("change", (e) => { ui.admReportFilter = e.target.value; render(); });
    document.querySelectorAll("[data-adm-resolve]").forEach((b) =>
      b.addEventListener("click", () => {
        ui.modal = { type: "resolve", id: b.dataset.admResolve };
        render();
      })
    );

    // Modals
    bindModalEvents();
  }

  function bindWizardEvents() {
    const w = ui.wizard;
    const cancelEdit = document.getElementById("wizard-cancel-edit");
    if (cancelEdit) {
      cancelEdit.addEventListener("click", () => {
        ui.wizard = createEmptyWizard();
        ui.selTab = "listings";
        render();
      });
    }

    const catEl = document.getElementById("wiz-cat");
    if (catEl) {
      catEl.addEventListener("change", (e) => {
        if (e.target.value === "__MEDICINE__") {
          w.isMedicineBlocked = true;
          toast("Blocked: Medicines and consumables are prohibited under Drugs & Cosmetics Act, 1940.", "error");
        } else {
          w.isMedicineBlocked = false;
          w.categoryId = e.target.value;
        }
        render();
      });
    }
    const syncField = (id, key) => {
      const el = document.getElementById(id);
      if (!el) return;
      el.addEventListener("input", (e) => {
        w[key] = e.target.value;
        if (key === "title" || key === "description") {
          const hit = Store.detectProhibitedMedicine(`${w.title} ${w.description}`);
          const nextBtn = document.getElementById("wiz-next-1");
          if (nextBtn) nextBtn.disabled = w.isMedicineBlocked || Boolean(hit);
        }
      });
    };
    syncField("wiz-cond", "condition");
    syncField("wiz-title", "title");
    syncField("wiz-brand", "brand");
    syncField("wiz-qty", "quantity");
    syncField("wiz-desc", "description");
    syncField("wiz-price", "price");
    syncField("wiz-handover", "pickupOrDelivery");
    syncField("wiz-city", "city");

    const wizStateEl = document.getElementById("wiz-state");
    if (wizStateEl) {
      wizStateEl.addEventListener("change", (e) => {
        w.state = e.target.value;
        const cities = (window.INDIA_LOCATIONS && window.INDIA_LOCATIONS[w.state]) || [];
        if (cities.length && !cities.includes(w.city)) {
          w.city = cities[0];
        }
        render();
      });
    }

    const next1 = document.getElementById("wiz-next-1");
    if (next1) {
      next1.addEventListener("click", () => {
        if (w.isMedicineBlocked || Store.detectProhibitedMedicine(`${w.title} ${w.description}`)) {
          toast("Medicines and consumables cannot be listed.", "error");
          return;
        }
        if (!w.title.trim() || !w.description.trim()) {
          toast("Please enter an equipment title and description.", "warn");
          return;
        }
        w.step = 2;
        render();
      });
    }

    const isFreeEl = document.getElementById("wiz-isfree");
    if (isFreeEl) {
      isFreeEl.addEventListener("change", (e) => {
        w.isFree = e.target.checked;
        if (w.isFree) w.price = 0;
        render();
      });
    }
    const next2 = document.getElementById("wiz-next-2");
    if (next2) {
      next2.addEventListener("click", () => {
        if (!w.city.trim() || !w.state.trim()) {
          toast("City and state are required for location-aware discovery.", "warn");
          return;
        }
        w.step = 3;
        render();
      });
    }

    const fileEl = document.getElementById("wiz-files");
    if (fileEl) {
      fileEl.addEventListener("change", (e) => {
        const files = Array.from(e.target.files || []);
        files.forEach((file) => {
          if (w.images.length >= 5) {
            toast("Maximum 5 images allowed per listing.", "warn");
            return;
          }
          if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
            toast(`${file.name}: only JPEG, PNG, or WebP images are allowed.`, "error");
            return;
          }
          if (file.size > 5 * 1024 * 1024) {
            toast(`${file.name}: exceeds 5 MB limit.`, "error");
            return;
          }
          const reader = new FileReader();
          reader.onload = () => {
            w.images.push({
              id: `img-${Date.now()}-${w.images.length}`,
              imageUrl: reader.result,
              file,
              name: file.name,
              isCover: w.images.length === 0
            });
            render();
          };
          reader.readAsDataURL(file);
        });
      });
    }

    document.querySelectorAll("[data-wiz-cover]").forEach((b) =>
      b.addEventListener("click", () => {
        const idx = Number(b.dataset.wizCover);
        w.images.forEach((im, i) => (im.isCover = i === idx));
        render();
      })
    );
    document.querySelectorAll("[data-wiz-delimg]").forEach((b) =>
      b.addEventListener("click", () => {
        const idx = Number(b.dataset.wizDelimg);
        w.images.splice(idx, 1);
        if (w.images.length && !w.images.some((im) => im.isCover)) w.images[0].isCover = true;
        render();
      })
    );

    document.querySelectorAll("[data-wiz-goto]").forEach((b) =>
      b.addEventListener("click", () => {
        const target = Number(b.dataset.wizGoto);
        if (target === 4 && w.images.length < 4) {
          toast(t("min_photos_msg"), "warn");
          return;
        }
        w.step = target;
        render();
      })
    );

    const confirmEl = document.getElementById("wiz-confirm");
    if (confirmEl) confirmEl.addEventListener("change", (e) => { w.safetyConfirmed = e.target.checked; });

    const submitBtn = document.getElementById("wiz-submit");
    if (submitBtn) {
      submitBtn.addEventListener("click", async () => {
        if (!w.safetyConfirmed) {
          toast("Please confirm the equipment hygiene & non-medicine declaration.", "warn");
          return;
        }
        if (w.images.length < 4) {
          toast(t("min_photos_msg"), "warn");
          return;
        }
        submitBtn.disabled = true;
        submitBtn.textContent = "Checking photos…";
        const res = await Store.saveListing(currentUser().id, w, w.editId);
        if (!res.ok) {
          submitBtn.disabled = false;
          submitBtn.textContent = w.editId ? t("wiz_resubmit") : t("wiz_submit");
          if (/^Invalid|^Minimum/i.test(res.error || "")) {
            ui.modal = { type: "alert", title: /^Invalid/i.test(res.error || "") ? "Photo rejected" : "More photos needed", message: res.error };
            render();
          } else {
            toast(res.error, "error");
          }
          return;
        }
        toast("Listing submitted! It is now in PENDING status awaiting Administrator review.");
        ui.wizard = createEmptyWizard();
        ui.selTab = "listings";
        render();
      });
    }
  }

  function bindModalEvents() {
    const close = () => {
      ui.modal = null;
      render();
    };
    const backdrop = document.getElementById("modal-backdrop");
    if (backdrop) {
      backdrop.addEventListener("click", (e) => {
        if (e.target === backdrop) close();
      });
    }
    ["modal-close", "modal-close-2"].forEach((id) => {
      const btn = document.getElementById(id);
      if (btn) btn.addEventListener("click", close);
    });

    document.querySelectorAll("[data-modal-thumb]").forEach((img) =>
      img.addEventListener("click", () => {
        if (ui.modal) {
          ui.modal.imgIndex = Number(img.dataset.modalThumb);
          render();
        }
      })
    );

    const reqForm = document.getElementById("request-form");
    if (reqForm) {
      reqForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const u = currentUser();
        if (!u) {
          window.location.href = "login.html?portal=recipient";
          return;
        }
        const msg = document.getElementById("req-msg").value;
        const res = await Store.submitRequest(u.id, ui.modal.id, msg);
        if (!res.ok) toast(res.error, "error");
        else {
          toast("Equipment request submitted!");
          ui.modal = null;
          ui.recTab = "requests";
          render();
        }
      });
    }

    document.querySelectorAll("[data-open-report]").forEach((b) =>
      b.addEventListener("click", () => {
        if (!currentUser()) {
          toast("Please sign in to submit a safety report.", "warn");
          return;
        }
        ui.modal = { type: "report", id: b.dataset.openReport };
        render();
      })
    );

    const repForm = document.getElementById("report-form");
    if (repForm) {
      repForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const u = currentUser();
        if (!u) {
          window.location.href = "login.html?portal=recipient";
          return;
        }
        const reason = document.getElementById("rep-reason").value;
        const desc = document.getElementById("rep-desc").value;
        const res = await Store.submitReport(u.id, ui.modal.id, reason, desc, ui.modal.reportedUserId);
        if (!res.ok) toast(res.error, "error");
        else {
          toast("Safety report submitted to the Administrator queue.");
          ui.modal = null;
          render();
        }
      });
    }

    const rejForm = document.getElementById("reject-form");
    if (rejForm) {
      rejForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const reason = document.getElementById("rej-reason").value;
        const res = await Store.adminModerateListing(ui.modal.id, "REJECT", reason);
        if (!res.ok) toast(res.error, "error");
        else {
          toast("Listing rejected and donor notified.");
          ui.modal = null;
          render();
        }
      });
    }

    const resForm = document.getElementById("resolve-form");
    if (resForm) {
      resForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const actionTaken = document.getElementById("res-action").value;
        const rejectListing = document.getElementById("res-reject-listing").checked;
        const res = await Store.adminResolveReport(ui.modal.id, actionTaken, rejectListing);
        if (!res.ok) toast(res.error, "error");
        else {
          toast("Report resolved and logged.");
          ui.modal = null;
          render();
        }
      });
    }

    const reviewForm = document.getElementById("review-form");
    if (reviewForm) {
      reviewForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const rating = document.getElementById("rev-rating").value;
        const comment = document.getElementById("rev-comment").value;
        const res = await Store.submitReview(ui.modal.id, rating, comment);
        if (!res.ok) toast(res.error, "error");
        else {
          toast("Thank you! Your review was saved.");
          ui.modal = null;
          render();
        }
      });
    }

    const saveSearchForm = document.getElementById("save-search-form");
    if (saveSearchForm) {
      saveSearchForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const name = document.getElementById("save-search-name").value;
        const res = await Store.saveSearch(name, ui.modal.snapshot || {});
        if (!res.ok) toast(res.error, "error");
        else {
          toast("Search saved. You will get alerts for new matches.");
          ui.modal = null;
          render();
        }
      });
    }

    const bulkRejectForm = document.getElementById("bulk-reject-form");
    if (bulkRejectForm) {
      bulkRejectForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const reason = document.getElementById("bulk-reject-reason").value;
        const res = await Store.adminBulkListings(ui.admSelected.slice(), "REJECT", reason);
        if (!res.ok) toast(res.error, "error");
        else {
          toast(`${res.updated} listings rejected.`);
          ui.admSelected = [];
          ui.modal = null;
          render();
        }
      });
    }

    const verRejectForm = document.getElementById("ver-reject-form");
    if (verRejectForm) {
      verRejectForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const reason = document.getElementById("ver-reject-reason").value;
        const res = await Store.adminRejectVerification(ui.modal.id, reason);
        if (!res.ok) toast(res.error, "error");
        else {
          toast("Verification rejected. User was notified.");
          ui.modal = null;
          render();
        }
      });
    }

    document.querySelectorAll("[data-share-listing]").forEach((b) =>
      b.addEventListener("click", async () => {
        const url = `${window.location.origin}/recipient.html?listing=${encodeURIComponent(b.dataset.shareListing)}`;
        if (navigator.share) {
          try {
            await navigator.share({ title: "ArogyaX listing", text: "Medical equipment on ArogyaX", url });
            return;
          } catch {
            return;
          }
        }
        try {
          await navigator.clipboard.writeText(url);
          toast("Link copied to clipboard.");
        } catch {
          toast(url);
        }
      })
    );
  }

  function normalizeConditionKey(value) {
    const raw = String(value || "").trim().toUpperCase().replace(/\s+/g, "_");
    return CONDITION_LABELS[raw] ? raw : "GOOD";
  }

  window.ArogyaPortal = {
    openListing: (listingId) => {
      if (!listingId) return;
      Store.incrementListingView(listingId);
      ui.modal = { type: "detail", id: listingId, imgIndex: 0 };
      render();
    },
    showAlert: (title, message) => {
      ui.modal = { type: "alert", title: title || "Invalid equipment", message: message || "" };
      render();
    },
    applyAiDraft: (draft) => {
      if (!draft) return;
      const u = currentUser();
      if (!u) return;
      if (!ui.wizard || ui.wizard.editId) ui.wizard = createEmptyWizard();
      ui.wizard.step = 1;
      ui.wizard.city = ui.wizard.city || u.city;
      ui.wizard.state = ui.wizard.state || u.state;
      if (draft.title) ui.wizard.title = String(draft.title).slice(0, 180);
      if (draft.brand) ui.wizard.brand = String(draft.brand).slice(0, 120);
      if (draft.categoryId && Store.findCategory(draft.categoryId)) ui.wizard.categoryId = draft.categoryId;
      if (draft.condition) ui.wizard.condition = normalizeConditionKey(draft.condition);
      if (draft.description) ui.wizard.description = String(draft.description).slice(0, 4000);
      ui.role = "seller";
      ui.selTab = "wizard";
      render();
      window.scrollTo({ top: 0, behavior: "smooth" });
      toast("AI draft applied to Step 1 of your posting wizard!");
    }
  };

  applyA11y();
  Store.subscribe(render);
  I18n.subscribe(render);
  Store.init().then(() => {
    const params = new URLSearchParams(window.location.search || "");
    const lid = params.get("listing");
    if (lid && Store.findListing(lid)) ui.modal = { type: "detail", id: lid, imgIndex: 0 };
    render();
  });
})();
