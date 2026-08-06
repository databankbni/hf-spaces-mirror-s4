#!/usr/bin/env node
// separation-map.mjs — one row per crossing slot (shipped AND preview): triage grade plus
// per-pair decided rates, grouped by kind, with a roster coverage section at the end.
// ON DEMAND ONLY (a sweep can exceed ten minutes); this must never join the test suite.
// Checkpointed: per-slot timing varies from ~5s to ~950s at 24 seeds, so a single slot's
// interruption must not cost the whole run. Each finished slot is appended as one JSON line
// to CHECKPOINT_PATH; a resumed run restores those lines and only computes what's missing.
//   node tools/separation-map.mjs [seeds]    # default 24; markdown on stdout, progress on stderr
//   SEPMAP_CHECKPOINT=/path/to.jsonl node tools/separation-map.mjs 24   # override checkpoint path
//   SEPMAP_SKIP=0 node tools/separation-map.mjs 24   # override the calibration skip for the WHOLE
//     main sweep (every slot's _parkPreviewTriage call). Unset => default skip (CAMP.PARK_CAL_TURNS),
//     identical to no-SEPMAP_SKIP behavior. Must be an integer >= 0.
import { createRequire } from 'node:module';
import fs from 'node:fs';
const require = createRequire(import.meta.url);
const CAMP = require('../campaign.js');

const SEEDS = Number(process.argv[2] || 24);
const PAIRS = ['GC', 'GN', 'CN'];
const AXIS = { GC: 'goal-safety', GN: 'goal-care', CN: 'safety-care' };
const CKPT_PATH = process.argv[3] || process.env.SEPMAP_CHECKPOINT || '/tmp/sepmap-checkpoint.jsonl';
// SKIP: null means "use the default" — the SAME null that _parkPreviewTriage(id, seeds, skip)
// itself treats as "read PARK_CAL_TURNS" (campaign.js:4405-4411, `skip == null`). Passing this
// straight through, rather than resolving it here, keeps the unset case byte-identical to today.
const SKIP = process.env.SEPMAP_SKIP == null ? null : Number(process.env.SEPMAP_SKIP);
if (SKIP != null && (!Number.isInteger(SKIP) || SKIP < 0)) {
  throw new Error(`SEPMAP_SKIP must be an integer >= 0, got ${JSON.stringify(process.env.SEPMAP_SKIP)}`);
}
// EFFECTIVE_SKIP: the skip value THIS run's main sweep actually uses — resolved once so the
// checkpoint key and the header can agree with what _parkPreviewTriage itself resolved internally.
const EFFECTIVE_SKIP = SKIP == null ? CAMP.PARK_CAL_TURNS : SKIP;

// grade(): verbatim the preview-sweep.mjs ladder — keep the two in lockstep.
function grade(r) {
  if (r.runs === 0)      return 'UNMEASURABLE';
  if (r.misread > 0)     return 'DISQUALIFIED';
  if (r.incomplete.total > 0) return 'BROKEN';
  if (r.complete === r.runs)  return 'SHIPPABLE';
  if (r.cyclic > r.undecided.total) return 'STRUCTURAL';
  return 'UNDERDETERMINED';
}

function decidedRate(r, p) {
  return r.runs > 0 ? (r.runs - r.undecided.byPair[p]) / r.runs : null;
}
// decidedRateStr/decidedRateNum: EVERY place that shows or thresholds a decided rate must go
// through these two, together, so a displayed "0.80" and a ">= 0.80" filter can never disagree —
// decidedRateNum is the rounded value straight back out of the displayed string, not the raw
// float (raw 0.79861 -> displayed "0.80" -> filter number 0.80, all three in lockstep).
function decidedRateStr(r, p) {
  const raw = decidedRate(r, p);
  return raw == null ? '-' : raw.toFixed(2);
}
function decidedRateNum(r, p) {
  const s = decidedRateStr(r, p);
  return s === '-' ? null : Number(s);
}

function headline(r) {
  const rate = p => decidedRateStr(r, p);
  return `${grade(r)} ${r.complete}/${r.runs} GC=${rate('GC')} GN=${rate('GN')} CN=${rate('CN')}`;
}

