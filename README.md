# ArogyaX – Smart Medical Resource Redistribution Platform

ArogyaX is a moderated, location-aware web platform that connects individuals, hospitals, and NGOs holding surplus **durable medical equipment** with patients and caregivers who need it free of cost or at low cost.

> **Regulatory Scope:** Durable medical equipment only (wheelchairs, walkers, crutches, hospital beds, nebulizers, oxygen equipment, mobility accessories, and related hardware). Medicines and single-use consumables are strictly excluded in compliance with the **Drugs and Cosmetics Act, 1940** and **Medical Devices Rules, 2017**.

---

## Features Implemented (Frontend)

### 1. Separate Sign-In and Sign-Up (`login.html`)
- **User Login tab:** username (or email / `userId`) + password for every user. There is no recipient/seller portal selector; one account can browse, request, and donate.
- **Administrator Login tab** with role verification (`ADMIN`).
- **Sign Up tab (Google only):** Google sign-in, then a 6-digit Gmail OTP. A new account then creates its username and password (`POST /api/auth/complete-signup`). Live Google OAuth and SMTP need keys in `backend/.env`; without keys the page says so clearly.
- **API registration is kept:** `POST /api/auth/register` still creates `INDIVIDUAL`, `ORGANISATION`, and `NGO` accounts with collision-checked IDs (`USR-...`, `ORG-...`, `NGO-...`) and safety terms acceptance.
- **Profile, local password reset, and Quick Demo Sign-In** buttons.
- **Bilingual Support (English ↔ हिंदी)** toggle on the login page and across all portals.
- **Light / Dark Theme** toggle on the login page and in every portal top bar; the choice persists across sessions and respects `prefers-color-scheme` when unset.

### 2. Recipient Portal (`recipient.html` / `index.html`)
- **Public Browsing** of moderated `ACTIVE` listings (guests can browse without signing in).
- **9 Discovery Filters:** Keyword (title/brand/description), Equipment Category (8 categories), State / UT (all **36 Indian States & Union Territories**), City (**195+ cities** cascading by state), Free / Low-Cost toggle, Min/Max Price (₹), Condition (`New`, `Like New`, `Good`, `Fair`), Verified Sellers/NGOs only, and **Distance (Near Me)** — 25 / 50 / 100 / 250 / 500 km from the selected city (or the profile city) using built-in coordinates for 130+ major cities. Cities outside the coordinate map show no distance.
- **Sorting & Pagination:** Newest, Nearest First, Price (Low to High / High to Low), Most Viewed; 12 items/page.
- **Listing Detail Modal:** Multi-photo gallery, donor verification and rating, healthcare suitability advisory, equipment request form, wishlist bookmarking, safety reporting, and **Share** (native share / copy link + WhatsApp). Links like `recipient.html?listing=<id>` open the listing directly.
- **Saved Searches:** Save the current filters as a named search. A new matching listing sends a notification. A **Saved Searches** tab lists, applies, and deletes saved searches.
- **5-State Request Lifecycle + Handover + Reviews:** `PENDING` → `ACCEPTED` / `REJECTED` / `CANCELLED` → `COMPLETED`. Accepted requests get a **handover code** that both sides confirm (see section 5). After completion each side can rate the other 1–5.
- **Participant-Only Messaging & Wishlist.** Chat has a **Report User** button.

### 3. Seller / Donor Portal (`seller.html`)
- **4-Step Equipment Posting Wizard & Edit Mode:**
  1. Item Details (with automated hard block on medicines/consumables)
  2. Pricing / Free Donation & All-India Location / Handover Preference
  3. Photo Upload (up to 5 JPEG/PNG/WebP images ≤ 5 MB, cover selection, plus sample photo preview)
  4. Preview & Submission (enters `PENDING` Admin moderation)
- **Listing Lifecycle Controls:** View `rejectionReason` on rejected items, edit & resubmit, and transition approved listings between `ACTIVE`, `COMPLETED`, and `UNAVAILABLE`.
- **Incoming Request Management & Direct Messaging:** Accept or reject requests, message the requester, start/confirm a handover, and rate the requester after completion.
- **Seller / NGO Verification tab:** Upload a document (JPEG, PNG, WebP, or PDF, ≤ 5 MB), add a note, and track the review status. Admin approval adds the Verified badge.

