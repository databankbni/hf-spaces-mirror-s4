"""Analysis helpers for the redesigned FDA Drug Target Atlas tab.

Pure functions over the versioned atlas release. Everything here is stateless and
unit-testable against the parquet tables; the tab (fda_atlas.py) only does layout
and widget wiring on top of these.

Design decisions (see plan): the atlas is a rare-event finder presented as a
ranked candidate landscape, never a significance-filtered claim.

  - Significance is user-selectable and, by default, corrected across the FDA-drug
    target family (not genome-wide), because genome-wide FDR over-corrects for the
    drug-target question and buries everything.
  - The focal (vulnerable) population is user-defined in two modes: labeled
    families (Anxa1/Sox6/Calb1/Gad2) or the unsupervised scDRS leader set.
  - Primary membership asks whether a detectable target is enriched in the focal
    population versus pooled rest of DA at FDA-family FDR AND is expressed in at
    least 10 percentage points more focal than comparator cells. A drug binds its
    target wherever the protein is, so a level difference in a gene the comparator
    also expresses is not a pharmacological access window. Brain-wide specificity,
    confidence intervals and donor count remain annotations.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..constants import SEED

# Anxa1 is the named Tafa1+Vcan aggregate carried by the explorer. It is not a
# proxy for Sox6 and is evaluated directly for every disease.
ANXA1_LEAVES = ("Sox6:Tafa1", "Sox6:Vcan")

# Detection prevalence IS a membership gate: the focal population must express the
# target in at least 10 percentage points more of its cells than the comparator.
# Targets that clear FDR on level but not prevalence are reported as the `graded`
# tier rather than dropped.
PREVALENCE_STRONG_MIN = 0.10

# Focal-detection floor for the GRADED tier. "Graded" means detected in nearly every
# focal cell AND nearly every comparator cell, so the signal is a change in level
# rather than in prevalence. Without this floor a sparse gene with a small detection
# gap qualifies, which is the opposite of the intended meaning.
GRADED_DETECTION_MIN = 0.80

# The pseudobulk estimator already marks genes below this focal detection fraction as
# unsupported. Repeat the threshold here so the app's target model is explicit.
MIN_FOCAL_DETECTION = 0.05

# FDR ceiling for a formal selective call. The multiplicity family is the FDA-target
# direct FDA target panel actually tested in this population, not all genes:
# correcting genome-wide over-penalises large, precise effects (e.g. AGTR1 in Anxa1:
# nominal p=0.002, genome-wide q=0.069 but FDA-family q=0.054). So the selective gate uses
# the in-slice FDA-target BH q (within_da_q_fda). A donor sign-flip null confirms this
# family controls FDR at ~0.04. The "dual" tier is likewise gated on the brain-wide q.
QVAL_MAX = 0.05

# Candidate ceiling: detectable, positive focal enrichment with FDA-family BH q
# in [QVAL_MAX, CANDIDATE_Q_MAX] is shown as a near-miss rather than dropped.
CANDIDATE_Q_MAX = 0.10

SIG_MODES = {
    "fda_fdr": "FDA-target FDR",       # default: BH across FDA targets in the slice
    "nominal": "Nominal p",            # uncorrected one-sided p
    "genomewide": "Genome-wide FDR",   # per-population BH across all genes
    "atlas_global": "Atlas-wide FDR",  # BH across every population x gene test (global family)
    "hierarchical": "Hierarchical FDR",  # populations-then-genes (Benjamini-Bogomolov)
}
# Note: atlas-wide q is NOT inherently stricter than per-population q. Because BH is
# adaptive, pooling a family rich in strong signals can lower q. Use per-population q for
# prespecified single-population questions, atlas-wide q for the global hypothesis family,
# and hierarchical q for claims found by searching across populations then across genes.

TIER_ORDER = ["dual", "dual_candidate", "brain_specific", "selective", "borderline",
              "graded", "broad", "coverage_limited"]
TIER_LABEL = {
    "dual": "dual-selective",
    "dual_candidate": "dual candidate (brain-specific, within-DA near-miss)",
    "brain_specific": "also brain-specific",
    "selective": "selective",
    "borderline": "candidate (near-miss on FDR)",
    "graded": "graded (enriched but broadly expressed)",
    "broad": "measured, broadly expressed",
    "coverage_limited": "coverage-limited",
}


def _num(series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def exclude_branch_populations(frame: pd.DataFrame) -> pd.DataFrame:
    """Keep canonical family/subtype rows plus the merged aggregates in every species.

    Sox6_nonAnxa used to be dropped here. It is kept now: without it the Step-2
    forest had no DISJOINT partner for Anxa1 and had to fall back to the full Sox6
    family, which contains Anxa1, so a set was plotted beside its own subset.
    """
    if frame.empty or "population_id" not in frame:
        return frame.copy()
    population = frame["population_id"].astype(str)
    keep = ~population.str.contains("/", regex=False)
    if "hierarchy_level" in frame:
        keep &= ~frame["hierarchy_level"].astype(str).eq("branch")
    return frame.loc[keep].copy()


def bh_fdr(p: np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg q-values for a 1-D array of p-values (NaN-safe)."""
    p = np.asarray(p, dtype=float)
    out = np.full(p.shape, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    n = pv.size
    order = np.argsort(pv)
    ranked = pv[order] * n / (np.arange(n) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(n)
    q[order] = np.minimum(ranked, 1.0)
    out[ok] = q
    return out


def autodetect_scdrs_cutoff(norm_score, zscore=None, *, fdr=0.10, seed=SEED) -> dict:
    """Propose a data-driven scDRS norm-score cutoff for the cell-level vulnerable set.

    Priority of principled selectors:
      1. Hartigan dip test. If bimodal (dip p < 0.05), split at the GMM antimode
         (density minimum between the two component means) -- a real responder split.
      2. Else scDRS per-cell FDR: one-sided p = norm.sf(z) -> BH q; cutoff = the
         smallest norm-score with q < `fdr` (only when >=1 cell is significant).
      3. Else a high-percentile fallback (q90) -- flagged as `graded` because there
         is no natural cut (unimodal AND no FDR-significant cell), so per-cell
         thresholding is arbitrary and subtype-level is the recommended unit.

    Returns {cutoff, method, dip_p, bimodal, n_fdr, graded, recommend,
             n_selected, frac_selected, override_range}. `recommend` is "cell" when
    a real per-cell structure exists, else "subtype".
    """
    from scipy import stats

    x = pd.to_numeric(pd.Series(norm_score), errors="coerce").dropna().to_numpy(float)
    if x.size < 20:
        cut = float(np.nanpercentile(x, 90)) if x.size else 0.0
        return {"cutoff": cut, "method": "percentile_fallback", "dip_p": None,
                "bimodal": False, "n_fdr": 0, "graded": True, "recommend": "subtype",
                "n_selected": int((x >= cut).sum()),
                "frac_selected": float((x >= cut).mean()) if x.size else 0.0,
                "override_range": [float(np.nanpercentile(x, 50)) if x.size else 0.0,
                                   float(np.nanpercentile(x, 99.5)) if x.size else 1.0]}
    lo = float(np.nanpercentile(x, 50))
    hi = float(np.nanpercentile(x, 99.5))
    dip_p = None
    try:
        import diptest
        _, dip_p = diptest.diptest(x)
    except Exception:  # noqa: BLE001
        dip_p = None
    bimodal = dip_p is not None and dip_p < 0.05

    # scDRS per-cell FDR count (parametric, from the normalised z), always computed
    # so `graded` can be judged even when the GMM path is taken.
    n_fdr, fdr_cutoff = 0, None
    if zscore is not None:
        z = pd.to_numeric(pd.Series(zscore), errors="coerce").to_numpy(float)
        xs = pd.to_numeric(pd.Series(norm_score), errors="coerce").to_numpy(float)
        ok = np.isfinite(z) & np.isfinite(xs)
        if ok.sum() >= 20:
            q = bh_fdr(stats.norm.sf(z[ok]))
            sig = q < fdr
            n_fdr = int(sig.sum())
            if sig.any():
                fdr_cutoff = float(np.min(xs[ok][sig]))

    cutoff, method = None, None
    if bimodal:
        try:
            from sklearn.mixture import GaussianMixture
            gm = GaussianMixture(n_components=2, random_state=seed, n_init=3)
            gm.fit(x.reshape(-1, 1))
            m = np.sort(gm.means_.ravel())
            if m[1] > m[0]:
                grid = np.linspace(m[0], m[1], 400).reshape(-1, 1)
                dens = gm.score_samples(grid)  # log-density
                cutoff = float(grid[int(np.argmin(dens)), 0])
                method = "gmm_antimode"
        except Exception:  # noqa: BLE001
            cutoff = None
    if cutoff is None and fdr_cutoff is not None:
        cutoff, method = fdr_cutoff, f"bh_fdr_{fdr:g}"
    if cutoff is None:
        cutoff, method = float(np.nanpercentile(x, 90)), "percentile_fallback"

    # Graded = no separable per-cell structure: unimodal AND no FDR-significant cell.
    graded = (not bimodal) and (n_fdr == 0)
    cutoff = float(min(max(cutoff, lo - abs(lo)), hi))
    return {"cutoff": cutoff, "method": method,
            "dip_p": (float(dip_p) if dip_p is not None else None),
            "bimodal": bool(bimodal), "n_fdr": int(n_fdr), "graded": bool(graded),
            "recommend": ("subtype" if graded else "cell"),
            "n_selected": int((x >= cutoff).sum()), "frac_selected": float((x >= cutoff).mean()),
            "override_range": [lo, hi]}


def context_slice(selectivity: pd.DataFrame, *, species: str, trait: str,
                   population: str) -> pd.DataFrame:
    """One (species, trait, population) block with tiers, effect-size ranking, and
    an FDA-target-restricted FDR computed in-slice. Never mutates the input."""
    block = selectivity[
        selectivity["species"].eq(species)
        & selectivity["trait_id"].eq(trait)
        & selectivity["population_id"].eq(population)
    ].copy()
    if block.empty:
        return block
    for c in ("within_da_effect", "within_da_ci_low", "within_da_ci_high",
              "brainwide_effect", "brainwide_q_value", "within_da_p_value",
              "within_da_q_value", "within_da_percentile", "dual_selectivity_score",
              "dual_selectivity_rank"):
        if c in block:
            block[c] = _num(block[c])

    block["estimable"] = block["within_da_status"].astype(str).eq("estimated")
    # FDA-target-restricted FDR: BH across the estimable FDA targets in THIS slice. This is
    # the pre-specified multiplicity family (the direct FDA targets tested here),
    # NOT the whole transcriptome; it is what the selective/candidate gates use. Computed up
    # front so the gates below can reference it. Species-agnostic (human/mouse/macaque alike).
    q_fda = np.full(len(block), np.nan)
    _est = block["estimable"].to_numpy()
    if _est.any():
        q_fda[_est] = bh_fdr(block.loc[block["estimable"], "within_da_p_value"].to_numpy())
    block["within_da_q_fda"] = q_fda
    # Donor count and CI precision are evidence annotations, not binary discovery gates.
    # The upstream paired estimator requires at least three donors before assigning
    # status="estimated". Three-donor results remain visible with a limited-replication flag.
    ndon = _num(block.get("within_da_n_common_donors"))
    block["enough_donors"] = ndon >= 3
    block["limited_donor_support"] = block["estimable"] & ndon.eq(3)
    block["within_pos"] = block["within_da_effect"] > 0
    block["within_ci_sig"] = block["within_da_ci_low"] > 0
    block["within_q_sig"] = block["within_da_q_fda"] < QVAL_MAX
    dd = _num(block.get("within_da_detection_difference"))
    block["within_detdiff"] = dd
    fd = _num(block.get("within_da_focal_detection"))
    block["within_focal_detection"] = fd
    block["detection_supported"] = fd >= MIN_FOCAL_DETECTION
    block["inference_supported"] = block["estimable"] & block["detection_supported"]
    # Compatibility name used by dossier rendering. It now means that an inferential
    # focal-vs-rest estimate exists; CI exclusion is displayed separately.
    block["ci_callable"] = block["inference_supported"]
    block["within_prevalence_positive"] = dd > 0
    block["within_prevalence_strong"] = dd >= PREVALENCE_STRONG_MIN
    block["within_specific"] = block["within_prevalence_strong"]
    # Primary model: detectable, positive expression enrichment versus pooled rest of DA,
    # controlled within the FDA-target family. CI width, donor count, and detection
    # prevalence remain visible confidence dimensions but do not determine membership.
    # Detection prevalence is a MEMBERSHIP requirement, not an annotation. A drug
    # binds its target wherever the protein is, so a level difference in a gene
    # expressed by nearly every comparator cell is not a pharmacological access
    # window: KCNQ3 in Anxa1 is q=0.023 but sits in 98.7% of focal and 96.1% of
    # comparator cells, giving 1.28x preferential engagement against CACNA1G's
    # 2.32x. Gating here is also what makes the app reproduce the manuscript,
    # which has always counted selective targets with this rule (human 65/19).
    # Genes that clear q but not prevalence are NOT discarded -- they surface as
    # the `graded` tier below, which is where the vulnerability-gradient biology
    # lives (CACNA1D, the isradipine target, is the archetype).
    block["within_selective"] = (
        block["inference_supported"] & block["within_pos"] & block["within_q_sig"]
        & block["within_prevalence_strong"])
    # Candidate: same expression and coverage requirements, with FDA-family q in (0.05, 0.10].
    block["within_borderline"] = (
        block["inference_supported"] & block["within_pos"] & ~block["within_selective"]
        & block["within_prevalence_strong"]
        & block["within_da_q_fda"].between(QVAL_MAX, CANDIDATE_Q_MAX))
    # Quantitative enrichment is an annotation within the formal enriched set, not a
    # separate lower tier. It captures targets whose abundance is enriched without a
    # strong change in the fraction of cells with detected transcript.
    # Enriched on level and significant, but expressed too broadly to be an access
    # window. Excluded from `within_selective` above; surfaced as its own tier so
    # a graded vulnerability gene is never confused with a non-enriched one.
    # The graded carve-out exists to surface vulnerability-AXIS genes that the
    # specificity filter discards: broadly expressed, level-graded, real. Gating it
    # on FDA-family FDR defeated that purpose outright -- CACNA1D, the isradipine
    # target and the canonical example, sits at q_fda 0.108 in human Anxa1 and was
    # therefore filed as "broad". Conversely, with no detection floor the tier
    # admitted its own opposite: ADRB1 is detected in 15% of Anxa1 cells, which is a
    # sparse marker, not a graded one. Gate on CI exclusion plus high prevalence in
    # BOTH groups, matching report_section7_numbers.py and the agreed definition.
    block["within_graded"] = (
        block["inference_supported"] & block["within_ci_sig"]
        # PREVALENCE_STRONG_MIN is this module's name for the 0.10 detection-gap
        # threshold that report_section7_numbers.py calls DETDIFF_MIN.
        & (fd > GRADED_DETECTION_MIN) & (dd < PREVALENCE_STRONG_MIN))
    block["brain_pos"] = block["brainwide_effect"] > 0
    # Brain-wide axis uses the SAME multiplicity family as within-DA (the FDA-target panel
    # tested in this slice), so both axes are corrected identically rather than one
    # genome-wide and one family-wise. Numerically this leaves the dual counts unchanged
    # (brain-wide q's are saturated near 0/1 because DA-vs-whole-brain is a far larger
    # contrast); it removes an inconsistency, it does not loosen the gate.
    bq = np.full(len(block), np.nan)
    _bwest = block["brainwide_status"].astype(str).eq("estimated").to_numpy()
    if _bwest.any() and "brainwide_p_value" in block:
        bq[_bwest] = bh_fdr(_num(block.loc[_bwest, "brainwide_p_value"]).to_numpy())
    block["brainwide_q_fda"] = bq
    block["brain_q_sig"] = block["brainwide_q_fda"] < QVAL_MAX
    # Two brain-wide tiers: dual-positive = within-selective + a positive brain-wide
    # point estimate; dual-selective = ALSO brain-wide FDR significant (intersection-
    # union q < 0.05). A merely positive brain-wide point estimate does not earn the
    # highest tier, so `is_dual` (the gold "DUAL" tip) means dual-SELECTIVE.
    block["dual_positive"] = block["within_selective"] & block["brain_pos"]
    block["dual_selective"] = block["dual_positive"] & block["brain_q_sig"]
    block["is_dual"] = block["dual_selective"]
    # DUAL CANDIDATE: decisively brain-specific (brain-wide FDR sig) but a within-DA
    # near-miss (candidate, q_fda in [0.05, 0.10]) rather than a formal selective call.
    # Without this tier a target like AGTR1 in Anxa1 -- within-DA q=0.054 yet brain-wide
    # +5.0 at q=0 -- is displayed as a plain "candidate" with no sign it clears the brain
    # bar, which hides the strongest lead in the population. Does NOT relax any gate.
    block["dual_candidate"] = (block["within_borderline"] & block["brain_pos"]
                               & block["brain_q_sig"])

    def _tier(r):
        if not r["ci_callable"]:
            return "coverage_limited"
        if r["is_dual"]:                       # dual-selective (brain-wide FDR sig)
            return "dual"
        if r["dual_candidate"]:                # brain-specific + within-DA near-miss
            return "dual_candidate"
        if r["within_selective"]:              # focal-enriched, including quantitative
            return "selective"
        if r["within_borderline"]:             # near-miss on FDA-family FDR
            return "borderline"
        if r["within_graded"]:                 # enriched but expressed too broadly
            return "graded"
        if r["brain_pos"]:
            return "brain_specific"
        return "broad"

    block["tier"] = block.apply(_tier, axis=1)
    return block


def combine_subtype_targets(
    selectivity: pd.DataFrame,
    *,
    species: str,
    trait: str,
    populations: list[str] | tuple[str, ...],
    match_mode: str = "any",
) -> pd.DataFrame:
    """Combine exact precomputed subtype results without inventing a pooled contrast.

    ``match_mode="any"`` keeps a target enriched or borderline in at least one
    selected subtype and ranks it by its strongest subtype effect. ``"all"``
    requires the target to be enriched or borderline in every selected subtype
    and ranks it by its weakest subtype effect. Formal enrichment and borderline
    membership are retained separately so the UI never promotes a near-miss.
    """
    selected = list(dict.fromkeys(str(value) for value in populations if str(value)))
    if not selected:
        return pd.DataFrame()
    if match_mode not in {"any", "all"}:
        raise ValueError("match_mode must be 'any' or 'all'")

    parts = []
    for population in selected:
        block = context_slice(
            selectivity,
            species=species,
            trait=trait,
            population=population,
        )
        if block.empty:
            continue
        block = block.copy()
        block["selected_subtype"] = population
        block["match_level"] = np.select(
            [block["within_selective"], block["within_borderline"]],
            [2, 1],
            default=0,
        )
        parts.append(block)
    if not parts:
        return pd.DataFrame()

    rows = pd.concat(parts, ignore_index=True)
    keys = ["target_id", "human_gene"]
    records = []
    for key, group in rows.groupby(keys, sort=False, dropna=False):
        levels = {
            str(row.selected_subtype): int(row.match_level)
            for row in group.itertuples(index=False)
        }
        complete_levels = [levels.get(population, 0) for population in selected]
        keep = (
            max(complete_levels, default=0) > 0
            if match_mode == "any"
            else min(complete_levels, default=0) > 0
        )
        if not keep:
            continue
        effects = pd.to_numeric(group["within_da_effect"], errors="coerce")
        detections = pd.to_numeric(
            group.get("within_focal_detection"), errors="coerce"
        )
        q_values = pd.to_numeric(group.get("within_da_q_fda"), errors="coerce")
        enriched = [population for population in selected if levels.get(population) == 2]
        borderline = [population for population in selected if levels.get(population) == 1]
        matched = enriched + borderline
        score = effects.max() if match_mode == "any" else effects.min()
        records.append(
            {
                "target_id": key[0],
                "human_gene": key[1],
                "match_mode": match_mode,
                "n_selected_subtypes": len(selected),
                "n_matched_subtypes": len(matched),
                "n_enriched_subtypes": len(enriched),
                "n_borderline_subtypes": len(borderline),
                "matched_subtypes": ", ".join(matched),
                "enriched_subtypes": ", ".join(enriched),
                "borderline_subtypes": ", ".join(borderline),
                "formal_match": (
                    len(enriched) > 0
                    if match_mode == "any"
                    else len(enriched) == len(selected)
                ),
                "aggregate_effect": float(score) if pd.notna(score) else np.nan,
                "minimum_effect": float(effects.min()) if effects.notna().any() else np.nan,
                "maximum_effect": float(effects.max()) if effects.notna().any() else np.nan,
                "minimum_focal_detection": (
                    float(detections.min()) if detections.notna().any() else np.nan
                ),
                "maximum_fda_q": (
                    float(q_values.max()) if q_values.notna().any() else np.nan
                ),
            }
        )
    if not records:
        return pd.DataFrame()
    result = pd.DataFrame(records)
    return result.sort_values(
        ["formal_match", "n_enriched_subtypes", "aggregate_effect", "human_gene"],
        ascending=[False, False, False, True],
        kind="stable",
    ).reset_index(drop=True)


def add_atlas_global_q(selectivity: pd.DataFrame) -> pd.DataFrame:
    """Attach `atlas_global_q`: BH across EVERY estimated within-DA (population x gene)
    test per species. within_da is trait-invariant, so tests are deduplicated on
    (species, population_id, target_id) before correction. This is the atlas-wide
    discovery control for 'top target anywhere' claims; `within_da_q_value` remains the
    per-population BH used for prespecified single-population questions. Not the default
    selective gate (kept as within_da_q_value < 0.05); this only annotates rows."""
    df = selectivity.copy(deep=False)
    if "within_da_p_value" not in df.columns or "atlas_global_q" in df.columns:
        return df
    p = _num(df["within_da_p_value"])
    key = (df["species"].astype(str) + "|" + df["population_id"].astype(str)
           + "|" + df["target_id"].astype(str))
    est = df["within_da_status"].astype(str).eq("estimated") & p.notna()
    df["atlas_global_q"] = np.nan
    for sp in df["species"].astype(str).unique():
        m = est & df["species"].astype(str).eq(sp)
        if not m.any():
            continue
        uniq = pd.DataFrame({"k": key[m], "p": p[m]}).drop_duplicates("k")
        qmap = dict(zip(uniq["k"], bh_fdr(uniq["p"].to_numpy())))
        df.loc[m, "atlas_global_q"] = key[m].map(qmap)
    return df


def add_hierarchical_q(selectivity: pd.DataFrame, *, alpha: float = 0.05) -> pd.DataFrame:
    """Benjamini-Bogomolov two-stage FDR for 'search populations, THEN genes' claims.
    Level 1: each population's Simes p across its within-DA gene p-values -> BH across
    populations -> q_pop. Level 2: the per-population genome-wide BH (within_da_q_value).
    hierarchical_q = max(q_pop, within_da_q_value * n_pop / n_selected), so a
    (population, gene) is hierarchically significant only when the population survives the
    population search AND the gene survives within it, adjusted for population multiplicity.
    This is the right control when the target was chosen by scanning populations first;
    within_da_q_value stays the prespecified single-population control."""
    df = selectivity.copy(deep=False)
    if "within_da_p_value" not in df.columns or "hierarchical_q" in df.columns:
        return df
    p = _num(df["within_da_p_value"]); wq = _num(df["within_da_q_value"])
    est = df["within_da_status"].astype(str).eq("estimated") & p.notna()
    df["hierarchical_q"] = np.nan

    def _simes(ps):
        ps = np.sort(np.asarray(ps, dtype=float)); k = len(ps)
        return float(np.min(ps * k / np.arange(1, k + 1))) if k else np.nan

    for sp in df["species"].astype(str).unique():
        m = est & df["species"].astype(str).eq(sp)
        if not m.any():
            continue
        sub = pd.DataFrame({"pop": df.loc[m, "population_id"].astype(str), "p": p[m], "wq": wq[m]})
        pop_p = sub.groupby("pop")["p"].apply(lambda s: _simes(s.values))
        q_pop = pd.Series(bh_fdr(pop_p.to_numpy()), index=pop_p.index)
        npop = len(q_pop); nsel = max(int((q_pop < alpha).sum()), 1)
        hq = np.maximum(sub["pop"].map(q_pop.to_dict()).to_numpy(float),
                        np.minimum(sub["wq"].to_numpy(float) * npop / nsel, 1.0))
        df.loc[m, "hierarchical_q"] = hq
    return df


def q_for_mode(block: pd.DataFrame, mode: str) -> pd.Series:
    """Return the q/p series used for the chosen significance stringency."""
    if mode == "nominal":
        return block["within_da_p_value"]
    if mode == "genomewide":
        return block["within_da_q_value"]
    if mode == "atlas_global" and "atlas_global_q" in block:
        return block["atlas_global_q"]
    if mode == "hierarchical" and "hierarchical_q" in block:
        return block["hierarchical_q"]
    return block["within_da_q_fda"]


def tier_counts(block: pd.DataFrame) -> dict:
    if block.empty:
        return {t: 0 for t in TIER_ORDER}
    vc = block["tier"].value_counts().to_dict()
    counts = {t: int(vc.get(t, 0)) for t in TIER_ORDER}
    # FLAG counts. These overlap: a dual-selective gene is also within_selective, and
    # a dual-candidate is also within_borderline. Do NOT mix them with the tier counts
    # above in one displayed row -- the tiers partition the block, the flags do not,
    # and a chip strip drawn from both double-counts (human Anxa1 read "5 selective"
    # and "2 dual" while the tiers were selective 3 + dual 2).
    counts["selective_ci"] = int((block["within_selective"]).sum())
    counts["enriched"] = counts["selective_ci"]
    counts["quantitative"] = int(block["within_graded"].sum())
    counts["limited_donor_support"] = int(block["limited_donor_support"].sum())
    return counts


def ranked_selective(block: pd.DataFrame, *, sig_mode: str = "fda_fdr",
                     top: int | None = None,
                     include_tiers: tuple = ()) -> pd.DataFrame:
    """Targets SELECTIVELY expressed in the focal population, ranked by effect.
    Enriched = detectable, positive focal-vs-pooled-rest expression with FDA-family
    q < 0.05. Detection prevalence, CI precision, and donor count remain annotations.
    Columns are display-ready. `top` truncates (None=all).
    `include_tiers` additionally surfaces named non-selective tiers such as
    "borderline" without changing the enriched gate."""
    if block.empty:
        return block
    mask = block["within_selective"].copy()
    for t in include_tiers:
        mask = mask | block["tier"].eq(t)
    sel = block[mask].copy()
    sel = sel.sort_values("within_da_effect", ascending=False, kind="stable")
    sel["sig_value"] = q_for_mode(sel, sig_mode)
    keep = [c for c in (
        "species", "trait_id", "population_id", "human_gene", "target_id",
        "within_da_effect", "within_da_ci_low",
        "within_da_ci_high", "within_ci_sig", "within_detdiff", "within_focal_detection",
        "within_specific", "within_prevalence_positive", "within_prevalence_strong",
        "within_selective", "within_borderline", "within_graded", "limited_donor_support",
        "within_da_percentile", "brainwide_percentile",
        "brainwide_effect", "brainwide_q_value", "brain_pos", "dual_positive",
        "dual_selectivity_score", "dual_selectivity_rank",
        "dual_selective", "is_dual", "tier", "within_da_q_fda", "within_da_q_value",
        "atlas_global_q", "hierarchical_q", "within_da_p_value", "sig_value") if c in sel]
    sel = sel[keep]
    if top:
        sel = sel.head(top)
    return sel


# --------------------------------------------------------------------------
# Vulnerability panel (Step 2): per-population scDRS effect with CIs, ranked.
# --------------------------------------------------------------------------
def vulnerability_table(effects: pd.DataFrame, *, species: str, trait: str,
                        hierarchy: str) -> pd.DataFrame:
    block = effects[
        effects["species"].eq(species)
        & effects["trait_id"].eq(trait)
        & effects["hierarchy_level"].eq(hierarchy)
        & effects["analysis_role"].eq("primary")
        & effects["is_primary_cohort"].eq(True)
    ].copy()
    if block.empty:
        return block
    for c in ("effect", "ci_low", "ci_high", "n_donors", "n_cells"):
        if c in block:
            block[c] = _num(block[c])
    block["ci_excludes_zero"] = block["ci_low"] > 0
    return block.sort_values("effect", ascending=False, kind="stable")


def populations_with_selectivity(selectivity: pd.DataFrame, species: str) -> set:
    """Populations for which the drug-target selectivity landscape is precomputed
    and has at least one supported within-DA estimate."""
    block = exclude_branch_populations(selectivity[selectivity["species"].eq(species)])
    if "within_da_status" in block:
        supported = block["within_da_status"].astype(str).isin(
            {"estimated", "single_donor_descriptive"}
        )
        block = block[supported]
    return set(block["population_id"].astype(str).unique())


def unsupervised_leader_set(leads: pd.DataFrame, effects: pd.DataFrame, *,
                            species: str, trait: str, hierarchy: str) -> list[str]:
    """Data-driven 'top vulnerable population(s)': the scDRS `leader`, plus lead-set
    members that are themselves positively vulnerable (effect CI excludes 0) so we
    never include an underpowered-but-inseparable population (e.g. PD Gad2, 3
    donors). Ranked by effect. Falls back to CI-significant, then top effect."""
    vt = vulnerability_table(effects, species=species, trait=trait, hierarchy=hierarchy)
    if vt.empty:
        return []
    eff_by_pop = vt.set_index(vt["population_id"].astype(str))
    lead = leads[
        leads["species"].eq(species)
        & leads["trait_id"].eq(trait)
        & leads["hierarchy_level"].eq(hierarchy)
        & leads["analysis_role"].eq("primary")
    ]
    ldd = lead.dropna(subset=["population_id"]).drop_duplicates("population_id").copy()
    ldd["population_id"] = ldd["population_id"].astype(str)
    status = ldd.set_index("population_id")["lead_status"].astype(str)
    keep = []
    for pop in vt["population_id"].astype(str):
        st = status.get(pop, "")
        pos = bool(eff_by_pop.loc[pop, "ci_excludes_zero"]) if pop in eff_by_pop.index else False
        if st == "leader" or (st == "lead_set" and pos):
            keep.append(pop)
    if keep:
        return keep
    sig = vt[vt["ci_excludes_zero"]]["population_id"].astype(str).tolist()
    return sig or vt["population_id"].astype(str).head(1).tolist()


def labeled_focus_populations(*, species: str, selectivity: pd.DataFrame,
                              effects: pd.DataFrame, hierarchy: str = "family",
                              trait: str | None = None) -> dict:
    """Map the selected taxonomy level to focal-population definitions.

    Family mode retains the synthetic Anxa1 focus. Branch and leaf modes expose
    the actual scDRS populations at that hierarchy, ordered by the selected
    trait's vulnerability effect when a trait is supplied. Every non-family
    choice maps one-to-one to its matching selectivity population.
    """
    have = populations_with_selectivity(selectivity, species)
    if hierarchy != "family":
        block = effects[
            effects["species"].eq(species)
            & effects["hierarchy_level"].eq(hierarchy)
        ].copy()
        if trait is not None:
            block = block[block["trait_id"].eq(trait)]
        if "analysis_role" in block:
            block = block[block["analysis_role"].eq("primary")]
        if "is_primary_cohort" in block:
            block = block[block["is_primary_cohort"].eq(True)]
        if trait is not None and "effect" in block:
            block["effect"] = _num(block["effect"])
            block = block.sort_values("effect", ascending=False, kind="stable")
        else:
            block = block.sort_values("population_id", kind="stable")
        populations = block["population_id"].dropna().astype(str).drop_duplicates()
        return {
            population: {
                "populations": [population],
                "selectivity_available": population in have,
            }
            for population in populations
        }

    sp_pops = set(effects[effects["species"].eq(species)]["population_id"].astype(str))
    fam_present = set(effects[effects["species"].eq(species)
                              & effects["hierarchy_level"].eq("family")]
                      ["population_id"].astype(str))
    out = {}
    anxa = [p for p in ANXA1_LEAVES if p in sp_pops]
    # Anxa1 is always its explicit Tafa1+Vcan aggregate. Constituent leaves never
    # substitute for a missing aggregate selectivity result.
    if "Anxa1" in have:
        out["Anxa1"] = {"populations": ["Anxa1"], "selectivity_available": True}
    elif anxa:
        out["Anxa1"] = {"populations": ["Anxa1"], "selectivity_available": False}
    for fam in ("Sox6", "Calb1", "Gad2"):
        if fam in fam_present:
            out[fam] = {"populations": [fam], "selectivity_available": fam in have}
    return out


# ---------------------------------------------------------------------------
# Cross-species conservation -- the ONE definition used everywhere in the app.
# ---------------------------------------------------------------------------
# Conservation asks whether a target that is already a viable candidate in one
# species is ALSO a viable candidate in the other, in the same direction. It
# does NOT ask whether an arbitrary gene's effect replicates.
#
# The ordering matters and is why the old definition surfaced the wrong genes.
# Testing replication first and druggability second let a broadly expressed gene
# win on significance before the access-window rule ever ran: in Anxa1 the
# significance-only rule returned KCNQ3 (detection difference +0.03 human /
# +0.05 mouse -- present in nearly every comparator cell, so no pharmacological
# access window) and CDK6 (+0.07 mouse), while CACNA1G, the only target clearing
# >=10% in BOTH species, was demoted to "candidate". Filtering per species first
# composes the two criteria in the order the biology requires.
#
# A per-species candidate is `within_selective` or `within_borderline`, so it
# already carries: estimable, detectable, positive effect, detection difference
# >= PREVALENCE_STRONG_MIN, and q_FDA < CANDIDATE_Q_MAX -- one multiplicity
# family (the FDA-target panel) on both sides, so there is no second correction
# to reconcile.

#: Status values for the single conservation call. The two positive tiers mirror
#: the within-species vocabulary exactly -- selective at QVAL_MAX (0.05),
#: candidate at CANDIDATE_Q_MAX (0.10) -- rather than inventing a threshold.
#: Collapsing them would let candidate-level evidence be reported as
#: "conserved": CACNA1G in Anxa1 is human q=0.084, so it is a cross-species
#: CANDIDATE, not conserved, and the label has to say which.
CONSERVED = "conserved"                 # SELECTIVE in both species (q < 0.05)
CONSERVED_CANDIDATE = "conserved_candidate"   # candidate-level in both (q < 0.10)
DIVERGENT = "divergent"                 # candidate somewhere, but effects oppose
HUMAN_ONLY = "human_only"               # candidate in human, not in the comparator
COMPARATOR_ONLY = "comparator_only"     # candidate in the comparator, not in human
NOT_CANDIDATE = "not_candidate"         # not a candidate in either species
NOT_EVALUABLE = "not_evaluable"         # missing in one species (coverage/orthology)


def _is_candidate(block):
    """Per-species candidate mask: enriched with a real access window, q < 0.10."""
    return block["within_selective"] | block["within_borderline"]


def _is_selective(block):
    """Per-species SELECTIVE mask: the same bar the rest of the app uses, q < 0.05."""
    return block["within_selective"]


def cross_species_conservation(selectivity, *, trait, population,
                               comparator_species, paralog_pooled=None):
    """Per-gene conservation call for one (trait, population) against one species.

    Returns a DataFrame indexed by human gene with the status plus both sides'
    numbers, so a caller can show WHY a gene did or did not qualify.
    """
    import pandas as pd

    human = context_slice(selectivity, species="human", trait=trait,
                          population=population)
    other = context_slice(selectivity, species=comparator_species, trait=trait,
                          population=population)
    columns = ["status", "pooled_paralogs", "human_candidate", "comparator_candidate",
               "human_selective", "comparator_selective",
               "human_effect", "comparator_effect", "human_q", "comparator_q",
               "human_detdiff", "comparator_detdiff"]
    if human.empty or other.empty:
        return pd.DataFrame(columns=columns)

    def _side(block, prefix):
        frame = block[["human_gene", "within_da_effect", "within_da_q_fda",
                       "within_detdiff"]].copy()
        frame[prefix + "_candidate"] = _is_candidate(block).to_numpy()
        frame[prefix + "_selective"] = _is_selective(block).to_numpy()
        return frame.rename(columns={
            "within_da_effect": prefix + "_effect",
            "within_da_q_fda": prefix + "_q",
            "within_detdiff": prefix + "_detdiff"})

    merged = _side(human, "human").merge(
        _side(other, "comparator"), on="human_gene", how="outer")
    merged = merged.drop_duplicates("human_gene").set_index("human_gene")

    hc = merged["human_candidate"].fillna(False).astype(bool)
    oc = merged["comparator_candidate"].fillna(False).astype(bool)
    hs = merged["human_selective"].fillna(False).astype(bool)
    os_ = merged["comparator_selective"].fillna(False).astype(bool)
    he = merged["human_effect"]
    oe = merged["comparator_effect"]
    missing = he.isna() | oe.isna()
    opposed = (he > 0) & (oe < 0) | (he < 0) & (oe > 0)

    status = pd.Series(NOT_CANDIDATE, index=merged.index, dtype=object)
    status[hc & ~oc] = HUMAN_ONLY
    status[oc & ~hc] = COMPARATOR_ONLY
    status[(hc | oc) & opposed] = DIVERGENT
    status[hc & oc & ~opposed] = CONSERVED_CANDIDATE
    status[hs & os_ & ~opposed] = CONSERVED
    status[missing] = NOT_EVALUABLE
    merged["status"] = status
    # Provenance: was this call made from a paralog-POOLED composite rather than
    # a clean 1:1 ortholog? A reader must be able to tell the two apart.
    merged["pooled_paralogs"] = None

    # Seven targets (AGTR1, C1S, C5, HBA1, HSD3B2, IL11RA, MMP1) map to MULTIPLE
    # mouse orthologs, so the per-species selectivity table marks them
    # `not_evaluated_ineligible_mapping` and they arrive here as not-evaluable.
    # A pooled-paralog estimate does exist for them, and for AGTR1 it is the
    # finding itself: pooled Agtr1a+Agtr1b runs -1.96 [-3.12, -0.80] against
    # human +2.35, i.e. the model organism INVERTS the human relationship.
    # Reporting that as "not evaluable" hides a real result, so let the pooled
    # estimate establish DIVERGENCE. It may not certify a candidate: pooling
    # loses the per-paralog access window the candidate tiers require.
    # Paralog pooling is MOUSE-specific: `ortholog_resolution` / `mouse_paralogs`
    # exist only in crossspecies_conservation.parquet. The rhesus table has neither,
    # so passing it here raised KeyError, which the tab's bare `except Exception`
    # converted into an empty result -- rendering "rhesus not evaluable" for all 533
    # targets regardless of the data. Require the columns instead of assuming them.
    _POOL_COLS = {"population_id", "ortholog_resolution", "human_gene"}
    if (paralog_pooled is not None and not paralog_pooled.empty
            and _POOL_COLS <= set(paralog_pooled.columns)):
        pooled = paralog_pooled[
            paralog_pooled["population_id"].astype(str).eq(str(population))]
        pooled = pooled[pooled["ortholog_resolution"].astype(str)
                        .eq("paralog_pooled")]
        for gene, row in pooled.set_index("human_gene").iterrows():
            if gene not in merged.index:
                continue
            if merged.at[gene, "status"] != NOT_EVALUABLE:
                continue
            if not bool(row.get("opposite_direction", False)):
                continue
            merged.at[gene, "status"] = DIVERGENT
            merged.at[gene, "comparator_effect"] = row.get("m_effect")
            merged.at[gene, "pooled_paralogs"] = row.get("mouse_paralogs")
    return merged[columns]
