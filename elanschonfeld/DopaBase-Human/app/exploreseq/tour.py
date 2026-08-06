"""In-app guided tour for DopaBase Human.

WHY THIS EXISTS. A tutorial printed into a supplementary PDF goes stale the first time the app
changes. A tour that points at the LIVE DOM cannot: if a control moves, the tour moves with it, and
if a control disappears the Playwright test in tests/test_tour.py fails loudly instead of shipping
a lie. The manuscript therefore cites `<app-url>/app?tour=1`, which forces the tour open in a
deterministic state, rather than describing clicks in prose.

THERE IS NO SEPARATE "TOUR MODE". The plain `/app` URL runs the orientation chapter for a
first-time visitor and remembers thereafter (versioned localStorage key). `?tour=1` only bypasses
that memory, for a reviewer whose browser has already been here and for deterministic screenshots.

NO THIRD-PARTY TOUR LIBRARY. driver.js / Shepherd / intro.js would each add a CDN fetch (or a
vendoring step) to a Docker image that is meant to be self-contained, and intro.js's license is
awkward for a hosted tool. The overlay below is dependency-free JS, and more importantly it is
Panel-aware: Bokeh mounts asynchronously and Plotly panes arrive late, so every step waits for its
target instead of assuming the DOM is settled.

SELECTOR STABILITY IS THE WHOLE GAME. Panel emits dynamic Bokeh ids, so a tour written against
them rots silently. Every step targets a `tour-*` class that WE attach via `css_classes=[...]` on
the widget. Adding those hooks is a prerequisite; see HOOKS below for the full list and
tests/test_tour.py for the guard that keeps them present.

SHADOW DOM, TWICE. Panel renders each model into a shadow root, so `document.querySelector` cannot
see the hooks at all. `deepQuery` below walks shadow roots -- and it walks the ROOT'S OWN shadow
root too, which is not the obvious way to write that loop: the hook class sits on a host element
whose children live one level down, so a walk that only visits descendants' shadow roots finds the
hook and then reports it empty. That is exactly how the gate below would silently never satisfy.
Verified against the running app: `.tour-subtype-source` yields three `button.bk-btn`, the active
one carrying `bk-active`; `.tour-colorby` yields a native `<select>`.

TRACKING, NOT MEASURING ONCE. The highlight is positioned every animation frame from the target's
current rect. A one-shot measurement is wrong the moment anything scrolls -- and `scrollIntoView`
is itself asynchronous, so the very act of bringing a sidebar control into view invalidated the
rect that had just been taken.

Chapters, not one long tour: Orientation auto-runs once on first visit; every analysis tab teaches
itself on demand from the "?" button above the tab strip, which reads whichever tab is active.

Spatial / MERFISH views are deliberately absent: they are gated behind `_load_merfish()` in
layout.py, which needs the external drive, so they do not exist in the deployed Space.
"""
from __future__ import annotations

import json

# Bump when the UI changes enough that returning users should see the tour again.
TOUR_VERSION = "v2"

