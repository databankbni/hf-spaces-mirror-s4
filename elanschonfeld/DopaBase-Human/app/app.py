"""DopaBase Human Panel entrypoint.

Integrated human DA atlas explorer:

  - canonical Wilcoxon DE via scanpy (replaces v2's custom Welch t)
  - explicit GSEA organism + method (no silent mouse→human, no auto-switch
    between prerank / ORA)
  - "Yaghmaeian" replaces every "Salmani" label
  - canonical Tirosh gene-set scoring (no silent mean-z-score fallback)

Run on HuggingFace Spaces via::

    panel serve app/app.py --port 7860 --address 0.0.0.0 --allow-websocket-origin=*
"""
import os
import sys
from pathlib import Path

import panel as pn

# Make `from exploreseq import ...` resolve when `panel serve app/app.py`
# is invoked without `pip install -e .`.
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

pn.extension(
    "plotly", "tabulator",
    sizing_mode="stretch_width",
    loading_indicator=True,
)
# Let bokeh re-attach a dropped websocket to the SAME session instead of
# leaving a dead page. bokehjs defaults DocumentConfig.reconnect_session to
# true, but Panel overrides it to `config.reconnect == True`
# (panel/io/handlers.py), and pn.config.reconnect defaults to False -- which is
# why a closed socket here stayed closed for 150s in testing with no retry and
# no new socket. With this on, a browser that freezes the tab and drops the
# connection reconnects on its own; the reload guard becomes the last resort it
# was meant to be rather than the only recovery.
pn.config.reconnect = True

pn.config.loading_spinner = "arc"
pn.config.loading_color = "#27ae60"
pn.config.raw_css.append("""
#header {
    height: 52px !important;
    padding: 10px 12px !important;
}
#content {
    height: calc(100vh - 72px) !important;
}
#sidebar {
    height: calc(100vh - 84px) !important;
}
#header .title,
.app-header .title {
    font-size: 30px !important;
    line-height: 1.2 !important;
    font-weight: 500 !important;
}
#sidebar-button {
    font-size: 34px !important;
}
/* Template content wrapper defaults to grey (#f7f7f7), which shows through the
   tab layouts as an "extra background". Make the main content surface white. */
#main .pn-wrapper, #content .pn-wrapper {
    background: #ffffff !important;
}
""")

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
APP_DIR = Path(__file__).parent
REPO_ROOT = APP_DIR.parent
DEFAULT_DATA_PATH = APP_DIR / "data" / "explorer_consensus_slim.h5ad"
META_PATH = APP_DIR / "data" / "meta.json"
MARKERS_DIR = APP_DIR / "data" / "markers"

# ---------------------------------------------------------------------------
# Optional generic-wrapper mode: when EXPLORESEQ_CONFIG points at a YAML, we
# load that DatasetConfig and let it dictate h5ad path + groupings + palettes
# + tree/programs precompute dirs. When unset, every line below behaves
# identically to the historical DopaBase deployment (HF-identical UI).
# ---------------------------------------------------------------------------
CFG = None
DATA_PATH = DEFAULT_DATA_PATH
_env_cfg = os.environ.get("EXPLORESEQ_CONFIG")
if not _env_cfg:
    _human_cfg = REPO_ROOT / "human_da_atlas.yaml"
    if _human_cfg.is_file():
        _env_cfg = str(_human_cfg)
if _env_cfg:
    from exploreseq.config.loader import load_config            # noqa: E402
    from exploreseq.config.schema import DatasetConfig          # noqa: E402

    _cfg_path = Path(_env_cfg).expanduser()
    if not _cfg_path.is_absolute():
        for _base in (Path.cwd(), REPO_ROOT):
            _candidate = (_base / _cfg_path).resolve()
            if _candidate.exists():
                _cfg_path = _candidate
                break
    _loaded = load_config(_cfg_path)
    if not isinstance(_loaded, DatasetConfig):
        raise TypeError(
            f"{_cfg_path} is a RegistryConfig (multi-dataset); pick one "
            "dataset and point EXPLORESEQ_CONFIG at its YAML.")
    def _resolve_cfg_path(value):
        if value is None or value.is_absolute():
            return value
        for _base in (Path.cwd(), REPO_ROOT, _cfg_path.parent):
            _candidate = (_base / value).resolve()
            if _candidate.exists():
                return _candidate
        return (Path.cwd() / value).resolve()

    # Resolve relative paths the same way the launcher does.
    for _attr in ("h5ad_path", "tree_artifact_dir", "precompute_dir"):
        _v = getattr(_loaded, _attr, None)
        if isinstance(_v, Path):
            setattr(_loaded, _attr, _resolve_cfg_path(_v))
    _sm = _loaded.spatial_meta
    if _sm and _sm.imputation_model_path:
        _sm.imputation_model_path = _resolve_cfg_path(_sm.imputation_model_path)
    CFG = _loaded
    DATA_PATH = CFG.h5ad_path
    # Export tree/programs paths so v3_tabs.py picks them up at import time.
    if CFG.tree_artifact_dir:
        os.environ["EXPLORESEQ_TREE_DIR"] = str(CFG.tree_artifact_dir)
    if CFG.precompute_dir:
        os.environ["EXPLORESEQ_PROG_DIR"] = str(Path(CFG.precompute_dir) / "gene_programs")
    print(f"[exploreseq] loaded DatasetConfig: {CFG.name} ({DATA_PATH})")

# ---------------------------------------------------------------------------
# Build the explorer (shared with the single-process launch wizard via
# exploreseq.explorer.build_explorer_page).
# ---------------------------------------------------------------------------
from exploreseq.explorer import build_explorer_page          # noqa: E402
from exploreseq.scroll_memory import build_scroll_memory_guard  # noqa: E402
from exploreseq.session_recovery import build_session_recovery_guard  # noqa: E402
from exploreseq.tour import build_tour_guard  # noqa: E402


def app_page():
    """Build the explorer page for the env-selected dataset (or DopaBase
    default when EXPLORESEQ_CONFIG is unset)."""
    return build_explorer_page(CFG, DATA_PATH)


_page = app_page()
_session_guard = build_session_recovery_guard()
_tour_guard = build_tour_guard()
_scroll_guard = build_scroll_memory_guard()
_main_column = _page.main[-1]
if hasattr(_main_column, "insert"):
    _main_column.insert(0, _session_guard)
    _main_column.insert(0, _scroll_guard)
    _main_column.insert(0, _tour_guard)
else:
    _page.sidebar.append(_session_guard)
    _page.sidebar.append(_scroll_guard)
    _page.sidebar.append(_tour_guard)
_page.servable()
