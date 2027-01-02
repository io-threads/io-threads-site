/* Dev view switch (2026-12-02, operator): on a local preview (127.0.0.1, localhost) a small switch at the bottom left shows
   the page three ways in one window: Admin (signed in as an admin: Account, no Join now, iolin shown), Public (a visitor
   who isn't signed in) and Production (the same page live on io-threads.com, framed over this one). It never runs on
   io-threads.com, and nothing here signs anyone in: Admin only changes what this preview shows. */
(function () {
  if (!/^(127\.0\.0\.1|localhost|\[::1\])$/.test(location.hostname)) return;
  if (navigator.webdriver) return;   // automated runs (CI smoke tests) always see the public site
  var KEY = "iot-devview", mode = "admin";
  try { mode = localStorage.getItem(KEY) || "admin"; } catch (e) { /* storage off */ }
  var h = document.documentElement, base = (document.querySelector('header a.mark') || {}).getAttribute ? document.querySelector('header a.mark').getAttribute("href") : "./";
  var root = /^\.\.\//.test(base || "") ? "../" : "";
  function admin() {
    document.querySelectorAll("header a.login").forEach(function (a) { a.href = root + "app.html"; a.lastChild.textContent = "Account"; });
    document.querySelectorAll('header a.btn.solid[href$="join.html"]').forEach(function (a) { a.style.display = "none"; });
    h.setAttribute("data-signedin", "1"); h.setAttribute("data-iolin", "1");
    document.querySelectorAll("header nav.nav").forEach(function (nav) {
      if (nav.querySelector("a[data-looop]")) return;
      var a = document.createElement("a"); a.href = root + "iolin/web/"; a.setAttribute("data-looop", ""); a.textContent = "iolin";
      if (/\/(iolin\/|looop\.html)/.test(location.pathname)) a.setAttribute("aria-current", "page");
      nav.insertBefore(a, nav.firstElementChild);
    });
    try { document.dispatchEvent(new CustomEvent("iot:iolin")); } catch (e) { /* old browser */ }
  }
  var frame = null;
  function prod(on) {
    if (!on) { if (frame) { frame.remove(); frame = null; } return; }
    if (frame) return;
    frame = document.createElement("iframe");
    frame.src = "https://io-threads.com" + location.pathname + location.search + location.hash;
    frame.title = "io-threads.com (production)";
    frame.style.cssText = "position:fixed;inset:0;width:100%;height:100%;border:0;z-index:2147483000;background:#fff";
    document.body.appendChild(frame);
  }
  var bar = document.createElement("div");
  bar.setAttribute("role", "group"); bar.setAttribute("aria-label", "Preview view");
  bar.style.cssText = "position:fixed;left:12px;bottom:12px;z-index:2147483600;display:flex;gap:2px;padding:3px;border-radius:999px;background:rgba(14,19,29,.86);" +
    "box-shadow:0 6px 20px rgba(0,0,0,.35);font:600 11px/1 ui-monospace,Menlo,monospace;letter-spacing:.04em";
  [["admin", "Dev · admin"], ["public", "Dev · public"], ["prod", "Production"]].forEach(function (m) {
    var b = document.createElement("button"); b.type = "button"; b.textContent = m[1]; b.setAttribute("data-m", m[0]);
    b.style.cssText = "all:unset;cursor:pointer;padding:6px 10px;border-radius:999px;color:#C9D9FF";
    b.addEventListener("click", function () {
      try { localStorage.setItem(KEY, m[0]); } catch (e) { /* storage off */ }
      if (m[0] === "prod") { mode = "prod"; paint(); prod(true); } else { location.reload(); }
    });
    bar.appendChild(b);
  });
  function paint() { [].forEach.call(bar.children, function (b) { var on = b.getAttribute("data-m") === mode;
    b.style.background = on ? "#9DBBFF" : "transparent"; b.style.color = on ? "#0E131D" : "#C9D9FF"; b.setAttribute("aria-pressed", String(on)); }); }
  document.body.appendChild(bar); paint();
  if (mode === "admin") admin(); else if (mode === "prod") prod(true);
})();
/* Header for signed-in members: "Log in" becomes "Account" and "Join now" hides (from the saved session alone, no network).
   iolin appears only for paid members and admins, after one read of the member's own row (see below). */
(function () {
  var R = /\/(iolin|verify)\//.test(location.pathname) ? "../" : "";   // pages one folder down
  try {
    var K = "sb-tckvatqkjfrvavleunzk-auth-token", raw = sessionStorage.getItem(K) || localStorage.getItem(K);
    var s = raw && JSON.parse(raw);
    if (!s || !s.refresh_token) return;
  } catch (e) { return; }
  document.querySelectorAll("header a.login").forEach(function (a) {
    a.href = R + "app.html"; a.lastChild.textContent = "Account";
    if (/app\.html$/.test(location.pathname)) a.setAttribute("aria-current", "page");
  });
  document.querySelectorAll('header a.btn.solid[href="join.html"]').forEach(function (a) { a.style.display = "none"; });
  document.documentElement.setAttribute("data-signedin", "1");
  // iolin is a paid LICENSE, granted after a Diagnostic (2026-12-10, operator: not included with any plan). Same rule as the
  // iolin-app function: role admin, or members.iolin_licensed === true. One read of the member's own row (RLS), cached 10
  // minutes for this tab; any failure (expired sign-in, offline, column not deployed yet) leaves iolin hidden. Fail-closed.
  var URL = "https://tckvatqkjfrvavleunzk.supabase.co", PUB = "sb_publishable_q1qGRS3znQOnod-6whZONg_OrhNQVwJ";
  var CK = "iot-iolin-ok", uid = (s.user && s.user.id) || "";
  function show(ok) {
    if (!ok) return;
    document.documentElement.setAttribute("data-iolin", "1");
    document.querySelectorAll("header nav.nav").forEach(function (nav) {
      if (nav.querySelector("a[data-looop]")) return;
      var a = document.createElement("a"); a.href = R + "iolin/web/"; a.setAttribute("data-looop", ""); a.textContent = "iolin";
      if (/\/(iolin\/|looop\.html)/.test(location.pathname)) a.setAttribute("aria-current", "page");
      nav.insertBefore(a, nav.firstElementChild);
    });
    try { document.dispatchEvent(new CustomEvent("iot:iolin")); } catch (e) { /* old browser */ }
  }
  try {
    var c = JSON.parse(sessionStorage.getItem(CK) || "null");
    if (c && c.u === uid && Date.now() - c.t < 600000) { show(c.ok); return; }
  } catch (e) { /* no cache */ }
  if (!s.access_token || !window.fetch) return;
  var H = { apikey: PUB, Authorization: "Bearer " + s.access_token };
  function read(sel) { return fetch(URL + "/rest/v1/members?select=" + sel, { headers: H }).then(function (r) { return r.ok ? r.json() : null; }); }
  // Prefer the license flag; if the column isn't deployed yet the request errors, so fall back to role only (still fail-closed).
  read("role,iolin_licensed").then(function (rows) { return rows === null ? read("role") : rows; })
    .then(function (rows) {
      var m = rows && rows[0], ok = !!m && (m.role === "admin" || m.iolin_licensed === true);
      try { sessionStorage.setItem(CK, JSON.stringify({ u: uid, ok: ok, t: Date.now() })); } catch (e) { /* storage off */ }
      show(ok);
    })
    .catch(function () { /* stays hidden */ });
})();