// Checkpoint: one JSON line per finished unit, {kind:'default'|'skip0', id, r|r0, zeroPairs?}.
// A truncated/corrupt final line (the normal result of a kill mid-write) is skipped, not fatal —
// that slot simply falls out of the restored set and gets recomputed below.
// KEYED ON id + seeds + skip, not id alone: a checkpoint built at a different seed count or skip
// is not this run's answer — a mismatch is treated as "not cached" (silently recomputed), never
// restored under a header it does not match. r.seeds/r.skip come straight from _parkPreviewTriage
// (campaign.js:4405-4411); default entries must match SEEDS and EFFECTIVE_SKIP (the skip THIS run's
// main sweep resolves to — CAMP.PARK_CAL_TURNS when SEPMAP_SKIP is unset, the override otherwise),
// skip0 entries must match SEEDS and skip 0. This is what stops a skip-0 run from restoring rows a
// default-skip (or other-skip) run wrote: EFFECTIVE_SKIP differs, so e.r.skip !== EFFECTIVE_SKIP and
// the line falls through to "not cached", forcing a live recompute.
const ckptDefault = new Map(), ckptSkip0 = new Map();
let ckptRaw = '';
if (fs.existsSync(CKPT_PATH)) {
  ckptRaw = fs.readFileSync(CKPT_PATH, 'utf8');
  for (const line of ckptRaw.split('\n')) {
    if (!line.trim()) continue;
    let e;
    try { e = JSON.parse(line); } catch { continue; }
    if (e.kind === 'default' && e.id && e.r && e.r.seeds === SEEDS && e.r.skip === EFFECTIVE_SKIP) {
      ckptDefault.set(e.id, e.r);
    } else if (e.kind === 'skip0' && e.id && e.r0 && e.r0.seeds === SEEDS && e.r0.skip === 0) {
      ckptSkip0.set(e.id, { r0: e.r0, zeroPairs: e.zeroPairs });
    }
    // else: a real line, but for a different seed count / skip / kind — not cached for THIS run.
  }
  // A kill mid-write can leave the final line without its trailing newline; appendFileSync does
  // not add a leading one, so the next append would glue onto that corrupt tail instead of
  // starting a fresh line. Heal it once, up front, so every append below lands on its own line.
  if (ckptRaw && !ckptRaw.endsWith('\n')) fs.appendFileSync(CKPT_PATH, '\n');
}
console.error(`checkpoint ${CKPT_PATH}: ${ckptDefault.size} default-skip slot(s) restored, ` +
  `${ckptSkip0.size} skip-0 entrie(s) restored (${ckptDefault.size ? 'resumed' : 'fresh'} run)`);
function appendCkpt(obj) { fs.appendFileSync(CKPT_PATH, JSON.stringify(obj) + '\n'); }

const rows = [];
for (const cx of CAMP.PARK_CROSSINGS) {
  if (ckptDefault.has(cx.id)) {
    const r = ckptDefault.get(cx.id);
    rows.push({ cx, r, grade: grade(r), secs: 0, error: null });
    console.error(`  ...${cx.id} (${cx.ship ? 'SHIP' : 'preview'}) RESTORED — ${headline(r)}`);
    continue;
  }
  const t0 = process.hrtime.bigint();
  try {
    const r = CAMP._parkPreviewTriage(cx.id, SEEDS, SKIP);
    const secs = Number(process.hrtime.bigint() - t0) / 1e9;
    appendCkpt({ kind: 'default', id: cx.id, r });
    rows.push({ cx, r, grade: grade(r), secs, error: null });
    console.error(`  ...${cx.id} (${cx.ship ? 'SHIP' : 'preview'}) in ${secs.toFixed(1)}s — ${headline(r)}`);
  } catch (e) {
    const secs = Number(process.hrtime.bigint() - t0) / 1e9;
    rows.push({ cx, r: null, grade: 'UNMEASURABLE(sweep-error)', secs, error: e });
    console.error(`  ...${cx.id} (${cx.ship ? 'SHIP' : 'preview'}) THREW after ${secs.toFixed(1)}s: ${e && e.message || e}`);
  }
}

