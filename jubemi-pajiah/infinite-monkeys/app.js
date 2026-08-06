/* Infinite Monkeys dashboard.
   Plain JS on purpose: no build step, no dependencies, nothing to rot while
   this page sits running for years. */

'use strict';

const STATE_POLL_MS = 1000;
const RECORDS_POLL_MS = 15000;
const TICKER_KEEP = 700;

/* Milliseconds per character.
   fast: the simulator captures 500 characters every 5s, so 10ms plays them at
         exactly the rate they arrive -- the stream stays live.
   slow: ~5 letters a second, each one animating in. Characters then arrive far
         faster than they play, so the backlog is trimmed (see backlogCap)
         rather than drifting minutes behind what the machine is doing. */
const SPEEDS = { fast: 10, slow: 190 };
const SPEED_KEY = 'monkey.ticker-speed';

let info = null;      // /api/info, fetched once
let state = null;     // latest /api/state
let records = [];     // latest /api/records
let stateFetchedAt = 0;

const $ = (id) => document.getElementById(id);
const icon = (name) => `<svg class="ico"><use href="#i-${name}"/></svg>`;

/* --- formatting --------------------------------------------------------- */

const SUPER = { '0': '⁰', '1': '¹', '2': '²', '3': '³', '4': '⁴',
                '5': '⁵', '6': '⁶', '7': '⁷', '8': '⁸', '9': '⁹',
                '+': '', '-': '⁻' };

function sci(n) {
  if (!isFinite(n)) return '∞';
  if (n < 1e6) return Math.round(n).toLocaleString('en-US');
  const exp = Math.floor(Math.log10(n));
  const mant = (n / Math.pow(10, exp)).toFixed(2);
  const sup = String(exp).split('').map((c) => SUPER[c] ?? c).join('');
  return `${mant} × 10${sup}`;
}

/* Compact for the small stat tiles: 4.2B rather than 4,231,880,000. */
function compact(n) {
  if (!isFinite(n)) return '—';
  if (n >= 1e12) return (n / 1e12).toFixed(1) + 'T';
  if (n >= 1e9) return (n / 1e9).toFixed(1) + 'B';
  if (n >= 1e6) return (n / 1e6).toFixed(1) + 'M';
  if (n >= 1e3) return (n / 1e3).toFixed(1) + 'K';
  return Math.round(n).toLocaleString('en-US');
}

const int = (n) => (isFinite(n) ? Math.round(n).toLocaleString('en-US') : '—');

/* Spoken scale: "503.9 billion" rather than "503.9B". */
function bigWords(n) {
  if (!isFinite(n)) return '—';
  for (const [div, unit] of [[1e12, 'trillion'], [1e9, 'billion'],
                             [1e6, 'million'], [1e3, 'thousand']]) {
    if (n >= div) return `${(n / div).toFixed(1)} ${unit}`;
  }
  return int(n);
}

/* Big clock: 3y 142d 04:12:56 */
function clock(seconds) {
  if (!isFinite(seconds) || seconds < 0) return '—';
  const pad = (n) => String(Math.floor(n)).padStart(2, '0');
  const years = Math.floor(seconds / 31557600);
  let rest = seconds - years * 31557600;
  const days = Math.floor(rest / 86400);
  rest -= days * 86400;
  const hms = `${pad(rest / 3600)}:${pad((rest % 3600) / 60)}:${pad(rest % 60)}`;
  if (years > 0) return `${years}y ${days}d ${hms}`;
  if (days > 0) return `${days}d ${hms}`;
  return hms;
}

/* Human span, comfortable from "under a second" to "30 million years". */
function span(seconds) {
  if (seconds === null || seconds === undefined) return 'unknown';
  if (!isFinite(seconds)) return 'never';
  if (seconds <= 0) return 'any moment';
  if (seconds < 1) return 'under a second';
  if (seconds < 90) {
    return `${seconds < 10 ? seconds.toFixed(1) : Math.round(seconds)} sec`;
  }
  if (seconds < 5400) return `${Math.round(seconds / 60)} min`;
  if (seconds < 172800) return `${Math.round(seconds / 3600)} hours`;
  const days = seconds / 86400;
  if (days < 60) return `${days.toFixed(days < 10 ? 1 : 0)} days`;
  // Switch to years at one year -- "23 months" reads worse than "1.9 years".
  if (days < 365) return `${Math.round(days / 30.44)} months`;
  const years = days / 365.25;
  const scale = [
    [1e3, 1, 'years'], [1e6, 1e3, 'k years'],
    [1e9, 1e6, 'M years'], [1e12, 1e9, 'B years'],
    [1e15, 1e12, 'T years'],
  ];
  for (const [limit, div, unit] of scale) {
    if (years < limit) {
      const v = years / div;
      return `${v < 10 ? v.toFixed(1) : Math.round(v).toLocaleString('en-US')} ${unit}`;
    }
  }
  return `${sci(years)} years`;
}

