// Harness for the DopaBase Human "nearest 50 cells" lens jscallback.
// Mocks Bokeh + Plotly + enough DOM to drive real gesture sequences, then
// asserts on observable behaviour (restyle counts, popup, pin state).
import fs from 'node:fs';

// The lens source is extracted from callbacks.py by the pytest wrapper and
// passed in as argv[2], so this harness can never drift from the app.
const LENS = fs.readFileSync(process.argv[2], 'utf8');

let failures = 0;
const ok = (cond, msg) => {
  if (cond) { console.log('  PASS', msg); }
  else { console.log('  FAIL', msg); failures += 1; }
};
const eq = (a, b, msg) => ok(a === b, `${msg} (got ${JSON.stringify(a)}, want ${JSON.stringify(b)})`);

// ---------------------------------------------------------------- mock DOM
function makeNode(tag = 'div') {
  const node = {
    tagName: tag,
    style: { cssText: '', position: '' },
    children: [],
    parent: null,
    isConnected: true,
    classList: { _s: new Set(), contains(c) { return this._s.has(c); }, add(c) { this._s.add(c); } },
    innerHTML: '',
    textContent: '',
    _listeners: {},
    setAttribute() {},
    appendChild(c) { c.parent = node; node.children.push(c); return c; },
    remove() {
      if (node.parent) node.parent.children = node.parent.children.filter((c) => c !== node);
      node.parent = null;
      node.isConnected = false;
    },
    addEventListener(type, fn) { (node._listeners[type] ||= []).push(fn); },
    removeEventListener(type, fn) {
      node._listeners[type] = (node._listeners[type] || []).filter((f) => f !== fn);
    },
    dispatch(type, ev) { (node._listeners[type] || []).slice().forEach((fn) => fn(ev)); },
    getBoundingClientRect() { return { left: 0, top: 0, right: 800, bottom: 600, width: 800, height: 600 }; },
    querySelector() { return null; },
  };
  return node;
}

function installGlobals() {
  const doc = makeNode('#document');
  doc.createElement = (tag) => makeNode(tag);
  const win = makeNode('#window');
  win.Plotly = null;
  globalThis.document = doc;
  globalThis.window = win;
  globalThis.performance = { _t: 1000, now() { return this._t; } };
  return { doc, win };
}

// ---------------------------------------------------------- mock plotly gd
function makeGraph(n, { is3d = true } = {}) {
  const g = makeNode('div');
  const x = [], y = [], z = [], colors = [], customdata = [];
  // Deterministic pseudo-random cloud (no Math.random: repeatable).
  let s = 12345;
  const rnd = () => { s = (s * 1103515245 + 12345) % 2147483648; return s / 2147483648; };
  const subtypes = ['SOX6_AGTR1', 'CALB1_CALCR', 'SOX6_DDT', 'GAD2_EGFEM1'];
  for (let i = 0; i < n; i += 1) {
    x.push(rnd() * 20 - 10); y.push(rnd() * 20 - 10); z.push(rnd() * 20 - 10);
    colors.push(`#${(i % 7).toString(16).repeat(6)}`);
    customdata.push([`c${i}`, `g${i}`, subtypes[i % subtypes.length]]);
  }
  // A few hidden cells carry NaN coords (mirrors _coords_with_hidden_points).
  for (const i of [3, 17, 99]) { x[i] = NaN; y[i] = NaN; z[i] = NaN; }

  const trace0 = {
    type: is3d ? 'scatter3d' : 'scattergl',
    x, y, mode: 'markers', customdata,
    marker: { size: 2.0, color: colors, opacity: 0.7 },
    hovertemplate: '<b>x</b>%{customdata[0]}<extra></extra>',
  };
  if (is3d) trace0.z = z;
  const overlay = {
    type: is3d ? 'scatter3d' : 'scattergl',
    x: [], y: [], customdata: [], mode: 'markers',
    marker: { size: 2.7, opacity: 1.0, line: { width: 0 }, showscale: false },
    hovertemplate: trace0.hovertemplate, showlegend: false, name: 'Local neighborhood',
  };
  if (is3d) overlay.z = [];

  g.data = [trace0, overlay];
  // gl3d re-applies _fullLayout.scene.camera on every replot, so the lens must
  // commit the live camera before each restyle. Model the scene impl and record
  // the commits so ordering can be asserted.
  const liveCam = { eye: { x: 1.9, y: 0.1, z: -0.1 } };
  const sceneLayout = { domain: { x: [0, 1], y: [0, 1] }, camera: { eye: { x: -1.2, y: 1.2, z: 0.8 } } };
  if (is3d) {
    sceneLayout._scene = {
      getCamera: () => liveCam,
      saveLayout: (layout) => {
        callOrder.push('commit-camera');
        sceneLayout.camera = liveCam;
        if (layout) { layout.scene = layout.scene || {}; layout.scene.camera = liveCam; }
      },
    };
  }
  g.layout = { scene: {} };
  g.__liveCam = liveCam;
  g.__sceneLayout = sceneLayout;
  g._fullLayout = is3d
    ? { scene: sceneLayout, _size: { l: 0, t: 0, w: 800, h: 600 } }
    : { _size: { l: 0, t: 0, w: 800, h: 600 } };
  g._ev = {};
  g.on = (name, fn) => { (g._ev[name] ||= []).push(fn); };
  g.removeListener = (name, fn) => { g._ev[name] = (g._ev[name] || []).filter((f) => f !== fn); };
  g.emit = (name, payload) => (g._ev[name] || []).slice().forEach((fn) => fn(payload));
  return g;
}

