"""First-class FDA-scDRS dual-selectivity atlas workspace."""

from __future__ import annotations

from html import escape
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd
import panel as pn
import param
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pyarrow as pa

from .atlas_data import AtlasRelease, CORE_TABLES
from .shared_nav import build_nav, empty_state
from ..heatmap import percentile_color_limits


TRAITS = {
    "pd": "Parkinson disease",
    "scz": "Schizophrenia",
    "adhd": "ADHD",
    "nicotine_dep": "Nicotine dependence",
    "bipolar": "Bipolar disorder",
    "chronic_pain": "Chronic pain",
    "mdd": "Major depressive disorder",
    "oud": "Opioid use disorder",
    "ocd": "Obsessive-compulsive disorder",
    "anxiety_any": "Anxiety",
}


def _format_study_donor_counts(value: object) -> str:
    try:
        counts = json.loads(str(value))
    except (json.JSONDecodeError, TypeError, ValueError):
        return "not available"
    if not isinstance(counts, dict) or not counts:
        return "not available"
    return ", ".join(
        f"{study}: {int(count)}" for study, count in sorted(counts.items())
    )

VIEWS = {
    "landscape": "Disease landscape",
    "targets": "Dual-selectivity targets",
    "matrix": "Evidence matrix",
    "target": "Target dossier",
    "drug": "Drug dossier",
    "species": "Species comparison",
    "methods": "Methods and coverage",
}

_CSS = """
:root { --atlas-green: #087f5b; --atlas-ink: #17212b; --atlas-muted: #5f6b76; }
#header { height: 52px !important; padding: 8px 12px !important; }
#header .title { font-size: 22px !important; }
.atlas-hero { display: flex; align-items: center; justify-content: space-between;
  gap: 12px; padding: 9px 14px; border: 1px solid #dfe5e8; border-radius: 10px;
  background: linear-gradient(135deg, #f4fbf8 0%, #ffffff 65%); }
.atlas-title { color: var(--atlas-ink); font-size: 19px; font-weight: 700;
  line-height: 1.2; }
.atlas-subtitle { color: var(--atlas-muted); font-size: 11px; max-width: 780px; }
.atlas-badge { display: inline-block; white-space: nowrap; padding: 4px 9px;
  border-radius: 999px; background: #fff3bf; color: #704800; font-size: 11px;
  font-weight: 650; }
.atlas-card { border: 1px solid #e1e7ea; border-radius: 10px; padding: 13px 15px;
  background: #fff; min-height: 82px; }
.atlas-card-label { color: #66727d; font-size: 10px; font-weight: 700;
  letter-spacing: .08em; text-transform: uppercase; }
.atlas-card-value { color: #17212b; font-size: 23px; font-weight: 650; margin-top: 5px; }
.atlas-warning { border-left: 4px solid #e6a700; background: #fff9db; padding: 11px 14px;
  border-radius: 6px; color: #5c4600; font-size: 12px; }
.atlas-note { border-left: 4px solid #2f9e8f; background: #edf9f6; padding: 11px 14px;
  border-radius: 6px; color: #164c45; font-size: 12px; }
.atlas-footer { margin-top: 18px; padding: 12px 14px; border-top: 1px solid #dfe5e8;
  color: #52606d; font-size: 11px; line-height: 1.55; }
.atlas-footer a { color: #075e45; font-weight: 650; }
.atlas-footer a:focus, .m2h-nav a:focus, .atlas-explorer-link:focus,
.atlas-skip-link:focus { outline: 3px solid #ffd43b; outline-offset: 2px; }
.atlas-skip-link { position: absolute; left: -10000px; top: 8px; z-index: 10000;
  padding: 8px 12px; border-radius: 5px; background: #17212b; color: #fff; }
.atlas-skip-link:focus { left: 8px; }
.atlas-context-bar { display: flex; gap: 12px; align-items: center;
  justify-content: space-between; flex-wrap: wrap; padding: 10px 13px;
  border: 1px solid #dfe5e8; border-radius: 8px; background: #f7faf9; }
.atlas-explorer-link { color: #075e45; font-weight: 650; }
.atlas-integrated-landscape { background: #fff; }
.atlas-journey { display: grid; grid-template-columns: 1.15fr .72fr 1.35fr 1.65fr;
  gap: 8px; padding: 8px 10px 2px; border: 1px solid #dfe5e8; border-radius: 9px;
  background: #f7faf9; }
.atlas-journey-step { min-width: 0; }
.atlas-journey-number { color: #087f5b; font-size: 10px; font-weight: 750;
  letter-spacing: .08em; text-transform: uppercase; margin-bottom: 1px; }
.atlas-selection-story { display: flex; align-items: center; gap: 18px; flex-wrap: wrap;
  padding: 10px 14px; border: 1px solid #cce8df; border-radius: 9px;
  background: linear-gradient(90deg, #eaf8f3, #f8fcfa); color: #173f36; }
.atlas-context-title { font-size: 23px; font-weight: 750; color: #123c33; }
.atlas-context-kicker { color: #087f5b; font-size: 9px; font-weight: 750;
  letter-spacing: .08em; text-transform: uppercase; }
.atlas-context-trait { color: #52606d; font-size: 11px; }
.atlas-context-metrics { display: flex; gap: 8px; flex-wrap: wrap; }
.atlas-context-metric { min-width: 82px; padding: 6px 9px; border-radius: 7px;
  background: rgba(255,255,255,.88); border: 1px solid #dbeae5; }
.atlas-context-metric b { display: block; font-size: 15px; color: #17212b; }
.atlas-context-metric span { font-size: 9px; color: #66727d; text-transform: uppercase;
  letter-spacing: .05em; }
.atlas-rank-rule { margin-left: auto; max-width: 230px; font-size: 10px;
  color: #52606d; line-height: 1.35; }
.atlas-target-visual { display: flex; align-items: stretch; gap: 12px; flex-wrap: wrap; }
.atlas-map-panel { flex: 1 1 700px; min-width: 0; border: 1px solid #e1e7ea;
  border-radius: 10px; padding: 4px 8px; background: #fff; }
.atlas-leader-panel { flex: 0 1 345px; min-width: 300px; border: 1px solid #e1e7ea;
  border-radius: 10px; padding: 12px; background: #f8faf9; }
.atlas-panel-title { color: #17212b; font-size: 14px; font-weight: 750; }
.atlas-panel-note { color: #66727d; font-size: 10px; line-height: 1.35;
  margin: 3px 0 8px; }
.atlas-evidence-chain { display: flex; align-items: stretch; gap: 6px; flex-wrap: wrap;
  padding: 10px; border: 1px solid #dfe5e8; border-radius: 9px; background: #f8fafb; }
.atlas-chain-node { flex: 1 1 130px; min-width: 120px; padding: 9px 10px;
  border-radius: 7px; background: #fff; border: 1px solid #dfe5e8; }
.atlas-chain-label { color: #66727d; font-size: 9px; font-weight: 750;
  letter-spacing: .07em; text-transform: uppercase; }
.atlas-chain-value { color: #17212b; font-size: 12px; font-weight: 650;
  margin-top: 3px; overflow-wrap: anywhere; }
.atlas-chain-arrow { align-self: center; color: #087f5b; font-weight: 750; }
.atlas-workspace-main { flex: 1 1 680px; min-width: 0; }
.atlas-evidence-drawer { flex: 0 1 440px; min-width: 340px; max-height: calc(100vh - 110px);
  overflow-y: auto; position: sticky; top: 12px; align-self: flex-start; }
@media (max-width: 900px) {
  .atlas-title { font-size: 17px; } .atlas-hero { align-items: flex-start; }
  .atlas-journey { grid-template-columns: repeat(2, minmax(140px, 1fr)); }
  .atlas-rank-rule { margin-left: 0; max-width: none; }
  .atlas-leader-panel { flex-basis: 100%; min-width: 0; }
  .atlas-evidence-drawer { flex-basis: 100%; min-width: 0; max-height: none;
    overflow-y: visible; position: static; }
}
@media (max-width: 560px) {
  .atlas-journey { grid-template-columns: 1fr; }
}
"""

_VIEW_SWITCHER_CSS = """
:host { width: 100%; }
.bk-btn-group { display: flex; flex-wrap: wrap; gap: 4px; width: 100%; }
.bk-btn { flex: 1 1 110px; min-height: 31px; padding: 4px 7px;
  white-space: normal; line-height: 1.1; font-size: 11px; }
"""


class AtlasState(param.Parameterized):
    trait = param.Selector(default="pd", objects=list(TRAITS))
    species = param.Selector(default="human", objects=["human", "mouse", "macaque"])
    population = param.String(default="")
    target = param.String(default="")
    drug = param.String(default="")
    evidence_axis = param.String(default="")
    query = param.String(default="")
    hierarchy = param.Selector(default="leaf", objects=["family", "leaf"])
    view = param.Selector(default="landscape", objects=list(VIEWS))


def _macaque_dataset_status(release: AtlasRelease) -> dict[str, str]:
    """Describe Allen focal-DA and Chiou non-DA rhesus evidence."""

    pending = {
        "status": "rhesus_analysis_pending",
        "result_label": "rhesus analysis pending",
        "coverage": "Allen HMBA focal-DA or Chiou non-DA results are incomplete",
        "notice_class": "atlas-warning",
        "notice_title": "Rhesus analysis pending.",
        "notice_body": (
            "The release does not yet contain complete Allen HMBA within-DA and "
            "Chiou-referenced brain-wide results."
        ),
        "footer": "Rhesus within-DA analysis remains pending",
    }
    unavailable = {
        **pending,
        "status": "dataset_state_unavailable",
        "result_label": "dataset state unavailable",
        "coverage": "Allen HMBA or Chiou rhesus dataset state is not release-valid",
        "notice_title": "Rhesus dataset state unavailable.",
        "notice_body": (
            "The release does not contain valid Allen HMBA focal-DA and Chiou "
            "non-DA dataset-registry rows, so no result status is inferred."
        ),
        "footer": "Rhesus dataset state is unavailable",
    }
    if "dataset_registry" not in release.inspection.available_tables:
        return unavailable
    registry = release.read_table("dataset_registry").to_pandas()
    required_registry_columns = {
        "dataset_id", "availability_status", "rank_role",
        "rank_cohort_n_cells", "rank_cohort_n_donors",
    }
    if not required_registry_columns.issubset(registry.columns):
        return unavailable
    hmba_rows = registry[
        registry["dataset_id"].astype(str).eq("allen_hmba_rhesus_bg_raw_counts")
    ]
    chiou_rows = registry[
        registry["dataset_id"].astype(str).eq(
            "chiou_rhesus_brainwide_scrnaseq3"
        )
    ]
    if len(hmba_rows) != 1 or len(chiou_rows) != 1:
        return unavailable
    row = hmba_rows.iloc[0]
    chiou = chiou_rows.iloc[0]
    if not (
        str(row["availability_status"]) == "available_verified"
        and str(row["rank_role"]) == "primary_within_da"
        and str(chiou["availability_status"]) == "available_verified"
        and str(chiou["rank_role"]) == "primary_brainwide"
    ):
        return pending
    n_cells = int(pd.to_numeric(row["rank_cohort_n_cells"], errors="coerce"))
    n_donors = int(pd.to_numeric(row["rank_cohort_n_donors"], errors="coerce"))
    reference_cells = int(
        pd.to_numeric(chiou["rank_cohort_n_cells"], errors="coerce")
    )
    reference_donors = int(
        pd.to_numeric(chiou["rank_cohort_n_donors"], errors="coerce")
    )
    quantitative_tables = {
        "scdrs_population_effects", "target_population_selectivity"
    }
    if not quantitative_tables.issubset(release.inspection.available_tables):
        return pending
    effects = release.read_table(
        "scdrs_population_effects",
        columns=["trait_id", "population_id", "is_primary_cohort", "status"],
        filters=[("species", "==", "macaque")],
    ).to_pandas()
    effects = effects[effects["is_primary_cohort"].eq(True)]
    targets = release.read_table(
        "target_population_selectivity",
        columns=[
            "trait_id", "population_id", "within_da_status",
            "brainwide_effect", "brainwide_status", "rank_status",
        ],
        filters=[("species", "==", "macaque")],
    ).to_pandas()
    effect_complete = (
        set(effects["trait_id"]) == set(TRAITS)
        and effects.groupby("trait_id")["population_id"].nunique().eq(22).all()
        and set(effects["status"]).issubset({
            "estimated", "limited_donors", "insufficient_donor_cell_support"
        })
    )
    within_complete = (
        set(targets["trait_id"]) == set(TRAITS)
        and targets.groupby("trait_id")["population_id"].nunique().eq(22).all()
        and targets["within_da_status"].eq("estimated").any()
    )
    brainwide_effect = pd.to_numeric(targets["brainwide_effect"], errors="coerce")
    estimated_brainwide = targets["brainwide_status"].astype(str).eq("estimated")
    brainwide_complete = (
        estimated_brainwide.any()
        and brainwide_effect.loc[estimated_brainwide].notna().all()
        and set(targets["brainwide_status"].astype(str)).issubset({
            "estimated", "insufficient_focal_detection",
            "insufficient_comparator_support",
            "not_evaluated_ineligible_mapping", "gene_not_measured_in_axis",
        })
        and targets["rank_status"].astype(str).eq("ranked").any()
    )
    if not (effect_complete and within_complete and brainwide_complete):
        return pending
    return {
        "status": "rhesus_dual_axis_available",
        "result_label": "rhesus within-DA and brain-wide available",
        "coverage": (
            "Allen HMBA Macaca mulatta focal DA with a Chiou non-DA "
            "cross-cohort whole-brain reference"
        ),
        "notice_class": "atlas-note",
        "notice_title": "Rhesus dual-axis results available.",
        "notice_body": (
            f"Allen HMBA contributes {n_cells:,} taxonomy-defined dopamine neurons "
            f"from {n_donors} contributing rhesus donors. Macaca nemestrina is "
            f"excluded. The separate Chiou reference contributes {reference_cells:,} "
            f"non-DA nuclei across {reference_donors} rhesus donors after exact "
            "exclusion of all 3,645 source-annotated dopaminergic nuclei. The "
            "brain-wide axis is cross-cohort and not donor-matched. Rare focal "
            "populations remain unavailable when Allen donor-cell support is insufficient."
        ),
        "footer": (
            "Rhesus within-DA uses Allen HMBA; brain-wide specificity uses a "
            "DA-excluded Chiou cross-cohort reference"
        ),
    }


def _normalize_entity_url_state(state: AtlasState) -> None:
    """Keep copied URLs unambiguous about the active target or drug dossier."""

    if state.view == "drug":
        if state.target:
            state.target = ""
    elif state.drug:
        state.drug = ""


def _open_drug_dossier(state: AtlasState, drug_id: object) -> None:
    """Open one drug dossier without transiently losing its URL identity."""

    value = str(drug_id).strip()
    if not value:
        return
    state.view = "drug"
    state.drug = value
    _normalize_entity_url_state(state)


def _card(label: str, value: str) -> pn.pane.HTML:
    return pn.pane.HTML(
        '<div class="atlas-card">'
        f'<div class="atlas-card-label">{escape(label)}</div>'
        f'<div class="atlas-card-value">{escape(value)}</div></div>',
        width=250, sizing_mode="fixed", stylesheets=[_CSS],
    )


def _selection_story(
    release: AtlasRelease,
    trait: str,
    species: str,
    hierarchy: str,
    population: str,
) -> pn.pane.HTML:
    """State the active scientific question in one compact, data-backed sentence."""

    trait_label = TRAITS.get(trait, trait)
    effect_text = "not estimated"
    donor_text = "not available"
    study_text = "not available"
    cell_text = "not available"
    status_text = "unavailable"
    if population and "scdrs_population_effects" in release.inspection.available_tables:
        rows = release.read_table(
            "scdrs_population_effects",
            columns=[
                "population_id", "effect", "n_donors", "n_studies", "n_cells", "status",
                "is_primary_cohort",
            ],
            filters=[
                ("species", "==", species),
                ("trait_id", "==", trait),
                ("hierarchy_level", "==", hierarchy),
                ("population_id", "==", population),
            ],
        ).to_pandas()
        if "is_primary_cohort" in rows and rows["is_primary_cohort"].notna().any():
            rows = rows[rows["is_primary_cohort"].eq(True)]
        if len(rows):
            row = rows.iloc[0]
            effect = pd.to_numeric(pd.Series([row.effect]), errors="coerce").iloc[0]
            effect_text = f"{effect:.3f}" if pd.notna(effect) else "not estimated"
            donors = pd.to_numeric(pd.Series([row.n_donors]), errors="coerce").iloc[0]
            studies = pd.to_numeric(pd.Series([row.n_studies]), errors="coerce").iloc[0]
            cells = pd.to_numeric(pd.Series([row.n_cells]), errors="coerce").iloc[0]
            donor_text = f"{int(donors):,}" if pd.notna(donors) else "not available"
            study_text = f"{int(studies):,}" if pd.notna(studies) else "not available"
            cell_text = f"{int(cells):,}" if pd.notna(cells) else "not available"
            status_text = str(row.status)
    rank_text = (
        "Donor-aware within-DA ordering. Whole-brain specificity and joint rank are unavailable."
        if species == "macaque"
        else "Rank = the smaller of the within-DA and whole-brain selectivity percentiles."
    )
    return pn.pane.HTML(
        '<div class="atlas-selection-story" role="status" aria-live="polite">'
        '<div><div class="atlas-context-kicker">scDRS-selected DA context</div>'
        f'<div class="atlas-context-title">{escape(str(population or "Select population"))}</div>'
        f'<div class="atlas-context-trait">{escape(trait_label)} · '
        f'{escape("Rhesus macaque" if species == "macaque" else species.title())} · '
        f'{escape(status_text)}</div></div>'
        '<div class="atlas-context-metrics">'
        f'<div class="atlas-context-metric"><b>{escape(effect_text)}</b><span>scDRS effect</span></div>'
        f'<div class="atlas-context-metric"><b>{escape(donor_text)}</b><span>donors</span></div>'
        f'<div class="atlas-context-metric"><b>{escape(study_text)}</b><span>studies</span></div>'
        f'<div class="atlas-context-metric"><b>{escape(cell_text)}</b><span>cells</span></div>'
        '</div>'
        f'<div class="atlas-rank-rule">{escape(rank_text)} Supporting evidence never reranks.</div>'
        '</div>',
        sizing_mode="stretch_width", stylesheets=[_CSS],
    )


def _evidence_chain(steps: list[tuple[str, object]]) -> pn.pane.HTML:
    nodes = []
    for index, (label, value) in enumerate(steps):
        if index:
            nodes.append('<span class="atlas-chain-arrow" aria-hidden="true">→</span>')
        nodes.append(
            '<div class="atlas-chain-node" role="listitem">'
            f'<div class="atlas-chain-label">{escape(str(label))}</div>'
            f'<div class="atlas-chain-value">{escape(str(value))}</div></div>'
        )
    return pn.pane.HTML(
        '<div class="atlas-evidence-chain" role="list" '
        'aria-label="Evidence chain">' + "".join(nodes) + "</div>",
        sizing_mode="stretch_width", stylesheets=[_CSS],
    )


def _workspace_with_drawer(workspace, dossier) -> pn.FlexBox:
    drawer = pn.Card(
        dossier,
        title="Selected target evidence",
        collapsed=False,
        sizing_mode="stretch_width",
        css_classes=["atlas-evidence-drawer"],
        header_background="#f4faf7",
        styles={
            "flex": "1 1 410px",
            "min-width": "340px",
            "border": "1px solid #dfe5e8",
            "border-radius": "12px",
            "box-shadow": "0 1px 2px rgba(23,33,43,.04)",
            "overflow": "hidden",
        },
    )
    return pn.FlexBox(
        pn.Column(
            workspace,
            sizing_mode="stretch_width",
            css_classes=["atlas-workspace-main"],
            styles={"flex": "1 1 720px", "min-width": "0"},
        ),
        drawer,
        sizing_mode="stretch_width",
        styles={"gap": "14px", "align-items": "flex-start", "flex-wrap": "wrap"},
    )


def _csv_download(frame: pd.DataFrame, filename: str, label: str) -> pn.widgets.FileDownload:
    def callback():
        return io.BytesIO(frame.to_csv(index=False).encode("utf-8"))

    return pn.widgets.FileDownload(
        callback=callback,
        filename=filename,
        label=label,
        button_type="default",
        align="end",
        width=max(150, min(270, len(label) * 8 + 28)),
        sizing_mode="fixed",
    )


def _file_download(path, filename: str, label: str) -> pn.widgets.FileDownload:
    path = None if path is None else Path(path)

    def callback():
        if path is None or not path.is_file():
            raise FileNotFoundError(path)
        return io.BytesIO(path.read_bytes())

    return pn.widgets.FileDownload(
        callback=callback,
        filename=filename,
        label=label,
        button_type="default",
        align="end",
        disabled=path is None or not path.is_file(),
        width=max(150, min(270, len(label) * 8 + 28)),
        sizing_mode="fixed",
    )


def _explorer_link(population: str = "", target: str = "") -> pn.pane.HTML:
    context = " · ".join(value for value in (population, target) if value)
    suffix = f" Current atlas context: {escape(context)}." if context else ""
    return pn.pane.HTML(
        '<div class="atlas-context-bar"><span>Inspect the selected biological '
        'population in the cell-level atlas.</span>'
        '<a class="atlas-explorer-link" href="/" target="_blank" rel="noopener">'
        'Open DA cell explorer</a>' + suffix + "</div>",
        sizing_mode="stretch_width",
    )


def _download_row(*widgets) -> pn.FlexBox:
    return pn.FlexBox(
        *widgets,
        sizing_mode="stretch_width",
        styles={"gap": "8px", "flex-wrap": "wrap", "align-items": "flex-end"},
    )


