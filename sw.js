// io-threads.com site worker (2026-12-04). Makes repeat visits fast without ever showing a stale page:
// - pages: network first, so a publish shows at once; the cached copy is used only when the network fails (offline);
// - stamped files (?v=…), fonts and images: cache first, since they never change under the same URL.
// Leaves alone: iolin/ (it has its own worker), the signed-in pages, other sites (except Google Fonts), anything not GET.
// To switch it off: replace this file with one that calls self.registration.unregister() and deletes the "site-" caches.
const PAGES = "site-pages-v1", FILES = "site-files-v1", MAX_FILES = 150;
const SKIP = /^\/(iolin\/|ops\.html|app\.html|login\.html)/;
const FILE = /\.(woff2?|png|jpe?g|webp|avif|gif|svg|ico)$/i;

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys()
    .then((ks) => Promise.all(ks.filter((k) => k.startsWith("site-") && k !== PAGES && k !== FILES).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

function trim(c) {
  return c.keys().then((ks) => Promise.all(ks.slice(0, Math.max(0, ks.length - MAX_FILES)).map((k) => c.delete(k))));
}

function cacheFirst(req) {
  return caches.open(FILES).then((c) => c.match(req).then((hit) => hit || fetch(req).then((r) => {
    if (r.ok || r.type === "opaque") c.put(req, r.clone()).then(() => trim(c));
    return r;
  })));
}

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin === location.origin) {
    if (SKIP.test(url.pathname)) return;
    if (req.mode === "navigate") {
      e.respondWith(fetch(req).then((r) => {
        if (r.ok) { const copy = r.clone(); caches.open(PAGES).then((c) => c.put(url.pathname, copy)); }
        return r;
      }).catch(() => caches.match(url.pathname).then((hit) => hit || Response.error())));
      return;
    }
    if (/(^|&)v=/.test(url.search) || FILE.test(url.pathname)) e.respondWith(cacheFirst(req));
    return;
  }
  if (url.hostname === "fonts.gstatic.com" || url.hostname === "fonts.googleapis.com") e.respondWith(cacheFirst(req));
});
