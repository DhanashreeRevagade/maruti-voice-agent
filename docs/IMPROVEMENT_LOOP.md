# How Riya gets better over time

Riya does **not** learn or rewrite herself during calls. That is deliberate: an agent that changes
its own rules from live conversations can be talked into bad behaviour by one caller, and nobody
could say which version gave which answer. Improvement is a loop run by people, protected by tests.

## The loop

1. **Every call is recorded.** At the end of each call the transcript, every tool call and result,
   per-turn latency and the models used are saved to the "Call transcripts" tab of the sheet.
   Phone numbers are masked to the last 2 digits.
2. **Bad replies are flagged.** On the page, each of Riya's lines has a small Flag button. A flag is
   stored in the transcript next to that reply. The team can also pick any call from the sheet.
3. **Flags become test cases.** `python -m evals.calls_to_cases transcript.json` turns each flag
   into a draft eval case (the customer's words up to that point, plus the bad reply). A person
   writes what Riya should have done and adds hard checks, then moves it into `evals/cases.json`
   with `"regression": true`.
4. **The fix is made where the rule lives**, smallest change first: a code rule (guards, tools,
   validation) for anything that must never happen; the knowledge base for a missing or wrong fact;
   the prompt for tone and wording; model settings last.
5. **Nothing deploys without passing the regression set.** Every push to the agent first runs the
   unit tests and every `regression` eval case. A hard-check failure (wrong tool, booking state,
   forbidden action) stops the deploy.
6. **The full eval set runs after each meaningful change**, and the scorecard goes into the
   decision log, so improvement is measured, not claimed.

## Weekly review (30 minutes)

- [ ] Open the "Call transcripts" tab; filter calls with flags > 0, then read 5 random unflagged calls.
- [ ] Check the "Human handoffs" tab: was each hand-off necessary? Any safety case missed?
- [ ] Check the "Bookings" tab against the transcripts: any booking the caller did not confirm?
- [ ] Note the median reply latency and any call that switched to a backup model.
- [ ] Turn every real mistake into a regression case (step 3) before fixing it.
- [ ] Fix, run the full eval, record the new numbers in `docs/RESULTS.md`.
- [ ] Re-verify knowledge entries older than 6 months; expired ones (over 1 year) are already ignored.

## What is measured today vs later

Today: transcripts, tool results, latency per turn, flags, 200 main eval cases (102 gate every deploy), a 65-case use-case catalogue, 198 unit tests, sentences blocked by the fact check (role `guard` in transcripts), and the caller's own "was it resolved?" answer per call.
Later, with real traffic: task completion rate per use case (the North Star), hand-off rate,
repeat-question rate, word error rate on recorded audio, and cost per completed task.