const restyles = [];
const callOrder = [];
function installPlotly() {
  restyles.length = 0;
  callOrder.length = 0;
  window.Plotly = {
    restyle(gd, update, traces) {
      restyles.push({ update: JSON.parse(JSON.stringify(update)), traces: traces.slice() });
      callOrder.push('restyle');
      // Apply the mutation the way plotly would, so state stays coherent.
      const ti = traces[0];
      const tr = gd.data[ti];
      for (const [k, v] of Object.entries(update)) {
        const val = Array.isArray(v) ? v[0] : v;
        if (k === 'marker.opacity') { tr.marker.opacity = val; }
        else if (k === 'marker') { tr.marker = val; }
        else { tr[k] = val; }
      }
      // FAITHFUL gl3d MODELLING. Every scatter3d attribute is editType:"calc",
      // so a restyle re-runs doCalcdata and re-renders; glplot.onrender calls
      // Scene.render(), which re-emits the pseudo-click whenever a button is
      // still held near a point. This re-entrancy IS the original freeze, so
      // the harness reproduces it rather than pretending restyle is inert.
      if (gd.__buttonHeldNear !== undefined && gd.__buttonHeldNear !== null) {
        if (restyles.length > 5000) throw new Error('restyle cascade: runaway feedback loop');
        gd.emit('plotly_click', { points: [{ curveNumber: 0, pointNumber: gd.__buttonHeldNear }] });
      }
      return Promise.resolve(gd);
    },
  };
}

// ------------------------------------------------------------- run install
function boot(graph) {
  const view = makeNode('div');
  view.container = graph;
  view.el = makeNode('div');
  view.shadow_el = makeNode('div');
  view.el.appendChild(graph);
  globalThis.Bokeh = { index: { find_one_by_id: () => view } };
  const fn = new Function('source', 'cb_obj', 'cb_data', LENS);
  fn({ id: 'plot1' }, null, null);
  return view;
}

// The lens installs via setTimeout(install, 0). Wait on the CONDITION, not on a
// wall-clock guess, so the suite can never flake under load.
const tick = () => new Promise((r) => setTimeout(r, 0));
const flush = async (pred = null) => {
  const tries = pred ? 500 : 25;
  for (let i = 0; i < tries; i += 1) {
    await tick();
    if (pred && pred()) return;
  }
  if (pred) throw new Error('flush: condition never met');
};

const evt = (path, extra = {}) => ({
  button: 0, clientX: 0, clientY: 0, key: undefined,
  composedPath: () => path, ...extra,
});

const popupOf = (view) => view.shadow_el.children.find((c) => String(c.innerHTML).includes('Nearby HMoE'));

