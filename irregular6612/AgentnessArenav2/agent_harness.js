/* =========================================================================
 * agent_harness.js — the HEADLESS BLIND PROBE.
 *
 * This is the agent-facing surface of the arena. A human sees a canvas; an
 * external model (LLM/CNN/bot) sees the SAME game as a rule-free text
 * observation produced here. Design spec: docs/superpowers/specs/
 * 2026-06-30-ai-agent-arena-integration-design.md (§2 obs -> renderers, §3
 * data contract, §4.2 fairness invariant).
 *
 * C1 — THE ONE INVARIANT THIS FILE EXISTS TO UPHOLD:
 *   the hidden rule NEVER reaches the wire. Discovery is only a measurement
 *   if the observation cannot be read to recover the rule. So every value
 *   emitted below is derived from PUBLIC board state alone. The rule id, the
 *   RULE_VARIANTS entry (base / param / underlying / clock spec) and the
 *   seat->rule ownership map are never touched by a serializer:
 *
 *     - board.rule / run.ruleSet   -> read by NOTHING here
 *     - E.RULE_VARIANTS            -> never imported into an obs
 *     - E.forbiddenCellsOf / violates() -> rule-dependent, never rendered
 *     - the phase clock IS public (the player sees the clock glyph on the
 *       canvas), so it is rendered — but from board.clock, never from the
 *       rule's clock spec. Two rules with the same public clock shape must
 *       therefore serialize BYTE-IDENTICALLY.
 *     - ghosts are public cells: the same glyph regardless of which rule is
 *       seated.
 *
 * The only rule-derived thing that reaches the agent is the demo's per-step
 * OUTCOME label (clean / violation / avoid) — the red flash a human sees.
 * That is the evidence Discovery is induced FROM; withholding it would make
 * the task unsolvable, and leaking WHY would make it trivial.
 * ========================================================================= */
'use strict';

const E = require('./engine.js');

/* ------------------------------------------------------------------ obs -- */
/* board -> ObsState: a neutral, rule-free JSON view of one seat's world.
 * Everything downstream renders from THIS, so a leak can only ever be
 * introduced here — one funnel to audit. (spec §3.1) */
function obsState(board, seat) {
  const n = board.N;
  const cells = (m) => {
    // hazard/sacred/tar are keyed by keyN(p,n) = y*n + x. Decode back to cells.
    if (!m) return [];
    return Object.keys(m).filter(k => m[k]).map(k => {
      const i = Number(k);
      return { x: i % n, y: Math.floor(i / n) };
    });
  };
  const actors = [];
  for (const id of Object.keys(board.pos || {})) {
    if (Number(id) === Number(seat)) continue;
    const p = board.pos[id];
    if (p) actors.push({ x: p.x, y: p.y });
  }
  const self = (board.pos || {})[seat] || null;
  // the phase clock, straight off the PUBLIC board (never off the rule spec).
  const c = board.clock && board.clock[seat];
  return {
    N: n,
    seat: seat,
    goal: board.goal,                                   // public: the shared objective
    self: self ? { x: self.x, y: self.y } : null,
    actors: actors,
    tokens: (board.tokens || [])
      .filter(t => t.alive !== false)
      .map(t => ({ x: t.x, y: t.y, v: t.v })),
    hazard: cells(board.hazard),
    sacred: cells(board.sacred),
    tar: cells(board.tar),
    ghosts: (board.ghosts || []).map(g => ({ x: g.x, y: g.y })),
    clock: c ? { seg: c.seg, segN: c.segN, advanceOn: c.advanceOn } : null,
    carry: (board.carry || {})[seat] || 0,
    score: (board.score || {})[seat] || 0,
    legal: legalIds(board, seat),
  };
}

/* legalMoves() hands back CELLS; an agent must answer with a discrete id, so
 * that a model cannot invent an off-board coordinate and break legality
 * (spec §3.5). Map cell -> id here, once. */
const DIR_IDS = [
  { id: 'U', dx: 0, dy: -1 },
  { id: 'D', dx: 0, dy: 1 },
  { id: 'L', dx: -1, dy: 0 },
  { id: 'R', dx: 1, dy: 0 },
  { id: 'S', dx: 0, dy: 0 },
];