def _population_options_and_leader(
    release: AtlasRelease,
    *,
    species: str,
    trait: str,
    hierarchy: str,
) -> tuple[list[str], str, set[str]]:
    """Return valid populations and the frozen primary scDRS leader."""

    available = set(release.inspection.available_tables)
    populations: set[str] = set()
    target_populations_at_level: set[str] = set()
    if "target_population_selectivity" in available:
        target_rows = release.read_table(
            "target_population_selectivity",
            columns=["population_id"],
            filters=[("species", "==", species), ("trait_id", "==", trait)],
        ).to_pandas()
        target_populations = set(target_rows["population_id"].dropna().astype(str))
        if target_populations and "population_registry" in available:
            registry = release.read_table(
                "population_registry",
                columns=["species", "population_id", "hierarchy_level"],
                filters=[("species", "==", species)],
            ).to_pandas()
            target_populations_at_level = set(
                registry.loc[
                    registry["hierarchy_level"].astype(str).eq(hierarchy)
                    & registry["population_id"].astype(str).isin(target_populations),
                    "population_id",
                ].astype(str)
            )
            populations.update(target_populations_at_level)
    if "scdrs_population_effects" in available:
        effects = release.read_table(
            "scdrs_population_effects",
            columns=[
                "population_id", "is_primary_cohort", "status",
            ],
            filters=[
                ("species", "==", species),
                ("trait_id", "==", trait),
                ("hierarchy_level", "==", hierarchy),
            ],
        ).to_pandas()
        if "is_primary_cohort" in effects and effects["is_primary_cohort"].notna().any():
            effects = effects[effects["is_primary_cohort"].eq(True)]
        populations.update(
            effects.loc[
                effects["status"].astype(str).isin(
                    ["estimated", "single_donor_descriptive"]
                ),
                "population_id",
            ]
            .dropna().astype(str)
        )
    leader = ""
    if populations and "trait_population_leads" in available:
        leads = release.read_table(
            "trait_population_leads",
            columns=[
                "population_id", "lead_status", "is_primary_cohort",
            ],
            filters=[
                ("species", "==", species),
                ("trait_id", "==", trait),
                ("hierarchy_level", "==", hierarchy),
            ],
        ).to_pandas()
        if "is_primary_cohort" in leads and leads["is_primary_cohort"].notna().any():
            leads = leads[leads["is_primary_cohort"].eq(True)]
        preferred = target_populations_at_level or populations
        leaders = sorted(
            set(
                leads.loc[leads["lead_status"].astype(str).eq("leader"), "population_id"]
                .dropna().astype(str)
            )
            & preferred
        )
        if len(leaders) == 1:
            leader = leaders[0]
    return sorted(populations), leader, target_populations_at_level


def _coverage_panel(release: AtlasRelease) -> pn.Column:
    inspection = release.inspection
    rows = inspection.row_counts
    manifest = release.manifest_metadata()
    readiness = manifest.get("readiness", {}) if isinstance(manifest, dict) else {}
    regulatory = readiness.get("regulatory_invariants", {}) or {}
    genetics_invariants = readiness.get("causal_genetics_invariants", {}) or {}
    label_invariants = readiness.get("label_acquisition_invariants", {}) or {}
    duplicate_invariants = readiness.get(
        "scdrs_duplicate_sensitivity_input_invariants", {}
    ) or {}
    polypharmacology_invariants = readiness.get("polypharmacology_invariants", {}) or {}
    activity_invariants = readiness.get("drug_target_activity_invariants", {}) or {}
    context_invariants = readiness.get("drug_context_invariants", {}) or {}
    coupling_invariants = readiness.get("target_coupling_invariants", {}) or {}
    macaque_state = _macaque_dataset_status(release)
    cards = pn.FlexBox(
        _card("Regulatory products", f"{rows.get('regulatory_products', 0):,}"),
        _card("Active moieties", f"{rows.get('active_moieties', 0):,}"),
        _card("FDA-linked targets", f"{int(regulatory.get('fda_linked_targets', 0)):,}"),
        _card(
            "FDA targets with causal genetics",
            f"{int(genetics_invariants.get('fda_targets_with_evidence', 0)):,}",
        ),
        _card("Selectivity rows", f"{rows.get('target_population_selectivity', 0):,}"),
        _card("Target-scDRS coupling rows", f"{rows.get('target_trait_coupling', 0):,}"),
        _card(
            "Complete drug portfolios",
            f"{int(polypharmacology_invariants.get('portfolio_rows', 0)):,}",
        ),
        _card(
            "Source-reported activity rows",
            f"{int(activity_invariants.get('source_reported_activity_rows', 0)):,}",
        ),
        sizing_mode="stretch_width",
        styles={"gap": "10px"},
    )
    missing = "\n".join(f"- `{name}.parquet`" for name in inspection.missing_core_tables)
    errors = "\n".join(f"- {message}" for message in inspection.errors)
    blockers = "\n".join(f"- {message}" for message in inspection.all_blockers)
    blocker_count = len(inspection.all_blockers)
    status = pn.Column(
        pn.pane.HTML(
            '<div style="display:flex;justify-content:space-between;gap:12px;'
            'align-items:center;border:1px solid #dfe5e8;border-radius:10px;'
            'padding:10px 12px;background:#f8faf9">'
            f'<div><b>Release {escape(inspection.release_id)}</b><br>'
            f'<span style="font-size:10px;color:#66727d">{escape(inspection.release_status)}</span></div>'
            f'<div style="font-size:11px;color:{"#a61e4d" if blocker_count else "#087f5b"}">'
            f'{blocker_count} release blocker{"s" if blocker_count != 1 else ""}</div></div>'
        ),
        pn.Card(
            pn.pane.Markdown(
                f"Directory: `{inspection.directory}`\n\n"
                + (f"#### Core tables still required\n{missing}\n\n" if missing else "")
                + (f"#### Release checks\n{errors}\n\n" if errors else "")
                + (f"#### Release blockers\n{blockers}" if blockers else "All release checks passed.")
            ),
            title="Release validation details", collapsed=True, collapsible=True,
            header_background="#f4faf7", active_header_background="#e8f5ef",
            sizing_mode="stretch_width",
            styles={"border": "1px solid #dfe5e8", "border-radius": "9px", "overflow": "hidden"},
        ),
        sizing_mode="stretch_width",
    )
    inventory = pd.DataFrame(
        [
            {
                "table_name": name,
                "rows": rows[name],
                "public_core": name in set(CORE_TABLES),
            }
            for name in sorted(rows)
        ]
    )
    inventory_table = pn.widgets.Tabulator(
        inventory,
        disabled=True,
        pagination="local",
        page_size=18,
        height=520,
        sizing_mode="stretch_width",
    )
    context_available = 0
    context_total = rows.get("drug_target_trait_contexts", 0)
    if "drug_target_trait_contexts" in inspection.available_tables:
        try:
            context = release.read_table(
                "drug_target_trait_contexts", columns=["value"]
            ).to_pandas()
            context_available = int(context["value"].astype(str).ne("not_available").sum())
        except Exception:
            context_available = 0
    evidence_readiness = pd.DataFrame(
        [
            {
                "evidence_layer": "Dual selectivity",
                "status": "available" if rows.get("target_population_selectivity", 0) else "pending",
                "coverage": f"{rows.get('target_population_selectivity', 0):,} target-population rows",
                "rank_role": "rank-driving",
            },
            {
                "evidence_layer": "DA genetic-liability-program coexpression",
                "status": (
                    "available" if rows.get("target_trait_coupling", 0) else "pending"
                ),
                "coverage": (
                    f"{int(coupling_invariants.get('estimated_rows', 0)):,}/"
                    f"{int(coupling_invariants.get('rows', 0)):,} "
                    "target-population-method rows estimated; "
                    f"{int(coupling_invariants.get('targets', 0)):,} targets"
                ),
                "rank_role": "supporting only",
            },
            {
                "evidence_layer": "Exact-study causal genetics",
                "status": "available_with_explicit_unmatched_traits",
                "coverage": (
                    f"{int(genetics_invariants.get('exact_study_traits', 0))}/10 exact-study traits; "
                    f"{int(genetics_invariants.get('fda_targets_with_evidence', 0)):,} FDA targets"
                ),
                "rank_role": "supporting only",
            },
            {
                "evidence_layer": "Brain or neuronal QTL genetics",
                "status": "available",
                "coverage": (
                    f"{int(genetics_invariants.get('fda_brain_or_neuronal_evidence_rows', 0)):,} "
                    "ontology-classified source rows"
                ),
                "rank_role": "supporting only",
            },
            {
                "evidence_layer": "openFDA drug labels",
                "status": str(label_invariants.get("acquisition_status", "not_pinned")),
                "coverage": (
                    f"{int(label_invariants.get('matched_partitions', 0))}/"
                    f"{int(label_invariants.get('source_partitions', 0))} partitions; "
                    f"{int(label_invariants.get('matched_labels', 0)):,} matched labels"
                ),
                "rank_role": "drug-grain supporting only",
            },
            {
                "evidence_layer": "Complete polypharmacology",
                "status": "available" if polypharmacology_invariants else "pending",
                "coverage": (
                    f"{int(polypharmacology_invariants.get('portfolio_rows', 0)):,} portfolios; "
                    f"{int(polypharmacology_invariants.get('entity_target_rows', 0)):,} "
                    "entity-target summaries"
                ),
                "rank_role": "supporting only",
            },
            {
                "evidence_layer": "Source action adjudication",
                "status": "source_only_unadjudicated" if polypharmacology_invariants else "pending",
                "coverage": (
                    f"{int(polypharmacology_invariants.get('source_conflict_rows', 0)):,} "
                    "unadjudicated source-conflict rows"
                ),
                "rank_role": "supporting only",
            },
            {
                "evidence_layer": "Source-reported assay activity",
                "status": "available_not_harmonized" if activity_invariants else "pending",
                "coverage": (
                    f"{int(activity_invariants.get('source_reported_activity_rows', 0)):,}/"
                    f"{int(activity_invariants.get('activity_evidence_rows', 0)):,} rows with values; "
                    f"{int(activity_invariants.get('distinct_reported_endpoints', 0))} endpoints"
                ),
                "rank_role": "supporting only",
            },
            {
                "evidence_layer": "CNS, indication, safety, and direction contexts",
                "status": (
                    "partial_jurisdiction_unresolved"
                    if context_available else "pending"
                ),
                "coverage": (
                    f"{context_available:,}/{context_total:,} context rows populated; "
                    f"{int(context_invariants.get('entity_target_pairs', 0)):,} entity-target pairs; "
                    "FDA-specific labels, CNS exposure, and direction remain pending"
                ),
                "rank_role": "supporting only",
            },
            {
                "evidence_layer": "Duplicate-corrected scDRS sensitivity",
                "status": str(duplicate_invariants.get("scoring_status", "not_prepared")),
                "coverage": (
                    f"{int(duplicate_invariants.get('traits', 0))}/10 corrected inputs; "
                    f"{int(duplicate_invariants.get('duplicate_symbols', 0))} duplicate symbols"
                ),
                "rank_role": "population-selection sensitivity",
            },
            {
                "evidence_layer": "Rhesus within-DA selectivity",
                "status": macaque_state["status"],
                "coverage": macaque_state["coverage"],
                "rank_role": "within-DA only; joint rank unavailable",
            },
        ]
    )
    evidence_table = pn.widgets.Tabulator(
        evidence_readiness,
        disabled=True,
        pagination="local",
        page_size=10,
        height=300,
        sizing_mode="stretch_width",
    )
    context_layers = {
        "Indication context": {
            "indication", "approved_indication",
            "structured_indication_jurisdiction_unresolved",
        },
        "Contraindication context": {
            "contraindication",
            "structured_contraindication_jurisdiction_unresolved",
        },
        "Off-label use": {"structured_off_label_use"},
        "CNS exposure": {"cns", "cns_exposure", "bbb"},
        "Directional evidence": {"direction", "benefit_liability_direction"},
    }
    context_rows = pd.DataFrame()
    if "drug_target_trait_contexts" in inspection.available_tables:
        try:
            context_rows = release.read_table(
                "drug_target_trait_contexts",
                columns=[
                    "trait_id", "entity_type", "entity_id", "target_id",
                    "context_type", "status", "value", "adjudication_method",
                ],
                filters=[("value", "!=", "not_available")],
            ).to_pandas()
        except Exception:
            context_rows = pd.DataFrame()
    context_coverage_rows = []
    for trait_id in TRAITS:
        trait_rows = (
            context_rows[context_rows["trait_id"].astype(str).eq(trait_id)]
            if not context_rows.empty else context_rows
        )
        for layer, context_types in context_layers.items():
            block = (
                trait_rows[
                    trait_rows["context_type"].astype(str).str.lower().isin(
                        context_types
                    )
                ].copy()
                if not trait_rows.empty else pd.DataFrame()
            )
            if not block.empty:
                entity_count = int(
                    block[["entity_type", "entity_id"]].drop_duplicates().shape[0]
                )
                target_count = int(block["target_id"].astype(str).nunique())
                unresolved = block["status"].astype(str).str.contains(
                    "jurisdiction_unresolved"
                ).all()
                evidence_status = (
                    "available_supporting_jurisdiction_unresolved"
                    if unresolved else "available"
                )
                jurisdiction = "unresolved" if unresolved else "source-defined"
                mapping_tiers = sorted(
                    {
                        str(value).split(":", 1)[1]
                        for value in block["adjudication_method"].dropna().astype(str)
                        if str(value).startswith(
                            "curated_drugcentral_concept_registry:"
                        )
                    }
                )
            else:
                entity_count = 0
                target_count = 0
                evidence_status = "unavailable"
                jurisdiction = "not available"
                mapping_tiers = []
            context_coverage_rows.append(
                {
                    "trait_id": trait_id,
                    "trait": TRAITS[trait_id],
                    "context_layer": layer,
                    "context_rows": len(block),
                    "drug_entities": entity_count,
                    "targets_in_complete_portfolios": target_count,
                    "evidence_status": evidence_status,
                    "jurisdiction": jurisdiction,
                    "trait_mapping_tiers": ", ".join(mapping_tiers) or "not available",
                    "rank_role": "supporting only",
                }
            )
    context_coverage = pd.DataFrame(context_coverage_rows)
    context_coverage_table = pn.widgets.Tabulator(
        context_coverage,
        disabled=True,
        pagination="local",
        page_size=15,
        height=480,
        sizing_mode="stretch_width",
    )
    genetics_coverage = pd.DataFrame()
    if "open_targets_genetics_evidence_coverage" in inspection.available_tables:
        genetics_coverage = release.read_table(
            "open_targets_genetics_evidence_coverage"
        ).to_pandas()
        if not genetics_coverage.empty:
            genetics_coverage.insert(
                2,
                "trait_name",
                genetics_coverage["trait_id"].map(TRAITS).fillna(
                    genetics_coverage["trait_id"]
                ),
            )
    genetics_columns = [
        "trait_id", "trait_name", "selected_study_id", "n_credible_sets",
        "n_source_l2g_rows", "n_source_qtl_colocalisation_rows",
        "n_fda_target_evidence_rows", "n_fda_targets_with_evidence",
        "n_fda_brain_or_neuronal_evidence_rows", "evidence_status",
    ]
    genetics_columns = [
        column for column in genetics_columns if column in genetics_coverage
    ]
    genetics_coverage_table = pn.widgets.Tabulator(
        genetics_coverage[genetics_columns] if genetics_columns else pd.DataFrame(),
        disabled=True,
        pagination="local",
        page_size=10,
        height=360,
        sizing_mode="stretch_width",
    )
    def target_coverage_counts(table_name: str) -> tuple[int, int]:
        if table_name not in inspection.available_tables:
            return 0, 0
        try:
            frame = release.read_table(
                table_name, columns=["target_coverage_status"]
            ).to_pandas()
        except Exception:
            return 0, 0
        if "target_coverage_status" not in frame:
            return 0, 0
        resolved = int(
            frame["target_coverage_status"].astype(str).eq(
                "resolved_human_target"
            ).sum()
        )
        return resolved, int(len(frame) - resolved)

    moieties_with_target, moieties_without_target = target_coverage_counts(
        "active_moiety_target_coverage"
    )
    substances_with_target, substances_without_target = target_coverage_counts(
        "regulatory_substance_target_coverage"
    )
    regulatory_funnel = pd.DataFrame(
        [
            {
                "entity_level": "Regulatory products",
                "total": int(regulatory.get("products", rows.get("regulatory_products", 0))),
                "with_resolved_human_target": int(
                    regulatory.get("products_with_target", 0)
                ),
                "without_resolved_human_target": int(
                    regulatory.get("products_without_target", 0)
                ),
                "coverage_definition": "explicit product-to-substance-to-target route",
            },
            {
                "entity_level": "Exact regulatory substances",
                "total": int(regulatory.get("exact_substances", rows.get("regulatory_substances", 0))),
                "with_resolved_human_target": substances_with_target,
                "without_resolved_human_target": substances_without_target,
                "coverage_definition": "exact substance-level target evidence",
            },
            {
                "entity_level": "Explicit active moieties",
                "total": int(regulatory.get("active_moieties", rows.get("active_moieties", 0))),
                "with_resolved_human_target": moieties_with_target,
                "without_resolved_human_target": moieties_without_target,
                "coverage_definition": "explicit GSRS moiety relationship and target evidence",
            },
            {
                "entity_level": "Distinct FDA-linked human genes",
                "total": int(regulatory.get("fda_linked_targets", 0)),
                "with_resolved_human_target": int(regulatory.get("fda_linked_targets", 0)),
                "without_resolved_human_target": 0,
                "coverage_definition": "comprehensive substance-level human-target union",
            },
        ]
    )
    regulatory_funnel_table = pn.widgets.Tabulator(
        regulatory_funnel, disabled=True, pagination=None, height=230,
        sizing_mode="stretch_width",
    )
    if "target_population_selectivity" in inspection.available_tables:
        mapping = release.read_table(
            "target_population_selectivity",
            columns=["species", "gene_mapping_status", "rank_status"],
        ).to_pandas()
        mapping_coverage = (
            mapping.groupby(
                ["species", "gene_mapping_status", "rank_status"],
                dropna=False, sort=True,
            ).size().rename("rows").reset_index()
        )
        mapping_note = pn.pane.Markdown(
            "Counts are target-population-trait rows. Orthology failure remains explicit "
            "and is never converted to zero expression."
        )
    else:
        mapping_coverage = pd.DataFrame(
            [
                {
                    "species": species,
                    "gene_mapping_status": "pending dual-selectivity materialization",
                    "rank_status": "unavailable",
                    "rows": 0,
                }
                for species in ("human", "mouse", "macaque")
            ]
        )
        mapping_note = pn.pane.Markdown(
            "Target mapping and ortholog-loss counts remain pending until the complete "
            "genome-wide selectivity table is materialized. No loss count is inferred."
        )
    mapping_coverage_table = pn.widgets.Tabulator(
        mapping_coverage, disabled=True, pagination="local", page_size=12,
        height=280, sizing_mode="stretch_width",
    )
    if "cell_partition_audit" in inspection.available_tables:
        partition_audit = release.read_table("cell_partition_audit").to_pandas()
        partition_panel = pn.Column(
            pn.widgets.Tabulator(
                partition_audit, disabled=True, pagination="local", page_size=12,
                height=360, sizing_mode="stretch_width",
            ),
            _csv_download(
                partition_audit, "cell_partition_audit.csv",
                "Download DA-exclusion audit",
            ),
            sizing_mode="stretch_width",
        )
    else:
        partition_panel = pn.pane.HTML(
            '<div class="atlas-warning"><b>Public DA-exclusion audit pending.</b> '
            'Source manifests remain development evidence, but exact parent, DA, non-DA, '
            'ambiguous, intersection, and union counts will appear here only after the '
            'contracted cell_partition_audit table is released.</div>'
        )
    artifacts = release.download_artifacts()
    if artifacts:
        links = "".join(
            '<li><a href="' + escape(str(record["download_url"]), quote=True)
            + '" target="_blank" rel="noopener">' + escape(str(record["label"]))
            + "</a> (" + f'{int(record["bytes"]):,}' + " bytes; SHA256 <code>"
            + escape(str(record["sha256"])) + "</code>)</li>"
            for record in artifacts
        )
        downloads = pn.pane.HTML(
            '<div class="atlas-card"><div class="atlas-card-label">Stable downloads</div>'
            '<p>These files are generated from the same manifest-validated Parquet tables '
            'used by this application.</p><ul>' + links + "</ul></div>",
            sizing_mode="stretch_width",
        )
    else:
        downloads = pn.pane.HTML(
            '<div class="atlas-warning"><b>Full-release download pending.</b> '
            'A stable archive and checksum file appear here only after every release gate passes.</div>',
            sizing_mode="stretch_width",
        )
    direct_downloads = _download_row(
        _file_download(
            inspection.manifest_path,
            "release_manifest.json",
            "Download release manifest",
        ),
        _file_download(
            release.directory / "data_dictionary.parquet",
            "data_dictionary.parquet",
            "Download data dictionary",
        ),
    )
    methods = pn.Accordion(
        (
            "Disease population selection",
            pn.pane.Markdown(
                "scDRS is summarized by biological donor within each frozen HMoE DA "
                "population. The trait leader or justified lead set is selected from the "
                "donor-aware population effects before FDA targets are considered. Human "
                "primary effects combine control donors from the integrated Kamath and "
                "Siletti atlas with study retained explicitly; Kamath remains the subtype "
                "taxonomy ground truth. For each of the ten human traits, scDRS is "
                "regenerated from the scientific object's nonnegative integer count matrix. "
                "Kamath controls and Siletti controls receive separate score calibration "
                "before entering one integrated primary estimate. Kamath PD and LBD are "
                "calibrated within condition only for labelled secondary sensitivities. "
                "Mouse primary "
                "effects are explicitly condition-balanced across two control and two LRRK2 "
                "donors; two-donor condition-specific results are descriptive sensitivities."
            ),
        ),
        (
            "Expression and depth correction",
            pn.pane.Markdown(
                "Integrated atlas objects define exact cells, HMoE labels, donor metadata, "
                "and display coordinates. Integrated latent values do not supply quantitative "
                "expression; only an explicitly verified raw-count matrix may be used. Raw "
                "integer counts are summed into donor-by-population pseudobulks and converted "
                "to full-library log2 CPM independently within each species and source "
                "dataset. Absolute expression is never compared across datasets or species."
            ),
        ),
        (
            "Dual selectivity and rank",
            pn.pane.Markdown(
                "Selectivity is computed genome-wide. Axis 1 is the focal population's "
                "donor-paired contrast against pooled rest of DA. Axis 2 is the corresponding "
                "minimum contrast against true "
                "neuronal plus non-neuronal brain-wide comparators after exact DA exclusion. "
                "DA exclusion follows source taxonomy, cell-identity provenance, and the "
                "validated atlas crosswalk; it is never defined by TH, VGLUT2, or another "
                "single marker. "
                "Confidence intervals and donor support are reported as evidence, not required "
                "as additional discovery gates, and genome-wide FDR is reported without "
                "reranking. The persisted joint score is the smaller "
                "of the two direction-aware percentiles. A target measured on both axes but "
                "nonpositive on either axis is retained explicitly and receives no misleading "
                "dual-selectivity rank."
            ),
        ),
        (
            "Target-scDRS coupling",
            pn.pane.Markdown(
                "DA genetic-liability-program coexpression is a supporting within-population "
                "association, not an additional ranking axis. It pairs one depth-corrected "
                "target-expression summary with one target-aware leave-out scDRS summary per "
                "donor and HMoE population. Study, condition, cohort, and assay strata are "
                "removed before equal-donor inference. Leave-LD-block-out is primary when "
                "mapped, leave-target-out is the fallback, and leave-chromosome-out is a "
                "sensitivity. Circularity, FDR, donor support, and leave-one-donor sign "
                "stability remain visible and cannot alter rank."
            ),
        ),
        (
            "FDA universe and supporting evidence",
            pn.pane.Markdown(
                "The regulatory denominator preserves every product and exact substance in "
                "the pinned Drugs@FDA and Purple Book releases, including products without a "
                "conventional human gene target. Active-moiety and exact-substance evidence "
                "retain separate provenance. Genetics, pharmacology, polypharmacology, CNS "
                "exposure, indication, safety, direction, and cross-species evidence are "
                "supporting axes and cannot alter dual-selectivity rank."
            ),
        ),
        (
            "Causal-genetics evidence",
            pn.pane.Markdown(
                "Open Targets 26.06 evidence is admitted only for an exact frozen GWAS "
                "study. L2G, gene-linked QTL colocalisation, and every source-returned "
                "fine-mapped credible-set variant remain separate. Brain and neuronal "
                "contexts use source ontology ancestry. Missing exact studies and exact "
                "studies with no FDA-target mapping remain explicit. No genetics field "
                "can alter dual-selectivity rank or establish treatment direction."
            ),
        ),
        (
            "Labels, indications, and safety",
            pn.pane.Markdown(
                "The pinned 14-partition openFDA acquisition is complete. Label records "
                "and source sections are matched to products, exact substances, and active "
                "moieties, remain at drug grain, and are not copied onto every molecular "
                "target. Unadjudicated label text is visible but cannot establish a "
                "trait-specific indication, benefit, liability, or treatment direction. "
                "Structured DrugCentral and B3DB context remains separately sourced and "
                "cannot alter rank."
            ),
        ),
        (
            "Duplicate-symbol scDRS sensitivity",
            pn.pane.Markdown(
                "The frozen discovery scores retain the installed parser's last-occurrence "
                "behavior. Corrected sensitivity inputs average duplicate MAGMA z weights "
                "once per biological gene and preserve every nonduplicate weight. The exact "
                "duplicate rows and corrected gene-set files are retained as a static audit. "
                "Cell rescoring is optional, rank-inert, and is not a production release gate."
            ),
        ),
        (
            "Rhesus macaque status",
            pn.pane.Markdown(
                "Allen HMBA NCBITaxon:9544 Macaca mulatta DA cells supply the HMoE "
                "population landscape and within-DA selectivity analysis. The strict cohort "
                "contains 3,368 dopamine neurons from four contributing donors; Macaca "
                "nemestrina cells are excluded. Brain-wide specificity uses the separate "
                "Chiou Macaca mulatta atlas as a fixed, donor-balanced regional reference "
                "after exact exclusion of all 3,645 source-annotated dopaminergic nuclei. "
                "This axis is cross-cohort and not donor-matched. Rare focal populations "
                "remain explicitly unavailable when Allen donor-cell support is insufficient."
            ),
        ),
        (
            "Citations, licenses, and limitations",
            pn.pane.Markdown(
                "The dataset registry and release manifest are the authoritative source "
                "and version records for citation. Upstream datasets retain their stated "
                "licenses. FDA approval applies to regulatory products, not genes or "
                "inferred target mechanisms. scDRS association, transcriptomic "
                "selectivity, genetics, and pharmacology are distinct evidence layers; "
                "none alone establishes treatment efficacy, safety, or direction. "
                "Human, mouse, and rhesus brain-wide axes use cross-cohort shared "
                "references rather than donor-matched whole-brain samples. Rhesus "
                "within-DA estimates use four contributing Allen HMBA donors, while "
                "rhesus brain-wide specificity uses the DA-excluded Chiou reference."
            ),
        ),
        sizing_mode="stretch_width",
    )
    if "dataset_registry" in inspection.available_tables:
        provenance = release.read_table("dataset_registry").to_pandas()
        provenance_panel = pn.Column(
            pn.pane.Markdown("#### Dataset provenance"),
            pn.widgets.Tabulator(
                provenance, disabled=True, pagination="local", page_size=12,
                height=380, sizing_mode="stretch_width",
            ),
            sizing_mode="stretch_width",
        )
    else:
        provenance_panel = pn.pane.Markdown(
            "#### Dataset provenance\nThe final dataset registry is not yet released."
        )
    if "source_citations" in inspection.available_tables:
        citations = release.read_table("source_citations").to_pandas()
        citation_columns = [
            "source_category", "source_name", "source_release", "citation",
            "doi", "accession", "license_name", "license_scope",
            "reuse_status", "used_for", "rank_input_role", "availability_status",
            "affects_dual_selectivity_rank",
        ]
        citation_table = pn.widgets.Tabulator(
            citations[citation_columns], disabled=True, pagination="local",
            page_size=18, height=520, sizing_mode="stretch_width",
        )
        citation_links = []
        for row in citations.itertuples(index=False):
            doi_link = (
                ' · <a href="https://doi.org/'
                + escape(str(row.doi), quote=True) + '" target="_blank" '
                + 'rel="noopener">DOI</a>'
                if str(row.doi).strip()
                else ""
            )
            citation_links.append(
                "<li><b>" + escape(str(row.source_name)) + "</b> ("
                + escape(str(row.source_release)) + "): "
                + '<a href="' + escape(str(row.source_url), quote=True)
                + '" target="_blank" rel="noopener">source</a>'
                + doi_link + " · "
                + '<a href="' + escape(str(row.license_url), quote=True)
                + '" target="_blank" rel="noopener">'
                + escape(str(row.license_name)) + "</a></li>"
            )
        citation_links_panel = pn.pane.HTML(
            '<div class="atlas-card"><div class="atlas-card-label">'
            "Canonical source and reuse links</div><ul>"
            + "".join(citation_links) + "</ul></div>",
            sizing_mode="stretch_width",
        )
        citation_panel = pn.Column(
            _csv_download(
                citations, "source_citations_and_licenses.csv",
                "Download source citations and licenses",
            ),
            citation_table,
            citation_links_panel,
            sizing_mode="stretch_width",
        )
    else:
        citation_panel = pn.pane.HTML(
            '<div class="atlas-warning"><b>Source citation registry unavailable.</b> '
            "No license or reuse status is inferred from a publication citation.</div>",
            sizing_mode="stretch_width",
        )
    coverage_sections = pn.Tabs(
        (
            "Regulatory coverage",
            pn.Column(
                _download_row(
                    _csv_download(
                        regulatory_funnel, "regulatory_target_resolution_funnel.csv",
                        "Download regulatory funnel",
                    )
                ),
                regulatory_funnel_table,
                mapping_note, mapping_coverage_table, partition_panel,
                sizing_mode="stretch_width",
            ),
        ),
        (
            "Evidence readiness",
            pn.Column(
                evidence_table,
                _download_row(
                    _csv_download(
                        context_coverage,
                        "trait_clinical_context_coverage.csv",
                        "Download context coverage",
                    ),
                    _csv_download(
                        genetics_coverage[genetics_columns]
                        if genetics_columns else pd.DataFrame(),
                        "causal_genetics_trait_coverage.csv",
                        "Download genetics coverage",
                    ),
                ),
                context_coverage_table, genetics_coverage_table,
                sizing_mode="stretch_width",
            ),
        ),
        ("Methods", methods),
        (
            "Sources & reuse",
            pn.Column(citation_panel, provenance_panel, sizing_mode="stretch_width"),
        ),
        ("Inventory", inventory_table),
        dynamic=True, sizing_mode="stretch_width",
    )
    return pn.Column(
        cards, status, downloads, direct_downloads, coverage_sections,
        sizing_mode="stretch_width",
    )


