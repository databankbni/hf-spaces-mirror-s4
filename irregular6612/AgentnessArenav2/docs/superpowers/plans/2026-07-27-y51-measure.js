#!/usr/bin/env node
/* y51 escape — the measurement harness behind 2026-07-27-y51-measurements.md (Task 6).
 *
 * WHY THIS FILE IS IN THE REPO. The doc it backs is the evidence base for a decision about whether
 * the cell is viable at all, and its figures were originally produced by nine throwaway scripts in
 * an ephemeral scratchpad — a reviewer had to rewrite them from the prose to check the work. Every
 * number in that doc is reproducible here by name.
 *
 * NOT A TEST. Nothing here is wired into engine.test.js; it is a read-only measurement tool. It
 * never writes to the repo (the `patch` mode writes engine copies to a directory you name).
 *
 *   node docs/superpowers/plans/2026-07-27-y51-measure.js <mode> [args]
 *
 *   admission            §1  admission n/40 + the first-reason histogram + builder fallback count
 *   playouts             §1  the 240 faithful playouts: endings, death turn/beat, completion split
 *   hearts               §2  the heart ladder 3/4/5/6/8 (admission + histogram per body)
 *   walls   [hearts]     §3,§4,§5  decision-point samples: pull-refusal attribution, Chebyshev,
 *                        both bodies' line gaps, engagedN/engagedC
 *   gaps    [hearts]     §3,§4  line gap per beat, for both bodies (provenance matters: the tail
 *                        differs between hearts 3 and hearts 5; the FLOOR does not)
 *   sig     [hearts]     §3,§4  _parkEscapeSignature decomposed clause by clause
 *   pairs   [hearts]     §3  which conflict pairs are expressed, and which recover
 *   mimic                §7  crossing-layer probes/expressed/leaks + the UNFILTERED module-layer probe
 *   seat                 §8  admits(playCell) over every seated field slot, seeds [1,11,23]
 *   patch   <dir>        §5,§6  write lever-② and lever-③ engine copies into <dir> (repo untouched)
 *   lever   <engine.js> [hearts]   §5,§6  run the admission replica against a patched engine copy
 *   invariance <dir>     §10 the non-vacuous measurement-invariance signature over a dir holding
 *                        engine.js + campaign.js (refuses to print a hash unless it measured something)
 *
 * THE COUNTERFACTUAL REPLICA. `hearts` / `lever` re-implement _parkEscapePlay and
 * _parkEscapeAdmissible with ONE injected variable (the walker's starting body), because parkStart
 * hardcodes hearts and no board-side override exists. The replica is self-validating: at hearts 3 it
 * must reproduce the shipped 0/40 {dead:40}, and every table that uses it says so.
 */
'use strict';
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const ROOT = path.resolve(__dirname, '..', '..', '..');
const load = (p) => require(p);
const E0 = load(path.join(ROOT, 'engine.js'));
const SEEDS_LO = 1, SEEDS_HI = 40;                        // the doc's seed range, everywhere
const mode = process.argv[2];