# --------------------------------------------------------------------------------------------
# HOOKS - the css_classes that must be attached to widgets for the tour to find them.
# Each entry: hook -> the widget it belongs on. Keep in sync with tests/test_tour.py, which
# asserts every hook resolves in a live page.
# --------------------------------------------------------------------------------------------
# TAB-SCOPED HOOKS. `tour-view` is deliberately attached to THREE different widgets (the view
# selectors in Expression, Cross-dataset/species and Disease Risk). A step marked scope="tab"
# resolves its hook inside whichever tab body is currently open, so one hook name serves all of
# them and adding a tab needs no new hook. See `activeTabBody` in the JS: inactive tab slots are
# collapsed to height 0 by layout.py's `_sync_bottom_tab_heights`, so "the tour-tabbody with a
# non-zero rect" IS the open tab -- no index bookkeeping to drift out of sync.
HOOKS = {
    # main view + sidebar
    "tour-umap":           ("callbacks.py", "_plot_pane = pn.pane.Plotly(...)  # the main UMAP"),
    "tour-colorby":        ("widgets.py", "color_mode = pn.widgets.Select(name='Color by', ...)"),
    "tour-subtype-source": ("widgets.py", "subtype_source = pn.widgets.RadioButtonGroup(...)"),
    "tour-gene":           ("widgets.py", "gene_input = pn.widgets.AutocompleteInput(name='Gene A')"),
    "tour-tabs":           ("layout.py", "bottom_tabs = pn.Tabs(...)"),
    "tour-dataset":        ("widgets.py", "dataset_mode = pn.widgets.RadioButtonGroup(name='Dataset')"),
    "tour-legend":         ("callbacks.py", "the scrollable SUBTYPES legend column"),
    # inside the tabs
    "tour-tabbody":        ("layout.py", "each _bottom_tab_slots Column (scoping anchor only)"),
    "tour-result":         ("layout.py", "each tab's OUTPUT surface (table / plot)"),
    "tour-view":           ("layout.py", "the in-tab View selector (Expression / Cross / scDRS)"),
    "tour-grouping":       ("widgets.py", "comp_grouping_choice (the VISIBLE Composition picker)"),
    "tour-de-method":      ("widgets.py", "de_method = Cell-level / Pseudobulk"),
    "tour-de-groups":      ("layout.py", "Group A + Group B + Run DE"),
    "tour-de-results":     ("layout.py", "the DE table + volcano Row"),
    "tour-gsea":           ("layout.py", "the GSEA control block"),
    "tour-fda-step1":      ("htabs/fda_atlas_redesign.py", "disease_view() step1 Column"),
    "tour-fda-step2":      ("htabs/fda_atlas_redesign.py", "disease_view() step2 Column"),
    "tour-fda-step3":      ("htabs/fda_atlas_redesign.py", "disease_view() landscape card"),
}

# Hooks that do not exist until their tab has been OPENED. layout.py mounts tab bodies lazily
# (`_mount_bottom_tab`) and only mounts the first one at startup, so a load-time sweep for these
# would fail for reasons that have nothing to do with the tour. tests/test_tour.py checks them
# per-tab instead, which is also the only state in which a reader can ever see them.
LAZY_HOOKS = {"tour-view", "tour-grouping", "tour-result",
              "tour-fda-step1", "tour-fda-step2", "tour-fda-step3"}
# NOTE the legend is NOT a Plotly legend. It is a custom Panel column in the right-hand panel (the
# "SUBTYPES" list with per-subtype cell counts), so `.tour-umap g.legend` matches nothing -- checked
# against the running app. Steps may still use a raw CSS selector as well as a hook name.

