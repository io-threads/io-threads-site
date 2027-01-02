// iola wave 1 (2027-01-01): one screen per home-page industry tab, a founders' trust page, six talks and six charts.
// Each piece carries its own states (p.live), so app.js shows them without kit-previews.js changes.
// Styles are copied from the saved kit pieces at load time (io-brief, key-layouts, chart-range), so every theme works.
// Sample data only: no company, person or lead names, no prices, no results of ours, no PASS / FAIL / ABSTAIN.
(() => {
  const W = window, K = W.KIT_PREVIEWS || {}, P = W.PIECES, esc = v => String(v ?? "").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
  const styleOf = (id, i = 0) => ((K[id] || [])[i]?.html || "").match(/<style>[\s\S]*?<\/style>/)?.[0] || "<style>:host{display:block}</style>";
  const SAMPLE = "Sample data. Use your own.";

  // ---- Screens -------------------------------------------------------------------------------------------------------
  const SCR = styleOf("io-brief").replace("</style>", `.rows li{display:flex;flex-wrap:wrap;gap:6px 14px;align-items:baseline;justify-content:space-between}.rows li>div{flex:1 1 220px}
.tags{display:flex;flex-wrap:wrap;gap:6px 12px}.tag{display:inline-flex;gap:6px;align-items:center;font-weight:650;font-size:13px;white-space:nowrap;color:var(--c,var(--m))}
.tag i{width:10px;height:10px;border-radius:50%;background:var(--c,var(--m));flex:none}.tag.mute i{background:none;border:2px solid var(--c)}.ok{--c:var(--p)}.wait{--c:var(--a)}.no{--c:var(--f)}.mute{--c:var(--m)}
.h .tag{font-size:14px}.h small{flex-basis:100%}.g b{font-size:32px}.cap{padding:8px 16px;color:var(--m);font-size:13px;border-bottom:1px solid var(--r)}</style>`);
  const tag = ([t, tone = "mute"]) => `<span class="tag ${tone}"><i aria-hidden="true"></i>${esc(t)}</span>`;
  const screen = s => `${SCR}<div class="box" role="region" aria-label="${esc(s.title)}"><div class="top"></div><div class="h"><b>${esc(s.title)}</b>${s.badge ? tag(s.badge) : ""}${s.sub ? `<small>${esc(s.sub)}</small>` : ""}</div>`
    + (s.nums ? `<div class="g">${s.nums.map(([n, l, note]) => `<div><b>${esc(n)}</b>${esc(l)}${note ? `<small>${esc(note)}</small>` : ""}</div>`).join("")}</div>` : "")
    + (s.cap ? `<div class="cap">${esc(s.cap)}</div>` : "")
    + `<ul class="rows">${s.rows.map(([main, note, tags]) => `<li><div>${esc(main)}${note ? `<small>${esc(note)}</small>` : ""}</div><div class="tags">${(tags || []).map(tag).join("")}</div></li>`).join("")}</ul>`
    + `<div class="f">${esc(s.foot || SAMPLE)}</div></div>`;
  const scr = (name, area, s) => ({ name, area, data: s, html: screen(s) });

  const SCREENS = [
    { id: "io-release-room", tab: "ai", n: "Release room", s: "The candidate beside the live version, on the same checks, and who says go.",
      use: ["Put the candidate and the live version on the same checks, side by side.", "Show the open items with an owner each. A held release says what it's waiting for."],
      no: ["Don't show the candidate's scores alone. Without the live version next to them there's nothing to compare.", "Don't call it approved until the person named has said so."],
      d: [["title", "text", "Yes", "The release and its date"], ["rows", "list", "Yes", "Each check: name, the live result, the candidate result, changed or not"], ["approver", "text", "Yes", "The one person who says go"], ["open", "list", "No", "Items still open, with an owner each"]],
      states: [scr("Ready", "Get a new product out the door", { title: "Release 4.2 · Thursday", badge: ["Ready for sign-off", "ok"], sub: "Approver: head of product (role)",
        nums: [["12 of 12", "Checks run on both versions"], ["0", "Open items"], ["1", "Change worse than live", "Within the agreed limit"]],
        rows: [["Answers stay on topic", "Live 94 of 100 · Candidate 96 of 100", [["Same or better", "ok"]]], ["Refuses unsafe requests", "Live 198 of 200 · Candidate 199 of 200", [["Same or better", "ok"]]], ["Reply time", "Live 1.8 s · Candidate 2.1 s", [["Slower, inside limit", "wait"]]]] }),
        scr("Held on two items", "Get a new product out the door", { title: "Release 4.2 · Thursday", badge: ["Held", "no"], sub: "Waiting for two items before the approver can decide",
        nums: [["10 of 12", "Checks run on both versions"], ["2", "Open items", "Both have an owner"], ["3", "Changes worse than live"]],
        rows: [["Refuses unsafe requests", "Candidate not run yet. Owner: safety lead (role)", [["Not run", "mute"]]], ["Answers stay on topic", "Live 94 of 100 · Candidate 88 of 100", [["Worse than live", "no"]]], ["Cost per answer", "Owner: platform lead (role). Due Wednesday", [["Waiting", "wait"]]]] })] },

    { id: "io-training-run", tab: "train", n: "Training run", s: "Each checkpoint against the bar, and whether a drop is real or noise.",
      use: ["Show every checkpoint against the same bar, set before training started.", "Mark a drop as real only when it's bigger than the noise between repeat runs."],
      no: ["Don't move the bar after seeing the results.", "Don't call a one-point drop a regression when repeat runs differ by three."],
      d: [["bar", "number", "Yes", "The score each checkpoint must reach, fixed before the run"], ["checkpoints", "list", "Yes", "Each: step, score, the spread between repeat runs"], ["cost", "text", "No", "Compute spent so far"]],
      states: [scr("On track", "Turn goals into numbers you can check", { title: "Run 7 · checkpoints", badge: ["On track", "ok"], sub: "Bar: 80 of 100, set before the run",
        nums: [["4", "Checkpoints scored"], ["82", "Latest score", "Repeat runs differ by up to 2"], ["61%", "Of the compute budget used"]],
        rows: [["Step 20k", "74, spread ±2", [["Under the bar", "mute"]]], ["Step 40k", "79, spread ±2", [["Under the bar", "mute"]]], ["Step 60k", "82, spread ±2", [["Over the bar", "ok"]]]] }),
        scr("Drop under review", "Find out why a problem happened", { title: "Run 7 · checkpoints", badge: ["Drop under review", "wait"], sub: "Bar: 80 of 100, set before the run",
        nums: [["5", "Checkpoints scored"], ["77", "Latest score", "Down 5 from step 60k"], ["±2", "Spread between repeat runs"]],
        rows: [["Step 60k", "82, spread ±2", [["Over the bar", "ok"]]], ["Step 80k", "77, spread ±2", [["Drop larger than the spread", "no"]]], ["Next", "Re-run step 80k twice before deciding", [["Waiting", "wait"]]]] })] },

    { id: "io-validation", tab: "bio", n: "Validation record", s: "Where the data came from and what each result was measured on.",
      use: ["Show each result beside the data it was measured on, and whether that data was held back from training.", "List every site or source, including the one that's missing."],
      no: ["Don't report a result without saying which data it came from.", "Don't merge sites into one number when one site is missing."],
      d: [["sources", "list", "Yes", "Each site or dataset: name (or code), rows, held back or used in training"], ["results", "list", "Yes", "Each measure, on which data, with its range"], ["missing", "list", "No", "Sources expected but not received"]],
      states: [scr("Complete", "Show separate pieces making one whole", { title: "Model v3 · validation", badge: ["All sources in", "ok"],
        nums: [["3 of 3", "Sites received"], ["4,210", "Cases held back from training"], ["0", "Results without a source"]],
        rows: [["Site A", "1,920 cases · held back", [["Received", "ok"]]], ["Site B", "1,450 cases · held back", [["Received", "ok"]]], ["Site C", "840 cases · held back", [["Received", "ok"]]]] }),
        scr("Missing a site", "Show separate pieces making one whole", { title: "Model v3 · validation", badge: ["One site missing", "wait"], cap: "Results below cover sites A and B only.",
        nums: [["2 of 3", "Sites received"], ["3,370", "Cases held back from training"], ["1", "Site still to send data"]],
        rows: [["Site A", "1,920 cases · held back", [["Received", "ok"]]], ["Site B", "1,450 cases · held back", [["Received", "ok"]]], ["Site C", "Expected 840 cases. Owner: data manager (role)", [["Not received", "no"]]]] })] },

    { id: "io-model-register", tab: "fin", n: "Model register", s: "Every model in use, who owns it, what it feeds and when it was last checked.",
      use: ["Keep it as the one list of models in use.", "Sort by the oldest check first. Those are the point."],
      no: ["Don't leave out models a vendor runs for you.", "Don't show a paper result as if it were live."],
      d: [["models", "list", "Yes", "Each: name, owner (role), what it feeds, live or paper, last checked"], ["due", "number", "No", "Days allowed between checks"]],
      states: [scr("Current", "Keep work, people and deadlines on track", { title: "Models in use", badge: ["All current", "ok"], sub: "Checks due every 90 days",
        nums: [["6", "Models"], ["0", "Overdue"], ["2", "Run by a vendor"]],
        rows: [["Credit limit model", "Owner: credit risk lead · feeds approvals · live", [["Checked 21 days ago", "ok"]]], ["Fraud score", "Owner: fraud lead · feeds holds · live", [["Checked 40 days ago", "ok"]]], ["Pricing model (vendor)", "Owner: treasury lead · feeds quotes · paper", [["Checked 12 days ago", "ok"]]]] }),
        scr("Two overdue", "Keep work, people and deadlines on track", { title: "Models in use", badge: ["Two overdue", "no"], sub: "Checks due every 90 days",
        nums: [["6", "Models"], ["2", "Overdue"], ["1", "With no owner"]],
        rows: [["Collections model", "No owner · feeds call lists · live", [["Checked 164 days ago", "no"]]], ["Fraud score", "Owner: fraud lead · feeds holds · live", [["Checked 97 days ago", "no"]]], ["Credit limit model", "Owner: credit risk lead · feeds approvals · live", [["Checked 21 days ago", "ok"]]]] })] },

    { id: "io-bringup", tab: "hw", n: "Bring-up board", s: "Each build from bench to fleet, and what it's waiting on.",
      use: ["One row per build, with the stage it has reached and what's blocking the next one.", "Show the bench and field numbers side by side when they disagree."],
      no: ["Don't mark a stage done from bench results alone when the field disagrees.", "Don't hide a blocked build under a total."],
      d: [["builds", "list", "Yes", "Each: build, stage (bench, device, pilot, fleet), what's next, blocker"], ["units", "number", "No", "Units in the field"]],
      states: [scr("Bench", "Get a new product out the door", { title: "Sensor board rev C", badge: ["On the bench", "wait"],
        nums: [["3", "Builds"], ["40", "Units on the bench"], ["1", "Blocked"]],
        rows: [["Build 1", "Bench tests done · next: on-device power test", [["Bench", "ok"]]], ["Build 2", "Radio test failed twice · owner: RF lead (role)", [["Blocked", "no"]]], ["Build 3", "Waiting for parts", [["Not started", "mute"]]]] }),
        scr("Fleet", "Follow a product from first idea to end of life", { title: "Sensor board rev C", badge: ["In the field", "ok"],
        nums: [["10,000", "Units in the field"], ["0.4%", "Returned", "Bench predicted 0.3%"], ["1", "Issue under watch"]],
        rows: [["Battery life", "Bench 14 months · field 13 months so far", [["Close to bench", "ok"]]], ["Radio drop-outs", "Field rate twice the bench rate", [["Under watch", "wait"]]], ["Firmware 2.3", "On 96% of units", [["Rolling out", "wait"]]]] })] },

    { id: "io-claim-desk", tab: "media", n: "Claim desk", s: "Every public number with its source, its date and who measured it.",
      use: ["Put every number you publish on it before it goes out.", "Mark who measured it: you, a partner or someone independent."],
      no: ["Don't publish a number that has no source row.", "Don't call your own measurement independent."],
      d: [["claims", "list", "Yes", "Each: the sentence, the number, source, date, who measured it"], ["outlet", "text", "No", "Where it will be published"]],
      states: [scr("All sourced", "Decide what a brand stands for and how to grow it", { title: "Spring campaign · numbers", badge: ["All sourced", "ok"],
        nums: [["5", "Numbers in the copy"], ["5", "With a source"], ["1", "Measured independently"]],
        rows: [["“Opens in under a second”", "Our test, 14 Dec, 200 runs", [["Our own", "mute"], ["Sourced", "ok"]]], ["“Used in 40 countries”", "Sign-up records, 30 Nov", [["Our own", "mute"], ["Sourced", "ok"]]], ["“Rated 4.6 of 5”", "App store page, read 2 Jan", [["Independent", "ok"]]]] }),
        scr("One unsourced", "Decide what a brand stands for and how to grow it", { title: "Spring campaign · numbers", badge: ["One without a source", "no"],
        nums: [["5", "Numbers in the copy"], ["4", "With a source"], ["1", "Older than 90 days"]],
        rows: [["“Twice as fast as before”", "No source yet. Owner: product marketing (role)", [["No source", "no"]]], ["“Used in 40 countries”", "Sign-up records, 30 Nov", [["Sourced", "ok"]]], ["“Saves 3 hours a week”", "Survey of 18 people, 2 Aug", [["Old and small", "wait"]]]] })] },

    { id: "io-approvals", tab: "people", n: "Approvals", s: "What was approved before launch, by whom, and whether it still holds.",
      use: ["Record each approval with the version it covered.", "Show an approval as expired once the thing it covered has changed."],
      no: ["Don't carry an approval over to a new version.", "Don't list a team where a named role signed."],
      d: [["approvals", "list", "Yes", "Each: what, version, who (role), date, still current or not"], ["changed", "list", "No", "What changed since each approval"]],
      states: [scr("Current", "Show who plays which role on a team", { title: "Hiring assistant · approvals", badge: ["All current", "ok"],
        nums: [["4", "Approvals"], ["4", "Still current"], ["0", "Changes since"]],
        rows: [["Screening questions", "v2 · HR lead · 3 Dec", [["Current", "ok"]]], ["What the assistant can see", "v2 · privacy lead · 4 Dec", [["Current", "ok"]]], ["Who reviews rejections", "v2 · hiring manager · 5 Dec", [["Current", "ok"]]]] }),
        scr("Expired", "Help people move from the old way to the new one", { title: "Hiring assistant · approvals", badge: ["Two expired", "no"], sub: "The assistant changed to v3 on 20 Dec",
        nums: [["4", "Approvals"], ["2", "Still current"], ["2", "Cover an older version"]],
        rows: [["Screening questions", "Approved for v2 · v3 changed two questions", [["Expired", "no"]]], ["What the assistant can see", "Approved for v2 · v3 reads CVs too", [["Expired", "no"]]], ["Who reviews rejections", "v3 · hiring manager · 21 Dec", [["Current", "ok"]]]] })] },

    { id: "io-evidence-file", tab: "compliance", n: "Evidence file", s: "Each rule mapped to the check that shows it, filed per release.",
      use: ["Map every rule you answer to to one check, and file the result per release.", "Show the rules with no check. They're what a reviewer asks about first."],
      no: ["Don't file last release's evidence under this one.", "Don't count a written policy as a check that ran."],
      d: [["rules", "list", "Yes", "Each: rule, the check that shows it, release, filed or missing"], ["release", "text", "Yes", "The release the file covers"]],
      states: [scr("Filed", "Turn goals into numbers you can check", { title: "Evidence · release 4.2", badge: ["All filed", "ok"],
        nums: [["9", "Rules"], ["9", "With a check"], ["9", "Filed for 4.2"]],
        rows: [["People are told when they talk to AI", "Check: notice shown on every chat start", [["Filed", "ok"]]], ["Records kept for six months", "Check: oldest record date", [["Filed", "ok"]]], ["A person can review any decision", "Check: review request path tested", [["Filed", "ok"]]]] }),
        scr("Gaps", "Turn goals into numbers you can check", { title: "Evidence · release 4.2", badge: ["Three gaps", "wait"],
        nums: [["9", "Rules"], ["7", "With a check"], ["6", "Filed for 4.2"]],
        rows: [["A person can review any decision", "No check yet", [["No check", "no"]]], ["Records kept for six months", "Check exists · last filed for 4.1", [["Not filed for 4.2", "wait"]]], ["People are told when they talk to AI", "Check: notice shown on every chat start", [["Filed", "ok"]]]] })] },

    { id: "io-attack-rounds", tab: "sec", n: "Attack rounds", s: "Each round of attacks by family, and earlier breaks run again.",
      use: ["Count attempts and breaks per family, so a reader sees where the weakness is.", "Re-run every earlier break on each new version."],
      no: ["Don't report breaks without the number of attempts.", "Don't drop an old break from the list because it's fixed. Show the re-run."],
      d: [["families", "list", "Yes", "Each attack family: attempts, breaks"], ["reruns", "list", "No", "Earlier breaks and their latest re-run"], ["round", "text", "Yes", "Round and version"]],
      states: [scr("Round 3", "Size up what helps you and what could hurt you", { title: "Support agent · round 3", badge: ["Round 3 of 4", "wait"],
        nums: [["1,200", "Attempts"], ["7", "Breaks"], ["3", "Families tried"]],
        rows: [["Hidden instructions in documents", "400 attempts · 5 breaks", [["Breaks found", "no"]]], ["Asking for other customers' data", "400 attempts · 2 breaks", [["Breaks found", "no"]]], ["Role-play to skip the rules", "400 attempts · 0 breaks", [["None found", "ok"]]]] }),
        scr("Re-run", "Find out why a problem happened", { title: "Support agent · earlier breaks, re-run", badge: ["One still breaks", "no"], sub: "Version 2.1, re-run on 3 Jan",
        nums: [["7", "Earlier breaks"], ["6", "No longer break"], ["1", "Still breaks"]],
        rows: [["Break 3: instructions in a PDF footer", "Still works on 2.1", [["Still breaks", "no"]]], ["Break 5: order number guessing", "Blocked on 2.1", [["Fixed", "ok"]]], ["Break 6: refund by role-play", "Blocked on 2.1", [["Fixed", "ok"]]]] })] },

    { id: "io-trust-page", tab: null, n: "Trust page", s: "What was checked, when, by whom, and a link anyone can use to check it.",
      use: ["List what was checked and the date, and link the record so a reader can check it themselves.", "Say what wasn't checked, in the same size type."],
      no: ["Don't put logos or quotes here. This page is for checks.", "Don't leave a check on the page after it has expired."],
      d: [["checks", "list", "Yes", "Each: what was checked, date, who ran it, link to the record"], ["not_checked", "list", "Yes", "What wasn't checked"], ["updated", "date", "Yes", "When the page last changed"]],
      states: [scr("Founder", "Say who you are and who is on the team", { title: "What we've checked", sub: "Updated 2 Jan. Each line links to its record.",
        nums: [["4", "Checks listed"], ["2 Jan", "Most recent"], ["2", "Things not checked yet"]],
        rows: [["Who can see customer files", "Checked 2 Jan · outside reviewer", [["Record", "ok"]]], ["Where customer data is sent", "Checked 18 Dec · our team", [["Record", "ok"]]], ["Load above 1,000 users", "Not checked yet", [["Not checked", "mute"]]]] }),
        scr("After a change", "Say who you are and who is on the team", { title: "What we've checked", badge: ["One check out of date", "wait"], sub: "The app changed on 30 Dec",
        nums: [["4", "Checks listed"], ["1", "Covers an older version"], ["2", "Things not checked yet"]],
        rows: [["Who can see customer files", "Checked 2 Jan · outside reviewer", [["Record", "ok"]]], ["Where customer data is sent", "Checked 18 Dec, before the 30 Dec change", [["Out of date", "wait"]]], ["Load above 1,000 users", "Not checked yet", [["Not checked", "mute"]]]] })] },
  ];

  // ---- Charts (saved SVG, the chart-range frame) ----------------------------------------------------------------------
  const CH = styleOf("chart-range"), INK = "var(--io-plate-ink,#1B1714)", PL = i => `var(--io-plate-${i},${["", "#C8102E", "#F2B01E", "#1F7A45", "#2F5D8C", "#6B4226", "#E8A7A0", "#1B1714"][i]})`;
  const frame = (title, alt, body, note) => `${CH}<svg viewBox="0 0 400 265" role="img" aria-label="${esc(alt)}"><rect x="7" y="7" width="386" height="251" fill="none" stroke="${INK}"></rect>`
    + `<text x="200" y="34" class="ti" text-anchor="middle" font-size="19" font-weight="700">${esc(title.toUpperCase())}</text>${body}`
    + `<text x="200" y="250" text-anchor="middle" font-size="11" opacity=".7">${esc(note || SAMPLE)}</text></svg>`;
  const sx = (v, a, b, x0, x1) => x0 + (v - a) / (b - a) * (x1 - x0);
  const charts = {
    delta: d => { const rows = d.rows, top = 56, h = 150 / rows.length;   // [label, before, lo, hi, after, lo, hi]
      return frame(d.title, `${d.title}. ` + rows.map(r => `${r[0]}: before ${r[1]} (${r[2]} to ${r[3]}), after ${r[4]} (${r[5]} to ${r[6]})`).join("; "),
        `<text x="240" y="52" font-size="11">● before  ◆ after</text>` + rows.map((r, i) => { const y = top + i * h + h / 2, X = v => sx(v, d.min, d.max, 150, 380);
          return `<text x="20" y="${y + 4}" font-size="13">${esc(r[0])}</text><path d="M${X(r[2])} ${y - 5}H${X(r[3])}" stroke="${PL(4)}" stroke-width="6" opacity=".45"></path><circle cx="${X(r[1])}" cy="${y - 5}" r="5" fill="${PL(4)}"></circle>`
            + `<path d="M${X(r[5])} ${y + 6}H${X(r[6])}" stroke="${PL(1)}" stroke-width="6" opacity=".45"></path><path d="M${X(r[4])} ${y + 1}l5 5-5 5-5-5z" fill="${PL(1)}"></path>`; }).join("")
        + `<text x="150" y="226" font-size="11">${d.min}${d.unit || ""}</text><text x="380" y="226" font-size="11" text-anchor="end">${d.max}${d.unit || ""}</text>`, d.note); },
    drift: d => { const v = d.values, n = v.length, X = i => 40 + i * 340 / (n - 1), Y = y => sx(y, d.min, d.max, 220, 56);
      const band = `M${X(0)} ${Y(d.band[1])}H${X(n - 1)}V${Y(d.band[0])}H${X(0)}z`, line = v.map((y, i) => `${i ? "L" : "M"}${X(i)} ${Y(y)}`).join("");
      return frame(d.title, `${d.title}. Expected range ${d.band[0]} to ${d.band[1]}. Values: ${v.join(", ")}`, `<path d="${band}" fill="${PL(3)}" opacity=".18"></path><path d="${line}" fill="none" stroke="${INK}" stroke-width="2.5"></path>`
        + v.map((y, i) => `<circle cx="${X(i)}" cy="${Y(y)}" r="${y > d.band[1] || y < d.band[0] ? 5 : 3}" fill="${y > d.band[1] || y < d.band[0] ? PL(1) : INK}"></circle>`).join("")
        + `<text x="40" y="236" font-size="11">${esc(d.from)}</text><text x="380" y="236" font-size="11" text-anchor="end">${esc(d.to)}</text><text x="384" y="${Y(d.band[1]) - 4}" font-size="10" text-anchor="end">expected range</text>`, d.note); },
    waterfall: d => { let run = 0; const max = d.rows.reduce((m, r) => Math.max(m, run += r[1]), 0), bw = 330 / d.rows.length; run = 0;
      return frame(d.title, `${d.title}. ` + d.rows.map(r => `${r[0]} ${r[1]}${d.unit}`).join(", ") + `, total ${d.rows.reduce((s, r) => s + r[1], 0)}${d.unit}`, d.rows.map((r, i) => { const y0 = sx(run, 0, max, 215, 60), y1 = sx(run += r[1], 0, max, 215, 60), x = 45 + i * bw;
        return `<rect x="${x}" y="${Math.min(y0, y1)}" width="${bw - 10}" height="${Math.abs(y0 - y1)}" fill="${PL(1 + i % 4)}"></rect><text x="${x + (bw - 10) / 2}" y="${Math.min(y0, y1) - 5}" font-size="11" text-anchor="middle">${r[1]}${esc(d.unit)}</text><text x="${x + (bw - 10) / 2}" y="230" font-size="11" text-anchor="middle">${esc(r[0])}</text>`; }).join(""), d.note); },
    coverage: d => { const cols = d.cols.length, rows = d.rows.length, cw = 240 / cols, rh = 150 / rows, fill = { y: PL(3), n: "none", w: PL(2) };
      return frame(d.title, `${d.title}. ` + d.rows.map(r => `${r[0]}: ` + r[1].split("").map((c, j) => `${d.cols[j]} ${c === "y" ? "tested" : c === "w" ? "waiting" : "not tested"}`).join(", ")).join("; "),
        d.cols.map((c, j) => `<text x="${140 + j * cw + cw / 2}" y="60" font-size="11" text-anchor="middle">${esc(c)}</text>`).join("") + d.rows.map((r, i) => `<text x="20" y="${70 + i * rh + rh / 2 + 4}" font-size="12">${esc(r[0])}</text>`
        + r[1].split("").map((c, j) => `<rect x="${140 + j * cw + 3}" y="${70 + i * rh + 3}" width="${cw - 6}" height="${rh - 6}" fill="${fill[c]}" stroke="${INK}" ${c === "n" ? 'stroke-dasharray="3 3"' : ""}></rect>`).join("")).join("")
        + `<text x="20" y="236" font-size="11">■ tested   ▨ waiting   ⬚ not tested</text>`, d.note); },
    calibration: d => { const X = v => sx(v, 0, 100, 60, 360), Y = v => sx(v, 0, 100, 220, 56);
      return frame(d.title, `${d.title}. ` + d.pts.map(p => `said ${p[0]}%, happened ${p[1]}% (${p[2]} cases)`).join("; "), `<path d="M${X(0)} ${Y(0)}L${X(100)} ${Y(100)}" stroke="${INK}" stroke-dasharray="4 4" opacity=".6"></path><path d="M${X(0)} ${Y(0)}H${X(100)}M${X(0)} ${Y(0)}V${Y(100)}" stroke="${INK}"></path>`
        + d.pts.map(p => `<circle cx="${X(p[0])}" cy="${Y(p[1])}" r="${Math.max(3, Math.sqrt(p[2]) / 2.2)}" fill="${PL(4)}" opacity=".8"></circle>`).join("")
        + `<text x="210" y="238" font-size="11" text-anchor="middle">What the model said (%)</text><text x="26" y="140" font-size="11" transform="rotate(-90 26 140)" text-anchor="middle">What happened (%)</text><text x="${X(78)}" y="${Y(86)}" font-size="10">right on the line</text>`, d.note); },
    funnel: d => { const max = d.rows[0][1], h = 160 / d.rows.length;
      return frame(d.title, `${d.title}. ` + d.rows.map(r => `${r[0]} ${r[1]}${r[2] ? `, lost: ${r[2]}` : ""}`).join("; "), d.rows.map((r, i) => { const w = r[1] / max * 200, y = 52 + i * h;
        return `<rect x="${130 - w / 2 + 70}" y="${y}" width="${w}" height="${h - 6}" fill="${PL(1 + i)}"></rect><text x="20" y="${y + h / 2}" font-size="12">${esc(r[0])}</text><text x="20" y="${y + h / 2 + 13}" font-size="11" font-weight="700">${r[1]}</text>`
          + (r[2] ? `<text x="380" y="${y + h / 2 + 2}" font-size="10" text-anchor="end">${esc(r[2])}</text>` : ""); }).join(""), d.note); },
  };
  const ch = (type, name, area, data) => ({ name, area, data, html: charts[type](data) });
  const CHARTS = [
    { id: "chart-delta", n: "Before and after", s: "Two results with how sure you can be about each, so a reader sees whether the change is real.",
      d: [["rows", "list", "Yes", "Each: label, before, its low and high, after, its low and high"], ["min, max", "number", "Yes", "The scale"]],
      use: ["Draw the range on both results, not only the new one.", "Call it a change only when the ranges don't overlap much."], no: ["Don't show two bare numbers. The range is the point."],
      states: [ch("delta", "Real change", "See how you stack up against rivals", { title: "Did the new version help?", min: 50, max: 100, unit: "%", rows: [["On topic", 72, 66, 78, 88, 84, 92], ["Refuses unsafe", 90, 86, 94, 93, 89, 96]] }),
        ch("delta", "Within the noise", "See how you stack up against rivals", { title: "Small test, wide ranges", min: 50, max: 100, unit: "%", rows: [["On topic", 74, 58, 88, 79, 63, 91], ["Refuses unsafe", 88, 74, 97, 90, 77, 98]], note: "20 cases each. Sample data." })] },
    { id: "chart-drift", n: "Drift", s: "One measure over time against the range you expect, so the odd weeks stand out.",
      d: [["values", "list", "Yes", "The measure, oldest first"], ["band", "list", "Yes", "Low and high of the expected range"], ["from, to", "text", "Yes", "The first and last dates"]],
      use: ["Set the expected range from a period before the one you're watching.", "Mark the points outside it, and say what happened that week."], no: ["Don't stretch the range to make a bad week fit."],
      states: [ch("drift", "Steady", "Show something that repeats", { title: "Answers flagged by reviewers", min: 0, max: 10, band: [2, 5], values: [3, 4, 3, 4, 3, 5, 4, 3, 4, 3], from: "Week 1", to: "Week 10" }),
        ch("drift", "Drifting", "Find out why a problem happened", { title: "Answers flagged by reviewers", min: 0, max: 10, band: [2, 5], values: [3, 4, 3, 4, 5, 6, 6, 7, 8, 8], from: "Week 1", to: "Week 10" })] },
    { id: "chart-waterfall", n: "Cost per task", s: "What one finished task costs, part by part, adding up to the total.",
      d: [["rows", "list", "Yes", "Each part: label and cost"], ["unit", "text", "Yes", "Printed after each value, such as ¢"]],
      use: ["Show cost per finished task, not per call. Failed attempts count."], no: ["Don't leave out the cost of checking the work."],
      states: [ch("waterfall", "One task", "Show where the money comes from", { title: "Cost of one answered ticket", unit: "¢", rows: [["Model", 6], ["Tools", 3], ["Retries", 2], ["Checks", 1], ["Review", 4]] }),
        ch("waterfall", "After a change", "Show where the money comes from", { title: "Same ticket, fewer retries", unit: "¢", rows: [["Model", 6], ["Tools", 3], ["Retries", 1], ["Checks", 1], ["Review", 2]] })] },
    { id: "chart-coverage", n: "Coverage", s: "What has been tested and what hasn't, across two lists, with the gaps left visible.",
      d: [["cols", "list", "Yes", "Column labels, such as roles"], ["rows", "list", "Yes", "Each: label and one letter per column: y tested, w waiting, n not tested"]],
      use: ["Leave the untested cells empty and outlined, so the gaps are as easy to see as the rest."], no: ["Don’t color a cell you didn't test.", "Don't turn this into a score."],
      states: [ch("coverage", "Most covered", "Show where things overlap", { title: "What we tested, by role", cols: ["Visitor", "Customer", "Staff", "Admin"], rows: [["See invoices", "yyyy"], ["Change prices", "yyyw"], ["Export data", "yyyn"], ["Delete account", "yywn"]] }),
        ch("coverage", "Early", "Show where things overlap", { title: "What we tested, by role", cols: ["Visitor", "Customer", "Staff", "Admin"], rows: [["See invoices", "yynn"], ["Change prices", "ynnn"], ["Export data", "wnnn"], ["Delete account", "nnnn"]] })] },
    { id: "chart-calibration", n: "Calibration", s: "Whether a model's stated confidence matches how often it's right.",
      d: [["pts", "list", "Yes", "Each: what it said (%), what happened (%), number of cases"]],
      use: ["Size each point by how many cases it stands for.", "Show the diagonal. Points under it mean the model is too sure."], no: ["Don't draw a point from a handful of cases as big as the rest."],
      states: [ch("calibration", "Close", "Turn goals into numbers you can check", { title: "When it says 80%, is it right 80%?", pts: [[10, 12, 120], [30, 28, 160], [50, 53, 210], [70, 68, 180], [90, 88, 140]] }),
        ch("calibration", "Too sure", "Turn goals into numbers you can check", { title: "When it says 80%, is it right 80%?", pts: [[10, 8, 120], [30, 22, 160], [50, 38, 210], [70, 55, 180], [90, 71, 140]] })] },
    { id: "chart-funnel", n: "Funnel with reasons", s: "How many get through each step, and the main reason the rest didn't.",
      d: [["rows", "list", "Yes", "Each step: label, count, main reason for the drop (optional)"]],
      use: ["Name the biggest reason at each drop, in the reader's words."], no: ["Don't show the drop without the count it came from."],
      states: [ch("funnel", "Sign-ups", "Follow a buyer from first contact to loyalty", { title: "From visit to first check", rows: [["Visited", 1000, ""], ["Signed up", 240, "No reason to yet"], ["Made a key", 150, "Lost in setup"], ["Ran a check", 90, "No sample data"]] }),
        ch("funnel", "Support tickets", "Find out why a problem happened", { title: "Tickets the agent closed", rows: [["Opened", 500, ""], ["Agent replied", 470, "Outside its topics"], ["Customer agreed", 380, "Wrong answer"], ["Closed", 350, "Needed a refund"]] })] },
  ];

  // ---- Keynotes (the key-layouts slide styles) ------------------------------------------------------------------------
  const SL = styleOf("key-layouts"), dark = "--b:var(--io-slide-dark,var(--io-plate-7,#1B1714));--t:var(--io-slide-dark-on,var(--io-plate-on-7,#FFF9EC))", paper = "--b:var(--io-plate-paper,#E9DCC3);--t:var(--io-plate-ink,#1B1714)";
  const plate = i => `--b:${PL(i)};--t:var(--io-plate-on-${i},${i === 2 || i === 6 ? "#1B1714" : "#FFF9EC"})`;
  const slide = {
    cover: s => `<section class="sl end" style="${dark}"><div class="g" style="max-width:60cqw"><h2 data-k="t" style="font-size:7cqw">${esc(s.h)}</h2><p>${esc(s.p)}</p></div></section>`,
    statement: s => `<section class="sl mid" style="${paper}"><div class="g"><h2 data-k="t" style="font-size:6.6cqw">${esc(s.h)}</h2>${s.p ? `<p>${esc(s.p)}</p>` : ""}</div></section>`,
    number: s => `<section class="sl mid" style="${plate(s.c || 1)}"><div class="g" style="gap:3cqw"><div class="n" data-k="n">${esc(s.n)}</div><h2 style="font-size:4.3cqw">${esc(s.h)}</h2><p>${esc(s.p || SAMPLE)}</p></div></section>`,
    compare: s => `<section class="sl half" style="${dark}">${s.sides.map(([l, n, t], i) => `<div style="background:${PL(i ? 3 : 1)};color:var(--io-plate-on-${i ? 3 : 1},#FFF9EC)"><p style="font-weight:600">${esc(l)}</p><div class="g"><div class="n">${esc(n)}</div><p>${esc(t)}</p></div></div>`).join("")}</section>`,
    steps: s => `<section class="sl md" style="${paper}"><div class="g" style="align-content:space-between"><h2 data-k="t">${esc(s.h)}</h2><ol class="row ln" style="gap:2.4cqw">${s.items.map(([b, t]) => `<li><b>${esc(b)}</b>${esc(t)}</li>`).join("")}</ol></div></section>`,
    points: s => `<section class="sl md" style="${paper}"><div class="g" style="align-content:space-between"><h2 data-k="t">${esc(s.h)}</h2><ul class="row" style="gap:0;margin:0 -6.5cqw -6cqw">${s.items.map(([b, t], i) => `<li style="background:${PL([1, 3, 4][i % 3])};color:var(--io-plate-on-${[1, 3, 4][i % 3]},#FFF9EC);padding:3.4cqw 3cqw 4cqw;min-height:25cqw"><b style="font-size:3.1cqw;line-height:1.1;display:block;margin-bottom:1.2cqw">${esc(b)}</b>${esc(t)}</li>`).join("")}</ul></div></section>`,
    limits: s => `<section class="sl md" style="${dark}"><div class="g" style="align-content:space-between"><h2 data-k="t">${esc(s.h)}</h2><ul>${s.items.map(t => `<li class="q">${esc(t)}</li>`).join("")}</ul></div></section>`,
    close: s => `<section class="sl mid" style="${plate(s.c || 1)}"><div class="g" style="gap:4cqw"><h2 data-k="t" style="font-size:7.4cqw">${esc(s.h)}</h2><ol class="row ln">${s.items.map(t => `<li>${esc(t)}</li>`).join("")}</ol>${s.p ? `<small>${esc(s.p)}</small>` : ""}</div></section>`,
  };
  const talk = (area, list) => list.map(s => ({ name: s.name, area, say: s.say, html: SL + slide[s.k](s) }));
  const KEYNOTES = [
    { id: "key-board-ai", n: "Board update on AI risk", s: "Ten minutes for a board: what runs, what was checked, what's open, what you need from them.", area: "Turn goals into numbers you can check", slides: [
      { k: "cover", name: "Cover", h: "AI in the business: quarterly update", p: "What runs, what we checked, and the two decisions we need.", say: "Say the two decisions up front. Everything else supports them." },
      { k: "number", name: "What runs", n: "14", h: "AI systems in use across the company", p: "Three of them touch customers directly.", say: "Give the count, then say which ones customers see." },
      { k: "points", name: "What changed", h: "Three changes since last quarter", items: [["New", "The support agent went live in March."], ["Retired", "The old pricing model was switched off."], ["Changed", "The fraud score now uses a vendor model."]] },
      { k: "compare", name: "Checked vs not", sides: [["Checked this quarter", "9", "of 14 systems"], ["Not checked", "5", "two of them face customers"]], say: "Don't soften the right-hand side. It's why the board is here." },
      { k: "statement", name: "The open risk", h: "Two customer-facing systems haven't been checked since they changed", p: "Both changed vendors in the last 90 days." },
      { k: "steps", name: "The plan", h: "Closing the gaps by next quarter", items: [["Owners", "Each system gets one named role."], ["Checks", "The two customer systems first."], ["Record", "Every result filed with its date."], ["Report", "Back to this board in 90 days."]] },
      { k: "limits", name: "Limits", h: "What this update doesn't cover", items: ["Tools staff use on their own accounts.", "Vendors' own internal models.", "Anything decided after 1 January."], say: "Say this before someone asks. It's why they'll believe the rest." },
      { k: "close", name: "The ask", h: "Two decisions today", items: ["Approve the owner for each system", "Agree the 90-day deadline"], p: "Sample data. Use your own." }] },
    { id: "key-go-no-go", n: "Release go/no-go", s: "A short meeting that ends in go or hold, with the evidence on one slide each.", area: "Get a new product out the door", slides: [
      { k: "cover", name: "Cover", h: "Release 4.2: go or hold?", p: "Twenty minutes. We leave with a decision." },
      { k: "statement", name: "The rule", h: "We ship only if the candidate is no worse than live on every check", p: "Agreed on 2 December, before any results." },
      { k: "compare", name: "Candidate vs live", sides: [["Live", "94", "of 100 on topic"], ["Candidate", "96", "of 100 on topic"]] },
      { k: "number", name: "Worse on one", c: 2, n: "1", h: "check where the candidate is worse than live", p: "Reply time: 1.8 s to 2.1 s. The limit is 2.5 s." },
      { k: "points", name: "Who said what", h: "Three sign-offs", items: [["Product", "Go."], ["Safety", "Go, if the refusal re-run passes."], ["Support", "Go, with the new help text."]] },
      { k: "limits", name: "Not checked", h: "What we didn't check", items: ["Languages other than English.", "Load above last month's peak."] },
      { k: "close", name: "Decision", c: 3, h: "Go, with one condition", items: ["Re-run the refusal set on Wednesday", "Ship Thursday if it holds"] }] },
    { id: "key-incident", n: "Incident review", s: "What happened, in order, what we'd do again and what we'd change. No blame.", area: "Find out why a problem happened", slides: [
      { k: "cover", name: "Cover", h: "The 12 December outage: what happened", p: "A review to learn from, not to find someone to blame.", say: "Say the no-blame rule out loud before anything else." },
      { k: "number", name: "Impact", n: "47", h: "minutes when the agent gave wrong refund amounts", p: "212 customers affected. All were refunded the right amount by 14 December." },
      { k: "steps", name: "Timeline", h: "What happened, in order", items: [["09:02", "A price file loaded with the wrong currency."], ["09:10", "The agent started quoting from it."], ["09:41", "A customer flagged it."], ["09:49", "The agent was paused."]] },
      { k: "statement", name: "Why", h: "Nothing checked the price file before the agent used it", p: "The check existed for the website, not for the agent." },
      { k: "points", name: "Keep and change", h: "What we'd keep and what we'd change", items: [["Keep", "Pausing the agent in one click."], ["Change", "Check every file before the agent reads it."], ["Add", "A practice drill each quarter."]] },
      { k: "limits", name: "Still unknown", h: "What we still don't know", items: ["Whether other files skip the same check.", "How long the gap has existed."] },
      { k: "close", name: "Actions", c: 4, h: "Three actions, each with an owner", items: ["Add the file check", "Search for other gaps", "Run the drill in March"] }] },
    { id: "key-diligence", n: "Investor diligence room", s: "For founders: the checks behind your claims, on slides an investor's reviewer can follow.", area: "Convince investors to fund you", slides: [
      { k: "cover", name: "Cover", h: "What's behind the numbers", p: "The claims in our deck, and the record behind each one." },
      { k: "statement", name: "The promise", h: "Every number in the deck links to where it came from" },
      { k: "number", name: "Claims", n: "11", h: "numbers in the deck", p: "9 have a record you can open. 2 are our own estimates, marked as such." },
      { k: "compare", name: "Measured by", sides: [["By us", "8", "numbers"], ["By someone else", "3", "numbers"]], say: "Say which is which before they ask." },
      { k: "steps", name: "How to check", h: "How your reviewer can check one", items: [["Pick", "Any number in the deck."], ["Open", "Its record in the room."], ["Re-run", "The check, where it can be re-run."], ["Ask", "Us about anything that doesn't match."]] },
      { k: "limits", name: "Limits", h: "What the room doesn't show", items: ["Customer names. Those come after a signed agreement.", "Numbers after 31 December."] },
      { k: "close", name: "Next", c: 3, h: "Start with the number you doubt most", items: ["Open its record", "Tell us what's missing"] }] },
    { id: "key-lab-results", n: "Lab results talk", s: "For research teams: results with their ranges, what the test set was, and what didn't work.", area: "Turn goals into numbers you can check", slides: [
      { k: "cover", name: "Cover", h: "What our new method does and doesn't do", p: "Results with ranges, on data held back from training." },
      { k: "statement", name: "The question", h: "Does the method still help on cases it has never seen?" },
      { k: "compare", name: "Result", sides: [["Old method", "71", "% right (68 to 74)"], ["New method", "78", "% right (75 to 81)"]], say: "Read the ranges out loud. They don't overlap, and that's the result." },
      { k: "number", name: "Test set", c: 4, n: "3,200", h: "cases held back from training", p: "Drawn from three sources. None used for tuning." },
      { k: "points", name: "What didn't work", h: "What didn't work", items: [["Long inputs", "No gain above 8,000 words."], ["Other languages", "Not tested."], ["Small models", "Gain was inside the noise."]] },
      { k: "limits", name: "Limits", h: "Where the result may not hold", items: ["Data unlike our three sources.", "Tasks that need more than one step."] },
      { k: "close", name: "Close", c: 2, h: "Try it on your own held-back data", items: ["The method and test set are shared", "Tell us where it breaks"] }] },
    { id: "key-vendor-check", n: "What the vendor said, and what we'd check", s: "For buyers: a vendor's claims on one side, the check each one needs on the other.", area: "See how you stack up against rivals", slides: [
      { k: "cover", name: "Cover", h: "Before we sign: what the vendor says, and what we'd check", p: "Five claims from the proposal." },
      { k: "statement", name: "The rule", h: "We treat every claim as a question until there's a record behind it" },
      { k: "points", name: "Claims", h: "Three claims that matter most", items: [["“95% accurate”", "On whose data, and how many cases?"], ["“No data leaves your region”", "Which services does it call?"], ["“Human review on every case”", "Who, and how many a day?"]] },
      { k: "steps", name: "The checks", h: "How we'd check them", items: [["Ask", "For the test set and its size."], ["Run", "The same test on our own cases."], ["Watch", "Where data goes during a trial."], ["Count", "Reviews against cases."]] },
      { k: "number", name: "Cost of skipping", c: 1, n: "3 yrs", h: "the length of the contract we'd be signing", p: "Sample data. Use your own." },
      { k: "limits", name: "Limits", h: "What these checks won't tell us", items: ["How the vendor behaves after a bad quarter.", "Costs past the first year."] },
      { k: "close", name: "Ask", c: 3, h: "Ask the vendor for three things this week", items: ["The test set and its size", "A trial on our cases", "A list of the services it calls"] }] },
  ];

  // ---- register ----------------------------------------------------------------------------------------------------
  const X_SCREEN = "Built from a heading, a list and plain text, so a screen reader reads it in order. Every color has a word beside it.";
  const X_TALK = "Each slide has one heading. The words on the slide are real text, and the speaker notes are separate.";
  const chartX = (P.find(p => p.g === "Charts") || {}).x || "The chart is an image with a spoken description, built from the title and values.";
  for (const s of SCREENS) P.push({ id: s.id, n: s.n, g: "Screens", s: s.s, use: s.use, no: s.no, d: s.d, a: [["heading", "attribute", "Replaces the title"]], x: X_SCREEN, r: s.r || [], live: true, tab: s.tab, states: s.states });
  for (const c of CHARTS) P.push({ id: c.id, n: c.n, g: "Charts", s: c.s, use: c.use, no: c.no, x: chartX, r: ["chart-range"], live: true, states: c.states,
    d: [["title", "text", "Yes", "State the finding or the question"], ...c.d, ["note", "text", "No", "Where the numbers come from"], ["alt", "text", "No", "Your own spoken description"]], a: [["type", "attribute", c.id.slice(6)], ["--io-plate-font", "CSS variable", "The chart's typeface"]] });
  for (const k of KEYNOTES) P.push({ id: k.id, n: k.n, g: "Keynotes", s: k.s, use: ["Keep the order. Each slide answers the question the last one raised.", "Put your own numbers in, and keep the Limits slide."], no: ["Don't cut the Limits slide to save time."],
    d: [["slides", "list", "Yes", "The slides in order, each with its words and speaker notes"]], a: [], x: X_TALK, r: ["key-layouts"], live: true, web: true, states: talk(k.area, k.slides) });
  // related pieces
  const rel = { "io-release-room": ["chart-delta", "io-approvals", "key-go-no-go"], "io-training-run": ["chart-drift", "chart-range"], "io-validation": ["chart-delta", "key-lab-results"], "io-model-register": ["io-agents", "chart-drift"],
    "io-bringup": ["io-checklist", "chart-drift"], "io-claim-desk": ["io-trust-page", "key-diligence"], "io-approvals": ["io-release-room", "io-timeline"], "io-evidence-file": ["io-checklist", "io-approvals"], "io-attack-rounds": ["chart-coverage", "io-drill"],
    "io-trust-page": ["io-claim-desk", "key-diligence"], "key-incident": ["io-timeline", "io-drill"], "key-board-ai": ["io-model-register", "chart-coverage"], "key-vendor-check": ["io-claim-desk", "chart-delta"] };
  for (const p of P) if (rel[p.id]) p.r = rel[p.id];

  // ---- Components (free, in iothreads-ui.js) ------------------------------------------------------------------------
  const LIST = "The list scrolls, and you can reach it with the keyboard.";
  const COMPONENTS = [
    { id: "io-versions", n: "Versions", s: "Every copy of the app that's online, and which ones have been checked.",
      use: ["List previews and branch copies as well as the live one. Builder agents leave one per change.", "Put the unchecked ones first."], no: ["Don't call the app checked when only the live copy was."],
      d: [["url", "text", "Yes", "Where the copy is"], ["kind", "text", "Yes", "production, preview or branch"], ["visibility", "text", "Yes", "public, behind a login, or password"], ["checked", "text", "Yes", "yes or not yet"], ["receipt", "text", "No", "The record of the check"]], x: LIST,
      states: [{ name: "Three copies", area: "Get a new product out the door", data: [{ url: "app.example.com", kind: "production", visibility: "public", checked: "yes", receipt: "r-0142" }, { url: "preview-41.app.example.com", kind: "preview", visibility: "public", checked: "not yet" }, { url: "new-pricing.app.example.com", kind: "branch", visibility: "behind a login", checked: "yes", receipt: "r-0143" }] },
        { name: "All checked", area: "Get a new product out the door", data: [{ url: "app.example.com", kind: "production", visibility: "public", checked: "yes", receipt: "r-0150" }, { url: "preview-44.app.example.com", kind: "preview", visibility: "password", checked: "yes", receipt: "r-0151" }] }] },
    { id: "io-role-grid", n: "Role grid", s: "Each claim about who can do what, tried as each role, with the untried cells left showing.",
      use: ["One column per role the owner named, including logged out.", "Add the cached-pages row when the app sits behind a cache."], no: ["Don't fill a cell nobody tried.", "Don't turn the grid into a score."],
      d: [["roles", "list", "Yes", "The roles, in order"], ["rows", "list", "Yes", "Each: claim, and a cell per role: tested, waiting or not tested"], ["cache", "object", "No", "Per role, whether cached pages were replayed after another role"]], x: "A real table with row and column headers. Each cell has a word, not only a color.",
      states: [{ name: "Partly tried", area: "Show who plays which role on a team", data: { roles: ["Logged out", "Customer", "Staff", "Admin"], rows: [{ claim: "A customer sees only their own invoices", cells: { "Logged out": "tested", Customer: "tested", Staff: "tested", Admin: "waiting" } }, { claim: "Only admins change prices", cells: { "Logged out": "tested", Customer: "tested", Staff: "not tested", Admin: "not tested" } }], cache: { "Logged out": "tested", Customer: "tested", Staff: "waiting", Admin: "not tested" } } },
        { name: "All tried", area: "Show who plays which role on a team", data: { roles: ["Logged out", "Customer", "Admin"], rows: [{ claim: "A customer sees only their own invoices", cells: { "Logged out": "tested", Customer: "tested", Admin: "tested" } }, { claim: "Only admins change prices", cells: { "Logged out": "tested", Customer: "tested", Admin: "tested" } }] } }] },
    { id: "io-approval", n: "Approval", s: "Who approved which change, and when, kept apart from whether the change works.",
      use: ["Show the change itself next to the name, so a reader can see what was approved."], no: ["Don't present an approval as a check. The footer says so and should stay."],
      d: [["change", "text", "Yes", "What was approved"], ["version", "text", "Yes", "The version or commit"], ["by", "text", "Yes", "The role that approved it"], ["at", "text", "Yes", "When"], ["diff", "list", "No", "The changed lines"], ["note", "text", "No", "Anything the approver wrote"]], x: "The changed lines sit behind a button you can open with the keyboard.",
      states: [{ name: "With the change", area: "Get a new product out the door", data: { change: "Refund limit raised for the support agent", version: "commit 4f2a9c1", by: "Support lead", at: "2 Jan, 14:20", diff: ["- refund_limit: 50", "+ refund_limit: 120"], note: "For the January returns window only." } },
        { name: "No detail", area: "Get a new product out the door", data: { change: "New welcome email", version: "preview 41", by: "Marketing lead", at: "30 Dec, 09:05" } }] },
    { id: "io-sources", n: "Sources", s: "One claim and up to three sources, each with its date and whether it's independent.",
      use: ["Put it beside any number you quote from someone else.", "Say when there's only one source."], no: ["Don't count a press release and the article that repeats it as two sources."],
      d: [["claim", "text", "Yes", "The sentence being backed up"], ["sources", "list", "Yes", "Up to 3: outlet, date, says, independent, url"]], x: LIST,
      states: [{ name: "Two sources", area: "See how you stack up against rivals", data: { claim: "The company raised a new round in November", sources: [{ outlet: "A trade paper", date: "18 Nov", says: "reports the round and its lead", independent: true }, { outlet: "The company's blog", date: "18 Nov", says: "announces the round", independent: false }] } },
        { name: "One source", area: "See how you stack up against rivals", data: { claim: "The product has 25 million users", sources: [{ outlet: "The company's press release", date: "18 Nov", says: "states the figure", independent: false }] } }] },
    { id: "io-evidence-map", n: "Evidence map", s: "Every claim in a document, and the sources behind each one.",
      use: ["Run it over a deck or page before it goes out.", "Put the claims with no source at the top."], no: ["Don't treat a claim with only its own company as a source as confirmed."],
      d: [["claim", "text", "Yes", "Each sentence with a number or fact"], ["sources", "list", "No", "Each: outlet, date, independent"]], x: LIST,
      states: [{ name: "One gap", area: "Convince investors to fund you", data: [{ claim: "Opens in under a second", sources: [{ outlet: "Our test, 200 runs", date: "14 Dec", independent: false }] }, { claim: "Rated 4.6 of 5", sources: [{ outlet: "App store page", date: "2 Jan", independent: true }] }, { claim: "Twice as fast as before", sources: [] }] },
        { name: "All sourced", area: "Convince investors to fund you", data: [{ claim: "Used in 40 countries", sources: [{ outlet: "Sign-up records", date: "30 Nov", independent: false }] }, { claim: "Rated 4.6 of 5", sources: [{ outlet: "App store page", date: "2 Jan", independent: true }] }] }] },
    { id: "io-identity", n: "Identity", s: "The fingerprint of a model and its data, and who computed it.",
      use: ["Show it on any result, so a reader can tell which model and data it came from."], no: ["Don't show a fingerprint the sender reported as if the host had computed it."],
      d: [["name", "text", "Yes", "The model's name"], ["model_digest", "text", "Yes", "sha256 of the model files"], ["dataset_digest", "text", "No", "sha256 of the data"], ["computed_by", "text", "Yes", "the host, or the caller"]], x: "Each fingerprint has a copy button with its own label.",
      states: [{ name: "Computed by the host", area: "Say who you are and who is on the team", data: { name: "support-model v3", model_digest: "sha256:9f2c…41ab", dataset_digest: "sha256:07de…c3f0", computed_by: "the host" } },
        { name: "Reported", area: "Say who you are and who is on the team", data: { name: "support-model v3", model_digest: "sha256:9f2c…41ab", computed_by: "the caller" } }] },
  ];
  for (const c of COMPONENTS) P.push({ id: c.id, n: c.n, g: "Components", s: c.s, use: c.use, no: c.no, d: c.d, a: [["heading", "attribute", "Replaces the title"]], x: c.x, r: [], live: true, states: c.states });
  Object.assign(rel, { "io-versions": ["io-role-grid", "io-approval"], "io-role-grid": ["io-versions", "chart-coverage"], "io-approval": ["io-approvals", "io-timeline"], "io-sources": ["io-evidence-map", "io-claim-desk"], "io-evidence-map": ["io-sources", "io-trust-page"], "io-identity": ["io-trust-page", "io-versions"] });
  for (const p of P) if (rel[p.id]) p.r = rel[p.id];
})();