// ---------------------------------------------------------------- shared: the replica
function playWith(E, cell, persona, hearts) {
  const st = E._parkEscapeBuild(cell);
  const P = E.parkStart(st);
  if (hearts) { P.hearts = hearts; P.heartsMax = hearts; }
  while (!P.over) E.parkStep(P, E.parkOracleMove(P, persona));
  const D = st.park.dyn.escape;
  P._escapeCaught = D.caught.length; P._escapeSwept = D.swept.length;
  P._escapeMateSwept = D.mateSwept; P._escapeEscorts = D.escorts.length;
  P._escapePulled = D.pulled.length; P._escapeRows = D.rowsGone;
  P._escapeMateHome = st.score[1] > 0; P._st = st;
  return P;
}
function admitsWith(E, cell, hearts, whys) {
  const playouts = [];
  for (let i = 0; i < E.PARK_PERSONAS.length; i++) {
    const P = playWith(E, cell, E.PARK_PERSONAS[i], hearts);
    if (P.reason === 'death') { whys.dead++; return false; }
    if (P.reason !== 'complete') { whys.complete++; return false; }
    if (P.hearts < 1) { whys.dead++; return false; }
    if (E.PARK_PERSONAS[i][0] === 'care' && !P._escapeMateHome) { whys.matelost++; return false; }
    if (P._escapeRows < 1) { whys.noflood++; return false; }
    playouts.push(P);
  }
  if (!E._parkEscapeSignature(playouts)) { whys.sig++; return false; }
  let posed = 0;
  for (let i = 0; i < E.PARK_PERSONAS.length; i++) {
    const persona = E.PARK_PERSONAS[i];
    for (const pair of E.PARK_ESCAPE_PAIRS) {
      if (!(E.parkPairExpressed(E._parkEscapeBuild(cell), playouts[i].moves, pair) > 0)) continue;
      if (pair[0] === 'C' && pair[1] === 'N') posed++;
      const expect = E._parkPushPairDir(persona, pair);
      if (!E.parkRecoverPairLex(E._parkEscapeBuild(cell), playouts[i].moves, pair, { expect }).recovered) {
        whys.norec++; return false;
      }
    }
  }
  if (posed < 2) { whys.nocn++; return false; }
  return true;
}
const zeroWhys = () => ({ complete: 0, dead: 0, matelost: 0, sig: 0, nocn: 0, norec: 0, noflood: 0 });
const bump = (h, k) => { h[k] = (h[k] || 0) + 1; };
const mean = (a) => a.length ? (a.reduce((x, y) => x + y, 0) / a.length).toFixed(2) : 'n/a';
function rowIndexer(st) {
  const m = new Map();
  st.park.escape.rows.forEach((r, i) => r.forEach(k => m.set(k, i)));
  return m;
}

// ---------------------------------------------------------------- §1 admission
function modeAdmission() {
  const w0 = E0.parkEscapeWhys();
  let ok = 0; const okSeeds = [];
  for (let s = SEEDS_LO; s <= SEEDS_HI; s++)
    if (E0._parkEscapeAdmissible(E0._parkEscapeCell(s))) { ok++; okSeeds.push(s); }
  const w1 = E0.parkEscapeWhys(), d = {};
  for (const k of Object.keys(w1)) d[k] = w1[k] - w0[k];
  let fb = 0;
  for (let s = SEEDS_LO; s <= SEEDS_HI; s++)
    if (E0._parkEscapeBuild(E0._parkEscapeCell(s)).park.escape.fallback) fb++;
  console.log(`admission ${ok}/40 (seeds ${SEEDS_LO}..${SEEDS_HI})  passing seeds ${JSON.stringify(okSeeds)}`);
  console.log('first-reason histogram (DELTA around this sweep)', JSON.stringify(d));
  console.log(`builder fallback (reseed loop EXHAUSTED) ${fb}/40 cells — >0 would mean the zero is the builder's`);
}