# --------------------------------------------------------------------------------------------
# Chapters. `el` is a tour-* hook or None for a centred modal. Keep bodies to ~2 sentences: the
# tour orients, the docs explain.
#
# GATES. A step may carry `gate`, which holds "Next" until the reader has actually driven the
# control, so a mode is demonstrated rather than described:
#     gate=dict(hook=..., want="Family")  value must equal this (select value, or the label of the
#                                         active button in a RadioButtonGroup)
#     gate=dict(hook=..., change=True)    value must differ from whatever it was on arrival
#     gate=dict(hook=..., click=True)     reader must click inside the element
# Gates FAIL OPEN: if the value cannot be read at all for a few seconds (a widget was renamed, a
# hook rotted), Next unlocks anyway. A tour that traps the reader is worse than one that skips a
# beat, and the Playwright test is what is supposed to catch rot -- not the reader.
#
# ORDERING IS LOAD-BEARING in the color block. `subtype_source` is only VISIBLE while Color by is
# "Subtype" (layout.py binds its container's visibility to that), so the Family demo has to be
# followed by a step that returns Color by to Subtype before the source toggle can be gated.
# Likewise the gene step gates on Color by reading "Gene": typing a valid symbol auto-switches it
# (callbacks.py `_sync_gene_a`), so that value is proof the map actually recolored -- a non-empty
# text box would only prove the reader typed something.
#
# The keys of every tab chapter are the EXACT tab labels from layout.py `_tab_specs`; the "?"
# button reads the active tab's text and looks it up here.
# --------------------------------------------------------------------------------------------
CHAPTERS: dict[str, dict] = {
    "orientation": {
        "label": "Take the tour",
        "auto": True,                      # the only chapter that may auto-run on a first visit
        "steps": [
            dict(el=None, title="DopaBase Human",
                 body="An integrated single-nucleus atlas of human midbrain dopamine neurons, "
                      "built from two published studies: Kamath et al. (2022) and Siletti et al. "
                      "(2023). This short tour covers the map and its controls; each analysis tab "
                      "has its own ‘?’ tour."),
            dict(el="tour-umap", title="The map",
                 body="Every point is one nucleus, positioned by transcriptome similarity. Drag "
                      "to rotate, scroll to zoom, and use Reset View in the sidebar to return the "
                      "camera to its default angle."),
            dict(el="tour-dataset", title="Which cells you are looking at",
                 body="Integrated pools both studies into one embedding; Kamath and Siletti show "
                      "a single study on its own. Try one, then come back to Integrated whenever "
                      "you like.",
                 gate=dict(hook="tour-dataset", change=True,
                           hint="Click Kamath or Siletti to continue")),
            dict(el="tour-colorby", title="Color by",
                 body="This recolors the same cells without moving them. Switch to Family to "
                      "collapse the subtypes into Sox6, Calb1 and Gad2.",
                 gate=dict(hook="tour-colorby", want="Family",
                           hint="Choose Family to continue")),
            dict(el="tour-colorby", title="Back to subtypes",
                 body="Subtype is the only mode that exposes the label-source toggle underneath "
                      "it, so switch back before the next step.",
                 gate=dict(hook="tour-colorby", want="Subtype",
                           hint="Choose Subtype to continue")),
            dict(el="tour-subtype-source", title="Ground truth vs HMoE",
                 body="Three label sets over the identical cells: Integrated (joint clustering of "
                      "both studies), Ground truth (each study's published labels), and HMoE (the "
                      "mouse-trained classifier's predictions). Switch to Ground truth to see "
                      "where the model agrees with human annotation and where it does not.",
                 gate=dict(hook="tour-subtype-source", want="Ground truth",
                           hint="Click Ground truth to continue")),
            dict(el="tour-umap", title="Click a cell",
                 body="Clicking pins a nucleus and lights up its 50 nearest neighbors, with a "
                      "readout naming the HMoE subtypes that make up that neighborhood. Hovering "
                      "instead shows one cell's own labels; press Esc or ✕ to unpin.",
                 gate=dict(hook="tour-umap", click=True,
                           hint="Click any cell to continue")),
            dict(el="tour-legend", title="Show and hide populations",
                 body="The SUBTYPES panel lists every population with its cell count in the "
                      "current view, grouped by family. Click one to hide it and watch the map "
                      "and counts update; click again to bring it back.",
                 gate=dict(hook="tour-legend", click=True,
                           hint="Click a subtype in the list to continue")),
            dict(el="tour-gene", title="Any gene, on the map",
                 body="Type a human gene symbol — they are upper case here (SOX6, CALB1, "
                      "CACNA1G) — and Color by switches to Gene on its own. Add a second gene "
                      "below it to color by co-expression instead.",
                 gate=dict(hook="tour-colorby", want="Gene",
                           hint="Type a gene symbol and pick it from the list to continue")),
            dict(el="tour-tabs", title="Where to go next",
                 body="Six analysis tabs open below the map and act on whatever you have selected "
                      "above. Each one has a ‘?’ button beside the tab strip that runs a short "
                      "tour of just that tab."),
        ],
    },

    # ---- per-tab chapters, keyed by the exact tab label ----
    # Every step frames ONE control. Ringing the whole tab (the first version of this) highlights
    # a 700 px block and teaches nothing, so tab-local widgets carry their own hooks and the
    # shared `tour-view` selector is resolved with scope="tab".
    "Differential Expression": {
        "label": "Tour this tab",
        "steps": [
            dict(el="tour-de-method", scope="tab", title="Cell-level or pseudobulk",
                 body="Cell-level runs a Wilcoxon rank-sum test over individual nuclei. "
                      "Pseudobulk sums counts within each donor first and applies Welch's "
                      "t-test — the replicate-aware version, and the one to quote."),
            dict(el="tour-de-groups", scope="tab", title="Pick the two groups",
                 body="Group A and Group B can be any two populations, donors or disease "
                      "statuses. Run DE tests every gene between them and fills the table below."),
            dict(el="tour-de-results", scope="tab", title="Table and volcano",
                 body="Both show the same ranking, ordered by BH-adjusted p. The volcano is the "
                      "shape of the comparison; the table is where the numbers and the download "
                      "live."),
            dict(el="tour-gsea", scope="tab", title="From genes to pathways",
                 body="Prerank scores the whole signed ranking; ORA tests just the top genes for "
                      "over-representation. Both run against a dopaminergic background rather "
                      "than the whole genome, so pan-neuronal terms cannot dominate."),
        ],
    },
    "Expression": {
        "label": "Tour this tab",
        "steps": [
            dict(el="tour-view", scope="tab", title="Four views, one gene",
                 body="Gene Violin, Gene Correlation, Dotplot and Co-expression share this "
                      "selector, so the gene you picked carries across all of them."),
            dict(el="tour-gene", title="Driven from the sidebar",
                 body="These views read the same Gene A / Gene B boxes that color the map above. "
                      "Change a gene once and the map and this tab move together."),
        ],
    },
    "Composition": {
        "label": "Tour this tab",
        "steps": [
            dict(el="tour-grouping", scope="tab", title="Choose what gets counted",
                 body="Proportions can be computed over the HMoE prediction, the integrated "
                      "clustering, or each study's published subtypes. The answer can differ "
                      "between them, which is the point of having all three."),
            dict(el="tour-result", scope="tab", title="Proportions, per donor",
                 body="Composition is broken down by donor, dataset or disease status. This is "
                      "the abundance view underlying the depletion analyses in the paper."),
        ],
    },
    "Cross-dataset/species": {
        "label": "Tour this tab",
        "steps": [
            dict(el="tour-view", scope="tab", title="Two comparisons",
                 body="Concordance stays within the human atlas: how each study's published "
                      "labels, the integrated clustering and the HMoE predictions line up over "
                      "the same cells."),
            dict(el="tour-result", scope="tab", title="Cross-species",
                 body="The second view shows the recorded mouse-to-human subtype correspondence "
                      "at donor-pseudobulk level — the link between this atlas and the mouse "
                      "subtypes the classifier was trained on."),
        ],
    },
    "FDA Drug Target Atlas": {
        "label": "Tour this tab",
        "steps": [
            dict(el="tour-fda-step1", scope="tab", title="Step 1 · disease and population",
                 body="Choose a disease and a species. The line underneath records exactly which "
                      "GWAS and how many fine-mapped loci sit behind everything below, so the "
                      "provenance travels with the answer."),
            dict(el="tour-fda-step2", scope="tab", title="Step 2 · where the risk sits",
                 body="Genetic risk resolved to populations, with the vulnerable ones for this "
                      "disease called out. Same scDRS scores as the Disease Risk tab, aggregated "
                      "donor-aware."),
            dict(el="tour-fda-step3", scope="tab", title="Step 3 · what can be drugged there",
                 body="FDA-approved drug targets ranked by how selectively they are expressed in "
                      "those vulnerable cells, against two references: the rest of the dopamine "
                      "neurons, and the whole brain. Open a target for its evidence and records."),
        ],
    },
    "Disease Risk (scDRS)": {
        "label": "Tour this tab",
        "steps": [
            dict(el="tour-view", scope="tab", title="Three ways to read one score",
                 body="Heatmap ranks populations by trait, Radar compares traits within a "
                      "population, and Stratified splits by donor or disease. Per-cell scores "
                      "overlap heavily, so all three read group means with their CIs."),
            dict(el="tour-colorby", title="Put a trait on the map",
                 body="Setting Color by to scDRS paints the UMAP with the selected trait's "
                      "score — the quickest way to see whether risk tracks a family, a single "
                      "subtype, or nothing at all."),
        ],
    },
}