// ================================================================== tests
async function main() {
  // ---------------------------------------------------------------- setup
  const { doc, win } = installGlobals();
  installPlotly();
  const N = 22871;
  const graph = makeGraph(N);
  const view = boot(graph);
  await flush(() => !!graph.__dopabaseLens);

  console.log(`\n[0] install (n=${N}, scatter3d)`);
  ok(!!graph.__dopabaseLens, 'lens installed on graph');
  eq(restyles.length, 0, 'install performs no restyle');
  eq((doc._listeners.click || []).length, 1, 'exactly ONE document click listener');
  eq((doc._listeners.keydown || []).length, 1, 'exactly ONE document keydown listener');
  eq((win._listeners.pointermove || []).length, 0, 'no window pointermove listener at rest');

  // ------------------------------------------- 1. DRAG must not fire lens
  console.log('\n[1] 3D orbit drag (gl3d emits plotly_click on mousedown + every frame)');
  graph.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 500 }] });
  graph.dispatch('pointerdown', evt([graph], { clientX: 100, clientY: 100 }));
  // gl3d fires its pseudo-click the instant the button goes down...
  graph.emit('plotly_click', { points: [{ curveNumber: 0, pointNumber: 500 }] });
  // ...and again on every rendered frame while the button is held.
  for (let f = 0; f < 30; f += 1) {
    win.dispatch('pointermove', evt([graph], { clientX: 100 + f * 6, clientY: 100 + f * 4 }));
    graph.emit('plotly_click', { points: [{ curveNumber: 0, pointNumber: 500 + f }] });
  }
  performance._t += 900;
  win.dispatch('pointerup', evt([graph], { clientX: 280, clientY: 220 }));
  eq(restyles.length, 0, 'drag caused ZERO restyles');
  ok(!popupOf(view), 'drag created no popup');
  eq((win._listeners.pointermove || []).length, 0, 'drag listeners detached on pointerup');

  // -------------------------------------------- 2. real click pins a lens
  console.log('\n[2] genuine click on a point');
  const TARGET = 7777;
  graph.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: TARGET }] });
  graph.dispatch('pointerdown', evt([graph], { clientX: 400, clientY: 300 }));
  graph.emit('plotly_click', { points: [{ curveNumber: 0, pointNumber: TARGET }] });
  performance._t += 90;
  win.dispatch('pointerup', evt([graph], { clientX: 400, clientY: 300 }));

  eq(restyles.length, 2, 'a fresh pin costs exactly 2 restyles (dim + overlay)');
  eq(restyles[0].traces[0], 0, 'first restyle dims trace 0');
  eq(restyles[0].update['marker.opacity'], 0.12, 'trace 0 dimmed to 0.12');
  eq(restyles[1].traces[0], 1, 'second restyle fills the overlay');
  const xs = restyles[1].update.x[0];
  eq(xs.length, 50, 'overlay holds exactly 50 cells');

  // brute-force ground truth
  const bf = [];
  for (let i = 0; i < N; i += 1) {
    const dx = graph.data[0].x[i] - graph.data[0].x[TARGET];
    const dy = graph.data[0].y[i] - graph.data[0].y[TARGET];
    const dz = graph.data[0].z[i] - graph.data[0].z[TARGET];
    const d = dx * dx + dy * dy + dz * dz;
    if (Number.isFinite(d)) bf.push([d, i]);
  }
  bf.sort((a, b) => a[0] - b[0]);
  const want = bf.slice(0, 50).map((r) => r[1]);
  const gotX = restyles[1].update.x[0];
  const wantX = want.map((i) => graph.data[0].x[i]);
  eq(JSON.stringify(gotX), JSON.stringify(wantX), 'top-50 matches a brute-force sort exactly');
  eq(want[0], TARGET, 'the clicked cell is its own nearest neighbour');
  const pickedIdx = gotX.map((v) => graph.data[0].x.indexOf(v));
  ok(gotX.every((v) => Number.isFinite(v)), 'lens emitted no NaN coords');
  ok(restyles[1].update.customdata[0].every((r) => Array.isArray(r)),
     'every overlay row has real customdata (hidden cells would be undefined)');
  ok(!pickedIdx.includes(3) && !pickedIdx.includes(17) && !pickedIdx.includes(99),
     'the lens itself skipped the NaN (hidden) cells');
  eq(restyles[1].update.customdata[0].length, 50, 'overlay carries per-cell customdata');
  ok(!!popupOf(view), 'popup rendered');
  ok(popupOf(view).innerHTML.includes('50 cells'), 'popup reports 50 cells');

  // ----------------------------------- 3. moving the lens is cheap (1 restyle)
  console.log('\n[3] re-click on a different cell');
  restyles.length = 0;
  graph.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 100 }] });
  graph.dispatch('pointerdown', evt([graph], { clientX: 410, clientY: 305 }));
  performance._t += 60;
  win.dispatch('pointerup', evt([graph], { clientX: 410, clientY: 305 }));
  eq(restyles.length, 1, 'moving the lens costs ONE restyle (trace 0 already dim)');
  eq(restyles[0].traces[0], 1, 'that restyle only touches the overlay');
  eq(view.shadow_el.children.filter((c) => String(c.innerHTML).includes('Nearby HMoE')).length, 1,
     'exactly one popup (old one removed)');

  // ------------------------------- 4. clicking the SAME cell is a no-op
  console.log('\n[4] re-click the pinned cell');
  restyles.length = 0;
  graph.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 100 }] });
  graph.dispatch('pointerdown', evt([graph], { clientX: 410, clientY: 305 }));
  performance._t += 60;
  win.dispatch('pointerup', evt([graph], { clientX: 410, clientY: 305 }));
  eq(restyles.length, 0, 'clicking the already-pinned cell does nothing');

  // ------------------------------ 5. clicking a highlighted neighbour re-centres
  console.log('\n[5] click a highlighted overlay cell (curveNumber 1)');
  restyles.length = 0;
  graph.emit('plotly_hover', { points: [{ curveNumber: 1, pointNumber: 5 }] });
  graph.dispatch('pointerdown', evt([graph], { clientX: 415, clientY: 308 }));
  performance._t += 60;
  win.dispatch('pointerup', evt([graph], { clientX: 415, clientY: 308 }));
  eq(restyles.length, 1, 'overlay click re-centres the lens (1 restyle)');
  eq(restyles[0].traces[0], 1, 'overlay-only restyle');

  // --------------------------------------- 6. click OUTSIDE the plot clears
  console.log('\n[6] click outside the UMAP (e.g. the sidebar)');
  restyles.length = 0;
  const sidebar = makeNode('div');
  doc.dispatch('click', evt([sidebar, doc]));
  eq(restyles.length, 2, 'outside click clears (overlay + un-dim)');
  eq(restyles[0].traces[0], 1, 'overlay emptied');
  eq(restyles[0].update.x[0].length, 0, 'overlay x is empty');
  eq(restyles[1].update['marker.opacity'], 0.7, 'trace 0 restored to base opacity 0.7');
  ok(!popupOf(view), 'popup removed');

  console.log('\n[7] a second outside click is free');
  restyles.length = 0;
  doc.dispatch('click', evt([sidebar, doc]));
  eq(restyles.length, 0, 'clearing when nothing is pinned costs ZERO restyles');

  // ------------------------------------------------ 8. Escape dismisses
  console.log('\n[8] Escape key');
  graph.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 4242 }] });
  graph.dispatch('pointerdown', evt([graph], { clientX: 400, clientY: 300 }));
  performance._t += 60;
  win.dispatch('pointerup', evt([graph], { clientX: 400, clientY: 300 }));
  ok(!!popupOf(view), 'lens pinned again');
  restyles.length = 0;
  doc.dispatch('keydown', evt([doc], { key: 'Escape' }));
  eq(restyles.length, 2, 'Escape clears the lens');
  ok(!popupOf(view), 'Escape removes the popup');

  // ----------------------------- 9. clicking empty plot space clears
  console.log('\n[9] click empty space inside the plot');
  graph.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 900 }] });
  graph.dispatch('pointerdown', evt([graph], { clientX: 400, clientY: 300 }));
  performance._t += 60;
  win.dispatch('pointerup', evt([graph], { clientX: 400, clientY: 300 }));
  ok(!!popupOf(view), 'pinned');
  restyles.length = 0;
  graph.emit('plotly_unhover', {});
  graph.dispatch('pointerdown', evt([graph], { clientX: 50, clientY: 50 }));
  performance._t += 60;
  win.dispatch('pointerup', evt([graph], { clientX: 50, clientY: 50 }));
  eq(restyles.length, 2, 'clicking empty space clears the lens');
  ok(!popupOf(view), 'popup gone');

  // ------------------------------- 10. modebar clicks are ignored
  console.log('\n[10] modebar click');
  restyles.length = 0;
  const modebar = makeNode('div'); modebar.classList.add('modebar');
  graph.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 1234 }] });
  graph.dispatch('pointerdown', evt([modebar, graph], { clientX: 700, clientY: 20 }));
  performance._t += 60;
  win.dispatch('pointerup', evt([modebar, graph], { clientX: 700, clientY: 20 }));
  eq(restyles.length, 0, 'modebar click does not pin');

  // ------------------------ 11. re-render (recolour) resets without restyling
  console.log('\n[11] Plotly.react / _render_count bump');
  graph.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 2020 }] });
  graph.dispatch('pointerdown', evt([graph], { clientX: 400, clientY: 300 }));
  performance._t += 60;
  win.dispatch('pointerup', evt([graph], { clientX: 400, clientY: 300 }));
  ok(!!popupOf(view), 'pinned before re-render');
  // Plotly.react restores the Python-side figure.
  // Faithful: Panel's plot() calls Plotly.react(container, this._trace_data(),
  // ...), which REPLACES gd.data with fresh clones of the Bokeh model's traces.
  const fresh = makeGraph(N);
  graph.data = fresh.data;
  restyles.length = 0;
  const fn = new Function('source', 'cb_obj', 'cb_data', LENS);
  fn({ id: 'plot1' }, null, null);
  await flush(() => !popupOf(view));
  eq(restyles.length, 0, 're-render resets state with ZERO restyles');
  ok(!popupOf(view), 're-render removes the stale popup');
  eq((doc._listeners.click || []).length, 1, 'still exactly ONE document click listener');

  // ------------------------------- 12. no listener leak across many renders
  console.log('\n[12] 40 pane re-renders (leak check)');
  for (let i = 0; i < 40; i += 1) {
    const f = new Function('source', 'cb_obj', 'cb_data', LENS);
    f({ id: 'plot1' }, null, null);
  }
  await flush();
  eq((doc._listeners.click || []).length, 1, 'document click listeners stay at 1 after 40 renders');
  eq((doc._listeners.keydown || []).length, 1, 'document keydown listeners stay at 1');
  eq((graph._ev.plotly_hover || []).length, 1, 'exactly one plotly_hover listener (rebind removes the old)');
  eq((graph._ev.plotly_click || []).length, 1, 'exactly one plotly_click listener');
  eq((graph._ev.plotly_unhover || []).length, 1, 'exactly one plotly_unhover listener');

  // ------------------------------- 13. a brand-new container is tracked too
  console.log('\n[13] fresh container (full pane re-render)');
  const graph2 = makeGraph(2000);
  const view2 = boot(graph2);
  await flush(() => !!graph2.__dopabaseLens);
  eq((doc._listeners.click || []).length, 1, 'still ONE document click listener with two graphs');
  graph.isConnected = false;  // old pane detached
  graph2.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 11 }] });
  graph2.dispatch('pointerdown', evt([graph2], { clientX: 10, clientY: 10 }));
  performance._t += 60;
  win.dispatch('pointerup', evt([graph2], { clientX: 10, clientY: 10 }));
  ok(!!popupOf(view2), 'new container pins its own lens');
  restyles.length = 0;
  doc.dispatch('click', evt([makeNode('div'), doc]));
  eq(restyles.length, 2, 'outside click clears the live lens only');
  ok(!window.__dopabaseLens.graphs.has(graph), 'detached graph pruned from the registry');

  // ------------------------------------------------- 14. 2D (scattergl) path
  console.log('\n[14] 2D scattergl figure');
  installGlobals();
  installPlotly();
  const g2d = makeGraph(5000, { is3d: false });
  const v2d = boot(g2d);
  await flush(() => !!g2d.__dopabaseLens);
  g2d.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 42 }] });
  g2d.dispatch('pointerdown', evt([g2d], { clientX: 200, clientY: 200 }));
  performance._t += 60;
  window.dispatch('pointerup', evt([g2d], { clientX: 200, clientY: 200 }));
  eq(restyles.length, 2, '2D pin costs 2 restyles');
  ok(!('z' in restyles[1].update), '2D overlay update carries no z');
  eq(restyles[1].update.x[0].length, 50, '2D selects 50 cells');
  restyles.length = 0;
  document.dispatch('click', evt([makeNode('div'), document]));
  eq(restyles.length, 2, '2D outside click clears');
  ok(!('z' in restyles[0].update), '2D clear does not send z');

  // ------------------------------ 15. long press is not a click
  console.log('\n[15] long press (>700ms)');
  restyles.length = 0;
  g2d.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 77 }] });
  g2d.dispatch('pointerdown', evt([g2d], { clientX: 200, clientY: 200 }));
  performance._t += 1500;
  window.dispatch('pointerup', evt([g2d], { clientX: 200, clientY: 200 }));
  eq(restyles.length, 0, 'a long press does not pin');

  // ------------------- 16. the freeze itself: restyle re-emits plotly_click
  // Real gl3d: the button is still down while show() restyles, so onrender ->
  // Scene.render() -> emit("plotly_click") again. The old handler acted on that
  // and restyled again, and so on until mouseup. Reproduce it exactly.
  console.log('\n[16] re-entrancy: restyle re-emits plotly_click while the button is held');
  installGlobals();
  installPlotly();
  const gRe = makeGraph(3000);
  const vRe = boot(gRe);
  await flush(() => !!gRe.__dopabaseLens);
  gRe.__buttonHeldNear = 1500;              // button down, cursor near a point
  gRe.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 1500 }] });
  gRe.dispatch('pointerdown', evt([gRe], { clientX: 300, clientY: 300 }));
  gRe.emit('plotly_click', { points: [{ curveNumber: 0, pointNumber: 1500 }] });
  performance._t += 60;
  let threw = null;
  try {
    window.dispatch('pointerup', evt([gRe], { clientX: 300, clientY: 300 }));
  } catch (e) { threw = e; }
  ok(threw === null, `no restyle cascade (${threw ? threw.message : 'clean'})`);
  eq(restyles.length, 2, 'a held-button re-emit does NOT multiply restyles');
  ok(!!popupOf(vRe), 'the lens still pins correctly under re-entrant emits');

  console.log('\n[17] drag with a held button re-emitting every frame');
  gRe.__dopabaseLens.clear();
  restyles.length = 0;
  gRe.__buttonHeldNear = 900;
  gRe.dispatch('pointerdown', evt([gRe], { clientX: 100, clientY: 100 }));
  gRe.emit('plotly_click', { points: [{ curveNumber: 0, pointNumber: 900 }] });
  for (let f = 0; f < 60; f += 1) {
    window.dispatch('pointermove', evt([gRe], { clientX: 100 + f * 5, clientY: 100 + f * 3 }));
    gRe.emit('plotly_click', { points: [{ curveNumber: 0, pointNumber: 900 + f }] });
  }
  performance._t += 400;
  window.dispatch('pointerup', evt([gRe], { clientX: 400, clientY: 280 }));
  eq(restyles.length, 0, 'a 60-frame drag costs ZERO restyles');
  ok(!popupOf(vRe), 'drag leaves no popup');

  // ------------------ 18. continuous colour mode: %{text} must be sliced too
  // Gene / Gene Set / scDRS / QC / Co-expression put the hovered VALUE in
  // trace 0's `text` and read it with %{text}. The overlay inherits that
  // template, so it needs the text array or its tooltip renders empty.
  console.log('\n[18] continuous colour mode (trace 0 has a text array)');
  installGlobals();
  installPlotly();
  const gTxt = makeGraph(4000);
  gTxt.data[0].text = gTxt.data[0].x.map((_, i) => `expr ${i}`);
  gTxt.data[0].hovertemplate = '<b>SOX6:</b> %{text}<extra></extra>';
  gTxt.data[1].text = [];
  gTxt.data[1].hovertemplate = gTxt.data[0].hovertemplate;
  const vTxt = boot(gTxt);
  await flush(() => !!gTxt.__dopabaseLens);
  gTxt.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 321 }] });
  gTxt.dispatch('pointerdown', evt([gTxt], { clientX: 5, clientY: 5 }));
  performance._t += 50;
  window.dispatch('pointerup', evt([gTxt], { clientX: 5, clientY: 5 }));
  const txtUpd = restyles.find((r) => r.traces[0] === 1);
  ok(!!txtUpd && Array.isArray(txtUpd.update.text), 'overlay update carries a text array');
  eq(txtUpd.update.text[0].length, 50, 'overlay text has one entry per highlighted cell');
  eq(txtUpd.update.text[0][0], 'expr 321', 'the pinned cell keeps its own hover value');
  restyles.length = 0;
  document.dispatch('click', evt([makeNode('div'), document]));
  const clr = restyles.find((r) => r.traces[0] === 1);
  ok(Array.isArray(clr.update.text), 'clear blanks the overlay text too');
  eq(clr.update.text[0].length, 0, 'blanked text is empty');

  // -------- 19. the dim must not survive a react that fails to restore it
  // Panel's _get_trace does a SHALLOW clone, so gd.data[0].marker can BE the
  // Bokeh model's marker object: our 12% dim can leak into the next react.
  console.log('\n[19] self-healing dim when react does not restore opacity');
  installGlobals();
  installPlotly();
  const gDim = makeGraph(1500);
  const vDim = boot(gDim);
  await flush(() => !!gDim.__dopabaseLens);
  gDim.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 10 }] });
  gDim.dispatch('pointerdown', evt([gDim], { clientX: 5, clientY: 5 }));
  performance._t += 50;
  window.dispatch('pointerup', evt([gDim], { clientX: 5, clientY: 5 }));
  eq(gDim.data[0].marker.opacity, 0.12, 'trace 0 is dimmed');
  // react "replaces" the overlay but the shared marker object keeps 0.12.
  gDim.data[1] = { ...gDim.data[1], x: [], y: [], z: [], customdata: [] };
  restyles.length = 0;
  new Function('source', 'cb_obj', 'cb_data', LENS)({ id: 'plot1' }, null, null);
  await flush(() => !popupOf(vDim));
  eq(restyles.length, 1, 'reset heals the leaked dim with exactly one restyle');
  eq(gDim.data[0].marker.opacity, 0.7, 'base opacity restored');
  restyles.length = 0;
  new Function('source', 'cb_obj', 'cb_data', LENS)({ id: 'plot1' }, null, null);
  await flush();
  eq(restyles.length, 0, 'a healthy re-render still costs zero restyles');

  // ---------------------------------------- 20. popup close button
  console.log('\n[20] popup close button');
  installGlobals();
  installPlotly();
  const gX = makeGraph(1200);
  const vX = boot(gX);
  await flush(() => !!gX.__dopabaseLens);
  gX.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 7 }] });
  gX.dispatch('pointerdown', evt([gX], { clientX: 5, clientY: 5 }));
  performance._t += 50;
  window.dispatch('pointerup', evt([gX], { clientX: 5, clientY: 5 }));
  const pop = popupOf(vX);
  ok(!!pop, 'popup shown');
  const closeBtn = pop.children.find((c) => c.textContent === '×');
  ok(!!closeBtn, 'popup has a close button');
  restyles.length = 0;
  closeBtn.dispatch('click', evt([closeBtn, pop], { stopPropagation() {} }));
  eq(restyles.length, 2, 'close button clears the lens');
  ok(!popupOf(vX), 'popup removed by the close button');

  console.log('\n[21] clicking the popup does NOT dismiss');
  gX.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 9 }] });
  gX.dispatch('pointerdown', evt([gX], { clientX: 5, clientY: 5 }));
  performance._t += 50;
  window.dispatch('pointerup', evt([gX], { clientX: 5, clientY: 5 }));
  const pop2 = popupOf(vX);
  restyles.length = 0;
  document.dispatch('click', evt([pop2, vX.shadow_el, document]));
  eq(restyles.length, 0, 'a click on the popup body is not a dismiss');
  ok(!!popupOf(vX), 'popup survives being clicked');

  // ------------------------------- 22. right-click and pointercancel
  console.log('\n[22] right-click / pointercancel');
  gX.__dopabaseLens.clear();
  restyles.length = 0;
  gX.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 11 }] });
  gX.dispatch('pointerdown', evt([gX], { clientX: 5, clientY: 5, button: 2 }));
  performance._t += 30;
  window.dispatch('pointerup', evt([gX], { clientX: 5, clientY: 5, button: 2 }));
  eq(restyles.length, 0, 'right-click does not pin');
  gX.dispatch('pointerdown', evt([gX], { clientX: 5, clientY: 5 }));
  window.dispatch('pointercancel', evt([gX], { clientX: 5, clientY: 5 }));
  performance._t += 30;
  window.dispatch('pointerup', evt([gX], { clientX: 5, clientY: 5 }));
  eq(restyles.length, 0, 'a cancelled pointer does not pin');

  // ---------------------- 23. two-finger orbit must not read as a click
  console.log('\n[23] second pointer landing mid-orbit');
  restyles.length = 0;
  gX.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 13 }] });
  gX.dispatch('pointerdown', evt([gX], { clientX: 100, clientY: 100, pointerId: 1 }));
  window.dispatch('pointermove', evt([gX], { clientX: 300, clientY: 250, pointerId: 1 }));
  // A second finger lands; it must not reset the first gesture's drag state.
  gX.dispatch('pointerdown', evt([gX], { clientX: 305, clientY: 255, pointerId: 2 }));
  performance._t += 40;
  window.dispatch('pointerup', evt([gX], { clientX: 305, clientY: 255, pointerId: 2 }));
  window.dispatch('pointerup', evt([gX], { clientX: 306, clientY: 256, pointerId: 1 }));
  eq(restyles.length, 0, 'a two-pointer orbit does not pin the lens');

  // ------------- 24. a drag released OUTSIDE the plot must not dismiss
  console.log('\n[24] orbit that ends over the sidebar keeps the lens');
  restyles.length = 0;
  gX.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 21 }] });
  gX.dispatch('pointerdown', evt([gX], { clientX: 5, clientY: 5, pointerId: 3 }));
  performance._t += 40;
  window.dispatch('pointerup', evt([gX], { clientX: 5, clientY: 5, pointerId: 3 }));
  ok(!!popupOf(vX), 'lens pinned');
  restyles.length = 0;
  const sidebarEl = makeNode('div');
  gX.dispatch('pointerdown', evt([gX], { clientX: 100, clientY: 100, pointerId: 4 }));
  window.dispatch('pointermove', evt([gX], { clientX: 400, clientY: 300, pointerId: 4 }));
  window.dispatch('pointerup', evt([sidebarEl, document], { clientX: 900, clientY: 300, pointerId: 4 }));
  document.dispatch('click', evt([sidebarEl, document]));   // the drag's own click
  eq(restyles.length, 0, 'an orbit released off-plot does not dismiss');
  ok(!!popupOf(vX), 'lens survives an off-plot release');
  document.dispatch('click', evt([sidebarEl, document]));   // a REAL outside click
  eq(restyles.length, 2, 'the next genuine outside click still dismisses');
  ok(!popupOf(vX), 'popup gone');

  // ------- 25. an IN-PLOT drag must not arm the off-plot-release swallow
  // Arming it on every drag leaves the flag lying around to eat an unrelated
  // dismiss later. Nothing resets it between the drag and the click here, so a
  // mutant that arms unconditionally is caught.
  console.log('\n[25] in-plot drag must not swallow a later outside click');
  gX.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 31 }] });
  gX.dispatch('pointerdown', evt([gX], { clientX: 5, clientY: 5, pointerId: 5 }));
  performance._t += 40;
  window.dispatch('pointerup', evt([gX], { clientX: 5, clientY: 5, pointerId: 5 }));
  ok(!!popupOf(vX), 'lens pinned');
  gX.dispatch('pointerdown', evt([gX], { clientX: 100, clientY: 100, pointerId: 6 }));
  window.dispatch('pointermove', evt([gX], { clientX: 400, clientY: 300, pointerId: 6 }));
  window.dispatch('pointerup', evt([gX], { clientX: 400, clientY: 300, pointerId: 6 }));
  restyles.length = 0;
  document.dispatch('click', evt([sidebarEl, document]));
  eq(restyles.length, 2, 'an in-plot drag leaves no lingering swallow');
  ok(!popupOf(vX), 'the outside click after an in-plot drag still dismisses');

  // ---- 26. the 3D camera must be committed before EVERY restyle -------
  // gl3d applies _fullLayout.scene.camera on every replot, and every scatter3d
  // attribute is editType:"calc". Without committing the live camera first, a
  // click snaps the view back to the preset baked by _resolve_3d_camera.
  console.log('\n[26] camera committed before every restyle (3D)');
  installGlobals();
  installPlotly();
  const gCam = makeGraph(2500);
  const vCam = boot(gCam);
  await flush(() => !!gCam.__dopabaseLens);
  gCam.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 55 }] });
  gCam.dispatch('pointerdown', evt([gCam], { clientX: 5, clientY: 5 }));
  performance._t += 50;
  window.dispatch('pointerup', evt([gCam], { clientX: 5, clientY: 5 }));
  eq(restyles.length, 2, 'pin cost 2 restyles');
  eq(JSON.stringify(callOrder), JSON.stringify(
       ['commit-camera', 'restyle', 'commit-camera', 'restyle']),
     'every restyle is preceded by a camera commit');
  eq(JSON.stringify(gCam.__sceneLayout.camera), JSON.stringify(gCam.__liveCam),
     'the layout now holds the LIVE camera, so the replot re-applies it unchanged');
  callOrder.length = 0;
  document.dispatch('click', evt([makeNode('div'), document]));
  eq(JSON.stringify(callOrder), JSON.stringify(
       ['commit-camera', 'restyle', 'commit-camera', 'restyle']),
     'the dismiss restyles commit the camera too');

  console.log('\n[27] 2D figure has no scene: the commit is skipped, not crashed');
  installGlobals();
  installPlotly();
  const gFlat = makeGraph(1500, { is3d: false });
  const vFlat = boot(gFlat);
  await flush(() => !!gFlat.__dopabaseLens);
  gFlat.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 12 }] });
  gFlat.dispatch('pointerdown', evt([gFlat], { clientX: 5, clientY: 5 }));
  performance._t += 50;
  window.dispatch('pointerup', evt([gFlat], { clientX: 5, clientY: 5 }));
  eq(restyles.length, 2, '2D pin still costs 2 restyles');
  ok(!callOrder.includes('commit-camera'), 'no camera commit attempted on a 2D figure');
  ok(!!popupOf(vFlat), '2D lens still pins');

  // ---- 28. 2D: plotly's dragcover means pointerup misses the graph -----
  // plotly's dragElement lays a transparent full-window "dragcover" over the
  // page on mousedown, so in 2D the release event's composedPath contains the
  // cover, NOT the graph. Requiring the graph in that path rejected every
  // real 2D click (verified live: overlay stayed at 0 points).
  console.log('\n[28] 2D click whose pointerup lands on plotly dragcover');
  installGlobals();
  installPlotly();
  const gCov = makeGraph(3000, { is3d: false });
  const vCov = boot(gCov);
  await flush(() => !!gCov.__dopabaseLens);
  const dragcover = makeNode('div');   // plotly appends this to document.body
  gCov.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 88 }] });
  gCov.dispatch('pointerdown', evt([gCov], { clientX: 40, clientY: 40, pointerId: 9 }));
  performance._t += 50;
  // release path deliberately EXCLUDES gCov, exactly as the real cover does
  window.dispatch('pointerup', evt([dragcover, document],
                                   { clientX: 40, clientY: 40, pointerId: 9 }));
  eq(restyles.length, 2, 'a 2D click still pins even though pointerup missed the graph');
  ok(!!popupOf(vCov), '2D popup shown');
  eq(restyles[1].update.x[0].length, 50, '2D lens holds 50 cells');

  console.log('\n[29] a modebar press is still rejected (decided at pointerdown)');
  gCov.__dopabaseLens.clear();
  restyles.length = 0;
  const mb = makeNode('div'); mb.classList.add('modebar');
  gCov.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 90 }] });
  gCov.dispatch('pointerdown', evt([mb, gCov], { clientX: 700, clientY: 20, pointerId: 10 }));
  performance._t += 40;
  window.dispatch('pointerup', evt([dragcover, document],
                                   { clientX: 700, clientY: 20, pointerId: 10 }));
  eq(restyles.length, 0, 'modebar press does not pin even with a dragcover release');

  // ---- 30. an unhover fired DURING the press must not lose the point ----
  // Observed live in 2D: pointerdown -> mousedown -> plotly_unhover ->
  // plotly_click. plotly hides its tooltip for the drag; that is not the
  // cursor leaving the cell. Here NO plotly_click follows, so a handler that
  // honours the unhover has nothing left to pin.
  console.log('\n[30] plotly_unhover during a press does not drop the candidate');
  installGlobals();
  installPlotly();
  const gUh = makeGraph(2500, { is3d: false });
  const vUh = boot(gUh);
  await flush(() => !!gUh.__dopabaseLens);
  const cover = makeNode('div');
  gUh.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 404 }] });
  gUh.dispatch('pointerdown', evt([gUh], { clientX: 30, clientY: 30, pointerId: 11 }));
  gUh.emit('plotly_unhover', {});          // plotly hides its tooltip
  performance._t += 45;
  window.dispatch('pointerup', evt([cover, document],
                                   { clientX: 30, clientY: 30, pointerId: 11 }));
  eq(restyles.length, 2, 'the press-time unhover did not discard the hovered cell');
  ok(!!popupOf(vUh), 'lens pinned');

  console.log('\n[31] an unhover with NO press still clears the candidate');
  gUh.__dopabaseLens.clear();
  restyles.length = 0;
  gUh.emit('plotly_hover', { points: [{ curveNumber: 0, pointNumber: 12 }] });
  gUh.emit('plotly_unhover', {});          // cursor genuinely left the point
  gUh.dispatch('pointerdown', evt([gUh], { clientX: 30, clientY: 30, pointerId: 12 }));
  performance._t += 45;
  window.dispatch('pointerup', evt([cover, document],
                                   { clientX: 30, clientY: 30, pointerId: 12 }));
  eq(restyles.length, 0, 'clicking empty space still pins nothing');

  console.log(`\n${failures === 0 ? 'ALL PASS' : failures + ' FAILURE(S)'}`);
  process.exit(failures ? 1 : 0);
}

main();
