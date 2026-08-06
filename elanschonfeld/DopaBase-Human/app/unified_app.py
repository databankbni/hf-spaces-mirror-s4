"""Single-process launch: the wizard and the explorer in ONE server, ONE tab.

`exploreseq launch <h5ad>` serves this. First load shows the configuration
wizard; when the user clicks Run, precompute streams into an in-page progress
log, then the wizard writes a "ready" marker and reloads the SAME tab — and on
reload this app serves the explorer (a Panel template, which must be the page
root, hence reload rather than in-place swap).

Env in: EXPLORESEQ_CFG_DRAFT (inferred draft cfg), EXPLORESEQ_H5AD (raw file),
EXPLORESEQ_READY_FILE (marker the wizard writes on completion),
EXPLORESEQ_OUT_ROOT (optional precompute root).
"""
import json
import os
import sys
from pathlib import Path

import panel as pn

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

pn.extension("plotly", "tabulator", sizing_mode="stretch_width",
             loading_indicator=True)


def app():
    from exploreseq.config.loader import load_config

    ready = Path(os.environ["EXPLORESEQ_READY_FILE"])

    # Second load (after Run): precompute is done -> serve the explorer.
    if ready.exists():
        from exploreseq.explorer import build_explorer_page
        cfg_path = json.loads(ready.read_text())["cfg_path"]
        return build_explorer_page(load_config(cfg_path))

    # First load: the configuration wizard.
    import anndata as ad
    from exploreseq.config_page import build_config_page

    draft = Path(os.environ["EXPLORESEQ_CFG_DRAFT"])
    h5ad = Path(os.environ["EXPLORESEQ_H5AD"])
    out_root = os.environ.get("EXPLORESEQ_OUT_ROOT")
    cfg = load_config(draft)
    adata = ad.read_h5ad(h5ad)            # in memory: wizard needs real .X for QC

    def _on_complete(cfg_path):
        ready.write_text(json.dumps({"cfg_path": str(cfg_path)}))
        # Reload the same tab; the branch above then serves the explorer.
        pn.state.location.reload = True

    return build_config_page(
        cfg, adata, h5ad,
        out_root=Path(out_root) if out_root else None,
        on_complete=_on_complete)


app().servable()