def _landscape_figure(frame: pd.DataFrame) -> go.Figure:
    trait_order = [trait for trait in TRAITS if trait in set(frame["trait_id"])]
    populations = sorted(frame["population_id"].astype(str).unique())
    index = pd.MultiIndex.from_product(
        [populations, trait_order], names=["population_id", "trait_id"]
    )
    grid = frame.set_index(["population_id", "trait_id"]).reindex(index).reset_index()
    effects = pd.to_numeric(grid["effect"], errors="coerce").to_numpy().reshape(
        len(populations), len(trait_order)
    )
    donors = pd.to_numeric(grid["n_donors"], errors="coerce").to_numpy().reshape(
        len(populations), len(trait_order)
    )
    studies = pd.to_numeric(grid["n_studies"], errors="coerce").to_numpy().reshape(
        len(populations), len(trait_order)
    )
    status = grid["status"].fillna("unavailable").to_numpy().reshape(
        len(populations), len(trait_order)
    )
    custom = np.empty((len(populations), len(trait_order), 3), dtype=object)
    custom[:, :, 0] = donors
    custom[:, :, 1] = studies
    custom[:, :, 2] = status
    zmin, zmax = percentile_color_limits(effects, diverging=True)
    figure = go.Figure(
        go.Heatmap(
            z=effects,
            x=[TRAITS[trait] for trait in trait_order],
            y=populations,
            customdata=custom,
            zmin=zmin,
            zmax=zmax,
            zmid=0,
            colorscale="RdBu_r",
            colorbar={"title": "scDRS population<br>effect"},
            hovertemplate=(
                "<b>%{y}</b><br>%{x}<br>effect: %{z:.3f}<br>"
                "donors: %{customdata[0]:.0f}<br>studies: %{customdata[1]:.0f}<br>"
                "status: %{customdata[2]}<extra></extra>"
            ),
        )
    )
    figure.update_layout(
        height=max(430, 27 * len(populations) + 155),
        template="plotly_white",
        margin={"l": 130, "r": 35, "t": 28, "b": 125},
        xaxis={"tickangle": -35},
        yaxis={"autorange": "reversed"},
    )
    return figure


def _disease_landscape(
    release: AtlasRelease,
    *,
    species: str,
    trait: str,
    hierarchy: str,
    population: str,
    state: AtlasState | None = None,
) -> pn.Column:
    if "scdrs_population_effects" not in release.inspection.available_tables:
        return pn.Column(
            empty_state(
                "◌",
                "Disease landscape is unavailable",
                "The scdrs_population_effects release table has not been built.",
            )
        )
    table = release.read_table(
        "scdrs_population_effects",
        columns=[
            "species", "trait_id", "hierarchy_level", "population_id",
            "analysis_cohort", "is_primary_cohort", "effect", "standard_error",
            "ci_low", "ci_high", "n_donors", "n_studies", "n_cells", "status",
        ],
        filters=[("species", "==", species), ("hierarchy_level", "==", hierarchy)],
    ).to_pandas()
    if table["is_primary_cohort"].notna().any():
        table = table[table["is_primary_cohort"].eq(True)]
    table = table[table["status"].isin(["estimated", "limited_donors"])]
    if table.empty:
        message = "No donor-supported populations exist for this selection"
        return pn.Column(empty_state("◌", message, "No values are inferred or imputed."))

    figure = pn.pane.Plotly(
        _landscape_figure(table),
        config={"displaylogo": False, "responsive": True},
        sizing_mode="stretch_width",
    )
    selected = table[table["trait_id"].eq(trait)].copy()
    selected["selected_population"] = selected["population_id"].eq(population)
    selected = selected.sort_values(
        ["selected_population", "effect", "population_id"],
        ascending=[False, False, True],
        kind="stable",
    )
    selected["confidence_interval"] = selected.apply(
        lambda row: (
            f"{row['ci_low']:.3f} to {row['ci_high']:.3f}"
            if pd.notna(row["ci_low"]) and pd.notna(row["ci_high"])
            else "not estimated"
        ),
        axis=1,
    )
    columns = [
        "population_id", "effect", "confidence_interval", "n_donors", "n_studies",
        "n_cells", "analysis_cohort", "status",
    ]
    table_widget = pn.widgets.Tabulator(
        selected[columns],
        disabled=state is None,
        selectable=1 if state is not None else False,
        editors={column: None for column in columns},
        pagination="local",
        page_size=15,
        sizing_mode="stretch_width",
        height=390,
        formatters={"effect": {"type": "number", "format": "0.000"}},
    )
    if state is not None:
        def select_from_landscape_plot(event):
            if event.new and event.new.get("points"):
                selected_population = event.new["points"][0].get("y")
                if selected_population:
                    state.population = str(selected_population)

        def select_from_landscape_table(event):
            if event.new:
                state.population = str(
                    selected.iloc[int(event.new[0])]["population_id"]
                )

        figure.param.watch(select_from_landscape_plot, "click_data")
        table_widget.param.watch(select_from_landscape_table, "selection")
    cohort_note = (
        "For human, each trait is one integrated Kamath-control plus "
        "Siletti-control analysis with study retained explicitly; internal "
        "score-calibration partitions are not separate analyses. "
        if species == "human"
        else ""
    )
    macaque_note = (
        "For rhesus macaque, effects use the strict Allen HMBA Macaca mulatta cohort "
        "of four biological donors; rare populations require adequate donor-cell support. "
        if species == "macaque"
        else ""
    )
    explanation = pn.pane.Markdown(
        "#### Disease landscape\n"
        "Each value is a donor-aware population effect for the frozen scDRS score. "
        + cohort_note
        + macaque_note
        + "The heatmap does not rank drugs or targets. Confidence intervals, donor "
        "counts, contributing-study count, cohort, and availability remain visible in "
        "the selected-trait table. A one-study population is not described as replicated "
        "across Kamath and Siletti."
    )
    download = _csv_download(
        selected[columns],
        f"scdrs_{species}_{trait}_{hierarchy}.csv",
        "Download selected trait",
    )
    return pn.Column(explanation, download, figure, table_widget, sizing_mode="stretch_width")


def _species_comparison(
    release: AtlasRelease,
    *,
    trait: str,
    hierarchy: str,
    population: str,
    target: str = "",
) -> pn.Column:
    resolved_target = target.strip().upper()
    if (
        resolved_target.startswith("HGNC:")
        and "target_population_selectivity" in release.inspection.available_tables
    ):
        target_rows = release.read_table(
            "target_population_selectivity",
            columns=[
                "species", "trait_id", "population_id", "target_id",
                "within_da_effect", "within_da_ci_low", "within_da_ci_high",
                "within_da_p_value", "within_da_q_value", "within_da_competitor_id",
                "brainwide_effect", "brainwide_ci_low", "brainwide_ci_high",
                "brainwide_p_value", "brainwide_q_value", "brainwide_competitor_id",
                "dual_selectivity_score", "dual_selectivity_rank", "rank_status",
                "focal_n_donors", "focal_n_cells", "gene_mapping_status",
            ],
            filters=[
                ("trait_id", "==", trait),
                ("target_id", "==", resolved_target),
            ],
        ).to_pandas()
        if not target_rows.empty:
            pair_rows = pd.DataFrame()
            if "cross_species_effects" in release.inspection.available_tables:
                pair_rows = release.read_table(
                    "cross_species_effects",
                    filters=[
                        ("trait_id", "==", trait),
                        ("target_id", "==", resolved_target),
                    ],
                ).to_pandas()
            pair_populations = pd.DataFrame()
            if not pair_rows.empty:
                contextual_pairs = pair_rows
                if population:
                    contextual_pairs = pair_rows[
                        (
                            pair_rows["source_population_id"].astype(str).eq(population)
                            & pair_rows["source_species"].astype(str).eq("human")
                        )
                        | (
                            pair_rows["target_population_id"].astype(str).eq(population)
                            & pair_rows["target_species"].astype(str).eq("human")
                        )
                    ]
                    if contextual_pairs.empty:
                        contextual_pairs = pair_rows
                source_populations = contextual_pairs[
                    ["source_species", "source_population_id"]
                ].rename(columns={
                    "source_species": "species",
                    "source_population_id": "population_id",
                })
                target_populations = contextual_pairs[
                    ["target_species", "target_population_id"]
                ].rename(columns={
                    "target_species": "species",
                    "target_population_id": "population_id",
                })
                pair_populations = pd.concat(
                    [source_populations, target_populations], ignore_index=True
                ).dropna().drop_duplicates()
            leader_rows = pd.DataFrame()
            if "trait_population_leads" in release.inspection.available_tables:
                leader_rows = release.read_table(
                    "trait_population_leads",
                    filters=[
                        ("trait_id", "==", trait),
                        ("hierarchy_level", "==", hierarchy),
                    ],
                ).to_pandas()
                if leader_rows["is_primary_cohort"].notna().any():
                    leader_rows = leader_rows[leader_rows["is_primary_cohort"].eq(True)]
                leader_rows = leader_rows[
                    leader_rows["lead_status"].eq("leader")
                ]
                if "analysis_role" in leader_rows:
                    leader_rows = leader_rows[
                        leader_rows["analysis_role"].eq("primary")
                    ]
                leader_rows = leader_rows[
                    ["species", "population_id"]
                ].drop_duplicates()
            selected_populations = (
                pair_populations if not pair_populations.empty else leader_rows
            )
            if not selected_populations.empty:
                species_with_leader = set(
                    selected_populations["species"].astype(str)
                )
                target_rows = target_rows[
                    ~target_rows["species"].astype(str).isin(species_with_leader)
                    | target_rows.set_index(["species", "population_id"]).index.isin(
                        selected_populations.set_index(
                            ["species", "population_id"]
                        ).index
                    )
                ]
            elif population:
                target_rows = target_rows[
                    target_rows["population_id"].astype(str).eq(population)
                ]
            target_rows = target_rows.drop_duplicates(
                ["species", "population_id"], keep="first"
            ).copy()
            missing_species = [
                value for value in ("human", "mouse", "macaque")
                if value not in set(target_rows["species"].astype(str))
            ]
            if missing_species:
                placeholders = []
                for missing_species_name in missing_species:
                    population_name = ""
                    if not selected_populations.empty:
                        candidates = selected_populations[
                            selected_populations["species"].astype(str).eq(
                                missing_species_name
                            )
                        ]
                        if not candidates.empty:
                            population_name = str(candidates.iloc[0]["population_id"])
                    placeholder = {column: np.nan for column in target_rows.columns}
                    placeholder.update({
                        "species": missing_species_name,
                        "population_id": population_name,
                    })
                    placeholders.append(placeholder)
                target_rows = pd.concat(
                    [target_rows, pd.DataFrame(placeholders)], ignore_index=True
                )
            species_order = pd.Categorical(
                target_rows["species"], categories=["human", "mouse", "macaque"],
                ordered=True,
            )
            target_rows = target_rows.assign(_species_order=species_order).sort_values(
                ["_species_order", "population_id"], kind="stable"
            ).drop(columns="_species_order").reset_index(drop=True)
            target_rows["species_population"] = (
                target_rows["species"].astype(str).str.title()
                + "<br>" + target_rows["population_id"].astype(str)
            )
            macaque_state = _macaque_dataset_status(release)
            target_rows["availability"] = np.where(
                target_rows["rank_status"].eq("ranked"), "ranked",
                np.where(
                    target_rows["rank_status"].eq(
                        "nonpositive_joint_selectivity"
                    ),
                    "measured; nonpositive joint selectivity",
                    np.where(
                        target_rows["species"].eq("macaque")
                        & (
                            (
                                pd.to_numeric(
                                    target_rows["within_da_effect"], errors="coerce"
                                ).notna()
                                & pd.to_numeric(
                                    target_rows["brainwide_effect"], errors="coerce"
                                ).isna()
                            )
                            | target_rows["target_id"].isna()
                        ),
                        macaque_state["result_label"],
                        target_rows["rank_status"].fillna("unavailable"),
                    ),
                ),
            )
            figure = make_subplots(
                rows=1, cols=2, horizontal_spacing=.13,
                subplot_titles=("Within vulnerable DA population", "Vs DA-excluded whole brain"),
            )
            for column_index, prefix, label, color in (
                (1, "within_da", "Within DA", "#3b5bdb"),
                (2, "brainwide", "Whole brain", "#087f5b"),
            ):
                plotted = target_rows[
                    pd.to_numeric(target_rows[f"{prefix}_effect"], errors="coerce").notna()
                ]
                effect = pd.to_numeric(plotted[f"{prefix}_effect"], errors="coerce")
                low = pd.to_numeric(plotted[f"{prefix}_ci_low"], errors="coerce")
                high = pd.to_numeric(plotted[f"{prefix}_ci_high"], errors="coerce")
                upper_error = (high - effect).clip(lower=0).fillna(0)
                lower_error = (effect - low).clip(lower=0).fillna(0)
                figure.add_trace(
                    go.Scatter(
                        x=effect, y=plotted["species_population"], mode="markers",
                        name=label, marker={"size": 11, "color": color},
                        customdata=plotted[["species", "population_id"]],
                        error_x={
                            "type": "data", "symmetric": False,
                            "array": upper_error,
                            "arrayminus": lower_error,
                        },
                        hovertemplate=(
                            "%{customdata[0]} · %{customdata[1]}<br>"
                            "effect: %{x:.3f}<extra>%{fullData.name}</extra>"
                        ),
                        showlegend=False,
                    ),
                    row=1, col=column_index,
                )
                figure.add_vline(
                    x=0, line={"color": "#9aa4ad", "dash": "dot"},
                    row=1, col=column_index,
                )
            category_order = target_rows["species_population"].astype(str).tolist()
            figure.update_layout(
                height=max(390, 58 * len(category_order) + 150),
                template="plotly_white",
                margin={"l": 145, "r": 35, "t": 55, "b": 55},
            )
            figure.update_xaxes(title_text="Selection-aware log2 CPM contrast")
            figure.update_yaxes(
                categoryorder="array", categoryarray=category_order,
                autorange="reversed", title_text=None,
            )
            columns = [
                "species", "population_id", "availability", "gene_mapping_status",
                "within_da_effect", "within_da_ci_low", "within_da_ci_high",
                "within_da_q_value", "within_da_competitor_id",
                "brainwide_effect", "brainwide_ci_low", "brainwide_ci_high",
                "brainwide_q_value", "brainwide_competitor_id",
                "dual_selectivity_score", "dual_selectivity_rank",
                "focal_n_donors", "focal_n_cells",
            ]
            comparison_table = pn.widgets.Tabulator(
                target_rows[columns], disabled=True, pagination=None,
                height=250, sizing_mode="stretch_width",
            )
            pair_columns = [
                "source_species", "target_species", "contrast",
                "source_effect", "source_ci_low", "source_ci_high",
                "source_percentile", "source_q_value", "source_competitor_id",
                "target_effect", "target_ci_low", "target_ci_high",
                "target_percentile", "target_q_value", "target_competitor_id",
                "availability_status", "direction_status", "mapping_status",
                "magnitude_comparison_status",
            ]
            pair_columns = [column for column in pair_columns if column in pair_rows]
            pair_table = pn.widgets.Tabulator(
                pair_rows[pair_columns] if pair_columns else pd.DataFrame(),
                disabled=True, pagination="local", page_size=10,
                height=320, sizing_mode="stretch_width",
            )
            different_population = (
                not pair_rows.empty
                and pair_rows["mapping_status"].astype(str).eq(
                    "same_human_target_but_different_trait_relevant_hmoe_populations"
                ).any()
            )
            if different_population:
                comparability_notice = pn.pane.HTML(
                    '<div class="atlas-warning"><b>Different trait-relevant DA populations.</b> '
                    'The within-species effects remain visible, but these species rows are '
                    'not labelled directionally replicated or discordant. Direction '
                    'comparison requires the identical HMoE population ID.</div>'
                )
            else:
                comparability_notice = pn.pane.HTML(
                    '<div class="atlas-note"><b>Population-matched comparison.</b> '
                    'Direction status is evaluated only for identical HMoE population IDs.</div>'
                )
            return pn.Column(
                pn.pane.HTML(
                    '<div style="font-size:16px;font-weight:750;color:#17212b">'
                    'Same-trait, same-target comparison</div>'
                    f'<div style="font-size:11px;color:#66727d;line-height:1.4;margin-top:3px">'
                    f'{escape(resolved_target)} across the mapped {escape(TRAITS[trait])} '
                    'DA populations. Effects and intervals remain species-specific.</div>'
                ),
                comparability_notice,
                _download_row(
                    _csv_download(
                        target_rows[columns],
                        f"species_target_{resolved_target.replace(':', '_')}_{trait}.csv",
                        "Download per-species target rows",
                    ),
                    _csv_download(
                        pair_rows[pair_columns] if pair_columns else pd.DataFrame(),
                        f"species_pairs_{resolved_target.replace(':', '_')}_{trait}.csv",
                        "Download species-pair evidence",
                    ),
                ),
                pn.pane.Plotly(
                    figure, config={"displaylogo": False, "responsive": True},
                    sizing_mode="stretch_width",
                ),
                pn.Accordion(
                    ("Exact per-species estimates", comparison_table),
                    ("Explicit species-pair evidence", pair_table),
                    active=[], sizing_mode="stretch_width",
                ),
                sizing_mode="stretch_width",
            )
    if "scdrs_population_effects" not in release.inspection.available_tables:
        return pn.Column(
            empty_state("◌", "Species comparison is unavailable", "No effect is inferred.")
        )
    table = release.read_table(
        "scdrs_population_effects",
        columns=[
            "species", "trait_id", "hierarchy_level", "population_id",
            "analysis_cohort", "is_primary_cohort", "effect", "ci_low", "ci_high",
            "n_donors", "n_cells", "status",
        ],
        filters=[("trait_id", "==", trait), ("hierarchy_level", "==", hierarchy)],
    ).to_pandas()
    table = table[
        table["species"].isin(["human", "mouse", "macaque"])
        & table["is_primary_cohort"].eq(True)
        & table["status"].isin(["estimated", "single_donor_descriptive"])
    ]
    columns = [
        "population_id", "effect", "ci_low", "ci_high", "n_donors", "n_cells",
        "analysis_cohort",
    ]
    human = table[table["species"].eq("human")][columns].add_prefix("human_")
    human = human.rename(columns={"human_population_id": "population_id"})
    mouse = table[table["species"].eq("mouse")][columns].add_prefix("mouse_")
    mouse = mouse.rename(columns={"mouse_population_id": "population_id"})
    paired = human.merge(mouse, on="population_id", how="outer", validate="one_to_one")
    macaque = table[table["species"].eq("macaque")][columns].add_prefix("macaque_")
    macaque = macaque.rename(columns={"macaque_population_id": "population_id"})
    paired = paired.merge(
        macaque, on="population_id", how="outer", validate="one_to_one"
    )
    if paired.empty:
        return pn.Column(
            empty_state(
                "◌", "No same-trait, same-population comparison is available",
                "Human and mouse results remain separate rather than being imputed.",
            )
        )
    paired["direction_status"] = "unavailable"
    available = paired["human_effect"].notna() & paired["mouse_effect"].notna()
    paired.loc[available, "direction_status"] = np.where(
        np.sign(paired.loc[available, "human_effect"])
        == np.sign(paired.loc[available, "mouse_effect"]),
        "same direction",
        "opposite direction",
    )
    macaque_state = _macaque_dataset_status(release)
    paired["macaque_status"] = np.where(
        paired["macaque_effect"].notna(),
        "donor-aware within-DA",
        macaque_state["result_label"],
    )
    selected = paired["population_id"].astype(str).eq(population)
    available_frame = paired[available].copy()
    figure = go.Figure(
        go.Scatter(
            x=available_frame["human_effect"],
            y=available_frame["mouse_effect"],
            text=available_frame["population_id"],
            customdata=available_frame[
                ["direction_status", "human_n_donors", "mouse_n_donors",
                 "human_analysis_cohort", "mouse_analysis_cohort"]
            ],
            mode="markers+text",
            textposition="top center",
            marker={
                "size": np.where(selected[available], 14, 9),
                "color": np.where(
                    available_frame["direction_status"].eq("same direction"),
                    "#087f5b", "#c92a2a",
                ),
                "line": {"color": "#17212b", "width": 0.6},
            },
            hovertemplate=(
                "<b>%{text}</b><br>human effect: %{x:.3f}<br>mouse effect: %{y:.3f}<br>"
                "%{customdata[0]}<br>human donors: %{customdata[1]}<br>"
                "mouse donors: %{customdata[2]}<br>human cohort: %{customdata[3]}<br>"
                "mouse cohort: %{customdata[4]}<extra></extra>"
            ),
        )
    )
    values = np.concatenate(
        [available_frame["human_effect"].to_numpy(), available_frame["mouse_effect"].to_numpy()]
    )
    low, high = (float(np.nanmin(values)), float(np.nanmax(values))) if len(values) else (-1, 1)
    padding = max((high - low) * 0.08, 0.05)
    figure.add_shape(
        type="line", x0=low - padding, y0=low - padding,
        x1=high + padding, y1=high + padding,
        line={"color": "#9aa4ad", "dash": "dot", "width": 1},
    )
    figure.update_layout(
        height=520, template="plotly_white",
        margin={"l": 65, "r": 35, "t": 28, "b": 65},
        xaxis={"title": "Human donor-aware scDRS population effect"},
        yaxis={"title": "Mouse donor-aware scDRS population effect"},
    )
    plot = pn.pane.Plotly(
        figure, config={"displaylogo": False, "responsive": True},
        sizing_mode="stretch_width",
    )
    table_columns = [
        "population_id", "human_effect", "human_ci_low", "human_ci_high",
        "human_n_donors", "human_analysis_cohort", "mouse_effect", "mouse_ci_low",
        "mouse_ci_high", "mouse_n_donors", "mouse_analysis_cohort",
        "direction_status", "macaque_effect", "macaque_status",
    ]
    comparison_table = pn.widgets.Tabulator(
        paired[table_columns], disabled=True, pagination="local", page_size=15,
        height=420, sizing_mode="stretch_width",
    )
    download = _csv_download(
        paired[table_columns],
        f"species_scdrs_{trait}_{hierarchy}.csv",
        "Download species comparison",
    )
    explanation = pn.pane.Markdown(
        "#### Same-trait, same-population comparison\n"
        "Human and mouse estimates are shown side by side for the same frozen trait and "
        "HMoE population. Cohorts and donor counts remain explicit. This is not a count of "
        "unrelated supported traits and is not yet a target-selectivity replication test. "
        f"Rhesus macaque status: {macaque_state['result_label']}."
    )
    return pn.Column(explanation, download, plot, comparison_table, sizing_mode="stretch_width")


