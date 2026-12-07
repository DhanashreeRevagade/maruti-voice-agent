// Paste this whole file into Extensions > Apps Script of the bookings Google Sheet.
// First time: Deploy > New deployment > Web app > Execute as: Me, Who has access: Anyone.
// Copy the web app URL into the agent as SHEETS_WEBAPP_URL.
// Updating an existing script: paste, then Deploy > Manage deployments > pencil icon >
// Version: New version > Deploy. The URL stays the same.
// Change SECRET below to any random word and give the same word as SHEETS_SECRET.

const SECRET = 'change-me';

const TABS = {
  booking: ['Booked at', 'Booking ID', 'Type', 'Date', 'Time', 'Name', 'Phone', 'Car model', 'City / Workshop', 'Details',
            'Call ID', 'Status', 'Updated at', 'Change note'],
  handoff: ['Requested at', 'Call ID', 'Reason', 'Name', 'Phone', 'Priority'],
  transcript: ['Ended at', 'Call ID', 'Duration (s)', 'Models', 'Turns', 'Transcript JSON', 'Issue resolved', 'Ended by'],
  evalrun: ['Run at', 'Suite', 'Brain', 'Passed', 'Total', 'Hard failures', 'Judge flags', 'Failed cases', 'Gate', 'Commit'],
};
const TAB_NAMES = { booking: 'Bookings', handoff: 'Human handoffs', transcript: 'Call transcripts', evalrun: 'Test runs' };
// Booking columns (0-based)
const C = { id: 1, kind: 2, date: 3, time: 4, name: 5, phone: 6, car: 7, loc: 8, details: 9, call: 10, status: 11, updated: 12, note: 13 };

function sheetFor(kind) {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  let sh = ss.getSheetByName(TAB_NAMES[kind]);
  if (!sh) {
    sh = ss.insertSheet(TAB_NAMES[kind]);
    sh.setFrozenRows(1);
  }
  // Add any new header columns to an existing tab (older rows simply have them empty)
  const head = TABS[kind];
  if (sh.getLastColumn() < head.length || sh.getRange(1, 1).getValue() === '') {
    sh.getRange(1, 1, 1, head.length).setValues([head]).setFontWeight('bold');
  }
  return sh;
}

