"""Recover Panel sessions after a browser tab is suspended or a laptop sleeps."""

from __future__ import annotations

import time

import panel as pn
from bokeh.events import DocumentReady
from bokeh.models import CustomJS, Div


SESSION_RECOVERY_JS = r"""
if (window.__dopabaseSessionRecoveryInstalled) {
  return;
}
window.__dopabaseSessionRecoveryInstalled = true;

// Try to keep the tab OUT of the browser's background-freezing in the first
// place, so there is nothing to recover from. Chromium freezes an eligible
// hidden tab after roughly five minutes and the websocket dies with it; the
// server never drops a quiet client (bokeh's keep-alive job only reaps sockets
// that are already closed), so freezing is the whole cause.
//
// A page holding a Web Lock is on Chromium's documented exemption list, since
// freezing a lock holder could stall other tabs waiting on it. The lock is
// SHARED so a second DopaBase tab holds it too rather than queueing forever
// behind an exclusive one and getting no protection. This is invisible to the
// user, unlike the silent-audio trick, which lights up the tab's audio
// indicator. It is a hint, not a guarantee: browsers may still freeze or
// discard under memory pressure, which is what the recovery below is for.
try {
  if (navigator.locks && navigator.locks.request) {
    navigator.locks.request(
      "dopabase-session-keepalive",
      {mode: "shared"},
      () => new Promise(() => {}));
    window.__dopabaseKeepAliveLock = true;
  }
} catch (_error) {
  /* Web Locks unavailable; recovery below still covers us. */
}

let lostConnection = null;
let reloadTimer = null;

function banner(message) {
  let element = document.getElementById("dopabase-session-recovery");
  if (message === null) {
    if (element) element.remove();
    return;
  }
  if (!element) {
    element = document.createElement("div");
    element.id = "dopabase-session-recovery";
    element.setAttribute("role", "status");
    element.style.cssText = [
      "position:fixed", "right:16px", "top:64px", "z-index:100000",
      "padding:9px 12px", "border-radius:7px", "font:600 12px Inter,sans-serif",
      "color:#ffffff", "background:#8a4b08", "box-shadow:0 2px 8px rgba(0,0,0,.25)"
    ].join(";");
    document.body.appendChild(element);
  }
  element.textContent = message;
}

function reloadOnce() {
  const now = Date.now();
  const last = Number(sessionStorage.getItem("dopabaseRecoveryReload") || 0);
  if (now - last < 60000) return;
  sessionStorage.setItem("dopabaseRecoveryReload", String(now));
  // Leave a note for the page we are about to become. A recovery reload starts
  // a NEW server session, so the reader's colouring, filters and gene inputs
  // are back at defaults. Coming back to a silently reset view and not knowing
  // it reset is worse than being told.
  try {
    sessionStorage.setItem("dopabaseRecoveryNotice", "1");
  } catch (_error) { /* private mode; the reload still happens */ }
  banner("Restoring the DopaBase session...");
  window.location.reload();
}

// Report a reset that already happened, once, and let the reader dismiss it.
try {
  if (sessionStorage.getItem("dopabaseRecoveryNotice")) {
    sessionStorage.removeItem("dopabaseRecoveryNotice");
    setTimeout(() => {
      banner("Connection was lost, so DopaBase reloaded. "
             + "Your view is back to its defaults. (click to dismiss)");
      const element = document.getElementById("dopabase-session-recovery");
      if (element) {
        element.style.cursor = "pointer";
        element.style.background = "#1f4d7a";
        element.addEventListener("click", () => banner(null));
        setTimeout(() => {
          const still = document.getElementById("dopabase-session-recovery");
          if (still && still.textContent.indexOf("defaults") !== -1) banner(null);
        }, 15000);
      }
    }, 1500);
  }
} catch (_error) { /* sessionStorage unavailable */ }

// MEASURED: Panel/Bokeh does not re-open a dropped websocket in this app.
// With this guard disabled entirely, a closed socket stayed closed for 150s --
// no retry, no new socket, no client_reconnected. Reloading is therefore the
// ONLY recovery, so waiting a long time before it just leaves a dead page on
// screen. Reload promptly, but only once the server actually answers, so the
// reload never lands on a restarting server or a dropped network and turns a
// recoverable blip into a browser error page.
// Covers bokeh's own retry ladder (0+2+4+8+16s) plus a margin.
const RECONNECT_GRACE_MS = 25000;
const RECOVERY_PROBE_MS = 2000;
const RECOVERY_MAX_PROBES = 90;   // ~3 minutes of patience

async function reloadWhenServerAnswers(attempt) {
  if (lostConnection === null) return;              // recovered after all
  if (document.visibilityState !== "visible") return;  // resume on return
  if (navigator.onLine === false) {
    scheduleProbe(attempt + 1);
    return;
  }
  try {
    const response = await fetch(window.location.href,
                                 {method: "HEAD", cache: "no-store"});
    if (response && (response.ok || response.status === 405)) {
      reloadOnce();
      return;
    }
  } catch (_error) {
    /* server not back yet */
  }
  scheduleProbe(attempt + 1);
}

function scheduleProbe(attempt) {
  if (attempt > RECOVERY_MAX_PROBES) return;
  clearTimeout(reloadTimer);
  reloadTimer = setTimeout(() => reloadWhenServerAnswers(attempt),
                           RECOVERY_PROBE_MS);
}

function scheduleReload(delay) {
  clearTimeout(reloadTimer);
  reloadTimer = setTimeout(() => reloadWhenServerAnswers(0), delay);
}

// Only tell the user about a disconnect once recovery has actually FAILED to
// finish quickly. Chrome freezes a backgrounded tab and the socket dies with
// it -- nothing on the page can stop that -- but the server holds the session
// for an hour, so reconnecting reattaches to the same session with state
// intact, usually in well under a second. Announcing every one of those made
// the app look like it was dropping constantly when nothing was actually lost.
const BANNER_DELAY_MS = 2500;
let bannerTimer = null;

function announceLater(message) {
  clearTimeout(bannerTimer);
  bannerTimer = setTimeout(() => {
    if (lostConnection !== null) banner(message);
  }, BANNER_DELAY_MS);
}

function silence() {
  clearTimeout(bannerTimer);
  bannerTimer = null;
  banner(null);
}

function forceReconnect() {
  if (lostConnection === null || document.visibilityState !== "visible") return;
  announceLater("Reconnecting to DopaBase...");
  // Do NOT call lostConnection.reconnect() here. With pn.config.reconnect on,
  // bokeh has ALREADY scheduled its own retry by the time this event reaches
  // us (connection_lost carries timeout: 0, i.e. "retrying now"), and
  // ClientConnection.connect() throws "Already connected" if a socket is
  // pending. Racing bokeh's own retry is what made recovery intermittent:
  // identical drops sometimes reconnected and sometimes did not. Observe only,
  // and keep the reload below as the fallback if every bokeh attempt fails.
  // Bokeh retries the socket itself at 0s, 2s, 4s, 8s and 16s (5 attempts,
  // bokehjs ClientConnection._reconnect_delay) once pn.config.reconnect is on,
  // and a successful retry re-attaches the SAME session with state intact.
  // Reloading before that sequence finishes throws away a recovery that was
  // about to happen -- at a 4s fallback the reload won every time. Wait out the
  // whole sequence; client_reconnected cancels this the moment bokeh wins.
  scheduleReload(RECONNECT_GRACE_MS);
}

const docs = (window.Bokeh && window.Bokeh.documents) || [];
for (const doc of docs) {
  doc.on_event("connection_lost", (_sender, event) => {
    lostConnection = event;
    if (document.visibilityState === "visible") {
      if (event.timeout == null) forceReconnect();
      else {
        announceLater("Connection paused. Reconnecting...");
        // Bokeh advertised its own retry time; give that a chance, then
        // probe-and-reload rather than waiting out a full 35s of dead page.
        scheduleReload(Math.max(RECONNECT_GRACE_MS,
                                (event.timeout || 0) + 3000));
      }
    }
    // Hidden: stay silent. The visibilitychange handler reconnects on return,
    // which is the only moment the user could see a banner anyway.
  });
  doc.on_event("client_reconnected", () => {
    lostConnection = null;
    clearTimeout(reloadTimer);
    silence();
  });
}

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState !== "visible") {
    graceUntil = 0;
    return;
  }
  if (lostConnection !== null) forceReconnect();
  // Start the grace window fresh on this wake rather than judging the session
  // by silence that accrued while the tab was frozen. See checkLiveness.
  graceUntil = 0;
  checkLiveness();
});
window.addEventListener("online", forceReconnect);
window.addEventListener("pageshow", forceReconnect);

// A HALF-OPEN socket never fires connection_lost: the browser still believes it
// is connected, the server has already dropped the session, and every click
// disappears into it. That is the "any tab stays blank until I reload" report --
// it is not slow data, it is a dead session. So do not trust connection_lost as
// the only signal; watch a heartbeat the SERVER drives and treat silence as
// death. `lastBeat` is bumped from python via a periodic callback.
window.__dopabaseBeat = window.__dopabaseBeat || Date.now();
const BEAT_SILENCE_MS = 70000;    // > 4 missed 15s beats
const VISIBLE_GRACE_MS = 45000;   // 3 beats to arrive after the tab wakes
let graceUntil = 0;

function checkLiveness() {
  if (document.visibilityState !== "visible") return;
  const now = Date.now();
  const silent = now - (window.__dopabaseBeat || 0);
  if (silent <= BEAT_SILENCE_MS) {
    graceUntil = 0;               // beats flowing; nothing to prove
    return;
  }
  // Silence accrued while the tab was BACKGROUNDED proves nothing. Browsers
  // freeze background tabs: the beats were never delivered, not never sent, so
  // any tab left in the background longer than BEAT_SILENCE_MS looks dead the
  // instant it is focused. Reloading on that is a false positive that throws
  // away the user's work. Require the silence to persist while the tab is
  // VISIBLE -- a live socket delivers its queued beat within one interval.
  if (graceUntil === 0) {
    graceUntil = now + VISIBLE_GRACE_MS;
    return;
  }
  if (now < graceUntil) return;
  banner("DopaBase session expired. Reloading...");
  reloadOnce();
}
setInterval(checkLiveness, 20000);
"""


