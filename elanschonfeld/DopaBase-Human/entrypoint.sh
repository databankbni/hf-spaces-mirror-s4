#!/usr/bin/env bash
set -e
export HF_HUB_DISABLE_TELEMETRY=1

# Download the browser h5ad (272 MB) from the dataset repo into a writable dir,
# then point the config at it. /tmp is writable for the HF Spaces user.
python - <<'PY'
import os
from huggingface_hub import HfApi, hf_hub_download
repo = os.environ.get("DATA_REPO", "elanschonfeld/dopabase-human-data")
p = hf_hub_download(repo_id=repo, filename="human_da_browser.h5ad",
                   repo_type="dataset", local_dir="/tmp/data")
# ALRA factors must sit next to the h5ad so the live app finds them
try:
    hf_hub_download(repo_id=repo, filename="alra_factors.npz",
                   repo_type="dataset", local_dir="/tmp/data")
    print("[entrypoint] ALRA factors downloaded")
except Exception as e:
    print("[entrypoint] no ALRA factors:", e)
# Recorded donor-pseudobulk mouse-to-human correspondence, read next to the
# h5ad by the Cross-dataset/species tab.
for _fn in ("crossspecies_correspondence_scores.csv",
            "crossspecies_correspondence_links.csv",
            # Spatial view: AHBA microarray midbrain punches in MNI152 space.
            # ahba_midbrain_expr.npz also GATES the view (layout._should_show_tab).
            "ahba_midbrain_punches.parquet", "ahba_midbrain_expr.npz",
            "ahba_midbrain_t1.npz",
            # Druggable Circuits tab (WiP): FDA receptor / drug / occupancy.
            "fda_receptors.csv", "fda_drugs.csv", "fda_occupancy.csv"):
    try:
        hf_hub_download(repo_id=repo, filename=_fn,
                       repo_type="dataset", local_dir="/tmp/data")
        print("[entrypoint] downloaded", _fn)
    except Exception as e:
        print("[entrypoint] no", _fn, ":", e)
# Compact FDA x disease atlas tables. These are data-repository artifacts, not
# part of the application image.
for _fn in (
        "fda_disease_atlas/atlas_evidence.parquet",
        "fda_disease_atlas/fda_targets.parquet",
        "fda_disease_atlas/fda_substance_target_evidence.parquet",
        "fda_disease_atlas/fda_regulatory_products.parquet"):
    try:
        hf_hub_download(repo_id=repo, filename=_fn,
                        repo_type="dataset", local_dir="/tmp/data")
        print("[entrypoint] downloaded", _fn)
    except Exception as e:
        print("[entrypoint] no", _fn, ":", e)
# Versioned v2 release. Load the release bootstrapper BY FILE PATH under a
# throwaway package, so we never import the `app`/`exploreseq` application
# package (whose module init eagerly opens the browser h5ad from the build-time
# config path and would fail before the config is rewritten below). Then
# download one immutable repository revision, validate every table, and
# atomically expose the directory for the FDA atlas.
_atlas_revision = None
try:
    import sys, importlib.util, types
    _rb_base = os.path.abspath("app/exploreseq")
    for _pk, _pth in (("_fda_boot", _rb_base),
                      ("_fda_boot.pages", os.path.join(_rb_base, "pages"))):
        _pkg = types.ModuleType(_pk); _pkg.__path__ = [_pth]; sys.modules[_pk] = _pkg
    def _load_by_path(_name, _file):
        _spec = importlib.util.spec_from_file_location(_name, _file)
        _mod = importlib.util.module_from_spec(_spec)
        sys.modules[_name] = _mod
        _spec.loader.exec_module(_mod)
        return _mod
    _load_by_path("_fda_boot.pages.atlas_data",
                  os.path.join(_rb_base, "pages", "atlas_data.py"))
    _rb = _load_by_path("_fda_boot.release_bootstrap",
                        os.path.join(_rb_base, "release_bootstrap.py"))
    _release = _rb.materialize_public_release(
        repo_id=repo,
        destination="/tmp/data/fda_atlas_v2",
        api=HfApi(),
        downloader=hf_hub_download,
    )
    _atlas_revision = _release["repository_revision"]
    print("[entrypoint] validated v2", _release["release_id"],
          _release["repository_revision"], len(_release["tables"]), "tables")
except Exception as e:
    print("[entrypoint] no complete fda_atlas_v2 release:", repr(e))

