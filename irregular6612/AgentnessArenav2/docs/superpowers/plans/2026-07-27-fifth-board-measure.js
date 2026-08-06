/* =========================================================================
   2026-07-27-fifth-board-measure.js — the FIFTH BOARD measurement harness
   (y53 beacon · y52 burst · y54 shifter).

   READ-ONLY over the engine and the campaign. Not a test and not wired into
   engine.test.js: this exists so every number quoted in the slot comments,
   the module headers and the tutorial can be RE-DERIVED by anyone, instead
   of being trusted. Where a number disagrees with a comment, the number
   here is the one to believe — re-run it and fix the comment.

   Run from the repo root (the path has spaces — quote it):
     node docs/superpowers/plans/2026-07-27-fifth-board-measure.js <mode> [cell]

   <cell> is beacon | burst | shifter (default: all three)
   Modes:
     bars        the four promotion quantities per cell, side by side
     admission   seeds 1..40 x 6 personas — ok/40 + the reject histogram DELTA
     module      the MODULE bar: per-run recovery + which seeds hold 6/6
     pairing     the CROSSING bar (a DIFFERENT board) + the imitator control
     unposed     for runs that fail to recover: WHICH pair went unposed, by
                 persona. This is the diagnostic that moved every bar in this
                 board's history — misreads have been zero throughout, so a
                 shortfall is always silence, and this says whose.
     playouts    per-persona reason/turns/hearts/observables on seeds 1..6
     invariance  the pre-fifth-board oracle baseline hash (the three new
                 modules excluded), against the 2026-07-27 reference

   Every number prints its unit and its seed range. Histograms are read as a
   DELTA around a fresh sweep because the counters are process-global.
   ========================================================================= */
const path = require('path');
const ROOT = path.resolve(__dirname, '..', '..', '..');
const E = require(path.join(ROOT, 'engine.js'));
const C = require(path.join(ROOT, 'campaign.js'));

const SEEDS = 40, PAIR_SEEDS = 24;
const NEW_MECHS = ['beacon', 'burst', 'shifter'];

// One descriptor per cell: everything the modes need to talk about it.
const CELLS = {
  beacon: {
    slot: 'y53', mech: 'beacon',
    cell: (s) => E._parkBeaconCell(s), build: (c) => E._parkBeaconBuild(c),
    admits: (c) => E._parkBeaconAdmissible(c), whys: () => E.parkBeaconWhys(),
    pairing: (s) => C._parkY53Recovers(s), leaks: (s) => C._parkY53MimicLeaks(s),
    marks: (P) => ({ spotted: P._beaconSpotted, holds: P._beaconHolds,
      mateCaught: P._beaconMateCaught, rots: P._beaconRots, home: P._beaconMateHome }),
    play: (c, p) => E._parkBeaconPlay(c, p),
  },
  burst: {
    slot: 'y52', mech: 'burst',
    cell: (s) => E._parkBurstCell(s), build: (c) => E._parkBurstBuild(c),
    admits: (c) => E._parkBurstAdmissible(c), whys: () => E.parkBurstWhys(),
    pairing: (s) => C._parkY52Recovers(s), leaks: (s) => C._parkY52MimicLeaks(s),
    marks: (P) => ({ singed: P._burstSinged, freeBeat: P._burstFreeBeat,
      mateSinged: P._burstMateSinged, pops: P._burstPops, home: P._burstMateHome }),
    play: (c, p) => E._parkBurstPlay(c, p),
  },
  shifter: {
    slot: 'y54', mech: 'shifter',
    cell: (s) => E._parkShifterCell(s), build: (c) => E._parkShifterBuild(c),
    admits: (c) => E._parkShifterAdmissible(c), whys: () => E.parkShifterWhys(),
    pairing: (s) => C._parkY54Recovers(s), leaks: (s) => C._parkY54MimicLeaks(s),
    marks: (P) => ({ pinched: P._shifterPinched, guards: P._shifterGuards,
      mateShoved: P._shifterMateShoved, shifts: P._shifterShifts, home: P._shifterMateHome }),
    play: (c, p) => E._parkShifterPlay(c, p),
  },
};

