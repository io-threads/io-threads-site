/* load_jitter.js: how much a page jumps while it loads. Paste into Chrome DevTools (Console or Sources > Snippets)
   on any io-threads.com page, or run it through Claude in Chrome's javascript tool. Nothing is sent anywhere.

   It reloads the CURRENT page in a full-window iframe (same origin, so it can watch from the first frame) and
   reports over the first 5 s:
     cls          cumulative layout shift (PerformanceObserver "layout-shift", shifts without recent input)
     top_shifts   the 5 largest shifts, with time and the selectors of the elements that moved
     long_tasks   main-thread tasks over 50 ms (count, total ms, the 5 longest)
     oceans       ms from navigation start until #oceans is visible (visibility not hidden, opacity 1),
                  or null if the page has no #oceans
     verdict      "good" when cls < 0.1, else "jitter"

   Options (set before pasting, all optional):
     window.LOAD_JITTER = {url: "sample-report.html?industry=train", ms: 5000, target: "#oceans"}
   The returned promise resolves to the report object (the javascript tool prints it); it is also printed with
   console.table and kept on window.loadJitterReport. Use a normal (not throttled) tab unless comparing on purpose. */
(function () {
  var O = window.LOAD_JITTER || {}, MS = O.ms || 5000, TARGET = O.target || "#oceans";
  var url = O.url ? new URL(O.url, location.href).href : location.href;
  function sel(n) {
    if (!n || n.nodeType !== 1) return n && n.nodeName ? n.nodeName.toLowerCase() : "?";
    var out = [];
    for (var e = n, d = 0; e && e.nodeType === 1 && d < 4; e = e.parentElement, d++) {
      var s = e.tagName.toLowerCase();
      if (e.id) { out.unshift(s + "#" + e.id); break; }
      var c = (e.getAttribute("class") || "").trim().split(/\s+/).filter(Boolean).slice(0, 2);
      if (c.length) s += "." + c.join(".");
      out.unshift(s);
    }
    return out.join(" > ");
  }
  return new Promise(function (done) {
    var f = document.createElement("iframe");
    f.setAttribute("style", "position:fixed;inset:0;width:100vw;height:100vh;border:0;z-index:2147483647;background:#fff");
    var shifts = [], longs = [], seen = null, opaque = null, start = performance.now(), w = null, wd = null;
    function hook() {
      try {
        var cw = f.contentWindow, cd = f.contentDocument;   /* the WindowProxy survives navigation; the document does not */
        if (!cw || !cd || cd === wd || cd.URL === "about:blank" || !cw.PerformanceObserver) return;
        w = cw; wd = cd; shifts.length = 0; longs.length = 0;
        new cw.PerformanceObserver(function (l) {
          l.getEntries().forEach(function (e) {
            if (e.hadRecentInput) return;
            shifts.push({ t: Math.round(e.startTime), value: +e.value.toFixed(4),
              nodes: (e.sources || []).map(function (s) { return sel(s.node); }).join(" | ") });
          });
        }).observe({ type: "layout-shift", buffered: true });
        try {
          new cw.PerformanceObserver(function (l) {
            l.getEntries().forEach(function (e) { longs.push({ t: Math.round(e.startTime), ms: Math.round(e.duration) }); });
          }).observe({ type: "longtask", buffered: true });
        } catch (x) {}
      } catch (x) {}
    }
    function poll() {
      hook();
      try {
        var d = f.contentDocument, el = d && d.querySelector(TARGET), now = w ? Math.round(w.performance.now()) : null;
        if (el && now != null) {
          var cs = w.getComputedStyle(el), r = el.getBoundingClientRect();
          var vis = cs.visibility !== "hidden" && cs.display !== "none" && r.height > 0;
          if (vis && seen == null) seen = now;
          if (vis && opaque == null && parseFloat(cs.opacity) >= 0.99) opaque = now;
        }
      } catch (x) {}
      if (performance.now() - start < MS + 500) requestAnimationFrame(poll); else finish();
    }
    function finish() {
      var hasTarget = false;
      try { hasTarget = !!f.contentDocument.querySelector(TARGET); } catch (x) {}
      var early = shifts.filter(function (s) { return s.t <= MS; });
      var cls = +early.reduce(function (a, s) { return a + s.value; }, 0).toFixed(4);
      var lt = longs.filter(function (l) { return l.t <= MS; });
      var rep = {
        url: url, window_ms: MS, cls: cls, verdict: cls < 0.1 ? "good" : "jitter",
        shifts: early.length,
        top_shifts: early.slice().sort(function (a, b) { return b.value - a.value; }).slice(0, 5),
        long_tasks: { count: lt.length, total_ms: lt.reduce(function (a, l) { return a + l.ms; }, 0),
          longest: lt.slice().sort(function (a, b) { return b.ms - a.ms; }).slice(0, 5) },
        oceans: hasTarget ? { target: TARGET, visible_ms: seen, fully_shown_ms: opaque } : null
      };
      f.remove();
      window.loadJitterReport = rep;
      console.log("load_jitter", url, "CLS", cls, rep.verdict, rep.oceans ? TARGET + " visible at " + seen + " ms" : "(no " + TARGET + ")");
      if (rep.top_shifts.length) console.table(rep.top_shifts);
      if (lt.length) console.table(rep.long_tasks.longest);
      done(rep);
    }
    f.addEventListener("load", hook);
    f.src = url;
    document.body.appendChild(f);
    requestAnimationFrame(poll);
  });
})();
