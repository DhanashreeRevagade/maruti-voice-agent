// Known-answer tests for every number on /admin. Run: node web/metrics.test.mjs
import assert from 'assert/strict';
await import('./metrics.js');
const M = globalThis.Metrics;
const near = (a, b, e = 1e-9) => assert.ok(Math.abs(a - b) < e, `${a} !~ ${b}`);

// median and percentile
assert.equal(M.median([3, 1, 2]), 2);
assert.equal(M.median([4, 1, 2, 3]), 2.5);            // even count: average of the two middle values
assert.equal(M.median([]), null);
assert.equal(M.pctile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 0.9), 9);   // nearest rank: 9th of 10, not the max
assert.equal(M.pctile([5], 0.9), 5);
assert.equal(M.pctile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11], 0.9), 10);

// times: UTC ISO and the Sheet's local text; Indian-time days
assert.equal(M.istDay('2026-12-06T18:45:00Z'), '2026-12-07');        // 12:15 am IST next day
assert.equal(M.istDay('2026-12-06T18:29:00Z'), '2026-12-06');
assert.equal(M.istDay('06/12/2026 19:15:03'), '2026-12-06');

const turn = (role, o = {}) => ({ role, t: 0, ...o });
const call = (id, ended, turns, o = {}) => ({ call: id, ended_at: ended, duration_s: 120, resolved: 'yes', turns, ...o });
const reply = (resp, brain, voice) => turn('assistant', { text: 'ok', latency: { response_s: resp, llm_node_ttft: brain, tts_node_ttfb: voice } });
const heard = (stt, eou) => turn('user', { text: 'hi', latency: { transcription_delay: stt, end_of_turn_delay: eou } });

// reply time: first assistant message per caller turn only, typed turns skipped, outliers dropped and counted
const c1 = call('a', '2026-12-06T10:00:00Z', [
  turn('startup', { greeting_audio_s: 2 }),
  heard(1.0, 0.8), reply(3.0, 0.5, 0.4), reply(9.9, 0.5, 0.4),   // second reply in the same turn must be ignored
  heard(1.2, 1.5), reply(4.0, 0.6, 0.5),
  turn('user', { text: 'typed' }), reply(1.0, 0.3, 0.2),           // no user timing: still has response_s here -> counted
]);
const c2 = call('b', '2026-12-06T11:00:00Z', [heard(1.0, 1.0), reply(5.0, 0.7, 0.6), heard(1, 1), reply(500, 1, 1)]);
const rt = M.replyTurns([c1, c2]);
assert.deepEqual(rt.rows.map((r) => r.response), [3, 4, 1, 5]);
assert.equal(rt.skipped, 1);                                          // the 500 s value
const stages = M.stageBreakdown(rt.rows);
assert.equal(stages.n, 3);                                            // the typed turn lacks stt/eou
// turns with all timings: (3.0: wait 1.0, brain .5, voice .4), (4.0: wait 1.5, .6, .5), (5.0: wait 1.0, .7, .6)
near(stages.wait, (1.0 + 1.5 + 1.0) / 3); near(stages.brain, (0.5 + 0.6 + 0.7) / 3); near(stages.voice, (0.4 + 0.5 + 0.6) / 3);
near(stages.total, 4);
near(stages.wait + stages.brain + stages.voice + stages.rest, stages.total);   // the bar adds up exactly

// tools: statuses, and what counts as a system failure
const tool = (out) => turn('tool', { name: 'search_faq', output: out });
const ts = M.toolStats([call('t', '2026-12-06T10:00:00Z', [
  tool('X (status: success). ok'), tool('X (status: validation_failure). bad number'), tool('X (status: slot_unavailable). taken'),
  tool('X (status: service_unavailable). sheet slow'), tool('X (status: error). boom'), tool('Error parsing arguments'), tool('X (status: no_results). none')])]);
assert.equal(ts.total, 7); assert.equal(ts.system, 3); assert.equal(ts.by.validation_failure, 1); assert.equal(ts.by.no_results, 1);

