#!/usr/bin/env node
/* 12-21 jsdom test: the level-of-work chart's live dot is a slider that drives the after-launch row (sample-report.html).
   Sets the slider by keyboard (End / Home / arrows) and by pointer drag, and checks the row's card index ("key · N of 7"),
   the slider's aria-valuenow/valuetext, and that a drag past the right edge runs into the next industry (tab + ?industry=).
   jsdom has no layout, so cards are stubbed 400px apart and scrollLeft/scrollTo are stubbed on the row.
   Run: NODE_PATH=<dir with jsdom> node tools/pg_live_slider_test.js [path/to/sample-report.html]   (exit 0 = pass) */
"use strict";
const fs = require("fs"), path = require("path");
let JSDOM, VirtualConsole;
try { ({ JSDOM, VirtualConsole } = require("jsdom")); } catch (e) { console.log("SKIP: jsdom not installed (set NODE_PATH)"); process.exit(0); }
const file = process.argv[2] || path.join(__dirname, "..", "sample-report.html");
const CARD = 400, PLOT = 1000;
const vc = new VirtualConsole();
const dom = new JSDOM(fs.readFileSync(file, "utf8"), {
  url: "http://127.0.0.1:8818/sample-report.html", runScripts: "dangerously", pretendToBeVisual: true, virtualConsole: vc,
  beforeParse(w) {
    w.matchMedia = () => ({ matches: false, addListener() {}, removeListener() {}, addEventListener() {}, removeEventListener() {} });
    w.IntersectionObserver = class { observe() {} unobserve() {} disconnect() {} };
    w.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} };
    w.fetch = () => Promise.reject(new Error("no network in test"));
    w.scrollTo = () => {}; w.scrollBy = () => {};
    const H = w.HTMLElement.prototype;
    H.scrollIntoView = function () {};
    const isCard = (el) => el.parentElement && el.parentElement.classList.contains("lc-track") && el.matches("article.ph");
    Object.defineProperty(H, "offsetLeft", { configurable: true, get() {
      if (!isCard(this)) return 0; return [...this.parentElement.querySelectorAll(":scope > article.ph")].indexOf(this) * CARD; } });
    Object.defineProperty(H, "scrollLeft", { configurable: true, get() { return this._sl || 0; },
      set(v) { const o = this._sl || 0; this._sl = Math.max(0, +v || 0); if (this._sl !== o) w.setTimeout(() => this.dispatchEvent(new w.Event("scroll")), 0); } });
    Object.defineProperty(H, "scrollWidth", { configurable: true, get() { return this.classList.contains("lc-track") ? this.querySelectorAll(":scope > article.ph").length * CARD : 0; } });
    Object.defineProperty(H, "clientWidth", { configurable: true, get() { return this.classList.contains("lc-track") ? CARD : 0; } });
    w.Element.prototype.scrollTo = function (o) { if (o && typeof o === "object") this.scrollLeft = o.left; };
    const gbr = w.Element.prototype.getBoundingClientRect;
    w.Element.prototype.getBoundingClientRect = function () {
      if (this.classList && this.classList.contains("pg-bd-plot")) return { left: 0, top: 0, right: PLOT, bottom: 400, width: PLOT, height: 400, x: 0, y: 0 };
      return gbr.call(this);
    };
    if (!w.PointerEvent) w.PointerEvent = class extends w.MouseEvent { constructor(t, i) { super(t, i); this.pointerId = (i && i.pointerId) || 1; } };
    H.setPointerCapture = function () {}; H.releasePointerCapture = function () {};
  },
});
const w = dom.window, d = w.document, wait = (ms) => new Promise((r) => setTimeout(r, ms));
let fails = 0;
function ok(c, msg) { console.log((c ? "ok   " : "FAIL ") + msg); if (!c) fails++; }
const at = () => d.querySelector("#lc .lc-at").textContent.trim();
const dot = () => d.querySelector('#oceans .sp-panel:not([hidden]) .pg-lv-dot[role="slider"]');
const tab = () => d.querySelector("#oceans .sp-tabs .ic[aria-selected=true]").getAttribute("data-i");
const key = (el, k) => el.dispatchEvent(new w.KeyboardEvent("keydown", { key: k, bubbles: true, cancelable: true }));
const ptr = (el, t, x) => el.dispatchEvent(new w.PointerEvent(t, { clientX: x, clientY: 10, button: 0, pointerId: 7, bubbles: true, cancelable: true }));
const SPAN = PLOT * 0.87 * 0.95 / 6; // px per card on the plot

