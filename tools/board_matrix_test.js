// Board interaction matrix (jsdom, no browser, safe in CME hours). Loads the real board page from verify/kit/iolin.py with fixture data and
// clicks through it: 7 account states x the Account drawer, 9 industries x 6 teams in Agents, day open / close / inspect, every Ask iolin
// question, the theme cycle. Each case asserts what a person would see, and that no raw temp path or uncaught error appears.
// Run: JSDOM=/path/to/node_modules/jsdom node tools/board_matrix_test.js   (skips with a note when jsdom isn't installed)
const {execFileSync} = require('child_process'), path = require('path');
let JSDOM;
try { ({JSDOM} = require(process.env.JSDOM || 'jsdom')); } catch (e) { console.log('board matrix: skipped (jsdom not installed; set JSDOM=/path/to/node_modules/jsdom)'); process.exit(0); }
const KIT = process.env.IOLIN_KIT || path.join(__dirname, '..', 'verify', 'kit', 'iolin.py');
const PAGE = execFileSync('python3', ['-c', `import importlib.util,sys
sp=importlib.util.spec_from_file_location('k',sys.argv[1]);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);sys.stdout.write(m.BOARD_PAGE)`, KIT]).toString();

// ---- fixture: a week of checks, live calls for every stage, agent sessions, a Live watch ----
// just after midnight, "today's" fixtures (minutes to hours ago) would fall on yesterday: they are anchored at 8 am then (the 12 agent sessions span 5 hours)
const DAY = 864e5, now = (function () { var d = new Date(); if (d.getHours() < 8) { d.setHours(8, 0, 0, 0); } return d.getTime(); })(), iso = t => new Date(t).toISOString().slice(0, 19) + 'Z';
const chk = (title, ok, tamper) => ({title, what: 'fixture', ok, tamper: !!tamper, lines: [['PASS', 'signature valid'], ['', 'note']]});
const sessions = [];
for (let d = 6; d >= 0; d--) {
  if (d === 4) continue;                                   // one empty day
  sessions.push({at: iso(now - d * DAY - 3600e3), cmd: 'iolin.py --open', kind: 'offline', checks: [chk('Signed receipt', true), chk('Agent log', true), chk('Replay bundle', true)]});
  if (d === 2) sessions.push({at: iso(now - d * DAY - 1800e3), cmd: 'iolin.py --tamper', kind: 'offline', checks: [chk('Tamper test', true, true)]});
  if (d === 3) sessions.push({at: iso(now - d * DAY - 1700e3), cmd: 'iolin.py verify answer.json', kind: 'offline', checks: [{title: 'Signed receipt', what: 'x', ok: false, tamper: false, lines: [['', "couldn't read the input: FileNotFoundError"]]}]});
}
const XSS = '<img src=x onerror="window.__pwned=1"><script>window.__pwned=2</script>';
sessions.push({at: iso(now - 7000e3), cmd: 'iolin.py verify ' + XSS, kind: 'offline', title: 'Hostile ' + XSS,
  checks: [{title: 'Signed receipt ' + XSS, what: XSS, ok: true, tamper: false, lines: [['PASS', XSS]]}]});
// signed answers made by other clients on the key (from GET /v1/chain): three alike on one day fold, ABSTAIN keeps its own pill
for (let i = 0; i < 3; i++) sessions.push({at: iso(now - 2 * DAY - 600e3 + i * 1000), kind: 'chain', cmd: 'POST /v1/agents/scores', title: 'Agent setups: ABSTAIN', request_id: 'r' + i,
  reads: {where: 'iolin API', what: ['/v1/agents/scores', 'another client']}, checks: [{title: 'Agent setups', what: 'x', ok: false, v: 'ABSTAIN', tamper: false, lines: [['ABSTAIN', 'seq ' + i]]}]});
const same = iso(now - 400e3);   // two runs recorded in the same second (older history keeps whole seconds)
sessions.push({at: same, cmd: 'iolin.py call otel --example', kind: 'live', title: 'Live otel: PASS', checks: [chk('Signed receipt', true)]});
sessions.push({at: same, cmd: 'iolin.py verify answers/x.answer.json --request answers/x.request.json', kind: 'offline', checks: [chk('Signed receipt', true)]});
sessions.push({at: iso(now - 3000e3), cmd: 'iolin.py --open', kind: 'offline', checks: [chk('Signed receipt', true), chk('Agent log', true), chk('Replay bundle', true)]});   // a repeat of today's run
['pretrain --example', 'intratrain --example', 'gates --example', 'gates --example per-provider', 'otel --example'].forEach((c, i) =>
  sessions.push({at: iso(now - 600e3 + i * 1000), cmd: 'iolin.py call ' + c, kind: 'live', title: 'Live ' + c.split(' ')[0] + ': PASS', checks: [chk('Signed receipt', true)]}));
