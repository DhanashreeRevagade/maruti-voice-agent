// Every inline <script> in every web page must compile. A single typo stopped /data from showing
// anything on 8 Dec 2026 (missing ")" in the calls table). Run: node web/pages.test.mjs
import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert';

const dir = new URL('./', import.meta.url);
const pages = fs.readdirSync(dir).filter((f) => f.endsWith('.html'));
assert.ok(pages.includes('data.html') && pages.includes('admin.html'), 'data.html and admin.html exist');
let checked = 0;
for (const f of pages) {
  const html = fs.readFileSync(new URL(f, dir), 'utf8');
  const re = /<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g;
  let m;
  while ((m = re.exec(html))) {
    const line = html.slice(0, m.index).split('\n').length;
    assert.doesNotThrow(() => new vm.Script(m[1], { filename: f }), `${f}: inline script at line ${line} does not compile`);
    checked++;
  }
}
for (const f of fs.readdirSync(dir).filter((f) => f.endsWith('.js'))) {
  new vm.Script(fs.readFileSync(new URL(f, dir), 'utf8'), { filename: f });
  checked++;
}
console.log(`pages.test: ${checked} scripts compile`);
