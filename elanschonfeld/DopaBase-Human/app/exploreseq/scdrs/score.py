"""Score scDRS for chosen traits and write results into ``adata.obs``.

Faithful to the lab's validated scoring (run_scdrs_per_trait.py; PD cell-level
r=0.9939 vs eLife): ``scdrs.preprocess`` (mean/var bins) then
``scdrs.score_cell`` with ``ctrl_match_key='mean_var'``, ``n_ctrl=1000``,
``weight_opt='vs'``. Human gene sets are mapped to the dataset's species via
``scdrs.util.load_gs(dst_species=...)``.

Each trait writes two columns: ``scdrs_{trait}_zscore`` and
``scdrs_{trait}_norm_score`` (the names the explorer's scDRS tab reads).
"""
from __future__ import annotations

from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd
import scipy.sparse as sp


def _scoring_view(adata: ad.AnnData) -> ad.AnnData:
    """A lightweight AnnData on the log-normalised matrix (scDRS's recommended
    input), with the same cell/gene names, that we can preprocess without
    touching the real processed object."""
    X = adata.layers["lognorm"] if "lognorm" in adata.layers else adata.X
    X = X.toarray() if sp.issparse(X) else np.asarray(X)
    return ad.AnnData(
        X=np.asarray(X, dtype=np.float32),
        obs=pd.DataFrame(index=adata.obs_names),
        var=pd.DataFrame(index=adata.var_names))


def _resolve_gs(trait, scdrs_cfg, refdata: dict, work_dir: Path) -> tuple[Path, str]:
    """Return (.gs path, key within that file) for a trait, building it via
    MAGMA when the source is a GWAS sumstats file/accession."""
    if trait.source == "catalog_gs":
        gs = scdrs_cfg.catalog_gs or refdata.get("catalog_gs")
        if gs is None:
            raise ValueError(
                f"trait {trait.trait_id}: catalog_gs source but no catalog .gs "
                "available (none configured and none on the drive).")
        return Path(gs), (trait.catalog_trait or trait.trait_id)

    if trait.source == "gwas_catalog":
        from .gwas_catalog import fetch_sumstats
        trait.gwas_path = fetch_sumstats(trait.gwas_catalog_accession,
                                         work_dir / "sumstats")

    from .magma import build_gs_for_trait
    return build_gs_for_trait(trait, refdata, work_dir), trait.trait_id


def score_into_obs(adata: ad.AnnData, traits: list, scdrs_cfg, refdata: dict,
                   species: str, work_dir: Path) -> list[str]:
    """Score each trait; write scdrs_{trait}_{zscore,norm_score} into adata.obs.
    Returns the list of column names written. Per-trait failures are caught and
    logged so one bad trait never sinks the rest."""
    import scdrs  # lazy: only required when scDRS is actually requested

    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    sdata = _scoring_view(adata)
    scdrs.preprocess(sdata, n_mean_bin=scdrs_cfg.n_mean_bin,
                     n_var_bin=scdrs_cfg.n_var_bin, copy=False)
    dst = species if species in ("mouse", "human") else "mouse"
    if dst != species:
        print(f"  [scdrs] species={species!r} unsupported for ortholog mapping; "
              f"using dst_species='mouse'")

    written: list[str] = []
    for t in traits:
        try:
            gs_path, key = _resolve_gs(t, scdrs_cfg, refdata, work_dir)
            gs = scdrs.util.load_gs(str(gs_path), src_species="human",
                                    dst_species=dst,
                                    to_intersect=list(adata.var_names))
            if key not in gs:
                if len(gs) == 1:
                    key = next(iter(gs))
                else:
                    raise KeyError(
                        f"trait key {key!r} not in {Path(gs_path).name} "
                        f"(have {list(gs)[:8]})")
            gene_list, gene_weights = gs[key]
            if len(gene_list) < 10:
                print(f"  [scdrs] WARNING {t.trait_id}: only {len(gene_list)} "
                      "genes matched after ortholog mapping; score may be noisy")
            print(f"  [scdrs] scoring {t.trait_id} ({len(gene_list)} genes, "
                  f"n_ctrl={scdrs_cfg.n_ctrl}) ...")
            df = scdrs.score_cell(
                data=sdata, gene_list=gene_list, gene_weight=gene_weights,
                ctrl_match_key=scdrs_cfg.ctrl_match_key, n_ctrl=scdrs_cfg.n_ctrl,
                weight_opt=scdrs_cfg.weight_opt, return_ctrl_norm_score=True,
                verbose=False)
            zc, nc = f"scdrs_{t.trait_id}_zscore", f"scdrs_{t.trait_id}_norm_score"
            adata.obs[zc] = df["zscore"].reindex(adata.obs_names).to_numpy()
            adata.obs[nc] = df["norm_score"].reindex(adata.obs_names).to_numpy()
            written += [zc, nc]
        except Exception as e:  # noqa: BLE001
            print(f"  [scdrs] trait {t.trait_id} FAILED ({e}); skipping")
    return written
