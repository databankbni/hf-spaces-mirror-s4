from pathlib import Path
import inspect
import shutil
import subprocess
import sys

import pytest

from bokeh.models import Div


APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

from exploreseq.session_recovery import (  # noqa: E402
    SESSION_RECOVERY_JS,
    build_session_recovery_guard,
)


def test_session_recovery_handles_tab_resume_and_exhausted_reconnects():
    assert 'doc.on_event("connection_lost"' in SESSION_RECOVERY_JS
    assert 'doc.on_event("client_reconnected"' in SESSION_RECOVERY_JS
    assert 'document.addEventListener("visibilitychange"' in SESSION_RECOVERY_JS
    assert "lostConnection.reconnect()" in SESSION_RECOVERY_JS
    assert "window.location.reload()" in SESSION_RECOVERY_JS


def test_session_recovery_guard_installs_on_document_ready():
    pane = build_session_recovery_guard()
    assert isinstance(pane.object, Div)
    callbacks = pane.object.js_event_callbacks
    assert list(callbacks) == ["document_ready"]
    assert len(callbacks["document_ready"]) == 1


def test_recovery_heartbeat_is_session_scoped_so_warm_cannot_duplicate_it():
    """A half-open socket fires no connection_lost, so liveness needs a
    server-driven heartbeat. It must be registered ONLY inside a live session:
    `panel serve --warm` executes this module with no curdoc, and a callback
    registered then attaches to no session and is never torn down.
    """
    source = inspect.getsource(build_session_recovery_guard)

    assert "add_periodic_callback" in source
    assert 'getattr(pn.state, "curdoc", None) is not None' in source
    # the guard must come BEFORE the registration
    assert source.index("curdoc") < source.index("add_periodic_callback")


def test_recovery_guard_builds_without_a_session_and_registers_nothing():
    import panel as pn

    assert getattr(pn.state, "curdoc", None) is None, "test assumes no live session"
    before = len(getattr(pn.state, "_periodic", {}) or {})
    build_session_recovery_guard()
    after = len(getattr(pn.state, "_periodic", {}) or {})
    assert after == before, "no periodic callback may be registered outside a session"


def test_client_treats_heartbeat_silence_as_a_dead_session():
    assert "__dopabaseBeat" in SESSION_RECOVERY_JS
    assert "checkLiveness" in SESSION_RECOVERY_JS
    assert "BEAT_SILENCE_MS" in SESSION_RECOVERY_JS


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_backgrounded_tab_is_not_mistaken_for_a_dead_session(tmp_path):
    """Drive the real guard through background/focus timelines.

    A source grep cannot catch this: the guard read "correct" while reloading a
    perfectly healthy session every time the tab had been in the background
    longer than BEAT_SILENCE_MS, because browsers freeze background tabs and the
    heartbeat was queued rather than lost. Against the pre-fix source this
    harness reports 6 reloads across 6 background/focus cycles; it must be 0,
    while a session that is genuinely dead still reloads exactly once.
    """
    script = tmp_path / "recovery.js"
    script.write_text(SESSION_RECOVERY_JS)

    harness = Path(__file__).resolve().parent / "js" / "recovery_harness.mjs"
    proc = subprocess.run(
        ["node", str(harness), str(script)],
        capture_output=True, text=True, timeout=180,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "ALL PASS" in proc.stdout