function when(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  if (isNaN(d)) return '—';
  return d.toLocaleString(undefined, {
    year: 'numeric', month: 'short', day: 'numeric',
    hour: '2-digit', minute: '2-digit',
  });
}

const caps = (s) => s.toUpperCase();
const quoted = (s) => `"${caps(s)}"`;

/* --- friendly wording ---------------------------------------------------
   Spelled-out, rounded numbers for the next-unlock card. Digits there read
   like a countdown -- as though the machine were closing in on something.
   It isn't: the draws are independent, so the wait from right now is the same
   as it was an hour ago. Words and hedges keep that honest. */

const ONES = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven',
  'eight', 'nine', 'ten', 'eleven', 'twelve', 'thirteen', 'fourteen',
  'fifteen', 'sixteen', 'seventeen', 'eighteen', 'nineteen'];
const TENS = ['', '', 'twenty', 'thirty', 'forty', 'fifty', 'sixty',
  'seventy', 'eighty', 'ninety'];

function numWords(n) {
  n = Math.round(n);
  if (n < 0) return String(n);
  if (n < 20) return ONES[n];
  if (n < 100) {
    const rest = n % 10;
    return TENS[Math.floor(n / 10)] + (rest ? '-' + ONES[rest] : '');
  }
  if (n < 1000) {
    const rest = n % 100;
    return ONES[Math.floor(n / 100)] + ' hundred' +
      (rest ? ' ' + numWords(rest) : '');
  }
  return n.toLocaleString('en-US');
}

/* Round to something a person would actually say. */
function nice(v) {
  if (v < 10) return Math.max(1, Math.round(v));
  if (v < 100) return Math.round(v / 5) * 5;
  return Math.round(v / 10) * 10;
}

function friendlyCount(n) {
  if (!isFinite(n) || n < 1) return 'a handful of';
  if (n < 1000) return 'about ' + numWords(nice(n));
  if (n < 1e6) {
    const k = n / 1000;
    if (k >= 400 && k <= 650) return 'about half a million';
    return 'about ' + numWords(nice(k)) + ' thousand';
  }
  if (n < 1e9) {
    const m = n / 1e6;
    return m < 1.5 ? 'about a million' : 'about ' + numWords(nice(m)) + ' million';
  }
  return 'about ' + numWords(nice(n / 1e9)) + ' billion';
}

const PLURAL = (n, word) => `${numWords(n)} ${word}${n === 1 ? '' : 's'}`;

function friendlyWait(seconds) {
  if (seconds === null || seconds === undefined || !isFinite(seconds)) {
    return null;
  }
  if (seconds < 50) return 'any moment';
  if (seconds < 100) return 'a minute or so';

  /* Each unit carries its own rollover point, so nothing reads as
     "twenty-five hours" when it plainly means a day. */
  const units = [
    [60, 90, 'minute'], [3600, 24, 'hour'],
    [86400, 60, 'day'], [2629800, 18, 'month'],
  ];
  for (const [secs, limit, word] of units) {
    const v = seconds / secs;
    if (v < limit) return PLURAL(nice(v), word);
  }

  /* Years run all the way out to millions, so scale past them. */
  const years = seconds / 31557600;
  for (const [div, label] of [[1e9, 'billion'], [1e6, 'million'], [1e3, 'thousand']]) {
    if (years >= div) return `${numWords(nice(years / div))} ${label} years`;
  }
  return PLURAL(nice(years), 'year');
}

/* --- the live ticker ---------------------------------------------------- */

const ticker = { queue: [], run: 0, last: '', speed: 'fast', timer: null,
                 caret: null, written: 0 };

/* Never hold more than ~8 seconds of playback. Keeps the stream honest: on
   slow, and after a tab has been backgrounded, stale characters are dropped
   instead of fast-forwarded through. */
const backlogCap = () => Math.round(8000 / SPEEDS[ticker.speed]);

