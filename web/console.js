// Shared helpers for /data and /admin (read-only pages).
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const mins = (s) => { s = Number(s) || 0; return Math.floor(s / 60) + ':' + String(Math.round(s % 60)).padStart(2, '0'); };
function pill(v) {
  const t = String(v || ''); const l = t.toLowerCase();
  const cls = /(booked|passed|yes|confirmed)/.test(l) ? 'ok' : /(cancel|failed|no\b)/.test(l) ? 'bad' : /(resched|changed|updated)/.test(l) ? 'warn' : '';
  return '<span class="pill ' + cls + '">' + esc(t || '-') + '</span>';
}
// Times from the Sheet arrive as UTC ISO text (2026-12-06T14:15:03.000Z) or as "06/12/2026 19:15:03" (already IST).
// Everything on screen is shown in Indian time, like "6 Dec 2026, 7:45 pm".
function toDate(t) {
  if (t == null || t === '') return null;
  const m = String(t).match(/^(\d{2})\/(\d{2})\/(\d{4})[ T](\d{2}):(\d{2})/);
  if (m) return new Date(Date.UTC(+m[3], +m[2] - 1, +m[1], +m[4] - 5, +m[5] - 30));
  const d = new Date(t); return isNaN(d) ? null : d;
}
const _fmt = new Intl.DateTimeFormat('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit', hour12: true });
function when(t) {
  const d = toDate(t); if (!d) return t ? String(t) : '';
  return _fmt.format(d).replace(',', '').replace(/(\d{4}) /, '$1, ').replace(/\b(am|pm)\b/i, (x) => x.toLowerCase());
}
const istDay = (t) => { const d = toDate(t); return d ? new Date(d.getTime() + 19800000).toISOString().slice(0, 10) : 'unknown'; };
let _cache = null;
// The last good copy is kept in this browser, so a slow or failed Sheet read shows that copy (with its time)
// instead of an error, also after a page reload or a restart of the browser.
const SAVED_KEY = 'riya-data-v1';
function savedCopy() {
  try { const s = JSON.parse(localStorage.getItem(SAVED_KEY) || 'null'); return s && s.data && s.data.ok ? s : null; } catch (e) { return null; }
}
function withSaved(failed) {
  const s = savedCopy();
  if (!s || (failed && failed.error === 'setup')) return failed;
  return { ...s.data, stale: true, saved_at: s.saved_at,
    stale_reason: 'Live data is slow right now, so this is the last copy, from ' + when(s.saved_at) + '. It refreshes by itself every minute.' };
}
async function loadData(fresh) {
  if (_cache && !fresh) return _cache;
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), 20000);  // never hang: after 20 s fall back to the last copy
  let d;
  try {
    const r = await fetch('/api/data', { cache: 'no-store', signal: ctl.signal });
    d = await r.json();
  } catch (e) {
    d = { ok: false, error: 'network', message: e && e.name === 'AbortError'
      ? 'The data took too long to load. Please press Refresh in a minute.' : 'Could not load the data: ' + e.message };
  } finally { clearTimeout(timer); }
  if (d && d.ok && !d.stale) {
    try { localStorage.setItem(SAVED_KEY, JSON.stringify({ saved_at: d.fetched_at || new Date().toISOString(), data: d })); } catch (e) { /* storage full or blocked */ }
  }
  _cache = d && d.ok ? d : withSaved(d);
  return _cache;
}
function banner(d) {
  const b = document.getElementById('status');
  if (!b) return;
  if (d && d.ok) { b.hidden = !d.stale; if (d.stale) b.innerHTML = '<b>' + esc(d.stale_reason || 'Showing the last copy.') + '</b>'; return; }
  b.hidden = false;
  const steps = d && d.error === 'setup'
    ? '<ol><li>Open vercel.com, the <b>maruti-voice-agent-web</b> project, <b>Settings</b>, <b>Environment Variables</b>.</li>' +
      '<li>Add <b>SHEETS_WEBAPP_URL</b> with the same Apps Script web app URL the agent uses, and <b>SHEETS_SECRET</b> with the same secret word.</li>' +
      '<li>Go to <b>Deployments</b>, open the menu on the latest one, and click <b>Redeploy</b>.</li></ol>'
    : d && d.error === 'old-script'
    ? '<ol><li>Open the bookings Google Sheet, <b>Extensions</b>, <b>Apps Script</b>.</li><li>Replace all the code with the file docs/sheets_apps_script.js from the repository (keep your secret word on line 8).</li>' +
      '<li>Click <b>Deploy</b>, <b>Manage deployments</b>, the pencil icon, Version <b>New version</b>, <b>Deploy</b>. The URL stays the same.</li></ol>' : '';
  b.innerHTML = '<b>' + esc(d ? d.message : 'Loading') + '</b>' + steps;
}
function alertBox(msg) { const t = document.createElement('div'); t.className = 'toast'; t.textContent = msg; document.body.appendChild(t); setTimeout(() => t.remove(), 2500); }
function latText(l) { if (!l) return ''; return Object.entries(l).map(([k, v]) => k.replace(/_/g, ' ') + ' ' + v + 's').join(' | '); }
function showCall(c) {
  document.querySelectorAll('.drawer').forEach((x) => x.remove());
  const d = document.createElement('div'); d.className = 'drawer';
  d.innerHTML = '<div class="ph"><div><b>' + esc(c.call) + '</b><div class="muted">' + esc(when(c.ended_at)) + ' | ' + mins(c.duration_s) + ' | resolved: ' + esc(c.resolved || '-') +
    ' | ended by ' + esc(c.ended_by || '-') + '</div></div><button>Close</button></div>' +
    c.turns.map((t) => {
      if (t.role === 'startup') return '<div class="turn startup"><span class="r">Start-up</span> connect ' + t.connect_s + 's, ready ' + t.session_ready_s + 's, first words ' + t.greeting_audio_s + 's</div>';
      if (t.role === 'tool') return '<div class="turn tool"><span class="r">Tool: ' + esc(t.name) + '</span> ' + esc(t.args || '') + '<pre>' + esc(t.output || '') + '</pre></div>';
      if (t.role === 'guard' || t.role === 'flag') return '<div class="turn ' + t.role + '"><span class="r">' + (t.role === 'guard' ? 'Guardrail' : 'Flagged') + '</span> ' + esc(t.text || t.note || JSON.stringify(t)) + '</div>';
      return '<div class="turn ' + esc(t.role) + '"><span class="r">' + (t.role === 'user' ? 'Caller' : 'Riya') + ' at ' + t.t + 's</span><div>' + esc(t.text || '') + '</div>' +
        (t.text_en && t.text_en !== t.text ? '<div class="en"><span class="r">English</span> ' + esc(t.text_en) + '</div>' : '') +
        (t.latency ? '<div class="lat">' + esc(latText(t.latency)) + '</div>' : '') + '</div>';
    }).join('');
  d.querySelector('button').onclick = () => d.remove();
  document.body.appendChild(d);
}
