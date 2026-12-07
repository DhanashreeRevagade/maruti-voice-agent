// Writes docs/METRICS.md from the definitions in web/metrics.js, so the page and the doc never disagree.
// Run: node scripts/export_metrics_doc.mjs
import fs from 'fs';
await import('../web/metrics.js');
const D = globalThis.Metrics.DEFS;
const cell = (t) => String(t).replace(/\|/g, '/');
const rows = D.map((x) => `| **${cell(x[0])}** | ${cell(x[1])} | ${cell(x[2])} | ${cell(x[3])} |`).join('\n');
const md = `# How every dashboard number is calculated

Generated from \`web/metrics.js\` (run \`node scripts/export_metrics_doc.mjs\`). The /admin page shows the same table
under "Numbers explained", with the current values next to each definition.

All figures come from the rows Riya logs to the Google Sheet (Call transcripts, Bookings, Human handoffs, Test runs).
Medians and percentiles are taken over individual caller turns across all calls in the range, not over calls.
Times are in Indian time. The page loads the latest 300 rows of each tab.

| Metric | How it is calculated | Read it with this in mind | Say it like this |
|---|---|---|---|
${rows}

## How the numbers are checked

- \`node web/metrics.test.mjs\` runs known-answer tests: median of an even count, nearest-rank p90, Indian-time day edges,
  one reply counted per caller turn, the stage bar adding up exactly, which tool statuses count as failures, test rows left
  out, reschedules not counted twice, the cost formula.
- The same calculations were also recomputed independently in Python on a 160-call synthetic data set (calls in range,
  reply count, median, p90, resolved rate, tool counts, greeting median, calls per day); every value matched.

## Known limits

- Every call so far is a test call by the builder or testers.
- Timings come from the agent's own metrics. Reply time starts when the caller's speech ends as detected by the agent.
- The language, "not verified" and caller-language figures are estimates from wording and script.
- Cost is a list-price estimate, not an invoice.
`;
fs.writeFileSync(new URL('../docs/METRICS.md', import.meta.url), md);
console.log('wrote docs/METRICS.md');
