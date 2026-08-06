"""Keep the reader's place in the page when the bottom tabs are switched.

Switching a bottom tab swaps the panel's contents. For the moment the new tab
is still building, the scroller (`div.main`) has almost nothing in it, so its
scrollHeight collapses to about its clientHeight and the browser clamps
scrollTop to 0. The new content then renders underneath a page that is now
scrolled to the top, and the reader has to scroll back down every single time.

Measured before this guard: scroll `div.main` to 500, click any tab, scrollTop
is 0 at +1s and still 0 at +7s, for every tab.

The fix records the reader's position from genuine input events (never from the
programmatic clamp, which is exactly what we are undoing) and reapplies it for
a short window after a tab click, clamped to whatever the new tab can offer.
Any real scroll during that window cancels the restore, so this can never fight
the reader for control of the page.
"""

from __future__ import annotations

import panel as pn
from bokeh.models import CustomJS, Div


#: How long to keep reapplying the saved position after a tab click. Tabs that
#: build server-side settle well inside this; it is a ceiling, not a delay.
RESTORE_WINDOW_MS = 2000


SCROLL_MEMORY_JS = r"""
if (window.__dopabaseScrollMemoryInstalled) {
  return;
}
window.__dopabaseScrollMemoryInstalled = true;

const scroller = () => document.querySelector("div.main");

let saved = 0;          // the position the READER chose, not where we last put them
let restoring = null;
let lastClamp = null;   // the value our own restore last forced

// `saved` must survive a visit to a SHORTER tab. Recording whatever scrollTop
// happens to be at the next tab click overwrote the reader's real position with
// our own clamp: scroll to 454, visit a tab whose max is 165 (correctly clamped),
// come back and 454 is gone forever because 165 got recorded as the intent.
// So ignore any position equal to the clamp we just applied, and ignore
// everything while our restore is running.
function remember() {
  const element = scroller();
  if (!element || restoring !== null) return;
  const top = element.scrollTop;
  if (lastClamp !== null && Math.abs(top - lastClamp) <= 1) return;
  saved = top;
  lastClamp = null;
}
// `scroll` covers scrollbar dragging, which the gesture events miss.
for (const type of ["wheel", "touchmove", "keydown", "scroll"]) {
  document.addEventListener(type, remember, true);
}

function cancel() {
  if (restoring !== null) {
    cancelAnimationFrame(restoring);
    restoring = null;
  }
}

function restore() {
  const element = scroller();
  if (!element || saved <= 0) return;
  const deadline = Date.now() + RESTORE_WINDOW_MS;
  cancel();
  const step = () => {
    const target = Math.min(saved, element.scrollHeight - element.clientHeight);
    if (target > 0 && Math.abs(element.scrollTop - target) > 1) {
      element.scrollTop = target;
    }
    lastClamp = target;
    if (Date.now() < deadline) {
      restoring = requestAnimationFrame(step);
    } else {
      restoring = null;
    }
  };
  restoring = requestAnimationFrame(step);
}

// A real scroll gesture during the restore window means the reader has taken
// over; stop reapplying immediately.
for (const type of ["wheel", "touchmove"]) {
  document.addEventListener(type, () => { if (restoring !== null) cancel(); }, true);
}

// Tab headers live inside Bokeh shadow roots, so composedPath is the only way
// to see them from a document-level listener (Element.closest cannot cross a
// shadow boundary).
document.addEventListener("pointerdown", (event) => {
  const path = event.composedPath ? event.composedPath() : [];
  const onTab = path.some(
    (node) => node && node.classList && node.classList.contains("bk-tab"));
  if (!onTab) return;
  // `saved` is already current from the scroll listeners above; re-reading it
  // here is what used to overwrite the reader's position with our own clamp.
  // The swap happens after this event; reapply once it has.
  setTimeout(restore, 0);
}, true);
"""


def build_scroll_memory_guard() -> pn.pane.Bokeh:
    """Return a hidden pane that installs the tab-scroll guard in the browser.

    Installed from a property change for the same reason the session-recovery
    guard is: DocumentReady does not fire for a Div inside a pn.pane.Bokeh in
    this app, so a property change is the only reliable trigger.
    """
    trigger = Div(text="", visible=False, width=0, height=0)
    trigger.js_on_change(
        "text",
        CustomJS(code=f"const RESTORE_WINDOW_MS = {RESTORE_WINDOW_MS};\n"
                      + SCROLL_MEMORY_JS),
    )

    counter = {"n": 0}

    def _install() -> None:
        counter["n"] += 1
        trigger.text = str(counter["n"])

    if getattr(pn.state, "curdoc", None) is not None:
        try:
            # A few attempts, then stop: the JS early-returns once installed.
            pn.state.add_periodic_callback(_install, period=1000, count=3,
                                           start=True)
        except Exception:  # noqa: BLE001 - defensive; never block the render
            pass

    return pn.pane.Bokeh(trigger, width=0, height=0, margin=0)
