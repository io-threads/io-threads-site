// SPDX-License-Identifier: Apache-2.0
// iola: three free web components from the io threads design library. No build step, no dependencies, no network calls of its own.
//   Load this file with a script tag, then:  <io-timeline src="record.json"></io-timeline>   or   el.data = {...}
// Recolour with CSS variables on any parent: --io-ink, --io-sheet, --io-rule, --io-muted, --io-accent-1 (focus rings).
(() => {
  const esc = v => String(v ?? "").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
  const CSS = `:host{display:block;--k:var(--io-ink,light-dark(#141D2D,#F1EEE7));--s:var(--io-sheet,light-dark(#FEFEFC,#172133));
--r:var(--io-rule,light-dark(#DEDAD3,#33405A));--m:var(--io-muted,light-dark(#535B69,#AEB7C6));--a:var(--io-accent-1,light-dark(#7A3FE0,#B89BFF));
color:var(--k);font:inherit;font-size:15px;line-height:1.45}:host([hidden]){display:none}*{box-sizing:border-box;min-width:0}
.box{background:var(--s);border:1px solid var(--r);border-radius:12px;overflow:hidden}.h{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;padding:14px 16px;border-bottom:1px solid var(--r)}
.h b{font-size:17px;flex:1 1 180px}.st{display:inline-flex;gap:6px;align-items:center;font-weight:650;font-size:13px;white-space:nowrap;color:var(--m)}.st i{width:10px;height:10px;border-radius:50%;border:2px solid currentColor}.st.on{color:var(--k)}.st.on i{background:currentColor}
ul,ol{list-style:none;margin:0;padding:0}li{display:grid;grid-template-columns:94px minmax(0,1fr);gap:4px 12px;padding:10px 16px;border-top:1px solid var(--r)}li:first-child{border-top:0}
small{color:var(--m);font-size:13px;display:block}.list{max-height:var(--io-height,360px);overflow:auto}.f{padding:10px 16px;border-top:1px solid var(--r);color:var(--m);font-size:13px}
button{font:inherit;font-size:14px;min-height:44px;padding:0 14px;border-radius:9px;border:1px solid var(--k);background:transparent;color:var(--k);cursor:pointer}button[aria-pressed=true]{background:var(--k);color:var(--s)}button:focus-visible,summary:focus-visible{outline:3px solid var(--a);outline-offset:2px}
code{font:13px/1.4 ui-monospace,Menlo,monospace;overflow-wrap:anywhere}.big{font-size:34px;font-weight:700;line-height:1;color:var(--a)}summary{cursor:pointer;min-height:28px}`;

  class Io extends HTMLElement {
    constructor() { super(); this.attachShadow({ mode: "open" }); }
    set data(v) { this._d = v; this._draw(); }
    get data() { return this._d; }
    async connectedCallback() {
      if (this._d !== undefined || !this.getAttribute("src")) return this._draw();
      try {
        const r = await fetch(this.getAttribute("src"));
        if (!r.ok) throw new Error("HTTP " + r.status);
        const t = await r.text();
        this.data = this.parse ? this.parse(t) : JSON.parse(t);
      } catch (e) { this._html(`<div class="box"><div class="h"><b>Couldn't load this: ${esc(e.message)}</b></div></div>`); }
    }
    _draw() { if (this.isConnected && (this._d !== undefined || this.bare)) this.draw(this._d); }
    _html(h) { this.shadowRoot.innerHTML = `<style>${CSS}</style>${h}`; }
    $(s) { return this.shadowRoot.querySelector(s); }
  }

  const mode = r => r.mode === "self-run" ? "Self-run. Not tested by io threads." : `${r.mode || "Source not stated"}. Not tested by io threads.`;

  customElements.define("io-timeline", class extends Io {     // receipts array, or {receipts}
    draw(d) {
      const R = d.receipts || d, done = new Set(R.filter(r => r.phase === "post").map(r => r.ref));
      this._html(`<div class="box"><div class="h"><b>${esc(this.getAttribute("heading") || "What the record shows")}</b></div><ol class="list" tabindex="0" aria-label="Timeline">${R.map(r => {
        const open = r.phase === "pre" && r.decision.effect === "allow" && !done.has(r.receipt_id), e = r.decision.effect;
        return `<li><small>${esc(r.issued_at.slice(11, 19))} UTC</small><div>${esc(r.actor.id)}: <b>${esc(r.subject.tool)}</b> ${e === "allow" ? "allowed" : e === "deny" ? "denied" : "needs a person"}<small>${esc(r.decision.reason)}${open ? ". <b>No result was recorded.</b>" : ""}</small></div></li>`;
      }).join("")}</ol><div class="f">Times come from the signer's clock. This list doesn't check signatures, and steps nobody recorded don't appear.</div></div>`);
    }
  });

  customElements.define("io-agents", class extends Io {       // [{name, reach, tested: "YYYY-MM-DD"|null, open}]
    draw(d) {
      const today = this.hasAttribute("today") ? new Date(this.getAttribute("today")) : new Date();
      this._html(`<div class="box"><div class="h"><b>${d.length} agents, ${d.filter(a => !a.tested).length} never checked</b></div><ul class="list" tabindex="0" aria-label="Agents">${d.map(a => {
        const days = a.tested ? Math.max(0, Math.floor((today - new Date(a.tested)) / 864e5)) : null;
        return `<li><span class="st ${a.tested ? "on" : ""}"><i aria-hidden="true"></i>${a.tested ? "Checked" : "Not yet"}</span><div><b>${esc(a.name)}</b><small>Can reach: ${esc(a.reach)}</small><small>${days === null ? "Never checked" : `Checked ${days} day${days === 1 ? "" : "s"} ago`}${a.open ? `. Open: ${esc(a.open)}` : ""}</small></div></li>`;
      }).join("")}</ul></div>`);
    }
  });

  customElements.define("io-drill", class extends Io {        // one drill
    draw(d) {
      const i = this.at ?? 0, s = d.steps[i];
      this._html(`<div class="box"><div class="h"><b>${esc(d.title)}</b><small>Step ${i + 1} of ${d.steps.length}</small></div><div style="padding:16px"><span class="big">Minute ${s.minute}</span><p style="font-size:18px">${esc(s.told)}</p><details><summary>What good looks like</summary><p>${esc(s.good)}</p></details>
        <p style="display:flex;gap:8px;margin-bottom:0"><button data-d="-1" ${i ? "" : "disabled"}>Back</button><button data-d="1" ${i < d.steps.length - 1 ? "" : "disabled"}>Next</button></p></div><div class="f">Tabletop only. Don't run this against live systems.</div></div>`);
      this.shadowRoot.querySelectorAll("button").forEach(b => b.onclick = () => { this.at = i + +b.dataset.d; this.draw(d); (this.$(`[data-d="${b.dataset.d}"]:not([disabled])`) || this.$("button:not([disabled])"))?.focus(); });
    }
  });
})();