_CSS = """
.tour-pop{position:fixed;z-index:99999;max-width:350px;background:#fff;border-radius:10px;
  box-shadow:0 12px 32px rgba(0,0,0,.28);padding:16px 18px 12px;font-family:Helvetica,Arial,
  sans-serif;color:#1a1a1a}
.tour-pop h4{margin:0 0 6px;font-size:15px;font-weight:700;color:#08306b}
.tour-pop p{margin:0 0 10px;font-size:13px;line-height:1.5}
.tour-hint{font-size:12px;line-height:1.4;margin:0 0 10px;padding:6px 9px;border-radius:6px;
  background:#eef4fb;color:#1d4e89;border:1px solid #cfe0f2}
.tour-hint.ok{background:#eefaf1;color:#1d6b3a;border-color:#c9e9d5}
.tour-row{display:flex;align-items:center;gap:8px}
.tour-prog{font-size:11.5px;color:#6b7280;margin-right:auto}
.tour-btn{border:0;border-radius:6px;padding:6px 12px;font-size:12.5px;cursor:pointer;
  font-family:inherit}
.tour-next{background:#08306b;color:#fff}
.tour-next[disabled]{opacity:.42;cursor:not-allowed}
.tour-back,.tour-skip{background:transparent;color:#4b5563}
.tour-skip{text-decoration:underline}
/* No CSS transition: the ring is repositioned every animation frame while the page scrolls, and
   an easing curve would make it lag its target instead of tracking it. */
.tour-ring{position:fixed;z-index:99998;border-radius:8px;box-shadow:0 0 0 3px #2166ac,
  0 0 0 9999px rgba(15,23,42,.55);pointer-events:none}
"""

