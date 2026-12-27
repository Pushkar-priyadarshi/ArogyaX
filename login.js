// ArogyaX Unified Login & Registration Page (People & Administrator) with English <-> Hindi Support

(function () {
  const Store = window.ArogyaStore;
  const I18n = window.ArogyaI18n;
  const params = new URLSearchParams(window.location.search || "");
  const requestedPortal = params.get("portal"); // recipient | seller | admin
  const initialOtpChallenge = params.get("google_otp") || "";
  const initialOtpEmail = params.get("email") || "";
  const initialGoogleError = params.get("google_error") || "";

  const state = {
    tab: initialOtpChallenge ? "google_otp" : (requestedPortal === "admin" ? "admin" : "people"), // people | admin | register | forgot | google_otp | create_credentials
    targetPortal: requestedPortal === "seller" ? "seller" : "recipient",
    error: initialGoogleError,
    success: "",
    peopleId: "",
    peoplePass: "",
    adminId: "",
    adminPass: "",
    regState: "Madhya Pradesh",
    regCity: "Bhopal",
    otpChallengeId: initialOtpChallenge,
    otpMaskedEmail: initialOtpEmail,
    otpCode: "",
    googleStatus: null
  };

  if (initialOtpChallenge || initialGoogleError) {
    try {
      const clean = new URL(window.location.href);
      clean.searchParams.delete("google_otp");
      clean.searchParams.delete("email");
      clean.searchParams.delete("google_error");
      window.history.replaceState({}, "", clean.toString());
    } catch {}
  }

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function redirectAfterLogin(user, portalOverride) {
    const lang = I18n.getLang();
    if (user.role === "ADMIN") {
      window.location.href = `admin.html?uid=${encodeURIComponent(user.id)}&lang=${lang}`;
      return;
    }
    if (user.role === "TECHNICIAN") {
      window.location.href = `technician.html?uid=${encodeURIComponent(user.id)}&lang=${lang}`;
      return;
    }
    const dest = portalOverride || state.targetPortal || "recipient";
    const file = dest === "seller" ? "seller.html" : "recipient.html";
    window.location.href = `${file}?uid=${encodeURIComponent(user.id)}&lang=${lang}`;
  }

  function renderLangToggle() {
    const lang = I18n.getLang();
    return `
      <div class="lang-toggle" role="group" aria-label="Language switcher">
        <button type="button" class="lang-btn ${lang === "en" ? "active" : ""}" data-set-lang="en">English</button>
        <button type="button" class="lang-btn ${lang === "hi" ? "active" : ""}" data-set-lang="hi">हिंदी</button>
      </div>
    `;
  }

  function renderThemeToggle() {
    const t = I18n.t;
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    return `
      <button class="icon-btn icon-only" id="theme-toggle" type="button" aria-label="${esc(t("theme_toggle"))}" title="${esc(t("theme_toggle"))}">
        ${isDark ? "&#9728;" : "&#9790;"}
      </button>
    `;
  }

  function render() {
    const root = document.getElementById("login-app");
    if (!root) return;
    const t = I18n.t;
    const current = Store.getLoggedInUser();

    root.innerHTML = `
      <header class="topbar">
        <div class="topbar-inner">
          <a class="brand" href="${esc(I18n.withLangParam("index.html"))}" style="color:inherit">
            <div class="brand-mark"><img src="logo.svg" alt="ArogyaX logo" /></div>
            <div>
              <span class="brand-hi">आरोग्य</span>
              <div class="brand-title">Arogya<span class="brand-x">X</span></div>
              <span class="brand-sub">${esc(t("brand_sub"))}</span>
            </div>
          </a>
          <div class="row">
            ${renderLangToggle()}
            ${renderThemeToggle()}
            <a class="btn btn-secondary btn-sm" href="${esc(I18n.withLangParam("recipient.html"))}">${esc(t("browse_public"))}</a>
          </div>
        </div>
      </header>

      <main class="auth-shell" id="auth-main">
        <section class="auth-grid">
          <div class="auth-hero">
            <div>
              <div class="hero-brand">
                <svg width="42" height="42" viewBox="0 0 64 64" fill="none" aria-hidden="true">
                  <path d="M25 14V11a7 7 0 0 1 14 0v3H25Z" fill="#FFFFFF"/>
                  <path d="M25 14h14v3a7 7 0 0 1-14 0v-3Z" fill="#5EEAD4"/>
                  <path d="M47 25h3v14h-3a7 7 0 0 1 0-14Z" fill="#FFFFFF"/>
                  <path d="M50 25h3a7 7 0 0 1 0 14h-3V25Z" fill="#5EEAD4"/>
                  <path d="M25 47a7 7 0 0 1 14 0v3H25v-3Z" fill="#5EEAD4"/>
                  <path d="M25 50h14v3a7 7 0 0 1-14 0v-3Z" fill="#FFFFFF"/>
                  <path d="M11 25h3v14h-3a7 7 0 0 1 0-14Z" fill="#5EEAD4"/>
                  <path d="M14 25h3a7 7 0 0 1 0 14h-3V25Z" fill="#FFFFFF"/>
                  <circle cx="32" cy="32" r="5" fill="#F59E0B"/>
                </svg>
                <div>
                  <span class="brand-hi" style="color:#5EEAD4">आरोग्य</span>
                  <div class="hero-brand-word">Arogya<span>X</span></div>
                </div>
              </div>
              <span class="auth-hero-pill">${esc(t("hero_pill"))}</span>
              <h1>${esc(t("hero_title"))}</h1>
              <p>${esc(t("hero_desc"))}</p>

              <div class="stack" style="gap:10px;margin-top:20px">
                <div class="auth-glass-item">
                  <strong>${esc(t("hero_people_t"))}</strong>
                  <span>${esc(t("hero_people_d"))}</span>
                </div>
                <div class="auth-glass-item">
                  <strong>${esc(t("hero_admin_t"))}</strong>
                  <span>${esc(t("hero_admin_d"))}</span>
                </div>
                <div class="auth-glass-item">
                  <strong>${esc(t("hero_safety_t"))}</strong>
                  <span>${esc(t("hero_safety_d"))}</span>
                </div>
              </div>
            </div>

            ${
              current
                ? `<div class="auth-glass-item" style="background:rgba(255,255,255,0.18)">
                    <div class="between">
                      <div>
                        <strong>${esc(t("active_session"))}: ${esc(current.name)}</strong>
                        <span>${esc(current.userId)} &bull; ${esc(current.city)}</span>
                      </div>
                      <button class="btn btn-sm btn-secondary" id="continue-session-btn">${esc(t("continue_btn"))}</button>
                    </div>
                  </div>`
                : `<div class="auth-stat-strip">
                    <div><strong>${Store.getState().listings.filter((l) => l.status === "ACTIVE").length}</strong><span>${esc(t("active_items"))}</span></div>
                    <div><strong>${Store.getState().categories.length}</strong><span>${esc(t("categories_lbl"))}</span></div>
                    <div><strong>100%</strong><span>${esc(t("moderated_lbl"))}</span></div>
                  </div>`
            }
          </div>

          <div class="auth-card card">
            <div class="auth-tabs" role="tablist">
              <button class="auth-tab ${state.tab === "people" ? "active" : ""}" data-auth-tab="people">${esc(t("tab_people_login"))}</button>
              <button class="auth-tab ${state.tab === "admin" ? "active" : ""}" data-auth-tab="admin">${esc(t("tab_admin_login"))}</button>
              <button class="auth-tab ${state.tab === "register" ? "active" : ""}" data-auth-tab="register">${esc(t("tab_register"))}</button>
            </div>

            ${state.error ? `<div class="banner banner-danger" style="margin-bottom:14px">${esc(state.error)}</div>` : ""}
            ${state.success ? `<div class="banner banner-success" style="margin-bottom:14px">${esc(state.success)}</div>` : ""}

            ${state.tab === "people" ? renderPeopleLogin() : ""}
            ${state.tab === "admin" ? renderAdminLogin() : ""}
            ${state.tab === "register" ? renderRegister() : ""}
            ${state.tab === "forgot" ? renderForgot() : ""}
            ${state.tab === "google_otp" ? renderGoogleOtp() : ""}
            ${state.tab === "create_credentials" ? renderCredentials() : ""}
          </div>
        </section>
      </main>
    `;

    bindEvents();
  }

  function renderPeopleLogin() {
    const t = I18n.t;
    return `
      <form id="people-login-form" class="stack">
        <div>
          <label class="field-label" for="p-id">${esc(t("email_or_id"))}</label>
          <input id="p-id" class="input" type="text" placeholder="${esc(t("cred_username_ph"))}" value="${esc(state.peopleId)}" autocomplete="username" required />
        </div>
        <div>
          <label class="field-label" for="p-pass">${esc(t("password_lbl"))}</label>
          <input id="p-pass" class="input" type="password" placeholder="${esc(t("enter_pass"))}" value="${esc(state.peoplePass)}" required />
        </div>
        <div class="between">
          <button type="button" class="btn-link" id="open-forgot">${esc(t("forgot_pass"))}</button>
          <button type="submit" class="btn btn-primary">${esc(t("sign_in_people"))}</button>
        </div>

        <div class="auth-divider"><span>or</span></div>
        <button type="button" class="btn btn-secondary" data-auth-tab="register" style="width:100%">${esc(t("reg_google_title"))}</button>

        <div class="demo-box">
          <div class="muted" style="font-size:0.78rem;margin-bottom:8px"><strong>${esc(t("quick_demo_people"))}</strong></div>
          <div class="row">
            <button type="button" class="btn btn-sm btn-secondary" data-demo-login="people" data-id="aarav.sharma@example.in" data-pass="arogyax123" data-portal="recipient">
              ${esc(t("demo_rec"))}
            </button>
            <button type="button" class="btn btn-sm btn-secondary" data-demo-login="equipment@sewacare.org.in" data-pass="arogyax123" data-portal="seller">
              ${esc(t("demo_sel"))}
            </button>
          </div>
        </div>
      </form>
    `;
  }

  function renderAdminLogin() {
    const t = I18n.t;
    return `
      <form id="admin-login-form" class="stack">
        <div class="banner banner-warning" style="margin-bottom:4px">
          <div>${esc(t("admin_restricted"))}</div>
        </div>
        <div>
          <label class="field-label" for="a-id">${esc(t("admin_id_lbl"))}</label>
          <input id="a-id" class="input" type="text" placeholder="e.g. admin@arogyax.in / ADM-ARX-0001" value="${esc(state.adminId)}" required />
        </div>
        <div>
          <label class="field-label" for="a-pass">${esc(t("admin_pass_lbl"))}</label>
          <input id="a-pass" class="input" type="password" placeholder="${esc(t("enter_pass"))}" value="${esc(state.adminPass)}" required />
        </div>
        <div class="between">
          <button type="button" class="btn-link" id="open-forgot">${esc(t("forgot_pass"))}</button>
          <button type="submit" class="btn btn-primary">${esc(t("sign_in_admin"))}</button>
        </div>

        <div class="demo-box">
          <div class="muted" style="font-size:0.78rem;margin-bottom:8px"><strong>${esc(t("quick_demo_admin"))}</strong></div>
          <button type="button" class="btn btn-sm btn-secondary" data-demo-login="admin" data-id="admin@arogyax.in" data-pass="admin123" data-portal="admin">
            Dr. Ajeet Singh (ADM-ARX-0001)
          </button>
        </div>
      </form>
    `;
  }

  function renderRegister() {
    const t = I18n.t;
    return `
      <div class="stack">
        <div class="banner banner-info" style="margin-bottom:4px">
          <div>
            <strong>${esc(t("reg_google_title"))}</strong><br />
            ${esc(t("reg_google_desc"))}
          </div>
        </div>
        <button type="button" class="btn-google" id="google-oauth-btn">
          <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
            <path fill="#4285F4" d="M23.5 12.3c0-.8-.1-1.6-.2-2.3H12v4.4h6.5c-.3 1.5-1.1 2.7-2.4 3.6v3h3.9c2.3-2.1 3.5-5.2 3.5-8.7z"/>
            <path fill="#34A853" d="M12 24c3.2 0 6-1.1 8-2.9l-3.9-3c-1.1.7-2.5 1.2-4.1 1.2-3.1 0-5.8-2.1-6.8-5H1.2v3.1C3.2 21.3 7.3 24 12 24z"/>
            <path fill="#FBBC05" d="M5.2 14.3c-.2-.7-.4-1.5-.4-2.3s.1-1.6.4-2.3V6.6H1.2C.4 8.2 0 10.1 0 12s.4 3.8 1.2 5.4l4-3.1z"/>
            <path fill="#EA4335" d="M12 4.8c1.8 0 3.3.6 4.6 1.8l3.4-3.4C17.9 1.2 15.2 0 12 0 7.3 0 3.2 2.7 1.2 6.6l4 3.1c1-2.9 3.7-4.9 6.8-4.9z"/>
          </svg>
          <span>${esc(t("google_continue"))}</span>
        </button>
        ${
          state.googleStatus && !state.googleStatus.ready
            ? `<div class="muted" style="font-size:0.75rem;text-align:center">Set <code>GOOGLE_CLIENT_ID</code>, <code>GOOGLE_CLIENT_SECRET</code>, <code>SMTP_USER</code> &amp; <code>SMTP_PASSWORD</code> in <code>backend/.env</code> to enable live Gmail OTP sign-up.</div>`
            : ""
        }
        <div class="muted" style="font-size:0.82rem;text-align:center">${esc(t("reg_google_note"))}</div>
      </div>
    `;
  }

  function renderCredentials() {
    const t = I18n.t;
    return `
      <form id="credentials-form" class="stack">
        <div class="banner banner-success" style="margin-bottom:4px">
          <div>
            <strong>${esc(t("cred_title"))}</strong><br />
            ${esc(t("cred_desc"))}
          </div>
        </div>
        <div>
          <label class="field-label" for="c-user">${esc(t("cred_username_lbl"))}</label>
          <input id="c-user" class="input" type="text" minlength="3" maxlength="24" placeholder="${esc(t("cred_username_ph"))}" autocomplete="username" required />
        </div>
        <div class="row-2">
          <div>
            <label class="field-label" for="c-pass">${esc(t("cred_pass_lbl"))}</label>
            <input id="c-pass" class="input" type="password" minlength="6" autocomplete="new-password" required />
          </div>
          <div>
            <label class="field-label" for="c-confirm">${esc(t("cred_confirm_lbl"))}</label>
            <input id="c-confirm" class="input" type="password" minlength="6" autocomplete="new-password" required />
          </div>
        </div>
        <button type="submit" class="btn btn-primary">${esc(t("cred_submit"))}</button>
      </form>
    `;
  }

  function renderForgot() {
    const t = I18n.t;
    return `
      <form id="forgot-form" class="stack">
        <div class="banner banner-info" style="margin-bottom:4px">
          <div>${esc(t("fp_info"))}</div>
        </div>
        <div>
          <label class="field-label" for="fp-id">${esc(t("email_or_id"))}</label>
          <input id="fp-id" class="input" type="text" placeholder="e.g. aarav.sharma@example.in" required />
        </div>
        <div>
          <label class="field-label" for="fp-pass">${esc(t("fp_new_pass"))}</label>
          <input id="fp-pass" class="input" type="password" minlength="6" required />
        </div>
        <div class="between">
          <button type="button" class="btn btn-secondary" data-auth-tab="people">${esc(t("back_login"))}</button>
          <button type="submit" class="btn btn-primary">${esc(t("reset_pass_btn"))}</button>
        </div>
      </form>
    `;
  }

  function renderGoogleOtp() {
    const t = I18n.t;
    return `
      <form id="google-otp-form" class="stack">
        <div class="banner banner-info" style="margin-bottom:4px">
          <div>
            <strong>${esc(t("google_otp_title"))}</strong><br />
            ${esc(t("google_otp_desc"))} <strong>${esc(state.otpMaskedEmail || "your Gmail account")}</strong>.
          </div>
        </div>
        <div>
          <label class="field-label" for="otp-code">${esc(t("google_otp_lbl"))}</label>
          <input id="otp-code" class="input otp-input" type="text" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" placeholder="000000" value="${esc(state.otpCode)}" autocomplete="one-time-code" required />
        </div>
        <div class="between" style="gap:10px;flex-wrap:wrap">
          <div class="row" style="gap:8px">
            <button type="button" class="btn btn-secondary btn-sm" id="google-otp-resend">${esc(t("google_otp_resend"))}</button>
            <button type="button" class="btn btn-secondary btn-sm" id="google-otp-cancel">${esc(t("google_otp_cancel"))}</button>
          </div>
          <button type="submit" class="btn btn-primary">${esc(t("google_otp_verify"))}</button>
        </div>
      </form>
    `;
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

    document.querySelectorAll("[data-auth-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.tab = btn.dataset.authTab;
        state.error = "";
        state.success = "";
        render();
      });
    });

    const contBtn = document.getElementById("continue-session-btn");
    if (contBtn) {
      contBtn.addEventListener("click", () => {
        const u = Store.getLoggedInUser();
        if (u) redirectAfterLogin(u);
      });
    }

    const forgotBtn = document.getElementById("open-forgot");
    if (forgotBtn) {
      forgotBtn.addEventListener("click", () => {
        state.tab = "forgot";
        state.error = "";
        state.success = "";
        render();
      });
    }

    const pForm = document.getElementById("people-login-form");
    if (pForm) {
      pForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        state.peopleId = document.getElementById("p-id").value;
        state.peoplePass = document.getElementById("p-pass").value;
        const res = await Store.loginUser(state.peopleId, state.peoplePass, "people");
        if (!res.ok) {
          state.error = res.error;
          render();
          return;
        }
        redirectAfterLogin(res.user, state.targetPortal);
      });
    }

    const aForm = document.getElementById("admin-login-form");
    if (aForm) {
      aForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        state.adminId = document.getElementById("a-id").value;
        state.adminPass = document.getElementById("a-pass").value;
        const res = await Store.loginUser(state.adminId, state.adminPass, "admin");
        if (!res.ok) {
          state.error = res.error;
          render();
          return;
        }
        redirectAfterLogin(res.user, "admin");
      });
    }

    document.querySelectorAll("[data-demo-login]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const mode = btn.dataset.demoLogin;
        const res = await Store.loginUser(btn.dataset.id, btn.dataset.pass, mode);
        if (!res.ok) {
          state.error = res.error;
          render();
          return;
        }
        redirectAfterLogin(res.user, btn.dataset.portal);
      });
    });

    const fpForm = document.getElementById("forgot-form");
    if (fpForm) {
      fpForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const res = await Store.resetPasswordDemo(
          document.getElementById("fp-id").value,
          document.getElementById("fp-pass").value
        );
        if (!res.ok) {
          state.error = res.error;
          render();
          return;
        }
        state.error = "";
        state.success = `Password updated for ${res.user.name} (${res.user.userId}).`;
        state.tab = res.user.role === "ADMIN" ? "admin" : "people";
        render();
      });
    }

    const googleBtn = document.getElementById("google-oauth-btn");
    if (googleBtn) {
      googleBtn.addEventListener("click", () => {
        const portal = state.targetPortal || "recipient";
        const base = window.ArogyaAPI ? window.ArogyaAPI.base : "";
        window.location.href = `${base}/api/auth/google/start?portal=${encodeURIComponent(portal)}`;
      });
    }

    const otpForm = document.getElementById("google-otp-form");
    if (otpForm) {
      otpForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        state.otpCode = document.getElementById("otp-code").value;
        const res = await Store.verifyGoogleOtp(state.otpChallengeId, state.otpCode);
        if (!res.ok) {
          state.error = res.error;
          state.success = "";
          render();
          return;
        }
        if (res.isNew) {
          state.error = "";
          state.success = "";
          state.tab = "create_credentials";
          render();
          return;
        }
        redirectAfterLogin(res.user, state.targetPortal);
      });
    }

    const credForm = document.getElementById("credentials-form");
    if (credForm) {
      credForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const username = document.getElementById("c-user").value.trim();
        const password = document.getElementById("c-pass").value;
        const confirm = document.getElementById("c-confirm").value;
        if (password !== confirm) {
          state.error = I18n.t("cred_mismatch");
          render();
          return;
        }
        const res = await Store.completeSignup(username, password);
        if (!res.ok) {
          state.error = res.error;
          render();
          return;
        }
        redirectAfterLogin(res.user, state.targetPortal);
      });
    }

    const resendBtn = document.getElementById("google-otp-resend");
    if (resendBtn) {
      resendBtn.addEventListener("click", async () => {
        const res = await Store.resendGoogleOtp(state.otpChallengeId);
        if (!res.ok) {
          state.error = res.error;
          state.success = "";
        } else {
          state.error = "";
          state.success = `A new 6-digit OTP was sent to ${res.maskedEmail || state.otpMaskedEmail}.`;
        }
        render();
      });
    }

    const cancelOtpBtn = document.getElementById("google-otp-cancel");
    if (cancelOtpBtn) {
      cancelOtpBtn.addEventListener("click", async () => {
        await Store.cancelGoogleOtp();
        state.otpChallengeId = "";
        state.otpMaskedEmail = "";
        state.otpCode = "";
        state.error = "";
        state.success = "";
        state.tab = "people";
        render();
      });
    }
  }

  I18n.subscribe(render);
  Promise.all([Store.init(), Store.getGoogleAuthStatus()]).then(([, gStatus]) => {
    state.googleStatus = gStatus;
    render();
  });
})();
