/* Site theme switch (Light / Dawn / Twilight / Dusk), pinned to the bottom right of every page.
   Light (white paper, ink, terracotta focus ring) is the default; Dawn is the kraft look; Dusk is the maroon look
   (dark scheme, no data-site); Twilight is the night-blue ocean. Light's colours are inline in every page (painted before this file loads); only the dock styling lives here. */
(function(){
  var KEY="iot-site-theme", NAMES=[["light","Light"],["dawn","Dawn"],["twilight","Twilight"],["dusk","Dusk"]], root=document.documentElement;
  function get(){try{var t=localStorage.getItem(KEY);return t==="dawn"||t==="twilight"||t==="dusk"?t:"light"}catch(x){return "light"}}
  var CSS=''
    +'.sitetheme.dock{position:fixed;right:calc(14px + env(safe-area-inset-right,0px));bottom:calc(14px + env(safe-area-inset-bottom,0px));z-index:60;margin:0;'
    +'padding:5px 6px 5px 12px;background:var(--sheet);border:1px solid var(--rule);border-radius:999px;box-shadow:0 6px 22px rgba(0,0,0,.14);font-size:12px;max-width:calc(100vw - 28px)}'
    +'.sitetheme.dock button{padding:3px 10px}'
    +'@media (max-width:480px){.sitetheme.dock span{display:none}.sitetheme.dock button{padding:3px 8px}}'
    +'@media print{.sitetheme.dock{display:none}}';
  (function(){var st=document.createElement("style");st.id="sitetheme-css";st.textContent=CSS;(document.head||root).appendChild(st)})();
  function apply(t){
    if(t==="dusk"){root.removeAttribute("data-site");root.setAttribute("data-theme","dark")}
    else{root.setAttribute("data-site",t);root.setAttribute("data-theme",t==="twilight"?"dark":"light")}
    var m=document.querySelector('meta[name="theme-color"]');
    if(m)m.setAttribute("content",t==="light"?"#F6F5F2":t==="dawn"?"#D9C7A7":t==="twilight"?"#0E2547":"#2A1416");
    document.querySelectorAll(".sitetheme button").forEach(function(b){b.setAttribute("aria-pressed",b.getAttribute("data-t")===t?"true":"false")});
  }
  function build(){
    var box=document.createElement("div");box.className="sitetheme dock";box.setAttribute("role","group");box.setAttribute("aria-label","Site theme");
    var l=document.createElement("span");l.textContent="Theme";box.appendChild(l);
    NAMES.forEach(function(n){var b=document.createElement("button");b.type="button";b.setAttribute("data-t",n[0]);b.textContent=n[1];
      b.addEventListener("click",function(){try{if(n[0]==="light")localStorage.removeItem(KEY);else localStorage.setItem(KEY,n[0])}catch(x){}apply(n[0])});box.appendChild(b)});
    document.body.appendChild(box);apply(get());
  }
  window.addEventListener("storage",function(e){if(e.key===KEY)apply(get())});   // other open tabs follow
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",build);else build();
})();