_JS = r"""
(function(){
  if (window.__dopabaseTour) return;
  const KEY = "dopabase_tour_" + TOUR_VERSION;
  const CH  = TOUR_CHAPTERS;

  // Panel renders components inside SHADOW ROOTS, so document.querySelector cannot see the
  // tour-* hooks at all -- it returns null for every one of them while Playwright's locators (which
  // pierce shadow DOM automatically) report them present. Any tour built on a plain querySelector
  // therefore silently never launches.
  // `roots()` is the subtle half: a node's OWN shadowRoot has to be searched as well as its
  // descendants'. The hook class lands on a host element whose contents are one shadow level down,
  // so without this the hook is found and then appears to have no children -- which is how the
  // value gates would silently never satisfy.
  function roots(node){
    const r = [node];
    if (node.shadowRoot) r.push(node.shadowRoot);
    return r;
  }
  function deepQuery(sel, root){
    root = root || document;
    for (const r of roots(root)){
      const hit = r.querySelector(sel);
      if (hit) return hit;
      const all = r.querySelectorAll("*");
      for (let i = 0; i < all.length; i++){
        if (all[i].shadowRoot){
          const found = deepQuery(sel, all[i]);
          if (found) return found;
        }
      }
    }
    return null;
  }
  function deepAll(sel, root, acc){
    acc = acc || []; root = root || document;
    for (const r of roots(root)){
      acc.push.apply(acc, r.querySelectorAll(sel));
      const all = r.querySelectorAll("*");
      for (let i = 0; i < all.length; i++){
        if (all[i].shadowRoot) deepAll(sel, all[i], acc);
      }
    }
    return acc;
  }

  // The OPEN tab's body -- the anchor every scope:"tab" step resolves against.
  //
  // TWO TRAPS, both verified against a running app:
  //   1. Inactive bodies can still measure non-zero, so "has a rect" is not enough on its own.
  //   2. Panel's Tabs(dynamic=True) swaps inactive tabs for a placeholder Spacer AND COPIES THE
  //      CSS_CLASSES ONTO IT. So `.tour-tabbody` matches eight elements, seven of them empty
  //      Spacers sized like the real one -- picking the first with a rect silently returned a
  //      placeholder, and every tab-scoped step then "resolved nothing" and got skipped.
  // The real body is the one that actually contains a nested Bokeh model; a placeholder never
  // does (its shadow root holds only <style>). That test is independent of which dynamic mode
  // the Tabs uses, so this works for both apps.
  function activeTabBody(){
    const bodies = deepAll(".tour-tabbody");
    for (let i = 0; i < bodies.length; i++){
      const b = bodies[i];
      if (b.getBoundingClientRect().height <= 4) continue;
      if (/(^|\s)bk-Spacer(\s|$)/.test(b.className)) continue;      // dynamic=True placeholder
      if (deepQuery("[class*=bk-panel-models-], [class*=bk-input]", b)) return b;
    }
    return null;
  }

  function resolve(sel, scope){
    if (scope === "tab"){
      const body = activeTabBody();
      return body ? deepQuery(sel, body) : null;
    }
    return deepQuery(sel);
  }

  // Poll rather than MutationObserver: an observer would have to be attached to every shadow root
  // (including ones created after it runs), and Bokeh mounts panes long after first paint. A tab
  // opened for the first time also builds lazily, so its controls arrive seconds after the click.
  function waitFor(sel, ms, scope){
    return new Promise(function(res){
      if(!sel) return res(null);
      const deadline = Date.now() + (ms || 8000);
      (function tick(){
        const el = resolve(sel, scope);
        if (el) return res(el);
        if (Date.now() > deadline) return res(null);
        setTimeout(tick, 250);
      })();
    });
  }

  const selOf = function(name){
    return !name ? null : (/^[\w-]+$/.test(name) ? "." + name : name);
  };

  // The reader-visible value of a control, whatever kind it is. Order matters: a CustomSelect
  // holds a native <select>, a RadioButtonGroup holds buttons of which one carries bk-active, and
  // an AutocompleteInput holds a text input. `undefined` means "cannot tell" -> the gate opens.
  function readValue(host){
    if (!host) return undefined;
    const sel = deepQuery("select", host);
    if (sel) return String(sel.value);
    const btns = deepAll("button", host);
    for (let i = 0; i < btns.length; i++){
      if (/(^|\s)bk-active(\s|$)/.test(btns[i].className)) return btns[i].textContent.trim();
    }
    const inp = deepQuery("input", host);
    if (inp) return String(inp.value || "");
    return undefined;
  }

  function run(steps){
    let i = -1;
    const ring = document.createElement("div"); ring.className = "tour-ring";
    const pop  = document.createElement("div"); pop.className  = "tour-pop";
    document.body.appendChild(ring); document.body.appendChild(pop);

    let curEl = null;            // element the ring is tracking
    let raf = null;              // rAF id for that tracking
    let poll = null;             // interval id for the current gate
    let clickOff = null;         // teardown for a click gate's listener
    const done = {};             // step index -> gate already satisfied (never re-lock on Back)

    // Track the target every frame. A single measurement is stale the moment anything scrolls,
    // and scrollIntoView is itself async, so the act of revealing a sidebar control invalidated
    // the rect taken right after it. This is why "Color by" pointed at empty space.
    function place(){
      const pr = pop.getBoundingClientRect();
      let top, left;
      if (curEl){
        const r = curEl.getBoundingClientRect();
        if (r.width || r.height){
          ring.style.display = "block";
          ring.style.top    = (r.top - 6) + "px";
          ring.style.left   = (r.left - 6) + "px";
          ring.style.width  = (r.width + 12) + "px";
          ring.style.height = (r.height + 12) + "px";
          ring.style.boxShadow = "0 0 0 3px #2166ac, 0 0 0 9999px rgba(15,23,42,.55)";
        } else {
          ring.style.display = "none";
        }
        top  = (r.bottom + 14 + pr.height < innerHeight) ? r.bottom + 14 : r.top - pr.height - 14;
        left = Math.min(Math.max(12, r.left), innerWidth - pr.width - 12);
      } else {
        // Modal step: keep the dimming backdrop, drop the 3px outline.
        ring.style.display = "block";
        ring.style.top = "50%"; ring.style.left = "50%";
        ring.style.width = "0px"; ring.style.height = "0px";
        ring.style.boxShadow = "0 0 0 9999px rgba(15,23,42,.55)";
        top = innerHeight / 2 - pr.height / 2; left = innerWidth / 2 - pr.width / 2;
      }
      pop.style.top  = Math.min(Math.max(12, top), innerHeight - pr.height - 12) + "px";
      pop.style.left = Math.max(12, left) + "px";
      raf = requestAnimationFrame(place);
    }

    function clearStep(){
      if (poll){ clearInterval(poll); poll = null; }
      if (clickOff){ clickOff(); clickOff = null; }
    }
    function end(){
      clearStep();
      if (raf) cancelAnimationFrame(raf);
      ring.remove(); pop.remove();
      document.removeEventListener("keydown", onKey);
      if (window.__dopabaseTourEnd === end) window.__dopabaseTourEnd = null;
      try { localStorage.setItem(KEY, String(Date.now())); } catch(e){}
    }
    window.__dopabaseTourEnd = end;   // so a fresh launch can close this one
    function onKey(e){
      if (e.key === "Escape") end();
      else if (e.key === "ArrowRight"){
        const nx = pop.querySelector(".tour-next");
        if (!nx || !nx.disabled) show(i+1);
      }
      else if (e.key === "ArrowLeft") show(i-1);
    }
    document.addEventListener("keydown", onKey);

    async function show(n){
      if (n < 0 || n >= steps.length) return end();
      clearStep();
      i = n;
      const s = steps[i];
      // 12 s, not 8: a tab opened for the first time builds lazily (layout.py `_mount_bottom_tab`
      // reads parquet off disk), so its controls can arrive well after the "?" was pressed.
      const el = await waitFor(selOf(s.el), 12000, s.scope);
      // A missing target must not strand the reader mid-tour; skip forward instead.
      if (s.el && !el) return show(i + 1);
      curEl = el;
      if (el) el.scrollIntoView({block: "center", behavior: "smooth"});

      pop.innerHTML =
        "<h4></h4><p></p><div class='tour-hint' style='display:none'></div>"
        + "<div class='tour-row'><span class='tour-prog'></span>"
        + "<button class='tour-btn tour-skip'>Skip</button>"
        + "<button class='tour-btn tour-back'>Back</button>"
        + "<button class='tour-btn tour-next'></button></div>";
      const next = pop.querySelector(".tour-next");
      const hint = pop.querySelector(".tour-hint");
      pop.querySelector("h4").textContent = s.title;
      pop.querySelector("p").textContent  = s.body;
      pop.querySelector(".tour-prog").textContent = (i+1) + " of " + steps.length;
      next.textContent = (i === steps.length-1) ? "Done" : "Next";
      next.onclick = function(){ if (!next.disabled) show(i+1); };
      pop.querySelector(".tour-back").onclick = function(){ show(i-1); };
      pop.querySelector(".tour-skip").onclick = end;
      pop.querySelector(".tour-back").style.visibility = i ? "visible" : "hidden";
      if (!raf) place();

      const g = s.gate;
      if (!g || done[i]) return;

      function unlock(){
        clearStep();
        done[i] = true;
        next.disabled = false;
        hint.className = "tour-hint ok";
        hint.textContent = "Done — press Next.";
      }
      next.disabled = true;
      hint.style.display = "";
      hint.textContent = g.hint || "Try it to continue";

      if (g.click){
        // A gate with no `hook` targets the step's own element, so it inherits the step's scope;
        // one that names a hook is document-scoped unless it says otherwise.
        const target = await waitFor(selOf(g.hook || s.el), 8000, g.scope || (g.hook ? null : s.scope));
        if (!target) return unlock();                       // fail open
        const onClick = function(){ unlock(); };
        // Listen ON the element: mouse events are composed, so they cross shadow boundaries on
        // the way up and reach a listener on an ancestor host. capture=true so a child that
        // stops propagation (the pinned-cell popup does) cannot swallow it.
        target.addEventListener("pointerdown", onClick, true);
        clickOff = function(){ target.removeEventListener("pointerdown", onClick, true); };
        return;
      }

      const host = await waitFor(selOf(g.hook || s.el), 8000, g.scope || (g.hook ? null : s.scope));
      if (!host) return unlock();                            // fail open
      const initial = readValue(host);
      let blind = 0;
      poll = setInterval(function(){
        const v = readValue(host);
        if (v === undefined){                                // hook rotted: open after ~3 s
          if (++blind > 12) unlock();
          return;
        }
        blind = 0;
        if (g.want !== undefined
            ? v.trim().toLowerCase() === String(g.want).trim().toLowerCase()
            : (g.change ? v !== initial : v !== "")) unlock();
      }, 250);
    }
    show(0);
  }

  window.__dopabaseTour = function(name){
    // Tear down any live instance FIRST. Without this a second launch (auto-tour still open and
    // the reader presses "Take the tour") stacked a whole second overlay: two rings, two rAF
    // loops, two keydown handlers. Skip then closed only one of them and left the other's
    // full-screen dimming shadow on the page, which reads exactly like "the tour is broken".
    if (window.__dopabaseTourEnd) { try { window.__dopabaseTourEnd(); } catch(e){} }
    const ch = CH[name || "orientation"] || CH["orientation"];
    run(ch.steps);
  };

  // The "?" beside the tab strip: one button for every tab. It reads whichever tab is active and
  // looks its LABEL up in CHAPTERS, so adding a tab chapter needs no new wiring in layout.py.
  window.__dopabaseTourTab = function(){
    const tabs = deepQuery(".tour-tabs");
    let label = null;
    if (tabs){
      const all = deepAll(".bk-tab", tabs);
      for (let i = 0; i < all.length; i++){
        if (/(^|\s)bk-active(\s|$)/.test(all[i].className)){ label = all[i].textContent.trim(); break; }
      }
    }
    window.__dopabaseTour(label && CH[label] ? label : "orientation");
  };

  // Launch policy: ?tour=1 always wins (this is the link the manuscript cites); otherwise the
  // orientation chapter runs once per browser. Storage can be blocked in a cross-origin iframe
  // (HF Spaces embeds, Safari ITP) -- if so, fail closed and simply never auto-run.
  const forced = new URLSearchParams(location.search).get("tour");
  let seen = true;
  try { seen = !!localStorage.getItem(KEY); } catch(e){ seen = true; }
  if (forced === "1" || !seen){
    waitFor(".tour-umap", 20000).then(function(){
      setTimeout(function(){ window.__dopabaseTour("orientation"); }, 400);
    });
  }
})();
"""