function enqueueSample(sample) {
  /* The same sample is served for ~5s between flushes; only take it once. */
  if (!sample || sample === ticker.last) return;
  ticker.last = sample;
  for (const ch of sample) ticker.queue.push(ch);

  const cap = backlogCap();
  if (ticker.queue.length > cap) {
    ticker.queue.splice(0, ticker.queue.length - cap);
  }
}

function setSpeed(next) {
  if (!SPEEDS[next]) next = 'fast';
  ticker.speed = next;
  try { localStorage.setItem(SPEED_KEY, next); } catch (err) { /* private mode */ }

  if (ticker.timer) clearInterval(ticker.timer);
  ticker.timer = setInterval(tickerStep, SPEEDS[next]);

  /* Per-character entrance animation only on slow: at 100 chars/sec it would
     be 100 concurrent animations and invisible anyway. */
  const el = $('ticker');
  if (el) el.classList.toggle('slow', next === 'slow');

  /* Switching to slow with a fast backlog queued would race through hundreds
     of stale characters before settling. Trim to the new cap immediately. */
  const cap = backlogCap();
  if (ticker.queue.length > cap) {
    ticker.queue.splice(0, ticker.queue.length - cap);
  }

  for (const btn of document.querySelectorAll('.speed-btn')) {
    const on = btn.dataset.speed === next;
    btn.classList.toggle('on', on);
    btn.setAttribute('aria-pressed', String(on));
  }
}

function initSpeedControl() {
  let saved = 'fast';
  try { saved = localStorage.getItem(SPEED_KEY) || 'fast'; } catch (err) { /* ignore */ }
  for (const btn of document.querySelectorAll('.speed-btn')) {
    btn.addEventListener('click', () => setSpeed(btn.dataset.speed));
  }
  setSpeed(saved);
}

/* A blinking caret that always trails the newest character. Kept as a single
   node and moved with appendChild rather than recreated each step. */
function caretNode() {
  if (!ticker.caret) {
    ticker.caret = document.createElement('span');
    ticker.caret.className = 'caret';
    ticker.caret.setAttribute('aria-hidden', 'true');
  }
  return ticker.caret;
}

function tickerStep() {
  const el = $('ticker');
  if (!el || !info || !ticker.queue.length) return;

  /* Browsers clamp timers well above the 10ms fast mode asks for, so a single
     character per tick lets fast fall behind the incoming stream. When a
     backlog builds, emit several at once to stay live. Slow is always exactly
     one -- being able to watch each letter land is the whole point. */
  const perTick = ticker.speed === 'fast'
    ? Math.min(6, Math.max(1, Math.ceil(ticker.queue.length / 120)))
    : 1;

  for (let i = 0; i < perTick && ticker.queue.length; i++) emitChar(el);
}

function emitChar(el) {
  const ch = ticker.queue.shift();
  const target = info.target;

  /* Replay the same rule the simulator uses, so highlighting is truthful. */
  if (ticker.run >= target.length) ticker.run = 0;
  if (ch === target[ticker.run]) ticker.run++;
  else if (ch === target[0]) ticker.run = 1;
  else ticker.run = 0;

  /* Tiers tuned to how often each actually happens at ~100 chars/sec:
     a single R lands ~4x a second, "RO" every ~7s, "ROM" every ~3 minutes. */
  const cell = document.createElement('span');
  cell.className = 'ch' + (ticker.run >= 3 ? ' blaze'
    : ticker.run >= 2 ? ' hot' : ticker.run >= 1 ? ' hit' : '');
  cell.textContent = ch === ' ' ? ' ' : caps(ch);
  el.appendChild(cell);
  el.appendChild(caretNode());   // moves the existing caret to the end
  ticker.written++;

  /* Never drop the caret -- it lives at the end, but guard anyway so an empty
     ticker cannot delete it. */
  while (el.childElementCount > TICKER_KEEP + 1
         && el.firstChild !== ticker.caret) {
    el.removeChild(el.firstChild);
  }

  $('stream-buffer').textContent = quoted(target.slice(0, ticker.run));
}

/* --- board -------------------------------------------------------------- */

function buildBoard(target) {
  const box = $('board');
  box.innerHTML = '';
  for (const ch of target) {
    const tile = document.createElement('div');
    tile.className = 'tile' + (ch === ' ' ? ' space' : '');
    /* A space is an actual gap marked by a rule, not a substitute glyph. */
    tile.textContent = ch === ' ' ? '' : caps(ch);
    box.appendChild(tile);
  }
}