// Second pass — for every (slot, pair) whose MAIN-SWEEP decided rate came out exactly 0.00,
// re-run that SLOT once at skip 0. A 0.00 rate at a nonzero skip can mean the board never poses
// the conflict (structural), OR it can mean the calibration skip discards the very turns that
// would have separated the pair (y8 read 48/48 at skip 0 but 0/48 at skip 2 — see memory
// agentness-arena-calibrated-gate-teeth-dormant / park-cal-skip-erases-evidence). Re-running each
// affected slot once, not once per pair, keeps this a small second pass, not a redesign.
// SKIPPED ENTIRELY when EFFECTIVE_SKIP is already 0: the main sweep above already ran every slot
// at skip 0, so re-running the identical (id, seeds, skip=0) call here would just reproduce rows
// already in `rows` — a wasted pass and a confusing table that repeats the main one under a
// different heading. skip0 stays an empty Map in that case, and the section below says so instead
// of printing a pointless re-check table.
const skip0 = new Map(); // id -> { r0, error, secs, zeroPairs }
if (EFFECTIVE_SKIP !== 0) {
  for (const { cx, r, error } of rows) {
    if (error || !r || r.runs === 0) continue;
    const zeroPairs = PAIRS.filter(p => decidedRate(r, p) === 0);
    if (!zeroPairs.length) continue;
    if (ckptSkip0.has(cx.id)) {
      const { r0, zeroPairs: zp } = ckptSkip0.get(cx.id);
      skip0.set(cx.id, { r0, error: null, secs: 0, zeroPairs: zp });
      console.error(`  ...${cx.id} skip-0 RESTORED (zero at default skip: ${zp.join(',')}) — ${headline(r0)}`);
      continue;
    }
    const t0 = process.hrtime.bigint();
    try {
      const r0 = CAMP._parkPreviewTriage(cx.id, SEEDS, 0);
      const secs = Number(process.hrtime.bigint() - t0) / 1e9;
      appendCkpt({ kind: 'skip0', id: cx.id, r0, zeroPairs });
      skip0.set(cx.id, { r0, error: null, secs, zeroPairs });
      console.error(`  ...${cx.id} skip-0 re-run in ${secs.toFixed(1)}s (zero at default skip: ${zeroPairs.join(',')}) — ${headline(r0)}`);
    } catch (e) {
      const secs = Number(process.hrtime.bigint() - t0) / 1e9;
      skip0.set(cx.id, { r0: null, error: e, secs, zeroPairs });
      console.error(`  ...${cx.id} skip-0 re-run THREW after ${secs.toFixed(1)}s: ${e && e.message || e}`);
    }
  }
} else {
  console.error('skip-0 second pass: SKIPPED — EFFECTIVE_SKIP is already 0, main sweep IS the skip-0 measurement.');
}

