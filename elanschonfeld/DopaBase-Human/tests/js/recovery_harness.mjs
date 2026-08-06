// Harness for the DopaBase session-recovery guard.
//
// Drives the REAL SESSION_RECOVERY_JS (extracted from session_recovery.py by
// the pytest wrapper) through timelines that a browser actually produces, with
// a controllable clock and a mock DOM. The behaviour under test is the one that
// bit a user: a tab left in the background longer than the silence threshold
// must NOT be declared dead the instant it is focused, because browsers freeze
// background tabs and the heartbeat is queued, not lost.
import fs from 'node:fs';

const SOURCE = fs.readFileSync(process.argv[2], 'utf8');

let failures = 0;
const ok = (cond, msg) => {
  if (cond) { console.log('  PASS', msg); }
  else { console.log('  FAIL', msg); failures += 1; }
};

// ------------------------------------------------------------------ harness
function makeWorld() {
  let now = 1_000_000;
  const timers = [];       // {id, fn, period, next, kind}
  let nextId = 1;
  const listeners = {};
  const state = { visibility: 'visible', reloads: 0, banners: [] };

  const element = {
    id: '', style: { cssText: '' }, textContent: '',
    setAttribute() {}, remove() { state.removed = true; },
  };

  const doc = {
    get visibilityState() { return state.visibility; },
    getElementById() { return state.bannerEl || null; },
    createElement() { state.bannerEl = { ...element }; return state.bannerEl; },
    body: { appendChild(el) { state.bannerEl = el; } },
    addEventListener(type, fn) { (listeners[type] ||= []).push(fn); },
  };

  const docEvents = {};
  const win = {
    addEventListener(type, fn) { (listeners[type] ||= []).push(fn); },
    location: { reload() { state.reloads += 1; }, href: 'http://test/app' },
    Bokeh: { documents: [{ on_event(name, fn) { (docEvents[name] ||= []).push(fn); } }] },
  };
  state.serverUp = true;
  state.probes = 0;

  const store = {};
  const sessionStorage = {
    getItem: (k) => (k in store ? store[k] : null),
    setItem: (k, v) => { store[k] = String(v); },
  };

  const api = {
    state,
    now: () => now,
    // Advance the clock, firing due intervals. `visible` controls whether the
    // browser is actually running them: a frozen background tab does not.
    async tick(ms, { deliverBeats = true, runTimers = true } = {}) {
      const target = now + ms;
      while (true) {
        const due = timers
          .filter((t) => t.next <= target)
          .sort((a, b) => a.next - b.next)[0];
        if (!due) break;
        now = due.next;
        due.next = now + due.period;
        if (runTimers) due.fn();
      }
      now = target;
      if (deliverBeats) api.beat();
      // Let the probe's async fetch chain settle on the fake clock.
      for (let i = 0; i < 8; i += 1) await Promise.resolve();
    },
    // The server heartbeat arriving: session_recovery.py stamps this before
    // re-running the installer on every `text` change.
    beat() { win.__dopabaseBeat = now; },
    fire(type, ev = {}) { (listeners[type] || []).slice().forEach((fn) => fn(ev)); },
    hide() { state.visibility = 'hidden'; api.fire('visibilitychange'); },
    show() { state.visibility = 'visible'; api.fire('visibilitychange'); },
    // Drive bokeh's connection_lost with an event shaped like the real one.
    dropSocket(timeout = null) {
      const ev = { timeout, reconnect() {}, attempts: 1 };
      (docEvents['connection_lost'] || []).forEach((fn) => fn(null, ev));
    },
    reconnected() { (docEvents['client_reconnected'] || []).forEach((fn) => fn()); },
  };

  const globals = {
    window: win, document: doc, sessionStorage,
    navigator: { onLine: true, locks: null },
    fetch(_url, _opts) {
      state.probes += 1;
      return state.serverUp
        ? Promise.resolve({ ok: true, status: 200 })
        : Promise.reject(new Error('server down'));
    },
    setInterval(fn, period) {
      timers.push({ id: nextId, fn, period, next: now + period });
      return nextId++;
    },
    setTimeout(fn, delay) {
      timers.push({ id: nextId, fn, period: Infinity, next: now + delay });
      return nextId++;
    },
    clearTimeout(id) {
      const i = timers.findIndex((t) => t.id === id);
      if (i >= 0) timers.splice(i, 1);
    },
    Date: { now: () => now },
  };

  // The guard is a CustomJS body: wrap it so its top-level `return` is legal.
  const run = new Function(...Object.keys(globals), `"use strict";\n${SOURCE}`);
  run(...Object.values(globals));
  win.__dopabaseBeat = now;
  return api;
}

