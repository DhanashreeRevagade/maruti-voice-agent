# How every dashboard number is calculated

Generated from `web/metrics.js` (run `node scripts/export_metrics_doc.mjs`). The /admin page shows the same table
under "Numbers explained", with the current values next to each definition.

All figures come from the rows Riya logs to the Google Sheet (Call transcripts, Bookings, Human handoffs, Test runs).
Medians and percentiles are taken over individual caller turns across all calls in the range, not over calls.
Times are in Indian time. The page loads the latest 300 rows of each tab.

| Metric | How it is calculated | Read it with this in mind | Say it like this |
|---|---|---|---|
| **Calls** | Number of calls that logged a transcript and ended in the chosen range, in Indian-time days. | Calls with no turns, sheet self-check calls (check-...) and warm-up rooms are not counted. Every call so far is a test call by the builder or testers, not a customer. | These are test calls from me and testers, counted once each, in Indian-time days. No live customers yet. |
| **Said resolved** | Calls where the caller said yes, divided by calls where the caller answered the question "was your query resolved today?" (yes, partly or no). | Calls that ended before the question, or where the caller did not answer, are left out of the rate and shown separately. This is what the caller says, not a check that the task was done. | Of the callers who answered the closing question, this share said yes. It is self-reported, so I treat it as a satisfaction signal, not proof the task was done. |
| **Reply time, median** | For each caller turn: seconds from the end of the caller's speech to the first sound of Riya's reply. The median is the middle value across all such turns. | Counted once per caller turn (first reply only). Typed messages have no timing and are skipped. The median is the usual speed, the p90 is the slow end: 9 turns in 10 were at least that fast. | Half of Riya's replies start sooner than this, measured from the caller finishing a sentence to the first sound back. I use the median so one slow turn does not skew it. |
| **Reply time, p90** | The value that 90% of reply times are at or below (nearest-rank method). | With few turns the p90 is close to the slowest turn, so read it with the turn count. | Nine replies in ten are at least this fast, so this is the slow end a caller sometimes feels. |
| **Time to first word** | Seconds from the agent joining the call room to the first sound of the greeting. | Does not include the 10 to 20 s the free hosting plan can take to wake the agent; the page sends a wake-up when it opens. | How long after Riya joins the room she starts the greeting. It leaves out the server wake-up, which I handle separately. |
| **Where the reply time goes** | Average seconds per stage for turns that have every timing. The wait is the longer of speech-to-text delay and end-of-turn wait (they start together). Brain is the time to the first word of the answer and voice is the time to the first audio. The rest is tools and overhead and is what remains. | Averages are used here (not medians) because averages add up exactly: wait + brain + voice + rest = average reply time for those turns. | Wait for the caller to be finished, then the brain, then the voice, and the rest is tools. They add up to the average, so the biggest bar is where to optimise. |
| **New bookings** | Booking rows in range, minus the replacement rows that a reschedule adds. Each caller request counts once. | Bookings are demonstration records in a Google Sheet, with TEST rows excluded. | Each caller request once; a reschedule adds a replacement row, which I do not count as a new booking. These are demonstration records. |
| **Active / cancelled / moved** | Active = status Booked or Updated. Cancelled = status Cancelled. Moved = old rows marked "Rescheduled to ...". | Cancelled and moved rows are kept, never deleted. | Where those bookings stand now. Nothing is deleted, so the history stays auditable. |
| **Handoff rate** | Calls with at least one human-callback request, divided by calls. | One call can log more than one request, so request rows can exceed calls. | The share of calls where a person was asked for or needed. Safety and explicit requests always hand off, so a non-zero rate is expected. |
| **Tool calls and failures** | Every tool call is counted by the status it returned. System failures are service_unavailable, error, argument-parsing errors, tracebacks and time-outs. | validation_failure and slot_unavailable are the rules working (a bad number or a taken slot refused), so they are not failures. | A failure means the booking system broke or timed out. A refusal for a bad number or a taken slot is the rules working, so I count them separately. |
| **Blocked sentences** | Sentences the fact check stopped before they were spoken because no tool result in that call supported them. | A separate count shows how often Riya spoke a short summary because her answer was empty after a retrieval. | The fact check stopped these sentences because no tool result supported them. A high number means the model is guessing and the guard is catching it. |
| **Replies saying not verified** | Share of Riya's replies that say the information is not verified or not stated. | Found by wording (English, Hindi, Marathi), so it is an estimate. Mentioning the dealer for prices is not counted. | How often Riya said she does not have verified information. It is found by wording, so it is an estimate. |
| **Questions with no data** | Caller turns that were followed by a tool result of "no results" or an unknown model. | This is the list of facts to add next. | What callers asked that the knowledge base could not answer. It is my to-do list for the next data update. |
| **Caller languages** | Estimated for each caller turn from the script (Devanagari or Latin) and common marker words. | A rough estimate: very short turns are skipped, and Hinglish versus English is guessed from marker words. | A rough estimate from script and marker words, to show the mix of Hindi, English, Hinglish and Marathi. |
| **Language switch errors** | Riya's reply is in a clearly different script from the caller's turn (Devanagari caller, English reply, or the reverse), or Hindi caller answered in Marathi. | Mixed-script lines never count. An estimate, not a transcript review. | Riya answering in a different script than the caller. Rare and estimated, so I back it with the language test cases. |
| **Estimated cost per call** | List-price estimate: speech-to-text Rs 0.49 per minute, voice Rs 2 per 1,000 characters Riya spoke, brain about Rs 0.14 per minute. Hosting and storage are on free plans and are not counted. | Uses each call's length (speech-to-text is billed for the open microphone). The brain cost is a per-minute average from a measured 3-minute call, not each call's token count. Hosting and the Google Sheet are on free plans, so they add nothing here; at real volume hosting becomes a cost. | List prices times each call's length and spoken characters. It is an estimate of the metered API cost only. |
| **Test pass rate** | Passed cases divided by total cases in one logged run, one line per suite (main set and catalogue are never mixed). | Single runs on a free judge move by a few points. Hard checks (right tool, nothing invented) decide the deploy gate. | Passed over total for each logged run, one line per test set. Hard checks decide the deploy gate; judge-scored cases are noisy. |

## How the numbers are checked

- `node web/metrics.test.mjs` runs known-answer tests: median of an even count, nearest-rank p90, Indian-time day edges,
  one reply counted per caller turn, the stage bar adding up exactly, which tool statuses count as failures, test rows left
  out, reschedules not counted twice, the cost formula.
- The same calculations were also recomputed independently in Python on a 160-call synthetic data set (calls in range,
  reply count, median, p90, resolved rate, tool counts, greeting median, calls per day); every value matched.

## Known limits

- Every call so far is a test call by the builder or testers.
- Timings come from the agent's own metrics. Reply time starts when the caller's speech ends as detected by the agent.
- The language, "not verified" and caller-language figures are estimates from wording and script.
- Cost is a list-price estimate, not an invoice.