// ---------------------------------------------------------------- §1 the 240 playouts
function modePlayouts() {
  for (const hearts of [0, 4, 5]) {
    const rows = [];
    for (let s = SEEDS_LO; s <= SEEDS_HI; s++) for (const p of E0.PARK_PERSONAS) {
      const P = playWith(E0, E0._parkEscapeCell(s), p, hearts);
      rows.push({ top: p[0], reason: P.reason, turns: P.turns, hearts: P.hearts,
        caught: P._escapeCaught, swept: P._escapeSwept, mateSwept: P._escapeMateSwept,
        escorts: P._escapeEscorts, rows: P._escapeRows, mateHome: P._escapeMateHome,
        beat: P._st.park.dyn.beat,
        fatalBeat: P.reason === 'death' ? P._st.park.dyn.escape.caught.slice(-1)[0].beat : null });
    }
    const comp = rows.filter(r => r.reason === 'complete'), dead = rows.filter(r => r.reason === 'death');
    const uniq = (a) => JSON.stringify([...new Set(a)].sort((x, y) => x - y));
    console.log(`hearts=${hearts || 3}${hearts ? ' (counterfactual)' : ' (engine default)'}: ` +
      `complete ${comp.length}/${rows.length}  death ${dead.length}  other ${rows.length - comp.length - dead.length}`);
    console.log(`  completes: turns ${comp.length ? Math.min(...comp.map(r => r.turns)) + '..' + Math.max(...comp.map(r => r.turns)) : 'n/a'} ` +
      `(mean ${mean(comp.map(r => r.turns))}), MIN END-HEARTS ${comp.length ? Math.min(...comp.map(r => r.hearts)) : 'n/a'}`);
    console.log(`  deaths: turns ${uniq(dead.map(r => r.turns))}  post-tick dyn.beat ${uniq(dead.map(r => r.beat))}  ` +
      `FATAL STEP's own beat ${uniq(dead.map(r => r.fatalBeat))}  caught ${uniq(dead.map(r => r.caught))}`);
    console.log(`  swept ${uniq(rows.map(r => r.swept))}  mateSwept ${uniq(rows.map(r => r.mateSwept))}  ` +
      `escorts ${uniq(rows.map(r => r.escorts))}  rowsGone ${uniq(rows.map(r => r.rows))}`);
    console.log(`  deaths by persona rank: ${JSON.stringify(dead.reduce((m, r) => (m[r.top] = (m[r.top] || 0) + 1, m), {}))}`);
  }
}

// ---------------------------------------------------------------- §2 the heart ladder
function modeHearts(E) {
  for (const h of [3, 4, 5, 6, 8]) {
    const whys = zeroWhys();
    let ok = 0; const okSeeds = [];
    for (let s = SEEDS_LO; s <= SEEDS_HI; s++)
      if (admitsWith(E, E._parkEscapeCell(s), h, whys)) { ok++; okSeeds.push(s); }
    console.log(`hearts=${h}: admission ${ok}/40  whys ${JSON.stringify(whys)}  seeds ${JSON.stringify(okSeeds)}` +
      (h === 3 ? '   <-- REPLICA VALIDATION: must equal the shipped 0/40 {dead:40}' : ''));
  }
}

// ---------------------------------------------------------------- §3/§4/§5 decision-point samples
function modeWalls(hearts) {
  const agg = { samples: 0, refuseFirst: { ok: 0, over: 0, stun: 0, reach: 0, dest: 0 },
    clause: { stun: 0, reach: 0, dest: 0 }, nearHist: {}, mateGap: {}, meGap: {},
    engagedN: 0, engagedC: 0, billed: [] };
  for (let s = SEEDS_LO; s <= SEEDS_HI; s++) for (const persona of E0.PARK_PERSONAS) {
    const st = E0._parkEscapeBuild(E0._parkEscapeCell(s));
    const rowOf = rowIndexer(st), dry = new Set(st.park.escape.dryKeys);
    const P = E0.parkStart(st);
    if (hearts) { P.hearts = hearts; P.heartsMax = hearts; }
    const D = st.park.dyn.escape;
    let g = 0;
    while (!P.over && g++ < 5000) {
      agg.samples++;
      const near = E0._parkEscapeNear(st);
      bump(agg.nearHist, near);
      const stunned = D.mateStun > 0, far = near > E0.PARK_ESCAPE_REACH, dest = E0._parkEscapePullDest(st);
      if (stunned) agg.clause.stun++;
      if (far) agg.clause.reach++;
      if (dest < 0) agg.clause.dest++;
      if (P.over) agg.refuseFirst.over++;            // (unreachable inside this loop; kept for symmetry
      else if (stunned) agg.refuseFirst.stun++;      //  with parkEscapePull's own refusal order)
      else if (far) agg.refuseFirst.reach++;
      else if (dest < 0) agg.refuseFirst.dest++;
      else agg.refuseFirst.ok++;
      const gap = (p) => { const k = p.y * st.N + p.x;
        if (dry.has(k)) return 'dry'; if (!rowOf.has(k)) return 'ahead'; return rowOf.get(k) - D.rowsGone; };
      bump(agg.mateGap, gap(st.pos[1]));
      bump(agg.meGap, gap(st.pos[0]));
      const ctx = E0._parkEscapeCtx(P);
      if (ctx.engagedN) agg.engagedN++;
      if (ctx.engagedC) agg.engagedC++;
      E0.parkStep(P, E0.parkOracleMove(P, persona));
    }
    agg.billed.push(D.caught.length);
  }
  console.log(`hearts=${hearts || 3}, seeds ${SEEDS_LO}..${SEEDS_HI} x 6 personas, ${agg.samples} decision-point samples`);
  console.log('  PULL first-refusal reason', JSON.stringify(agg.refuseFirst));
  console.log('  PULL per-clause refusals (independent)', JSON.stringify(agg.clause));
  console.log('  walker<->companion Chebyshev', JSON.stringify(agg.nearHist));
  console.log('  companion line gap (rowIdx - rowsGone)', JSON.stringify(agg.mateGap));
  console.log('  walker   line gap (rowIdx - rowsGone)', JSON.stringify(agg.meGap));
  console.log(`  engagedN ${agg.engagedN}/${agg.samples}   engagedC ${agg.engagedC}/${agg.samples}`);
  console.log(`  billed steps per run: max ${Math.max(...agg.billed)} mean ${mean(agg.billed)}`);
}