(async () => {
  await wait(1500);
  let s = dot();
  ok(!!s, "live dot is a slider on the shown panel");
  if (!s) process.exit(1);
  ok(s.tabIndex === 0 && s.getAttribute("aria-valuemin") === "1" && s.getAttribute("aria-valuemax") === "7", "tabindex 0, aria-valuemin 1, aria-valuemax 7");
  ok(at() === "ai · 1 of 7" && s.getAttribute("aria-valuenow") === "1", "starts on ai card 1 (" + at() + ")");

  key(s, "End"); await wait(900);
  ok(at() === "ai · 7 of 7", "End -> row on card 7 (" + at() + ")");
  ok(s.getAttribute("aria-valuenow") === "7" && s.getAttribute("aria-valuetext") === "ai, card 7 of 7", "slider value 7, text 'ai, card 7 of 7' (" + s.getAttribute("aria-valuetext") + ")");

  key(s, "ArrowLeft"); await wait(900);
  ok(at() === "ai · 6 of 7" && s.getAttribute("aria-valuenow") === "6", "ArrowLeft -> card 6 (" + at() + ")");
  key(s, "Home"); await wait(900);
  ok(at() === "ai · 1 of 7" && s.getAttribute("aria-valuenow") === "1", "Home -> card 1 (" + at() + ")");

  // drag the dot three cards right: the row follows while dragging, then snaps on release
  ptr(s, "pointerdown", 100); ptr(s, "pointermove", 100 + SPAN * 1.2); await wait(60);
  ok(at() === "ai · 2 of 7", "mid-drag, counter follows the card passed (" + at() + ")");
  const sl = d.querySelector("#lc .lc-track").scrollLeft;
  ok(sl > CARD && sl < 2 * CARD, "mid-drag, row scrollLeft is continuous between cards (" + Math.round(sl) + ")");
  ptr(s, "pointermove", 100 + SPAN * 2.8); ptr(s, "pointerup", 100 + SPAN * 2.8); await wait(900);
  ok(at() === "ai · 4 of 7" && s.getAttribute("aria-valuenow") === "4", "release snaps to card 4 (" + at() + ")");
  ok(d.querySelector("#lc .lc-track").scrollLeft === 3 * CARD, "row on card 4's stop after release");

  // drag past the right edge: runs into the next industry's card 1
  ptr(s, "pointerdown", 100); ptr(s, "pointermove", 100 + SPAN * 3.7); await wait(200);
  ok(tab() === "train", "past the right edge -> next industry tab (" + tab() + ")");
  ok(/[?&]industry=train\b/.test(w.location.search), "?industry= follows (" + w.location.search + ")");
  ptr(s, "pointerup", 100 + SPAN * 3.7); await wait(900);
  ok(at() === "train · 1 of 7", "lands on train card 1 (" + at() + ")");
  s = dot();
  ok(s && s.getAttribute("aria-valuetext") === "train, card 1 of 7", "new panel's slider reads train, card 1 of 7");

  // past the left edge: previous industry's card 7
  ptr(s, "pointerdown", 500); ptr(s, "pointermove", 500 - SPAN * 0.7); ptr(s, "pointerup", 500 - SPAN * 0.7); await wait(900);
  ok(tab() === "ai" && at() === "ai · 7 of 7", "past the left edge -> ai card 7 (" + tab() + ", " + at() + ")");

  console.log(fails ? fails + " FAILED" : "all passed");
  process.exit(fails ? 1 : 0);
})();