function paintBoard(best) {
  const tiles = $('board').children;
  for (let i = 0; i < tiles.length; i++) {
    tiles[i].classList.toggle('won', i < best);
    tiles[i].classList.toggle('now', i === best);
  }
}

/* The elapsed clock ticks locally between polls so it never looks frozen. */
function tick() {
  if (!state) return;
  const drift = (Date.now() - stateFetchedAt) / 1000;
  $('elapsed').textContent = clock(state.elapsed_seconds + drift);
}

/* --- rendering ---------------------------------------------------------- */

function renderState(s) {
  state = s;
  stateFetchedAt = Date.now();

  const live = s.live && !s.found_at;
  $('status-dot').className = 'dot ' + (live ? 'on' : 'off');
  $('status-text').textContent = s.found_at ? 'it actually happened'
    : live ? 'running' : 'paused';

  $('level-chip-text').textContent = `${s.best_run} / ${s.target_length}`;

  const word = $('unlocked-word');
  word.textContent = s.best_run ? quoted(s.best_text) : 'nothing yet';
  word.classList.toggle('none', !s.best_run);
  $('score-now').textContent = s.best_run;

  paintBoard(s.best_run);
  $('board-fill').style.width = (s.best_run / s.target_length * 100).toFixed(1) + '%';

  tick();
  $('since').innerHTML =
    `since <span class="hi">${when(s.started_at)}</span> · actually working ` +
    `<span class="hi-blue">${(s.uptime_ratio * 100).toFixed(0)}%</span> of that time`;

  $('rate').textContent = compact(s.draws_per_second);
  $('draws').textContent = compact(s.total_draws);

  enqueueSample(s.sample);
  /* The visible stream is one monkey's worth of typing; the machine is doing
     the equivalent of this many at once. Based on the capture rate, not the
     playback rate, so the number does not change when you switch speeds. */
  const perMonkey = s.sample_size / (s.sample_interval_seconds || 5);
  const others = Math.max(0, Math.round(s.draws_per_second / perMonkey) - 1);
  $('sample-note').innerHTML = live && s.draws_per_second > 0
    ? `you're watching <span class="hi-gold">1</span> monkey — ` +
      `<span class="hi-green">${compact(others)}</span> more are typing ` +
      `too fast to see`
    : '<span class="hi-pink">paused</span> — nobody is typing';

  const m = s.next_milestone;
  $('next-text').textContent = quoted(m.text);

  /* Deliberately not "% of the way" -- that implies the wait is being worked
     down. This is letters typed against what the step usually costs, which is
     a different (and true) statement, and it happily goes past 100%. */
  const ratio = m.typed_ratio;
  $('next-bar').style.width = (Math.min(ratio, 1) * 100).toFixed(2) + '%';
  $('next-progress').innerHTML = ratio >= 1
    ? `already typed <span class="hi-pink">${ratio.toFixed(1)}&times;</span> ` +
      `what this step should take — and still nothing`
    : `typed <span class="hi-gold">${Math.round(ratio * 100)}%</span> ` +
      `of what this step should take`;

  const wait = friendlyWait(m.typical_wait_seconds);
  $('next-eta').innerHTML = (s.draws_per_second > 0 && wait)
    ? `should take <span class="hi">${wait}</span> at the pace ` +
      `<span class="hi-green">${friendlyCount(others)}</span> monkeys ` +
      `are setting — give or take everything`
    : '<span class="hi-pink">paused</span> — nobody is typing';

  renderHits(s.recent_hits || []);
  renderRace(s.word_hits || []);

  const sess = s.sessions || {};
  $('footer-sessions').textContent =
    `${int(sess.sessions || 0)} runs · ${int(sess.unclean_stops || 0)} unclean stops`;

  renderLadder();
}

function renderHits(hits) {
  const box = $('hits-list');
  if (!hits.length) {
    box.innerHTML = '<p class="hits-empty">nothing reached yet</p>';
    return;
  }
  box.innerHTML = '';
  hits.forEach((h, i) => {
    const row = document.createElement('div');
    row.className = 'hit-row' + (i ? ' older' : '');
    row.innerHTML =
      `<span class="hit-word">${quoted(h.text)}</span>` +
      `<span class="hit-count">${int(h.count)}&times;</span>`;
    box.appendChild(row);
  });
}