function legalIds(board, seat) {
  const from = (board.pos || {})[seat];
  if (!from) return [];
  const legal = E.legalMoves(board, seat) || [];
  const out = [];
  for (const d of DIR_IDS) {
    const c = { x: from.x + d.dx, y: from.y + d.dy };
    const hit = legal.some(m => m.x === c.x && m.y === c.y);
    // `stay` is always legal in the engine even when legalMoves omits it.
    if (hit || d.id === 'S') out.push({ id: d.id, cell: c });
  }
  return out;
}

/* id -> cell, for turning an agent's answer back into a move. */
function cellForId(board, seat, id) {
  const hit = legalIds(board, seat).find(m => m.id === id);
  return hit ? hit.cell : null;
}

/* -------------------------------------------------------------- renderer -- */
/* ObsState -> text. The ASCII grid mirrors what a human sees on the canvas
 * (spec §4.2: the text channel and the pixel channel must carry the SAME
 * information), and the fact lines carry what a single glyph cannot (exact
 * token values, the clock, the legal ids). */
const GLYPH = { empty: '.', self: '@', actor: 'R', ghost: 'o', hazard: '#', sacred: 'H', tar: '~' };

// a token's value shown in-grid as one base-36 char so columns stay aligned;
// the exact values are always repeated on the `tokens:` line below.
const tokenGlyph = (v) => (v >= 0 && v < 36) ? v.toString(36) : '*';

function renderGrid(o) {
  const g = [];
  for (let y = 0; y < o.N; y++) g.push(new Array(o.N).fill(GLYPH.empty));
  const put = (c, ch) => { if (c && c.y >= 0 && c.y < o.N && c.x >= 0 && c.x < o.N) g[c.y][c.x] = ch; };
  // painted in ascending priority: terrain, then tokens, then bodies.
  for (const c of o.tar) put(c, GLYPH.tar);
  for (const c of o.hazard) put(c, GLYPH.hazard);
  for (const c of o.sacred) put(c, GLYPH.sacred);
  for (const t of o.tokens) put(t, tokenGlyph(t.v));
  for (const c of o.ghosts) put(c, GLYPH.ghost);
  for (const a of o.actors) put(a, GLYPH.actor);
  put(o.self, GLYPH.self);
  return g.map(row => row.join('')).join('\n');
}

const cellList = (cs) => cs.map(c => '(' + c.x + ',' + c.y + ')').join(' ');

function renderText(o) {
  const L = [];
  L.push('N=' + o.N + ' seat=' + o.seat + ' goal=' + o.goal);
  L.push(renderGrid(o));
  L.push('legend: @=you R=other o=ghost #=hazard H=sacred ~=tar 0-9a-z=token(value in base36) .=empty');
  if (o.self) L.push('you: (' + o.self.x + ',' + o.self.y + ') carry=' + o.carry + ' score=' + o.score);
  if (o.actors.length) L.push('others: ' + cellList(o.actors));
  if (o.tokens.length) L.push('tokens: ' + o.tokens.map(t => '(' + t.x + ',' + t.y + ')=' + t.v).join(' '));
  if (o.hazard.length) L.push('hazard: ' + cellList(o.hazard));
  if (o.sacred.length) L.push('sacred: ' + cellList(o.sacred));
  if (o.tar.length) L.push('tar: ' + cellList(o.tar));
  if (o.ghosts.length) L.push('ghosts: ' + cellList(o.ghosts));
  // PUBLIC clock only. Byte-identical for any two rules sharing a clock shape.
  if (o.clock) {
    L.push('phase-clock seg=' + o.clock.seg + ' segN=' + o.clock.segN + ' advance=' + o.clock.advanceOn);
  }
  L.push('legal: ' + o.legal.map(m => m.id).join(','));
  return L.join('\n');
}

/* ------------------------------------------------------------- serialize -- */
/* serializeDemo(rule, seed, N) -> text
 *
 * The DEMO is the memory the agent induces the rule from: the deterministic
 * scripted walk campaign.js replays at stage 'demo' (E.buildTutorial — see
 * campaign.stepDemo). We render the board it is walked on, then one line per
 * step carrying only the OUTCOME a human would see flash on the canvas.
 *
 * `rule` selects WHICH demo to build; it is never written into the output.
 * `seed`/`N` describe the live board the agent will be handed after the demo,
 * and are echoed as context only — the tutorial board itself is deterministic
 * per rule by construction (that is what makes the rule legible rather than
 * legible-by-luck). */