// full analysis on a small dataset with known answers
const NOW = '2026-12-06T14:00:00Z';
const data = {
  calls: [
    call('c1', '2026-12-06T10:00:00Z', [turn('user', { text: 'Brezza test drive' }), reply(3, .5, .4), turn('tool', { name: 'prepare_test_drive', output: 'X (status: success)' })], { duration_s: 180, resolved: 'yes' }),
    call('c2', '2026-12-06T11:00:00Z', [turn('user', { text: 'service' }), reply(5, .5, .4)], { duration_s: 60, resolved: 'no' }),
    call('c3', '2026-12-05T11:00:00Z', [turn('user', { text: 'faq' }), reply(1, .5, .4)], { resolved: 'not_asked' }),
    call('c4', '2026-12-06T12:00:00Z', [turn('user', { text: 'x' }), reply(2, .5, .4)], { resolved: 'partly' }),
    call('c5', '2026-12-06T12:30:00Z', [turn('user', { text: 'x' }), reply(2, .5, .4)], { resolved: 'not_answered' }),
    call('check-AB12', '2026-12-06T12:40:00Z', [], {}),                        // self-check call: excluded
    call('c6', '2026-12-06T12:50:00Z', [], {}),                                // empty: excluded
  ],
  bookings: [
    { booked_at: NOW, id: 'B1', type: 'Test drive', date: '7 Dec', call: 'c1', status: 'Booked' },
    { booked_at: NOW, id: 'B2', type: 'Service', date: '8 Dec', call: 'c2', status: 'Rescheduled to B3' },
    { booked_at: NOW, id: 'B3', type: 'Service', date: '9 Dec', call: 'c2', status: 'Booked (rescheduled from B2)' },
    { booked_at: NOW, id: 'B4', type: 'Test drive', date: '7 Dec', call: 'c1', status: 'Cancelled' },
    { booked_at: NOW, id: 'TEST-AB1', type: 'Test drive', date: "'2030-01-01", call: 'check', status: 'Booked' },
  ],
  handoffs: [{ at: NOW, call: 'c1', reason: 'brakes', priority: 'high' }, { at: NOW, call: 'c1', reason: 'person', priority: 'normal' }, { at: NOW, call: 'check-AB12', reason: 'x' }],
  runs: [{ at: NOW, suite: 'cases', passed: 80, total: 100 }, { at: NOW, suite: 'catalogue', passed: 40, total: 50 }],
};
const a = M.analyse(data, { days: 7, now: NOW });
assert.equal(a.nCalls, 5); assert.equal(a.nTestCallsExcluded, 2);
assert.deepEqual(a.perDay, { '2026-12-06': 4, '2026-12-05': 1 });
assert.equal(M.analyse(data, { days: 1, now: NOW }).nCalls, 4);               // today only
assert.equal(a.reply.n, 5); assert.equal(a.reply.median, 2); assert.equal(a.reply.p90, 5);   // [1,2,2,3,5]: median 2, nearest-rank p90 = 5th value
assert.equal(a.resolution.answered, 3); near(a.resolution.rate, 1 / 3);       // yes / (yes + partly + no)
assert.equal(a.resolution.not_asked, 1); assert.equal(a.resolution.not_answered, 1);
assert.equal(a.bookings.rows, 4); assert.equal(a.bookings.requests, 3);       // replacement row not a new request, TEST row excluded
assert.equal(a.bookings.active, 2); assert.equal(a.bookings.cancelled, 1); assert.equal(a.bookings.moved, 1);
assert.deepEqual(a.bookings.byType, { 'Test drive': 2, Service: 1 });
assert.equal(a.handoff.rows, 2); assert.equal(a.handoff.calls, 1); near(a.handoff.rate, 1 / 5);
assert.equal(a.nTestBookingsExcluded, 1);
near(a.suites.cases[0].rate, 0.8); assert.equal(Object.keys(a.suites).length, 2);
// cost: one 180 s call = 3 min: stt 1.47, voice 2 chars... brain .42, hosting free (0)
const k = M.callCost({ duration_s: 180, turns: [{ role: 'assistant', text: 'a'.repeat(1500) }] });
near(k.stt, 1.47); near(k.voice, 3.0); near(k.brain, 0.42); near(k.hosting, 0); near(k.total, 4.89);
console.log('metrics: all checks passed');