// --------------------------------------------------------------------- tests
async function main() {
console.log('1. beats flowing while visible -> never reloads');
{
  const w = makeWorld();
  for (let i = 0; i < 40; i += 1) await w.tick(15000);   // 10 minutes of healthy beats
  ok(w.state.reloads === 0, `no reload over 10 min of beats (got ${w.state.reloads})`);
}

console.log('2. tab backgrounded 5 min, then focused -> does NOT reload');
{
  const w = makeWorld();
  w.hide();
  // Frozen tab: timers do not run and beats are not delivered.
  await w.tick(300000, { deliverBeats: false, runTimers: false });
  w.show();                                        // focus: silence is 5 min
  ok(w.state.reloads === 0, 'no reload at the moment of focus');
  // The queued beat lands one interval later, as a live socket delivers it.
  await w.tick(15000);
  await w.tick(20000);
  ok(w.state.reloads === 0, `still no reload once beats resume (got ${w.state.reloads})`);
}

console.log('3. genuinely dead session while visible -> DOES reload');
{
  const w = makeWorld();
  // Visible the whole time, timers running, but the server never beats again.
  await w.tick(20000, { deliverBeats: false });
  await w.tick(60000, { deliverBeats: false });
  await w.tick(60000, { deliverBeats: false });
  ok(w.state.reloads === 1, `reloads exactly once on a dead socket (got ${w.state.reloads})`);
}

console.log('4. focused onto a session that is dead -> reloads after the grace window');
{
  const w = makeWorld();
  w.hide();
  await w.tick(300000, { deliverBeats: false, runTimers: false });
  w.show();
  ok(w.state.reloads === 0, 'grace window holds the reload at focus');
  // No beat ever arrives: the session really is gone.
  await w.tick(20000, { deliverBeats: false });
  await w.tick(20000, { deliverBeats: false });
  await w.tick(20000, { deliverBeats: false });
  ok(w.state.reloads === 1, `reloads after grace expires (got ${w.state.reloads})`);
}

console.log('5. brief background flick does not arm anything');
{
  const w = makeWorld();
  w.hide();
  await w.tick(30000, { deliverBeats: false, runTimers: false });
  w.show();
  await w.tick(15000);
  await w.tick(20000);
  ok(w.state.reloads === 0, `no reload after a 30s background (got ${w.state.reloads})`);
}

console.log('6. repeated background/focus cycles never reload a live session');
{
  const w = makeWorld();
  for (let i = 0; i < 6; i += 1) {
    w.hide();
    await w.tick(180000, { deliverBeats: false, runTimers: false });
    w.show();
    await w.tick(15000);
    await w.tick(20000);
  }
  ok(w.state.reloads === 0, `6 cycles of 3 min hidden, no reload (got ${w.state.reloads})`);
}

console.log('7. dropped socket -> bokeh gets its full retry ladder, THEN we reload');
{
  const w = makeWorld();
  w.dropSocket(null);                 // connection_lost, visible tab
  // Bokeh retries at 0/2/4/8/16s. Reloading inside that window throws away a
  // recovery that was about to succeed, which is what a 4s fallback did.
  await w.tick(20000);
  ok(w.state.reloads === 0,
     `no reload while bokeh is still retrying (got ${w.state.reloads})`);
  await w.tick(9000);
  ok(w.state.probes >= 1, `probed the server (${w.state.probes} probes)`);
  ok(w.state.reloads === 1, `reloaded once the server answered (got ${w.state.reloads})`);
}

console.log('8. dropped socket, server DOWN -> waits, never reloads blindly');
{
  const w = makeWorld();
  w.state.serverUp = false;
  w.dropSocket(null);
  await w.tick(26000);                // clear the reconnect grace first
  for (let i = 0; i < 15; i += 1) await w.tick(2000);
  ok(w.state.probes >= 3, `kept probing while down (${w.state.probes} probes)`);
  ok(w.state.reloads === 0, `never reloaded onto a dead server (got ${w.state.reloads})`);
  w.state.serverUp = true;            // server comes back
  await w.tick(2500);
  ok(w.state.reloads === 1, `reloaded once the server returned (got ${w.state.reloads})`);
}

console.log('9. dropped socket while HIDDEN -> silent, no reload until visible');
{
  const w = makeWorld();
  w.hide();
  w.dropSocket(null);
  for (let i = 0; i < 10; i += 1) await w.tick(2000, { deliverBeats: false, runTimers: false });
  ok(w.state.reloads === 0, `hidden tab not reloaded (got ${w.state.reloads})`);
  ok(w.state.banners.length === 0, 'no banner while hidden');
}

console.log('10. reconnect arriving during the probe window cancels the reload');
{
  const w = makeWorld();
  w.dropSocket(null);
  await w.tick(2000);
  w.reconnected();
  for (let i = 0; i < 8; i += 1) await w.tick(2000);
  ok(w.state.reloads === 0, `no reload after a real reconnect (got ${w.state.reloads})`);
}

console.log(failures === 0 ? '\nALL PASS' : `\n${failures} FAILURE(S)`);
process.exit(failures === 0 ? 0 : 1);
}

main();
