/* API docs as pages (operator 01-02: "when you click on something open to a page, not a long list of scrolls").
   Every h2 with an id in the docs starts a page that runs to the next h2. The address says which page is open
   (api.html#pretrain), so links from the sidebar, the Developers menu and other pages open that page; an anchor inside a
   page (#ex-pretrain) opens its page and scrolls to it. Each page ends with Previous / Next. Without JavaScript, or with
   "Show all on one page", the docs read as one page as before. */
(function () {
  var main = document.getElementById("main"); if (!main) return;
  var stacks = main.querySelectorAll(".stack.docs"); if (!stacks.length) return;
  var pages = [];
  [].forEach.call(stacks, function (st) {
    var cur = null;
    [].slice.call(st.children).forEach(function (el) {
      if (el.tagName === "H2" && el.id) { cur = document.createElement("div"); cur.className = "dpage"; cur.setAttribute("data-page", el.id); st.insertBefore(cur, el); pages.push({ id: el.id, title: el.textContent.trim(), box: cur, section: st.closest("section") }); }
      if (cur) cur.appendChild(el);
    });
  });
  if (pages.length < 2) return;
  var head = main.querySelector(".page-head"), all = false;
  var byId = function (id) { if (!id) return null; var el = document.getElementById(id); return el && el.closest ? el.closest(".dpage") : null; };
  var nav = function (i) { var p = pages[i]; return p ? '<a href="#' + p.id + '" class="dp-' + (i < cur ? "prev" : "next") + '"><small>' + (i < cur ? "Previous" : "Next") + '</small><b>' + p.title.replace(/</g, "&lt;") + '</b></a>' : "<span></span>"; };
  var cur = 0;
  pages.forEach(function (p, i) { var f = document.createElement("nav"); f.className = "dp-pn"; f.setAttribute("aria-label", "Previous and next page"); p.box.appendChild(f); p.foot = f; });
  var st = document.createElement("style"); st.id = "api-pages-css";
  st.textContent = "html.dp-on .dpage{display:none}html.dp-on .dpage.on{display:block}html.dp-on main#main>section.dp-off{display:none}html.dp-on .page-head.dp-off{display:none}"
    + ".dp-pn{display:flex;justify-content:space-between;gap:16px;margin-top:56px;padding-top:20px;border-top:1px solid var(--rule)}html:not(.dp-on) .dp-pn{display:none}"
    + ".dp-pn a{display:grid;gap:2px;max-width:48%;padding:12px 16px;border:1px solid var(--rule);border-radius:10px;text-decoration:none;color:var(--ink)}.dp-pn a:hover{border-color:var(--accent)}.dp-pn .dp-next{text-align:right;margin-left:auto}"
    + ".dp-pn small{color:var(--muted);font-size:.8rem}.dp-pn b{font-weight:600}.dp-all{margin-top:14px;font-size:.9rem}.dp-all button{all:unset;cursor:pointer;color:var(--accent);text-decoration:underline;text-underline-offset:3px}";
  document.head.appendChild(st);
  var tail = document.createElement("p"); tail.className = "dp-all fine"; tail.innerHTML = '<button type="button">Show all on one page</button>';
  var show = function (i, anchor) {
    cur = i; document.documentElement.classList.add("dp-on");
    pages.forEach(function (p, j) { p.box.classList.toggle("on", j === i); p.foot.innerHTML = nav(i - 1) + nav(i + 1); });
    var sec = pages[i].section; [].forEach.call(main.querySelectorAll(":scope > section"), function (s) { s.classList.toggle("dp-off", s !== sec); });
    if (head) head.classList.toggle("dp-off", i !== 0);
    pages[i].foot.after(tail);
    document.title = (i ? pages[i].title.split(":")[0] + " · " : "") + "iolin API docs | io threads";
    [].forEach.call(document.querySelectorAll("nav.apinav-src a, .apinav-dlg a"), function (a) { var h = (a.getAttribute("href") || "").split("#"); var on = (h[0] === "" || /api\.html$/.test(h[0])) && byId(h[1]) === pages[i].box && (h[1] === pages[i].id || !document.querySelector('nav.apinav-src a[href$="#' + pages[i].id + '"]')); if (on) a.setAttribute("aria-current", "location"); else a.removeAttribute("aria-current"); });
    var t = anchor && anchor !== pages[i].id ? document.getElementById(anchor) : null;
    if (t) requestAnimationFrame(function () { var y = t.getBoundingClientRect().top + scrollY - ((document.querySelector("header.top") || {}).offsetHeight || 64) - 16; scrollTo({ top: y, behavior: "instant" }); }); else scrollTo({ top: 0, behavior: "instant" });
    dispatchEvent(new Event("resize"));   // charts inside a page that was hidden measure themselves again
  };
  var route = function () { if (all) return; var id = decodeURIComponent(location.hash.slice(1)), box = byId(id), i = box ? pages.findIndex(function (p) { return p.box === box; }) : 0; show(i < 0 ? 0 : i, id); };
  tail.querySelector("button").onclick = function () { all = true; document.documentElement.classList.remove("dp-on"); main.querySelectorAll(".dp-off").forEach(function (x) { x.classList.remove("dp-off"); }); };
  addEventListener("hashchange", function () { all = false; route(); });
  if ("scrollRestoration" in history) history.scrollRestoration = "manual";
  route(); addEventListener("load", function () { requestAnimationFrame(route); });   // after the browser's own jump to the anchor
})();
