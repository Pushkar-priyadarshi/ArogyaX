// ArogyaX service worker: keeps the static app shell available offline.
// API calls are never cached so data always comes from the server when online.
const CACHE = "arogyax-shell-v9";
const SHELL = [
  "index.html",
  "login.html",
  "recipient.html",
  "seller.html",
  "admin.html",
  "technician.html",
  "verify.html",
  "equipment.js",
  "styles.css",
  "api.js",
  "store.js",
  "i18n.js",
  "app.js",
  "login.js",
  "mock-data.js",
  "ai-widget.js",
  "ai-features.js",
  "logo.svg",
  "favicon.svg",
  "manifest.json"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE)
      .then((cache) => cache.addAll(SHELL))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/")) return; // network only for API
  event.respondWith(
    fetch(req)
      .then((res) => {
        if (res && res.ok) {
          const copy = res.clone();
          caches.open(CACHE).then((cache) => cache.put(req, copy)).catch(() => {});
        }
        return res;
      })
      .catch(() => caches.match(req, { ignoreSearch: true }).then((hit) => hit || Response.error()))
  );
});