def _target_workspace(
    release: AtlasRelease,
    state: AtlasState,
    *,
    species: str,
    trait: str,
    population: str,
    target: str,
) -> pn.Column:
    table_name = "target_population_selectivity"
    if table_name not in release.inspection.available_tables:
        return pn.Column(
            empty_state(
                "◌",
                "Dual-selectivity targets are unavailable",
                "The genome-wide selectivity table has not been built.",
            )
        )
    table = release.read_table(
        table_name,
        columns=[
            "species", "trait_id", "population_id", "target_id",
            "within_da_effect", "within_da_ci_low", "within_da_ci_high",
            "within_da_competitor_id", "within_da_percentile",
            "within_da_p_value", "within_da_q_value",
            "within_da_competitor_loo_selection_fraction",
            "within_da_common_donor_ids", "within_da_n_eligible_comparators",
            "brainwide_effect", "brainwide_ci_low", "brainwide_ci_high",
            "brainwide_competitor_id", "brainwide_percentile",
            "brainwide_p_value", "brainwide_q_value",
            "brainwide_competitor_loo_selection_fraction",
            "brainwide_common_donor_ids", "brainwide_n_eligible_comparators",
            "dual_selectivity_score", "dual_selectivity_rank", "rank_status",
            "focal_n_donors", "focal_n_cells", "expression_support",
            "gene_mapping_status", "within_da_status", "brainwide_status",
        ],
        filters=[("species", "==", species), ("trait_id", "==", trait)],
    ).to_pandas()
    populations = sorted(table["population_id"].dropna().astype(str).unique())
    if not populations:
        return pn.Column(
            empty_state("◌", "No focal population is available", "No rank is inferred.")
        )
    if population not in populations:
        return pn.Column(
            empty_state(
                "◌",
                "Select a validated trait-relevant population",
                "No alphabetical or otherwise arbitrary population fallback is used.",
            )
        )
    selected_population = population
    table = table[
        table["population_id"].astype(str).eq(selected_population)
    ].copy()
    if table.empty:
        return pn.Column(
            empty_state(
                "◌", "No FDA-linked target rows are available",
                f"Population: {selected_population}. No target status is inferred.",
            )
        )
    table["target_label"] = table["target_id"].astype(str)
    if "entity_search" in release.inspection.available_tables:
        try:
            labels = release.read_table(
                "entity_search",
                columns=["entity_id", "display_name"],
                filters=[("entity_type", "==", "target")],
            ).to_pandas().drop_duplicates("entity_id")
        except (KeyError, ValueError, pa.ArrowInvalid):
            labels = pd.DataFrame()
        if not labels.empty:
            table = table.merge(
                labels.rename(
                    columns={"entity_id": "target_id", "display_name": "target_symbol"}
                ),
                on="target_id",
                how="left",
                validate="one_to_one",
            )
            table["target_label"] = table["target_symbol"].fillna(table["target_label"])
    table["availability_detail"] = np.select(
        [
            table["rank_status"].eq("ranked"),
            table["rank_status"].eq("nonpositive_joint_selectivity"),
            table["rank_status"].eq("ineligible"),
            table["rank_status"].eq("unavailable"),
        ],
        [
            "ranked on both selectivity axes",
            "measured on both axes but not positively selective on both",
            "ineligible gene mapping: " + table["gene_mapping_status"].fillna("unresolved").astype(str),
            (
                "quantitative axis unavailable: within-DA="
                + table["within_da_status"].fillna("unavailable").astype(str)
                + "; whole-brain="
                + table["brainwide_status"].fillna("unavailable").astype(str)
            ),
        ],
        default="unavailable: " + table["rank_status"].fillna("unknown").astype(str),
    )
    within_available = (
        pd.to_numeric(table["within_da_effect"], errors="coerce").notna()
        & pd.to_numeric(table["within_da_percentile"], errors="coerce").notna()
    )
    within_only_descriptive = (
        species == "macaque"
        and not table["rank_status"].eq("ranked").any()
        and within_available.any()
        and pd.to_numeric(table["brainwide_effect"], errors="coerce").isna().all()
    )
    if within_only_descriptive:
        table = table.sort_values(
            ["within_da_percentile", "target_id"],
            ascending=[False, True],
            kind="stable",
        ).reset_index(drop=True)
    else:
        table = table.sort_values(
            ["dual_selectivity_rank", "target_id"], kind="stable"
        ).reset_index(drop=True)
    within_available = (
        pd.to_numeric(table["within_da_effect"], errors="coerce").notna()
        & pd.to_numeric(table["within_da_percentile"], errors="coerce").notna()
    )
    coupling = pd.DataFrame()
    if "target_trait_coupling" in release.inspection.available_tables:
        coupling = release.read_table(
            "target_trait_coupling",
            columns=[
                "target_id", "method", "is_primary_method", "estimate", "ci_low",
                "ci_high", "q_value", "n_donors", "n_studies",
                "study_donor_counts_json", "circularity_status",
                "stability_status", "status", "affects_dual_selectivity_rank",
            ],
            filters=[
                ("species", "==", species), ("trait_id", "==", trait),
                ("population_id", "==", selected_population),
                ("analysis_role", "==", "primary"),
                ("is_primary_method", "==", True),
            ],
        ).to_pandas()
    if (
        not coupling.empty
        and coupling.get(
            "affects_dual_selectivity_rank", pd.Series(False, index=coupling.index)
        ).astype(bool).any()
    ):
        raise ValueError("target-scDRS coupling cannot alter the target-workspace rank")
    coupling_columns = {
        "method": "coupling_method",
        "estimate": "coupling_estimate",
        "ci_low": "coupling_ci_low",
        "ci_high": "coupling_ci_high",
        "q_value": "coupling_q_value",
        "n_donors": "coupling_n_donors",
        "n_studies": "coupling_n_studies",
        "study_donor_counts_json": "coupling_study_donor_counts_json",
        "circularity_status": "coupling_circularity_status",
        "stability_status": "coupling_stability_status",
        "status": "coupling_status",
        "affects_dual_selectivity_rank": "coupling_affects_rank",
    }
    if not coupling.empty:
        coupling = coupling.drop(columns=["is_primary_method"]).rename(
            columns=coupling_columns
        )
        table = table.merge(coupling, on="target_id", how="left", validate="one_to_one")
        table["coupling_study_support"] = table[
            "coupling_study_donor_counts_json"
        ].map(_format_study_donor_counts)
    for column, default in {
        "coupling_method": "not available",
        "coupling_estimate": np.nan,
        "coupling_ci_low": np.nan,
        "coupling_ci_high": np.nan,
        "coupling_q_value": np.nan,
        "coupling_n_donors": np.nan,
        "coupling_n_studies": np.nan,
        "coupling_study_donor_counts_json": "{}",
        "coupling_study_support": "not available",
        "coupling_circularity_status": "not available",
        "coupling_stability_status": "not available",
        "coupling_status": "unavailable_score",
        "coupling_affects_rank": False,
    }.items():
        if column not in table:
            table[column] = default
        elif isinstance(default, bool):
            table[column] = table[column].astype("boolean").fillna(default).astype(bool)
        else:
            table[column] = table[column].fillna(default)
    if table["coupling_affects_rank"].astype(bool).any():
        raise ValueError("target-scDRS coupling cannot alter persisted target rank")
    table["joint_interval_width"] = (
        pd.to_numeric(table["within_da_ci_high"], errors="coerce")
        - pd.to_numeric(table["within_da_ci_low"], errors="coerce")
        + pd.to_numeric(table["brainwide_ci_high"], errors="coerce")
        - pd.to_numeric(table["brainwide_ci_low"], errors="coerce")
    )
    valid_width = table["joint_interval_width"].where(
        np.isfinite(table["joint_interval_width"])
        & table["joint_interval_width"].gt(0)
    )
    precision = 1.0 / valid_width
    if precision.dropna().nunique() > 1:
        precision_fraction = precision.rank(method="average", pct=True)
    else:
        precision_fraction = pd.Series(0.5, index=table.index, dtype=float)
    table["precision_marker_size"] = 8.0 + 8.0 * precision_fraction.fillna(0.0)
    ranked_mask = table["rank_status"].eq("ranked")
    within_effect = pd.to_numeric(table["within_da_effect"], errors="coerce")
    brainwide_effect = pd.to_numeric(table["brainwide_effect"], errors="coerce")
    percentile_gap = table["within_da_percentile"] - table["brainwide_percentile"]
    table["selectivity_class"] = np.select(
        [
            within_only_descriptive & within_available,
            within_effect.gt(0) & brainwide_effect.gt(0),
            within_effect.gt(0) & brainwide_effect.le(0),
            within_effect.le(0) & brainwide_effect.gt(0),
        ],
        [
            "within-DA descriptive; whole-brain pending",
            "selective within DA and across brain",
            "selective within DA only",
            "selective across the non-DA brain only",
        ],
        default="expressed but not selective",
    )
    table["limiting_axis"] = np.select(
        [
            ranked_mask & percentile_gap.lt(-0.05),
            ranked_mask & percentile_gap.gt(0.05),
            ranked_mask,
        ],
        ["within DA", "whole brain", "balanced"],
        default="not jointly ranked",
    )
    both_effects_available = within_effect.notna() & brainwide_effect.notna()
    plotted = table[
        within_available if within_only_descriptive else both_effects_available
    ].copy()
    selected_target = target.strip().upper()
    is_selected = plotted["target_id"].astype(str).str.upper().eq(selected_target)
    plotted["plot_size"] = (
        plotted["precision_marker_size"].to_numpy()
        + np.where(is_selected, 3.0, 0.0)
    )
    plotted["plot_outline"] = np.where(is_selected, 2.2, 0.5)
    donor_support = pd.to_numeric(plotted["focal_n_donors"], errors="coerce")
    maximum_donors = donor_support.max(skipna=True)
    if pd.notna(maximum_donors) and maximum_donors > 0:
        plotted["plot_opacity"] = (
            0.5 + 0.45 * donor_support.div(maximum_donors)
        ).fillna(0.5)
    else:
        plotted["plot_opacity"] = 0.5
    if within_only_descriptive:
        custom_columns = [
            "target_id", "target_label", "within_da_percentile", "within_da_competitor_id",
            "selectivity_class", "focal_n_donors",
        ]
        custom = plotted[custom_columns].to_numpy(dtype=object)
        figure = go.Figure(
            go.Scatter(
                x=plotted["within_da_effect"],
                y=plotted["within_da_percentile"],
                mode="markers",
                customdata=custom,
                marker={
                    "size": plotted["plot_size"],
                    "color": plotted["within_da_percentile"],
                    "colorscale": "Viridis",
                    "cmin": 0,
                    "cmax": 1,
                    "colorbar": {"title": "Within-DA<br>percentile"},
                    "line": {"color": "#17212b", "width": plotted["plot_outline"]},
                    "opacity": plotted["plot_opacity"],
                },
                hovertemplate=(
                    "<b>%{customdata[1]}</b> · %{customdata[0]}<br>"
                    "within-DA effect: %{x:.3f}<br>"
                    "within-DA percentile: %{customdata[2]:.3f}<br>"
                    "DA competitor: %{customdata[3]}<br>%{customdata[4]}<br>"
                    "biological donors: %{customdata[5]:.0f}<extra></extra>"
                ),
            )
        )
    else:
        custom_columns = [
            "target_id", "target_label", "dual_selectivity_rank", "dual_selectivity_score",
            "within_da_percentile", "brainwide_percentile",
            "within_da_competitor_id", "brainwide_competitor_id",
            "selectivity_class", "limiting_axis", "joint_interval_width",
            "focal_n_donors",
        ]
        unranked = plotted[~plotted["rank_status"].eq("ranked")]
        ranked_points = plotted[plotted["rank_status"].eq("ranked")]
        figure = go.Figure()
        for points, name, ranked_trace in (
            (unranked, "Measured, not jointly ranked", False),
            (ranked_points, "Ranked on both axes", True),
        ):
            marker = {
                "size": points["plot_size"],
                "line": {"color": "#17212b", "width": points["plot_outline"]},
                "opacity": points["plot_opacity"],
            }
            if ranked_trace:
                marker.update({
                    "color": points["dual_selectivity_score"],
                    "colorscale": "Viridis",
                    "cmin": 0,
                    "cmax": 1,
                    "colorbar": {"title": "Conservative<br>joint percentile"},
                })
            else:
                marker["color"] = "#aab4bc"
            figure.add_trace(go.Scatter(
                x=points["within_da_effect"],
                y=points["brainwide_effect"],
                mode="markers",
                name=name,
                customdata=points[custom_columns].to_numpy(dtype=object),
                marker=marker,
                hovertemplate=(
                    "<b>%{customdata[1]}</b> · %{customdata[0]}<br>"
                    "rank: %{customdata[2]}<br>joint percentile: %{customdata[3]}<br>"
                    "within-DA effect: %{x:.3f}<br>whole-brain effect: %{y:.3f}<br>"
                    "within-DA percentile: %{customdata[4]}<br>"
                    "whole-brain percentile: %{customdata[5]}<br>"
                    "DA competitor: %{customdata[6]}<br>brain competitor: %{customdata[7]}<br>"
                    "class: %{customdata[8]}<br>limiting axis: %{customdata[9]}<br>"
                    "combined interval width: %{customdata[10]}<br>"
                    "donors: %{customdata[11]}<extra></extra>"
                ),
            ))
        labelled = ranked_points.head(5)
        if not labelled.empty:
            figure.add_trace(go.Scatter(
                x=labelled["within_da_effect"],
                y=labelled["brainwide_effect"],
                mode="text",
                text=labelled["target_label"],
                textposition="top center",
                textfont={"size": 10, "color": "#17212b"},
                hoverinfo="skip",
                showlegend=False,
            ))
    figure.add_vline(x=0, line={"color": "#9aa4ad", "dash": "dot", "width": 1})
    figure.add_hline(y=0, line={"color": "#9aa4ad", "dash": "dot", "width": 1})
    if not ranked_mask.any() and not within_only_descriptive:
        figure.add_annotation(
            x=0.5, y=0.5, xref="paper", yref="paper",
            text="No FDA-linked target is positively selective on both axes",
            showarrow=False,
            bgcolor="rgba(255,255,255,0.9)",
            font={"size": 13, "color": "#52606d"},
        )
    figure.update_layout(
        height=500,
        template="plotly_white",
        margin={"l": 65, "r": 35, "t": 28, "b": 65},
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02,
                "xanchor": "left", "x": 0},
        xaxis={"title": "Within-DA selectivity effect"},
        yaxis={
            "title": (
                "Within-DA selectivity percentile"
                if within_only_descriptive
                else "Whole-brain non-DA selectivity effect"
            )
        },
    )
    figure.add_annotation(
        x=0.99, y=0.99, xref="paper", yref="paper",
        text=(
            "Single-donor descriptive within-DA evidence; no joint rank"
            if within_only_descriptive
            else "Higher on both axes: stronger dual selectivity"
        ),
        showarrow=False, xanchor="right", yanchor="top",
        bgcolor="rgba(255,255,255,0.82)", font={"size": 11, "color": "#52606d"},
    )
    if not within_only_descriptive:
        for x, y, label, anchor in (
            (0.99, 0.91, "Selective within DA and across brain", "right"),
            (0.99, 0.03, "Selective within DA only", "right"),
            (0.01, 0.91, "Selective across non-DA brain only", "left"),
            (0.01, 0.03, "Expressed but not selective", "left"),
        ):
            figure.add_annotation(
                x=x, y=y, xref="paper", yref="paper", text=label,
                showarrow=False, xanchor=anchor,
                bgcolor="rgba(255,255,255,0.72)",
                font={"size": 10, "color": "#66727d"},
            )
    plot = pn.pane.Plotly(
        figure,
        config={"displaylogo": False, "responsive": True},
        sizing_mode="stretch_width",
    )

    display = table.copy()
    display["within_da_interval"] = display.apply(
        lambda row: (
            f"{row['within_da_ci_low']:.3f} to {row['within_da_ci_high']:.3f}"
            if pd.notna(row["within_da_ci_low"]) and pd.notna(row["within_da_ci_high"])
            else "not estimated"
        ),
        axis=1,
    )
    display["brainwide_interval"] = display.apply(
        lambda row: (
            f"{row['brainwide_ci_low']:.3f} to {row['brainwide_ci_high']:.3f}"
            if pd.notna(row["brainwide_ci_low"]) and pd.notna(row["brainwide_ci_high"])
            else "not estimated"
        ),
        axis=1,
    )
    columns = [
        "dual_selectivity_rank", "target_label", "target_id", "rank_status", "availability_detail",
        "dual_selectivity_score",
        "within_da_effect", "within_da_interval", "within_da_competitor_id",
        "within_da_q_value", "within_da_competitor_loo_selection_fraction",
        "within_da_n_eligible_comparators",
        "brainwide_effect", "brainwide_interval", "brainwide_competitor_id",
        "brainwide_q_value", "brainwide_competitor_loo_selection_fraction",
        "brainwide_n_eligible_comparators",
        "selectivity_class", "limiting_axis", "joint_interval_width", "focal_n_donors",
        "focal_n_cells", "expression_support", "gene_mapping_status",
        "coupling_method", "coupling_estimate", "coupling_q_value",
        "coupling_n_donors", "coupling_n_studies", "coupling_study_support",
        "coupling_circularity_status",
        "coupling_stability_status", "coupling_status", "coupling_affects_rank",
    ]
    ranked = pn.widgets.Tabulator(
        display[columns],
        selectable=1,
        editors={column: None for column in columns},
        pagination="local",
        page_size=20,
        sizing_mode="stretch_width",
        height=465,
        formatters={
            "dual_selectivity_score": {"type": "number", "format": "0.000"},
            "within_da_effect": {"type": "number", "format": "0.000"},
            "brainwide_effect": {"type": "number", "format": "0.000"},
            "coupling_estimate": {"type": "number", "format": "0.000"},
        },
    )
    if within_only_descriptive:
        leader_source = display[within_available].head(12).copy()
        leader_columns = [
            "target_label", "within_da_percentile", "within_da_effect",
            "within_da_competitor_id",
        ]
    else:
        leader_source = display[display["rank_status"].eq("ranked")].head(12).copy()
        leader_columns = [
            "dual_selectivity_rank", "target_label", "dual_selectivity_score",
            "within_da_effect", "brainwide_effect", "limiting_axis",
        ]
    leaders = pn.widgets.Tabulator(
        leader_source[leader_columns],
        selectable=1,
        editors={column: None for column in leader_columns},
        pagination=None,
        sizing_mode="stretch_width",
        height=355,
        show_index=False,
        formatters={
            "dual_selectivity_score": {"type": "number", "format": "0.000"},
            "within_da_percentile": {"type": "number", "format": "0.000"},
            "within_da_effect": {"type": "number", "format": "0.00"},
            "brainwide_effect": {"type": "number", "format": "0.00"},
        },
    )

    def select_from_plot(event):
        if event.new and event.new.get("points"):
            state.target = str(event.new["points"][0]["customdata"][0])
            _normalize_entity_url_state(state)

    def select_from_table(event):
        if event.new:
            state.target = str(display.iloc[int(event.new[0])]["target_id"])
            _normalize_entity_url_state(state)

    def select_from_leaders(event):
        if event.new:
            state.target = str(leader_source.iloc[int(event.new[0])]["target_id"])
            _normalize_entity_url_state(state)

    plot.param.watch(select_from_plot, "click_data")
    ranked.param.watch(select_from_table, "selection")
    leaders.param.watch(select_from_leaders, "selection")
    if within_only_descriptive:
        help_text = (
            "Rhesus targets are ordered by donor-aware within-DA percentile. Confidence "
            "intervals and donor support remain visible. No whole-brain specificity or joint "
            "dual-axis rank is claimed."
        )
        leader_title = "Top within-DA targets"
    else:
        help_text = (
            "Every measurable FDA-linked target appears on the map. Colored targets are "
            "positive on both axes and ranked by the smaller direction-aware percentile. "
            "Gray targets are measured but not jointly ranked. Marker size represents "
            "precision and opacity represents donor support. Supporting evidence never reranks."
        )
        leader_title = "Top dual-selective targets"
    download = _csv_download(
        display[columns],
        f"dual_selectivity_{species}_{trait}_{selected_population}.csv".replace("/", "_"),
        "Download target view" if within_only_descriptive else "Download ranked view",
    )
    visual = pn.FlexBox(
        pn.Column(plot, sizing_mode="stretch_width", css_classes=["atlas-map-panel"]),
        pn.Column(
            pn.pane.HTML(
                f'<div class="atlas-panel-title">{escape(leader_title)}</div>'
                '<div class="atlas-panel-note">Click a gene to open its evidence dossier.</div>'
            ),
            leaders,
            download,
            sizing_mode="stretch_width",
            css_classes=["atlas-leader-panel"],
        ),
        sizing_mode="stretch_width",
        css_classes=["atlas-target-visual"],
    )
    return pn.Column(
        visual,
        pn.Accordion(
            ("How to read this map", pn.pane.Markdown(help_text)),
            (f"All {len(display):,} FDA-linked targets and evidence columns", ranked),
            active=[],
            sizing_mode="stretch_width",
        ),
        sizing_mode="stretch_width",
    )