### 4. Administrator Portal (`admin.html`)
- **Live Overview & Analytics:** KPI cards, active-listing distribution bar chart across categories, and moderation/safety snapshot.
- **Pre-Publication Moderation Queue:** Approve `PENDING` listings to `ACTIVE`, reject with a donor-facing reason, or reverse prior rejections.
- **User Management:** Search/filter by account type (`INDIVIDUAL`, `ORGANISATION`, `NGO`) and toggle `Verify` or `Suspend / Reactivate`.
- **Category CRUD:** Add, edit, and delete equipment categories (guarded against medicine categories and in-use categories).
- **Safety Reports Queue:** Review reports about listings or users and log resolution actions (with optional listing removal).
- **Bulk Moderation:** Select listings with checkboxes and Approve or Reject them in one action (up to 100 at once).
- **Verification Queue:** Review seller/NGO documents, open the uploaded file, and approve (grants Verified badge) or reject with a reason.
- **Analytics tab:** Active listings by category and state, listings created and users joined in the last 6 months, requests by status, most viewed listings, and the exchange review average.

### 5. Community, Safety & Extra Features
- **Pickup Handover:** On an `ACCEPTED` request, either side clicks **Start Handover**. The app creates a 6-digit code. Both sides click **Confirm Handover** with that code. When both confirm, the request and listing become `COMPLETED`. A pending handover can be cancelled.
- **Reviews:** After a completed handover, each side rates the other 1–5 with an optional comment (one review per side per exchange). The average and count show on listings, chat, request tables, and admin users.
- **Report User:** In a chat thread, report the other user with a reason and description. Reports go to the admin queue.
- **Installable App (PWA):** `manifest.json` and `sw.js`. The app shell loads offline from cache. API responses are never cached.
- **Accessibility:** An **Aa** button in the top bar sets text size (90%–125%) and high contrast mode. Settings persist in `localStorage` (`arogyax_a11y_v1`).
- **Saved Preferences in localStorage:** only theme, language, and accessibility settings are stored in the browser.

---

## UI / UX Design System (v3 — blue "Sapphire" layer on v2)

The frontend ships a hand-rolled, zero-dependency design system in `styles.css`:

- **Blue brand palette:** sapphire blue (`--brand-500: #3f6ff0`, `--brand-600: #2454cf`) replaces the old green tint everywhere, including the logo, favicon, and `theme-color`. Dark navy backgrounds; the saffron accent and the amber (Seller) / violet (Admin) hero bands stay.
- **Tokens first:** every colour, radius, shadow, and easing curve is a CSS custom property on `:root`, with a complete `[data-theme="dark"]` override set powering the built-in dark mode.
- **Theme bootstrap:** each HTML shell applies the saved theme (`localStorage` key `arogyax_theme_v1`) before first paint, so dark mode never flashes; the moon/sun button in the top bar switches it live.
- **Typography:** *Sora* for brand/headings, *Inter* for UI text, and *Noto Sans Devanagari* so the Hindi locale renders cleanly — loaded from Google Fonts with system-font fallbacks when offline.
- **Role-tinted heroes:** the Recipient, Seller/Donor, and Administrator portals each get a distinct gradient hero band (blue, amber, violet) with segmented pill navigation overlapping the band edge. Glass top bar, animated accent line, rounded cards, hover lifts, and shimmer details come from the appended v3 layer.
- **Component library:** pill buttons, segmented sub-tabs, KPI cards with accent bars, tinted status badges, sticky filter rail with aligned side-by-side fields, listing cards with image scrim + wishlist heart, chat bubbles, 4-step wizard stepper, sticky-header tables, modals, notification popover, accessibility popover, handover code chip, and toasts.
- **Accessibility:** skip-to-content link, visible `:focus-visible` rings, `prefers-reduced-motion` support, a print stylesheet, semantic `header` / `main` / `footer` landmarks, plus the user-controlled text size and high-contrast mode (`[data-contrast="high"]`).
- **PWA:** `manifest.json` (standalone display, blue theme) and `sw.js` (network-first shell cache, API never cached).
- **Responsive:** breakpoints at 1100 / 960 / 720 / 560 px; below 720 px the equipment filter rail collapses into a **Filters** drawer button that displays the active-filter count.