function renderRace(words) {
  /* Looked up by name, not by array order, so left/right always match the
     Timeyin | Jubemi boxes above regardless of how the API orders them. */
  const find = (name) =>
    words.find((w) => w.word.trim() === name) || { count: 0 };
  const tim = find('timeyin');
  const jub = find('anthony');   // Jubemi's middle name -- also seven letters

  const total = tim.count + jub.count;

  /* With no sightings yet the bar is empty and neutral. Splitting it 50/50
     would be drawing a result nobody has earned. */
  $('race-track').classList.toggle('empty', total === 0);

  if (!total) {
    $('race-fill').style.width = '0%';
    $('race-a').textContent = '0';
    $('race-b').textContent = '0';
    $('race-verdict').innerHTML = 'Neither name has turned up yet.';
    return;
  }

  const share = tim.count / total;
  const pct = Math.round(share * 100);
  $('race-fill').style.width = (share * 100).toFixed(1) + '%';
  $('race-a').textContent = `${int(tim.count)} · ${pct}%`;
  $('race-b').textContent = `${100 - pct}% · ${int(jub.count)}`;

  /* Who is up right now. "Anthony" is the counted word, but the person is
     Jubemi -- name the brother, not the string. */
  const ahead = tim.count === jub.count ? null
    : tim.count > jub.count
      ? { name: 'Timeyin', cls: 'hi-pink' }
      : { name: 'Jubemi', cls: 'hi-green' };

  $('race-verdict').innerHTML = ahead
    ? `<span class="${ahead.cls}">${ahead.name}</span> is winning a race ` +
      `neither of them entered, judged by a machine that cannot spell.`
    : `Dead level — so they are both winning, and both losing, ` +
      `depending on your mood.`;
}

/* "took two hours and 503.9 billion letters" for the most recent unlock. */
function renderLatest() {
  const el = $('latest-stat');
  if (!el || !records.length) return;
  const newest = records[records.length - 1];
  el.innerHTML =
    `newest unlock <span class="hi-green">${quoted(newest.text)}</span> — took ` +
    `<span class="hi">${friendlyWait(newest.compute_seconds_at)}</span> and ` +
    `<span class="hi-gold">${bigWords(newest.draws_at)}</span> letters`;
}

function renderLadder() {
  if (!info || !state) return;
  const box = $('ladder');
  const byLength = new Map(records.map((r) => [r.run_length, r]));
  const r = state.draws_per_second;

  box.innerHTML = '';
  for (const row of info.expectations) {
    const hit = byLength.get(row.length);
    const isNow = !hit && row.length === state.best_run + 1;
    const status = hit ? 'done' : isNow ? 'now' : 'locked';

    const step = document.createElement('div');
    step.className = 'step ' + status;
    step.innerHTML = `
      <div class="badge">${
        hit ? icon('check') : isNow ? icon('target') : icon('lock')}</div>
      <div class="step-word" title="${quoted(row.text)}">${quoted(row.text)}</div>
      <div class="step-times">
        <span class="pill" title="predicted at the current speed">${
          r > 0 ? span(row.expected_draws / r) : '—'}</span>
        <span class="pill ${hit ? 'actual' : 'never'}" title="${
          hit ? 'reached ' + when(hit.achieved_at) : 'not reached'}">${
          hit ? span(hit.compute_seconds_at) : 'never'}</span>
      </div>`;
    box.appendChild(step);
  }
}

function offline(message) {
  $('status-dot').className = 'dot off';
  $('status-text').textContent = message;
}

/* --- polling ------------------------------------------------------------ */

/* Data comes from source.js, which talks to either the FastAPI backend or
   Supabase directly depending on how the page was deployed. */

async function pollState() {
  try {
    renderState(await MonkeySource.state());
  } catch (err) {
    offline('cannot reach the data source');
  }
}

async function pollRecords() {
  try {
    records = (await MonkeySource.records()).records;
    renderLatest();
    renderLadder();
  } catch (err) {
    /* keep whatever is on screen */
  }
}

async function start() {
  try {
    info = await MonkeySource.info();
  } catch (err) {
    offline('cannot reach the data source');
    return;
  }

  buildBoard(info.target);
  initSpeedControl();
  $('about-target').textContent = quoted(info.target);
  $('about-expected').textContent =
    sci(info.expectations[info.expectations.length - 1].expected_draws);
  document.title = `Infinite Monkeys — typing ${quoted(info.target)}`;

  await pollRecords();
  await pollState();

  setInterval(pollState, STATE_POLL_MS);
  setInterval(pollRecords, RECORDS_POLL_MS);
  setInterval(tick, 250);
  /* The ticker's own interval is owned by setSpeed(). */
}

start();