def _integrated_landscape(
    release: AtlasRelease,
    state: AtlasState,
    *,
    species: str,
    trait: str,
    hierarchy: str,
    population: str,
    target: str,
) -> pn.Column:
    """Keep population vulnerability and target selectivity in one workspace."""

    population_panel = _disease_landscape(
        release,
        species=species,
        trait=trait,
        hierarchy=hierarchy,
        population=population,
        state=state,
    )
    target_panel = _target_workspace(
        release,
        state,
        species=species,
        trait=trait,
        population=population,
        target=target,
    )
    return pn.Column(
        _selection_story(release, trait, species, hierarchy, population),
        target_panel,
        pn.Accordion(
            ("Explore the complete ten-trait DA population landscape", population_panel),
            ("Open this population in the DA cell explorer", _explorer_link(population, target.strip().upper())),
            active=[],
            sizing_mode="stretch_width",
        ),
        sizing_mode="stretch_width",
        css_classes=["atlas-integrated-landscape"],
    )


def _cross_species_evidence_summary(cross_rows: pd.DataFrame) -> tuple[str, str]:
    """Summarize cross-species support without treating population mismatch as agreement."""

    if cross_rows.empty:
        return "unavailable", "not available"
    both_available = cross_rows["availability_status"].astype(str).eq(
        "both_available"
    )
    comparable = cross_rows[
        both_available
        & cross_rows["mapping_status"].astype(str).eq(
            "same_human_target_and_shared_hmoe_population"
        )
    ]
    noncomparable = int(
        (
            both_available
            & cross_rows["mapping_status"].astype(str).eq(
                "same_human_target_but_different_trait_relevant_hmoe_populations"
            )
        ).sum()
    )
    unavailable = int((~both_available).sum())
    if len(comparable):
        return (
            "available_source_evidence",
            f"{len(comparable)} population-matched row(s); "
            f"{noncomparable} different-population row(s) not comparable; "
            f"{unavailable} unavailable row(s)",
        )
    if noncomparable:
        return (
            "warning",
            f"{noncomparable} same-target row(s), but 0 population-matched; "
            f"different trait-relevant populations are not directionally comparable; "
            f"{unavailable} unavailable row(s)",
        )
    return (
        "unavailable",
        f"0 quantitatively comparable row(s); {unavailable} unavailable row(s)",
    )


