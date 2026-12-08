// The /data and /admin pages keep the last good copy in the browser and show it, with its time, when the
// live read fails or is slow (her ask 8 Dec 2026). Run: node web/cache.test.mjs
import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert';

const store = {};
const sandbox = {
  localStorage: { getItem: (k) => store[k] ?? null, setItem: (k, v) => { store[k] = String(v); } },
  AbortController, setTimeout, clearTimeout, Intl, Date, JSON, console, document: { getElementById: () => null },
  fetch: null,
};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(new URL('./console.js', import.meta.url), 'utf8') + '\n;this.loadData = loadData;', sandbox);

const good = { ok: true, fetched_at: '2026-12-08T03:00:00.000Z', calls: [{ call: 'c1' }], bookings: [], handoffs: [], runs: [] };
sandbox.fetch = async () => ({ json: async () => good });
let d = await sandbox.loadData(true);
assert.equal(d.ok, true); assert.ok(!d.stale);
assert.ok(store['riya-data-v1'], 'a good load is saved');

sandbox.fetch = async () => { const e = new Error('aborted'); e.name = 'AbortError'; throw e; };
d = await sandbox.loadData(true);
assert.equal(d.ok, true, 'a timeout shows the saved copy, not an error');
assert.equal(d.stale, true);
assert.match(d.stale_reason, /last copy, from 8 Dec 2026, 8:30 am/);
assert.equal(d.calls[0].call, 'c1');

sandbox.fetch = async () => ({ json: async () => ({ ok: false, error: 'sheet', message: 'Sheet error' }) });
d = await sandbox.loadData(true);
assert.equal(d.ok, true, 'a sheet error also shows the saved copy');

sandbox.fetch = async () => ({ json: async () => ({ ok: false, error: 'setup', message: 'setup' }) });
d = await sandbox.loadData(true);
assert.equal(d.ok, false, 'a setup problem is shown, never hidden behind old data');
console.log('cache.test.mjs: all passed');