def tour_js() -> str:
    """The tour script with its chapter data and version inlined."""
    steps = {k: {"steps": v["steps"]} for k, v in CHAPTERS.items()}
    return (f'const TOUR_VERSION = {json.dumps(TOUR_VERSION)};\n'
            f'const TOUR_CHAPTERS = {json.dumps(steps)};\n' + _JS)


def build_tour_guard():
    """Install the tour CSS/JS, following the same hidden-Div + CustomJS idiom the session and
    scroll guards use. A plain `pn.config.raw_js` append is not reliable here: Panel re-renders the
    template, and the periodic re-trigger below is what guarantees the script lands even if the
    first paint is beaten by a websocket reconnect. The JS itself early-returns once installed."""
    import panel as pn
    from bokeh.models import CustomJS, Div

    if _CSS not in pn.config.raw_css:
        pn.config.raw_css.append(_CSS)

    trigger = Div(text="", visible=False, width=0, height=0)
    trigger.js_on_change("text", CustomJS(code=tour_js()))

    counter = {"n": 0}

    def _install() -> None:
        counter["n"] += 1
        trigger.text = str(counter["n"])

    if getattr(pn.state, "curdoc", None) is not None:
        try:
            pn.state.add_periodic_callback(_install, period=1000, count=3, start=True)
        except Exception:  # noqa: BLE001 - defensive; never block the render
            pass

    return pn.pane.Bokeh(trigger, width=0, height=0, margin=0)