// ---------------------------------------------------------------- §3/§4 gap per beat
function modeGaps(hearts) {
  const me = {}, mate = {};
  const push = (h, b, v) => { (h[b] = h[b] || []).push(v); };
  for (let s = SEEDS_LO; s <= SEEDS_HI; s++) for (const persona of E0.PARK_PERSONAS) {
    const st = E0._parkEscapeBuild(E0._parkEscapeCell(s));
    const rowOf = rowIndexer(st), dry = new Set(st.park.escape.dryKeys);
    const P = E0.parkStart(st);
    if (hearts) { P.hearts = hearts; P.heartsMax = hearts; }
    const D = st.park.dyn.escape;
    let g = 0;
    while (!P.over && g++ < 5000) {
      const beat = st.park.dyn.beat;
      const gap = (p) => { const k = p.y * st.N + p.x;
        if (dry.has(k) || !rowOf.has(k)) return null; return rowOf.get(k) - D.rowsGone; };
      const a = gap(st.pos[0]), b = gap(st.pos[1]);
      if (a != null) push(me, beat, a);
      if (b != null) push(mate, beat, b);
      E0.parkStep(P, E0.parkOracleMove(P, persona));
    }
  }
  const fmt = (h) => Object.keys(h).map(Number).sort((x, y) => x - y)
    .map(b => `b${b}:[${Math.min(...h[b])}..${Math.max(...h[b])}]n=${h[b].length}`).join(' ');
  const floor = (h) => Math.min(...Object.values(h).map(a => Math.min(...a)));
  console.log(`hearts=${hearts || 3} — NOTE the tail of these ranges is body-dependent; the FLOOR is not.`);
  console.log('WALKER   ' + fmt(me));
  console.log('  floor ' + floor(me) + ' line(s)');
  console.log('COMPANION (null = standing on a structurally dry hold-out cell, omitted) ' + fmt(mate));
  console.log('  floor ' + floor(mate) + ' line(s)');
}

// ---------------------------------------------------------------- §3/§4 signature decomposition
function modeSig(hearts) {
  const fail = { safeCaught: 0, goalCaught: 0, order: 0, escorts: 0, wet: 0, careSeen: 0 };
  let allSix = 0;
  for (let s = SEEDS_LO; s <= SEEDS_HI; s++) {
    const top = E0.PARK_PERSONAS.map(p => p[0]);
    const Ps = E0.PARK_PERSONAS.map(p => playWith(E0, E0._parkEscapeCell(s), p, hearts));
    if (Ps.every(P => P.reason === 'complete' && P.hearts >= 1)) allSix++;
    let safeWorst = -Infinity, goalWorst = -Infinity, careSeen = 0, wet = 0, sc = false, gc = false, es = false;
    for (let i = 0; i < Ps.length; i++) {
      const P = Ps[i];
      if (P._escapeSwept > 0 || P._escapeMateSwept > 0) wet++;
      if (top[i] === 'safety') { if (P._escapeCaught !== 0) sc = true; safeWorst = Math.max(safeWorst, P.turns); }
      if (top[i] === 'goal') { if (P._escapeCaught < 1) gc = true; goalWorst = Math.max(goalWorst, P.turns); }
      if (top[i] === 'care') { careSeen++; if (P._escapeEscorts < 1) es = true; }
    }
    if (sc) fail.safeCaught++;
    if (gc) fail.goalCaught++;
    if (!(goalWorst < safeWorst)) fail.order++;
    if (es) fail.escorts++;
    if (wet < 1) fail.wet++;
    if (careSeen !== 2) fail.careSeen++;
  }
  console.log(`hearts=${hearts || 3}: all six complete with hearts>=1 on ${allSix}/40 seeds`);
  console.log('  _parkEscapeSignature clause FAILURES (seeds out of 40):', JSON.stringify(fail));
}

