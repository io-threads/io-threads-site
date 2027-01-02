/* New / Updated marks (operator 01-02, from the Apple "What's new" teardown): links in the header menus, the iola and
   API docs sidebars, and the solutions lists get a small mark when the page they open changed in the last 30 days.
   changes.json is written by tools/build_solutions.py from the changelog, so a mark always matches a changelog entry. */
(function () {
  var s = document.currentScript, base = new URL((s && s.getAttribute("src") || "new-marks.js").replace(/new-marks\.js.*$/, ""), location.href);
  var st = document.createElement("style"); st.id = "new-marks-css";
  st.textContent = ".nm{display:inline-block;margin-left:8px;padding:1px 7px;border-radius:99px;font:600 10.5px/1.5 var(--f-display,inherit);letter-spacing:.02em;vertical-align:middle;background:color-mix(in oklch,var(--accent,var(--l-hot,#D6337F)) 18%,transparent);color:var(--ink,var(--l-ink,inherit));white-space:nowrap}.nm.up{background:transparent;border:1px solid color-mix(in oklch,var(--accent,var(--l-hot,#D6337F)) 45%,transparent)}";
  document.head.appendChild(st);
  var map = null, norm = function (u) { try { var x = new URL(u, location.href); return x.origin + x.pathname.replace(/index\.html$/, "") + x.hash; } catch (e) { return ""; } };
  var mark = function () {
    if (!map) return;
    document.querySelectorAll("#nav a, nav.apinav-src a, .apinav-dlg a, .sm-p a.sm-i, .sm-p .sm-plain a, .sol-list a").forEach(function (a) {
      if (a.querySelector(".nm")) return; var k = map[norm(a.href)]; if (!k) return;
      var t = a.querySelector("b") || a.querySelector("span:not(.ah-m)") || a; var m = document.createElement("span"); m.className = "nm" + (k === "Updated" ? " up" : ""); m.textContent = k; t.appendChild(m);
    });
  };
  fetch(new URL("changes.json", base)).then(function (r) { return r.ok ? r.json() : {}; }).then(function (j) { map = {}; for (var k in j) map[norm(new URL(k, base).href)] = j[k]; mark(); }).catch(function () {});
  new MutationObserver(function () { if (map) mark(); }).observe(document.body, { childList: true, subtree: true });
})();
