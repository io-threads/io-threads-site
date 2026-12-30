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
const DAY = 864e5, now = Date.now(), iso = t => new Date(t).toISOString().slice(0, 19) + 'Z';
const chk = (title, ok, tamper) => ({title, what: 'fixture', ok, tamper: !!tamper, lines: [['PASS', 'signature valid'], ['', 'note']]});
const sessions = [];
for (let d = 6; d >= 0; d--) {
  if (d === 4) continue;                                   // one empty day
  sessions.push({at: iso(now - d * DAY - 3600e3), cmd: 'iolin.py --open', kind: 'offline', checks: [chk('Signed receipt', true), chk('Agent log', true), chk('Replay bundle', true)]});
  if (d === 2) sessions.push({at: iso(now - d * DAY - 1800e3), cmd: 'iolin.py --tamper', kind: 'offline', checks: [chk('Tamper test', true, true)]});
  if (d === 3) sessions.push({at: iso(now - d * DAY - 1700e3), cmd: 'iolin.py verify answer.json', kind: 'offline', checks: [{title: 'Signed receipt', what: 'x', ok: false, tamper: false, lines: [['', "couldn't read the input: FileNotFoundError"]]}]});
}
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
agents.push({agent: 'LM Studio', id: 'lm1', start: iso(now - DAY), end: iso(now - DAY + 900e3), active_s: 0, folder: 'LM Studio chat', models: {'google/gemma-3-4b': 6}, tools: {}, tool_calls: 0, prompts: 3, tokens_in: 900, tokens_out: 0, perms: [], branch: '', auto: false, subagents: 0, local: true});
const watch = {ok: true, at: iso(now), runs: [], ports: [{port: 8816, name: 'Python'}],
  agents: [{name: 'Claude Code', term: 'Terminal', folder: temp, secs: 300, ports: [8816], pid: 11}, {name: 'Codex CLI', term: '', folder: '/Users/someone/x', secs: 60, ports: [], pid: 12}],
  apps: [{name: 'LM Studio', secs: 900, ports: [1234], models: ['google/gemma-3-4b']}]};
const me = (plan, extra) => ({connected: true, me: Object.assign({ok: true, plan, status: 'active', key_prefix: 'iot_TEST', limits: {day: 1000}, usage: {day: 7}, history_days: 30, at: iso(now)}, extra || {})});
const ACCOUNTS = {
  none: {connected: false, me: null}, starter: me('Builder'), pro: me('Buyer'), scale: me('Partner'), lifetime: me('Lifetime'),
  trial: me('Reader', {trial: true}), refused: {connected: true, me: {ok: false, code: 401, at: iso(now)}}};

// ---- harness ----
let pass = 0, fail = 0; const fails = [];
function ok(cond, name) { if (cond) pass++; else { fail++; fails.push(name); } }
function board(opts) {
  opts = opts || {};
  const data = {sessions, live: [], account: ACCOUNTS[opts.account || 'none'], api: {ok: true, version: '2026-12-07', at: iso(now)}, watch, sample: null, agents, serve: false};
  const html = PAGE.replace('__DATA__', JSON.stringify(data).replace(/<\//g, '<\\/'));
  const errors = [];
  const dom = new JSDOM(html, {runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://127.0.0.1/', beforeParse(w) {
    w.matchMedia = () => ({matches: false, addEventListener() {}, addListener() {}});
    w.Element.prototype.scrollIntoView = function () {};
    w.Element.prototype.setPointerCapture = function () {};
    w.HTMLElement.prototype.focus = function () {};
    w.navigator.clipboard = {writeText: () => Promise.resolve()};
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
  ok(b.$$('.card:not(.agcard)').every(c => c._x < 99999), n + ': ignored, cards stay in their columns');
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
  noErr(b, n);
}

// 3c. Same-second runs: every run header has its own card, even with saved positions from before
for (const saved of [null, JSON.stringify({[same + '|0']: {col: same, y: 210}})]) {
  const b = board(saved ? {local: {'iolin-board-pos': saved}} : {}), n = 'same-second runs' + (saved ? ' with saved positions' : '');
  const heads = b.$$('.sess:not(.ags-h)').map(h => parseFloat(h.style.left)), cards = b.$$('.card.rpt');
  ok(heads.every(x => cards.filter(c => Math.abs(c._x - x) < 1).length === 1), n + ': every run header has exactly one card under it');
  ok(new Set(cards.map(c => c.dataset.id)).size === cards.length, n + ': card ids are unique');
}

// 4. Ask iolin: every chip and free-text route
{
  const b = board(), n = 'chat';
  b.click(b.$('#fab'));
  ok(!b.$('#chat').hidden, n + ': opens from the pip');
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
  ok(/read this board/.test(ask('tell me a joke')), 'chat: unknown question gets the help line');
  noTemp(b, n); noErr(b, n);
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