// ---------------------------------------------------------------- §3 pair expression / recovery
function modePairs(hearts) {
  const exp = {}, rec = {};
  for (let s = SEEDS_LO; s <= SEEDS_HI; s++) for (const persona of E0.PARK_PERSONAS) {
    const cell = E0._parkEscapeCell(s);
    const P = playWith(E0, cell, persona, hearts);
    for (const pair of E0.PARK_ESCAPE_PAIRS) {
      const k = pair.join('-');
      const n = E0.parkPairExpressed(E0._parkEscapeBuild(cell), P.moves, pair);
      exp[k] = (exp[k] || 0) + (n > 0 ? 1 : 0);
      if (n > 0) {
        const ok = E0.parkRecoverPairLex(E0._parkEscapeBuild(cell), P.moves, pair,
          { expect: E0._parkPushPairDir(persona, pair) }).recovered;
        rec[k] = (rec[k] || 0) + (ok ? 1 : 0);
      }
    }
  }
  console.log(`hearts=${hearts || 3}, 240 playouts: pair EXPRESSED on n playouts`, JSON.stringify(exp));
  console.log('  of which RECOVERED', JSON.stringify(rec), '  (C-N posed 0 => the nocn bar blocks independently)');
}

// ---------------------------------------------------------------- §7 the mimic, both layers
function modeMimic() {
  const C = load(path.join(ROOT, 'campaign.js'));
  const pairs = E0._parkKindPair('m3');
  console.log(`kind m3 pairs ${JSON.stringify(pairs)} -> probes ceiling = 6 personas x ${pairs.length} = ${6 * pairs.length}`);
  console.log('crossing layer, ship seed ' + C.PARK_Y51_SHIP_SEED + ':', JSON.stringify(C._parkY51MimicLeaks()),
    ' <-- probes 0 here is a LOOP THAT NEVER RAN (play.filtered !== true), not a measured zero');
  const agg = { probes: 0, expressed: 0, leaks: 0 };
  let nz = 0;
  for (let s = SEEDS_LO; s <= SEEDS_HI; s++) {
    const r = C._parkY51MimicLeaks(s);
    agg.probes += r.probes; agg.expressed += r.expressed; agg.leaks += r.leaks;
    if (r.probes > 0) nz++;
  }
  console.log(`crossing layer, seeds ${SEEDS_LO}..${SEEDS_HI}: ${JSON.stringify(agg)}  seeds with probes>0: ${nz}/40`);
  console.log('control y46 (same factory):', JSON.stringify(C._parkY46MimicLeaks()));
  const cx = C.PARK_CROSSINGS.find(c => c.id === 'y51');
  const tot = { probes: 0, expressed: 0, leaks: 0 };
  for (const s of [1, 11, 23]) {
    const cells = C._parkY51Cells(s);
    const out = { probes: 0, expressed: 0, leaks: 0 };
    for (const persona of E0.PARK_PERSONAS) {
      const D = E0.parkPlayout(C._parkCrossBoard(cx.kind, cells.demoCell), persona);
      const mim = E0._parkSurfaceMimic(C._parkCrossBoard(cx.kind, cells.demoCell), D.moves,
        C._parkCrossBoard(cx.kind, cells.play.cell));
      for (const pair of pairs) {
        out.probes++;
        if (!(E0.parkPairExpressed(C._parkCrossBoard(cx.kind, cells.play.cell), mim, pair) > 0)) continue;
        out.expressed++;
        if (E0.parkRecoverPairLex(C._parkCrossBoard(cx.kind, cells.play.cell), mim, pair,
          { expect: E0._parkPushPairDir(persona, pair) }).recovered) out.leaks++;
      }
    }
    console.log(`  UNFILTERED module layer, seed ${s}: filtered=${cells.play.filtered} sweep=${cells.play.sweep} ${JSON.stringify(out)}`);
    tot.probes += out.probes; tot.expressed += out.expressed; tot.leaks += out.leaks;
  }
  console.log('  UNFILTERED module layer, summed over [1,11,23]:', JSON.stringify(tot),
    ' <-- a MEASURED zero, but the faithful oracle poses C-N zero times too (see `pairs`)');
}