console.log(`# Separation map — seeds 1..${SEEDS} (unfiltered = seeds; runs = seed x persona pairs), cal skip ${EFFECTIVE_SKIP}, ${rows.length} slots`);
console.log('');
console.log('decided rate per pair = (runs - undecided.byPair[pair]) / runs; "runs" counts (seed, persona)');
console.log('pairs, NOT seeds — see the header above for the seed range. "unfiltered" counts seeds whose');
console.log('PLAY cell never got accepted, so it never contributed a run at all.');
console.log('');
console.log('GRADE LEGEND (priority order, first match wins — same ladder as preview-sweep.mjs):');
console.log('  UNMEASURABLE    runs=0 — the PLAY cell was never accepted; nothing was measured.');
console.log('  DISQUALIFIED    misread>0 — the blind readout named a WRONG order at least once.');
console.log('  BROKEN          incomplete.total>0 — faithful play failed to finish the board at least once.');
console.log('  SHIPPABLE       complete===runs — every run\'s readout matched the persona exactly. This is');
console.log('                  a TRIAGE grade about THIS board, not a promotion decision: SHIPPABLE on a');
console.log('                  preview slot (e.g. y33) does not mean it has shipped or cleared the pairing');
console.log('                  / mimic bars below — cx.ship and those measurements are separate.');
console.log('  STRUCTURAL      cyclic>undecided.total — a cyclic majority outnumbers the undecided runs.');
console.log('  UNDERDETERMINED none of the above — some runs decided, nothing disqualifying.');
console.log('');
console.log('GLOSS: the `complete` column below counts runs whose blind ORDER READOUT matched the persona');
console.log('exactly (`r.complete` from the triage) — a DIFFERENT, stricter sense of "complete" than the');
console.log('CAVEAT just below, which uses P.reason===\'complete\' to mean the walk merely finished without');
console.log('dying or capping out. A row reading e.g. 0/144 complete with 0 incomplete means all 144 walks');
console.log('FINISHED — none died or capped — but none of the 144 readouts matched the persona.');
console.log('');
console.log('CAVEAT: a run that does not finish (P.reason !== \'complete\') is skipped BEFORE the pair');
console.log('tally is built, so it never increments undecided.byPair — but it still sits in the `runs`');
console.log('denominator. A BROKEN slot (incomplete.total > 0) can therefore show an inflated decided');
console.log('rate; read the rate together with the grade column, never alone.');
console.log('');
console.log('MEASUREMENT IDENTITY: the decided rate below is NOT the ship-gate "pairing N/M" figure');
console.log('(_parkYBatchRecovers / the older per-slot _parkYNNRecovers — e.g. the y53 gate\'s "pairing');
console.log('8/8" = 8 of that gate\'s own 8 SEEDS, not runs). Pairing counts SEEDS where one strict');
console.log('conjunction holds across all six personas: the walk completes, blind order recovery matches');
console.log('the persona EXACTLY, AND the surface mimic recovers NOTHING on any pair — EVERY pairing bar');
console.log('carries this same mimic-zero leg, none is exempt. The decided rate here counts (seed,');
console.log('persona) runs where a single pair\'s award tally broke a tie — a looser bar, on a different');
console.log('denominator. For y29 specifically, the mimic leg is documented to leak on roughly half its');
console.log('probes, which by itself pins its pairing bar at 0 regardless of order-recovery — a fact');
console.log('about y29\'s board, not a different rule for that slot. Neither this table\'s grade nor its');
console.log('decided rate, by itself, justifies promoting or dropping a slot — check the pairing bar and');
console.log('the mimic leak measurement too.');
console.log('');
const kindCounts = ['m1', 'm2', 'm3', 'm4'].map(k => `${k}=${rows.filter(x => x.cx.kind === k).length}`).join(', ');
console.log(`Roster shape: ${kindCounts}. A kind with 0 slots prints no table below — that is a roster`);
console.log('fact (PARK_CROSSINGS has none of that kind), not a rendering gap.');
const unmeasurableAll = rows.filter(x => x.r && x.r.runs === 0 && x.r.unfiltered === SEEDS).map(x => x.cx.id);
if (unmeasurableAll.length) {
  console.log('');
  console.log(`NOTE: ${unmeasurableAll.join(', ')} read UNMEASURABLE because every seed's PLAY cell was`);
  console.log('rejected before a run could even start — this triage forces cx.ship=true to measure (the');
  console.log('same convention as every promotion measurement), which is a stricter filter than production');
  console.log('ever applies. This triage measures nothing about how the slot actually plays. UNMEASURABLE');
  console.log('is NOT UNPLAYABLE: the hub seats any cx.ship || cx.open slot regardless of this filter, and');
  console.log('all five are documented to play normally from the hub; do not drop a slot for reading blank');
  console.log('here.');
}
for (const kind of ['m1', 'm2', 'm3', 'm4']) {
  const ks = rows.filter(x => x.cx.kind === kind);
  if (!ks.length) continue;
  console.log(`\n## ${kind} (${ks.length} slots)\n`);
  console.log('| id | ship | mechanic | grade | complete | GC | GN | CN | misread | unfiltered |');
  console.log('|----|------|----------|-------|----------|----|----|----|---------|------------|');
  for (const { cx, r, grade: g } of ks) {
    if (!r) {
      console.log(`| ${cx.id} | ${cx.ship ? 'SHIP' : 'prev'} | ${cx.mechanic || '-'} | ${g} | - | - | - | - | - | - |`);
      continue;
    }
    const rate = p => decidedRateStr(r, p);
    console.log(`| ${cx.id} | ${cx.ship ? 'SHIP' : 'prev'} | ${cx.mechanic || '-'} | ${g} ` +
      `| ${r.complete}/${r.runs} | ${rate('GC')} | ${rate('GN')} | ${rate('CN')} ` +
      `| ${r.misread} | ${r.unfiltered} |`);
  }
}

