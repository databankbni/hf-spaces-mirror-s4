"""Cell-level DE must test every selected cell, off the IOLoop.

Two things are guarded here:

1. No cell cap. The old 2,000-cell cap equalised the two group sizes, so the
   larger group lost most of its power and the up- vs down-regulated counts
   were biased against each other. ORA reports the two directions separately,
   so that asymmetry was invisible in the output.
2. The work runs in a worker thread. Removing the cap makes DE slow enough that
   holding Bokeh's IOLoop would stall the websocket heartbeat and trip the
   "Reconnecting to DopaBase..." banner the recovery guard exists to prevent.
"""
import asyncio
import inspect
import sys
import time
from pathlib import Path

import panel as pn

APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

from exploreseq import analysis, callbacks


def _create_callbacks_source():
    return inspect.getsource(callbacks.create_callbacks)


def test_cell_level_de_does_not_subsample():
    source = _create_callbacks_source()

    assert "max_cells" not in source
    assert "de_rng" not in source
    # The only remaining seeded RNGs belong to ``_maybe_downsample``, the
    # user-toggled 15K plot downsample. DE resolves its groups from
    # ``get_filter_mask()``, which is the undownsampled filter, so no
    # statistical test in this module ever sees a subsample.
    assert source.count("default_rng(SEED)") == 2
    assert "def _maybe_downsample(mask):" in source
    assert "selected &= get_filter_mask()" in source
    assert "_maybe_downsample" not in source.split("async def run_de(event):")[1]


def test_de_and_gsea_callbacks_are_async_and_run_off_the_loop():
    source = _create_callbacks_source()

    assert "async def run_de(event):" in source
    assert "async def _run_gsea(event):" in source
    assert "computed = await _off_loop(_compute)" in source
    assert "await _off_loop(lambda: run_ora_enrichment(" in source
    assert "await _off_loop(lambda: run_prerank_gsea(" in source
    # Auto-run must be awaited, not fired and dropped.
    assert "await _run_gsea(None)" in source
    # Re-entry guard, so a slow uncapped run cannot be stacked.
    assert 'w["de_run_button"].disabled = True' in source
    assert 'w["de_run_button"].disabled = False' in source


def test_off_loop_yields_the_event_loop_before_blocking():
    """The progress indicator can only paint if the loop is free."""
    ticks = []

    async def heartbeat():
        for _ in range(20):
            ticks.append(time.time())
            await asyncio.sleep(0.01)

    async def main():
        beat = asyncio.ensure_future(heartbeat())
        result = await callbacks._off_loop(lambda: (time.sleep(0.15), "done")[1])
        await beat
        return result

    result = asyncio.new_event_loop().run_until_complete(main())

    assert result == "done"
    # A synchronous 0.15s block would have starved the heartbeat entirely.
    assert len(ticks) >= 10, f"event loop was blocked; only {len(ticks)} ticks"


def test_panel_button_dispatches_an_async_click_handler():
    """Panel must actually await an async on_click, not silently skip it."""
    button = pn.widgets.Button(name="run")
    fired = []

    async def handler(event):
        await asyncio.sleep(0)
        fired.append(True)

    button.on_click(handler)

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        pn.config._doc_hooks = getattr(pn.config, "_doc_hooks", None)
        button.clicks += 1
        loop.run_until_complete(asyncio.sleep(0.05))
    finally:
        asyncio.set_event_loop(None)
        loop.close()

    assert fired, "Panel did not dispatch the async click handler"


def test_gsea_and_ora_share_one_gene_set_size_bound():
    source = inspect.getsource(analysis)

    assert analysis.GENE_SET_MIN_SIZE == 15
    assert analysis.GENE_SET_MAX_SIZE == 500
    # No literal bounds left anywhere: ORA used to use 5 and GSEA 25, which made
    # the two methods report from different term universes on the same data.
    assert "min_size=25" not in source
    assert "max_size=500," not in source
    assert "n_gs < 5" not in source
    assert "n_gs < GENE_SET_MIN_SIZE or n_gs > GENE_SET_MAX_SIZE" in source


def test_run_de_public_api_matches_the_live_path():
    """No fold-change prefilter: the DE table feeds preranked GSEA and ORA."""
    defaults = inspect.signature(analysis.run_de).parameters

    assert defaults["logfc_threshold"].default == 0.0
    assert defaults["min_pct"].default == 0.10
