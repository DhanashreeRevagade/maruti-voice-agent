// Every number on /admin comes from this file, so each one can be tested and explained.
// Pure functions only: no page, no network. Tests: web/metrics.test.mjs (run: node web/metrics.test.mjs).
// Definitions shown on the page and in docs/METRICS.md come from DEFS at the bottom.
(function (root) {
  const isNum = (x) => typeof x === 'number' && isFinite(x);
  const clean = (a) => a.filter(isNum).sort((x, y) => x - y);

  // Median: the middle value, or the average of the two middle values when the count is even.
  function median(a) {
    a = clean(a); const n = a.length; if (!n) return null;
    const m = n >> 1; return n % 2 ? a[m] : (a[m - 1] + a[m]) / 2;
  }
  // Percentile by the nearest-rank method: the smallest value that at least p of the values are at or below.
  function pctile(a, p) {
    a = clean(a); const n = a.length; if (!n) return null;
    return a[Math.min(n - 1, Math.max(0, Math.ceil(p * n) - 1))];
  }
  const mean = (a) => { a = a.filter(isNum); return a.length ? a.reduce((s, x) => s + x, 0) / a.length : null; };
  const share = (a, b) => (b ? a / b : null);

  // Times. The Sheet sends UTC ISO text, or "06/12/2026 19:15:03" (already Indian time).
  function parseTime(t) {
    if (t == null || t === '') return null;
    const m = String(t).match(/^(\d{2})\/(\d{2})\/(\d{4})[ T](\d{2}):(\d{2})/);
    if (m) return new Date(Date.UTC(+m[3], +m[2] - 1, +m[1], +m[4] - 5, +m[5] - 30));
    const d = new Date(t); return isNaN(d) ? null : d;
  }
  const istDay = (t) => { const d = t instanceof Date ? t : parseTime(t); return d ? new Date(d.getTime() + 19800000).toISOString().slice(0, 10) : null; };

  // Rows made by the sheet self-check workflow or by an empty join are not real calls or bookings.
  const isTestCall = (c) => !c || !c.turns || !c.turns.length || /^(check-|warm-)/i.test(c.call || '');
  const isTestBooking = (b) => /^TEST-/i.test(b.id || '') || b.call === 'check' || /^'?2030-/.test(String(b.date || ''));

  // Reply time is measured per caller turn: from the end of the caller's speech to the first sound of
  // Riya's reply. Only the FIRST assistant message after a caller turn counts (a second message in the same
  // turn would be measured from the same stop and inflate it). Typed turns carry no timing and are skipped.
  function replyTurns(calls) {
    const rows = []; let skipped = 0, noTiming = 0;
    calls.forEach((c) => {
      let user = null;
      (c.turns || []).forEach((t) => {
        if (t.role === 'user') { user = t; return; }
        if (t.role !== 'assistant' || !user) return;
        const u = user.latency || {}, a = t.latency || {};
        user = null;
        const r = a.response_s;
        if (!isNum(r)) { noTiming++; return; }
        if (r <= 0 || r > 120) { skipped++; return; }
        rows.push({ call: c.call, response: r, stt: u.transcription_delay, eou: u.end_of_turn_delay, brain: a.llm_node_ttft, voice: a.tts_node_ttfb });
      });
    });
    return { rows, skipped, noTiming };
  }
  // Both the speech-to-text delay and the end-of-turn wait start when the caller stops, so the wait before
  // the brain starts is the longer of the two. Whatever is left of the reply time is tools and overhead.
  function stageBreakdown(rows) {
    const full = rows.filter((r) => isNum(r.stt) && isNum(r.eou) && isNum(r.brain) && isNum(r.voice));
    if (!full.length) return null;
    const parts = full.map((r) => { const wait = Math.max(r.stt, r.eou); return { wait, brain: r.brain, voice: r.voice, rest: r.response - wait - r.brain - r.voice, total: r.response }; });
    return { n: full.length, wait: mean(parts.map((p) => p.wait)), brain: mean(parts.map((p) => p.brain)), voice: mean(parts.map((p) => p.voice)),
             rest: mean(parts.map((p) => p.rest)), total: mean(parts.map((p) => p.total)),
             stt: mean(full.map((r) => r.stt)), eou: mean(full.map((r) => r.eou)) };
  }

  const STATUS_RE = /\(status: (\w+)\)/;
  const SYSTEM_FAIL = /(\(status: (service_unavailable|error)\))|Error parsing arguments|Traceback|timed out/i;
  function toolStats(calls) {
    const by = {}; let total = 0, system = 0; const sysRows = [];
    calls.forEach((c) => (c.turns || []).forEach((t) => {
      if (t.role !== 'tool') return;
      total++;
      const out = String(t.output || ''); const m = out.match(STATUS_RE); const k = m ? m[1] : 'other';
      by[k] = (by[k] || 0) + 1;
      if (SYSTEM_FAIL.test(out)) { system++; sysRows.push({ call: c.call, name: t.name, output: out.slice(0, 120) }); }
    }));
    return { total, by, system, sysRows };
  }

  const TOPIC = { prepare_test_drive: 'Test drive', check_test_drive_slots: 'Test drive', prepare_service_booking: 'Service', check_service_slots: 'Service',
    prepare_new_car_booking: 'New car visit', check_new_car_visit_slots: 'New car visit', confirm_booking: 'Booking confirmed', find_centres: 'Find a centre',
    get_troubleshooting_steps: 'Troubleshooting', search_faq: 'FAQ / knowledge', get_model_details: 'Car details', compare_models: 'Comparison',
    compare_variants: 'Variants', suggest_models: 'Which car to buy', transfer_to_human: 'Human handoff', find_my_bookings: 'Change / cancel booking',
    prepare_booking_change: 'Change / cancel booking', confirm_booking_change: 'Change / cancel booking', discard_pending_booking: 'Booking dropped', end_call: 'Wrap-up' };

  const MISS = /^(NO_RESULTS|VARIANT_DATA_MISSING|NO_MATCH|UNKNOWN_MODEL)|\(status: no_results\)/i;
  const UNVERIFIED = /(no verified|not stated|don't have (that|verified)|पक्की जानकारी नहीं|पुष्टि की गई जानकारी नहीं|सत्यापित जानकारी|माहिती नाही|पडताळलेली माहिती)/i;

  // Language of a line: Devanagari share plus Marathi and Hinglish marker words. A rough estimate only.
  const MR = /(आहे|आहेत|मला|तुम्ही|करायचं|करायची|पाहिजे|नाही का|माझं|माझी|आपण|धन्यवाद)/;
  const HING = /\b(hai|nahi|mujhe|kya|aap|karna|chahiye|gaadi|kitna|kab|mera|meri|haan|theek|batao|bata)\b/i;
  function lang(t) {
    const x = String(t || ''); const dev = (x.match(/[ऀ-ॿ]/g) || []).length; const lat = (x.match(/[A-Za-z]/g) || []).length;
    if (dev + lat < 3) return null;
    if (dev > lat) return MR.test(x) ? 'Marathi' : 'Hindi';
    return HING.test(x) ? 'Hinglish' : 'English';
  }
  const devShare = (x) => { const d = (String(x).match(/[ऀ-ॿ]/g) || []).length, l = (String(x).match(/[A-Za-z]/g) || []).length; return d + l < 6 ? null : d / (d + l); };

  // Estimated metered cost per call from list prices (docs/BUSINESS_CASE.md): speech-to-text Rs 0.49 per minute of
  // open mic, voice Rs 2 per 1,000 characters (Bulbul v4 Flash), brain about Rs 0.14 per minute (Rs 0.42 for a
  // 3 minute call). Hosting (LiveKit Cloud) and storage (Google Sheet) run on free plans here, so they are 0.
  const PRICE = { stt_per_min: 0.49, tts_per_1k_chars: 2, llm_per_min: 0.14, host_per_min: 0 };
  function callCost(c) {
    const min = (c.duration_s || 0) / 60;
    const chars = (c.turns || []).filter((t) => t.role === 'assistant').reduce((s, t) => s + String(t.text || '').length, 0);
    const parts = { stt: min * PRICE.stt_per_min, voice: chars / 1000 * PRICE.tts_per_1k_chars, brain: min * PRICE.llm_per_min, hosting: min * PRICE.host_per_min };
    return { ...parts, total: parts.stt + parts.voice + parts.brain + parts.hosting, minutes: min };
  }

  // days: 0 = all, 1 = today, 7 = last 7 days (counted in Indian-time days, today included).
  function analyse(d, opts) {
    opts = opts || {}; const days = opts.days == null ? 7 : opts.days; const now = opts.now ? new Date(opts.now) : new Date();
    const today = istDay(now);
    const startDay = days ? (() => { const s = new Date(today + 'T00:00:00Z'); s.setUTCDate(s.getUTCDate() - (days - 1)); return s.toISOString().slice(0, 10); })() : null;
    const inRange = (t) => { if (!startDay) return true; const k = istDay(t); return k == null ? true : k >= startDay; };

    const allCalls = d.calls || [];
    const realCalls = allCalls.filter((c) => !isTestCall(c));
    const calls = realCalls.filter((c) => inRange(c.ended_at));
    const testIds = new Set(allCalls.filter(isTestCall).map((c) => c.call));
    const bookingsAll = (d.bookings || []).filter((b) => !isTestBooking(b));
    const bookings = bookingsAll.filter((b) => inRange(b.booked_at));
    const handoffs = (d.handoffs || []).filter((h) => !testIds.has(h.call) && inRange(h.at));
    const T = calls.flatMap((c) => c.turns.map((t) => ({ ...t, call: c.call })));

    // calls per day (Indian time, by the time the call ended)
    const perDay = {}; calls.forEach((c) => { const k = istDay(c.ended_at) || 'unknown'; perDay[k] = (perDay[k] || 0) + 1; });

    // reply speed
    const rt = replyTurns(calls); const resp = rt.rows.map((r) => r.response);
    const startups = T.filter((t) => t.role === 'startup' && isNum(t.greeting_audio_s)).map((t) => t.greeting_audio_s);
    const reply = { n: resp.length, calls: new Set(rt.rows.map((r) => r.call)).size, median: median(resp), p90: pctile(resp, 0.9), skipped: rt.skipped, noTiming: rt.noTiming, stages: stageBreakdown(rt.rows) };
    const greeting = { n: startups.length, median: median(startups), p90: pctile(startups, 0.9) };
    const duration = { n: calls.length, median: median(calls.map((c) => c.duration_s)), mean: mean(calls.map((c) => c.duration_s)) };

    // resolved: the caller's answer to "was your query resolved today?"
    const rc = { yes: 0, partly: 0, no: 0, not_answered: 0, not_asked: 0 };
    calls.forEach((c) => { const r = String(c.resolved || 'not_asked').toLowerCase().replace(/ /g, '_'); rc[r in rc ? r : 'not_asked']++; });
    const answered = rc.yes + rc.partly + rc.no;
    const resolution = { ...rc, answered, calls: calls.length, rate: share(rc.yes, answered), answeredShare: share(answered, calls.length) };

    // bookings: a reschedule leaves the old row ("Rescheduled to ...") and adds a replacement row
    // ("Booked (rescheduled from ...)"), so rows are not requests. New requests = rows minus replacement rows.
    const st = (b) => String(b.status || 'Booked');
    const replacement = bookings.filter((b) => /rescheduled from/i.test(st(b))).length;
    const bk = { rows: bookings.length, requests: bookings.length - replacement, active: bookings.filter((b) => /^(Booked|Updated)/i.test(st(b))).length,
                 cancelled: bookings.filter((b) => /^Cancelled/i.test(st(b))).length, moved: bookings.filter((b) => /^Rescheduled to/i.test(st(b))).length, byType: {} };
    bookings.filter((b) => !/rescheduled from/i.test(st(b))).forEach((b) => { const k = b.type || 'other'; bk.byType[k] = (bk.byType[k] || 0) + 1; });

    // handoffs
    const hoCalls = new Set(handoffs.map((h) => h.call).filter(Boolean));
    const reasons = {}; handoffs.forEach((h) => { const k = String(h.reason || 'not given').slice(0, 40); reasons[k] = (reasons[k] || 0) + 1; });
    const handoff = { rows: handoffs.length, calls: hoCalls.size, rate: share(hoCalls.size, calls.length), reasons, byPriority: handoffs.reduce((o, h) => { const k = h.priority || 'unset'; o[k] = (o[k] || 0) + 1; return o; }, {}) };

    // topics: calls that used each skill at least once
    const topics = {}; calls.forEach((c) => { new Set(c.turns.filter((t) => t.role === 'tool').map((t) => TOPIC[t.name] || t.name)).forEach((k) => { topics[k] = (topics[k] || 0) + 1; }); });

    // tools, guardrails, honesty
    const tools = toolStats(calls);
    const guardsAll = T.filter((t) => t.role === 'guard');
    const blocked = guardsAll.filter((t) => String(t.note || '') !== 'spoke summary');
    const replies = T.filter((t) => t.role === 'assistant' && String(t.text || '').trim());
    const unverified = replies.filter((t) => UNVERIFIED.test(t.text || ''));
    const flags = T.filter((t) => t.role === 'flag');
    const unanswered = [];
    calls.forEach((c) => c.turns.forEach((t, i) => { if (t.role === 'tool' && MISS.test(String(t.output || ''))) {
      const u = [...c.turns.slice(0, i)].reverse().find((x) => x.role === 'user'); if (u) unanswered.push({ call: c.call, said: u.text, tool: t.name }); } }));
    const honesty = { blocked: blocked.length, blockedCalls: new Set(blocked.map((t) => t.call)).size, summaryFallbacks: guardsAll.length - blocked.length,
                      replies: replies.length, unverified: unverified.length, flags: flags.length, unanswered };

    // language (estimate)
    const langs = {}; let switches = 0, pairs = 0; const switchCalls = new Set();
    calls.forEach((c) => { let last = null, lastText = ''; c.turns.forEach((t) => {
      if (t.role === 'user') { last = lang(t.text); lastText = t.text || ''; if (last) langs[last] = (langs[last] || 0) + 1; }
      if (t.role === 'assistant' && last) { const a = lang(t.text); const su = devShare(lastText), sa = devShare(t.text);
        if (a && su != null && sa != null) { pairs++;
          const bad = (su > 0.6 && sa < 0.12) || (su < 0.12 && !HING.test(lastText) && sa > 0.88) || (last === 'Hindi' && a === 'Marathi');
          if (bad) { switches++; switchCalls.add(c.call); } } } }); });
    const language = { counts: langs, turns: Object.values(langs).reduce((s, x) => s + x, 0), switches, pairs, switchCalls: [...switchCalls] };

    // cost
    const costs = calls.map(callCost);
    const cost = { n: calls.length, perCall: mean(costs.map((c) => c.total)), perMinute: (() => { const m = costs.reduce((s, c) => s + c.minutes, 0); return m ? costs.reduce((s, c) => s + c.total, 0) / m : null; })(),
                   stt: mean(costs.map((c) => c.stt)), voice: mean(costs.map((c) => c.voice)), brain: mean(costs.map((c) => c.brain)), hosting: mean(costs.map((c) => c.hosting)) };

    // test runs: one line per suite, never mixed
    const runs = (d.runs || []).filter((r) => isNum(r.total) && r.total > 0);
    const suites = {}; runs.forEach((r) => { (suites[r.suite] = suites[r.suite] || []).push({ ...r, rate: r.passed / r.total }); });

    const CAP = 300;
    return { days, today, startDay, calls, nCalls: calls.length, nTestCallsExcluded: allCalls.length - realCalls.length, nCallsTotal: realCalls.length,
             capped: { calls: allCalls.length >= CAP, bookings: (d.bookings || []).length >= CAP, cap: CAP },
             perDay, reply, greeting, duration, resolution, bookings: bk, handoff, topics, tools, honesty, language, cost, suites,
             nTestBookingsExcluded: (d.bookings || []).length - bookingsAll.length };
  }

  const DEFS = [
    ['Calls', 'Number of calls that logged a transcript and ended in the chosen range, in Indian-time days.', 'Calls with no turns, sheet self-check calls (check-...) and warm-up rooms are not counted. Every call so far is a test call by the builder or testers, not a customer.', 'These are test calls from me and testers, counted once each, in Indian-time days. No live customers yet.'],
    ['Said resolved', 'Calls where the caller said yes, divided by calls where the caller answered the question "was your query resolved today?" (yes, partly or no).', 'Calls that ended before the question, or where the caller did not answer, are left out of the rate and shown separately. This is what the caller says, not a check that the task was done.', 'Of the callers who answered the closing question, this share said yes. It is self-reported, so I treat it as a satisfaction signal, not proof the task was done.'],
    ['Reply time, median', 'For each caller turn: seconds from the end of the caller\'s speech to the first sound of Riya\'s reply. The median is the middle value across all such turns.', 'Counted once per caller turn (first reply only). Typed messages have no timing and are skipped. The median is the usual speed, the p90 is the slow end: 9 turns in 10 were at least that fast.', 'Half of Riya\'s replies start sooner than this, measured from the caller finishing a sentence to the first sound back. I use the median so one slow turn does not skew it.'],
    ['Reply time, p90', 'The value that 90% of reply times are at or below (nearest-rank method).', 'With few turns the p90 is close to the slowest turn, so read it with the turn count.', 'Nine replies in ten are at least this fast, so this is the slow end a caller sometimes feels.'],
    ['Time to first word', 'Seconds from the agent joining the call room to the first sound of the greeting.', 'Does not include the 10 to 20 s the free hosting plan can take to wake the agent; the page sends a wake-up when it opens.', 'How long after Riya joins the room she starts the greeting. It leaves out the server wake-up, which I handle separately.'],
    ['Where the reply time goes', 'Average seconds per stage for turns that have every timing. The wait is the longer of speech-to-text delay and end-of-turn wait (they start together). Brain is the time to the first word of the answer and voice is the time to the first audio. The rest is tools and overhead and is what remains.', 'Averages are used here (not medians) because averages add up exactly: wait + brain + voice + rest = average reply time for those turns.', 'Wait for the caller to be finished, then the brain, then the voice, and the rest is tools. They add up to the average, so the biggest bar is where to optimise.'],
    ['New bookings', 'Booking rows in range, minus the replacement rows that a reschedule adds. Each caller request counts once.', 'Bookings are demonstration records in a Google Sheet, with TEST rows excluded.', 'Each caller request once; a reschedule adds a replacement row, which I do not count as a new booking. These are demonstration records.'],
    ['Active / cancelled / moved', 'Active = status Booked or Updated. Cancelled = status Cancelled. Moved = old rows marked "Rescheduled to ...".', 'Cancelled and moved rows are kept, never deleted.', 'Where those bookings stand now. Nothing is deleted, so the history stays auditable.'],
    ['Handoff rate', 'Calls with at least one human-callback request, divided by calls.', 'One call can log more than one request, so request rows can exceed calls.', 'The share of calls where a person was asked for or needed. Safety and explicit requests always hand off, so a non-zero rate is expected.'],
    ['Tool calls and failures', 'Every tool call is counted by the status it returned. System failures are service_unavailable, error, argument-parsing errors, tracebacks and time-outs.', 'validation_failure and slot_unavailable are the rules working (a bad number or a taken slot refused), so they are not failures.', 'A failure means the booking system broke or timed out. A refusal for a bad number or a taken slot is the rules working, so I count them separately.'],
    ['Blocked sentences', 'Sentences the fact check stopped before they were spoken because no tool result in that call supported them.', 'A separate count shows how often Riya spoke a short summary because her answer was empty after a retrieval.', 'The fact check stopped these sentences because no tool result supported them. A high number means the model is guessing and the guard is catching it.'],
    ['Replies saying not verified', 'Share of Riya\'s replies that say the information is not verified or not stated.', 'Found by wording (English, Hindi, Marathi), so it is an estimate. Mentioning the dealer for prices is not counted.', 'How often Riya said she does not have verified information. It is found by wording, so it is an estimate.'],
    ['Questions with no data', 'Caller turns that were followed by a tool result of "no results" or an unknown model.', 'This is the list of facts to add next.', 'What callers asked that the knowledge base could not answer. It is my to-do list for the next data update.'],
    ['Caller languages', 'Estimated for each caller turn from the script (Devanagari or Latin) and common marker words.', 'A rough estimate: very short turns are skipped, and Hinglish versus English is guessed from marker words.', 'A rough estimate from script and marker words, to show the mix of Hindi, English, Hinglish and Marathi.'],
    ['Language switch errors', 'Riya\'s reply is in a clearly different script from the caller\'s turn (Devanagari caller, English reply, or the reverse), or Hindi caller answered in Marathi.', 'Mixed-script lines never count. An estimate, not a transcript review.', 'Riya answering in a different script than the caller. Rare and estimated, so I back it with the language test cases.'],
    ['Estimated cost per call', 'List-price estimate: speech-to-text Rs 0.49 per minute, voice Rs 2 per 1,000 characters Riya spoke, brain about Rs 0.14 per minute. Hosting and storage are on free plans and are not counted.', 'Uses each call\'s length (speech-to-text is billed for the open microphone). The brain cost is a per-minute average from a measured 3-minute call, not each call\'s token count. Hosting and the Google Sheet are on free plans, so they add nothing here; at real volume hosting becomes a cost.', 'List prices times each call\'s length and spoken characters. It is an estimate of the metered API cost only.'],
    ['Test pass rate', 'Passed cases divided by total cases in one logged run, one line per suite (main set and catalogue are never mixed).', 'Single runs on a free judge move by a few points. Hard checks (right tool, nothing invented) decide the deploy gate.', 'Passed over total for each logged run, one line per test set. Hard checks decide the deploy gate; judge-scored cases are noisy.'],
  ];

  const api = { median, pctile, mean, share, parseTime, istDay, isTestCall, isTestBooking, replyTurns, stageBreakdown, toolStats, lang, callCost, analyse, DEFS, TOPIC, PRICE };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.Metrics = api;
})(typeof window !== 'undefined' ? window : globalThis);
