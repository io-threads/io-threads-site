// iolin: the bridge page at /iolin/ and the members shell at /iolin/web/ (v3, 2027-01-02). The page (a sign-in shell; the app itself comes from the iolin-app function for paid plans) loads from the network first (so updates show at once) and falls back to the
// cached copy offline. The pinned WebLLM library (esm.run / jsDelivr) is cached after the first load. Model files
// are not touched here: WebLLM keeps them in its own cache.
const SHELL = "iolin-shell-v3", LIB = "iolin-lib-v1";
// What the shell needs to open its saved copy offline: the sign-in library and the site's auth and theme scripts.
const DEPS = ["../vendor/supabase-2.45.4.js", "../auth.js", "../theme.js", "../member-app.js"];   // v2: the page is now the members shell; v1 (the old public app) is deleted on activate

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(SHELL).then((c) => c.addAll(["./", "./web/", ...DEPS])).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys()
    .then((ks) => Promise.all(ks.filter((k) => k.startsWith("iolin-") && k !== SHELL && k !== LIB).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);

  // The page itself: network first, cached copy when offline.
  if (req.mode === "navigate" && url.origin === location.origin) {
    e.respondWith(fetch(req).then((r) => {
      if (r.ok) { const copy = r.clone(); caches.open(SHELL).then((c) => c.put(req.url.split("#")[0].split("?")[0], copy)); }
      return r;
    }).catch(() => caches.match(req, { ignoreSearch: true }).then((hit) => hit || caches.match(/\/web\//.test(url.pathname) ? "./web/" : "./"))));
    return;
  }

  // The shell's scripts: network first, the cached copy offline.
  if (url.origin === location.origin && DEPS.some((d) => url.pathname === new URL(d, location.href).pathname)) {
    e.respondWith(fetch(req).then((r) => { if (r.ok) { const copy = r.clone(); caches.open(SHELL).then((c) => c.put(req, copy)); } return r; })
      .catch(() => caches.match(req, { ignoreSearch: true })));
    return;
  }

  // The model library: versioned URLs, so cache first.
  if ((url.hostname === "esm.run" || url.hostname === "cdn.jsdelivr.net") && /web-llm|@mlc-ai/.test(url.pathname + url.search)) {
    e.respondWith(caches.open(LIB).then((c) => c.match(req).then((hit) => hit || fetch(req).then((r) => {
      if (r.ok && (r.type === "basic" || r.type === "cors")) c.put(req, r.clone());
      return r;
    }))));
  }
});