---

## Project Structure

```text
├── index.html          # Main portal entry (defaults to Recipient Browse); loads fonts + theme bootstrap
├── login.html          # People & Administrator Login, Register, Forgot Password
├── recipient.html      # Recipient Portal
├── seller.html         # Seller / Donor Portal
├── admin.html          # Administrator Console
├── app.js              # Portal UI renderer: filters + distance, handover, reviews, saved searches, verification, admin analytics/bulk actions, modals, chat, theme, accessibility & filter-drawer toggles
├── login.js            # Auth UI: User Login, Admin Login, Google Sign-Up + OTP + create credentials, demo quick-login
├── store.js            # API-backed client cache, hydration & all API action helpers
├── i18n.js             # English <-> Hindi (हिंदी) translation dictionary & state
├── mock-data.js        # Presentation helpers (SVG thumbnails), India locations & city coordinate map for the distance filter
├── styles.css          # Design System v2 + v3 blue "Sapphire" layer: tokens, light/dark themes, components, high contrast, responsive breakpoints
├── ai-features.js      # AI panel: recommendations, semantic search, seller assistant, preferences (with preferred condition)
├── ai-widget.js        # Floating AI assistant chat widget
├── manifest.json       # PWA manifest (installable app)
├── sw.js               # Service worker: offline app shell cache (API never cached)
├── start_arogyax.ps1   # Local helper: starts MySQL 8.4 + Waitress server on 127.0.0.1:5000
├── logo.svg            # ArogyaX capsule pinwheel brand mark (blue)
├── favicon.svg         # App icon SVG (blue)
└── favicon.ico         # Browser tab icon
```

---

## Full-Stack Backend (Flask + SQLAlchemy + MySQL)

The platform is no longer localStorage-driven. A Flask REST API backed by SQLAlchemy is the source of truth; the frontend `store.js` is now an API-backed cache hydrated from `GET /api/bootstrap`. Only theme (`arogyax_theme_v1`), language (`arogyax_lang_v1`), and accessibility settings (`arogyax_a11y_v1`) remain in localStorage.

### Architecture

```
Browser (existing HTML/CSS/JS)
   └── api.js  (fetch wrapper, credentials + X-CSRF-Token double-submit)
        └── store.js  (async cache, hydrates from /api/bootstrap)
             └── REST API + Static Frontend → Flask / Waitress (app factory + blueprints)
                  └── Flask-SQLAlchemy → MySQL 8 (`arogyax`, utf8mb4 via PyMySQL)
```

- **Auth:** JWT in HttpOnly cookie (`arogyax_access`, SameSite=Lax) + non-HttpOnly `csrf_access_token` cookie echoed via the `X-CSRF-Token` header. Tokens are never exposed to JavaScript beyond the CSRF value; nothing sensitive is stored in localStorage.
- **Tables:** `users`, `email_otp_challenges`, `categories`, `listings`, `listing_images`, `equipment_requests`, `handovers`, `reviews`, `verification_requests`, `saved_searches`, `wishlists`, `conversations`, `messages`, `notifications`, `safety_reports`, `audit_logs`, plus AI tables (`recipient_preferences`, `listing_embeddings`, `ai_analysis`, `fraud_flags`, `search_history`, `demand_forecasts`, `user_feedback`, `ai_chat_messages`).
- **Domain rules enforced server-side:** medicine/consumable hard block, `PENDING` moderation on create/edit, request transition matrix, handover needs `ACCEPTED` request + matching 6-digit code from both sides, reviews only after completed handover (one per side), verification documents are sniffed for JPEG/PNG/WebP/PDF, saved-search alerts skip the owner and duplicate alerts, owner-only listing edits, participant-only conversations, admin-only APIs, suspend rules, category guards.
- **Uploads:** ≤ 5 images/listing, JPEG/PNG/WebP only, ≤ 5 MB, magic-byte sniffing, random hex filenames, path-traversal-safe serving via `/api/uploads/<path>`. Verification documents go to `uploads/verification/` and may also be PDF.