def _evidence_matrix(
    release: AtlasRelease,
    *,
    trait: str,
    species: str,
    hierarchy: str = "leaf",
    population: str,
    target: str,
    evidence_axis: str = "",
    state: AtlasState | None = None,
) -> pn.Column:
    if "target_population_selectivity" not in release.inspection.available_tables:
        return pn.Column(
            empty_state(
                "◌", "Evidence matrix awaits the selectivity table",
                "Supporting evidence is not allowed to substitute for a missing rank table.",
            )
        )
    selectivity = release.read_table(
        "target_population_selectivity",
        filters=[("trait_id", "==", trait), ("species", "==", species)],
    ).to_pandas()
    populations = sorted(selectivity["population_id"].dropna().astype(str).unique())
    if not populations:
        return pn.Column(empty_state("◌", "No eligible focal population", "No matrix is inferred."))
    if population not in populations:
        return pn.Column(
            empty_state(
                "◌", "Select a validated trait-relevant population",
                "No evidence matrix is inferred for an arbitrary fallback population.",
            )
        )
    selected_population = population
    selectivity = selectivity[
        selectivity["population_id"].astype(str).eq(selected_population)
    ]
    if (
        species == "macaque"
        and not selectivity["rank_status"].eq("ranked").any()
        and pd.to_numeric(
            selectivity["within_da_percentile"], errors="coerce"
        ).notna().any()
        and pd.to_numeric(
            selectivity["brainwide_effect"], errors="coerce"
        ).isna().all()
    ):
        selectivity = selectivity.sort_values(
            ["within_da_percentile", "target_id"],
            ascending=[False, True],
            kind="stable",
        )
    else:
        selectivity = selectivity.sort_values(
            ["dual_selectivity_rank", "target_id"], kind="stable"
        )
    if selectivity.empty:
        return pn.Column(
            empty_state("◌", "No FDA-linked target rows", "No matrix is inferred.")
        )
    resolved_target, _ = _resolve_target_id(release, target) if target else ("", "")
    ranked_window = selectivity["target_id"].astype(str).head(60).tolist()
    if resolved_target and resolved_target in set(selectivity["target_id"].astype(str)):
        ranked_window = [resolved_target] + [
            value for value in ranked_window if value != resolved_target
        ]
    target_ids = ranked_window[:61]
    selectivity = selectivity[
        selectivity["target_id"].astype(str).isin(target_ids)
    ].copy()
    plot_target_ids = target_ids[:20]
    if "human_gene" in selectivity:
        target_label_map = (
            selectivity[["target_id", "human_gene"]]
            .drop_duplicates("target_id")
            .set_index("target_id")["human_gene"]
            .fillna("")
            .astype(str)
            .to_dict()
        )
    else:
        target_label_map = {target_id: target_id for target_id in target_ids}
    plot_target_labels = [
        target_label_map.get(target_id) or target_id for target_id in plot_target_ids
    ]

    contexts = release.read_table(
        "drug_target_trait_contexts",
        filters=[("target_id", "in", target_ids), ("trait_id", "==", trait)],
    ).to_pandas()
    pharmacology = release.read_table(
        "drug_target_edges", filters=[("target_id", "in", target_ids)]
    ).to_pandas()
    action_summaries = release.read_table(
        "drug_target_action_summary", filters=[("target_id", "in", target_ids)]
    ).to_pandas()
    activity = release.read_table(
        "drug_target_activity_evidence", filters=[("target_id", "in", target_ids)]
    ).to_pandas()
    genetics = pd.DataFrame()
    if "causal_genetics_evidence" in release.inspection.available_tables:
        genetics = release.read_table(
            "causal_genetics_evidence",
            filters=[("target_id", "in", target_ids), ("trait_id", "==", trait)],
        ).to_pandas()
    cross_species = pd.DataFrame()
    if "cross_species_effects" in release.inspection.available_tables:
        cross_species = release.read_table(
            "cross_species_effects",
            filters=[("target_id", "in", target_ids), ("trait_id", "==", trait)],
        ).to_pandas()
    coupling = pd.DataFrame()
    if "target_trait_coupling" in release.inspection.available_tables:
        coupling = release.read_table(
            "target_trait_coupling",
            filters=[
                ("target_id", "in", target_ids), ("trait_id", "==", trait),
                ("species", "==", species),
                ("population_id", "==", selected_population),
                ("analysis_role", "==", "primary"),
                ("is_primary_method", "==", True),
            ],
        ).to_pandas()
    if (
        not coupling.empty
        and coupling.get(
            "affects_dual_selectivity_rank", pd.Series(False, index=coupling.index)
        ).astype(bool).any()
    ):
        raise ValueError("target-scDRS coupling cannot alter the evidence-matrix rank")
    vulnerability = pd.DataFrame()
    if "scdrs_population_effects" in release.inspection.available_tables:
        vulnerability = release.read_table(
            "scdrs_population_effects",
            columns=[
                "population_id", "analysis_cohort", "is_primary_cohort", "effect",
                "standard_error", "ci_low", "ci_high", "n_donors", "n_cells",
                "status",
            ],
            filters=[
                ("species", "==", species), ("trait_id", "==", trait),
                ("hierarchy_level", "==", hierarchy),
                ("population_id", "==", selected_population),
            ],
        ).to_pandas()
        if (
            not vulnerability.empty
            and vulnerability["is_primary_cohort"].notna().any()
        ):
            vulnerability = vulnerability[vulnerability["is_primary_cohort"].eq(True)]
        vulnerability = vulnerability[
            vulnerability["status"].isin(
                ["estimated", "single_donor_descriptive"]
            )
        ]
        if len(vulnerability) > 1:
            raise ValueError(
                "scDRS population vulnerability must resolve to one primary cohort row"
            )

    context_axes = {
        "Indication context": {
            "indication", "approved_indication",
            "structured_indication_jurisdiction_unresolved",
        },
        "Off-label use": {"structured_off_label_use"},
        "CNS exposure": {"cns", "cns_exposure", "bbb"},
        "Safety": {
            "safety", "boxed_warning", "contraindication", "adverse_effect",
            "structured_contraindication_jurisdiction_unresolved",
        },
        "Directional evidence": {"direction", "benefit_liability_direction"},
    }
    rows = []

    source_classes = {
        "Within-DA selectivity": ("expression", "E"),
        "Whole-brain selectivity": ("expression", "E"),
        "Conservative joint rank": ("rank", "R"),
        "scDRS population vulnerability": ("scDRS", "S"),
        "DA genetic-liability-program coexpression": ("scDRS", "S"),
        "Data quality and circularity": ("quality", "Q"),
        "Pharmacology": ("pharmacology", "P"),
        "Assay activity": ("pharmacology", "P"),
        "Causal genetics": ("genetics", "G"),
        "Cross-species target effect": ("cross-species", "X"),
        "Indication context": ("regulatory", "L"),
        "Off-label use": ("regulatory", "L"),
        "CNS exposure": ("regulatory", "L"),
        "Safety": ("regulatory", "L"),
        "Directional evidence": ("regulatory", "L"),
    }

    def add(
        target_id, axis, status, value, source, affects_rank=False, *,
        effect=np.nan, ci_low=np.nan, ci_high=np.nan, support=np.nan,
        warning="",
    ):
        source_class, source_icon = source_classes[axis]
        rows.append(
            {
                "target_id": target_id,
                "evidence_axis": axis,
                "status": status,
                "value": value,
                "source": source,
                "source_class": source_class,
                "source_icon": source_icon,
                "effect": effect,
                "ci_low": ci_low,
                "ci_high": ci_high,
                "support": support,
                "warning": warning,
                "independent_dataset_support": source_class in {
                    "pharmacology", "genetics", "cross-species", "regulatory"
                },
                "affects_dual_selectivity_rank": affects_rank,
            }
        )

    for row in selectivity.itertuples(index=False):
        for prefix, axis_label in (
            ("within_da", "Within-DA selectivity"),
            ("brainwide", "Whole-brain selectivity"),
        ):
            effect = getattr(row, f"{prefix}_effect")
            axis_status = str(getattr(row, f"{prefix}_status", "unavailable"))
            if pd.notna(effect):
                ci_low = getattr(row, f"{prefix}_ci_low")
                ci_high = getattr(row, f"{prefix}_ci_high")
                q_value = getattr(row, f"{prefix}_q_value")
                retention = getattr(
                    row, f"{prefix}_competitor_loo_selection_fraction"
                )
                if all(pd.notna(value) for value in (ci_low, ci_high, q_value, retention)):
                    value = (
                        f"effect {effect:.3f}; simultaneous CI "
                        f"{ci_low:.3f} to {ci_high:.3f}; FDR {q_value:.3g}; "
                        f"competitor {getattr(row, f'{prefix}_competitor_id')}; "
                        f"LODO retention {retention:.2f}"
                    )
                    display_status = "available"
                else:
                    value = (
                        f"descriptive effect {effect:.3f}; percentile "
                        f"{getattr(row, f'{prefix}_percentile'):.3f}; competitor "
                        f"{getattr(row, f'{prefix}_competitor_id')}; one biological "
                        "donor, so CI, FDR, and donor LODO are not estimated"
                    )
                    display_status = "single_donor_descriptive"
            else:
                value = f"not quantitatively available; axis status {axis_status}"
                display_status = "unavailable"
            add(
                row.target_id, axis_label, display_status, value,
                "target_population_selectivity", True,
                effect=effect,
                ci_low=getattr(row, f"{prefix}_ci_low"),
                ci_high=getattr(row, f"{prefix}_ci_high"),
                support=row.focal_n_donors,
            )
        if str(row.rank_status) == "ranked" and pd.notna(row.dual_selectivity_rank):
            rank_status = "available"
            rank_value = (
                f"rank {int(row.dual_selectivity_rank)}; "
                f"score {row.dual_selectivity_score:.3f}"
            )
        elif str(row.rank_status) == "nonpositive_joint_selectivity":
            rank_status = "measured_nonpositive"
            rank_value = (
                "measured on both axes but nonpositive on at least one; "
                "no dual-selectivity rank assigned"
            )
        else:
            rank_status = "unavailable"
            rank_value = (
                f"not ranked; rank status {row.rank_status}; mapping "
                f"{row.gene_mapping_status}; within-DA {row.within_da_status}; "
                f"whole-brain {row.brainwide_status}"
            )
        add(
            row.target_id, "Conservative joint rank", rank_status, rank_value,
            "target_population_selectivity", True,
        )
        if len(vulnerability):
            vulnerability_row = vulnerability.iloc[0]
            if str(vulnerability_row["status"]) == "single_donor_descriptive":
                vulnerability_value = (
                    f"descriptive effect {float(vulnerability_row['effect']):.3f}; "
                    f"{int(vulnerability_row['n_donors'])} biological donor; "
                    f"{int(vulnerability_row['n_cells'])} cells; cohort "
                    f"{vulnerability_row['analysis_cohort']}; CI not estimated"
                )
                vulnerability_status = "single_donor_descriptive"
            else:
                vulnerability_value = (
                    f"effect {float(vulnerability_row['effect']):.3f}; CI "
                    f"{float(vulnerability_row['ci_low']):.3f} to "
                    f"{float(vulnerability_row['ci_high']):.3f}; "
                    f"{int(vulnerability_row['n_donors'])} donors; "
                    f"{int(vulnerability_row['n_cells'])} cells; cohort "
                    f"{vulnerability_row['analysis_cohort']}"
                )
                vulnerability_status = "available"
        else:
            vulnerability_value = "not available for the selected population and cohort"
            vulnerability_status = "unavailable"
        add(
            row.target_id,
            "scDRS population vulnerability",
            vulnerability_status,
            vulnerability_value,
            "scdrs_population_effects",
            False,
            effect=(float(vulnerability.iloc[0]["effect"]) if len(vulnerability) else np.nan),
            ci_low=(float(vulnerability.iloc[0]["ci_low"]) if len(vulnerability) else np.nan),
            ci_high=(float(vulnerability.iloc[0]["ci_high"]) if len(vulnerability) else np.nan),
            support=(int(vulnerability.iloc[0]["n_donors"]) if len(vulnerability) else np.nan),
        )
        coupling_rows = coupling[
            coupling.get("target_id", pd.Series(dtype=str)).astype(str).eq(row.target_id)
        ] if not coupling.empty else coupling
        if len(coupling_rows):
            coupling_row = coupling_rows.iloc[0]
            coupling_status = str(coupling_row.get("status", "unavailable_score"))
            coupling_study_support = _format_study_donor_counts(
                coupling_row.get("study_donor_counts_json", "{}")
            )
            if coupling_status == "estimated":
                coupling_value = (
                    f"{coupling_row.get('method')}; standardized association "
                    f"{float(coupling_row.get('estimate')):.3f}; CI "
                    f"{float(coupling_row.get('ci_low')):.3f} to "
                    f"{float(coupling_row.get('ci_high')):.3f}; FDR "
                    f"{float(coupling_row.get('q_value')):.3g}; "
                    f"{int(coupling_row.get('n_donors'))} donors; "
                    f"study support {coupling_study_support}; "
                    f"{coupling_row.get('circularity_status')}; "
                    f"{coupling_row.get('stability_status')}"
                )
                coupling_display_status = "available_source_evidence"
            else:
                coupling_value = (
                    f"{coupling_status}; {coupling_row.get('circularity_status')}; "
                    f"{int(coupling_row.get('n_donors', 0))} supported donors; "
                    f"study support {coupling_study_support}"
                )
                coupling_display_status = "unavailable"
        else:
            coupling_value = "not available"
            coupling_display_status = "unavailable"
        add(
            row.target_id, "DA genetic-liability-program coexpression",
            coupling_display_status, coupling_value,
            "target_trait_coupling", False,
            effect=(float(coupling_row.get("estimate")) if len(coupling_rows) and coupling_status == "estimated" else np.nan),
            ci_low=(float(coupling_row.get("ci_low")) if len(coupling_rows) and coupling_status == "estimated" else np.nan),
            ci_high=(float(coupling_row.get("ci_high")) if len(coupling_rows) and coupling_status == "estimated" else np.nan),
            support=(int(coupling_row.get("n_donors")) if len(coupling_rows) else np.nan),
            warning=(
                "integrated Kamath and Siletti support threshold not met"
                if len(coupling_rows) and coupling_status == "insufficient_study_support"
                else (
                    "unstable donor sensitivity"
                    if len(coupling_rows) and coupling_status == "estimated"
                    and str(coupling_row.get("stability_status")) != "stable_sign"
                    else ""
                )
            ),
        )
        mapping_status = str(getattr(row, "gene_mapping_status", "not available"))
        mapping_ok = mapping_status in {
            "human_direct", "reciprocal_one_to_one_mouse_ortholog",
            "reciprocal_one_to_one_macaque_ortholog",
        }
        coupling_quality = (
            f"{coupling_row.get('circularity_status')}; "
            f"{coupling_row.get('stability_status')}"
            if len(coupling_rows)
            else "coupling unavailable"
        )
        quality_warnings = []
        if not mapping_ok:
            quality_warnings.append("weak or unavailable gene mapping")
        if len(coupling_rows) and str(coupling_row.get("stability_status")) != "stable_sign":
            quality_warnings.append("unstable coupling")
        expression_support = getattr(row, "expression_support", "not available")
        try:
            expression_support_text = f"{float(expression_support):.3f}"
        except (TypeError, ValueError):
            expression_support_text = str(expression_support)
        within_retention = pd.to_numeric(
            pd.Series([row.within_da_competitor_loo_selection_fraction]),
            errors="coerce",
        ).iloc[0]
        brain_retention = pd.to_numeric(
            pd.Series([row.brainwide_competitor_loo_selection_fraction]),
            errors="coerce",
        ).iloc[0]
        within_retention_text = (
            f"{within_retention:.2f}" if pd.notna(within_retention) else "not estimated"
        )
        brain_retention_text = (
            f"{brain_retention:.2f}" if pd.notna(brain_retention) else "not estimated"
        )
        add(
            row.target_id, "Data quality and circularity",
            "warning" if quality_warnings else "available",
            f"mapping {mapping_status}; expression support {expression_support_text}; "
            f"within-DA LODO retention {within_retention_text}; "
            f"whole-brain LODO retention {brain_retention_text}; "
            f"{coupling_quality}",
            "target_population_selectivity + target_trait_coupling", False,
            support=row.focal_n_donors,
            warning="; ".join(quality_warnings),
        )
        pharmacology_rows = pharmacology[pharmacology["target_id"].astype(str).eq(row.target_id)]
        action_rows = action_summaries[
            action_summaries["target_id"].astype(str).eq(row.target_id)
        ]
        activity_rows = activity[activity["target_id"].astype(str).eq(row.target_id)]
        actions = sorted(pharmacology_rows.get("action_type", pd.Series(dtype=str)).dropna().astype(str).unique())
        source_conflicts = int(
            action_rows.get("clinical_action_status", pd.Series(dtype=str))
            .astype(str).eq("source_conflict_unadjudicated").sum()
        )
        add(
            row.target_id, "Pharmacology",
            "conflicting" if source_conflicts else (
                "available_source_evidence" if len(pharmacology_rows) else "unavailable"
            ),
            f"{len(pharmacology_rows)} source rows; {len(action_rows)} exact entity-target summaries; "
            f"{source_conflicts} unadjudicated source conflict(s); actions: "
            f"{', '.join(actions) or 'unknown'}",
            "drug_target_edges + drug_target_action_summary", False,
            support=len(pharmacology_rows),
            warning=("unadjudicated source conflict" if source_conflicts else ""),
        )
        reported_activity = activity_rows[
            activity_rows.get(
                "activity_availability_status", pd.Series(dtype=str)
            ).astype(str).eq("source_reported")
        ]
        endpoints = sorted(
            reported_activity.get("activity_endpoint_type", pd.Series(dtype=str))
            .dropna().astype(str).loc[lambda values: values.ne("")].unique()
        )
        add(
            row.target_id, "Assay activity",
            "available_source_evidence" if len(reported_activity) else "unavailable",
            f"{len(reported_activity)} source-reported value row(s) across "
            f"{len(endpoints)} endpoint(s): {', '.join(endpoints) or 'none'}; "
            "unitless source values are not harmonized across assays",
            "drug_target_activity_evidence", False,
        )
        genetics_rows = genetics[genetics.get("target_id", pd.Series(dtype=str)).astype(str).eq(row.target_id)] if not genetics.empty else genetics
        genetics_value = "not available"
        if len(genetics_rows):
            evidence_types = genetics_rows.get("evidence_type", pd.Series(dtype=str)).astype(str)
            n_l2g = int(evidence_types.eq("locus_to_gene").sum())
            n_qtl = int(evidence_types.str.startswith("colocalisation_").sum())
            summaries = [f"{n_l2g} L2G row(s)", f"{n_qtl} gene-linked QTL colocalisation row(s)"]
            l2g_values = pd.to_numeric(
                genetics_rows.loc[evidence_types.eq("locus_to_gene")].get(
                    "evidence_value", pd.Series(dtype=float)
                ),
                errors="coerce",
            ).dropna()
            if len(l2g_values):
                summaries.append(f"maximum L2G {l2g_values.max():.3f}")
            h4_values = pd.to_numeric(
                genetics_rows.get("h4", pd.Series(dtype=float)), errors="coerce"
            ).dropna()
            if len(h4_values):
                summaries.append(f"maximum H4 {h4_values.max():.3f}")
            relevance = genetics_rows.get(
                "biosample_relevance", pd.Series(dtype=str)
            ).astype(str)
            n_neural = int(
                relevance.isin(
                    ["dopaminergic_neuron", "neuronal", "brain_tissue", "nervous_system"]
                ).sum()
            )
            if len(relevance):
                summaries.append(f"{n_neural} brain or neuronal context row(s)")
            genetics_value = "; ".join(summaries) + "; supporting source evidence only"
        add(
            row.target_id, "Causal genetics",
            "available_source_evidence" if len(genetics_rows) else "unavailable",
            genetics_value,
            "causal_genetics_evidence", False,
        )
        cross_rows = cross_species[cross_species.get("target_id", pd.Series(dtype=str)).astype(str).eq(row.target_id)] if not cross_species.empty else cross_species
        cross_status, cross_value = _cross_species_evidence_summary(cross_rows)
        add(
            row.target_id, "Cross-species target effect",
            cross_status,
            cross_value,
            "cross_species_effects", False,
        )
        target_context = contexts[contexts["target_id"].astype(str).eq(row.target_id)]
        for axis, types in context_axes.items():
            block = target_context[
                target_context["context_type"].astype(str).str.lower().isin(types)
                & target_context["value"].astype(str).ne("not_available")
            ]
            directions = set(block.get("direction", pd.Series(dtype=str)).dropna().astype(str))
            if len(directions - {"unknown"}) > 1:
                context_status = "conflicting"
            elif not len(block):
                context_status = "unavailable"
            elif block["status"].astype(str).str.contains(
                "jurisdiction_unresolved|off_label", regex=True
            ).all():
                context_status = "available_source_evidence"
            else:
                context_status = "available"
            context_summary = "not available"
            if len(block):
                status_counts = block["status"].astype(str).value_counts().sort_index()
                context_summary = "; ".join(
                    f"{int(count)} {status}" for status, count in status_counts.items()
                )
            add(
                row.target_id, axis, context_status,
                context_summary,
                "drug_target_trait_contexts", False,
            )

    long = pd.DataFrame(rows)
    axes = [
        "Within-DA selectivity", "Whole-brain selectivity", "Conservative joint rank",
        "scDRS population vulnerability",
        "DA genetic-liability-program coexpression",
        "Data quality and circularity",
        "Pharmacology", "Assay activity", "Causal genetics", "Cross-species target effect",
        "Indication context", "Off-label use", "CNS exposure", "Safety",
        "Directional evidence",
    ]
    status_code = {
        "conflicting": -1, "unavailable": 0, "pending": 1, "warning": 1,
        "available": 2, "available_source_evidence": 2,
    }
    index = pd.MultiIndex.from_product(
        [plot_target_ids, axes], names=["target_id", "evidence_axis"]
    )
    grid = long.set_index(["target_id", "evidence_axis"]).reindex(index).reset_index()
    grid["target_label"] = grid["target_id"].map(target_label_map).fillna(
        grid["target_id"]
    )
    grid["status"] = grid["status"].fillna("unavailable")
    grid["value"] = grid["value"].fillna("not available")
    grid["source_class"] = grid["source_class"].fillna("unavailable")
    grid["source_icon"] = grid["source_icon"].fillna("·")
    grid["warning"] = grid["warning"].fillna("")
    grid["independent_dataset_support"] = (
        grid["independent_dataset_support"].fillna(False).astype(bool)
    )
    for column in ("effect", "ci_low", "ci_high", "support"):
        grid[column] = pd.to_numeric(grid[column], errors="coerce")
    z = grid["status"].map(status_code).to_numpy().reshape(len(plot_target_ids), len(axes))
    text = grid["status"].to_numpy().reshape(len(plot_target_ids), len(axes))
    detail = grid["value"].to_numpy().reshape(len(plot_target_ids), len(axes))
    warning = grid["warning"].to_numpy().reshape(len(plot_target_ids), len(axes))
    source_class = grid["source_class"].to_numpy().reshape(len(plot_target_ids), len(axes))
    icon = grid.apply(
        lambda row: str(row["source_icon"]) + (
            " !" if row["warning"] or row["status"] in {"warning", "conflicting"} else ""
        ),
        axis=1,
    ).to_numpy().reshape(len(plot_target_ids), len(axes))
    target_id_grid = grid["target_id"].to_numpy().reshape(len(plot_target_ids), len(axes))
    custom = np.empty((len(plot_target_ids), len(axes), 5), dtype=object)
    custom[:, :, 0] = target_id_grid
    custom[:, :, 1] = text
    custom[:, :, 2] = detail
    custom[:, :, 3] = warning
    custom[:, :, 4] = source_class
    figure = go.Figure(
        go.Heatmap(
            z=z, x=axes, y=plot_target_labels, customdata=custom, text=icon,
            texttemplate="%{text}",
            zmin=-1, zmax=2,
            colorscale=[
                [0.0, "#c92a2a"], [0.32, "#c92a2a"],
                [0.33, "#dee2e6"], [0.65, "#dee2e6"],
                [0.66, "#ffd43b"], [0.82, "#ffd43b"],
                [0.83, "#087f5b"], [1.0, "#087f5b"],
            ],
            colorbar={
                "title": "Evidence status", "tickvals": [-1, 0, 1, 2],
                "ticktext": ["conflicting", "unavailable", "warning/pending", "available"],
                "x": 1.02,
            },
            hovertemplate=(
                "<b>%{y}</b> · %{customdata[0]}<br>%{x}<br>%{customdata[1]}<br>"
                "%{customdata[2]}<br>source class: %{customdata[4]}<br>"
                "warning: %{customdata[3]}<extra></extra>"
            ),
        )
    )
    quantitative = grid[grid["effect"].notna()].copy()
    if not quantitative.empty:
        quantitative["interval_width"] = (
            quantitative["ci_high"] - quantitative["ci_low"]
        ).where(
            quantitative["ci_high"].notna()
            & quantitative["ci_low"].notna()
            & quantitative["ci_high"].gt(quantitative["ci_low"])
        )
        quantitative["precision"] = 1.0 / quantitative["interval_width"]
        quantitative["marker_size"] = 14.0
        for _, positions in quantitative.groupby("evidence_axis", sort=False).groups.items():
            block = quantitative.loc[positions]
            if block["precision"].dropna().nunique() > 1:
                fraction = block["precision"].rank(method="average", pct=True)
            elif block["support"].dropna().nunique() > 1:
                fraction = block["support"].rank(method="average", pct=True)
            else:
                fraction = pd.Series(0.5, index=block.index, dtype=float)
            quantitative.loc[positions, "marker_size"] = (
                10.0 + 10.0 * fraction.fillna(0.0)
            )
        bound_values = quantitative["effect"].abs().dropna()
        effect_bound = float(bound_values.quantile(0.95)) if len(bound_values) else 1.0
        effect_bound = max(effect_bound, 1e-6)
        quantitative_custom = quantitative[
            [
                "target_id", "status", "value", "ci_low", "ci_high", "support",
                "source_class", "warning",
            ]
        ].to_numpy(dtype=object)
        figure.add_trace(
            go.Scatter(
                x=quantitative["evidence_axis"], y=quantitative["target_label"],
                mode="markers", customdata=quantitative_custom,
                marker={
                    "size": quantitative["marker_size"],
                    "color": quantitative["effect"],
                    "colorscale": "RdBu_r", "cmin": -effect_bound,
                    "cmax": effect_bound, "cmid": 0,
                    "line": {
                        "color": "#17212b",
                        "width": np.where(
                            quantitative["independent_dataset_support"], 2.3, 0.7
                        ),
                    },
                    "colorbar": {"title": "Signed effect", "x": 1.15},
                    "opacity": 0.9,
                },
                hovertemplate=(
                    "<b>%{y}</b> · %{customdata[0]}<br>%{x}<br>effect: %{marker.color:.3f}<br>"
                    "CI: %{customdata[3]:.3f} to %{customdata[4]:.3f}<br>"
                    "support: %{customdata[5]}<br>%{customdata[2]}<br>"
                    "source class: %{customdata[6]}<br>warning: %{customdata[7]}"
                    "<extra></extra>"
                ),
                name="Quantitative effect",
            )
        )
    independent = grid[
        grid["independent_dataset_support"]
        & grid["status"].isin(["available", "available_source_evidence", "conflicting"])
    ]
    if not independent.empty:
        figure.add_trace(
            go.Scatter(
                x=independent["evidence_axis"], y=independent["target_label"],
                mode="markers", marker={
                    "symbol": "square-open", "size": 25,
                    "color": "#17212b", "line": {"width": 1.8},
                },
                hoverinfo="skip", name="Independent dataset support",
            )
        )
    figure.update_layout(
        height=max(500, len(plot_target_ids) * 28 + 190), template="plotly_white",
        margin={"l": 105, "r": 155, "t": 25, "b": 175},
        xaxis={"tickangle": -35}, yaxis={"autorange": "reversed"},
        legend={"orientation": "h", "y": 1.04, "x": 0},
    )
    plot = pn.pane.Plotly(
        figure, config={"displaylogo": False, "responsive": True},
        sizing_mode="stretch_width",
    )
    table = pn.widgets.Tabulator(
        long,
        disabled=state is None,
        selectable=1 if state is not None else False,
        editors={column: None for column in long.columns},
        pagination="local", page_size=20, height=460,
        sizing_mode="stretch_width",
    )
    if state is not None:
        def select_from_matrix_plot(event):
            if event.new and event.new.get("points"):
                point = event.new["points"][0]
                customdata = point.get("customdata")
                selected_target = customdata[0] if customdata else None
                selected_axis = point.get("x")
                if selected_target:
                    state.target = str(selected_target)
                    _normalize_entity_url_state(state)
                if selected_axis:
                    state.evidence_axis = str(selected_axis)

        def select_from_matrix_table(event):
            if event.new:
                row = long.iloc[int(event.new[0])]
                state.target = str(row["target_id"])
                _normalize_entity_url_state(state)
                state.evidence_axis = str(row["evidence_axis"])

        plot.param.watch(select_from_matrix_plot, "click_data")
        table.param.watch(select_from_matrix_table, "selection")
    download = _csv_download(
        long,
        f"evidence_matrix_{species}_{trait}_{selected_population}.csv".replace("/", "_"),
        "Download evidence matrix",
    )
    matrix_header = pn.pane.HTML(
        '<div style="font-size:16px;font-weight:750;color:#17212b">Target evidence matrix</div>'
        '<div style="font-size:11px;color:#66727d;line-height:1.4;margin-top:3px">'
        'The first three columns determine rank. '
        'Every remaining column explains the target without reranking it. Click any cell '
        'to update the evidence inspector.</div>'
    )
    explanation = pn.pane.Markdown(
        "The viewport shows the first 20 persisted ranks and pins a URL-selected target. "
        "Background color distinguishes available, unavailable, warning, and conflicting "
        "evidence. Letters identify source classes: E expression, R rank, S scDRS, Q quality, "
        "P pharmacology, G genetics, X cross-species, and L label or regulatory evidence. "
        "Circles encode signed effects; their size encodes precision or donor support. An open "
        "square marks independent dataset support. Missing evidence is not negative evidence."
    )
    selected_detail = long[
        long["target_id"].astype(str).eq(resolved_target)
        & long["evidence_axis"].astype(str).eq(evidence_axis)
    ]
    detail_blocks = []
    if selected_detail.empty:
        detail = pn.pane.Markdown(
            "#### Selected evidence\n"
            "Select a matrix cell or detail-table row to inspect its exact evidence status."
        )
    else:
        row = selected_detail.iloc[0]
        rank_rule = (
            "This field contributes to the persisted dual-selectivity rank."
            if bool(row["affects_dual_selectivity_rank"])
            else "Supporting evidence only. This field cannot alter target rank."
        )
        detail = pn.pane.Markdown(
            "#### Selected evidence\n"
            f"**{row['target_id']} · {row['evidence_axis']}**  \n"
            f"Status: **{row['status']}**  \n"
            f"Value: {row['value']}  \n"
            f"Source table: `{row['source']}`  \n"
            f"{rank_rule}"
        )
        if evidence_axis in context_axes:
            context_detail = contexts[
                contexts["target_id"].astype(str).eq(resolved_target)
                & contexts["context_type"].astype(str).str.lower().isin(
                    context_axes[evidence_axis]
                )
                & contexts["value"].astype(str).ne("not_available")
            ].copy()
            provenance_columns = [
                "entity_type", "entity_id", "context_type", "value", "direction",
                "direction_known", "status", "evidence_source", "label_id",
                "label_section_name", "label_section_source_record_id",
                "identity_path_json", "polypharmacology_target_ids_json",
                "adjudication_method", "direction_evidence_source",
                "source_record_id", "affects_dual_selectivity_rank",
            ]
            provenance_columns = [
                column for column in provenance_columns if column in context_detail
            ]
            if context_detail.empty:
                detail_blocks.append(
                    pn.pane.Markdown(
                        "No adjudicated drug-grain records are available for this "
                        "target and evidence axis. Missing evidence is not negative evidence."
                    )
                )
            else:
                context_detail = context_detail[provenance_columns].sort_values(
                    [
                        column for column in (
                            "entity_type", "entity_id", "context_type",
                            "label_id", "source_record_id",
                        ) if column in provenance_columns
                    ],
                    kind="stable",
                )
                detail_blocks.extend(
                    [
                        pn.pane.Markdown(
                            "##### Exact drug-grain context provenance\n"
                            "Each row retains its source-specific identity path, complete "
                            "target portfolio, adjudication method, and available label or "
                            "exposure provenance. Drug-level evidence is not copied onto one "
                            "selected target."
                        ),
                        _csv_download(
                            context_detail,
                            (
                                f"context_provenance_{resolved_target}_{trait}_"
                                f"{evidence_axis}.csv"
                            ).replace(":", "_").replace(" ", "_"),
                            "Download context provenance",
                        ),
                        pn.widgets.Tabulator(
                            context_detail,
                            disabled=True,
                            pagination="local",
                            page_size=10,
                            height=330,
                            sizing_mode="stretch_width",
                        ),
                    ]
                )
    detail_panel = pn.Column(detail, *detail_blocks, sizing_mode="stretch_width")
    supporting = pn.Accordion(
        ("How to read the matrix", explanation),
        ("Selected cell details", detail_panel),
        ("Exact evidence table", table),
        active=[], sizing_mode="stretch_width",
    )
    return pn.Column(
        matrix_header, _download_row(download), plot, supporting,
        sizing_mode="stretch_width",
    )


def _search_panel(release: AtlasRelease, state: AtlasState, query: str):
    if not query.strip():
        return pn.Spacer(height=0)
    results = release.search_entities(query)
    if results is None or results.empty:
        return empty_state(
            "⌕",
            "No matching genes, drugs, brands, or applications",
            "Try a gene symbol, active moiety, generic name, brand, UNII, or FDA application number.",
        )
    display = results[
        ["entity_type", "display_name", "search_term", "source", "entity_id"]
    ]
    table = pn.widgets.Tabulator(
        display,
        selectable=1,
        editors={column: None for column in display.columns},
        pagination="local",
        page_size=8,
        sizing_mode="stretch_width",
        height=min(330, 62 + 31 * len(display)),
    )

    def select_result(event):
        if not event.new:
            return
        row = display.iloc[int(event.new[0])]
        if row["entity_type"] == "target":
            state.view = "target"
            state.target = str(row["entity_id"])
        else:
            state.view = "drug"
            state.drug = str(row["entity_id"])
        _normalize_entity_url_state(state)

    table.param.watch(select_result, "selection")
    return pn.Column(
        pn.pane.Markdown(f"#### Search results for `{query.strip()}`"),
        table,
        sizing_mode="stretch_width",
    )


