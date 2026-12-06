// Shared helpers for /data and /admin (read-only pages).
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const mins = (s) => { s = Number(s) || 0; return Math.floor(s / 60) + ':' + String(Math.round(s % 60)).padStart(2, '0'); };
function pill(v) {
  const t = String(v || ''); const l = t.toLowerCase();
  const cls = /(booked|passed|yes|confirmed)/.test(l) ? 'ok' : /(cancel|failed|no\b)/.test(l) ? 'bad' : /(resched|changed|updated)/.test(l) ? 'warn' : '';
  return '<span class="pill ' + cls + '">' + esc(t || '-') + '</span>';
}
let _cache = null;
async function loadData(fresh) {
  if (_cache && !fresh) return _cache;
  try { _cache = await (await fetch('/api/data', { cache: 'no-store' })).json(); }
  catch (e) { _cache = { ok: false, error: 'network', message: 'Could not load the data: ' + e.message }; }
  return _cache;
}
function banner(d) {
  const b = document.getElementById('status');
  if (!b) return;
  if (d && d.ok) { b.hidden = true; return; }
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
  d.innerHTML = '<div class="ph"><div><b>' + esc(c.call) + '</b><div class="muted">' + esc(c.ended_at) + ' | ' + mins(c.duration_s) + ' | resolved: ' + esc(c.resolved || '-') +
    ' | ended by ' + esc(c.ended_by || '-') + '</div></div><button>Close</button></div>' +
    c.turns.map((t) => {
      if (t.role === 'startup') return '<div class="turn startup"><span class="r">Start-up</span> connect ' + t.connect_s + 's, ready ' + t.session_ready_s + 's, first words ' + t.greeting_audio_s + 's</div>';
      if (t.role === 'tool') return '<div class="turn tool"><span class="r">Tool: ' + esc(t.name) + '</span> ' + esc(t.args || '') + '<pre>' + esc(t.output || '') + '</pre></div>';
      if (t.role === 'guard' || t.role === 'flag') return '<div class="turn ' + t.role + '"><span class="r">' + (t.role === 'guard' ? 'Guardrail' : 'Flagged') + '</span> ' + esc(t.text || t.note || JSON.stringify(t)) + '</div>';
      return '<div class="turn ' + esc(t.role) + '"><span class="r">' + (t.role === 'user' ? 'Caller' : 'Riya') + ' at ' + t.t + 's</span><div>' + esc(t.text || '') + '</div>' +
        (t.latency ? '<div class="lat">' + esc(latText(t.latency)) + '</div>' : '') + '</div>';
    }).join('');
  d.querySelector('button').onclick = () => d.remove();
  document.body.appendChild(d);
}