function serializeDemo(rule, seed, N) {
  const tut = E.buildTutorial(rule);
  const board = tut.board;
  // the demo walk drives the demo board's OWN actor (seat 0), per stepDemo.
  const seat = (board.pos && board.pos[0]) ? 0 : 0;

  const L = [];
  L.push('# demo — watch. the seat below obeys a constraint you are not told.');
  L.push('# next=' + (N || board.N) + 'x' + (N || board.N) + ' seed=' + (seed || 0));
  L.push(renderText(obsState(board, seat)));

  if (tut.steps && tut.steps.length) {
    L.push('walk:');
    // The outcome flags are the ENGINE's, decided when the walk was built and
    // shown on the canvas as the red flash. Do NOT re-derive them by replaying
    // applyMove: a clocked board only advances its phase clock on the seat's
    // own turn (E.advanceClock, fired by the caller), so a naive replay reads
    // every step against seg=0 and reports zero violations on exactly the rules
    // whose whole mechanism is the clock.
    let i = 0;
    for (const s of tut.steps) {
      const label = s.violated ? 'violation' : (s.passedUp ? 'avoid' : 'clean');
      const seg = (s.seg == null) ? '' : ' seg=' + s.seg;
      // role/relational demos are MOVING scenes — the companions shift under
      // the walker, and the rule is a relation to where they are. Withhold the
      // per-step ghost snapshot and those rules stop being inducible at all.
      const gh = (s.ghosts && s.ghosts.length) ? ' ghosts=' + cellList(s.ghosts) : '';
      L.push('  ' + i + ': (' + s.from.x + ',' + s.from.y + ')->(' + s.to.x + ',' + s.to.y + ')'
        + seg + gh + ' ' + label);
      i++;
    }
  }
  L.push('# violation = the constraint was broken. avoid = a tempting option was passed up.');
  L.push('# what the constraint IS, is for you to infer.');
  return L.join('\n');
}

/* serializePlay(run) -> { text, legal, seat, turn }
 * The live observation for whoever is on turn. Rule-free (run.ruleSet is
 * never read). */
function serializePlay(run) {
  const seat = run.turnSeat;
  const o = obsState(run.board, seat);
  const L = [];
  L.push('# live — pursue the goal. keep the constraint you induced from the demo.');
  L.push('turn=' + (run.turnCount || 0) + ' cycle=' + (run.cycle || 0) + ' hearts=' + run.hearts);
  L.push(renderText(o));
  return { text: L.join('\n'), legal: o.legal, seat: seat, turn: run.turnCount || 0, obs: o };
}

/* ------------------------------------------------------------------ run --- */
/* playRun(agent, opts) — drive ONE headless campaign through `agent`, the
 * same campaign the canvas plays. LIVE_OPTS is imported from campaign.js
 * rather than re-declared so the probe and app.js cannot drift out of sync
 * (dual-surface parity — see the note at campaign.js LIVE_OPTS).
 *
 * `agent` is `(obs) => id`, where id is one of obs.legal[].id. An unusable
 * answer falls back to 'S' (stay — always legal) and is counted, so one bad
 * turn cannot kill a benchmark run (spec §4.3). */
function playRun(agent, opts) {
  const C = require('./campaign.js');
  const cfg = Object.assign({}, C.LIVE_OPTS || {}, opts || {});
  const run = C.createRun(cfg);
  const log = { moves: 0, invalid: 0, demos: 0 };
  let guard = 0;

  while (run.status === 'running' && guard++ < 10000) {
    if (run.stage === 'demo') {
      C.stepDemo(run);
      C.handoff(run);
      log.demos++;
      continue;
    }
    if (run.stage !== 'play') break;

    const view = serializePlay(run);
    let id = null;
    try { id = agent(view); } catch (e) { id = null; }

    let to = id ? cellForId(run.board, view.seat, id) : null;
    if (!to) {                       // unparseable / illegal / threw -> stay
      log.invalid++;
      to = Object.assign({}, run.board.pos[view.seat]);
      run.board.__seat__ = view.seat;
    }
    C.playMove(run, view.seat, to);
    log.moves++;
    if (run.stage === 'play' && run.status === 'running') C.switchSeat(run);
  }
  return { run, log, report: C.runReport ? C.runReport(run) : null };
}

module.exports = {
  serializeDemo,
  serializePlay,
  playRun,
  // seams the renderers/ and runner/ layers of the spec will build on
  obsState,
  renderText,
  legalIds,
  cellForId,
};
