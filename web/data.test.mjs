// Known-answer checks for api/data.js: a slow or dead Sheet must never hang the page.
// Run: node web/data.test.mjs
process.env.SHEETS_WEBAPP_URL = 'https://example.invalid/exec';
process.env.SHEETS_SECRET = 'x';
process.env.DATA_TIMEOUT_MS = '300';
const { default: handler } = await import('./api/data.js');

let failed = 0;
const ok = (c, m) => { if (!c) { failed++; console.error('FAIL', m); } };
const call = async (url = '/api/data') => {
  const out = { headers: {} };
  const res = { setHeader: (k, v) => { out.headers[k] = v; }, status: (c) => { out.code = c; return res; }, json: (b) => { out.body = b; return out; } };
  const t0 = Date.now();
  await handler({ url }, res);
  out.ms = Date.now() - t0;
  return out;
};
const hang = (_u, opts) => new Promise((_res, rej) => opts.signal.addEventListener('abort', () => { const e = new Error('aborted'); e.name = 'AbortError'; rej(e); }));
const good = async () => ({ json: async () => ({ ok: true, tabs: { booking: { rows: [] }, handoff: { rows: [] }, transcript: { rows: [] }, evalrun: { rows: [] } } }) });

// 1. a Sheet that never answers: the page gets a clear message in about the timeout, not a hang
globalThis.fetch = hang;
let r = await call('/api/data?fresh=1');
ok(r.ms < 2000 && r.body.ok === false && r.body.error === 'timeout', 'a hanging sheet gives a timeout message quickly: ' + JSON.stringify(r.body));

// 2. a good answer is shaped and cached
globalThis.fetch = good;
r = await call('/api/data?fresh=1');
ok(r.body.ok === true && Array.isArray(r.body.calls), 'good answer is shaped');
ok(String(r.headers['Cache-Control']).includes('no-store'), 'fresh=1 skips the edge cache');
r = await call();
ok(String(r.headers['Cache-Control']).includes('s-maxage'), 'normal loads can be cached at the edge');

// 3. the sheet dies after a good copy exists: the last copy is served and marked stale
globalThis.fetch = hang;
r = await call('/api/data?fresh=1');
ok(r.body.ok === true && r.body.stale === true, 'last good copy is served when the sheet is slow');

console.log(failed ? 'data api: ' + failed + ' check(s) failed' : 'data api: all checks passed');
process.exit(failed ? 1 : 0);
