#!/usr/bin/env node
// preview-sweep.mjs — run the triage over every preview slot and rank them. ON DEMAND ONLY:
// the filter sweep alone can exceed ten minutes on cells whose play cell never gets accepted, so
// this must never join the test suite. Run it in the background and read the log.
//
//   node tools/preview-sweep.mjs [seeds]        # default 24
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const CAMP = require('../campaign.js');

const SEEDS = Number(process.argv[2] || 24);
const previews = CAMP.PARK_CROSSINGS.filter(c => !c.ship);

// Axis 1 — the grade, evaluated in priority order, first match wins. A cell that MISREADS is
// categorically worse than one that merely goes quiet, so it outranks even a broken board.
function grade(r) {
  if (r.runs === 0)      return 'UNMEASURABLE';   // the play cell was never accepted
  if (r.misread > 0)     return 'DISQUALIFIED';   // the readout produced a WRONG order
  if (r.incomplete.total > 0) return 'BROKEN';    // faithful play cannot finish the board
  if (r.complete === r.runs)  return 'SHIPPABLE';
  if (r.cyclic > r.undecided.total) return 'STRUCTURAL';
  return 'UNDERDETERMINED';
}
const RANK = { SHIPPABLE: 0, UNDERDETERMINED: 1, STRUCTURAL: 2, BROKEN: 3, DISQUALIFIED: 4, UNMEASURABLE: 5 };

const rows = [];
for (const cx of previews) {
  const t0 = process.hrtime.bigint();
  const r = CAMP._parkPreviewTriage(cx.id, SEEDS);
  const secs = Number(process.hrtime.bigint() - t0) / 1e9;
  rows.push({ ...r, grade: grade(r), secs });
  console.error(`  ...${cx.id} done in ${secs.toFixed(1)}s`);     // progress on stderr
}
// Axis 2 — distance, within a grade: completion rate first, then the mean undecided-pair gap,
// which separates cells that BOTH read 0/N but sit at very different distances from the bar.
rows.sort((a, b) => RANK[a.grade] - RANK[b.grade]
  || (b.complete / (b.runs || 1)) - (a.complete / (a.runs || 1))
  || a.undecidedPairsPerRun - b.undecidedPairsPerRun);

console.log(`\nPREVIEW TRIAGE — seeds 1..${SEEDS}, ${CAMP.PARK_CAL_TURNS}-turn calibration skip, 6 personas/seed\n`);
console.log('cell  mech      grade            complete   undecPairs/run  awards/run  undecided byPair        incomplete            unfiltered');
for (const r of rows) {
  console.log(
    `${r.id.padEnd(5)} ${String(r.mechanic).padEnd(9)} ${r.grade.padEnd(16)} ` +
    `${String(r.complete).padStart(3)}/${String(r.runs).padEnd(4)} ` +
    `${String(r.undecidedPairsPerRun).padStart(12)}  ${String(r.awards.perRun).padStart(10)}  ` +
    `${JSON.stringify(r.undecided.byPair).padEnd(28)} ${JSON.stringify(r.incomplete.byReason).padEnd(20)} ${r.unfiltered}`
  );
}
console.log('\ngrade order: SHIPPABLE < UNDERDETERMINED < STRUCTURAL < BROKEN < DISQUALIFIED < UNMEASURABLE');
console.log('undecPairs/run = mean of (3 - decided pairs); 0 means every pair got settled.');
console.log('NOTE: anti-mimic leakage is a SEPARATE measurement (_parkY*MimicLeaks) and is deliberately');
console.log('      not folded into this rank — a cell can sit close on pairing and still leak 50%.');