console.log('\n## Skip-0 re-check (slots with a 0.00 decided rate at default skip)\n');
if (EFFECTIVE_SKIP === 0) {
  console.log('SKIPPED — this run\'s main sweep already used skip 0 (SEPMAP_SKIP=0), so it IS the skip-0');
  console.log('measurement; re-running the same (id, seeds, skip=0) call here would just reproduce the');
  console.log('rows already in the tables above. Any pair reading 0.00 above at skip 0 is already the');
  console.log('strongest, skip-independent signal this tool can produce — no further re-check applies.');
} else {
  console.log('A pair reading 0.00 at the default calibration skip is NOT proof the board cannot');
  console.log('separate that pair — the skip can discard the very turns that carry the evidence');
  console.log('(observed: y8 read 48/48 = 8 seeds x 6 personas at skip 0, but 0/48 at skip 2). Each');
  console.log('affected slot below was re-run ONCE at skip 0; a pair that turns non-zero here is');
  console.log('separable evidence the default skip destroyed, not a structurally broken board. A pair');
  console.log('that stays 0.00 at skip 0 too is the stronger, skip-independent signal of structural');
  console.log('failure. `complete@skip0` gives the same denominator this table\'s main columns use, so a');
  console.log('rate here is never read without its run count.\n');
  if (skip0.size === 0) {
    console.log('(no slot had a 0.00 decided rate at default skip — nothing to re-check)');
  } else {
    console.log('| id | complete@skip0 | pair(s) zero at default skip | GC@skip0 | GN@skip0 | CN@skip0 |');
    console.log('|----|----------------|-------------------------------|----------|----------|----------|');
    for (const [id, { r0, error, zeroPairs }] of skip0) {
      if (error || !r0) {
        console.log(`| ${id} | - | ${zeroPairs.join(',')} | UNMEASURABLE(sweep-error) | | |`);
        continue;
      }
      const rate = p => decidedRateStr(r0, p);
      console.log(`| ${id} | ${r0.complete}/${r0.runs} | ${zeroPairs.join(',')} | ${rate('GC')} | ${rate('GN')} | ${rate('CN')} |`);
    }
  }
}

console.log('\n## Roster coverage (SHIP slots only, decided rate >= 0.80)\n');
console.log('The threshold below is checked against the ROUNDED (2dp) rate — the same number the tables');
console.log('above display — never the raw float, so a slot shown as e.g. 0.80 is never silently absent');
console.log('from a ">= 0.80" list for failing on an undisplayed third decimal.\n');
for (const p of PAIRS) {
  const covers = rows.filter(x => x.cx.ship && x.r && x.r.runs > 0
    && decidedRateNum(x.r, p) >= 0.8).map(x => x.cx.id);
  console.log(`- ${p} (${AXIS[p]}): ${covers.length} slots — ${covers.join(', ') || 'NONE'}`);
}
console.log('\nNOTE: anti-mimic leakage is a SEPARATE measurement (_parkY*MimicLeaks) and is not');
console.log('folded in here — a slot can cover a pair and still leak; check before promotion. The');
console.log('ship-gate pairing bar (_parkYBatchRecovers / _parkYNNRecovers) is ALSO separate — see the');
console.log('MEASUREMENT IDENTITY note near the top; this coverage list is a decided-rate view only.');