#: How often the server proves it is still attached to this session.
HEARTBEAT_MS = 15000

#: Period for the early beats, which exist to install the browser-side guard
#: rather than to prove liveness.
FIRST_BEAT_MS = 1000

#: How many of those fast beats to send. Must cover the whole realistic
#: websocket-attach window, since beats written before the browser attaches are
#: folded into the initial document and never delivered as changes.
RAMP_BEATS = 45


def build_session_recovery_guard() -> pn.pane.Bokeh:
    """Return a hidden browser-side reconnect guard.

    Two mechanisms. `connection_lost` handles a socket that closes cleanly. The
    server-driven heartbeat below handles the case that actually bites: a
    half-open socket, where no close event ever arrives, the page looks fine and
    every interaction hangs until the user reloads by hand.
    """

    heartbeat = Div(text="", visible=False, width=0, height=0)
    # DocumentReady does NOT fire for a Div inside a pn.pane.Bokeh: verified in
    # the running app, where window.__dopabaseSessionRecoveryInstalled was still
    # undefined minutes after load, i.e. the reconnect guard had never installed
    # at all. Property-change callbacks DO fire, so install from the heartbeat.
    heartbeat.js_on_event(
        DocumentReady,
        CustomJS(code=SESSION_RECOVERY_JS),
    )
    # Each server tick changes `text` and Bokeh pushes it to the browser. Stamp
    # the arrival BEFORE running the installer, which early-returns once it has
    # installed, so every tick refreshes liveness and the first tick installs.
    heartbeat.js_on_change(
        "text",
        CustomJS(code="window.__dopabaseBeat = Date.now();\n" + SESSION_RECOVERY_JS),
    )

    def _beat() -> None:
        heartbeat.text = str(int(time.time() * 1000))

    # ONLY inside a live session. `panel serve --warm` executes this module once
    # at startup with no curdoc; a callback registered then is attached to no
    # session, is never torn down, and duplicates on every later warm execution.
    # Session-scoped callbacks are cleaned up when the session is destroyed.
    if getattr(pn.state, "curdoc", None) is not None:
        try:
            # The guard installs from the FIRST beat DELIVERED to the browser,
            # so the session is unprotected until one arrives. Three fast beats
            # is not enough: a `text` write that happens before the websocket
            # attaches is folded into the initial document pull and never sent
            # as a change, so on a slow attach all three are consumed and the
            # install falls back to the next 15 s beat -- measured at 15.0-15.5 s
            # (attach at 9.5 s) and 30.1-30.2 s (attach at 24.5 s). If the socket
            # dies in that window the guard never installs at all and the page is
            # silently dead. The app ships ~9 MB of JS before the socket opens,
            # so a late attach is ordinary on a cold remote load, not exotic.
            # Keep ticking every second through the whole plausible attach
            # window: whenever the browser attaches, the next tick is <= 1 s away.
            pn.state.add_periodic_callback(
                _beat, period=FIRST_BEAT_MS, count=RAMP_BEATS, start=True)
            pn.state.add_periodic_callback(_beat, period=HEARTBEAT_MS, start=True)
        except Exception:  # noqa: BLE001 - defensive; never block the render
            pass

    return pn.pane.Bokeh(heartbeat, width=0, height=0, margin=0)
