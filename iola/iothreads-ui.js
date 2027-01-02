// SPDX-License-Identifier: Apache-2.0
// iola: nine free web components from the io threads design library. No build step, no dependencies, no network calls of its own.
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
      this._html(`<div class="box"><div class="h"><b>${esc(this.getAttribute("heading") || "What happened, in order")}</b></div><ol class="list" tabindex="0" aria-label="Timeline">${R.map(r => {
        const open = r.phase === "pre" && r.decision.effect === "allow" && !done.has(r.receipt_id), e = r.decision.effect;
        return `<li><small>${esc(r.issued_at.slice(11, 19))} UTC</small><div>${esc(r.actor.id)}: <b>${esc(r.subject.tool)}</b> ${e === "allow" ? "allowed" : e === "deny" ? "denied" : "needs a person"}<small>${esc(r.decision.reason)}${open ? ". <b>No result was recorded.</b>" : ""}</small></div></li>`;
      }).join("")}</ol><div class="f">Times are as recorded. Steps nobody wrote down don't appear.</div></div>`);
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
        <p style="display:flex;gap:8px;margin-bottom:0"><button data-d="-1" ${i ? "" : "disabled"}>Back</button><button data-d="1" ${i < d.steps.length - 1 ? "" : "disabled"}>Next</button></p></div><div class="f">Tabletop only. Talk it through; don't act on it.</div></div>`);
      this.shadowRoot.querySelectorAll("button").forEach(b => b.onclick = () => { this.at = i + +b.dataset.d; this.draw(d); (this.$(`[data-d="${b.dataset.d}"]:not([disabled])`) || this.$("button:not([disabled])"))?.focus(); });
    }
  });

  // wave 1 (2027-01-01): six more, from the vibe-app review report and the outreach fact-check records.
  const tone = { yes: "on", tested: "on", current: "on", "not yet": "", "not tested": "", waiting: "" };
  const dot = (t, on) => `<span class="st ${on ? "on" : ""}"><i aria-hidden="true"></i>${esc(t)}</span>`;

  customElements.define("io-versions", class extends Io {     // [{url, kind: production|preview|branch, visibility, checked: "yes"|"not yet", receipt}]
    draw(d) {
      const n = d.filter(v => v.checked !== "yes").length;
      this._html(`<div class="box"><div class="h"><b>${esc(this.getAttribute("heading") || `${d.length} versions found, ${n} not checked yet`)}</b></div><ul class="list" tabindex="0" aria-label="Versions">${d.map(v =>
        `<li>${dot(v.checked === "yes" ? "Checked" : "Not yet", v.checked === "yes")}<div><code>${esc(v.url)}</code><small>${esc(v.kind)} · ${esc(v.visibility)}${v.receipt ? ` · record <code>${esc(v.receipt)}</code>` : ""}</small></div></li>`).join("")}</ul>
        <div class="f">Lists the versions we could find. A version nobody told us about may still be online.</div></div>`);
    }
  });

  customElements.define("io-role-grid", class extends Io {    // {roles:[...], rows:[{claim, cells:{role: "tested"|"not tested"|"waiting"}}], cache?: {role: "tested"|...}}
    draw(d) {
      const R = d.roles, cell = c => `<td>${dot(c || "not tested", tone[c] === "on")}</td>`;
      this._html(`<style>table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;padding:10px 12px;border-top:1px solid var(--r);vertical-align:top}th{font-weight:650;font-size:13px;color:var(--m)}.wrap{overflow-x:auto}</style>
        <div class="box"><div class="h"><b>${esc(this.getAttribute("heading") || "Who can do what, by role")}</b></div><div class="wrap" tabindex="0"><table><caption class="f" style="caption-side:bottom;text-align:left">Each cell says whether that role was tried. It doesn't say what the check found.</caption>
        <thead><tr><th scope="col">Claim</th>${R.map(r => `<th scope="col">${esc(r)}</th>`).join("")}</tr></thead><tbody>${d.rows.map(r => `<tr><th scope="row" style="color:var(--k);font-size:14px">${esc(r.claim)}</th>${R.map(x => cell(r.cells[x])).join("")}</tr>`).join("")}
        ${d.cache ? `<tr><th scope="row" style="color:var(--k);font-size:14px">Cached pages, loaded after another role</th>${R.map(x => cell(d.cache[x])).join("")}</tr>` : ""}</tbody></table></div></div>`);
    }
  });

  customElements.define("io-approval", class extends Io {     // {change, version, by, at, diff?: [..lines], note?}
    draw(d) {
      this._html(`<div class="box"><div class="h"><b>${esc(d.change)}</b><small>${esc(d.version)}</small></div><div style="padding:14px 16px"><p style="margin:0 0 6px">Approved by <b>${esc(d.by)}</b></p><small>${esc(d.at)}</small>
        ${d.diff?.length ? `<details style="margin-top:10px"><summary>What changed (${d.diff.length} line${d.diff.length === 1 ? "" : "s"})</summary><pre style="white-space:pre-wrap;margin:8px 0 0"><code>${d.diff.map(esc).join("\n")}</code></pre></details>` : ""}
        ${d.note ? `<p style="margin:10px 0 0">${esc(d.note)}</p>` : ""}</div><div class="f">This records who approved the change. It isn't a check of what the change does.</div></div>`);
    }
  });

  customElements.define("io-sources", class extends Io {      // {claim, sources:[{outlet, date, says, independent: true|false, url?}]}
    draw(d) {
      const S = d.sources.slice(0, 3), ind = S.filter(s => s.independent).length;
      this._html(`<div class="box"><div class="h"><b>${esc(d.claim)}</b><small>${S.length} source${S.length === 1 ? "" : "s"}, ${ind} independent</small></div><ul class="list" tabindex="0" aria-label="Sources">${S.map(s =>
        `<li>${dot(s.independent ? "Independent" : "Own or paid", s.independent)}<div>${s.url ? `<a href="${esc(s.url)}" rel="noopener">${esc(s.outlet)}</a>` : `<b>${esc(s.outlet)}</b>`}<small>${esc(s.date)} · ${esc(s.says)}</small></div></li>`).join("")}</ul>
        <div class="f">${S.length < 2 ? "One source. Treat it as unconfirmed." : "Dates are when each source was published."}</div></div>`);
    }
  });

  customElements.define("io-evidence-map", class extends Io { // [{claim, sources:[{outlet, date, independent}]}]
    draw(d) {
      const none = d.filter(c => !c.sources?.length).length;
      this._html(`<div class="box"><div class="h"><b>${esc(this.getAttribute("heading") || `${d.length} claims, ${none} with no source`)}</b></div><ul class="list" tabindex="0" aria-label="Claims and sources">${d.map(c =>
        `<li>${dot(c.sources?.length ? `${c.sources.length} source${c.sources.length === 1 ? "" : "s"}` : "No source", !!c.sources?.length)}<div><b>${esc(c.claim)}</b>${(c.sources || []).map(s => `<small>${esc(s.outlet)}, ${esc(s.date)}${s.independent ? "" : " (own or paid)"}</small>`).join("")}</div></li>`).join("")}</ul></div>`);
    }
  });

  customElements.define("io-identity", class extends Io {     // {name, model_digest, dataset_digest?, computed_by}
    draw(d) {
      const row = (k, v) => v ? `<li><small>${k}</small><div><code>${esc(v)}</code> <button data-c="${esc(v)}" aria-label="Copy ${k}">Copy</button></div></li>` : "";
      this._html(`<div class="box"><div class="h"><b>${esc(d.name)}</b><small>Computed by ${esc(d.computed_by || "not stated")}</small></div><ul>${row("Model", d.model_digest)}${row("Data", d.dataset_digest)}</ul>
        <div class="f">${d.computed_by === "the caller" || !d.computed_by ? "Reported by whoever sent it. Not computed by the host." : "A fingerprint of the files, so two records can be matched."}</div></div>`);
      this.shadowRoot.querySelectorAll("[data-c]").forEach(b => b.onclick = async () => { try { await navigator.clipboard.writeText(b.dataset.c); b.textContent = "Copied"; } catch { b.textContent = "Select it"; } });
    }
  });
})();