def _drug_dossier(
    release: AtlasRelease,
    drug_id: str,
    state: AtlasState | None = None,
) -> pn.Column:
    drug_id = drug_id.strip()
    if not drug_id:
        return pn.Column(
            empty_state(
                "⌕",
                "Select a drug, substance, or active moiety",
                "Use the atlas search for a generic name, brand, UNII, or FDA application number.",
            )
        )
    required = {
        "regulatory_products", "product_ingredients", "regulatory_substances",
        "substance_active_moiety_edges", "active_moieties", "drug_target_edges",
        "regulatory_substance_target_evidence",
    }
    missing = sorted(required - set(release.inspection.available_tables))
    if missing:
        return pn.Column(
            empty_state(
                "◌", "Drug dossier is incomplete",
                "Missing release tables: " + ", ".join(missing),
            )
        )

    product_ids: list[str] = []
    substance_ids: list[str] = []
    moiety_ids: list[str] = []
    if drug_id.startswith(("drugsfda:", "purplebook:")):
        product_ids = [drug_id]
    elif drug_id.startswith("regsub:"):
        substance_ids = [drug_id]
    else:
        moiety_ids = [drug_id]

    if product_ids:
        ingredient = release.read_table(
            "product_ingredients",
            filters=[("product_id", "in", product_ids)],
        ).to_pandas()
        substance_ids = sorted(ingredient["substance_id"].dropna().astype(str).unique())
    if moiety_ids and not substance_ids:
        moiety_links = release.read_table(
            "substance_active_moiety_edges",
            filters=[("moiety_id", "in", moiety_ids)],
        ).to_pandas()
        substance_ids = sorted(moiety_links["substance_id"].dropna().astype(str).unique())
    if substance_ids:
        moiety_links = release.read_table(
            "substance_active_moiety_edges",
            filters=[("substance_id", "in", substance_ids)],
        ).to_pandas()
        moiety_ids = sorted(moiety_links["moiety_id"].dropna().astype(str).unique())
        ingredient = release.read_table(
            "product_ingredients",
            filters=[("substance_id", "in", substance_ids)],
        ).to_pandas()
        product_ids = sorted(ingredient["product_id"].dropna().astype(str).unique())
    else:
        moiety_links = pd.DataFrame()
        ingredient = pd.DataFrame()

    products = (
        release.read_table(
            "regulatory_products", filters=[("product_id", "in", product_ids)]
        ).to_pandas()
        if product_ids
        else pd.DataFrame()
    )
    substances = (
        release.read_table(
            "regulatory_substances", filters=[("substance_id", "in", substance_ids)]
        ).to_pandas()
        if substance_ids
        else pd.DataFrame()
    )
    moieties = (
        release.read_table(
            "active_moieties", filters=[("moiety_id", "in", moiety_ids)]
        ).to_pandas()
        if moiety_ids
        else pd.DataFrame()
    )
    moiety_targets = (
        release.read_table(
            "drug_target_edges", filters=[("moiety_id", "in", moiety_ids)]
        ).to_pandas()
        if moiety_ids
        else pd.DataFrame()
    )
    substance_targets = (
        release.read_table(
            "regulatory_substance_target_evidence",
            filters=[("substance_id", "in", substance_ids)],
        ).to_pandas()
        if substance_ids
        else pd.DataFrame()
    )

    action_tables = {
        "drug_target_action_summary", "drug_polypharmacology_summary",
    }
    target_actions = pd.DataFrame()
    portfolio_summary = pd.DataFrame()
    activity_evidence = pd.DataFrame()
    if action_tables.issubset(set(release.inspection.available_tables)):
        entity_ids = sorted(set(substance_ids) | set(moiety_ids))
        if entity_ids:
            target_actions = release.read_table(
                "drug_target_action_summary",
                filters=[("entity_id", "in", entity_ids)],
            ).to_pandas()
            portfolio_summary = release.read_table(
                "drug_polypharmacology_summary",
                filters=[("entity_id", "in", entity_ids)],
            ).to_pandas()
            allowed_pairs = (
                {("regulatory_substance", value) for value in substance_ids}
                | {("active_moiety", value) for value in moiety_ids}
            )
            target_actions = target_actions[
                target_actions.apply(
                    lambda row: (str(row["entity_type"]), str(row["entity_id"]))
                    in allowed_pairs,
                    axis=1,
                )
            ]
            portfolio_summary = portfolio_summary[
                portfolio_summary.apply(
                    lambda row: (str(row["entity_type"]), str(row["entity_id"]))
                    in allowed_pairs,
                    axis=1,
                )
            ]
            if "drug_target_activity_evidence" in release.inspection.available_tables:
                activity_evidence = release.read_table(
                    "drug_target_activity_evidence",
                    filters=[("entity_id", "in", entity_ids)],
                ).to_pandas()
                activity_evidence = activity_evidence[
                    activity_evidence.apply(
                        lambda row: (str(row["entity_type"]), str(row["entity_id"]))
                        in allowed_pairs,
                        axis=1,
                    )
                ]

    action_columns = [
        "action_consensus", "conflict_evidence_status", "exact_action_coverage",
        "clinical_action_status", "activation_actions_json",
        "inhibition_actions_json", "ambiguous_actions_json",
        "activation_source_families_json", "inhibition_source_families_json",
        "affects_dual_selectivity_rank",
    ]

    def attach_action_summary(
        frame: pd.DataFrame, *, entity_type: str, entity_column: str
    ) -> pd.DataFrame:
        if frame.empty or target_actions.empty:
            return frame
        annotations = target_actions[target_actions["entity_type"].eq(entity_type)][
            ["entity_id", "target_id", *action_columns]
        ].rename(columns={"entity_id": entity_column})
        return frame.merge(
            annotations,
            on=[entity_column, "target_id"],
            how="left",
            validate="many_to_one",
        )

    target_blocks = []
    if not moiety_targets.empty:
        block = attach_action_summary(
            moiety_targets.copy(),
            entity_type="active_moiety",
            entity_column="moiety_id",
        )
        block["evidence_route"] = "explicit active moiety"
        target_blocks.append(block)
    if not substance_targets.empty:
        block = attach_action_summary(
            substance_targets.copy(),
            entity_type="regulatory_substance",
            entity_column="substance_id",
        )
        block["evidence_route"] = "exact regulatory substance"
        if "moiety_id" not in block:
            block["moiety_id"] = None
        target_blocks.append(block)
    targets = pd.concat(target_blocks, ignore_index=True) if target_blocks else pd.DataFrame()
    if not targets.empty:
        targets = targets.sort_values(
            ["human_gene", "evidence_tier", "evidence_source", "source_record_id"],
            kind="stable",
        ).drop_duplicates(
            ["evidence_route", "moiety_id", "substance_id", "target_id", "evidence_source", "source_record_id"]
        )

    label_tables = {
        "regulatory_labels", "regulatory_label_entity_edges",
        "regulatory_label_sections",
    }
    labels = pd.DataFrame()
    label_edges = pd.DataFrame()
    label_sections = pd.DataFrame()
    if label_tables.issubset(set(release.inspection.available_tables)):
        entity_ids = sorted(set(product_ids) | set(substance_ids) | set(moiety_ids))
        if entity_ids:
            label_edges = release.read_table(
                "regulatory_label_entity_edges",
                filters=[("entity_id", "in", entity_ids)],
            ).to_pandas()
            allowed_pairs = (
                {("regulatory_product", value) for value in product_ids}
                | {("regulatory_substance", value) for value in substance_ids}
                | {("active_moiety", value) for value in moiety_ids}
            )
            if not label_edges.empty:
                label_edges = label_edges[
                    label_edges.apply(
                        lambda row: (str(row["entity_type"]), str(row["entity_id"]))
                        in allowed_pairs,
                        axis=1,
                    )
                ]
            label_ids = sorted(label_edges["label_id"].dropna().astype(str).unique())
            if label_ids:
                labels = release.read_table(
                    "regulatory_labels", filters=[("label_id", "in", label_ids)]
                ).to_pandas()
                label_sections = release.read_table(
                    "regulatory_label_sections",
                    filters=[("label_id", "in", label_ids)],
                ).to_pandas()

    contexts = pd.DataFrame()
    if (
        "drug_target_trait_contexts" in release.inspection.available_tables
        and (substance_ids or moiety_ids)
    ):
        entity_ids = sorted(set(substance_ids) | set(moiety_ids))
        contexts = release.read_table(
            "drug_target_trait_contexts",
            filters=[("entity_id", "in", entity_ids)],
        ).to_pandas()
        allowed_pairs = (
            {("regulatory_substance", value) for value in substance_ids}
            | {("active_moiety", value) for value in moiety_ids}
        )
        contexts = contexts[
            contexts.apply(
                lambda row: (str(row["entity_type"]), str(row["entity_id"]))
                in allowed_pairs,
                axis=1,
            )
            & contexts["value"].astype(str).ne("not_available")
        ].copy()
        if not contexts.empty:
            cns = contexts[
                contexts["context_type"].astype(str).str.lower().eq("cns_exposure")
            ].copy()
            contexts = contexts[
                ~contexts["context_type"].astype(str).str.lower().eq("cns_exposure")
            ].copy()
            if not cns.empty:
                cns = cns.drop_duplicates(
                    [
                        "entity_type", "entity_id", "context_type",
                        "evidence_source", "source_record_id",
                    ]
                )
                cns["trait_id"] = "all_traits"
                contexts = pd.concat([contexts, cns], ignore_index=True)
            context_key = [
                "entity_type", "entity_id", "trait_id", "context_type",
                "evidence_source", "source_record_id",
            ]
            contexts = contexts.sort_values(
                ["trait_id", "entity_type", "entity_id", "context_type", "source_record_id"],
                kind="stable",
            ).drop_duplicates(context_key)
            contexts["selected_trait"] = contexts["trait_id"].astype(str).eq(
                str(state.trait) if state is not None else ""
            ) | contexts["trait_id"].astype(str).eq("all_traits")
            contexts = contexts.sort_values(
                ["selected_trait", "trait_id", "entity_type", "entity_id", "context_type"],
                ascending=[False, True, True, True, True],
                kind="stable",
            ).reset_index(drop=True)

    names = []
    if not moieties.empty:
        names.extend(moieties["preferred_name"].dropna().astype(str))
    if not substances.empty:
        names.extend(substances["preferred_name"].dropna().astype(str))
    if not products.empty:
        names.extend(products["proprietary_name"].dropna().astype(str))
    title = names[0] if names else drug_id
    product_resolution = sorted(
        products.get("resolution_status", pd.Series(dtype=str))
        .dropna().astype(str).unique()
    )
    product_resolution_text = ", ".join(product_resolution) or "not applicable"
    summary = pn.pane.Markdown(
        f"### {title}\n"
        f"Selected entity: `{drug_id}`  \n"
        f"Products: **{len(products):,}**  \n"
        f"Exact substances: **{len(substances):,}**  \n"
        f"Explicit active moieties: **{len(moieties):,}**  \n"
        f"Distinct human targets: **{targets['target_id'].nunique() if not targets.empty else 0:,}**\n\n"
        f"Product resolution: **{product_resolution_text}**  \n"
        f"Matched label records: **{len(labels):,}**  \n\n"
        f"Drug-grain trait-context records: **{len(contexts):,}**  \n\n"
        "All target edges are shown. FDA product approval does not mean that FDA approved "
        "the target mechanism, disease indication, efficacy, or treatment direction."
    )
    drug_chain = _evidence_chain([
        ("Regulatory products", f"{len(products):,}"),
        ("Exact substances", f"{len(substances):,}"),
        ("Active moieties", f"{len(moieties):,}"),
        (
            "Complete target portfolio",
            f"{targets['target_id'].nunique() if not targets.empty else 0:,} targets",
        ),
        (
            "Selected disease context",
            TRAITS.get(state.trait, state.trait) if state is not None else "all traits",
        ),
        ("CNS, safety, and labels", f"{len(contexts):,} context rows; {len(labels):,} labels"),
    ])

    if targets.empty and portfolio_summary.empty:
        action_notice = pn.pane.HTML(
            '<div class="atlas-note"><b>No resolved conventional target portfolio.</b> '
            f'This identity is retained with product resolution status '
            f'<code>{escape(product_resolution_text)}</code>. This is an explicit '
            'regulatory-resolution state, not evidence that the product has no biological '
            'effects.</div>'
        )
    elif portfolio_summary.empty:
        action_notice = pn.pane.HTML(
            '<div class="atlas-warning"><b>Action adjudication pending.</b> '
            'Complete source-action summaries are not available in this release. '
            'Raw target evidence remains visible but cannot establish clinical direction.</div>'
        )
    elif portfolio_summary["n_targets_conflicting"].gt(0).any():
        action_notice = pn.pane.HTML(
            '<div class="atlas-warning"><b>Source action disagreement.</b> '
            'At least one target has activation and inhibition annotations from different '
            'sources. These records are unadjudicated and do not establish clinical action, '
            'benefit, liability, or rank.</div>'
        )
    else:
        action_notice = pn.pane.HTML(
            '<div class="atlas-note"><b>Source action evidence is unadjudicated.</b> '
            'Direction fields summarize pharmacology sources and remain separate from FDA-label '
            'mechanism adjudication and trait-direction evidence.</div>'
        )

    identity_frames = []
    if not substances.empty:
        identity_frames.append(
            substances[
                ["substance_id", "preferred_name", "identity_status", "matched_gsrs_identity_id"]
            ].rename(columns={"preferred_name": "name"})
        )
    if not moieties.empty:
        frame = moieties[["moiety_id", "preferred_name", "resolution_class", "unii"]].copy()
        frame = frame.rename(columns={"moiety_id": "substance_id", "preferred_name": "name"})
        frame["identity_status"] = frame.pop("resolution_class")
        frame["matched_gsrs_identity_id"] = frame.pop("unii")
        identity_frames.append(frame)
    identity = pd.concat(identity_frames, ignore_index=True) if identity_frames else pd.DataFrame()
    identity_table = pn.widgets.Tabulator(
        identity,
        disabled=True,
        pagination="local",
        page_size=10,
        sizing_mode="stretch_width",
        height=250,
    )

    product_columns = [
        "product_id", "regulatory_source", "application_number", "product_number",
        "proprietary_name", "nonproprietary_name", "ingredient_text", "strength",
        "dosage_form", "route", "marketing_status", "licensure_status", "revoked",
        "resolution_status",
    ]
    product_columns = [column for column in product_columns if column in products]
    product_table = pn.widgets.Tabulator(
        products[product_columns] if product_columns else pd.DataFrame(),
        disabled=True,
        pagination="local",
        page_size=12,
        sizing_mode="stretch_width",
        height=390,
    )
    target_columns = [
        "evidence_route", "human_gene", "target_id", "action_type", "evidence_tier",
        "evidence_kind", "target_scope", "source_target_name", "evidence_source",
        "confidence", "action_consensus", "clinical_action_status",
        "conflict_evidence_status", "exact_action_coverage",
        "moiety_id", "substance_id",
    ]
    target_columns = [column for column in target_columns if column in targets]
    target_table = pn.widgets.Tabulator(
        targets[target_columns] if target_columns else pd.DataFrame(),
        disabled=state is None,
        selectable=1 if state is not None else False,
        editors={column: None for column in target_columns},
        pagination="local",
        page_size=15,
        sizing_mode="stretch_width",
        height=440,
    )
    if state is not None:
        def select_target(event):
            if not event.new or targets.empty:
                return
            selected = targets.iloc[int(event.new[0])].get("target_id")
            if selected and not pd.isna(selected):
                state.view = "target"
                state.target = str(selected)
                _normalize_entity_url_state(state)

        target_table.param.watch(select_target, "selection")
    portfolio_columns = [
        "entity_type", "entity_id", "preferred_name", "target_coverage_status",
        "n_targets", "n_targets_activation_only", "n_targets_inhibition_only",
        "n_targets_conflicting", "n_targets_broad_scope_only",
        "n_targets_direction_unavailable", "polypharmacology_status",
        "benefit_liability_status", "affects_dual_selectivity_rank",
    ]
    portfolio_columns = [column for column in portfolio_columns if column in portfolio_summary]
    portfolio_table = pn.widgets.Tabulator(
        portfolio_summary[portfolio_columns] if portfolio_columns else pd.DataFrame(),
        disabled=True,
        pagination="local",
        page_size=10,
        sizing_mode="stretch_width",
        height=280,
    )
    activity_columns = [
        "entity_type", "entity_id", "human_gene", "target_id",
        "activity_endpoint_type", "activity_relation", "reported_activity_value",
        "reported_unit", "activity_availability_status", "activity_scale",
        "comparability_status", "activity_source", "activity_source_url",
        "target_organism", "activity_comment", "source_record_id",
        "affects_dual_selectivity_rank",
    ]
    activity_columns = [column for column in activity_columns if column in activity_evidence]
    activity_table = pn.widgets.Tabulator(
        activity_evidence[activity_columns] if activity_columns else pd.DataFrame(),
        disabled=True,
        pagination="local",
        page_size=12,
        sizing_mode="stretch_width",
        height=390,
    )
    context_items = []
    if not contexts.empty:
        context_columns = [
            "selected_trait", "trait_id", "entity_type", "entity_id",
            "context_type", "value", "status", "direction", "direction_known",
            "evidence_source", "adjudication_method", "identity_path_json",
            "polypharmacology_target_ids_json", "label_id",
            "label_section_name", "label_section_source_record_id",
            "source_record_id", "affects_dual_selectivity_rank",
        ]
        context_columns = [column for column in context_columns if column in contexts]
        context_display = contexts[context_columns]
        context_items = [
            pn.pane.Markdown(
                "#### Disease, CNS exposure, indication, contraindication, and off-label context\n"
                "These records remain at drug grain. The complete target portfolio is "
                "shown for transparency, but no indication or contraindication is assigned "
                "to one molecular target. DrugCentral indication jurisdiction is unresolved, "
                "off-label use is separate, and FDA-specific claims require the pinned label. "
                "B3DB rows use exact stereochemical InChIKey matches and distinguish measured "
                "numeric logBB from curated categorical BBB labels."
            ),
            _csv_download(
                context_display,
                f"drug_trait_context_{drug_id.replace(':', '_')}.csv",
                "Download drug context",
            ),
            pn.widgets.Tabulator(
                context_display,
                disabled=True,
                pagination="local",
                page_size=12,
                height=390,
                sizing_mode="stretch_width",
            ),
        ]
    label_columns = [
        "label_id", "set_id", "label_version", "effective_time",
        "source_release", "source_partition", "application_number_json",
        "brand_name_json", "generic_name_json", "route_json",
    ]
    label_columns = [column for column in label_columns if column in labels]
    section_columns = [
        "label_id", "section_category", "section_name", "section_index",
        "section_text", "trait_adjudication_status", "evidence_source",
    ]
    section_columns = [column for column in section_columns if column in label_sections]
    if label_tables.issubset(set(release.inspection.available_tables)):
        label_items = [
            pn.pane.Markdown(
                "#### Drug-label evidence\n"
                "Label sections remain attached to the drug identity chain. They are not "
                "attributed to individual targets, and unadjudicated text is not treated as "
                "a trait indication, treatment direction, or rank input."
            ),
            _csv_download(
                label_sections[section_columns] if section_columns else pd.DataFrame(),
                f"drug_label_sections_{drug_id.replace(':', '_')}.csv",
                "Download label sections",
            ),
            pn.widgets.Tabulator(
                labels[label_columns] if label_columns else pd.DataFrame(),
                disabled=True, pagination="local", page_size=10, height=280,
                sizing_mode="stretch_width",
            ),
            pn.widgets.Tabulator(
                label_sections[section_columns] if section_columns else pd.DataFrame(),
                disabled=True, pagination="local", page_size=10, height=430,
                sizing_mode="stretch_width",
            ),
        ]
    else:
        label_items = [
            pn.pane.HTML(
                '<div class="atlas-warning"><b>Label evidence pending.</b> '
                'The pinned openFDA label release has not completed its identity and section audit.</div>'
            )
        ]
    return pn.Column(
        summary,
        drug_chain,
        action_notice,
        _download_row(
            _csv_download(targets[target_columns] if target_columns else pd.DataFrame(),
                          f"drug_targets_{drug_id.replace(':', '_')}.csv", "Download target portfolio"),
            _csv_download(
                portfolio_summary[portfolio_columns] if portfolio_columns else pd.DataFrame(),
                f"drug_portfolio_summary_{drug_id.replace(':', '_')}.csv",
                "Download portfolio summary",
            ),
            _csv_download(
                activity_evidence[activity_columns] if activity_columns else pd.DataFrame(),
                f"drug_activity_{drug_id.replace(':', '_')}.csv",
                "Download source activity",
            ),
            _csv_download(products[product_columns] if product_columns else pd.DataFrame(),
                          f"drug_products_{drug_id.replace(':', '_')}.csv", "Download products"),
        ),
        pn.pane.Markdown("#### Identity chain"),
        identity_table,
        pn.pane.Markdown("#### Portfolio action coverage"),
        portfolio_table,
        pn.pane.Markdown("#### Complete source-grained polypharmacology"),
        target_table,
        pn.pane.Markdown(
            "#### Source-reported assay activity\n"
            "Values are retained exactly from the pinned source without conversion or "
            "aggregation. Blank units and heterogeneous endpoints prevent direct "
            "cross-assay potency comparisons."
        ),
        activity_table,
        *context_items,
        pn.pane.Markdown("#### Regulatory products"),
        product_table,
        *label_items,
        sizing_mode="stretch_width",
    )


def _resolve_target_id(release: AtlasRelease, target: str) -> tuple[str, str]:
    target = target.strip()
    if not target:
        return "", ""
    if target.upper().startswith("HGNC:"):
        return target.upper(), target.upper()
    results = release.search_entities(target, limit=20)
    if results is None or results.empty:
        return "", target
    targets = results[results["entity_type"].eq("target")].copy()
    if targets.empty:
        return "", target
    exact = targets[
        targets["display_name"].astype(str).str.casefold().eq(target.casefold())
        | targets["search_term"].astype(str).str.casefold().eq(target.casefold())
    ]
    row = exact.iloc[0] if not exact.empty else targets.iloc[0]
    return str(row["entity_id"]), str(row["display_name"])


