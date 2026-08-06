# FROZEN: this app code is independent of `exploreseq`

`hf_space/app/exploreseq/` is a **frozen, vendored snapshot** of the exploreseq
Panel app, pinned to what the DopaBase-Human Space needs. The Docker image
installs from THIS copy (`pip install -e . --no-deps`) and serves it; nothing
here is pulled from the live `exploreseq` repo at runtime.

## Do NOT re-sync from `exploreseq`

Do not copy files from `exploreseq/app/exploreseq/` into this folder. The two
have intentionally diverged: `exploreseq` is a fast-moving generic tool (SPA
frontend, graph autopilot, annotation/report features) whose modules add imports
this Space doesn't vendor. Copying a newer file in (e.g. `callbacks.py`) drags in
those imports and breaks the Space at launch — that is exactly what happened on
2026-06-19 (`callbacks.py` started importing `pseudobulk_deseq2_de` / `report` /
`de_guardrails`, none of which are vendored here).

## How to change the human atlas

Edit the files in `hf_space/app/exploreseq/` **directly**, then upload to the
Space (`huggingface_hub.upload_file` / `upload_folder`, repo
`elanschonfeld/DopaBase-Human`). Verify before deploy by BUILDING the explorer
against this copy, not just checking that the server returns HTTP 200 (the import
error surfaces in the per-session app handler, not at server boot):

```bash
cd hf_space/app
python - <<'PY'
import sys, yaml; sys.path.insert(0, ".")
from exploreseq.config.schema import DatasetConfig
from exploreseq.explorer import _inject_family_anxa1, META_PATH, MARKERS_DIR
from exploreseq.data import create_data_loader
from exploreseq.widgets import create_widgets
from exploreseq.callbacks import create_callbacks
from exploreseq.layout import build_layout
cfg = DatasetConfig(**yaml.safe_load(open("../human_da_atlas.yaml")))
ld, gg, ga, lmno, lmg = create_data_loader(cfg.h5ad_path, META_PATH, MARKERS_DIR, cfg=cfg)
data = ld(); _inject_family_anxa1(data, cfg)
w = create_widgets(data, cfg=cfg); cb = create_callbacks(data, w, gg, ga, cfg=cfg)
build_layout(w, cb, lmno(), lmg, data=data, cfg=cfg, get_gene_expression=gg, get_alra_expression=ga)
print("BUILD OK")
PY
```

The data (h5ad, meshes, projection artifacts, and compact FDA atlas Parquet
tables) lives in the dataset repo `elanschonfeld/dopabase-human-data` and is
downloaded by `entrypoint.sh`. The exploratory v1 FDA tab still reads the
`fda_disease_atlas/` prefix. The first-class `/atlas` workspace reads only the
versioned `fda_atlas_v2/` release and its manifest. For local validation, set
`FDA_ATLAS_V2_DIR` to a release directory. Missing v2 tables must render an
explicit incomplete-release state rather than falling back to v1 results.
Public startup pins one immutable dataset commit,
requires a released and ready manifest, validates every declared Parquet hash,
row count, and schema status in staging, and publishes the directory atomically.
