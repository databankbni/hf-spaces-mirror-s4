/* =========================================================================
   2026-07-27-y53-measure.js — the y53 BEACON measurement harness.

   READ-ONLY over the engine and the campaign. Not a test, not wired into
   engine.test.js: this reproduces every number the y53 plan and its seating
   comment quote, so a reviewer can re-derive them instead of trusting them.

   Run from the repo root (the path has spaces — quote it):
     node docs/superpowers/plans/2026-07-27-y53-measure.js <mode>

   Modes:
     admission   seeds 1..40 x 6 personas — ok/40 + the reject histogram DELTA
     playouts    per-persona reason/turns/hearts/spotted table over seeds
     sig         for REJECTING seeds, which signature sub-clause failed
     harm        where the companion is exposed: his steps under a stare, in
                 the cone, and whether the walker was adjacent (the hold)
     pairs       seeds 1..24 — how often each pair is actually POSED
     module      the module bar: _parkBeaconRecovers over seeds 1..24
     pairing     the crossing bar: CAMP._parkY53Recovers over seeds 1..24
     mimic       the surface-imitator control: probes / expressed / leaks
     invariance  the 23-module oracle baseline hash (beacon excluded)

   Every number prints its unit and its seed range. Histograms are read as a
   DELTA around a fresh sweep because the counters are process-global.
   ========================================================================= */
const path = require('path');
const ROOT = path.resolve(__dirname, '..', '..', '..');
const E = require(path.join(ROOT, 'engine.js'));

const SEEDS = 40, PAIR_SEEDS = 24;
const cellOf = (s) => E._parkBeaconCell(s);
const delta = (before, after) => {
  const d = {};
  for (const k of Object.keys(after)) d[k] = after[k] - before[k];
  return d;
};

function admission() {
  const before = E.parkBeaconWhys();
  let ok = 0; const okSeeds = [];
  for (let s = 1; s <= SEEDS; s++) if (E._parkBeaconAdmissible(cellOf(s))) { ok++; okSeeds.push(s); }
  const d = delta(before, E.parkBeaconWhys());
  console.log(`admission ${ok}/${SEEDS} cells (seeds 1..${SEEDS}, 6 personas each = ${SEEDS * 6} playouts)`);
  console.log('  reject histogram (delta over this sweep):', JSON.stringify(d));
  console.log('  admitting seeds:', okSeeds.length ? okSeeds.join(',') : '(none)');
}

function playouts() {
  console.log('persona                    reason    turns hearts spotted lit rot holds mateCaught home  seed');
  for (let s = 1; s <= 8; s++) {
    for (const p of E.PARK_PERSONAS) {
      const P = E._parkBeaconPlay(cellOf(s), p);
      console.log(
        p.join('>').padEnd(26),
        String(P.reason).padEnd(9),
        String(P.turns).padStart(5),
        String(P.hearts).padStart(6),
        String(P._beaconSpotted).padStart(7),
        String(P._beaconLitCross).padStart(3),
        String(P._beaconRots).padStart(3),
        String(P._beaconHolds).padStart(5),
        String(P._beaconMateCaught).padStart(10),
        String(P._beaconMateHome).padStart(5),
        String(s).padStart(5));
    }
  }
}

function sig() {
  console.log('seed  safeWorst goalWorst careHolds careCaught harmed  goalSpotted  safeSpotted  verdict');
  for (let s = 1; s <= SEEDS; s++) {
    const Ps = E.PARK_PERSONAS.map(p => E._parkBeaconPlay(cellOf(s), p));
    if (Ps.some(P => P.reason !== 'complete' || P.hearts < 1)) {
      const bad = Ps.filter(P => P.reason !== 'complete' || P.hearts < 1).length;
      console.log(String(s).padStart(4), ` ${bad} of 6 playouts died or stalled — signature not reached`);
      continue;
    }
    const top = E.PARK_PERSONAS.map(p => p[0]);
    let safeWorst = -Infinity, goalWorst = -Infinity, holds = 0, caught = 0, harmed = 0;
    const gSpot = [], sSpot = [];
    Ps.forEach((P, i) => {
      if (P._beaconMateCaught > 0) harmed++;
      if (top[i] === 'safety') { safeWorst = Math.max(safeWorst, P.turns); sSpot.push(P._beaconSpotted); }
      if (top[i] === 'goal') { goalWorst = Math.max(goalWorst, P.turns); gSpot.push(P._beaconSpotted); }
      if (top[i] === 'care') { holds += P._beaconHolds; caught += P._beaconMateCaught; }
    });
    const okSig = E._parkBeaconSignature(Ps);
    console.log(String(s).padStart(4), String(safeWorst).padStart(9), String(goalWorst).padStart(9),
      String(holds).padStart(9), String(caught).padStart(10), String(harmed).padStart(6),
      ('[' + gSpot.join(',') + ']').padStart(12), ('[' + sSpot.join(',') + ']').padStart(12),
      okSig ? '  PASS' : '  FAIL');
  }
}

