// End to end, no browser and no real model: a real board server (iolin.py board, temp home) and fake providers
// (tools/fake_providers.py), with the real page driven in jsdom; its fetch calls go to the real server.
// Covers what wasn't tested before: the add-provider form (local server and Claude with a key), asking each one, failures, remove,
// and that no key ever reaches the page. Run: JSDOM=/path/to/node_modules/jsdom node tools/ui_integration_test.js
const {spawn, execFileSync} = require('child_process'), path = require('path'), fs = require('fs'), os = require('os'), net = require('net');
let JSDOM; try { ({JSDOM} = require(process.env.JSDOM || 'jsdom')); } catch (e) { console.log('ui integration: skipped (jsdom not installed)'); process.exit(0); }
const ROOT = path.join(__dirname, '..'), KIT = path.join(ROOT, 'verify', 'kit', 'iolin.py');
const sleep = ms => new Promise(r => setTimeout(r, ms));
const freePort = () => new Promise(r => { const s = net.createServer(); s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => r(p)); }); });
let pass = 0, fail = 0; const fails = [];
const ok = (c, n) => { if (c) pass++; else { fail++; fails.push(n); } };

(async () => {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'iolin-ui-')), ih = path.join(home, 'iolin'); fs.mkdirSync(ih);
  fs.writeFileSync(path.join(ih, 'history.jsonl'), JSON.stringify({at: new Date().toISOString(), cmd: 'iolin.py --open', kind: 'offline',
    checks: [{title: 'Signed receipt', what: 'x', ok: true, tamper: false, lines: [['PASS', 'valid']]}]}) + '\n');
  const fport = await freePort();
  const fake = spawn('python3', [path.join(ROOT, 'tools', 'fake_providers.py'), String(fport)], {stdio: ['ignore', 'pipe', 'ignore']});
  await new Promise(r => fake.stdout.once('data', r));
  const fb = `http://127.0.0.1:${fport}`;
  const env = {...process.env, HOME: home, IOLIN_HOME: ih, IOLIN_NO_KEYCHAIN: '1', BROWSER: 'true', IOT_KEY: '', ANTHROPIC_API_KEY: '', OPENAI_API_KEY: '',
    IOLIN_LMS_BASE: fb, IOLIN_OLLAMA_BASE: 'http://127.0.0.1:9', IOLIN_PRESET_BASE_CLAUDE: fb};
  const srv = spawn('python3', [KIT, 'board', '--bg'], {env, stdio: 'ignore'});
  try {
    let sj; for (let i = 0; i < 100 && !fs.existsSync(path.join(ih, 'serve.json')); i++) await sleep(100);
    sj = JSON.parse(fs.readFileSync(path.join(ih, 'serve.json'), 'utf8'));
    const base = `http://127.0.0.1:${sj.port}`, url = `${base}/?t=${sj.tok}`;
    const html = await (await fetch(url)).text();
    const errors = [];
    const dom = new JSDOM(html, {runScripts: 'dangerously', pretendToBeVisual: true, url, beforeParse(w) {
      w.matchMedia = () => ({matches: false, addEventListener() {}}); w.Element.prototype.scrollIntoView = function () {};
      w.HTMLElement.prototype.focus = function () {}; w.location.reload = () => {};
      w.fetch = (u, o) => fetch(new URL(u, base), o);          // the page talks to the real server
      w.addEventListener('error', e => errors.push(String(e.message)));
    }});
    const w = dom.window, $ = s => w.document.querySelector(s), $$ = s => [...w.document.querySelectorAll(s)];
    const click = el => el && el.dispatchEvent(new w.MouseEvent('click', {bubbles: true}));
    const until = async (f, ms = 8000) => { for (let t = 0; t < ms; t += 100) { if (f()) return true; await sleep(100); } return false; };
    const ask = async q => { const k = $$('#log .msg').length; $('#q').value = q; $('#ask').dispatchEvent(new w.Event('submit', {bubbles: true, cancelable: true}));
      await until(() => $$('#log .msg').length >= k + 2 && !$$('#log .bub.wait').length, 12000); return $$('#log .msg').slice(-1)[0].textContent; };
    await sleep(600);
    click($('#fab')); click($('#pv'));
    let items = () => $$('#pvm button[role="menuitemradio"]').map(b => b.textContent);
    ok(await until(() => items().some(t => /LM Studio/.test(t))), 'picker: LM Studio listed from the real server');
    ok(!items().some(t => /cold-13b|embed-1/.test(t)), 'picker: models that are not loaded, and embeddings, are not offered');
    click($$('#pvm button[role="menuitemradio"]').find(b => /local-7b/.test(b.textContent)));
    ok($('#pvn').hidden, 'picker: no notice for a local model');
    ok(/fake local-7b answer/.test(await ask('what failed?')), 'ask: LM Studio answers through the board server');
    click($('#pv')); click($$('#pvm button[role="menuitemradio"]').find(b => /local-err/.test(b.textContent)));
    ok(/didn.t answer/.test(await ask('hello')), 'ask: a failing model gives a plain message');
    // add a local server with a key, then Claude with a key (pointed at the fake)
    const addOne = async (preset, model, key, baseUrl) => {
      click($('#pv')); click($('#pvm .pva'));
      const f = $('#pvm .pvf'), [sel, b, nm, md, ky] = f.querySelectorAll('select,input');
      sel.value = preset; sel.dispatchEvent(new w.Event('change')); if (baseUrl) b.value = baseUrl; md.value = model; if (key) ky.value = key;
      f.dispatchEvent(new w.Event('submit', {bubbles: true, cancelable: true}));
      return until(() => $('#pvm').hidden || /Pick|address|key|model/i.test((f.querySelector('.pvh') || {}).textContent || ''));
    };
    await addOne('local', 'local-7b', 'fake-local-key-SECRET-1', fb + '/v1');
    ok(/Local server/.test($('#pvl').textContent), 'add: a local server is saved and chosen');
    ok(/fake local-7b answer.*auth yes/.test(await ask('summary please')), 'add: the local server answers, with its key sent by the server');
    await addOne('claude', 'claude-test-1', 'fake-claude-key-SECRET-2');
    ok(/Claude/.test($('#pvl').textContent) && !$('#pvn').hidden && /go to Claude/.test($('#pvn').textContent), 'add: Claude is saved, chosen, and the cloud notice shows');
    ok(/fake claude-test-1 answer.*auth yes/.test(await ask('what should I run next?')), 'ask: the added Claude provider answers (Anthropic format)');
    await addOne('claude', 'claude-test-2', '');
    ok(/key/i.test($('#pvm .pvf .pvh').textContent), 'add: Claude without a key is refused in the form');
    click($$('#pvm .pvr').find(b => /Back/.test(b.textContent)) || $('#pv'));
    const page2 = await (await fetch(url)).text(), provs = await (await fetch(base + '/api/providers', {headers: {'X-Iolin-Token': sj.tok}})).text();
    ok(!/SECRET/.test(page2 + provs + w.document.documentElement.outerHTML), 'keys: never in the page, the provider list or the DOM');
    ok(!/SECRET/.test(fs.readFileSync(path.join(ih, 'providers.json'), 'utf8')), 'keys: not in providers.json');
    if (!$('#pvm').hidden) click($('#pv'));
    click($('#pv')); const rm = $$('#pvm .pvr').filter(b => /Remove/.test(b.textContent));
    ok(rm.length === 2, 'remove: both added providers can be removed (got ' + rm.length + ')');
    for (const b of rm) { click(b); await sleep(400); }
    ok(await until(() => !$$('#pvm .pvr').some(b => /Remove/.test(b.textContent))), 'remove: gone from the picker');
    ok(!/SECRET/.test(fs.existsSync(path.join(ih, '.provider-keys.json')) ? fs.readFileSync(path.join(ih, '.provider-keys.json'), 'utf8') : ''), 'remove: keys deleted');
    // the Live watcher and providers keep answering
    const live = await (await fetch(base + '/api/live', {headers: {'X-Iolin-Token': sj.tok}})).json();
    ok(live && live.ok && Array.isArray(live.ports), 'live: the watcher answers with ports');
    ok(errors.length === 0, 'page: no errors' + (errors.length ? ' (' + errors[0] + ')' : ''));
  } finally { srv.kill(); fake.kill(); }
  const total = pass + fail;
  if (fail) { console.log(`ui integration: ${fail} of ${total} failed`); fails.forEach(f => console.log('  x ' + f)); process.exit(1); }
  console.log(`ui integration: ${total} of ${total} passed (real board server, fake providers, add / ask / remove, keys server-side)`);
  process.exit(0);
})();