# Small derived runtime indexes that are deliberately outside the validated core
# release manifest.
# MUST be fetched AFTER materialize_public_release: that function atomically REPLACES the
# whole /tmp/data/fda_atlas_v2 directory (os.replace of a staged dir), so anything written
# there beforehand is silently moved aside and the table would vanish with no error.
for _fn in (
        # 511 genes = 504 reciprocal 1:1 + 7 paralog-pooled.
        "fda_atlas_v2/crossspecies_conservation.parquet",
        # 492 reciprocal 1:1 human-rhesus orthologs, classified with the same
        # formal conservation framework used for mouse.
        "fda_atlas_v2/rhesus_conservation.parquet",
        # One compact FDA indications_and_usage excerpt per active moiety. This
        # prevents a 295 MB label-section scan when the Drug view first opens.
        "fda_atlas_v2/active_moiety_indication_excerpts.parquet",
        # Deduplicated B3DB BBB/logBB evidence per active moiety.
        "fda_atlas_v2/active_moiety_cns_summary.parquet",
        # Representative marketed product and approval metadata per moiety.
        "fda_atlas_v2/active_moiety_product_summary.parquet",
        # Runtime evidence used by subtype, cross-species, genetics, and
        # brain-region dossier panels.
        "fda_atlas_v2/scdrs_percell_browser.parquet",
        "fda_atlas_v2/brainwide_region_contrasts_fda.parquet",
        "fda_atlas_v2/open_targets_genetics_evidence_coverage.parquet",
        "fda_atlas_v2/open_targets_genetics_trait_coverage.parquet",
        "fda_atlas_v2/open_targets_genetics_loci.parquet",
        "fda_atlas_v2/human_target_gene_registry.parquet",
        # Frozen FDA-label and ClinicalTrials.gov concordance. These are kept
        # outside the validated core release, but the public dossiers require
        # all three together and fail closed if they are absent.
        "fda_atlas_v2/drug_trial_phase.parquet",
        "fda_atlas_v2/drug_trial_evidence.parquet",
        "fda_atlas_v2/drug_clinical_concordance.parquet"):
    try:
        if not _atlas_revision:
            raise RuntimeError("validated v2 release revision is unavailable")
        hf_hub_download(repo_id=repo, filename=_fn,
                        repo_type="dataset", revision=_atlas_revision,
                        local_dir="/tmp/data")
        print("[entrypoint] downloaded", _fn)
    except Exception as e:
        print("[entrypoint] no", _fn, ":", e)
import yaml
cfg_path = os.environ["EXPLORESEQ_CONFIG"]
cfg = yaml.safe_load(open(cfg_path))
cfg["h5ad_path"] = p
out = "/tmp/human_da_atlas.yaml"
yaml.safe_dump(cfg, open(out, "w"))
print("[entrypoint] data:", p)
print("[entrypoint] config:", out)
PY

export EXPLORESEQ_CONFIG=/tmp/human_da_atlas.yaml
export FDA_ATLAS_DIR=/tmp/data/fda_disease_atlas
export FDA_ATLAS_V2_DIR=/tmp/data/fda_atlas_v2
export DOPABASE_PREWARM_FDA=1
# --keep-alive: Bokeh pings the browser every 10s. Without it an idle WebSocket is closed by
#   the HF Spaces proxy, and because each tab's content is built server-side and pushed over
#   that socket, switching tabs after idling rendered NOTHING until a full page reload.
# --unused-session-lifetime: preserve a disconnected session long enough for the
#   browser-side recovery guard to reconnect after tab suspension or laptop sleep.
# --session-token-expiration: the session token embeds session_expiry = issue
#   time + this value, and bokeh REFUSES any websocket presented after it
#   (server/views/ws.py: "Token is expired"). At the 300s default, a tab open
#   longer than five minutes can never re-attach: the browser freezes the tab,
#   the socket dies, bokeh retries, and the server rejects the retry -- which is
#   exactly the "leave for ~5 min and it breaks" report. Must comfortably exceed
#   how long a tab may sit open, so 24h.
exec python -m panel serve app/app.py \
    --port 7860 --address 0.0.0.0 \
    --allow-websocket-origin '*' --num-procs 1 \
    --warm \
    --keep-alive 10000 \
    --session-token-expiration 86400 \
    --unused-session-lifetime 3600000 \
    --check-unused-sessions 60000
