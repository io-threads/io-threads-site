"use strict";
/* 12-21 jsdom smoke: every industry tab's 3 "What each plan runs" boxes have an svg with one node per list item, lines in pipeline order,
   a visually hidden list, a caption, and a tooltip on focus / tap (tap toggles, tap elsewhere closes).
   Run: NODE_PATH=<dir with jsdom> node tools/plan_graph_test.js sample-report.html   (exit 0 = pass) */
const fs=require("fs");let JSDOM,VirtualConsole;try{({JSDOM,VirtualConsole}=require("jsdom"))}catch(e){console.log("SKIP: jsdom not installed (set NODE_PATH)");process.exit(0)}
const file=process.argv[2]||require("path").join(__dirname,"..","sample-report.html");const vc=new VirtualConsole();const errs=[];vc.on("jsdomError",e=>errs.push(String(e&&e.message||e)));
const dom=new JSDOM(fs.readFileSync(file,"utf8"),{url:"http://127.0.0.1:8818/sample-report.html",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addListener(){},removeListener(){},addEventListener(){},removeEventListener(){}});
  w.IntersectionObserver=class{observe(){}unobserve(){}disconnect(){}};w.ResizeObserver=class{observe(){}unobserve(){}disconnect(){}};
  w.fetch=()=>Promise.reject(new Error("no net"));w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=function(){};w.Element.prototype.scrollTo=function(){};}});
const w=dom.window,d=w.document;let fail=0;const ok=(c,m)=>{if(!c){fail++;console.log("FAIL",m)}};
w.addEventListener("load",()=>setTimeout(()=>{
 const panels=[...d.querySelectorAll("#oceans .sp-panel")];console.log("panels",panels.length);ok(panels.length===9,"9 panels");
 panels.forEach(p=>{const k=p.getAttribute("data-i");const bars=[...p.querySelectorAll(".pg-more .lc-bar")];ok(bars.length===3,k+" 3 bars");
  bars.forEach(b=>{const ul=b.querySelector(":scope>ul");const n=ul.querySelectorAll(":scope>li").length;const svg=b.querySelector(".pgn-g svg");
   const dots=svg?svg.querySelectorAll("circle.pgn-dot").length:0,btns=b.querySelectorAll(".pgn-b").length;
   ok(ul.classList.contains("pgn-sr"),k+" list hidden");ok(svg&&dots===n&&btns===n,k+" "+b.className+" nodes "+dots+"/"+btns+" vs "+n);
   ok(svg.querySelectorAll("line.pgn-e:not(.x)").length===n-1,k+" pipeline lines");ok(svg.querySelectorAll("circle.pgn-hub").length===1,k+" hub");
   ok(b.querySelector(".lc-bh .plan-tag")||b.classList.contains("fits"),k+" plan tag kept");
   const cap=b.querySelector(".pgn-cap").textContent;ok(/^\d+ (calls|tools) · hover a node/.test(cap),"cap "+cap);
   [...b.querySelectorAll(".pgn-b")].forEach(bt=>{ok(bt.getAttribute("aria-label"),"aria-label");bt.focus();const t=b.querySelector(".pgn-tip");
    ok(t&&!t.hidden&&t.textContent.indexOf(bt.getAttribute("data-n"))===0,k+" tip on focus "+bt.getAttribute("aria-label"));});
   d.body.focus();if(d.activeElement&&d.activeElement.blur)d.activeElement.blur();ok(b.querySelector(".pgn-tip").hidden,k+" tip hides on blur");
  });});
 // drag rotates: node positions move after a 60px pointer drag, and the drag does not open a tooltip
 { const g=d.querySelector("#oceans .sp-panel .pg-more .lc-bar.pre .pgn-g"),b0=g.querySelector(".pgn-b"),x0=b0.style.left;
   const PE=w.PointerEvent||w.MouseEvent;g.dispatchEvent(new PE("pointerdown",{bubbles:true,clientX:10,clientY:10,button:0}));
   w.dispatchEvent(new PE("pointermove",{clientX:70,clientY:10}));w.dispatchEvent(new PE("pointerup",{clientX:70,clientY:10}));
   ok(g.querySelector(".pgn-b").style.left!==x0,"drag rotates ("+x0+" -> "+g.querySelector(".pgn-b").style.left+")");
   b0.dispatchEvent(new w.MouseEvent("click",{bubbles:true}));ok(g.closest(".lc-bar").querySelector(".pgn-tip").hidden,"click after drag suppressed"); }
 // tap toggle
 const bt=d.querySelector("#oceans .sp-panel .pg-more .lc-bar.post .pgn-b:last-of-type");const tip=bt.closest(".lc-bar").querySelector(".pgn-tip");
 bt.dispatchEvent(new w.MouseEvent("click",{bubbles:true}));ok(!tip.hidden,"tap opens");console.log("tip:",tip.textContent);
 d.body.dispatchEvent(new w.MouseEvent("click",{bubbles:true}));ok(tip.hidden,"tap elsewhere closes");
 bt.dispatchEvent(new w.MouseEvent("click",{bubbles:true}));bt.dispatchEvent(new w.MouseEvent("click",{bubbles:true}));ok(tip.hidden,"tap toggles");
 const kinds=[...d.querySelectorAll("#oceans .sp-panel .pg-more")][0].querySelectorAll(".pgn-b");console.log([...kinds].map(b=>b.dataset.k+":"+b.dataset.n).join(" | "));
 console.log("errors:",errs.filter(e=>!/no net|Not implemented/.test(e)).slice(0,5));
 console.log(fail?("FAILS "+fail):"PASS");process.exit(fail?1:0)},300));