### Backend structure

```
backend/
  app/
    __init__.py        # create_app factory, security headers, error handlers, blueprints
    config.py          # env-driven config (MySQL 8 default, JWT cookies, uploads, rate limits)
    extensions.py      # db, migrate, cors, jwt, limiter
    models/            # user, catalog, exchange, community (handovers, reviews, verification, saved searches), comms, governance, ai
    routes/            # auth, bootstrap (+ /api/health & frontend), listings, requests, features (handover/reviews/verification/saved searches), wishlist, messages, reports, admin, ai, admin_ai
    services/alerts.py # notifications + audit logging
    services/community.py # saved-search filter matching + alerts (called when a listing becomes ACTIVE)
    services/ai/       # chatbot, listing_assistant, matching_engine, semantic_search, fraud_detection, demand_forecasting
    utils/             # validation (domain rules), security (hashing, ids, active-user guards)
  migrations/          # Flask-Migrate / Alembic schema migrations (3 revisions: initial, Google OAuth/OTP, community features)
  tests/               # pytest suite (67 tests)
  init_mysql.py        # creates MySQL DB if missing, runs migrations, seeds demo data
  seed.py              # idempotent demo seed (--reset to rebuild)
  wsgi.py              # Waitress production WSGI server entry point
  requirements.txt
  run.py
  .env.example
```

### Setup (Windows PowerShell)

Use the unified root `.venv` (which includes both the backend stack and the GPU AI/ML stack) or `backend/.venv`:

```powershell
# Unified environment (recommended for backend + AI/ML)
.\.venv\Scripts\pip.exe install -r backend\requirements.txt

# Configure MySQL & secrets in backend/.env
Copy-Item backend\.env.example backend\.env   # then set MYSQL_HOST/USER/PASSWORD/DATABASE + secrets
```

**MySQL 8 Setup (Default Database):**

Ensure MySQL 8 Server is installed and running, and grant access to your configured user (or use `root` in `backend/.env`):

```sql
CREATE DATABASE IF NOT EXISTS arogyax CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'arogyax_app'@'localhost' IDENTIFIED BY 'change-me';
GRANT ALL PRIVILEGES ON arogyax.* TO 'arogyax_app'@'localhost';
FLUSH PRIVILEGES;
```

Then initialize schema, run migrations, and seed demo data in one command:

```powershell
cd backend
..\.venv\Scripts\python.exe init_mysql.py
..\.venv\Scripts\python.exe wsgi.py          # production Waitress server on http://127.0.0.1:5000
# or for dev reload:
..\.venv\Scripts\python.exe run.py
```

**Optional SQLite Dev Override:** If you don't have a MySQL server installed yet, set `AROGYAX_DB_BACKEND=sqlite` (or `AROGYAX_DATABASE_URI=sqlite:///arogyax_dev.db`) in `backend/.env`. Tests always use in-memory SQLite. Pin note: `SQLAlchemy>=2.0,<2.1` is required because 2.1's compiled Cython extension can be blocked by Windows Application Control policies.

**Frontend (Single-Server or Separate Static Server):**
The backend serves the whitelisted frontend pages directly on `http://127.0.0.1:5000/` (no CORS/cookie host-mismatch issues). You can also serve the project root separately on port `8123` (`python -m http.server 8123 --bind 127.0.0.1`) using the same hostname.