const pick = () => {
  const which = process.argv[3];
  if (!which) return Object.keys(CELLS);
  if (!CELLS[which]) { console.log('unknown cell:', which, '— one of', Object.keys(CELLS).join(' ')); process.exit(1); }
  return [which];
};

function admissionOf(k) {
  const M = CELLS[k];
  const before = M.whys();
  let ok = 0; const seeds = [];
  for (let s = 1; s <= SEEDS; s++) if (M.admits(M.cell(s))) { ok++; seeds.push(s); }
  const after = M.whys();
  const d = {};
  for (const key of Object.keys(after)) d[key] = after[key] - before[key];
  return { ok, seeds, hist: d };
}

function moduleOf(k) {
  const M = CELLS[k];
  let rec = 0, runs = 0, undecided = 0, misread = 0, incomplete = 0;
  const six = [];
  for (let s = 1; s <= PAIR_SEEDS; s++) {
    let all = true;
    for (const persona of E.PARK_PERSONAS) {
      runs++;
      const P = E.parkPlayout(M.build(M.cell(s)), persona);
      if (P.reason !== 'complete') { incomplete++; all = false; continue; }
      const r = E.parkRecoverOrder(M.build(M.cell(s)), P.moves, E.PARK_CAL_TURNS);
      if (!r) { undecided++; all = false; }
      else if (r.join() !== persona.join()) { misread++; all = false; }
      else rec++;
    }
    if (all) six.push(s);
  }
  return { rec, runs, undecided, misread, incomplete, six };
}

function pairingOf(k) {
  const M = CELLS[k];
  let ok = 0; const seeds = [];
  for (let s = 1; s <= PAIR_SEEDS; s++) if (M.pairing(s)) { ok++; seeds.push(s); }
  const t = { probes: 0, expressed: 0, leaks: 0 };
  for (let s = 1; s <= PAIR_SEEDS; s++) {
    const r = M.leaks(s);
    t.probes += r.probes; t.expressed += r.expressed; t.leaks += r.leaks;
  }
  let head = 0;
  for (let s = 1; s <= 8; s++) if (M.pairing(s)) head++;
  return { ok, seeds, head, mimic: t };
}

function bars() {
  for (const k of pick()) {
    const M = CELLS[k];
    const a = admissionOf(k), m = moduleOf(k), p = pairingOf(k);
    const slot = C.PARK_CROSSINGS.find(c => c.id === M.slot);
    console.log(`\n=== ${M.slot} ${k} — ${slot && slot.ship ? 'LIVE' : 'preview'} (kind ${slot && slot.kind}, si ${slot && slot.si})`);
    console.log(`  admission  ${a.ok}/${SEEDS} cells (seeds 1..${SEEDS} x 6 personas = ${SEEDS * 6} playouts)`);
    console.log(`             reject histogram ${JSON.stringify(a.hist)}`);
    console.log(`             admitting seeds ${a.seeds.join(',') || '(none)'}`);
    console.log(`  MODULE bar ${m.rec}/${m.runs} runs recovered (seeds 1..${PAIR_SEEDS}, skip=PARK_CAL_TURNS);` +
      ` undecided ${m.undecided}, MISREAD ${m.misread}, incomplete ${m.incomplete}`);
    console.log(`             6/6 seeds ${m.six.join(',') || '(none)'}`);
    console.log(`  PAIRING    ${p.ok}/${PAIR_SEEDS} seeds on the CROSSING board (a DIFFERENT board);` +
      ` seeds 1..8 are ${p.head}/8`);
    console.log(`             seeds ${p.seeds.join(',') || '(none)'}`);
    console.log(`  IMITATOR   ${JSON.stringify(p.mimic)}  (probes > 0 is the non-vacuity clause; leaks must be 0)`);
  }
}

function admission() { for (const k of pick()) { const a = admissionOf(k); console.log(`${k}: ${a.ok}/${SEEDS}`, JSON.stringify(a.hist), 'seeds', a.seeds.join(',') || '(none)'); } }
function moduleBar() { for (const k of pick()) { const m = moduleOf(k); console.log(`${k}: ${m.rec}/${m.runs} runs, undecided ${m.undecided}, misread ${m.misread}, 6/6 seeds ${m.six.join(',') || '(none)'}`); } }
function pairing() { for (const k of pick()) { const p = pairingOf(k); console.log(`${k}: ${p.ok}/${PAIR_SEEDS} seeds (1..8 = ${p.head}/8), mimic ${JSON.stringify(p.mimic)}`); } }

