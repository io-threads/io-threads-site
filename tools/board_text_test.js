// Board text guard (no browser, safe in CME hours): draws the iolin board's Live list from a fixture and checks that
// (a) no raw temp path reaches the page, (b) no text run longer than 48 characters lacks a break opportunity,
// (c) every card text class has the overflow-wrap rule. Run: node tools/board_text_test.js  (build_verify_kits.py runs it first)
const {execFileSync} = require('child_process'), path = require('path'), assert = require('assert');
const KIT = process.env.IOLIN_KIT || path.join(__dirname, '..', 'verify', 'kit', 'iolin.py');
const longTmp = '/private/var/folders/47/' + 'x'.repeat(100) + '/T/claude-run-0001';
const fixture = {sessions: [], live: [], account: {connected: false, me: null}, api: {}, agents: [], sample: null,
  watch: {ok: true, at: '2026-12-30T00:00:00Z', runs: [], ports: [{port: 8816, name: 'Python', what: 'local server'}],
    agents: [{name: 'Claude Code', term: 'Terminal', folder: longTmp, secs: 120, ports: [], pid: 1},
             {name: 'Claude Code', term: '', folder: '/Users/someone/Projects/iothreads-site/.wt-verify-dl/verify/kit', secs: 60, ports: [8816], pid: 2},
             {name: 'Codex CLI', term: 'terminal', folder: '/Users/someone', secs: 30, ports: [], pid: 3}],
    apps: [{name: 'LM Studio', secs: 600, ports: [1234], models: ['google/gemma-3-4b']}]}};
const page = execFileSync('python3', ['-c', `import importlib.util,sys,json
sp=importlib.util.spec_from_file_location('k',sys.argv[1]);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
sys.stdout.write(m.BOARD_PAGE.replace('__DATA__',json.dumps(json.loads(sys.argv[2])).replace('</','<\\\\/')))`, KIT, JSON.stringify(fixture)]).toString();
const css = [...page.matchAll(/<style[^>]*>([\s\S]*?)<\/style>/g)].map(m => m[1]).join('\n');
const js = [...page.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]).join('\n');
const data = page.match(/<script id="data"[^>]*>([\s\S]*?)<\/script>/)[1];

// a tiny DOM that keeps every text the page writes
const texts = [];
function node() {
  const n = new Proxy(function () {}, {
    get(t, k) {
      if (k === Symbol.toPrimitive) return () => 0;
      if (k === 'length') return 0;
      if (k === 'then') return undefined;
      if (k === 'appendChild' || k === 'insertBefore' || k === 'append' || k === 'after') return x => x;
      if (k === 'textContent' || k === 'innerHTML') return '';
      if (k === 'querySelectorAll' || k === 'children') return () => [];
      return n;
    },
    set(t, k, v) { if ((k === 'textContent') && typeof v === 'string') texts.push(v); return true; },
    apply() { return n; }
  });
  return n;
}
const N = node();
global.window = global;
global.document = {createElement: () => node(), createTextNode: x => { texts.push(String(x)); return N; },
  getElementById: i => i === 'data' ? {textContent: data} : N, querySelector: () => N, querySelectorAll: () => [],
  addEventListener() {}, documentElement: N, body: N, hidden: false};
Object.assign(global, {addEventListener() {}, innerWidth: 1280, innerHeight: 800, requestAnimationFrame: () => 0, setTimeout: () => 0, setInterval: () => 0,
  localStorage: {getItem: () => null, setItem() {}, removeItem() {}}, sessionStorage: {getItem: () => null, setItem() {}, removeItem() {}, clear() {}},
  location: {search: '', reload() {}}, matchMedia: () => ({matches: false, addEventListener() {}}), fetch: () => ({then: () => ({then: () => ({catch() {}})})})});
eval(js);

const out = texts.join('\n');
// (a) temp paths never reach the page
assert(!/\/var\/folders|\/private\/tmp/.test(out), 'a raw temp path reached the page: ' + (out.match(/.{0,40}\/(var\/folders|private\/tmp).{0,40}/) || [''])[0]);
assert(out.includes('Temporary folder'), 'the temp folder should read "Temporary folder"');
// one naming pattern: "Claude Code · Terminal", "Claude Code · terminal", never "in a terminal"
assert(!/ in a terminal| in Terminal/.test(out), 'app names should read "Name · terminal", not "in a terminal"');
assert(out.includes('Claude Code · 2 running'), 'expected one "Claude Code · 2 running" card for both terminals');
assert(out.includes('Terminal · running') && !/terminal · running/.test(out), 'each terminal reads "Terminal · running …", capitalised the same way');
// (b) no run longer than 48 characters without a space, hyphen, slash or dot to break at
const runs = out.split(/[\s\-\/.·…,]+/).filter(r => r.length > 48);
assert(runs.length === 0, 'unbroken text over 48 chars: ' + runs.slice(0, 3).join(' | '));
// (c) every card text class carries the wrap rule
const guard = (css.match(/([^{}]*)\{[^}]*overflow-wrap:anywhere/g) || []).join(' ');
for (const sel of ['.lv .meta', '.lv b', '.sess', '.body', '.body li', '.agh', '.agkv dt', '.dsum'])
  assert(guard.includes(sel), 'missing overflow-wrap:anywhere on ' + sel);
// report captions are short labels: they wrap between words, never inside one
assert(/\.rcap,\.rcap \*\{overflow-wrap:normal;white-space:nowrap\}/.test(css), 'report caption labels must not break inside a word');
assert(/\.rcap \.rtl\{[^}]*flex-wrap:wrap/.test(css), 'the guardrails tool list must wrap between tools');
console.log('board text guard: ok (' + texts.length + ' texts checked)');