function json(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

// A booking still holds its slot unless it was cancelled or moved
function active(row) {
  const s = String(row[C.status] || '').toLowerCase();
  return !(s.indexOf('cancelled') === 0 || s.indexOf('rescheduled') === 0);
}

function last10(p) {
  return String(p || '').replace(/\D/g, '').slice(-10);
}

function bookingRows() {
  const sh = sheetFor('booking');
  const values = sh.getDataRange().getDisplayValues();
  while (values.length && values[0].length < TABS.booking.length) values[0].push('');
  return { sh: sh, rows: values.slice(1).map(r => { while (r.length < TABS.booking.length) r.push(''); return r; }) };
}

function slotTaken(rows, r, exceptId) {
  return rows.some(x => active(x) && x[C.id] !== exceptId && x[C.kind] === r.kind && x[C.date] === r.date &&
                        x[C.time] === r.time && x[C.loc] === (r.location || ''));
}

function appendBooking(sh, r, status) {
  // Leading apostrophe keeps Sheets from reformatting dates, times and phone numbers
  sh.appendRow([new Date(), r.booking_id, r.kind, "'" + r.date, "'" + r.time, r.name, "'" + r.phone,
                r.car_model || '', r.location || '', r.details || '', r.call_id || '', status, '', '']);
}

// Find the caller's own active booking row (1-based sheet row number), checking the phone matches
function ownedRow(rows, bookingId, phone) {
  for (let i = 0; i < rows.length; i++) {
    if (rows[i][C.id] === bookingId) {
      if (last10(rows[i][C.phone]) !== last10(phone)) throw new Error('not your booking');
      if (!active(rows[i])) throw new Error('booking not active');
      return i + 2;
    }
  }
  throw new Error('booking not found');
}

function doGet(e) {
  const p = e.parameter;
  if (p.secret !== SECRET) return json({ ok: false, error: 'bad secret' });
  if (p.action === 'taken') {
    const rows = bookingRows().rows;
    const times = rows.filter(r => active(r) && r[C.kind] === p.kind && r[C.date] === p.date && r[C.loc] === (p.location || ''))
                      .map(r => r[C.time]);
    return json({ ok: true, times: times });
  }
  if (p.action === 'status') {
    // Did this booking get written? The agent asks this after a timeout, before any retry.
    const rows = bookingRows().rows;
    return json({ ok: true, exists: rows.some(r => r[C.id] === p.booking_id) });
  }
  if (p.action === 'find') {
    // The caller's own active bookings, by mobile number only
    const phone = last10(p.phone);
    if (phone.length !== 10) return json({ ok: false, error: 'bad phone' });
    const rows = bookingRows().rows.filter(r => active(r) && last10(r[C.phone]) === phone);
    return json({ ok: true, bookings: rows.map(r => ({
      booking_id: r[C.id], kind: r[C.kind], date: r[C.date], time: r[C.time], name: r[C.name], phone: last10(r[C.phone]),
      car_model: r[C.car], location: r[C.loc], details: r[C.details], status: r[C.status] || 'Booked' })) });
  }
  if (p.action === 'dump') {
    // Read-only copy of every tab for the /data and /admin pages. The page's server masks names and
    // phone numbers before anything reaches a browser.
    const out = {};
    Object.keys(TAB_NAMES).forEach(k => {
      const sh = SpreadsheetApp.getActiveSpreadsheet().getSheetByName(TAB_NAMES[k]);
      // read only the newest rows: the transcripts tab is large, and reading all of it made /data slow
      const limit = Number(p.limit || 300);
      const lastRow = sh ? sh.getLastRow() : 0, cols = sh ? sh.getLastColumn() : 0;
      const first = Math.max(2, lastRow - limit + 1);
      out[k] = { header: sh && lastRow ? sh.getRange(1, 1, 1, cols).getValues()[0] : TABS[k],
                 rows: sh && lastRow >= 2 ? sh.getRange(first, 1, lastRow - first + 1, cols).getValues() : [] };
    });
    return json({ ok: true, tabs: out });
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
      const b = bookingRows();
      // Idempotency: the agent retries with the same Booking ID after a timeout; never write it twice
      if (b.rows.some(x => x[C.id] === r.booking_id)) return json({ ok: true, duplicate: true });
      // Double-booking guard: refuse if the slot was taken a moment ago
      if (slotTaken(b.rows, r, '')) return json({ ok: false, error: 'slot taken' });
      appendBooking(b.sh, r, 'Booked');
    } else if (body.action === 'cancel') {
      const b = bookingRows();
      const row = ownedRow(b.rows, r.booking_id, r.phone);
      b.sh.getRange(row, C.status + 1, 1, 3).setValues([['Cancelled', now, r.reason || '']]);
    } else if (body.action === 'reschedule') {
      const b = bookingRows();
      const row = ownedRow(b.rows, r.booking_id, r.phone);
      const n = r['new'] || {};
      if (b.rows.some(x => x[C.id] === n.booking_id)) return json({ ok: true, duplicate: true });
      if (slotTaken(b.rows, n, r.booking_id)) return json({ ok: false, error: 'slot taken' });
      b.sh.getRange(row, C.status + 1, 1, 3).setValues([['Rescheduled to ' + n.booking_id, now, '']]);
      appendBooking(b.sh, n, 'Booked (rescheduled from ' + r.booking_id + ')');
    } else if (body.action === 'update') {
      const b = bookingRows();
      const row = ownedRow(b.rows, r.booking_id, r.phone);
      const ch = r.changes || {};
      if (ch.car_model) b.sh.getRange(row, C.car + 1).setValue(ch.car_model);
      if (ch.details) b.sh.getRange(row, C.details + 1).setValue(ch.details);
      b.sh.getRange(row, C.status + 1, 1, 3).setValues([['Updated', now, ch.note || '']]);
    } else if (body.action === 'handoff') {
      sheetFor('handoff').appendRow([now, r.call_id || '', r.reason || '', r.name || '', "'" + (r.phone || ''), r.priority || '']);
    } else if (body.action === 'evalrun') {
      sheetFor('evalrun').appendRow([now, r.suite, r.brain, r.passed, r.total, r.hard, r.judge, r.failed, r.gate, r.commit]);
    } else if (body.action === 'transcript') {
      const t = JSON.stringify(r.turns || []);
      sheetFor('transcript').appendRow([now, r.call_id, r.duration_s, r.models, (r.turns || []).length, t.slice(0, 49000),
                                        r.resolved || '', r.ended_by || '']);
    } else {
      return json({ ok: false, error: 'unknown action' });
    }
    return json({ ok: true });
  } catch (err) {
    return json({ ok: false, error: String(err.message || err) });
  } finally {
    lock.releaseLock();
  }
}