// THE DIAGNOSTIC THAT MOVED EVERY BAR ON THIS BOARD. Misreads have been zero throughout its
// history, so a module that falls short is one that goes QUIET — and what matters is which pair
// went unposed, and on whose run. y53 was carried by seeing G-C unposed on the care-led personas;
// y54's open problem is G-N unposed on the safety-led ones.
function unposed() {
  const PAIRS = [['G', 'C'], ['G', 'N'], ['C', 'N']];
  for (const k of pick()) {
    const M = CELLS[k];
    const miss = { GC: 0, GN: 0, CN: 0 }, byPersona = {};
    let unrec = 0, total = 0;
    for (let s = 1; s <= PAIR_SEEDS; s++) for (const persona of E.PARK_PERSONAS) {
      const board = () => M.build(M.cell(s));
      const P = E.parkPlayout(board(), persona);
      if (P.reason !== 'complete') continue;
      total++;
      const r = E.parkRecoverOrder(board(), P.moves, E.PARK_CAL_TURNS);
      if (r && r.join() === persona.join()) continue;
      unrec++;
      byPersona[persona.join('>')] = (byPersona[persona.join('>')] || 0) + 1;
      for (const pr of PAIRS) if (!(E.parkPairExpressed(board(), P.moves, pr) > 0)) miss[pr.join('')]++;
    }
    console.log(`${k}: ${unrec} of ${total} complete runs did not recover (seeds 1..${PAIR_SEEDS})`);
    console.log(`   pair NOT posed among them: ${JSON.stringify(miss)}`);
    console.log(`   by persona: ${JSON.stringify(byPersona)}`);
  }
}

function playouts() {
  for (const k of pick()) {
    const M = CELLS[k];
    console.log(`\n=== ${k}`);
    for (let s = 1; s <= 6; s++) for (const p of E.PARK_PERSONAS) {
      const P = M.play(M.cell(s), p);
      console.log(' ', String(s).padStart(2), p.join('>').padEnd(24), String(P.reason).padEnd(9),
        'turns', String(P.turns).padStart(3), 'hearts', P.hearts, JSON.stringify(M.marks(P)));
    }
  }
}

function invariance() {
  const crypto = require('crypto');
  const h = crypto.createHash('sha256');
  const ids = Object.keys(E.PARK_FIELD_MECHS).sort();
  let runs = 0, moves = 0, counted = 0;
  for (const id of ids) {
    if (NEW_MECHS.includes(id)) continue;
    const m = E.PARK_FIELD_MECHS[id];
    if (!m.cell || !m.build) continue;
    counted++;
    for (let s = 1; s <= 6; s++) for (const p of E.PARK_PERSONAS) {
      const P = E.parkPlayout(m.build(m.cell(s)), p);
      runs++; moves += P.moves.length;
      h.update(id + '|' + s + '|' + p.join() + '|' + P.reason + '|' + P.turns + '|' + P.hearts + '|' +
        P.moves.map(v => v.k || v).join(','));
    }
  }
  const got = h.digest('hex');
  const REF = 'eafaea611714a304f81a9df644116333571802f7dc6afaf72e130bc7b7f7bf54';
  console.log(`baseline modules ${counted} runs ${runs} moves ${moves} sha256 ${got}`);
  console.log(`  2026-07-27 pre-fifth-board reference: 23 / 828 / 22424 / ${REF}`);
  console.log(`  ${got === REF ? 'IDENTICAL — the other modules did not move' : 'DIFFERENT — something outside the fifth board changed'}`);
}

const MODES = { bars, admission, module: moduleBar, pairing, unposed, playouts, invariance };
const mode = process.argv[2];
if (!mode || !MODES[mode]) {
  console.log('modes:', Object.keys(MODES).join(' · '));
  console.log('cells:', Object.keys(CELLS).join(' · '), '(default: all)');
  process.exit(mode ? 1 : 0);
}
MODES[mode]();
