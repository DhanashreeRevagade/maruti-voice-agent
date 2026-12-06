// Vercel serverless function behind /data and /admin: reads the Google Sheet through the Apps Script
// web app ("dump", read-only) and returns it with personal details masked. The Sheet itself keeps the
// full records; these pages are public, so no full name or phone number ever leaves this function.
// Needs two Vercel environment variables, the same values the agent uses: SHEETS_WEBAPP_URL, SHEETS_SECRET.

let cache = { at: 0, body: null };
const TTL_MS = 60 * 1000;

const maskPhone = (p) => {
  const d = String(p || '').replace(/\D/g, '').slice(-10);
  return d.length >= 6 ? d.slice(0, 2) + 'xxxxxx' + d.slice(-2) : (d ? 'xxxx' : '');
};
const maskName = (n) => {
  const parts = String(n || '').trim().split(/\s+/).filter(Boolean);
  return parts.map((w) => w[0].toUpperCase() + '.').join(' ');
};
// Any run of 6+ digits (with spaces or dashes inside) in free text is treated as a phone number
const maskDigits = (s) => String(s || '').replace(/(\d[\d\s-]{4,}\d)/g, (m) => {
  const d = m.replace(/\D/g, '');
  return d.length >= 6 ? d.slice(0, 2) + 'x'.repeat(d.length - 4) + d.slice(-2) : m;
});
const escapeRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

export function shape(tabs) {
  const rowsOf = (k) => (tabs[k] && tabs[k].rows) || [];
  // Every name in Bookings and Handoffs is blanked wherever it appears in free text (reasons, notes,
  // transcripts), since callers say their names aloud
  const hide = [...new Set([...rowsOf('booking').map((r) => r[5]), ...rowsOf('handoff').map((r) => r[3])]
    .flatMap((n) => String(n || '').split(/\s+/)).filter((w) => w.length > 2))].sort((a, b) => b.length - a.length);
  const nameRe = hide.length ? new RegExp('(' + hide.map(escapeRe).join('|') + ')', 'gi') : null;
  const clean = (s) => { let out = maskDigits(s); if (nameRe) out = out.replace(nameRe, (w) => w[0].toUpperCase() + '.'); return out; };

  const bookings = rowsOf('booking').map((r) => ({
    booked_at: r[0], id: r[1], type: r[2], date: r[3], time: r[4], name: maskName(r[5]), phone: maskPhone(r[6]),
    car: r[7], place: r[8], details: clean(r[9]), call: r[10], status: r[11] || 'Booked', updated: r[12], note: clean(r[13]) }));
  const handoffs = rowsOf('handoff').map((r) => ({ at: r[0], call: r[1], reason: clean(r[2]), name: maskName(r[3]), phone: maskPhone(r[4]), priority: r[5] }));
  const calls = rowsOf('transcript').map((r) => {
    let turns = [];
    try { turns = JSON.parse(r[5] || '[]'); } catch (e) { turns = []; }
    turns = turns.map((t) => {
      const o = { ...t };
      if (o.text) o.text = clean(o.text);
      if (o.note) o.note = clean(o.note);
      if (o.args) o.args = clean(o.args);
      if (o.output) o.output = clean(String(o.output)).slice(0, 1500);
      return o;
    });
    return { ended_at: r[0], call: r[1], duration_s: Number(r[2]) || 0, models: r[3], turns: turns, resolved: r[6], ended_by: r[7] };
  });
  const runs = rowsOf('evalrun').map((r) => ({ at: r[0], suite: r[1], brain: r[2], passed: Number(r[3]) || 0, total: Number(r[4]) || 0,
                                                 hard: Number(r[5]) || 0, judge: Number(r[6]) || 0, failed: r[7], gate: r[8], commit: r[9] }));
  return { ok: true, fetched_at: new Date().toISOString(), bookings, handoffs, calls, runs };
}

export default async function handler(req, res) {
  res.setHeader('Cache-Control', 'no-store');
  const { SHEETS_WEBAPP_URL, SHEETS_SECRET } = process.env;
  if (!SHEETS_WEBAPP_URL || !SHEETS_SECRET) {
    return res.status(200).json({ ok: false, error: 'setup', message: 'The page server does not have the Sheet settings yet (SHEETS_WEBAPP_URL and SHEETS_SECRET in Vercel).' });
  }
  const now = Date.now();
  if (cache.body && now - cache.at < TTL_MS) return res.status(200).json(cache.body);
  try {
    const u = SHEETS_WEBAPP_URL + '?action=dump&limit=300&secret=' + encodeURIComponent(SHEETS_SECRET);
    const r = await fetch(u, { redirect: 'follow' });
    const j = await r.json();
    if (!j.ok) {
      const old = j.error === 'unknown action';
      return res.status(200).json({ ok: false, error: old ? 'old-script' : 'sheet', message: old
        ? 'The Google Apps Script is an older version without the read-only "dump" action. Re-deploy it (see the steps on this page).'
        : 'The Sheet answered with an error: ' + j.error });
    }
    cache = { at: now, body: shape(j.tabs || {}) };
    return res.status(200).json(cache.body);
  } catch (e) {
    return res.status(200).json({ ok: false, error: 'network', message: 'Could not reach the Sheet: ' + String(e.message || e) });
  }
}
