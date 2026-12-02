/* Header for signed-in members: "Log in" becomes "Account", "Join now" hides and iolin appears. Reads only the saved session's presence
   (no network, no library), so it can be wrong for an expired session; the Account page checks properly. */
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
  // iolin is in the header only for signed-in people (2026-12-02, operator); the app itself checks the plan.
  document.querySelectorAll('header nav.nav').forEach(function (nav) {
    if (nav.querySelector("a[data-looop]")) return;
    var a = document.createElement("a"); a.href = "iolin/"; a.setAttribute("data-looop", ""); a.textContent = "iolin";
    if (/\/(iolin\/|looop\.html)/.test(location.pathname)) a.setAttribute("aria-current", "page");
    nav.insertBefore(a, nav.firstElementChild);
  });
})();

