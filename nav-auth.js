/* Header for signed-in members: "Log in" becomes "Account" and "Join now" hides (from the saved session alone, no network).
   iolin appears only for paid members and admins, after one read of the member's own row (see below). */
(function () {
  try {
    var K = "sb-tckvatqkjfrvavleunzk-auth-token", raw = sessionStorage.getItem(K) || localStorage.getItem(K);
    var s = raw && JSON.parse(raw);
    if (!s || !s.refresh_token) return;
  } catch (e) { return; }
  document.querySelectorAll("header a.login").forEach(function (a) {
    a.href = "app.html"; a.lastChild.textContent = "Account";
    if (/app\.html$/.test(location.pathname)) a.setAttribute("aria-current", "page");
  });
  document.querySelectorAll('header a.btn.solid[href="join.html"]').forEach(function (a) { a.style.display = "none"; });
  document.documentElement.setAttribute("data-signedin", "1");
  // iolin shows only for paid members and admins (2026-12-02, operator: free accounts don't see it). Same rule as the
  // iolin-app function: Builder/Buyer/Partner/Lifetime, active or past_due, or role admin. One read of the member's own row
  // (RLS), cached 10 minutes for this tab; any failure (expired sign-in, offline) leaves iolin hidden.
  var URL = "https://tckvatqkjfrvavleunzk.supabase.co", PUB = "sb_publishable_q1qGRS3znQOnod-6whZONg_OrhNQVwJ";
  var PAID = ["Builder", "Buyer", "Partner", "Lifetime"], CK = "iot-iolin-ok", uid = (s.user && s.user.id) || "";
  function show(ok) {
    if (!ok) return;
    document.documentElement.setAttribute("data-iolin", "1");
    document.querySelectorAll("header nav.nav").forEach(function (nav) {
      if (nav.querySelector("a[data-looop]")) return;
      var a = document.createElement("a"); a.href = "iolin/"; a.setAttribute("data-looop", ""); a.textContent = "iolin";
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
  fetch(URL + "/rest/v1/members?select=plan,status,role", { headers: { apikey: PUB, Authorization: "Bearer " + s.access_token } })
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (rows) {
      var m = rows && rows[0], ok = !!m && (m.role === "admin" || (PAID.indexOf(m.plan) >= 0 && (m.status === "active" || m.status === "past_due")));
      try { sessionStorage.setItem(CK, JSON.stringify({ u: uid, ok: ok, t: Date.now() })); } catch (e) { /* storage off */ }
      show(ok);
    })
    .catch(function () { /* stays hidden */ });
})();