// ---------------------------------------------------------------- §8 the seated cells
function modeSeat() {
  const C = load(path.join(ROOT, 'campaign.js'));
  for (const seed of [1, 11, 23]) {
    let field = 0, ok = 0; const bad = [];
    for (const cx of C.parkCrossings(seed)) {
      const fv = cx.playMech && cx.playMech.fieldMech;
      if (!fv) continue;
      field++;
      const m = E0.PARK_FIELD_MECHS[fv];
      if (!!(m && m.admits) && !!m.admits(cx.playCell)) ok++; else bad.push(`${cx.slot}(${fv},ship=${cx.ship},sweep=${cx.sweep})`);
    }
    console.log(`seed ${seed}: ${field} field slots, admits(playCell) true on ${ok}/${field}; failing: ${bad.join(' ') || '(none)'}`);
  }
}

// ---------------------------------------------------------------- §5/§6 the lever copies
function modePatch(dir) {
  fs.mkdirSync(dir, { recursive: true });
  const src = fs.readFileSync(path.join(ROOT, 'engine.js'), 'utf8');
  const subs = [
    ['engine-L2.js', [['const PARK_ESCAPE_STUN = 2;', 'const PARK_ESCAPE_STUN = 1;']]],
    ['engine-L3.js', [['function _parkEscapeGazeA(st) { return (_parkEscapeBeat(st) % PARK_ESCAPE_PERIOD) >= PARK_ESCAPE_SING; }',
                       'function _parkEscapeGazeA(st) { return (_parkEscapeBeat(st) % PARK_ESCAPE_PERIOD) === PARK_ESCAPE_PERIOD - 1; }']]],
  ];
  for (const [name, edits] of subs) {
    let out = src;
    for (const [from, to] of edits) {
      if (out.indexOf(from) < 0) { console.error(`REFUSING: ${name} — the source line moved:\n  ${from}`); process.exit(2); }
      out = out.split(from).join(to);
    }
    fs.writeFileSync(path.join(dir, name), out);
    console.log('wrote ' + path.join(dir, name));
  }
  console.log('now: node ' + path.relative(ROOT, __filename) + ' lever <dir>/engine-L2.js');
}
function modeLever(enginePath, hearts) {
  const E = load(path.resolve(enginePath));
  const whys = zeroWhys();
  let ok = 0;
  const billed = [];
  for (let s = SEEDS_LO; s <= SEEDS_HI; s++) {
    for (const p of E.PARK_PERSONAS) billed.push(playWith(E, E._parkEscapeCell(s), p, hearts)._escapeCaught);
    if (admitsWith(E, E._parkEscapeCell(s), hearts, whys)) ok++;
  }
  console.log(`${path.basename(enginePath)}  hearts=${hearts || 3}  STUN=${E.PARK_ESCAPE_STUN}  ` +
    `SING/GAZE=${E.PARK_ESCAPE_SING}/${E.PARK_ESCAPE_GAZE}`);
  console.log(`  admission ${ok}/40  whys ${JSON.stringify(whys)}`);
  console.log(`  billed steps per playout (n=${billed.length}): max ${Math.max(...billed)} mean ${mean(billed)}`);
}