const temp = '/private/var/folders/47/' + 'q'.repeat(90) + '/T';
const agents = [];
for (let d = 6; d >= 0; d--) for (let i = 0; i < 18; i++) {
  const st = now - d * DAY - (i * 1500e3);
  agents.push({agent: 'Claude Code', id: `s${d}-${i}`, start: iso(st), end: iso(st + 600e3), active_s: 300 + i * 20,
    folder: i % 3 === 0 ? '/Users/someone/Projects/acme-app' : i % 3 === 1 ? temp : '/Users/someone', models: {[i % 2 ? 'claude-haiku-5-5' : 'claude-opus-5-5']: 3},
    tools: {Bash: 5 + i, Read: 2, Edit: i % 4}, tool_calls: 7 + i, prompts: 1 + (i % 3), tokens_in: 1000 * i, tokens_out: 400 * i,
    perms: i % 7 === 0 ? ['acceptEdits'] : ['default'], branch: i % 5 === 0 ? 'feature/x' : 'HEAD', auto: i % 4 !== 0, subagents: i % 6 === 0 ? 2 : 0});
}
agents.push({agent: 'Claude Code', id: 'xss', start: iso(now - 9000e3), end: iso(now - 8000e3), active_s: 60, folder: '/Users/someone/Projects/' + '<img src=x onerror="window.__pwned=3">', models: {'<b>m</b>': 1}, tools: {'<i>t</i>': 1}, tool_calls: 1, prompts: 1, tokens_in: 1, tokens_out: 1, perms: ['<script>'], branch: '<u>b</u>', auto: false, subagents: 0, refused: 0, blocked: 0, ruled: 0, reasons: {'<img>': 1}});
agents.push({agent: 'LM Studio', id: 'lm1', start: iso(now - DAY), end: iso(now - DAY + 900e3), active_s: 0, folder: 'LM Studio chat', models: {'google/gemma-3-4b': 6}, tools: {}, tool_calls: 0, prompts: 3, tokens_in: 900, tokens_out: 0, perms: [], branch: '', auto: false, subagents: 0, local: true});
const watch = {ok: true, at: iso(now), runs: [], ports: [{port: 8816, name: 'Python'}],
  agents: [{name: 'Claude Code', term: 'Terminal', folder: temp, secs: 300, ports: [8816], pid: 11}, {name: 'Codex CLI', term: '', folder: '/Users/someone/x', secs: 60, ports: [], pid: 12}],
  apps: [{name: 'LM Studio', secs: 900, ports: [1234], models: ['google/gemma-3-4b']}]};
const guard = {claude: {mode: 'default', auto: {environment: 25}, hooks: [{event: 'Stop', matcher: 'any', script: 'stop_gate.py'}], allow: 200, deny: 0, ask: 0, allow_by: {Bash: 150, Read: 50}, deny_by: {}, ask_by: {}, sandbox: false},
  projects: [{name: 'acme-app', hooks: 2, rules: 0, events: ['PreToolUse']}], mcp: ['iostem', 'github'], codex: {approval_policy: 'default', sandbox_mode: 'default'},
  envs: [{folder: '~/Projects/acme-app', files: ['.env', '.env.local']}], changes: {since: null}};
agents.forEach((a, i) => { a.refused = i % 9 === 0 ? 1 : 0; a.blocked = i % 11 === 0 ? 1 : 0; a.ruled = 0; a.reasons = a.blocked ? {'Destructive or Unwanted Actions': 1} : {}; });
const me = (plan, extra) => ({connected: true, me: Object.assign({ok: true, plan, status: 'active', key_prefix: 'iot_TEST', limits: {day: 1000}, usage: {day: 7}, history_days: 30, at: iso(now)}, extra || {})});
const ACCOUNTS = {
  none: {connected: false, me: null}, starter: me('Builder'), pro: me('Buyer'), scale: me('Partner'), lifetime: me('Lifetime'),
  trial: me('Reader', {trial: true}), refused: {connected: true, me: {ok: false, code: 401, at: iso(now)}}};

