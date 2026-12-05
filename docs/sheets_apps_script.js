// Paste this whole file into Extensions > Apps Script of the bookings Google Sheet.
// Then: Deploy > New deployment > Web app > Execute as: Me, Who has access: Anyone.
// Copy the web app URL into the agent as SHEETS_WEBAPP_URL.
// Change SECRET below to any random word and give the same word as SHEETS_SECRET.

const SECRET = 'change-me';

const TABS = {
  booking: ['Booked at', 'Booking ID', 'Type', 'Date', 'Time', 'Name', 'Phone', 'Car model', 'City / Workshop', 'Details', 'Call ID'],
  handoff: ['Requested at', 'Call ID', 'Reason', 'Name', 'Phone', 'Priority'],
  transcript: ['Ended at', 'Call ID', 'Duration (s)', 'Models', 'Turns', 'Transcript JSON'],
};
const TAB_NAMES = { booking: 'Bookings', handoff: 'Human handoffs', transcript: 'Call transcripts' };

function sheetFor(kind) {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  let sh = ss.getSheetByName(TAB_NAMES[kind]);
  if (!sh) {
    sh = ss.insertSheet(TAB_NAMES[kind]);
    sh.appendRow(TABS[kind]);
    sh.setFrozenRows(1);
    sh.getRange(1, 1, 1, TABS[kind].length).setFontWeight('bold');
  }
  return sh;
}

function json(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

function doGet(e) {
  const p = e.parameter;
  if (p.secret !== SECRET) return json({ ok: false, error: 'bad secret' });
  if (p.action === 'taken') {
    const rows = sheetFor('booking').getDataRange().getDisplayValues().slice(1);
    const times = rows.filter(r => r[2] === p.kind && r[3] === p.date && r[8] === (p.location || '')).map(r => r[4]);
    return json({ ok: true, times: times });
  }
  if (p.action === 'status') {
    // Did this booking get written? The agent asks this after a timeout, before any retry.
    const rows = sheetFor('booking').getDataRange().getDisplayValues().slice(1);
    return json({ ok: true, exists: rows.some(r => r[1] === p.booking_id) });
  }
  return json({ ok: false, error: 'unknown action' });
}

function doPost(e) {
  const body = JSON.parse(e.postData.contents);
  if (body.secret !== SECRET) return json({ ok: false, error: 'bad secret' });
  const r = body.record || {};
  const now = new Date();
  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    if (body.action === 'booking') {
      const sh = sheetFor('booking');
      // Idempotency: the agent retries with the same Booking ID after a timeout; never write it twice
      if (sh.getDataRange().getDisplayValues().slice(1).some(x => x[1] === r.booking_id)) {
        return json({ ok: true, duplicate: true });
      }
      // Double-booking guard: refuse if the slot was taken a moment ago
      const rows = sh.getDataRange().getDisplayValues().slice(1);
      if (rows.some(x => x[2] === r.kind && x[3] === r.date && x[4] === r.time && x[8] === (r.location || ''))) {
        return json({ ok: false, error: 'slot taken' });
      }
      // Leading apostrophe keeps Sheets from reformatting dates, times and phone numbers
      sh.appendRow([now, r.booking_id, r.kind, "'" + r.date, "'" + r.time, r.name, "'" + r.phone,
                    r.car_model || '', r.location || '', r.details || '', r.call_id || '']);
    } else if (body.action === 'handoff') {
      sheetFor('handoff').appendRow([now, r.call_id || '', r.reason || '', r.name || '', "'" + (r.phone || ''), r.priority || '']);
    } else if (body.action === 'transcript') {
      const t = JSON.stringify(r.turns || []);
      sheetFor('transcript').appendRow([now, r.call_id, r.duration_s, r.models, (r.turns || []).length, t.slice(0, 49000)]);
    } else {
      return json({ ok: false, error: 'unknown action' });
    }
    return json({ ok: true });
  } finally {
    lock.releaseLock();
  }
}
