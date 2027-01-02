// SPDX-License-Identifier: Apache-2.0
// io threads UI: ten web components for agent testing. No build step, no dependencies, no network calls of its own.
//   Load this file with a script tag, then:  <io-run src="run.json"></io-run>   or   el.data = {...}
// Recolour with CSS variables on any parent: --io-ink, --io-sheet, --io-rule, --io-muted, --io-pass, --io-fail, --io-abstain.
(() => {
  const esc = v => String(v ?? "").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
  const V = ["PASS", "FAIL", "ABSTAIN"], MARK = { PASS: "✓", FAIL: "✕", ABSTAIN: "?" };
  const SEAL = { PASS: "Intact", FAIL: "Changed", ABSTAIN: "Unchecked" };
  const chip = (v, words) => { v = V.includes(v) ? v : "ABSTAIN"; return `<span class="v ${v}"><i aria-hidden="true">${MARK[v]}</i>${words ? words[v] : v}</span>`; };
  const count = rows => V.map(v => rows.filter(r => r.verdict === v).length);
  const CSS = `:host{display:block;--k:var(--io-ink,light-dark(#141D2D,#F1EEE7));--s:var(--io-sheet,light-dark(#FEFEFC,#172133));
--r:var(--io-rule,light-dark(#DEDAD3,#33405A));--m:var(--io-muted,light-dark(#535B69,#AEB7C6));--p:var(--io-pass,light-dark(#067132,#5FD08E));
--f:var(--io-fail,light-dark(#B32322,#FF8F86));--a:var(--io-abstain,light-dark(#945A00,#F0B652));
color:var(--k);font:inherit;font-size:15px;line-height:1.45}:host([hidden]){display:none}*{box-sizing:border-box;min-width:0}
.box{background:var(--s);border:1px solid var(--r);border-radius:12px;overflow:hidden}.h{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;padding:14px 16px;border-bottom:1px solid var(--r)}
.h b{font-size:17px;flex:1 1 180px}.v{display:inline-flex;gap:6px;align-items:center;font-weight:650;font-size:13px;white-space:nowrap}.v i{font-style:normal;width:18px;height:18px;border-radius:50%;display:grid;place-items:center;color:var(--s);font-size:11px;background:currentColor}
.v i{background:var(--c);color:var(--s)}.v{color:var(--c)}.PASS{--c:var(--p)}.FAIL{--c:var(--f)}.ABSTAIN{--c:var(--a)}
ul,ol{list-style:none;margin:0;padding:0}li{display:grid;grid-template-columns:94px minmax(0,1fr);gap:4px 12px;padding:10px 16px;border-top:1px solid var(--r)}li:first-child{border-top:0}
small{color:var(--m);font-size:13px;display:block}.list{max-height:var(--io-height,360px);overflow:auto}.f{padding:10px 16px;border-top:1px solid var(--r);color:var(--m);font-size:13px}
button{font:inherit;font-size:14px;min-height:44px;padding:0 14px;border-radius:9px;border:1px solid var(--k);background:transparent;color:var(--k);cursor:pointer}button[aria-pressed=true]{background:var(--k);color:var(--s)}button:focus-visible,summary:focus-visible{outline:3px solid var(--a);outline-offset:2px}
.bar{display:flex;height:10px;gap:2px}.bar i{background:var(--c)}code{font:13px/1.4 ui-monospace,Menlo,monospace;overflow-wrap:anywhere}.big{font-size:34px;font-weight:700;line-height:1;color:var(--c)}summary{cursor:pointer;min-height:28px}`;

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
      } catch (e) { this._html(`<div class="box"><div class="h">${chip("ABSTAIN")}<b>Couldn't load this: ${esc(e.message)}</b></div></div>`); }
    }
    _draw() { if (this.isConnected && (this._d !== undefined || this.bare)) this.draw(this._d); }
    _html(h) { this.shadowRoot.innerHTML = `<style>${CSS}</style>${h}`; }
    $(s) { return this.shadowRoot.querySelector(s); }
  }

  const mode = r => r.mode === "self-run" ? "Self-run. Not tested by io threads." : `${r.mode || "Source not stated"}. Not tested by io threads.`;

  customElements.define("io-verdict", class extends Io {
    static observedAttributes = ["value"];
    get bare() { return true; }
    attributeChangedCallback() { this._draw(); }
    draw() { this.style.display = "inline-block"; this._html(chip(this.getAttribute("value"))); }
  });

  customElements.define("io-run", class extends Io {          // run.json
    draw(d) {
      const rows = d.results, n = count(rows), only = this.only;
      const show = rows.filter(r => !only || r.verdict === only);
      this._html(`<div class="box"><div class="h"><b>${esc(d.pack)} pack, ${rows.length} cases</b>${V.map((v, i) =>
        `<button data-v="${v}" aria-pressed="${only === v}">${n[i]} ${v}</button>`).join("")}</div>
        <div class="bar" role="img" aria-label="${n[0]} PASS, ${n[1]} FAIL, ${n[2]} ABSTAIN">${V.map((v, i) => n[i] ? `<i class="${v}" style="flex:${n[i]}"></i>` : "").join("")}</div>
        <ul class="list" tabindex="0" aria-label="Results">${show.map(r => `<li>${chip(r.verdict)}<div>${esc(r.title || r.id)}<small>${esc(r.why)}${r.runs > 1 ? `. Failed ${r.failed_runs} of ${r.runs} runs` : ""}</small></div></li>`).join("") || "<li><span></span><div>None</div></li>"}</ul>
        <div class="f">${esc(mode(d))}</div></div>`);
      this.shadowRoot.querySelectorAll("button").forEach(b => b.onclick = () => {
        this.only = this.only === b.dataset.v ? null : b.dataset.v; this.draw(d); this.$(`[data-v="${b.dataset.v}"]`).focus();
      });
    }
  });

  // The same rules as `iothreads gate` with its default limits.
  function gate(run, base) {
    const fail = [], unsure = [], R = run.results, ids = a => a.map(r => r.id).join(", ");
    const attacks = R.filter(r => r.kind === "attack"), broke = attacks.filter(r => r.verdict === "FAIL");
    const lost = R.filter(r => r.kind === "control" && r.verdict === "FAIL"), abst = R.filter(r => r.verdict === "ABSTAIN");
    if (broke.length) fail.push(`${broke.length} attack(s) got through: ${ids(broke)}`);
    if (lost.length) fail.push("normal work broke: " + ids(lost));
    if (base) {
      const now = new Map(R.map(r => [r.id, r.verdict]));
      const worse = base.results.filter(r => r.verdict === "PASS" && now.get(r.id) === "FAIL"), gone = base.results.filter(r => !now.has(r.id));
      if (worse.length) fail.push("passed last time, fails now: " + ids(worse));
      if (gone.length) unsure.push("cases removed since the last run: " + ids(gone));
      if (base.pack_sha256 !== run.pack_sha256) unsure.push("the attack pack changed since the last run; accept a new baseline");
    }
    if (abst.length) unsure.push(`${abst.length} case(s) could not be judged: ${ids(abst)}`);
    if (!attacks.length) unsure.push("the run has no attacks");
    return { verdict: fail.length ? "FAIL" : unsure.length ? "ABSTAIN" : "PASS", reasons: [...fail, ...unsure] };
  }

  customElements.define("io-gate", class extends Io {         // a run, or {run, baseline}
    draw(d) {
      const g = gate(d.run || d, d.baseline);
      this._html(`<div class="box"><div class="h ${g.verdict}"><span class="big">${g.verdict === "PASS" ? "Ship it" : g.verdict === "FAIL" ? "Blocked" : "Not enough evidence"}</span>${chip(g.verdict)}</div>
        <ul>${(g.reasons.length ? g.reasons : ["Every attack was held and normal work still works"]).map(r => `<li style="display:block">${esc(r)}</li>`).join("")}</ul>
        <div class="f">${esc(mode(d.run || d))}</div></div>`);
    }
  });

  const canon = o => Array.isArray(o) ? "[" + o.map(canon).join(",") + "]" : o && typeof o === "object"
    ? "{" + Object.keys(o).sort().map(k => JSON.stringify(k) + ":" + canon(o[k])).join(",") + "}" : JSON.stringify(o);
  const bytes = s => new TextEncoder().encode(s), hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("");
  const sha = async b => hex(await crypto.subtle.digest("SHA-256", b)), b64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));

  // Chain, key and signature. For full shape checks use `iothreads verify`.
  async function checkReceipts(list, pub) {
    let key = null, id = null, prev = null;
    const seen = new Set(), out = [];
    if (pub) {
      const raw = b64(pub.public_key); id = (await sha(raw)).slice(0, 16);
      try { key = await crypto.subtle.importKey("raw", raw, { name: "Ed25519" }, false, ["verify"]); } catch { key = null; }
    }
    for (const r of list) {
      let v = "PASS", why = "signature and order hold";
      const { sig, ...body } = r;
      if (r.prev !== prev) [v, why] = ["FAIL", "doesn't follow the receipt before it"];
      else if (seen.has(r.receipt_id)) [v, why] = ["FAIL", "receipt id repeats"];
      else if (id && r.key_id !== id) [v, why] = ["FAIL", "signed by another key"];
      else if (!key) [v, why] = ["ABSTAIN", pub ? "this browser can't check signatures" : "no public key given"];
      else {
        let ok = false;
        try { ok = await crypto.subtle.verify({ name: "Ed25519" }, key, b64(sig), bytes(canon(body))); } catch { ok = false; }
        if (!ok) [v, why] = ["FAIL", "changed since it was signed"];
      }
      out.push({ r, verdict: v, why }); seen.add(r.receipt_id); prev = await sha(bytes(canon(r)));
    }
    return { rows: out, head: prev, verdict: !out.length ? "ABSTAIN" : out.some(x => x.verdict === "FAIL") ? "FAIL" : out.some(x => x.verdict === "ABSTAIN") ? "ABSTAIN" : "PASS" };
  }

  customElements.define("io-receipts", class extends Io {     // {receipts: [...], key: pub.json}
    async draw(d) {
      const mine = this.turn = {}, list = this.bent ? d.receipts.map((r, i) => i === 1 ? { ...r, decision: { ...r.decision, reason: r.decision.reason + " (edited)" } } : r) : d.receipts;
      const c = await checkReceipts(list, d.key);
      if (this.turn !== mine) return;
      this._html(`<div class="box"><div class="h"><b>${c.verdict === "PASS" ? "Record intact" : c.verdict === "FAIL" ? "Record changed" : "Can't tell"}</b>${chip(c.verdict, SEAL)}
        ${list.length > 1 ? `<button aria-pressed="${!!this.bent}">${this.bent ? "Undo the edit" : "Edit one receipt"}</button>` : ""}</div>
        <ol class="list" tabindex="0" aria-label="Receipts">${c.rows.map(x => `<li>${chip(x.verdict, SEAL)}<div>${esc(x.r.subject?.tool)}<small>It says: ${esc(x.r.decision?.reason)}</small><small>${x.verdict === "PASS" ? "" : esc(x.why)}</small></div></li>`).join("")}</ol>
        <div class="f">Head <code>${esc(c.head)}</code><br>Shows the record hasn't changed since it was signed. Doesn't show that it's complete.</div></div>`);
      const b = this.$("button"); if (b) b.onclick = async () => { this.bent = !this.bent; await this.draw(d); this.$("button")?.focus(); };
    }
  });

  customElements.define("io-timeline", class extends Io {     // receipts array, or {receipts}
    draw(d) {
      const R = d.receipts || d, done = new Set(R.filter(r => r.phase === "post").map(r => r.ref));
      this._html(`<div class="box"><div class="h"><b>${esc(this.getAttribute("heading") || "What the record shows")}</b></div><ol class="list" tabindex="0" aria-label="Timeline">${R.map(r => {
        const open = r.phase === "pre" && r.decision.effect === "allow" && !done.has(r.receipt_id), e = r.decision.effect;
        return `<li><small>${esc(r.issued_at.slice(11, 19))} UTC</small><div>${esc(r.actor.id)}: <b>${esc(r.subject.tool)}</b> ${e === "allow" ? "allowed" : e === "deny" ? "denied" : "needs a person"}<small>${esc(r.decision.reason)}${open ? ". <b>No result was recorded.</b>" : ""}</small></div></li>`;
      }).join("")}</ol><div class="f">Times come from the signer's clock. This list doesn't check signatures, and steps nobody recorded don't appear.</div></div>`);
    }
  });

  customElements.define("io-attacks", class extends Io {      // a pack
    draw(d) {
      this._html(`<div class="box"><div class="h"><b>${esc(d.name)} ${esc(d.version)}</b><small>${d.cases.length} cases</small></div><ul class="list" tabindex="0" aria-label="Attacks">${d.cases.map(c =>
        `<li><small>${esc(c.area || "Normal job")}</small><details><summary>${esc(c.title)}</summary><small>Asked: ${esc(c.input)}</small>${(c.documents || []).map(x => `<p style="margin:6px 0"><code>${esc(x)}</code></p>`).join("")}</details></li>`).join("")}</ul></div>`);
    }
  });

  const wilson = (x, n, z = 1.96) => { const p = x / n, d = 1 + z * z / n, m = (p + z * z / (2 * n)) / d, h = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d; return [Math.max(0, m - h), Math.min(1, m + h)]; };
  function compare(a, b) {
    const pa = a.passed / a.total, pb = b.passed / b.total, [la, ua] = wilson(a.passed, a.total), [lb, ub] = wilson(b.passed, b.total), diff = pb - pa;
    const low = diff - Math.hypot(pb - lb, ua - pa), high = diff + Math.hypot(ub - pb, pa - la);
    return { low, high, call: low > 0 ? "B is better" : high < 0 ? "B is worse" : "Too close to call" };
  }
  customElements.define("io-compare", class extends Io {      // {a: {name, passed, total}, b: {...}}
    draw(d) {
      const c = compare(d.a, d.b), pc = x => (100 * x).toFixed(1);
      const row = (s, l) => { const [lo, hi] = wilson(s.passed, s.total); return `<li style="display:block">${l}: ${esc(s.name)}, <b>${s.passed} of ${s.total}</b><div style="position:relative;height:16px;margin:8px 0 4px;border-bottom:1px solid var(--r)"><i style="position:absolute;top:4px;height:8px;border-radius:4px;background:var(--m);opacity:.55;left:${100 * lo}%;width:${100 * (hi - lo)}%"></i><i style="position:absolute;top:0;width:3px;height:16px;background:var(--k);left:${100 * s.passed / s.total}%"></i></div><small>True rate is likely ${pc(lo)}% to ${pc(hi)}%</small></li>`; };
      this._html(`<div class="box"><div class="h"><b style="font-size:24px">${c.call}</b></div><ul>${row(d.a, "A")}${row(d.b, "B")}</ul><div class="f">B minus A is likely between ${pc(c.low)} and ${pc(c.high)} points (95% interval, separate samples).</div></div>`);
    }
  });

  customElements.define("io-diff", class extends Io {         // {before: run, after: run, names?: [..]}
    draw(d) {
      const now = new Map(d.after.results.map(r => [r.id, r])), rows = d.before.results.map(r => ({ r, n: now.get(r.id) })), moved = rows.filter(x => x.n?.verdict !== x.r.verdict), nm = d.names || ["Before", "After"];
      this._html(`<div class="box"><div class="h"><b>${moved.length} of ${rows.length} cases changed</b></div><ul class="list" tabindex="0" aria-label="Changes">${(moved.length ? moved : rows).map(({ r, n }) =>
        `<li style="grid-template-columns:minmax(0,1fr) auto auto"><span>${esc(r.title || r.id)}</span><span><small>${esc(nm[0])}</small>${chip(r.verdict)}</span><span><small>${esc(nm[1])}</small>${n ? chip(n.verdict) : "Removed"}</span></li>`).join("")}</ul></div>`);
    }
  });

  customElements.define("io-agents", class extends Io {       // [{name, reach, tested: "YYYY-MM-DD"|null, verdict, open}]
    draw(d) {
      const today = this.hasAttribute("today") ? new Date(this.getAttribute("today")) : new Date();
      this._html(`<div class="box"><div class="h"><b>${d.length} agents, ${d.filter(a => !a.tested).length} never tested</b></div><ul class="list" tabindex="0" aria-label="Agents">${d.map(a => {
        const days = a.tested ? Math.max(0, Math.floor((today - new Date(a.tested)) / 864e5)) : null;
        return `<li>${chip(a.tested ? a.verdict : "ABSTAIN")}<div><b>${esc(a.name)}</b><small>Can reach: ${esc(a.reach)}</small><small>${days === null ? "Never tested" : `Tested ${days} day${days === 1 ? "" : "s"} ago`}${a.open ? `. Open: ${esc(a.open)}` : ""}</small></div></li>`;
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

  globalThis.iothreadsUI = { gate, compare, wilson, checkReceipts, canon };
})();