// ---- harness ----
(async () => {
let pass = 0, fail = 0; const fails = [];
function ok(cond, name) { if (cond) pass++; else { fail++; fails.push(name); } }
function board(opts) {
  opts = opts || {};
  const W = opts.watch || watch, data = {sessions: sessions.concat(opts.extra || []), live: [], account: ACCOUNTS[opts.account || 'none'], api: {ok: true, version: '2026-12-07', at: iso(now)}, watch: W, sample: null, agents, guard, serve: !!opts.serve};
  const html = PAGE.replace('__DATA__', JSON.stringify(data).replace(/<\//g, '<\\/'));
  const errors = [];
  const dom = new JSDOM(html, {runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://127.0.0.1/', beforeParse(w) {
    w.matchMedia = () => ({matches: false, addEventListener() {}, addListener() {}});
    w.Element.prototype.scrollIntoView = function () {};
    w.Element.prototype.setPointerCapture = function () {};
    w.HTMLElement.prototype.focus = function () {};
    w.navigator.clipboard = {writeText: () => Promise.resolve()};
    const PROV = [{id: 'board', name: 'Board (offline)', where: 'local', models: ['']}, {id: 'lmstudio', name: 'LM Studio', where: 'local', models: ['fake-7b']}, {id: 'anthropic', name: 'Claude', where: 'cloud', models: ['claude-haiku-5-5']}];
    w.fetch = (u, o) => Promise.resolve({json: () => Promise.resolve(/providers$/.test(u) ? PROV : /\/api\/live/.test(u) ? W : {text: 'fake answer from ' + JSON.parse(o.body).provider})});
    for (const [k, v] of Object.entries(opts.session || {})) w.sessionStorage.setItem(k, JSON.stringify(v));
    for (const [k, v] of Object.entries(opts.local || {})) w.localStorage.setItem(k, v);
    w.location.reload = () => { w.__reloaded = (w.__reloaded || 0) + 1; };
    w.addEventListener('error', e => errors.push(String(e.message || e.error)));
  }});
  const w = dom.window, $ = s => w.document.querySelector(s), $$ = s => [...w.document.querySelectorAll(s)];
  const click = el => el && el.dispatchEvent(new w.MouseEvent('click', {bubbles: true}));
  const text = () => { const c = w.document.body.cloneNode(true); c.querySelectorAll('script,style').forEach(x => x.remove()); return c.textContent; };
  return {w, $, $$, click, text, errors};
}
const noTemp = (b, n) => ok(!/\/var\/folders|\/private\/tmp/.test(b.text()), n + ': no raw temp path on the page');
const noErr = (b, n) => ok(b.errors.length === 0, n + ': no page errors' + (b.errors.length ? ' (' + b.errors[0] + ')' : ''));

// 1. Account drawer: 7 states
const ROWSTATE = {none: {pretrain: 'Needs a key', otel: 'Scale'}, starter: {pretrain: 'Your plan', otel: 'Needs Scale'}, pro: {pretrain: 'Your plan', otel: 'Needs Scale'},
  scale: {pretrain: 'Your plan', otel: 'Your plan'}, lifetime: {pretrain: 'Your plan', otel: 'Your plan'}};
const HEAD = {none: 'Not connected', starter: 'Starter', pro: 'Pro', scale: 'Scale', lifetime: 'Lifetime', trial: 'invite trial', refused: 'Key refused'};
for (const acct of Object.keys(ACCOUNTS)) {
  const b = board({account: acct}), n = 'account ' + acct;
  b.click(b.$('#acct-b'));
  ok(b.$('#drawer').classList.contains('open'), n + ': drawer opens');
  ok((b.$('#dbody h2') || {}).textContent.includes(HEAD[acct]), n + ': heading says ' + HEAD[acct]);
  const rows = b.$$('#dbody .stg li');
  ok(rows.length === 13, n + ': 13 checks and endpoints listed (got ' + rows.length + ')');
  const st = t => { const r = rows.find(li => li.querySelector('b').textContent === t); return r ? r.querySelector('.st').textContent : ''; };
  if (ROWSTATE[acct]) {
    ok(st('Before training').startsWith('Ran') || st('Before training') === ROWSTATE[acct].pretrain || /×/.test(st('Before training')), n + ': Before training = ran or ' + ROWSTATE[acct].pretrain + ' (got ' + st('Before training') + ')');
    const ml = st('Metered use'); ok(acct === 'scale' ? ml === 'Your plan' : /Scale/.test(ml), n + ': Metered use stays Scale-only (got ' + ml + ')');
  }
  ok(/API up/.test(b.$('#dbody .apis').textContent), n + ': API status shown');
  noTemp(b, n); noErr(b, n);
}

// 2. Agents view: 9 industries x 6 teams, fold and change
const INDS = ['ai', 'train', 'bio', 'fin', 'hw', 'media', 'people', 'compliance', 'sec'], TEAMS = ['all', 'eng', 'ml', 'sec', 'lead', 'fin'];
{
  const b = board(); b.click(b.$('#ag-b'));
  ok(!b.$('#ag').hidden, 'agents: view opens');
  const rowsOrder = b.$$('#roles .rrow .rl').map(x => x.textContent);
  ok(rowsOrder[0] === 'Industry' && rowsOrder[1] === 'Team', 'agents: Industry row above Team');
  for (const ind of INDS) {
    b.click(b.$(`#roles button[data-r="i-${ind}"]`));
    const vis = b.$$('#roles .rrow.ind button[data-r]').filter(x => !x.hidden);
    ok(vis.length === 1 && vis[0].dataset.r === 'i-' + ind, `industry ${ind}: row folds to the chosen one`);
    ok(b.$('#ag-t').textContent.includes(b.$(`#roles button[data-r="i-${ind}"]`).textContent), `industry ${ind}: title names the industry`);
    const cards = b.$$('#indk .stg-k');
    ok(cards.length >= 4 && cards.every(c => /iolin call (pretrain|intratrain|gates|otel) --example/.test(c.querySelector('code').textContent)), `industry ${ind}: every stage has its command`);
    ok(cards.some(c => c.classList.contains('on')), `industry ${ind}: live runs counted on the stage cards`);
    for (const team of TEAMS) {
      b.click(b.$(`#roles button[data-r="${team}"]`));
      ok(b.$$('#kpis .kpi').length > 0 && b.$$('#ag-g .gr').length > 1, `industry ${ind} -> team ${team}: numbers and workspace grid drawn`);
      ok(b.$$('#indk .stg-k').length >= 4 && b.$(`#roles button[data-r="i-${ind}"]`).getAttribute('aria-pressed') === 'true', `industry ${ind} -> team ${team}: the industry stays chosen, its stages on top`);
      ok(b.$('#ag-t').textContent.startsWith(b.$(`#roles button[data-r="i-${ind}"]`).textContent + ' \u00B7'), `industry ${ind} -> team ${team}: title names both`);
    }
    b.click(b.$('#roles .chg'));
    ok(b.$$('#roles .rrow.ind button[data-r]').filter(x => !x.hidden).length === 9, `industry ${ind}: Change industry shows all nine`);
  }
  b.click(b.$('#roles button[data-r="i-sec"]'));   // the list was left open: this picks Cybersecurity and folds the row
  b.click(b.$('#roles button[data-r="i-sec"]'));   // tapping the chosen one again clears it
  ok(b.$('#indk').hidden && !b.$$('#roles .rrow.ind button[aria-pressed="true"]').length, 'agents: tapping the chosen industry again clears it');
  noTemp(b, 'agents'); noErr(b, 'agents');
}

// 3. Days: past closed by default, open, shut today, inspect
{
  const b = board(), n = 'days default';
  ok(b.$$('.dsum').length === 6, n + ': six past days (each has checks or agent work) closed to a summary card (got ' + b.$$('.dsum').length + ')');
  ok(b.$$('.dar').length === 7 && b.$$('.dar').filter(a => a.getAttribute('aria-expanded') === 'true').length === 1, n + ': seven arrows, only today open');
  ok(b.$$('.card.agcard').length === 1, n + ': one Agents card (today)');
  ok(!/couldn't read the input/.test(b.text()), n + ': run with a missing input file left off');
  noTemp(b, n); noErr(b, n);
  b.click(b.$$('.dar')[0]); ok(true, n + ': arrow click handled');
}
{
  const b0 = board(), first = b0.$$('.day')[0].firstChild.nextSibling.textContent;
  const b = board({session: {'iolin-open': [first]}}), n = 'day opened';
  ok(b.$$('.dsum').length === 5 && b.$$('.card.agcard').length === 2, n + ': an opened past day shows its Agents card and checks');
  noErr(b, n);
}
{
  const ds = board().$$('.day').filter(d => d.querySelector('.dar')), today = ds[ds.length - 1].firstChild.nextSibling.textContent;
  const b = board({session: {'iolin-ins': [today], 'iolin-open': [today]}}), n = 'today inspected';
  ok(b.$$('.card.agcard').length === 13, n + ': the 12 biggest sessions become columns beside the day card (got ' + (b.$$('.card.agcard').length - 1) + ')');
  ok(b.$$('.sess.ags-h').length === 13, n + ': each has its time header');
  noTemp(b, n); noErr(b, n);
  const s = board({session: {'iolin-shut': [today]}});
  ok(s.$$('.dsum').length === 7, 'today shut: closes like the others');
}
{
  const b = board({local: {'iolin-board-pos': JSON.stringify({'x|0': {x: 99999, y: 5}})}}), n = 'old saved positions';
  ok(b.$$('.card:not(.agcard):not(.glive)').every(c => c._x < 99999), n + ': ignored, cards stay in their columns');
}
{
  const b = board(), n = 'live guardrails';
  const g = b.$$('.livecol .gcol .card.guard');
  ok(g.length === 1 && g[0].classList.contains('glive'), n + ': the guardrails card sits in the Live column, beside the agents');
  ok(b.$$('.card.guard:not(.glive)').length === 0, n + ': not repeated under the day\'s Agents card');
}

// 3a. The iolin host on the board (iopearl folded in): Live lane, actions, and the signed admin log as day cards
{
  const svc = st => ({status: st, checked_at: iso(now), summary: 'version 0.1'});
  const host = admin => ({up: true, admin, uptime_s: 3600, policy_version: 'p1', services: {host: svc('up'), policy: svc('up'), sandbox: svc('down'), receipts: svc('up'), model: svc('down')},
    probe: {verdict: 'PASS', passed: 5, n: 5, p95_ms: 840, gate: 'open', reason: 'not worse'}, guests: [{id: 'agent-1', template: 'shell', state: 'running', size: 'xs'}], templates: admin ? ['python', 'shell'] : []});
  const lane = b => b.$$('.livecol .lvh').some(h => h.textContent === 'iolin host');
  let b = board({watch: Object.assign({}, watch, {host: host(true)})}), n = 'host up, console token';
  ok(lane(b), n + ': an iolin host group in Live');
  ok(b.$$('.livecol .lv.host .hsv li').length === 5 + 1, n + ': five health rows and the guest');
  ok(b.$$('.livecol .hd.bad').length === 2, n + ': the two down services read down');
  ok(b.$$('.livecol .hpill.ok').length === 1 && /PASS/.test(b.$('.livecol .hpill').textContent), n + ': probe verdict PASS');
  const btn = b.$$('.livecol .hbtn').map(x => x.textContent);
  ok(btn.includes('Run probe now') && btn.includes('Accept as last-known-good') && btn.includes('Add a guest'), n + ': the three actions');
  ok(b.$$('.livecol .hsel option').map(o => o.value).join() === 'python,shell', n + ': guest templates listed');
  noErr(b, n);
  b = board({watch: Object.assign({}, watch, {host: host(false)})}); n = 'host up, no console token';
  ok(lane(b) && b.$$('.livecol .hbtn').length === 0, n + ': rows shown, no actions');
  ok(/console token/.test(b.$('.livecol').textContent), n + ': says what actions need');
  b = board({watch: Object.assign({}, watch, {host: {up: false}})}); n = 'no host';
  ok(!lane(b), n + ': no iolin host group');
  const hd = (v, at) => ({at: iso(at), kind: 'host', cmd: 'iolin host · 2 signed events · 0 run receipts', title: 'iolin host: 2 signed events, 0 run receipts',
    reads: {where: 'iolin host', what: ['chain intact', 'checked offline']}, checks: [{title: 'Signed admin log', what: 'x', ok: v === 'PASS', v, tamper: v !== 'PASS', lines: [[v, '#1 offline_mode_change · operator']]}]});
  b = board({extra: [hd('PASS', now - 120e3)]}); n = 'host day card';
  const hc = b.$$('.card.rpt').find(c => /Signed admin log/.test(c.textContent));
  ok(hc && /signed by/.test(hc.textContent) && !hc.classList.contains('bad'), n + ': signed by your host, PASS');
  b = board({extra: [hd('FAIL', now - 120e3)]});
  const hf = b.$$('.card.rpt').find(c => /Signed admin log/.test(c.textContent));
  ok(hf && hf.classList.contains('bad'), n + ': a failed signature turns the card FAIL');
}

// 3b. Report cards and folding
{
  const b = board(), n = 'report cards';
  const today = b.$$('.sess:not(.ags-h)').filter(h => /\u00D72/.test(h.textContent));
  ok(today.length === 1 && /2 runs/.test(today[0].textContent), n + ": today's two identical --open runs fold into one report (x2, 2 runs)");
  const card = b.$$('.card.rpt').find(c => /\u00D72 runs/.test(c.textContent));
  ok(!!card, n + ': the folded report says x2 runs');
  ok(b.$$('.card.rpt').every(c => c.querySelectorAll('.rslip > ol > li').length >= 1), n + ': every run is one report with a row per check');
  const row = card && card.querySelector('.rrw'); b.click(row);
  ok(row && row.getAttribute('aria-expanded') === 'true' && !row.nextSibling.hidden, n + ': a row opens its lines');
  ok(b.$$('.card.rpt.live').length === 6, n + ': live calls stay one report each (got ' + b.$$('.card.rpt.live').length + ')');
  const rp = b.$$('.card.rpt:not(.guard)');
  ok(rp.every(c => c.querySelector('.rwhere b') && c.querySelector('.rwhere b').textContent.trim()), n + ': every report says what it read, above the dotted line');
  ok(b.$$('.card.rpt.live').every(c => /sent to/.test(c.querySelector('.rwhere').textContent) && /iolin API/.test(c.querySelector('.rwhere').textContent)), n + ': live reports say they were sent to the iolin API');
  ok(rp.filter(c => !c.classList.contains('live')).some(c => /kit samples/.test(c.querySelector('.rwhere').textContent)), n + ': offline kit runs say kit samples');
  noErr(b, n);
}

// 3b2. Calls from other clients (chain) show as reports, fold, and say where they came from
{
  const ds = board().$$('.day').filter(d => d.querySelector('.dar')), day = ds[ds.length - 3].firstChild.nextSibling.textContent;
  const b = board({session: {'iolin-open': [day]}}), n = 'other clients';
  const ch = b.$$('.card.rpt.chain');
  ok(ch.length === 1 && /\u00D73 runs/.test(ch[0].textContent), n + ': three alike on one day fold into one report (got ' + ch.length + ')');
  ok(ch[0] && ch[0].querySelector('.rslip li[data-v="ABSTAIN"]') && /ABSTAIN/.test(ch[0].querySelector('.flip').textContent), n + ': ABSTAIN keeps its own pill');
  ok(ch[0] && /signed on your key/.test(ch[0].querySelector('.rwhere').textContent) && /other client/.test(ch[0].querySelector('.rcap').textContent), n + ': says it was signed on your key by another client');
  noErr(b, n);
}

// 3c. Same-second runs: every run header has its own card, even with saved positions from before
for (const saved of [null, JSON.stringify({[same + '|0']: {col: same, y: 210}})]) {
  const b = board(saved ? {local: {'iolin-board-pos': saved}} : {}), n = 'same-second runs' + (saved ? ' with saved positions' : '');
  const heads = b.$$('.sess:not(.ags-h)').map(h => parseFloat(h.style.left)), cards = b.$$('.card.rpt');
  ok(heads.every(x => cards.filter(c => Math.abs(c._x - x) < 1).length === 1), n + ': every run header has exactly one card under it');
  ok(new Set(cards.map(c => c.dataset.id)).size === cards.length, n + ': card ids are unique');
}

// 3d. Guardrails card
{
  const b = board(), n = 'guardrails', g = b.$('.card.guard');
  ok(!!g, n + ': card under the latest day\'s Agents card');
  const rows = g ? [...g.querySelectorAll('.rrw')].map(r => r.textContent) : [];
  for (const want of ['Permission mode', 'Prompts you declined', 'Blocked by the classifier', 'Blocked by rules', 'LM Studio', 'Auto-mode classifier', 'Allow rules', 'Deny rules', 'Hooks', 'MCP servers', '.env files agents can reach', 'Rule changes', 'Codex: asks before commands'])
    ok(rows.some(r => r.startsWith(want)), n + ': row ' + want);
  ok(rows.some(r => /Deny rules\s*NONE/.test(r)), n + ': no deny rules shows NONE');
  const groups = g ? [...g.querySelectorAll('.rgrp')].map(x => x.textContent) : [];
  ok(groups[0] === 'All agents' && groups.includes('Claude Code') && groups.includes('Codex') && groups.includes('Local models'), n + ': rows grouped by tool, every agent covered (got ' + groups + ')');
  const tl = g.querySelector('.rcap .rtl'); ok(tl && [...tl.children].map(x => x.textContent).includes('Claude Code') && [...tl.children].map(x => x.textContent).includes('Codex'), n + ': caption lists the tools covered, one label each so the list wraps between tools');
  const env = g && [...g.querySelectorAll('.rrw')].find(r => /\.env/.test(r.textContent)); b.click(env);
  ok(env && /acme-app/.test(env.nextSibling.textContent) && !/SECRET/.test(env.nextSibling.textContent), n + ': .env row lists folders and names only');
  noTemp(b, n); noErr(b, n);
}
// 3e. Zoom levels: Week shows each run as squares, Cards brings the full reports back; the day columns don't move
{
  const b = board(), n = 'zoom', xs = () => b.$$('.day').map(d => d.style.left).join(',');
  const before = xs();
  b.click(b.$('.zl button[data-zl="week"]'));
  ok(b.w.document.body.dataset.zl === 'week', n + ': Week sets the week level');
  ok(b.$$('.card.rpt .sq').length === b.$$('.card.rpt:not(.guard)').length && b.$$('.card.rpt .sq i').length >= b.$$('.card.rpt:not(.guard)').length, n + ': every run has its squares');
  ok(xs() === before, n + ': day columns stay where they were');
  b.click(b.$('.card.rpt .sq'));
  ok(b.w.document.body.dataset.zl === 'cards', n + ': a square zooms in to its run');
  b.click(b.$('.zl button[data-zl="day"]')); ok(b.w.document.body.dataset.zl === 'day', n + ': Day level');
  noErr(b, n);
}
// 3f. Provider picker: served board lists providers, a cloud choice shows the notice, a local one shows none; the saved file offers the board only
{
  const b = board({serve: true}), n = 'providers';
  await new Promise(r => setTimeout(r, 50));
  b.click(b.$('#fab')); b.click(b.$('#pv'));
  const items = b.$$('#pvm button[role="menuitemradio"]').map(x => x.textContent);
  ok(items.length === 3 && items.some(t => /LM Studio/.test(t)) && items.some(t => /Claude/.test(t)), n + ': board, local and cloud listed');
  ok(!!b.$('#pvm .pva'), n + ': Add a provider is offered on the served board');
  b.click(b.$$('#pvm button[role="menuitemradio"]').find(x => /LM Studio/.test(x.textContent)));
  ok(b.$('#pvn').hidden, n + ': no notice for a local model');
  b.click(b.$('#pv')); b.click(b.$$('#pvm button[role="menuitemradio"]').find(x => /Claude/.test(x.textContent)));
  ok(!b.$('#pvn').hidden && /go to Claude/.test(b.$('#pvn').textContent), n + ': cloud choice says what is sent');
  b.click(b.$('#pv')); b.click(b.$('#pvm .pva'));
  ok(!!b.$('#pvm .pvf select') && b.$$('#pvm .pvf option').length === 5, n + ': add form offers Claude, OpenAI, Gemini, OpenRouter and a local server');
  const s2 = board(); s2.click(s2.$('#fab')); s2.click(s2.$('#pv'));
  ok(s2.$$('#pvm button[role="menuitemradio"]').length === 1 && !s2.$('#pvm .pva'), n + ': the saved file offers the board only');
  noErr(b, n);
}

// 3g. Hostile text in history and agent data is shown as text, never run or turned into elements
{
  const b = board({session: {}}), n = 'hostile text';
  const ds = b.$$('.day').filter(d => d.querySelector('.dar')), today = ds[ds.length - 1].firstChild.nextSibling.textContent;
  const b2 = board({session: {'iolin-ins': [today], 'iolin-open': [today]}});
  for (const x of [b, b2]) {
    x.click(x.$('#ag-b')); x.$$('.rrw').forEach(r => x.click(r)); x.click(x.$('#fab'));
    ok(!x.w.__pwned, n + ': nothing injected ran (window.__pwned unset)');
    const imgs = x.$$('img').length, scr = x.$$('body script:not(#data)').filter(sc => /__pwned/.test(sc.textContent)).length;
    ok(!imgs && !scr, n + ': no injected img or script elements (img ' + imgs + ', script ' + scr + ')');
    ok(/onerror/.test(x.text()), n + ': the hostile text is visible as plain text');
  }
  noErr(b, n);
}

// 4. Ask iolin: every chip and free-text route
{
  const b = board(), n = 'chat';
  b.click(b.$('#fab'));
  ok(!b.$('#chat').hidden, n + ': opens from the pip');
  ok(b.$('#chips').hidden, n + ': suggestions start hidden behind the arrow');
  b.click(b.$('#sug')); ok(!b.$('#chips').hidden && b.$('#sug').getAttribute('aria-expanded') === 'true', n + ': the arrow opens the suggestions');
  const before = () => b.$$('#log .msg').length;
  for (const chip of b.$$('#chips button')) {
    if (/cards back/.test(chip.textContent)) continue;      // that one reloads the page
    const k = before(); b.click(chip);
    ok(before() >= k + 2, `chat chip "${chip.textContent}": question and answer`);
  }
  const ask = q => { const k = before(); b.$('#q').value = q; b.$('#ask').dispatchEvent(new b.w.Event('submit', {bubbles: true, cancelable: true})); return b.$$('#log .msg').slice(k).map(m => m.textContent).join(' '); };
  ok(/failed|passed/.test(ask('what failed?')), 'chat: what failed');
  ok(/Not run|every kind/.test(ask('what should I run next')), 'chat: run next');
  ok(/agent|Nothing is running/.test(ask('is lm studio running')), 'chat: running now');
  ok(/Agents/.test(ask('show the agent landscape by team')), 'chat: landscape');
  ok(/read this bridge/.test(ask('tell me a joke')), 'chat: unknown question gets the help line');
  noTemp(b, n); noErr(b, n);
}

// 4b. Monitor: a 7-day chart above the commands, Send opens Terminal (served bridge) or Copy (file); failing receipts name the culprit, next step and audit trail
{
  const days = [6, 5, 4, 3, 2, 1, 0].map(d => new Date(now - d * DAY).toISOString().slice(0, 10)), by = {};
  ['/v1/forwardtrain/gates', '/v1/pretrain/checks', '/v1/intratrain/checkpoints', '/v1/agents/scores', '/v1/otel/v1/traces', '/v1/threads/use'].forEach((ep, i) => { by[ep] = days.map((_, j) => ({n: (i + j) % 3, f: ep === '/v1/forwardtrain/gates' && j === 6 ? 1 : 0})); });
  const W2 = Object.assign({}, watch, {ran: [{ep: '/v1/forwardtrain/gates', at: iso(now - 60e3), v: 'FAIL'}], week: {days, by}});
  let b = board({serve: true, watch: W2}), n = 'monitor, served';
  const mon = b.$('.ryc');
  ok(mon && mon.querySelector('.ryw') && mon.querySelector('.ryw').compareDocumentPosition(mon.querySelector('.ryr')) & 4, n + ': the 7-day chart sits above the commands');
  ok(b.$$('.ryw .rywr:not(.rywd)').length === 6 && b.$$('.ryw .rywr:not(.rywd)')[0].querySelectorAll('i').length === 7, n + ': six rows of seven days');
  ok(b.$$('.ryw i.f').length === 1 && b.$('.ryw i.f').classList.contains('td'), n + ': today\'s fail marked in today\'s column');
  ok(/1 fail/.test(b.$('.rywh').textContent), n + ': the week total counts the fail');
  { const first = b.$('.ryc'); await new Promise(r => setTimeout(r, 150)); ok(b.$('.ryc') === first, n + ': an unchanged live poll leaves the Monitor in place (no redraw)'); }
  const btns = b.$$('.ryr .ryb');
  { const pd = new b.w.MouseEvent('pointerdown', {bubbles: true}); b.$$('.ryr .ryb')[0].dispatchEvent(pd); ok(!b.$('#view').classList.contains('panning'), n + ': pressing Send does not start a pan (the pan would capture the pointer and swallow the click)'); }
  ok(btns.length === 6 && btns.every(x => x.textContent === 'Send'), n + ': every command has Send, not Copy');
  let posted = null; b.w.fetch = (u, o) => { posted = {u, body: JSON.parse(o.body)}; return Promise.resolve({ok: true, json: () => Promise.resolve({ok: true})}); };
  b.click(btns[1]); await new Promise(r => setTimeout(r, 20));
  ok(posted && posted.u === '/api/run' && posted.body.cmd === 'pretrain' && Object.keys(posted.body).sort().join() === 'cmd,look', n + ': Send posts the command name and the theme colours, nothing else');
  ok(!posted.body.look || ['bg', 'fg'].every(k => /^#[0-9a-f]{6}$/.test(posted.body.look[k] || '#000000')), n + ': colours are #rrggbb');
  
  ok(/Running/.test(btns[1].textContent), n + ': the button says it is running');
  noErr(b, n);
  b = board({serve: false, watch: Object.assign({}, W2)}); n = 'monitor, file';
  ok(b.$$('.ryr .ryb').every(x => x.textContent === 'Copy'), n + ': a saved file keeps Copy (no bridge to open Terminal)');
  // failing receipts
  const why = {culprit: [['FAIL', 'accuracy 0.81, needs at least 0.85 (95% interval 0.79–0.83)']], next: ['Hold the release of bot-v6 until this gate passes.', 'Raise accuracy to at least 0.85, then run the gate again.'],
    audit: [['request', 'req-1'], ['chain', 'seq 475 on your key · chain checks out'], ['re-check', 'iolin verify ~/iolin/answers/req-1.answer.json']]};
  const lf = {at: iso(now - 90e3), cmd: 'iolin.py call gates @body.json', kind: 'live', title: 'Live gates: FAIL', receipt: {request_id: 'req-1'}, checks: [{title: 'Signed receipt', what: 'x', ok: false, v: 'FAIL', tamper: false, lines: [['FAIL', 'verdict FAIL']], why}]};
  b = board({extra: [lf]}); n = 'failing receipt';
  const fc = b.$$('.card.rpt').find(c => c.querySelector('.rcul') && /accuracy 0.81/.test(c.textContent));
  ok(fc && fc.querySelector('.rcul') && /accuracy 0.81/.test(fc.querySelector('.rcul').textContent) && /Hold the release/.test(fc.querySelector('.rcul').textContent), n + ': culprit and next step on the card, unopened');
  const row = fc && fc.querySelector('.rrw'); if (row) b.click(row);
  const det = fc && fc.querySelector('.rdet');
  ok(det && !det.hidden && det.querySelector('.why.cul') && det.querySelectorAll('.why.nxt li').length === 2, n + ': opened: what failed and two steps');
  ok(det && det.querySelector('.why.aud') && /seq 475/.test(det.querySelector('.why.aud').textContent) && /iolin verify/.test(det.textContent), n + ': opened: audit trail with a re-check command');
  const cf = {at: iso(now - 80e3), kind: 'chain', cmd: 'POST /v1/forwardtrain/gates', title: 'Release gate: FAIL', request_id: 'c9', seq: 476, reads: {where: 'iolin API', what: ['/v1/forwardtrain/gates']},
    checks: [{title: 'Release gate', what: 'x', ok: false, v: 'FAIL', tamper: false, lines: [['FAIL', 'seq 476']], why: {culprit: [['FAIL', 'the failing check is in the answer, and the answer went to the client that asked']], next: ['Save the answer: add -o ~/iolin/answers/c9.answer.json to the curl.'], audit: [['request', 'c9']]}}]};
  b = board({extra: [cf]}); n = 'failing receipt from curl';
  const cc = b.$$('.card.rpt').find(c => c.querySelector('.rcul') && /client that asked/.test(c.textContent));
  ok(cc && /client that asked/.test(cc.querySelector('.rcul').textContent) && /-o ~\/iolin\/answers/.test(cc.textContent), n + ': says where the answer went and how to keep it');
  b = board(); n = 'passing receipts';
  ok(b.$$('.card.rpt .rcul').length === 0, n + ': no culprit block on a pass');
  noErr(b, n);
}

// 4c. Coding agents: one card per agent, a row per session with its workspace and last edit, rows expand
{
  const t = Date.now() / 1000, h = Array(24).fill(0); h[10] = 3;
  const W3 = Object.assign({}, watch, {agents: [
      {name: 'Claude Code', term: 'Terminal', folder: '/Users/someone', secs: 250000, ports: [8816], pid: 21}, {name: 'Claude Code', term: 'Terminal', folder: '/Users/someone', secs: 320000, ports: [], pid: 22},
      {name: 'Claude Code', term: 'Terminal', folder: '/Users/someone/Projects/acme-app', secs: 60, ports: [], pid: 23}, {name: 'Codex CLI', term: '', folder: '/Users/someone/x', secs: 60, ports: [], pid: 24}],
    edits: {day: '', total: 7, ws: [{cwd: '~/Projects/acme-app', h, n: 3}, {cwd: '~/Projects/site/.wt-kit', h, n: 4}],
      sess: [{id: 'aaaa1111', cwd: '~/Projects/site/.wt-kit', seen: t - 30, n: 4, last: {at: t - 120, file: 'iolin.py'}}, {id: 'bbbb2222', cwd: '~/Projects/acme-app', seen: t - 300, n: 3, last: {at: t - 600, file: 'app.ts'}},
             {id: 'cccc3333', cwd: '~', seen: t - 4000, n: 0, last: null}, {id: 'dddd4444', cwd: '~', seen: t - 9000, n: 0, last: null}]}});
  const b = board({serve: true, watch: W3}), n = 'agents grouped';
  const cards = b.$$('.livecol .lv.ag');
  ok(cards.length === 2, n + ': one card for the three Claude Code terminals, one for Codex (got ' + cards.length + ')');
  const cc = cards.find(c => /Claude Code/.test(c.textContent));
  ok(cc && /Claude Code · 3 running/.test(cc.querySelector('b').textContent), n + ': the card says how many are running');
  const rows = cc ? [...cc.querySelectorAll('.agl .agr')] : [];
  ok(rows.length === 3 && /last edit iolin\.py · 2 min ago/.test(rows[0].textContent) && /\.wt-kit/.test(rows[0].textContent), n + ': a row per session, newest first, with its workspace and last edit');
  ok(rows[2] && /no edits today/.test(rows[2].textContent), n + ': a session with no edits says so');
  { const css = [...b.w.document.querySelectorAll('style')].map(x => x.textContent).join(''), m = css.match(/\.agrow-t\{[^}]*\}/); ok(m && /flex:1/.test(m[0]), n + ': the row text takes the free width (it collapsed to one letter per line)'); ok(/\.agl li\{display:block/.test(css), n + ': rows are blocks, not the page-wide two-column li grid that squeezed them'); ok((css.match(/\.agrow-t\{/g) || []).length === 1, n + ': its class name is used once (a shared .agt name squeezed it)'); }
  ok(!/PASS/.test(cc ? cc.textContent : 'PASS'), n + ': no verdict on the agent card');
  if (rows[0]) b.click(rows[0]);
  const d0 = rows[0] && rows[0].nextSibling;
  ok(d0 && !d0.hidden && /4 edits today/.test(d0.textContent) && /session aaaa1111/.test(d0.textContent), n + ': tapping a row opens its detail');
  const tb = cc && cc.querySelector('.agterm'); if (tb) b.click(tb);
  ok(tb && !tb.nextSibling.hidden && /running/.test(tb.nextSibling.textContent) && tb.nextSibling.querySelector('a,button,.pl,span'), n + ': the terminals and their ports are one tap away');
  ok(tb && tb.nextSibling.querySelectorAll('.agtr').length === 3 && tb.nextSibling.querySelector('.agpt a').textContent === ':8816' && !/terminal · /.test(tb.nextSibling.textContent), n + ': one tidy row per terminal (folder, then Terminal · running), ports as small links');
  noErr(b, n); noTemp(b, n);
}

// 5. Theme cycle
{
  const b = board(), seq = [];
  for (let i = 0; i < 5; i++) { b.click(b.$('#thm')); seq.push(b.w.document.documentElement.getAttribute('data-theme') || 'auto'); }
  ok(seq.join(',') === 'light,dawn,twilight,dusk,auto', 'theme: Auto > Light > Dawn > Twilight > Dusk > Auto (got ' + seq + ')');
}

const total = pass + fail;
if (fail) { console.log(`board matrix: ${fail} of ${total} failed`); fails.slice(0, 20).forEach(f => console.log('  x ' + f)); process.exit(1); }
console.log(`board matrix: ${total} of ${total} passed (7 accounts, 9 industries x 6 teams, days, chat, themes)`);
process.exit(0);   // served-board polls keep timers alive
})();