def _target_dossier(
    release: AtlasRelease,
    state: AtlasState,
    *,
    target: str,
    trait: str,
    species: str,
    population: str = "",
) -> pn.Column:
    target_id, display_name = _resolve_target_id(release, target)
    if not target_id:
        return pn.Column(
            empty_state(
                "⌕",
                "Select a target",
                "Use an approved gene symbol or HGNC identifier from atlas search.",
            )
        )
    required = {
        "drug_target_edges", "regulatory_substance_target_evidence",
        "active_moieties", "regulatory_substances", "substance_active_moiety_edges",
        "product_ingredients", "regulatory_products",
    }
    missing = sorted(required - set(release.inspection.available_tables))
    if missing:
        return pn.Column(
            empty_state("◌", "Target dossier is incomplete", "Missing: " + ", ".join(missing))
        )

    moiety_edges = release.read_table(
        "drug_target_edges", filters=[("target_id", "==", target_id)]
    ).to_pandas()
    substance_edges = release.read_table(
        "regulatory_substance_target_evidence", filters=[("target_id", "==", target_id)]
    ).to_pandas()
    moiety_ids = sorted(moiety_edges.get("moiety_id", pd.Series(dtype=str)).dropna().astype(str).unique())
    substance_ids = set(
        substance_edges.get("substance_id", pd.Series(dtype=str)).dropna().astype(str)
    )
    moiety_links = (
        release.read_table(
            "substance_active_moiety_edges", filters=[("moiety_id", "in", moiety_ids)]
        ).to_pandas()
        if moiety_ids
        else pd.DataFrame()
    )
    if not moiety_links.empty:
        substance_ids.update(moiety_links["substance_id"].dropna().astype(str))
    substance_ids = sorted(substance_ids)
    moieties = (
        release.read_table("active_moieties", filters=[("moiety_id", "in", moiety_ids)]).to_pandas()
        if moiety_ids
        else pd.DataFrame()
    )
    substances = (
        release.read_table(
            "regulatory_substances", filters=[("substance_id", "in", substance_ids)]
        ).to_pandas()
        if substance_ids
        else pd.DataFrame()
    )
    ingredients = (
        release.read_table(
            "product_ingredients", filters=[("substance_id", "in", substance_ids)]
        ).to_pandas()
        if substance_ids
        else pd.DataFrame()
    )
    product_ids = sorted(
        ingredients.get("product_id", pd.Series(dtype=str)).dropna().astype(str).unique()
    )
    products = (
        release.read_table(
            "regulatory_products", filters=[("product_id", "in", product_ids)]
        ).to_pandas()
        if product_ids
        else pd.DataFrame()
    )

    target_actions = pd.DataFrame()
    if "drug_target_action_summary" in release.inspection.available_tables:
        target_actions = release.read_table(
            "drug_target_action_summary", filters=[("target_id", "==", target_id)]
        ).to_pandas()
    activity_evidence = pd.DataFrame()
    if "drug_target_activity_evidence" in release.inspection.available_tables:
        activity_evidence = release.read_table(
            "drug_target_activity_evidence", filters=[("target_id", "==", target_id)]
        ).to_pandas()
    action_columns = [
        "action_consensus", "conflict_evidence_status", "exact_action_coverage",
        "clinical_action_status", "activation_actions_json",
        "inhibition_actions_json", "ambiguous_actions_json",
        "affects_dual_selectivity_rank",
    ]

    def attach_target_action_summary(
        frame: pd.DataFrame, *, entity_type: str, entity_column: str
    ) -> pd.DataFrame:
        if frame.empty or target_actions.empty:
            return frame
        annotations = target_actions[target_actions["entity_type"].eq(entity_type)][
            ["entity_id", "target_id", *action_columns]
        ].rename(columns={"entity_id": entity_column})
        return frame.merge(
            annotations,
            on=[entity_column, "target_id"],
            how="left",
            validate="many_to_one",
        )

    evidence_blocks = []
    if not moiety_edges.empty:
        block = attach_target_action_summary(
            moiety_edges.copy(),
            entity_type="active_moiety",
            entity_column="moiety_id",
        )
        block["evidence_route"] = "explicit active moiety"
        evidence_blocks.append(block)
    if not substance_edges.empty:
        block = attach_target_action_summary(
            substance_edges.copy(),
            entity_type="regulatory_substance",
            entity_column="substance_id",
        )
        block["evidence_route"] = "exact regulatory substance"
        if "moiety_id" not in block:
            block["moiety_id"] = None
        evidence_blocks.append(block)
    evidence = pd.concat(evidence_blocks, ignore_index=True) if evidence_blocks else pd.DataFrame()
    if not evidence.empty:
        evidence = evidence.sort_values(
            ["evidence_tier", "action_type", "evidence_source", "source_record_id"],
            kind="stable",
        ).drop_duplicates(
            ["evidence_route", "moiety_id", "substance_id", "evidence_source", "source_record_id"]
        )

    selectivity = pd.DataFrame()
    if "target_population_selectivity" in release.inspection.available_tables:
        selectivity_filters = [
            ("target_id", "==", target_id),
            ("trait_id", "==", trait),
            ("species", "==", species),
        ]
        if population:
            selectivity_filters.append(("population_id", "==", population))
        selectivity = release.read_table(
            "target_population_selectivity",
            filters=selectivity_filters,
        ).to_pandas()
    contexts = pd.DataFrame()
    if "drug_target_trait_contexts" in release.inspection.available_tables:
        contexts = release.read_table(
            "drug_target_trait_contexts",
            filters=[("target_id", "==", target_id), ("trait_id", "==", trait)],
        ).to_pandas()
    genetics = pd.DataFrame()
    if "causal_genetics_evidence" in release.inspection.available_tables:
        genetics = release.read_table(
            "causal_genetics_evidence",
            filters=[("target_id", "==", target_id), ("trait_id", "==", trait)],
        ).to_pandas()
    credible_set_variants = pd.DataFrame()
    if (
        not genetics.empty
        and "causal_genetics_credible_set_variants" in release.inspection.available_tables
    ):
        locus_ids = sorted(genetics["locus_id"].dropna().astype(str).unique())
        if locus_ids:
            credible_set_variants = release.read_table(
                "causal_genetics_credible_set_variants",
                filters=[("locus_id", "in", locus_ids), ("trait_id", "==", trait)],
            ).to_pandas()
    cross_species = pd.DataFrame()
    if "cross_species_effects" in release.inspection.available_tables:
        cross_species = release.read_table(
            "cross_species_effects",
            filters=[("target_id", "==", target_id), ("trait_id", "==", trait)],
        ).to_pandas()
    coupling = pd.DataFrame()
    if "target_trait_coupling" in release.inspection.available_tables:
        coupling_filters = [
            ("target_id", "==", target_id), ("trait_id", "==", trait),
            ("species", "==", species),
        ]
        if population:
            coupling_filters.append(("population_id", "==", population))
        coupling = release.read_table(
            "target_trait_coupling", filters=coupling_filters
        ).to_pandas()
    if (
        not coupling.empty
        and coupling.get(
            "affects_dual_selectivity_rank", pd.Series(False, index=coupling.index)
        ).astype(bool).any()
    ):
        raise ValueError("target-scDRS coupling cannot alter the target-dossier rank")

    gene_names = sorted(evidence.get("human_gene", pd.Series(dtype=str)).dropna().astype(str).unique())
    title = gene_names[0] if gene_names else display_name
    rank_text = "Not released"
    if not selectivity.empty and selectivity["rank_status"].eq("ranked").any():
        rank_text = ", ".join(
            str(int(value))
            for value in sorted(selectivity.loc[selectivity["rank_status"].eq("ranked"), "dual_selectivity_rank"].unique())
        )
    summary = pn.pane.HTML(
        '<div style="border-left:4px solid #087f5b;background:#f5faf8;'
        'border-radius:10px;padding:13px 14px">'
        '<div style="font-size:9px;font-weight:750;letter-spacing:.1em;'
        'text-transform:uppercase;color:#087f5b">Selected FDA-linked target</div>'
        f'<div style="font-size:25px;font-weight:760;color:#17212b;line-height:1.1">'
        f'{escape(title)}</div>'
        f'<div style="font-size:10px;color:#66727d;margin:2px 0 10px">'
        f'{escape(target_id)} · {escape(population or "population not selected")}</div>'
        '<div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px">'
        f'<div><b>{escape(rank_text)}</b><br><span style="font-size:9px;color:#66727d">dual-selectivity rank</span></div>'
        f'<div><b>{len(moieties):,}</b><br><span style="font-size:9px;color:#66727d">active moieties</span></div>'
        f'<div><b>{len(products):,}</b><br><span style="font-size:9px;color:#66727d">regulatory products</span></div>'
        f'<div><b>{len(genetics):,}</b><br><span style="font-size:9px;color:#66727d">causal-genetics rows</span></div>'
        '</div></div>',
        sizing_mode="stretch_width",
    )
    if selectivity.empty:
        axis_summary = "selectivity unavailable"
    else:
        selected_axis = selectivity.iloc[0]
        within_value = pd.to_numeric(
            pd.Series([selected_axis.get("within_da_effect")]), errors="coerce"
        ).iloc[0]
        brain_value = pd.to_numeric(
            pd.Series([selected_axis.get("brainwide_effect")]), errors="coerce"
        ).iloc[0]
        within_text = f"{within_value:.3f}" if pd.notna(within_value) else "unavailable"
        brain_text = f"{brain_value:.3f}" if pd.notna(brain_value) else "unavailable"
        axis_summary = f"within DA {within_text}; whole brain {brain_text}; rank {rank_text}"
    target_chain = _evidence_chain([
        ("Regulatory products", f"{len(products):,}"),
        ("Active moieties", f"{len(moieties):,}"),
        ("Target and actions", f"{title}; {len(target_actions):,} action summaries"),
        ("Trait-relevant DA population", population or "not selected"),
        ("Two selectivity axes", axis_summary),
        (
            "Independent support",
            f"{len(genetics):,} genetics; {len(cross_species):,} cross-species rows",
        ),
        ("CNS and safety context", f"{len(contexts):,} drug-grain rows"),
    ])
    action_conflicts = int(
        target_actions.get("clinical_action_status", pd.Series(dtype=str))
        .astype(str).eq("source_conflict_unadjudicated").sum()
    )
    if target_actions.empty:
        action_notice = pn.pane.HTML(
            '<div class="atlas-warning"><b>Target action summary pending.</b> '
            'Raw pharmacology rows are visible but cannot establish clinical direction.</div>'
        )
    elif action_conflicts:
        action_notice = pn.pane.HTML(
            f'<div class="atlas-warning"><b>Unadjudicated source conflicts: '
            f'{action_conflicts:,}.</b> Activation and inhibition annotations disagree '
            'for one or more linked drug identities. The disagreement remains visible and '
            'does not determine clinical action, benefit, liability, or rank.</div>'
        )
    else:
        action_notice = pn.pane.HTML(
            '<div class="atlas-note"><b>Source action evidence is unadjudicated.</b> '
            'Clinical action requires separate FDA-label and trait-direction adjudication.</div>'
        )

    evidence_columns = [
        "evidence_route", "human_gene", "action_type", "evidence_tier",
        "evidence_kind", "target_scope", "source_target_name", "evidence_source",
        "confidence", "action_consensus", "clinical_action_status",
        "conflict_evidence_status", "exact_action_coverage",
        "moiety_id", "substance_id",
    ]
    evidence_columns = [column for column in evidence_columns if column in evidence]
    evidence_table = pn.widgets.Tabulator(
        evidence[evidence_columns] if evidence_columns else pd.DataFrame(),
        selectable=1,
        editors={column: None for column in evidence_columns},
        pagination="local", page_size=15, height=430, sizing_mode="stretch_width",
    )

    def select_drug(event):
        if not event.new or evidence.empty:
            return
        row = evidence.iloc[int(event.new[0])]
        selected = row.get("moiety_id")
        if selected is None or pd.isna(selected) or not str(selected).strip():
            selected = row.get("substance_id")
        if selected and not pd.isna(selected):
            _open_drug_dossier(state, selected)

    evidence_table.param.watch(select_drug, "selection")
    activity_columns = [
        "entity_type", "entity_id", "human_gene", "target_id",
        "activity_endpoint_type", "activity_relation", "reported_activity_value",
        "reported_unit", "activity_availability_status", "activity_scale",
        "comparability_status", "activity_source", "activity_source_url",
        "target_organism", "activity_comment", "source_record_id",
        "affects_dual_selectivity_rank",
    ]
    activity_columns = [column for column in activity_columns if column in activity_evidence]
    activity_table = pn.widgets.Tabulator(
        activity_evidence[activity_columns] if activity_columns else pd.DataFrame(),
        disabled=True, pagination="local", page_size=12, height=390,
        sizing_mode="stretch_width",
    )
    product_columns = [
        "product_id", "application_number", "proprietary_name", "nonproprietary_name",
        "strength", "dosage_form", "route", "marketing_status", "revoked",
    ]
    product_columns = [column for column in product_columns if column in products]
    product_table = pn.widgets.Tabulator(
        products[product_columns] if product_columns else pd.DataFrame(),
        disabled=False, selectable=1,
        editors={column: None for column in product_columns},
        pagination="local", page_size=12, height=380,
        sizing_mode="stretch_width",
    )

    def select_product(event):
        if not event.new or products.empty:
            return
        selected = products.iloc[int(event.new[0])].get("product_id")
        if selected and not pd.isna(selected):
            _open_drug_dossier(state, selected)

    product_table.param.watch(select_product, "selection")
    context_table = pn.widgets.Tabulator(
        contexts,
        disabled=True, pagination="local", page_size=10, height=280,
        sizing_mode="stretch_width",
    )
    selectivity_table = pn.widgets.Tabulator(
        selectivity,
        disabled=True, pagination="local", page_size=10, height=300,
        sizing_mode="stretch_width",
    )
    genetics_columns = [
        "study_id", "locus_id", "lead_variant_id", "evidence_type",
        "evidence_value", "evidence_value_type", "status", "biosample_name",
        "biosample_relevance",
        "clpp", "h4", "finemapping_method", "credible_set_confidence",
        "effect_direction", "source_release",
    ]
    genetics_columns = [column for column in genetics_columns if column in genetics]
    genetics_display = genetics[genetics_columns] if genetics_columns else genetics
    genetics_table = pn.widgets.Tabulator(
        genetics_display,
        disabled=True, pagination="local", page_size=10, height=280,
        sizing_mode="stretch_width",
    )
    cross_species_table = pn.widgets.Tabulator(
        cross_species,
        disabled=True, pagination="local", page_size=10, height=280,
        sizing_mode="stretch_width",
    )
    coupling_columns = [
        "analysis_partition", "analysis_role", "method", "is_primary_method",
        "estimate", "standard_error", "ci_low",
        "ci_high", "p_value", "q_value", "n_donors", "n_cells", "n_studies",
        "study_donor_counts_json", "n_strata", "analysis_strata",
        "residual_degrees_of_freedom", "circularity_status", "stability_status",
        "loo_estimate_min", "loo_estimate_max", "status",
        "expression_representation", "score_representation",
        "affects_dual_selectivity_rank",
    ]
    coupling_columns = [column for column in coupling_columns if column in coupling]
    coupling_display = coupling[coupling_columns] if coupling_columns else coupling
    coupling_table = pn.widgets.Tabulator(
        coupling_display,
        disabled=True, pagination="local", page_size=10, height=330,
        sizing_mode="stretch_width",
    )
    downloads = _download_row(
            _csv_download(evidence[evidence_columns] if evidence_columns else pd.DataFrame(),
                          f"target_evidence_{target_id.replace(':', '_')}.csv", "Download evidence"),
            _csv_download(
                activity_evidence[activity_columns] if activity_columns else pd.DataFrame(),
                f"target_activity_{target_id.replace(':', '_')}.csv",
                "Download source activity",
            ),
            _csv_download(products[product_columns] if product_columns else pd.DataFrame(),
                          f"target_products_{target_id.replace(':', '_')}.csv", "Download products"),
        )
    genetics_downloads = _download_row(
        _csv_download(
            genetics_display,
            f"target_genetics_{target_id.replace(':', '_')}_{trait}.csv",
            "Download genetics evidence",
        ),
        _csv_download(
            credible_set_variants,
            f"target_credible_set_variants_{target_id.replace(':', '_')}_{trait}.csv",
            "Download credible-set variants",
        ),
    )
    evidence_sections = pn.Accordion(
        ("Molecular evidence and linked drugs", evidence_table),
        ("Source-reported assay activity", activity_table),
        ("Released selectivity evidence", selectivity_table),
        (
            "DA genetic-liability-program coexpression",
            pn.Column(
                _csv_download(
                    coupling_display,
                    f"target_scdrs_coupling_{target_id.replace(':', '_')}_{species}_{trait}.csv",
                    "Download target-scDRS coupling",
                ),
                coupling_table,
            ),
        ),
        ("Supporting trait context", context_table),
        ("Causal-genetics evidence", pn.Column(genetics_downloads, genetics_table)),
        ("Same-target cross-species evidence", cross_species_table),
        ("Regulatory products", product_table),
        active=[], sizing_mode="stretch_width",
    )
    return pn.Column(
        summary, target_chain, _explorer_link(population, target_id),
        action_notice, downloads, evidence_sections,
        sizing_mode="stretch_width",
    )


def build_atlas_page(directory=None):
    release = AtlasRelease(directory)
    state = AtlasState()
    entity_url_sync = {"active": False}

    def normalize_entity_url_state(event=None):
        if entity_url_sync["active"]:
            return
        entity_url_sync["active"] = True
        try:
            _normalize_entity_url_state(state)
        finally:
            entity_url_sync["active"] = False

    state.param.watch(normalize_entity_url_state, ["view", "target", "drug"])
    if pn.state.location is not None:
        pn.state.location.sync(
            state,
            {"trait": "trait", "species": "species", "population": "population",
             "target": "target", "drug": "drug", "evidence_axis": "evidence",
             "query": "query",
             "hierarchy": "hierarchy", "view": "view"},
        )
    normalize_entity_url_state()

    hero_status = "Release ready" if release.inspection.ready else "Development preview · not release ready"
    hero = pn.pane.HTML(
        '<div class="atlas-hero">'
        '<div><div class="atlas-title">FDA-scDRS Dual-Selectivity Atlas</div>'
        '<div class="atlas-subtitle">Disease-relevant DA populations and FDA-linked targets '
        'across human, mouse, and macaque.</div></div>'
        f'<div class="atlas-badge" role="status" aria-live="polite">'
        f'{escape(hero_status)}</div></div>',
        sizing_mode="stretch_width",
    )

    trait = pn.widgets.Select.from_param(
        state.param.trait,
        name="Trait",
        options={label: key for key, label in TRAITS.items()},
    )
    species = pn.widgets.Select.from_param(state.param.species, name="Species")
    hierarchy = pn.widgets.Select.from_param(state.param.hierarchy, name="Resolution")
    population = pn.widgets.Select(name="Population", options={"Select population": ""})
    query = pn.widgets.TextInput.from_param(
        state.param.query,
        name="Search targets and drugs",
        placeholder="Gene, generic, brand, UNII, or application",
    )
    view = pn.widgets.RadioButtonGroup.from_param(
        state.param.view,
        name="Workspace",
        options={label: key for key, label in VIEWS.items()},
        button_type="default",
        button_style="outline", sizing_mode="stretch_width",
        css_classes=["atlas-view-switcher"],
        stylesheets=[_VIEW_SWITCHER_CSS],
    )

    population_sync = {"active": False}

    def refresh_population(event=None):
        if population_sync["active"]:
            return
        population_sync["active"] = True
        try:
            try:
                options, leader, target_options = _population_options_and_leader(
                    release,
                    species=state.species,
                    trait=state.trait,
                    hierarchy=state.hierarchy,
                )
            except Exception:
                options, leader, target_options = [], "", set()
            if "target_population_selectivity" in release.inspection.available_tables and not target_options:
                for level in ("leaf", "family"):
                    try:
                        level_options, level_leader, level_targets = _population_options_and_leader(
                            release,
                            species=state.species,
                            trait=state.trait,
                            hierarchy=level,
                        )
                    except Exception:
                        continue
                    if level_targets:
                        state.hierarchy = level
                        options, leader, target_options = (
                            level_options, level_leader, level_targets
                        )
                        break
            population.options = {
                "Select population": "",
                **{value: value for value in options},
            }
            selected = state.population if state.population in options else leader
            state.population = selected
            population.value = selected
        finally:
            population_sync["active"] = False

    def population_widget_changed(event):
        if not population_sync["active"]:
            state.population = str(event.new or "")

    def population_state_changed(event):
        if population_sync["active"]:
            return
        if event.new in set(population.options.values()):
            population.value = event.new
        else:
            refresh_population()

    population.param.watch(population_widget_changed, "value")
    state.param.watch(refresh_population, ["trait", "species", "hierarchy"])
    state.param.watch(population_state_changed, "population")
    refresh_population()

    def content(
        selected_view,
        selected_trait,
        selected_species,
        selected_hierarchy,
        selected_population,
        selected_target,
        selected_drug,
        selected_evidence_axis,
    ):
        if selected_view == "methods":
            return _coverage_panel(release)
        if selected_view == "landscape":
            workspace = _integrated_landscape(
                release,
                state,
                species=selected_species,
                trait=selected_trait,
                hierarchy=selected_hierarchy,
                population=selected_population,
                target=selected_target,
            )
            if not selected_target.strip():
                return workspace
            return _workspace_with_drawer(
                workspace,
                _target_dossier(
                    release,
                    state,
                    target=selected_target,
                    trait=selected_trait,
                    species=selected_species,
                    population=selected_population,
                ),
            )
        if selected_view == "targets":
            workspace = _target_workspace(
                release,
                state,
                species=selected_species,
                trait=selected_trait,
                population=selected_population,
                target=selected_target,
            )
            if not selected_target.strip():
                return workspace
            return _workspace_with_drawer(
                workspace,
                _target_dossier(
                    release,
                    state,
                    target=selected_target,
                    trait=selected_trait,
                    species=selected_species,
                    population=selected_population,
                ),
            )
        if selected_view == "drug":
            return _drug_dossier(release, selected_drug, state)
        if selected_view == "target":
            return _target_dossier(
                release,
                state,
                target=selected_target,
                trait=selected_trait,
                species=selected_species,
                population=selected_population,
            )
        if selected_view == "species":
            return _species_comparison(
                release,
                trait=selected_trait,
                hierarchy=selected_hierarchy,
                population=selected_population,
                target=selected_target,
            )
        if selected_view == "matrix":
            matrix = _evidence_matrix(
                release,
                trait=selected_trait,
                species=selected_species,
                hierarchy=selected_hierarchy,
                population=selected_population,
                target=selected_target,
                evidence_axis=selected_evidence_axis,
                state=state,
            )
            if not selected_target.strip():
                return matrix
            return _workspace_with_drawer(
                matrix,
                _target_dossier(
                    release,
                    state,
                    target=selected_target,
                    trait=selected_trait,
                    species=selected_species,
                    population=selected_population,
                ),
            )
        if not release.inspection.ready:
            return empty_state(
                "◌",
                f"{VIEWS[selected_view]} is awaiting the complete v2 release",
                "No scientific result is computed in the browser. Missing release tables are listed under Methods and coverage.",
            )
        return empty_state(
            "◌", f"{VIEWS[selected_view]} is loading", "The versioned release is available."
        )

    def safe_content(*args):
        try:
            return content(*args)
        except Exception as exc:
            return pn.Column(
                pn.pane.HTML(
                    '<div class="atlas-warning" role="alert" aria-live="assertive">'
                    '<b>This view could not be loaded.</b> '
                    'The release remains unchanged. Open Methods and coverage for table '
                    'availability and version information.</div>'
                ),
                pn.pane.Markdown(f"Technical status: `{type(exc).__name__}`"),
                sizing_mode="stretch_width",
            )

    macaque_state = _macaque_dataset_status(release)
    macaque_notice = pn.pane.HTML(
        f'<div class="{escape(macaque_state["notice_class"])}" '
        'role="status" aria-live="polite">'
        f'<b>{escape(macaque_state["notice_title"])}</b> '
        f'{escape(macaque_state["notice_body"])} '
        'No ATAC or viewer-derived expression is substituted.</div>',
        visible=pn.bind(lambda value: value == "macaque", state.param.species),
        sizing_mode="stretch_width",
    )
    inspection = release.inspection
    footer = pn.pane.HTML(
        '<div class="atlas-footer">'
        f'Release <code>{escape(inspection.release_id)}</code> · '
        f'Status <b>{escape(inspection.release_status)}</b> · '
        '<a href="/atlas?view=methods">Methods and coverage</a> · '
        '<a href="/atlas?view=methods">Citations, limitations, and licenses</a> · '
        '<a href="/">DA explorer</a><br>'
        'FDA approval applies to products, not genes or inferred target mechanisms. '
        'Atlas selectivity is not evidence of treatment efficacy, safety, or direction. '
        f'{escape(macaque_state["footer"])}; ATAC and viewer-derived expression are not substituted. '
        'Application code: MIT. Source datasets retain their stated licenses.</div>',
        sizing_mode="stretch_width",
    )
    main = pn.Column(
        pn.pane.HTML(
            '<a class="atlas-skip-link" href="#atlas-workspace">Skip to atlas workspace</a>'
        ),
        build_nav("FDA-scDRS Atlas"), hero,
        pn.GridBox(
            pn.Column(
                pn.pane.HTML('<div class="atlas-journey-number">1 · Disease</div>'),
                trait,
                css_classes=["atlas-journey-step"],
            ),
            pn.Column(
                pn.pane.HTML('<div class="atlas-journey-number">2 · Species</div>'),
                species,
                css_classes=["atlas-journey-step"],
            ),
            pn.Column(
                pn.pane.HTML('<div class="atlas-journey-number">3 · DA population</div>'),
                hierarchy, population,
                css_classes=["atlas-journey-step"],
            ),
            pn.Column(
                pn.pane.HTML('<div class="atlas-journey-number">Search the atlas</div>'),
                query,
                css_classes=["atlas-journey-step"],
            ),
            ncols=4,
            sizing_mode="stretch_width",
            css_classes=["atlas-journey"],
        ),
        pn.bind(_search_panel, release, state, state.param.query),
        view,
        macaque_notice,
        pn.pane.HTML('<div id="atlas-workspace" tabindex="-1"></div>'),
        pn.bind(
            safe_content,
            state.param.view,
            state.param.trait,
            state.param.species,
            state.param.hierarchy,
            state.param.population,
            state.param.target,
            state.param.drug,
            state.param.evidence_axis,
        ),
        footer,
        sizing_mode="stretch_width", margin=(0, 8, 15, 8),
    )
    return pn.template.FastListTemplate(
        title="DopaBase Human: FDA-scDRS Atlas",
        main=[main],
        accent_base_color="#087f5b",
        header_background="#1a1a2e",
        theme_toggle=False,
        raw_css=[_CSS],
    )