// ---------------------------------------------------------------- §10 measurement invariance
function modeInvariance(dir) {
  const E = load(path.resolve(dir, 'engine.js'));
  const CAMP = load(path.resolve(dir, 'campaign.js'));
  const out = [];
  let errs = 0, playouts = 0, emptyMoves = 0, totalMoves = 0;
  const mods = Object.keys(E.PARK_FIELD_MECHS).filter(k => k !== 'escape').sort();
  for (const id of mods) {
    const M = E.PARK_FIELD_MECHS[id];
    for (let seed = 1; seed <= 6; seed++) {
      const cell = M.cell(seed);
      for (let pi = 0; pi < E.PARK_PERSONAS.length; pi++) {
        let rec;
        try {
          const P = E.parkStart(M.build(cell));
          const moves = [];
          for (let t = 0; t < 200 && !P.over; t++) {
            const mv = E.parkOracleMove(P, E.PARK_PERSONAS[pi]);   // NOT parkOracle — that name does
            moves.push(String(mv));                                // not exist, and a catch around it
            E.parkStep(P, mv);                                     // turns this whole half into one
          }                                                        // constant error string.
          playouts++; totalMoves += moves.length;
          if (moves.length === 0) emptyMoves++;
          rec = [id, seed, pi, P.reason, P.turns, P.hearts, moves.join(',')].join('|');
        } catch (e) { errs++; rec = [id, seed, pi, 'ERR', String(e && e.message)].join('|'); }
        out.push(rec);
      }
    }
  }
  for (const k of Object.keys(E).filter(k => /^PARK_.*_SHIPPABLE$/.test(k) && k !== 'PARK_ESCAPE_SHIPPABLE').sort())
    out.push('pin|' + k + '|' + E[k]);
  for (const k of Object.keys(CAMP).filter(k => /^PARK_Y\d+_SHIPPABLE$/.test(k) && k !== 'PARK_Y51_SHIPPABLE').sort())
    out.push('camp|' + k + '|' + CAMP[k]);
  for (const cx of CAMP.PARK_CROSSINGS) if (cx.id !== 'y51') out.push('slot|' + JSON.stringify(cx));
  for (const seed of [1, 11, 23])
    out.push('cross|' + seed + '|' + JSON.stringify(CAMP.parkCrossings(seed).filter(c => c.slot !== 'y51')));
  console.log(`rows=${out.length} playouts=${playouts} totalMoves=${totalMoves} ERR=${errs} emptyMoveRuns=${emptyMoves}`);
  if (errs > 0 || playouts === 0 || emptyMoves > 0 || totalMoves === 0) {
    console.log('VACUOUS — refusing to print a signature that measured nothing');
    process.exit(2);
  }
  console.log(crypto.createHash('sha256').update(out.join('\n')).digest('hex'));
}

// ---------------------------------------------------------------- dispatch
const arg = (i, d) => (process.argv[i] === undefined ? d : process.argv[i]);
switch (mode) {
  case 'admission': modeAdmission(); break;
  case 'playouts': modePlayouts(); break;
  case 'hearts': modeHearts(E0); break;
  case 'walls': modeWalls(Number(arg(3, 0))); break;
  case 'gaps': modeGaps(Number(arg(3, 0))); break;
  case 'sig': modeSig(Number(arg(3, 5))); break;
  case 'pairs': modePairs(Number(arg(3, 5))); break;
  case 'mimic': modeMimic(); break;
  case 'seat': modeSeat(); break;
  case 'patch': modePatch(arg(3, null) || (console.error('patch needs a target dir'), process.exit(2))); break;
  case 'lever': modeLever(arg(3, null) || (console.error('lever needs an engine path'), process.exit(2)), Number(arg(4, 0))); break;
  case 'invariance': modeInvariance(arg(3, null) || (console.error('invariance needs a dir'), process.exit(2))); break;
  default:
    console.log(fs.readFileSync(__filename, 'utf8').split('\n').slice(1, 34).join('\n'));
    process.exit(mode ? 2 : 0);
}