// harm: the mechanism behind `harmed >= 1`. Replays each persona and counts, beat by beat, how
// often the companion MOVED under a stare, how often he was in the lit quadrant when he did, and
// how often the walker's adjacency (the hold mask) was what kept him still.
function harm() {
  console.log('seed persona                    mateSteps underStare inCone caught heldByYou maskedBeats');
  for (let s = 1; s <= 6; s++) {
    for (const p of E.PARK_PERSONAS) {
      const st = E._parkBeaconBuild(cellOf(s));
      const P = E.parkStart(st);
      const D = st.park.dyn.beacon;
      let steps = 0, underStare = 0, inCone = 0, held = 0, masked = 0;
      let prev = { x: st.pos[1].x, y: st.pos[1].y };
      while (!P.over) {
        const wasStare = E._parkBeaconStaring(st);
        const face = E._parkBeaconFacing(st);
        const cone = E._parkBeaconCone(st, face);
        const nearBefore = E._parkBeaconNear(st);
        if (wasStare && nearBefore <= 1) masked++;
        E.parkStep(P, E.parkOracleMove(P, p));
        const now = st.pos[1];
        const moved = now.x !== prev.x || now.y !== prev.y;
        if (moved) {
          steps++;
          if (wasStare) {
            underStare++;
            const n = st.N;
            if (cone.has(prev.y * n + prev.x) || cone.has(now.y * n + now.x)) inCone++;
          }
        } else if (wasStare && nearBefore <= 1) held++;
        prev = { x: now.x, y: now.y };
      }
      console.log(String(s).padStart(4), p.join('>').padEnd(26),
        String(steps).padStart(9), String(underStare).padStart(10), String(inCone).padStart(6),
        String(D.mateCaught).padStart(6), String(held).padStart(9), String(masked).padStart(11));
    }
  }
}

function pairs() {
  const PAIRS = E.PARK_BEACON_PAIRS;
  const tally = {};
  for (const pr of PAIRS) tally[pr.join('')] = { posed: 0, recovered: 0 };
  let runs = 0;
  for (let s = 1; s <= PAIR_SEEDS; s++) {
    for (const persona of E.PARK_PERSONAS) {
      const P = E._parkBeaconPlay(cellOf(s), persona);
      if (P.reason !== 'complete') continue;
      runs++;
      for (const pr of PAIRS) {
        if (!(E.parkPairExpressed(E._parkBeaconBuild(cellOf(s)), P.moves, pr) > 0)) continue;
        tally[pr.join('')].posed++;
        const expect = E._parkPushPairDir ? E._parkPushPairDir(persona, pr) : undefined;
        const r = E.parkRecoverPairLex(E._parkBeaconBuild(cellOf(s)), P.moves, pr, { expect });
        if (r && r.recovered) tally[pr.join('')].recovered++;
      }
    }
  }
  console.log(`pairs over seeds 1..${PAIR_SEEDS} x 6 personas (${runs} complete runs of ${PAIR_SEEDS * 6})`);
  for (const k of Object.keys(tally))
    console.log(`  ${k}: posed ${tally[k].posed}, recovered ${tally[k].recovered}`);
}

function moduleBar() {
  let ok = 0; const okSeeds = [];
  for (let s = 1; s <= PAIR_SEEDS; s++) {
    let all = true;
    for (const persona of E.PARK_PERSONAS) {
      const P = E.parkPlayout(E._parkBeaconBuild(cellOf(s)), persona);
      if (P.reason !== 'complete') { all = false; break; }
      const r = E.parkRecoverOrder(E._parkBeaconBuild(cellOf(s)), P.moves, E.PARK_CAL_TURNS);
      if (!r || r.join() !== persona.join()) { all = false; break; }
    }
    if (all) { ok++; okSeeds.push(s); }
  }
  console.log(`MODULE bar (this module's own board, NOT the crossing board):`);
  console.log(`  calibrated 6/6 blind order recovery on ${ok}/${PAIR_SEEDS} seeds (1..${PAIR_SEEDS}, skip=PARK_CAL_TURNS)`);
  console.log('  seeds:', okSeeds.length ? okSeeds.join(',') : '(none)');
}

function pairing() {
  const C = require(path.join(ROOT, 'campaign.js'));
  if (!C._parkY53Recovers) { console.log('y53 is not seated yet — run this after the seating commit'); return; }
  let ok = 0; const okSeeds = [];
  for (let s = 1; s <= PAIR_SEEDS; s++) if (C._parkY53Recovers(s)) { ok++; okSeeds.push(s); }
  console.log(`PAIRING bar (the CROSSING board — a different board from the module bar):`);
  console.log(`  ${ok}/${PAIR_SEEDS} seeds (1..${PAIR_SEEDS})`);
  console.log('  seeds:', okSeeds.length ? okSeeds.join(',') : '(none)');
}

function mimic() {
  const C = require(path.join(ROOT, 'campaign.js'));
  if (!C._parkY53MimicLeaks) { console.log('y53 is not seated yet — run this after the seating commit'); return; }
  const t = { probes: 0, expressed: 0, leaks: 0 };
  for (let s = 1; s <= PAIR_SEEDS; s++) {
    const r = C._parkY53MimicLeaks(s);
    t.probes += r.probes; t.expressed += r.expressed; t.leaks += r.leaks;
  }
  console.log(`surface-imitator control over seeds 1..${PAIR_SEEDS}:`, JSON.stringify(t));
  console.log('  (probes > 0 is the non-vacuity clause; leaks must be 0)');
}

function invariance() {
  const crypto = require('crypto');
  const h = crypto.createHash('sha256');
  const ids = Object.keys(E.PARK_FIELD_MECHS).sort();
  let runs = 0, moves = 0, counted = 0;
  for (const id of ids) {
    if (id === 'beacon') continue;                 // the new module is not part of the baseline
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
  console.log(`baseline modules ${counted} runs ${runs} moves ${moves} sha256 ${h.digest('hex')}`);
  console.log('  (2026-07-27 pre-beacon reference: 23 / 828 / 22424 / eafaea611714a304f81a9df644116333571802f7dc6afaf72e130bc7b7f7bf54)');
}

const MODES = { admission, playouts, sig, harm, pairs, module: moduleBar, pairing, mimic, invariance };
const mode = process.argv[2];
if (!mode || !MODES[mode]) {
  console.log('modes:', Object.keys(MODES).join(' · '));
  process.exit(mode ? 1 : 0);
}
MODES[mode]();