### Tests

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest tests -q     # 67 passed: auth, Google OAuth/OTP sign-up, RBAC, listings/moderation, requests, wishlist, messaging, admin, AI, hardening, handover, reviews, verification, saved searches, analytics, bulk actions
```

### API summary

| Area | Endpoints |
|---|---|
| Health & Bootstrap | `GET /api/health` · `GET /api/bootstrap` · `GET /api/uploads/<path>` |
| Auth | `POST /api/auth/register` `login` `logout` `forgot-password` (dev-only reset) `complete-signup` · `GET /api/auth/me` · `GET/PUT /api/auth/profile` · `GET /api/auth/google/status|start|callback` · `POST /api/auth/google/verify-otp|resend-otp|cancel-otp` |
| Listings | `GET/POST /api/listings` (search, filters, sort, pagination) · `GET/PUT/DELETE /api/listings/:id` · `GET /api/listings/my-listings` · `PUT /api/listings/:id/status` |
| Requests | `POST /api/requests` · `GET /api/requests/received|sent` · `PUT /api/requests/:id/accept|reject|cancel|complete` |
| Handover | `POST /api/requests/:id/handover` · `POST /api/handovers/:id/confirm` · `PUT /api/handovers/:id/cancel` |
| Reviews | `POST /api/requests/:id/reviews` · `GET /api/users/:id/reviews` |
| Verification | `POST /api/verification` (multipart document) · `GET /api/verification/mine` |
| Saved Searches | `GET/POST /api/saved-searches` · `DELETE /api/saved-searches/:id` |
| Wishlist | `GET /api/wishlist` · `POST|DELETE /api/wishlist/:listingId` |
| Messages | `POST /api/messages` · `POST /api/messages/ensure` · `GET /api/messages/conversations` · `GET /api/messages/conversation/:id` · `PUT .../read` |
| Notifications | `PUT /api/notifications/:id/read` · `PUT /api/notifications/read-all` |
| Reports | `POST /api/reports` (listing report or `reportedUserId` for a chat user report) · `GET /api/reports/mine` |
| Admin | `GET /api/admin/dashboard|analytics|listings|listings/pending|users|categories|reports|verifications` · `POST /api/admin/listings/bulk` · `PUT /api/admin/listings/:id/approve|reject` · `PUT /api/admin/users/:id/verify|suspend|reactivate` · `POST|PUT|DELETE /api/admin/categories[/:id]` · `PUT /api/admin/reports/:id/resolve` · `PUT /api/admin/verifications/:id/approve|reject` |
| AI (User) | `GET /api/ai/status` · `POST /api/ai/listing/analyse-image` `generate-description` · `GET /api/ai/recommendations` · `GET/POST /api/ai/preferences` · `POST /api/ai/search` · `POST/GET/DELETE /api/ai/chat` · `POST /api/ai/feedback` |
| AI (Admin) | `GET/PUT /api/admin/ai/fraud-flags` · `POST /api/admin/ai/fraud-scan` · `GET/POST /api/admin/ai/demand/*` · `POST /api/admin/ai/embeddings/rebuild` · `GET /api/admin/ai/searches` `feedback/summary` |

**Password reset:** `/api/auth/forgot-password` is a development-only workflow (immediate reset, gated by `AROGYAX_DEV_RESET=true`). Production requires SMTP plus emailed single-use tokens — set `AROGYAX_DEV_RESET=false` to disable the dev flow (returns 501).

**Security notes:** scrypt password hashing, rate-limited auth endpoints (12/min), CORS allow-list with credentials, mass-assignment-safe payload whitelists, audit logs for all admin actions, ownership checks on every mutation. `mock-data.js` is retained only for presentation helpers (SVG thumbnail fallback); no application data comes from it.

### Troubleshooting

- *"Cannot reach the ArogyaX API"* banner/empty portal → start `python run.py` in `backend/`, and serve the frontend from `127.0.0.1` (not `localhost` if API base uses `127.0.0.1`, or vice versa) — host mismatch blocks the SameSite=Lax cookie.
- Login works but requests 401 → third-party cookie blocking or cross-host origin; keep frontend and API on the same hostname.
- `DLL load failed ... _cache_key_cy` → SQLAlchemy 2.1 installed; run `pip install "SQLAlchemy>=2.0,<2.1"`.
- Port already in use → set `FLASK_RUN_PORT` in `.env`.

## Running Locally

This frontend is built with **zero-build HTML, CSS, and vanilla JavaScript** (no `npm` or build step required).

The recommended way is the single-server mode above: start the backend, then open `http://127.0.0.1:5000/`. The static-server option below also works because `http://127.0.0.1:8000` is in the CORS allow-list.

1. Open Command Prompt / PowerShell in the project folder:
   ```bat
   cd "C:\Users\priya\OneDrive\Desktop\epics ai"
   ```
2. Start a local HTTP server using Python 3:
   ```bat
   python -m http.server 8000
   ```
3. Open in your browser:
   - **Login & Register:** `http://localhost:8000/login.html`
   - **Main Portal:** `http://localhost:8000/index.html`
   - **Recipient Portal:** `http://localhost:8000/recipient.html`
   - **Seller / Donor Portal:** `http://localhost:8000/seller.html`
   - **Administrator Portal:** `http://localhost:8000/admin.html`

> Application data is persisted in the Flask/SQLAlchemy backend database (MySQL, or the SQLite dev fallback) — the browser's `localStorage` only stores the theme, language, and accessibility preferences. Start the backend (`backend/run.py`) before using the portals; see the Full-Stack Backend section above.

> **Guest / demo login:** the Quick Demo Sign-In buttons call the backend, so the server must be running on `http://127.0.0.1:5000` and the page must be opened on that origin (`http://127.0.0.1:5000/login.html`).

> The UI loads *Inter*, *Sora*, and *Noto Sans Devanagari* from Google Fonts. Without an internet connection the app falls back to system fonts and remains fully functional.

---

## AI / ML Environment (GPU-accelerated, `.venv`)

ArogyaX's AI/ML stack (PyTorch + CUDA, Ultralytics/YOLO, Sentence-Transformers, FAISS, gradient boosting, geospatial, scheduling) lives in a **dedicated virtual environment** at `.venv/` in the project root — separate from the global Python and from the Flask backend's dependencies (`backend/requirements.txt`).

### Recreating the environment on another Windows machine

Requirements: Windows 10/11 x64, Python 3.13 (64-bit), an NVIDIA GPU with a recent driver for CUDA acceleration (RTX 4060 verified). **No CUDA Toolkit install is needed** — the `cu130` PyTorch wheels bundle the CUDA runtime.

```powershell
cd "C:\Users\priya\OneDrive\Desktop\epics ai"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip

# 1) CUDA-enabled PyTorch + torchvision (must come from the PyTorch index, not PyPI)
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu130

# 2) Everything else (pins in requirements.txt)
pip install -r requirements.txt
```

Verify the whole stack (offline, no model downloads, no API calls):

```powershell
.\.venv\Scripts\python.exe verify_environment.py
```

### Gemini API key

```powershell
Copy-Item .env.example .env   # then set GEMINI_API_KEY=... in .env
```

The key is read from the environment only — never hardcode it in source or commit `.env` to Git.

### Notes & limitations

- `torch`/`torchvision` are intentionally **not** listed in `requirements.txt` with PyPI pins, because the CUDA wheels come from `https://download.pytorch.org/whl/cu130` (the PyPI Windows wheels are CPU-only). Install them with the index command above; `requirements.txt` records the verified versions for reference.
- If `pip install faiss-cpu` or `geopandas` fails on a future Python release, check for cp-tagged Windows wheels on PyPI; both currently ship prebuilt wheels for Python 3.13 (no compiler or conda needed).
- CPU-only fallback (no NVIDIA GPU): `pip install torch torchvision` from PyPI instead of step 1.

---

## Demo Credentials

Sign in from the **User Login** tab with the email (or the `userId`) and password below. The login page also has Quick Demo Sign-In buttons.

| Role | Email | User ID | Password |
| :--- | :--- | :--- | :--- |
| **Recipient (Individual)** | `aarav.sharma@example.in` | `USR-BPL-1042` | `arogyax123` |
| **Seller / Donor (NGO)** | `equipment@sewacare.org.in` | `NGO-BPL-2081` | `arogyax123` |
| **Seller / Donor (Organisation)** | `assets@narmadaclinic.in` | `ORG-IND-3110` | `arogyax123` |
| **Administrator** | `admin@arogyax.in` | `ADM-ARX-0001` | `admin123` |

---

## Team & Academic Context
- **Institution:** VIT Bhopal University
- **Supervisor:** Dr. Ajeet Singh
- **Contributors:** Pushkar Priyadarshi, Vanshika Chaudhary, Chestha Agarwal, Aman Kalyankar, Mohak Gupta, Vansh Pratap Singh Lodhi