def tour_button(pn, chapter: str = "orientation", **kw):
    """A button that starts `chapter`. Pure client-side: no server round-trip, so it works even
    while a callback is busy."""
    label = CHAPTERS[chapter].get("label", "Tour")
    btn = pn.widgets.Button(name=label, button_type="light", **kw)
    btn.js_on_click(code=f'window.__dopabaseTour && window.__dopabaseTour({json.dumps(chapter)});')
    return btn


# The app already teaches "? in a grey circle = help here" (v3_tabs._header_help / `.dbhelp`).
# The tab tour reuses that exact chip rather than adding a second, competing affordance -- same
# 16px circle, same palette, same hover. Bokeh buttons render inside a shadow root, so this is a
# stylesheet on the widget rather than a rule in the global CSS.
_TAB_HELP_CSS = """
:host { flex: 0 0 auto !important; }
.bk-btn, .bk-btn-group > .bk-btn {
  width: 18px !important; height: 18px !important; min-width: 18px !important;
  padding: 0 !important; margin: 0 !important;
  border-radius: 50% !important; border: 1px solid #cbd5e1 !important;
  background: #f8fafc !important; color: #475569 !important;
  font-size: 11px !important; font-weight: 700 !important; line-height: 1 !important;
  display: flex !important; align-items: center !important; justify-content: center !important;
  box-shadow: none !important; transition: background .12s ease, border-color .12s ease;
}
.bk-btn:hover {
  background: #e8f0fa !important; border-color: #2166ac !important; color: #08306b !important;
}
"""


def tour_tab_button(pn, **kw):
    """The "?" chip at the end of the tab strip. ONE button serves every tab: the chapter is
    resolved in the browser from whichever tab is active, so tabs can be added or reordered
    without touching this."""
    kw.setdefault("name", "?")
    kw.setdefault("description", "Tour this tab")   # native tooltip; the chip itself stays 18px
    kw.setdefault("button_type", "light")
    kw.setdefault("width", 18)
    kw.setdefault("height", 18)
    kw.setdefault("margin", (0, 0, 0, 0))
    kw.setdefault("stylesheets", [_TAB_HELP_CSS])
    btn = pn.widgets.Button(**kw)
    btn.js_on_click(code="window.__dopabaseTourTab && window.__dopabaseTourTab();")
    return btn
