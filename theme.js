/* Site theme switch (Light / Dawn / Twilight / Dusk): iolin's top-right control (sunrise icon → choices) in every page header.
   Light (white paper, ink, terracotta focus ring) is the default; Dawn is the kraft look; Dusk is the maroon look
   (dark scheme, no data-site); Twilight is the night-blue ocean. Light's colours are inline in every page (painted before this file loads); only the dock styling lives here. */
(function(){
  var KEY="iot-site-theme", NAMES=[["light","Light"],["dawn","Dawn"],["twilight","Twilight"],["dusk","Dusk"]], root=document.documentElement;
  var PAGE=root.getAttribute("data-page-theme")||"light";   // a page may open in its own theme until the visitor picks one
  function get(){try{var t=localStorage.getItem(KEY);return t==="dawn"||t==="twilight"||t==="dusk"||t==="light"?t:PAGE}catch(x){return PAGE}}
  var CSS=''
    // the same control iolin has at its top right: a sunrise icon that opens the choices (icon + popover, no bar)
    +'.envtog.site{position:relative;display:inline-flex;align-items:center;margin-right:6px}'
    +'.envtog.site .eico{all:unset;cursor:pointer;display:grid;place-items:center;width:34px;height:34px;border-radius:9px;color:var(--muted)}'
    +'.envtog.site .eico:hover,.envtog.site.open .eico{background:var(--accent-soft,rgba(0,0,0,.06));color:var(--ink)}'
    +'.envtog.site .eico:focus-visible{outline:2px solid var(--ring);outline-offset:2px}'
    +'.envtog.site .eopts{display:none;position:absolute;top:calc(100% + 8px);right:0;z-index:80;gap:2px;padding:3px;background:var(--sheet);border:1px solid var(--rule);border-radius:10px;box-shadow:0 10px 28px rgba(0,0,0,.16);white-space:nowrap}'
    +'.envtog.site.open .eopts{display:flex}'
    +'.envtog.site .eopts button{all:unset;cursor:pointer;font-size:13px;line-height:1;padding:7px 10px;border-radius:7px;color:var(--muted)}'
    +'.envtog.site .eopts button:hover{color:var(--ink)}'
    +'.envtog.site .eopts button[aria-pressed="true"]{background:var(--ink);color:var(--paper)}'
    +'.envtog.site .eopts button:focus-visible{outline:2px solid var(--ring);outline-offset:1px}'
    +'.envtog.site.float{position:fixed;right:calc(14px + env(safe-area-inset-right,0px));bottom:calc(14px + env(safe-area-inset-bottom,0px));z-index:60;margin:0;background:var(--sheet);border:1px solid var(--rule);border-radius:12px;box-shadow:0 6px 22px rgba(0,0,0,.14)}'
    +'.envtog.site.float .eopts{top:auto;bottom:calc(100% + 8px)}'
    +'@media (max-width:560px){.envtog.site{margin-right:2px}.envtog.site .eico{width:30px;height:30px}.envtog.site:not(.float) .eopts{position:fixed;top:calc(64px + env(safe-area-inset-top,0px));left:16px;right:16px;justify-content:space-between}.envtog.site .eopts button{flex:1;text-align:center}}'
    +'@media print{.envtog.site{display:none}}';
  (function(){var st=document.createElement("style");st.id="sitetheme-css";st.textContent=CSS;(document.head||root).appendChild(st)})();
  function apply(t){
    if(t==="dusk"){root.removeAttribute("data-site");root.setAttribute("data-theme","dark")}
    else{root.setAttribute("data-site",t);root.setAttribute("data-theme",t==="twilight"?"dark":"light")}
    var m=document.querySelector('meta[name="theme-color"]');
    if(m)m.setAttribute("content",t==="light"?"#F6F5F2":t==="dawn"?"#D9C7A7":t==="twilight"?"#0E2547":"#2A1416");
    document.querySelectorAll(".envtog.site .eopts button").forEach(function(b){b.setAttribute("aria-pressed",b.getAttribute("data-t")===t?"true":"false")});
  }
  function build(){
    // 12-20: pages draw the same control inline right after </header> (#hdr-early), so it is in place at first paint and the nav
    // no longer shifts when this file runs; here it is only wired up. Pages without that block still get it built here.
    var tog=document.querySelector(".envtog.site"),made=!tog,btn,box;
    if(tog&&tog.hasAttribute("data-wired"))return;
    if(made){
      tog=document.createElement("span");tog.className="envtog site";
      btn=document.createElement("button");btn.type="button";btn.className="eico";btn.setAttribute("aria-expanded","false");btn.setAttribute("aria-label","Site theme");btn.title="Theme";
      btn.innerHTML='<svg viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M2 13h16" stroke-linecap="round"/><circle cx="10" cy="13" r="4"/><path d="M10 4.5V6M4.6 7.6l1 1M15.4 7.6l-1 1" stroke-linecap="round"/></svg>';
      box=document.createElement("span");box.className="eopts";box.setAttribute("role","group");box.setAttribute("aria-label","Site theme");
      NAMES.forEach(function(n){var b=document.createElement("button");b.type="button";b.setAttribute("data-t",n[0]);b.textContent=n[1];box.appendChild(b)});
    }else{btn=tog.querySelector(".eico");box=tog.querySelector(".eopts")}
    tog.setAttribute("data-wired","");
    [].forEach.call(box.querySelectorAll("button[data-t]"),function(b){var t=b.getAttribute("data-t");
      b.addEventListener("click",function(){try{localStorage.setItem(KEY,t)}catch(x){}apply(t);close()})});
    function close(){tog.classList.remove("open");btn.setAttribute("aria-expanded","false")}
    btn.addEventListener("click",function(e){e.stopPropagation();var o=tog.classList.toggle("open");btn.setAttribute("aria-expanded",String(o))});
    document.addEventListener("click",function(e){if(!tog.contains(e.target))close()});
    document.addEventListener("keydown",function(e){if(e.key==="Escape"&&tog.classList.contains("open")){close();btn.focus()}});
    if(made){
      tog.appendChild(btn);tog.appendChild(box);
      var login=document.querySelector("header a.login");                 // top right, before "Log in", like iolin
      if(login&&login.parentNode)login.parentNode.insertBefore(tog,login);else{tog.classList.add("float");document.body.appendChild(tog)}
    }
    apply(get());
  }
  window.addEventListener("storage",function(e){if(e.key===KEY)apply(get())});   // other open tabs follow
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",build);else build();
})();
/* 2026-12-04: the site worker (sw.js) caches stamped files, fonts and images for fast repeat visits; pages stay network first.
   iolin registers its own worker for /iolin/. */
if("serviceWorker" in navigator&&location.protocol==="https:"&&!/^\/iolin\//.test(location.pathname))addEventListener("load",function(){navigator.serviceWorker.register("/sw.js").catch(function(){})});
