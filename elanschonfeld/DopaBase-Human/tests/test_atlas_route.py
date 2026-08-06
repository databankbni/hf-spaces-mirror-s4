import json
import hashlib
import inspect
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import panel as pn
import pytest
import yaml
from bokeh.document import Document


APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

from exploreseq.pages.atlas import (
    AtlasState,
    _disease_landscape,
    _drug_dossier,
    _evidence_matrix,
    _coverage_panel,
    _cross_species_evidence_summary,
    _integrated_landscape,
    _macaque_dataset_status,
    _open_drug_dossier,
    _population_options_and_leader,
    _search_panel,
    _species_comparison,
    _target_dossier,
    _target_workspace,
    _normalize_entity_url_state,
    build_atlas_page,
)
from exploreseq.pages.atlas_data import AtlasRelease, CORE_TABLES
from exploreseq.pages.shared_nav import _EMPTY_STATE_COLOR, build_nav, empty_state


def _wcag_contrast(foreground: str, background: str) -> float:
    def relative_luminance(value: str) -> float:
        channels = [int(value[index:index + 2], 16) / 255 for index in (1, 3, 5)]
        linear = [
            channel / 12.92
            if channel <= 0.04045
            else ((channel + 0.055) / 1.055) ** 2.4
            for channel in channels
        ]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    lighter, darker = sorted(
        (relative_luminance(foreground), relative_luminance(background)),
        reverse=True,
    )
    return (lighter + 0.05) / (darker + 0.05)


def _nested_objects(root, object_type):
    found = []
    seen = set()

    def visit(item):
        if id(item) in seen:
            return
        seen.add(id(item))
        if isinstance(item, object_type):
            found.append(item)
        for child in getattr(item, "objects", []):
            visit(child)

    visit(root)
    return found


def test_empty_state_text_meets_wcag_normal_text_contrast():
    assert _wcag_contrast(_EMPTY_STATE_COLOR, "#ffffff") >= 4.5
    assert _wcag_contrast(_EMPTY_STATE_COLOR, "#f5f7fa") >= 4.5
    assert f"color:{_EMPTY_STATE_COLOR}" in empty_state("", "No results").object


def _refresh_manifest(directory: Path):
    records = {}
    for path in directory.glob("*.parquet"):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        records[path.stem] = {
            "path": path.name,
            "rows": len(pd.read_parquet(path)),
            "sha256": digest,
            "schema_status": "valid",
        }
    (directory / "release_manifest.json").write_text(
        json.dumps(
            {
                "release_id": "r1",
                "release_status": "released",
                "tables": records,
            }
        )
    )


def _write_release(directory: Path, *, complete: bool):
    directory.mkdir()
    tables = CORE_TABLES if complete else ("active_moieties", "regulatory_products")
    for table in tables:
        if table == "scdrs_population_effects":
            frame = pd.DataFrame(
                {
                    "release_id": ["r1", "r1", "r1", "r1"],
                    "species": ["human", "human", "mouse", "mouse"],
                    "trait_id": ["pd", "scz", "pd", "scz"],
                    "hierarchy_level": ["leaf", "leaf", "leaf", "leaf"],
                    "population_id": ["Sox6:A", "Sox6:A", "Sox6:A", "Sox6:A"],
                    "analysis_cohort": [
                        "control_all", "control_all",
                        "all_condition_stratified", "all_condition_stratified",
                    ],
                    "is_primary_cohort": [True, True, True, True],
                    "effect": [0.5, 0.2, 0.4, -0.1],
                    "standard_error": [0.1, 0.1, 0.1, 0.1],
                    "ci_low": [0.3, 0.0, 0.2, -0.3],
                    "ci_high": [0.7, 0.4, 0.6, 0.1],
                    "n_donors": [5, 5, 6, 6],
                    "n_studies": [2, 2, 1, 1],
                    "n_cells": [100, 100, 120, 120],
                    "status": ["estimated", "estimated", "estimated", "estimated"],
                }
            )
        elif table == "trait_population_leads":
            frame = pd.DataFrame(
                {
                    "release_id": ["r1"] * 4,
                    "species": ["human", "human", "mouse", "mouse"],
                    "trait_id": ["pd", "scz", "pd", "scz"],
                    "hierarchy_level": ["leaf"] * 4,
                    "analysis_cohort": [
                        "control_all", "control_all",
                        "all_condition_stratified", "all_condition_stratified",
                    ],
                    "population_id": ["Sox6:A"] * 4,
                    "lead_status": ["leader"] * 4,
                    "leader_id": ["Sox6:A"] * 4,
                    "delta_from_leader": [0.0] * 4,
                    "delta_ci_low": [0.0] * 4,
                    "delta_ci_high": [0.0] * 4,
                    "n_common_donors": [5, 5, 6, 6],
                    "selection_reason": ["highest donor-aware effect"] * 4,
                    "is_primary_cohort": [True] * 4,
                }
            )
        elif table == "population_registry":
            frame = pd.DataFrame(
                {
                    "release_id": ["r1", "r1"],
                    "species": ["human", "mouse"],
                    "population_id": ["Sox6:A", "Sox6:A"],
                    "population_name": ["Sox6:A", "Sox6:A"],
                    "parent_population_id": ["Sox6", "Sox6"],
                    "da_status": ["da", "da"],
                    "definition_source": ["test", "test"],
                    "hierarchy_level": ["leaf", "leaf"],
                }
            )
        elif table == "target_population_selectivity":
            frame = pd.DataFrame(
                {
                    "release_id": ["r1", "r1"],
                    "species": ["human", "human"],
                    "trait_id": ["pd", "pd"],
                    "population_id": ["Sox6:A", "Sox6:A"],
                    "target_id": ["HGNC:1", "HGNC:2"],
                    "within_da_effect": [1.2, 0.8],
                    "within_da_ci_low": [1.0, 0.6],
                    "within_da_ci_high": [1.4, 1.0],
                    "within_da_competitor_id": ["Calb1:B", "Calb1:B"],
                    "within_da_percentile": [0.9, 0.7],
                    "within_da_p_value": [0.01, 0.02],
                    "within_da_q_value": [0.02, 0.03],
                    "within_da_competitor_loo_selection_fraction": [1.0, 0.8],
                    "within_da_common_donor_ids": ["d1 | d2 | d3"] * 2,
                    "within_da_n_eligible_comparators": [2, 2],
                    "brainwide_effect": [1.0, 0.9],
                    "brainwide_ci_low": [0.8, 0.7],
                    "brainwide_ci_high": [1.2, 1.1],
                    "brainwide_competitor_id": ["Astro", "Oligo"],
                    "brainwide_percentile": [0.8, 0.75],
                    "brainwide_p_value": [0.02, 0.03],
                    "brainwide_q_value": [0.03, 0.04],
                    "brainwide_competitor_loo_selection_fraction": [0.9, 0.8],
                    "brainwide_common_donor_ids": ["d1 | d2 | d3"] * 2,
                    "brainwide_n_eligible_comparators": [10, 10],
                    "dual_selectivity_score": [0.8, 0.7],
                    "dual_selectivity_rank": [1, 2],
                    "rank_status": ["ranked", "ranked"],
                    "focal_n_donors": [5, 5],
                    "focal_n_cells": [100, 100],
                    "expression_support": ["supported", "supported"],
                    "gene_mapping_status": ["human_direct", "human_direct"],
                    "within_da_status": ["estimated", "estimated"],
                    "brainwide_status": ["estimated", "estimated"],
                }
            )
        elif table == "drug_target_action_summary":
            frame = pd.DataFrame(
                {
                    "release_id": ["r1", "r1"],
                    "entity_type": ["active_moiety", "active_moiety"],
                    "entity_id": ["m1", "m2"],
                    "target_id": ["HGNC:1", "HGNC:2"],
                    "clinical_action_status": [
                        "source_conflict_unadjudicated", "source_only_unadjudicated",
                    ],
                }
            )
        elif table == "drug_target_activity_evidence":
            frame = pd.DataFrame(
                {
                    "release_id": ["r1", "r1"],
                    "entity_type": ["active_moiety", "active_moiety"],
                    "entity_id": ["m1", "m2"],
                    "target_id": ["HGNC:1", "HGNC:2"],
                    "activity_availability_status": [
                        "source_reported", "not_reported_by_source",
                    ],
                    "activity_endpoint_type": ["Ki", ""],
                }
            )
        elif table == "cross_species_effects":
            frame = pd.DataFrame(
                {
                    "release_id": ["r1", "r1"],
                    "trait_id": ["pd", "pd"],
                    "target_id": ["HGNC:1", "HGNC:1"],
                    "source_species": ["human", "human"],
                    "target_species": ["mouse", "mouse"],
                    "source_population_id": ["Sox6:A", "Sox6:A"],
                    "target_population_id": ["Sox6:A", "Sox6:A"],
                    "contrast": ["within_da", "brainwide"],
                    "source_effect": [1.2, 1.0],
                    "source_ci_low": [1.0, 0.8],
                    "source_ci_high": [1.4, 1.2],
                    "source_percentile": [0.9, 0.8],
                    "source_q_value": [0.02, 0.03],
                    "source_competitor_id": ["Calb1:B", "Astro"],
                    "target_effect": [0.7, 0.6],
                    "target_ci_low": [0.5, 0.4],
                    "target_ci_high": [0.9, 0.8],
                    "target_percentile": [0.8, 0.75],
                    "target_q_value": [0.03, 0.04],
                    "target_competitor_id": ["Calb1:B", "Oligo"],
                    "availability_status": ["both_available", "both_available"],
                    "direction_status": ["same_positive", "same_positive"],
                    "mapping_status": [
                        "same_human_target_and_shared_hmoe_population",
                        "same_human_target_and_shared_hmoe_population",
                    ],
                    "magnitude_comparison_status": [
                        "within_species_effects_only_no_cross_species_subtraction",
                        "within_species_effects_only_no_cross_species_subtraction",
                    ],
                }
            )
        elif table == "target_trait_coupling":
            frame = pd.DataFrame(
                {
                    "release_id": ["r1", "r1"],
                    "species": ["human", "human"],
                    "trait_id": ["pd", "pd"],
                    "population_id": ["Sox6:A", "Sox6:A"],
                    "target_id": ["HGNC:1", "HGNC:2"],
                    "analysis_partition": ["human_integrated_control"] * 2,
                    "analysis_role": ["primary"] * 2,
                    "method": ["leave_target_out", "leave_target_out"],
                    "is_primary_method": [True, True],
                    "estimate": [-0.8, 0.9],
                    "standard_error": [0.1, 0.1],
                    "ci_low": [-1.0, 0.7],
                    "ci_high": [-0.6, 1.1],
                    "p_value": [0.01, 0.02],
                    "q_value": [0.02, 0.02],
                    "n_donors": [11, 11],
                    "n_cells": [100, 100],
                    "n_studies": [2, 2],
                    "study_donor_counts_json": [
                        '{"Kamath":8,"Siletti":3}',
                        '{"Kamath":8,"Siletti":3}',
                    ],
                    "n_strata": [2, 2],
                    "residual_degrees_of_freedom": [8, 8],
                    "analysis_strata": ["Kamath|control | Siletti|control"] * 2,
                    "positive_donor_fraction": [0.25, 0.75],
                    "loo_estimate_min": [-0.9, 0.8],
                    "loo_estimate_max": [-0.7, 1.0],
                    "circularity_status": ["target_removed", "target_removed"],
                    "stability_status": ["stable_sign", "stable_sign"],
                    "analysis_unit": ["donor by HMoE population summary"] * 2,
                    "expression_representation": ["log2 CPM raw pseudobulk"] * 2,
                    "score_representation": ["target-removed scDRS"] * 2,
                    "status": ["estimated", "estimated"],
                    "affects_dual_selectivity_rank": [False, False],
                }
            )
        elif table == "dataset_registry":
            frame = pd.DataFrame(
                {
                    "release_id": ["r1"],
                    "dataset_id": ["nhpabc_rna_regional_cnp0004459"],
                    "availability_status": ["pending_external_release"],
                    "rank_role": ["pending_primary_both_axes"],
                }
            )
        elif table == "source_citations":
            frame = pd.DataFrame(
                {
                    "release_id": ["r1", "r1"],
                    "source_id": ["kamath_da_2022", "openfda_labels_2026_07_10"],
                    "source_category": ["primary_expression", "regulatory"],
                    "source_name": ["Kamath DA atlas", "openFDA drug labels"],
                    "source_release": ["SCP1768", "2026-07-10"],
                    "citation": ["Kamath et al. 2022", "U.S. FDA openFDA"],
                    "doi": ["10.1038/s41593-022-01061-1", ""],
                    "pmid": ["35513515", ""],
                    "accession": ["SCP1768", "2026-07-10 bulk export"],
                    "source_url": ["https://example.org/kamath", "https://open.fda.gov"],
                    "license_name": ["repository terms", "CC0 with caveat"],
                    "license_url": ["https://example.org/terms", "https://open.fda.gov/terms/"],
                    "license_scope": ["source data", "openFDA data"],
                    "reuse_status": ["license_not_explicit", "terms_apply"],
                    "used_for": ["DA taxonomy", "drug labels"],
                    "release_tables_json": [
                        '["dataset_registry"]', '["regulatory_labels"]'
                    ],
                    "rank_input_role": [
                        "rank_driving_expression", "supporting_evidence"
                    ],
                    "affects_dual_selectivity_rank": [False, False],
                    "availability_status": ["available", "pending_external"],
                }
            )
        elif table == "causal_genetics_evidence":
            frame = pd.DataFrame(
                {
                    "release_id": ["r1"],
                    "trait_id": ["not_a_frozen_trait"],
                    "target_id": ["HGNC:none"],
                    "locus_id": ["locus:none"],
                }
            )
        elif table == "causal_genetics_credible_set_variants":
            frame = pd.DataFrame(
                {
                    "release_id": ["r1"],
                    "trait_id": ["not_a_frozen_trait"],
                    "locus_id": ["locus:none"],
                }
            )
        else:
            frame = pd.DataFrame(
                {"release_id": ["r1", "r1"], "species": ["human", "mouse"]}
            )
        frame.to_parquet(directory / f"{table}.parquet", index=False)
    _refresh_manifest(directory)


def test_release_inspection_distinguishes_complete_and_partial_releases(tmp_path):
    complete = tmp_path / "complete"
    partial = tmp_path / "partial"
    _write_release(complete, complete=True)
    _write_release(partial, complete=False)

    assert AtlasRelease(complete).inspection.ready
    assert not AtlasRelease(partial).inspection.ready
    assert "target_population_selectivity" in (
        AtlasRelease(partial).inspection.missing_core_tables
    )


def test_release_reads_filtered_columns_lazily(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    table = AtlasRelease(directory).read_table(
        "target_population_selectivity",
        columns=["release_id", "species"],
        filters=[("species", "==", "human")],
    )
    assert table.num_rows == 2
    assert table.column_names == ["release_id", "species"]
    excluded = AtlasRelease(directory).read_table(
        "target_population_selectivity",
        columns=["target_id"],
        filters=[("target_id", "!=", "HGNC:2")],
    )
    assert excluded["target_id"].to_pylist() == ["HGNC:1"]


def test_released_loader_cannot_read_a_hash_or_row_stale_table(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    path = directory / "target_population_selectivity.parquet"
    changed = pd.read_parquet(path)
    changed = pd.concat([changed, changed.iloc[[0]]], ignore_index=True)
    changed.to_parquet(path, index=False)
    release = AtlasRelease(directory)
    assert not release.inspection.ready
    assert "target_population_selectivity" not in release.inspection.available_tables
    assert any(
        "target_population_selectivity: release manifest row count mismatch" in error
        for error in release.inspection.errors
    )
    assert any(
        "target_population_selectivity: release manifest hash mismatch" in error
        for error in release.inspection.errors
    )
    with pytest.raises(ValueError, match="failed manifest validation"):
        release.read_table("target_population_selectivity")


def test_materialized_methods_view_exposes_real_evidence_coverage():
    release_dir = (
        Path(__file__).resolve().parents[2]
        / "fda_atlas_v2/release/development"
    )
    release = AtlasRelease(release_dir)
    panel = _coverage_panel(release)
    tables = _nested_objects(panel, pn.widgets.Tabulator)
    readiness = next(
        table.value for table in tables if "evidence_layer" in table.value.columns
    )
    genetics = next(
        table.value for table in tables
        if {"trait_id", "evidence_status", "selected_study_id"}.issubset(
            table.value.columns
        )
    )
    funnel = next(
        table.value for table in tables if "entity_level" in table.value.columns
    ).set_index("entity_level")
    mapping = next(
        table.value for table in tables if "gene_mapping_status" in table.value.columns
    )
    contexts = next(
        table.value for table in tables if "context_layer" in table.value.columns
    )
    label = readiness[readiness["evidence_layer"].eq("openFDA drug labels")].iloc[0]
    assert label.status == "complete"
    assert label.coverage.startswith("14/14 partitions")
    causal = readiness[
        readiness["evidence_layer"].eq("Exact-study causal genetics")
    ].iloc[0]
    assert causal.status == "available_with_explicit_unmatched_traits"
    assert "157 FDA targets" in causal.coverage
    assert len(genetics) == 10
    assert genetics["selected_study_id"].astype(str).ne("").sum() == 5
    adhd = genetics[genetics["trait_id"].eq("adhd")].iloc[0]
    assert adhd.n_fda_target_evidence_rows == 0
    assert adhd.evidence_status == "selected_study_no_fda_target_evidence"
    assert funnel.loc["Regulatory products", "total"] == 52233
    assert funnel.loc[
        "Regulatory products", "without_resolved_human_target"
        ] == 6699
    assert funnel.loc[
        "Exact regulatory substances", "with_resolved_human_target"
    ] == 2054
    assert funnel.loc[
        "Explicit active moieties", "without_resolved_human_target"
        ] == 580
    mapping_statuses = set(mapping["gene_mapping_status"])
    assert "pending dual-selectivity materialization" not in mapping_statuses
    assert {
        "human_direct",
        "reciprocal_one_to_one_mouse_ortholog",
        "reciprocal_one_to_one_macaque_ortholog",
    }.issubset(mapping_statuses)
    assert len(contexts) == 50
    pd_indication = contexts[
        contexts["trait_id"].eq("pd")
        & contexts["context_layer"].eq("Indication context")
    ].iloc[0]
    assert pd_indication.context_rows == 279
    assert pd_indication.drug_entities == 38
    assert pd_indication.targets_in_complete_portfolios == 65
    assert pd_indication.jurisdiction == "unresolved"
    nicotine_cns = contexts[
        contexts["trait_id"].eq("nicotine_dep")
        & contexts["context_layer"].eq("CNS exposure")
    ].iloc[0]
    assert nicotine_cns.context_rows == 19402
    assert nicotine_cns.drug_entities == 1297
    assert nicotine_cns.targets_in_complete_portfolios == 1106
    assert nicotine_cns.evidence_status == "available"
    assert nicotine_cns.jurisdiction == "source-defined"
    nicotine_indication = contexts[
        contexts["trait_id"].eq("nicotine_dep")
        & contexts["context_layer"].eq("Indication context")
    ].iloc[0]
    assert nicotine_indication.trait_mapping_tiers == "related_construct"
    html = "\n".join(item.object for item in _nested_objects(panel, pn.pane.HTML))
    assert "Public DA-exclusion audit pending" not in html
    assert any(
        {"parent_n", "da_n", "nonda_n", "ambiguous_n", "union_n"}.issubset(
            table.value.columns
        )
        for table in _nested_objects(panel, pn.widgets.Tabulator)
    )
    root = panel.get_root(Document())
    assert root is not None


def test_methods_view_exposes_manifest_and_data_dictionary_downloads(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    panel = _coverage_panel(AtlasRelease(directory))
    downloads = {
        item.filename: item for item in _nested_objects(panel, pn.widgets.FileDownload)
    }
    assert "release_manifest.json" in downloads
    assert "data_dictionary.parquet" in downloads
    assert "trait_clinical_context_coverage.csv" in downloads
    assert not downloads["release_manifest.json"].disabled
    assert not downloads["data_dictionary.parquet"].disabled


def test_methods_view_exposes_source_specific_citations_and_reuse_terms(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    panel = _coverage_panel(AtlasRelease(directory))
    citation_table = next(
        item.value for item in _nested_objects(panel, pn.widgets.Tabulator)
        if {"citation", "license_name", "reuse_status"}.issubset(item.value.columns)
    )
    assert set(citation_table["source_name"]) == {
        "Kamath DA atlas", "openFDA drug labels"
    }
    openfda = citation_table[
        citation_table["source_name"].eq("openFDA drug labels")
    ].iloc[0]
    assert openfda.reuse_status == "terms_apply"
    assert openfda.availability_status == "pending_external"
    downloads = {
        item.filename: item for item in _nested_objects(panel, pn.widgets.FileDownload)
    }
    assert "source_citations_and_licenses.csv" in downloads
    html = "\n".join(item.object for item in _nested_objects(panel, pn.pane.HTML))
    assert 'href="https://doi.org/10.1038/s41593-022-01061-1"' in html
    assert 'href="https://open.fda.gov/terms/"' in html


def test_atlas_page_exposes_keyboard_and_status_accessibility(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    template = build_atlas_page(directory)
    main = template.main[0]
    html = "\n".join(item.object for item in main.select(pn.pane.HTML))
    assert 'href="#atlas-workspace"' in html
    assert 'id="atlas-workspace" tabindex="-1"' in html
    assert 'role="status" aria-live="polite"' in html
    assert "Citations, limitations, and licenses" in html
    assert "1 · Disease" in html
    assert "2 · Species" in html
    assert "3 · DA population" in html
    assert "Search the atlas" in html
    assert "Rank = the smaller of the within-DA" in html
    nav = build_nav("Explorer").object
    assert '<nav class="m2h-nav" aria-label="DopaBase sections">' in nav
    assert 'aria-current="page"' in nav


def test_workspace_switcher_wraps_into_readable_tablet_touch_targets(tmp_path):
    template = build_atlas_page(tmp_path)
    switchers = [
        widget
        for widget in template.main[0].select(pn.widgets.RadioButtonGroup)
        if "atlas-view-switcher" in widget.css_classes
    ]
    assert len(switchers) == 1
    switcher = switchers[0]
    assert switcher.sizing_mode == "stretch_width"
    assert len(switcher.options) == 7
    stylesheet = "\n".join(switcher.stylesheets)
    assert "flex-wrap: wrap" in stylesheet
    assert "flex: 1 1 110px" in stylesheet
    assert "min-height: 31px" in stylesheet


def test_empty_and_error_states_are_announced_to_assistive_technology():
    empty = empty_state("◌", "No data", "Nothing is inferred").object
    assert 'role="status" aria-live="polite"' in empty
    assert 'aria-hidden="true"' in empty
    source = inspect.getsource(build_atlas_page)
    assert 'role="alert" aria-live="assertive"' in source


def test_stable_release_downloads_require_ready_manifest_and_https_hash(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    path = directory / "release_manifest.json"
    manifest = json.loads(path.read_text())
    manifest["outputs"] = {
        "full_release_archive": {
            "download_url": "https://example.org/fda_atlas_v2_r1.zip",
            "bytes": 1234,
            "sha256": "a" * 64,
        },
        "release_checksums": {
            "download_url": "http://insecure.example.org/SHA256SUMS",
            "bytes": 100,
            "sha256": "b" * 64,
        },
    }
    path.write_text(json.dumps(manifest))
    artifacts = AtlasRelease(directory).download_artifacts()
    assert len(artifacts) == 1
    assert artifacts[0]["output_id"] == "full_release_archive"


def test_released_table_hash_or_release_id_mismatch_fails_readiness(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    products = pd.read_parquet(directory / "regulatory_products.parquet")
    products.loc[0, "release_id"] = "other"
    products.to_parquet(directory / "regulatory_products.parquet", index=False)
    inspection = AtlasRelease(directory).inspection
    assert not inspection.ready
    assert any(
        "regulatory_products" in value and "mismatch" in value
        for value in inspection.errors
    )


def test_atlas_page_and_shared_navigation_build_for_partial_release(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=False)
    page = build_atlas_page(directory)

    assert isinstance(page, pn.template.FastListTemplate)
    document = page.server_doc(Document())
    assert document.roots
    nav = build_nav("Explorer")
    assert "/atlas" not in nav.object
    assert 'class="active"' in nav.object


def test_corrupt_view_table_renders_error_state_without_breaking_session(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=False)
    pd.DataFrame({"wrong": [1]}).to_parquet(
        directory / "scdrs_population_effects.parquet", index=False
    )
    page = build_atlas_page(directory)
    document = page.server_doc(Document())
    assert document.roots


def test_disease_landscape_reads_primary_donor_aware_effects(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    panel = _disease_landscape(
        AtlasRelease(directory),
        species="human",
        trait="pd",
        hierarchy="leaf",
        population="Sox6:A",
    )
    assert isinstance(panel, pn.Column)
    assert any(isinstance(item, pn.pane.Plotly) for item in panel)
    table = next(item for item in panel if isinstance(item, pn.widgets.Tabulator))
    assert "n_studies" in table.value.columns
    assert table.value["n_studies"].tolist() == [2]
    markdown = "\n".join(
        item.object for item in panel if isinstance(item, pn.pane.Markdown)
    )
    assert "one integrated Kamath-control plus Siletti-control analysis" in markdown
    assert "internal score-calibration partitions are not separate analyses" in markdown


def test_integrated_landscape_connects_population_and_target_views(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    state = AtlasState(population="Sox6:A")
    panel = _integrated_landscape(
        AtlasRelease(directory),
        state,
        species="human",
        trait="pd",
        hierarchy="leaf",
        population="Sox6:A",
        target="HGNC:1",
    )
    assert "atlas-integrated-landscape" in panel.css_classes
    assert len(panel.select(pn.pane.Plotly)) == 1
    assert len(panel.select(pn.widgets.Tabulator)) == 1
    accordions = panel.select(pn.Accordion)
    assert len(accordions) == 2
    assert all(accordion.active == [] for accordion in accordions)
    population_accordion = next(
        accordion for accordion in accordions
        if accordion[0].select(pn.pane.Plotly)
    )
    assert len(population_accordion[0].select(pn.pane.Plotly)) == 1
    assert len(population_accordion[0].select(pn.widgets.Tabulator)) == 1
    html = "\n".join(item.object for item in panel.select(pn.pane.HTML))
    assert "Sox6:A" in html
    explorer_html = "\n".join(
        item.object for accordion in accordions for item in accordion
        if isinstance(item, pn.pane.HTML)
    )
    assert "Open DA cell explorer" in explorer_html
    assert "HGNC:1" in explorer_html


def test_target_workspace_labels_a_fully_nonpositive_joint_group(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    path = directory / "target_population_selectivity.parquet"
    rows = pd.read_parquet(path)
    rows["within_da_effect"] = -0.2
    rows["within_da_percentile"] = 0.0
    rows["dual_selectivity_score"] = np.nan
    rows["dual_selectivity_rank"] = pd.NA
    rows["rank_status"] = "nonpositive_joint_selectivity"
    rows.to_parquet(path, index=False)
    _refresh_manifest(directory)

    panel = _target_workspace(
        AtlasRelease(directory), AtlasState(population="Sox6:A"),
        species="human", trait="pd", population="Sox6:A", target="",
    )

    figure = panel.select(pn.pane.Plotly)[0].object
    assert len(figure.data[0].x) == 2
    assert figure.data[0].name == "Measured, not jointly ranked"
    assert len(figure.data[1].x) == 0
    assert any(
        annotation.text == "No FDA-linked target is positively selective on both axes"
        for annotation in figure.layout.annotations
    )
    table = next(
        item for accordion in panel.select(pn.Accordion) for item in accordion
        if isinstance(item, pn.widgets.Tabulator)
        and "availability_detail" in item.value.columns
    ).value
    assert table["availability_detail"].eq(
        "measured on both axes but not positively selective on both"
    ).all()


def test_frozen_scdrs_leader_is_the_default_available_target_population(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    options, leader, target_options = _population_options_and_leader(
        AtlasRelease(directory), species="human", trait="pd", hierarchy="leaf"
    )
    assert options == ["Sox6:A"]
    assert leader == "Sox6:A"
    assert target_options == {"Sox6:A"}


def test_species_comparison_pairs_same_trait_and_population(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    panel = _species_comparison(
        AtlasRelease(directory), trait="pd", hierarchy="leaf", population="Sox6:A"
    )
    tables = [item for item in panel if isinstance(item, pn.widgets.Tabulator)]
    assert len(tables) == 1
    row = tables[0].value.iloc[0]
    assert row["human_effect"] == 0.5
    assert row["mouse_effect"] == 0.4
    assert row["direction_status"] == "same direction"
    assert row["macaque_status"] == "dataset state unavailable"

    target_panel = _species_comparison(
        AtlasRelease(directory), trait="pd", hierarchy="leaf",
        population="Sox6:A", target="HGNC:1",
    )
    target_table = _nested_objects(target_panel, pn.widgets.Tabulator)[0].value.set_index("species")
    assert target_table.loc["human", "within_da_effect"] == 1.2
    assert target_table.loc["macaque", "availability"] == "dataset state unavailable"
    target_tables = _nested_objects(target_panel, pn.widgets.Tabulator)
    assert len(target_tables) == 2
    pair_table = target_tables[1].value
    assert set(pair_table["contrast"]) == {"within_da", "brainwide"}
    assert set(pair_table["direction_status"]) == {"same_positive"}
    assert set(pair_table["magnitude_comparison_status"]) == {
        "within_species_effects_only_no_cross_species_subtraction"
    }
    status, value = _cross_species_evidence_summary(pair_table)
    assert status == "available_source_evidence"
    assert "2 population-matched row(s)" in value


def test_verified_macaque_inputs_do_not_imply_completed_results(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    registry_path = directory / "dataset_registry.parquet"
    registry = pd.read_parquet(registry_path)
    registry["availability_status"] = "inputs_ready_resource_gated"
    registry["rank_role"] = "primary_both_axes"
    registry.to_parquet(registry_path, index=False)
    _refresh_manifest(directory)

    release = AtlasRelease(directory)
    macaque_state = _macaque_dataset_status(release)
    assert macaque_state["status"] == "dataset_state_unavailable"
    assert macaque_state["result_label"] == "dataset state unavailable"

    panel = _species_comparison(
        release, trait="pd", hierarchy="leaf", population="Sox6:A"
    )
    table = next(item for item in panel if isinstance(item, pn.widgets.Tabulator))
    assert table.value.iloc[0]["macaque_status"] == "dataset state unavailable"


def test_macaque_within_da_results_remain_visible_while_brainwide_is_pending(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)

    effect_path = directory / "scdrs_population_effects.parquet"
    effects = pd.read_parquet(effect_path)
    effect_template = effects.iloc[0].to_dict()
    macaque_effects = [
        {
            **effect_template,
            "species": "macaque",
            "trait_id": trait,
            "hierarchy_level": "leaf",
            "population_id": "Sox6:Vcan",
            "analysis_cohort": "kamath_cm068_single_donor",
            "is_primary_cohort": True,
            "effect": 0.25,
            "standard_error": np.nan,
            "ci_low": np.nan,
            "ci_high": np.nan,
            "n_donors": 1,
            "n_studies": 1,
            "n_cells": 100,
            "status": "single_donor_descriptive",
        }
        for trait in AtlasState.param["trait"].objects
    ]
    pd.concat([effects, pd.DataFrame(macaque_effects)], ignore_index=True).to_parquet(
        effect_path, index=False
    )

    target_path = directory / "target_population_selectivity.parquet"
    targets = pd.read_parquet(target_path)
    target_template = targets.iloc[0].to_dict()
    macaque_targets = [
        {
            **target_template,
            "species": "macaque",
            "trait_id": trait,
            "population_id": "Sox6:Vcan",
            "target_id": "HGNC:1",
            "within_da_effect": 0.6,
            "within_da_ci_low": np.nan,
            "within_da_ci_high": np.nan,
            "within_da_percentile": 0.8,
            "within_da_p_value": np.nan,
            "within_da_q_value": np.nan,
            "brainwide_effect": np.nan,
            "brainwide_ci_low": np.nan,
            "brainwide_ci_high": np.nan,
            "brainwide_percentile": np.nan,
            "brainwide_p_value": np.nan,
            "brainwide_q_value": np.nan,
            "dual_selectivity_score": np.nan,
            "dual_selectivity_rank": np.nan,
            "rank_status": "unavailable",
            "focal_n_donors": 1,
        }
        for trait in AtlasState.param["trait"].objects
    ]
    macaque_targets.extend(
        [
            {
                **macaque_targets[0],
                "trait_id": "pd",
                "target_id": "HGNC:0",
                "within_da_effect": np.nan,
                "within_da_percentile": np.nan,
                "rank_status": "ineligible",
            },
            {
                **macaque_targets[0],
                "trait_id": "pd",
                "target_id": "HGNC:2",
                "within_da_effect": 0.9,
                "within_da_percentile": 0.95,
            },
        ]
    )
    pd.concat([targets, pd.DataFrame(macaque_targets)], ignore_index=True).to_parquet(
        target_path, index=False
    )
    _refresh_manifest(directory)

    release = AtlasRelease(directory)
    state = _macaque_dataset_status(release)
    assert state["status"] == "dataset_state_unavailable"
    assert state["result_label"] == "dataset state unavailable"


def test_macaque_results_require_all_traits_and_hierarchies(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    registry_path = directory / "dataset_registry.parquet"
    registry = pd.read_parquet(registry_path)
    registry["availability_status"] = "inputs_ready_resource_gated"
    registry["rank_role"] = "primary_both_axes"
    registry.to_parquet(registry_path, index=False)

    effect_path = directory / "scdrs_population_effects.parquet"
    effect_template = pd.read_parquet(effect_path).iloc[0].to_dict()
    effect_rows = []
    for trait in AtlasState.param["trait"].objects:
        for hierarchy in ("family", "branch", "leaf"):
            effect_rows.append(
                {
                    **effect_template,
                    "species": "macaque",
                    "trait_id": trait,
                    "hierarchy_level": hierarchy,
                    "population_id": f"{hierarchy}:macaque",
                    "is_primary_cohort": True,
                    "status": "estimated",
                }
            )
    pd.concat(
        [pd.read_parquet(effect_path), pd.DataFrame(effect_rows)], ignore_index=True
    ).to_parquet(effect_path, index=False)

    target_path = directory / "target_population_selectivity.parquet"
    target_template = pd.read_parquet(target_path).iloc[0].to_dict()
    target_rows = [
        {
            **target_template,
            "species": "macaque",
            "trait_id": trait,
            "population_id": "leaf:macaque",
            "rank_status": "ranked",
        }
        for trait in AtlasState.param["trait"].objects
    ]
    target_rows[-1]["rank_status"] = "nonpositive_joint_selectivity"
    target_rows[-1]["dual_selectivity_score"] = np.nan
    target_rows[-1]["dual_selectivity_rank"] = pd.NA
    pd.concat(
        [pd.read_parquet(target_path), pd.DataFrame(target_rows)], ignore_index=True
    ).to_parquet(target_path, index=False)
    _refresh_manifest(directory)

    state = _macaque_dataset_status(AtlasRelease(directory))
    assert state["status"] == "dataset_state_unavailable"
    assert state["result_label"] == "dataset state unavailable"

    effects = pd.read_parquet(effect_path)
    effects = effects[
        ~(
            effects["species"].eq("macaque")
            & effects["trait_id"].eq("pd")
            & effects["hierarchy_level"].eq("leaf")
        )
    ]
    effects.to_parquet(effect_path, index=False)
    _refresh_manifest(directory)
    incomplete = _macaque_dataset_status(AtlasRelease(directory))
    assert incomplete["status"] == "dataset_state_unavailable"


def test_invalid_macaque_registry_state_is_not_guessed_as_pending(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    registry_path = directory / "dataset_registry.parquet"
    registry = pd.read_parquet(registry_path)
    registry["rank_role"] = "invalid_role"
    registry.to_parquet(registry_path, index=False)
    _refresh_manifest(directory)

    state = _macaque_dataset_status(AtlasRelease(directory))
    assert state["status"] == "dataset_state_unavailable"
    assert state["result_label"] == "dataset state unavailable"


def test_target_species_comparison_retains_different_selected_populations(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    target_path = directory / "target_population_selectivity.parquet"
    target_rows = pd.read_parquet(target_path)
    mouse = target_rows[target_rows["target_id"].eq("HGNC:1")].iloc[[0]].copy()
    mouse["species"] = "mouse"
    mouse["population_id"] = "Gad2:Ebf2"
    mouse["within_da_effect"] = -0.7
    target_rows = pd.concat([target_rows, mouse], ignore_index=True)
    target_rows.to_parquet(target_path, index=False)

    pair_path = directory / "cross_species_effects.parquet"
    pairs = pd.read_parquet(pair_path)
    pairs["target_population_id"] = "Gad2:Ebf2"
    pairs["direction_status"] = "different_population_not_comparable"
    pairs["mapping_status"] = (
        "same_human_target_but_different_trait_relevant_hmoe_populations"
    )
    pairs.to_parquet(pair_path, index=False)
    _refresh_manifest(directory)

    panel = _species_comparison(
        AtlasRelease(directory), trait="pd", hierarchy="leaf",
        population="Sox6:A", target="HGNC:1",
    )
    tables = _nested_objects(panel, pn.widgets.Tabulator)
    per_species = tables[0].value.set_index("species")
    assert per_species.loc["human", "population_id"] == "Sox6:A"
    assert per_species.loc["mouse", "population_id"] == "Gad2:Ebf2"
    assert per_species.loc["mouse", "within_da_effect"] == -0.7
    pair_table = tables[1].value
    assert set(pair_table["direction_status"]) == {
        "different_population_not_comparable"
    }
    html = "\n".join(item.object for item in panel.select(pn.pane.HTML))
    assert "Different trait-relevant DA populations" in html
    assert "not labelled directionally replicated or discordant" in html

    status, value = _cross_species_evidence_summary(pairs)
    assert status == "warning"
    assert "0 population-matched" in value
    assert "not directionally comparable" in value


def test_cross_species_summary_does_not_count_missing_axes_as_comparable():
    rows = pd.DataFrame(
        {
            "availability_status": ["target_unavailable", "source_unavailable"],
            "mapping_status": [
                "same_human_target_and_shared_hmoe_population",
                "same_human_target_but_different_trait_relevant_hmoe_populations",
            ],
        }
    )

    status, value = _cross_species_evidence_summary(rows)

    assert status == "unavailable"
    assert value == "0 quantitatively comparable row(s); 2 unavailable row(s)"


def test_deployment_uses_the_corrected_integrated_browser_object():
    # The deployed browser object is published in the data repo as human_da_browser.h5ad
    # (the "_slim" name is a local-dev convenience file only and does NOT exist in the data
    # repo). The entrypoint downloads human_da_browser.h5ad and overrides the local-dev config
    # h5ad_path at runtime, so the deployment-relevant invariant is the entrypoint filename.
    # Guard against re-introducing the "_slim" filename, which 404s the download under set -e.
    root = Path(__file__).resolve().parents[1]
    entrypoint = (root / "entrypoint.sh").read_text()
    assert 'filename="human_da_browser.h5ad"' in entrypoint
    assert "human_da_browser_slim.h5ad" not in entrypoint


def test_target_workspace_uses_persisted_dual_selectivity_ranks(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    state = AtlasState()
    panel = _target_workspace(
        AtlasRelease(directory),
        state,
        species="human",
        trait="pd",
        population="Sox6:A",
        target="HGNC:1",
    )
    assert len(panel.select(pn.pane.Plotly)) == 1
    table = next(
        item for accordion in panel.select(pn.Accordion) for item in accordion
        if isinstance(item, pn.widgets.Tabulator)
        and "coupling_estimate" in item.value.columns
    ).value
    assert table["dual_selectivity_rank"].tolist() == [1, 2]
    assert table["coupling_estimate"].tolist() == [-0.8, 0.9]
    assert set(table["coupling_study_support"]) == {
        "Kamath: 8, Siletti: 3"
    }
    assert not table["coupling_affects_rank"].any()
    downloads = panel.select(pn.widgets.FileDownload)
    assert len(downloads) == 1
    assert downloads[0].filename.startswith("dual_selectivity_human_pd_")


def test_target_workspace_retains_unranked_fda_targets_with_explicit_reason(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    path = directory / "target_population_selectivity.parquet"
    frame = pd.read_parquet(path)
    unavailable = frame.iloc[[0]].copy()
    unavailable["target_id"] = "HGNC:3"
    unavailable["rank_status"] = "unavailable"
    unavailable["within_da_status"] = "insufficient_donor_support"
    unavailable["brainwide_status"] = "estimated"
    unavailable["dual_selectivity_rank"] = pd.NA
    for column in (
        "within_da_effect", "within_da_percentile", "brainwide_effect",
        "brainwide_percentile", "dual_selectivity_score",
    ):
        unavailable[column] = np.nan
    pd.concat([frame, unavailable], ignore_index=True).to_parquet(path, index=False)
    _refresh_manifest(directory)

    panel = _target_workspace(
        AtlasRelease(directory), AtlasState(), species="human", trait="pd",
        population="Sox6:A", target="",
    )
    table = next(
        item for accordion in panel.select(pn.Accordion) for item in accordion
        if isinstance(item, pn.widgets.Tabulator)
        and "availability_detail" in item.value.columns
    ).value.set_index("target_id")
    assert set(table.index) == {"HGNC:1", "HGNC:2", "HGNC:3"}
    assert table.loc["HGNC:3", "rank_status"] == "unavailable"
    assert table.loc["HGNC:3", "availability_detail"] == (
        "quantitative axis unavailable: within-DA=insufficient_donor_support; "
        "whole-brain=estimated"
    )
    plot = panel.select(pn.pane.Plotly)[0]
    assert sum(
        len(trace.x) for trace in plot.object.data
        if trace.name in {"Measured, not jointly ranked", "Ranked on both axes"}
    ) == 2


def test_target_map_encodes_precision_support_and_limiting_axis(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    path = directory / "target_population_selectivity.parquet"
    frame = pd.read_parquet(path)
    second = frame["target_id"].eq("HGNC:2")
    frame.loc[second, "within_da_ci_low"] = 0.4
    frame.loc[second, "within_da_ci_high"] = 1.2
    frame.loc[second, "brainwide_ci_low"] = 0.5
    frame.loc[second, "brainwide_ci_high"] = 1.3
    frame.loc[second, "focal_n_donors"] = 3
    frame.to_parquet(path, index=False)
    _refresh_manifest(directory)
    panel = _target_workspace(
        AtlasRelease(directory), AtlasState(), species="human", trait="pd",
        population="Sox6:A", target="",
    )
    plot = panel.select(pn.pane.Plotly)[0]
    marker = plot.object.data[1].marker
    assert list(marker.size) == [16.0, 12.0]
    assert list(marker.opacity) == pytest.approx([0.95, 0.77])
    table = next(
        item for accordion in panel.select(pn.Accordion) for item in accordion
        if isinstance(item, pn.widgets.Tabulator)
        and "joint_interval_width" in item.value.columns
    ).value
    assert table["dual_selectivity_rank"].tolist() == [1, 2]
    assert table.loc[0, "selectivity_class"] == "selective within DA and across brain"
    assert table.loc[0, "limiting_axis"] == "whole brain"
    assert table.loc[0, "joint_interval_width"] == pytest.approx(0.8)
    assert table.loc[1, "joint_interval_width"] == pytest.approx(1.6)


def test_evidence_matrix_keeps_supporting_axes_nonranking(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    pd.DataFrame(
        {
            "release_id": ["r1", "r1"],
            "target_id": ["HGNC:1", "HGNC:2"],
            "action_type": ["AGONIST", "ANTAGONIST"],
        }
    ).to_parquet(directory / "drug_target_edges.parquet", index=False)
    pd.DataFrame(
        {
            "release_id": ["r1", "r1", "r1"],
            "target_id": ["HGNC:1", "HGNC:1", "HGNC:2"],
            "trait_id": ["pd", "pd", "pd"],
            "context_type": ["context_coverage", "approved_indication", "context_coverage"],
            "value": ["not_available", "Parkinson disease", "not_available"],
            "direction": ["unknown", "unknown", "unknown"],
            "direction_known": [False, False, False],
            "status": ["pending", "adjudicated", "pending"],
            "evidence_source": ["coverage", "openfda_label_2026-07-10", "coverage"],
            "entity_type": ["active_moiety", "active_moiety", "active_moiety"],
            "entity_id": ["m1", "m1", "m2"],
            "label_id": ["", "label-1", ""],
            "label_section_name": ["", "indications_and_usage", ""],
            "label_section_source_record_id": ["", "label-section:1", ""],
            "identity_path_json": ["[]", '[{"match_method":"exact_unii"}]', "[]"],
            "polypharmacology_target_ids_json": [
                '["HGNC:1","HGNC:9"]', '["HGNC:1","HGNC:9"]', '["HGNC:2"]'
            ],
            "adjudication_method": ["not_adjudicated", "exact_trait_ontology", "not_adjudicated"],
            "direction_evidence_source": ["", "", ""],
            "source_record_id": ["coverage:1", "adjudication:1", "coverage:2"],
            "affects_dual_selectivity_rank": [False, False, False],
        }
    ).to_parquet(directory / "drug_target_trait_contexts.parquet", index=False)
    _refresh_manifest(directory)
    panel = _evidence_matrix(
        AtlasRelease(directory),
        trait="pd", species="human", population="Sox6:A", target="HGNC:1",
    )
    plot = next(item for item in panel if isinstance(item, pn.pane.Plotly))
    assert any(trace.name == "Quantitative effect" for trace in plot.object.data)
    assert any(
        trace.name == "Independent dataset support" for trace in plot.object.data
    )
    table = _nested_objects(panel, pn.widgets.Tabulator)[0].value
    ranking = table[table["affects_dual_selectivity_rank"]]
    assert set(ranking["evidence_axis"]) == {
        "Within-DA selectivity", "Whole-brain selectivity", "Conservative joint rank"
    }
    supporting = table[~table["affects_dual_selectivity_rank"]]
    assert not supporting["affects_dual_selectivity_rank"].any()
    assert {
        "source_class", "source_icon", "effect", "ci_low", "ci_high",
        "support", "warning", "independent_dataset_support",
    }.issubset(table.columns)
    quality = table[
        table["target_id"].eq("HGNC:1")
        & table["evidence_axis"].eq("Data quality and circularity")
    ]
    assert quality.iloc[0]["status"] == "available"
    assert "target_removed" in quality.iloc[0]["value"]
    vulnerability = table[
        table["target_id"].eq("HGNC:1")
        & table["evidence_axis"].eq("scDRS population vulnerability")
    ]
    assert vulnerability.iloc[0]["status"] == "available"
    assert "5 donors" in vulnerability.iloc[0]["value"]
    assert not vulnerability.iloc[0]["affects_dual_selectivity_rank"]
    coupling = table[
        table["target_id"].eq("HGNC:1")
        & table["evidence_axis"].eq("DA genetic-liability-program coexpression")
    ]
    assert coupling.iloc[0]["status"] == "available_source_evidence"
    assert "leave_target_out" in coupling.iloc[0]["value"]
    assert "Kamath: 8, Siletti: 3" in coupling.iloc[0]["value"]
    indication = table[
        table["target_id"].eq("HGNC:1")
        & table["evidence_axis"].eq("Indication context")
    ]
    assert indication.iloc[0]["status"] == "available"
    pharmacology = table[
        table["target_id"].eq("HGNC:1")
        & table["evidence_axis"].eq("Pharmacology")
    ]
    assert pharmacology.iloc[0]["status"] == "conflicting"
    assert "unadjudicated source conflict" in pharmacology.iloc[0]["value"]
    assert pharmacology.iloc[0]["warning"] == "unadjudicated source conflict"
    assert pharmacology.iloc[0]["independent_dataset_support"]
    activity = table[
        table["target_id"].eq("HGNC:1")
        & table["evidence_axis"].eq("Assay activity")
    ]
    assert activity.iloc[0]["status"] == "available_source_evidence"
    assert "not harmonized across assays" in activity.iloc[0]["value"]

    state = AtlasState()
    interactive = _evidence_matrix(
        AtlasRelease(directory),
        trait="pd", species="human", population="Sox6:A", target="",
        state=state,
    )
    interactive_table = _nested_objects(interactive, pn.widgets.Tabulator)[0]
    interactive_table.selection = [0]
    assert state.target in {"HGNC:1", "HGNC:2"}
    assert state.evidence_axis == "Within-DA selectivity"

    selected = _evidence_matrix(
        AtlasRelease(directory), trait="pd", species="human",
        population="Sox6:A", target="HGNC:1",
        evidence_axis="Causal genetics",
    )
    markdown = [item.object for item in _nested_objects(selected, pn.pane.Markdown)]
    assert any("Supporting evidence only" in value for value in markdown)

    selected_context = _evidence_matrix(
        AtlasRelease(directory), trait="pd", species="human",
        population="Sox6:A", target="HGNC:1",
        evidence_axis="Indication context",
    )
    context_tables = _nested_objects(selected_context, pn.widgets.Tabulator)
    assert len(context_tables) == 2
    provenance = context_tables[0].value
    assert provenance["label_id"].tolist() == ["label-1"]
    assert provenance["label_section_name"].tolist() == ["indications_and_usage"]
    assert provenance["polypharmacology_target_ids_json"].tolist() == [
        '["HGNC:1","HGNC:9"]'
    ]
    assert not provenance["affects_dual_selectivity_rank"].any()


def test_evidence_matrix_table_covers_full_target_denominator_beyond_visual_viewport(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    path = directory / "target_population_selectivity.parquet"
    frame = pd.read_parquet(path)
    additions = []
    for rank in range(3, 23):
        row = frame.iloc[[0]].copy()
        row["target_id"] = f"HGNC:{rank}"
        row["dual_selectivity_rank"] = rank
        row["dual_selectivity_score"] = 0.8 - rank / 100
        if rank == 22:
            row["rank_status"] = "unavailable"
            row["dual_selectivity_rank"] = pd.NA
            row["dual_selectivity_score"] = np.nan
            row["within_da_status"] = "insufficient_donor_support"
            row["within_da_effect"] = np.nan
            row["within_da_ci_low"] = np.nan
            row["within_da_ci_high"] = np.nan
        additions.append(row)
    pd.concat([frame, *additions], ignore_index=True).to_parquet(path, index=False)
    pd.DataFrame(
        {
            "release_id": ["r1"], "target_id": ["HGNC:999"],
            "trait_id": ["other"], "context_type": ["context_coverage"],
            "value": ["not_available"], "direction": ["unknown"],
        }
    ).to_parquet(directory / "drug_target_trait_contexts.parquet", index=False)
    pd.DataFrame(
        {"release_id": ["r1"], "target_id": ["HGNC:999"], "action_type": [""]}
    ).to_parquet(directory / "drug_target_edges.parquet", index=False)
    pd.DataFrame(
        {
            "release_id": ["r1"], "target_id": ["HGNC:999"],
            "clinical_action_status": ["source_only_unadjudicated"],
        }
    ).to_parquet(directory / "drug_target_action_summary.parquet", index=False)
    pd.DataFrame(
        {
            "release_id": ["r1"], "target_id": ["HGNC:999"],
            "activity_availability_status": ["not_reported_by_source"],
        }
    ).to_parquet(directory / "drug_target_activity_evidence.parquet", index=False)
    _refresh_manifest(directory)

    panel = _evidence_matrix(
        AtlasRelease(directory), trait="pd", species="human",
        population="Sox6:A", target="HGNC:22",
    )
    table = _nested_objects(panel, pn.widgets.Tabulator)[0].value
    assert table["target_id"].nunique() == 22
    assert len(table) == 22 * 15
    unavailable_rank = table[
        table["target_id"].eq("HGNC:22")
        & table["evidence_axis"].eq("Conservative joint rank")
    ].iloc[0]
    assert unavailable_rank["status"] == "unavailable"
    assert "insufficient_donor_support" in unavailable_rank["value"]
    plot = next(item for item in panel if isinstance(item, pn.pane.Plotly))
    assert len(plot.object.data[0].y) == 20
    assert "HGNC:22" in set(plot.object.data[0].y)


def test_evidence_matrix_exposes_insufficient_integrated_study_support(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    path = directory / "target_trait_coupling.parquet"
    coupling = pd.read_parquet(path)
    coupling["status"] = "insufficient_study_support"
    coupling[
        ["estimate", "standard_error", "ci_low", "ci_high", "p_value", "q_value"]
    ] = np.nan
    coupling["n_donors"] = 8
    coupling["n_studies"] = 1
    coupling["study_donor_counts_json"] = '{"Kamath":8}'
    coupling["n_strata"] = 1
    coupling["residual_degrees_of_freedom"] = 6
    coupling["stability_status"] = "not_estimable"
    coupling.to_parquet(path, index=False)
    pd.DataFrame(
        {"release_id": ["r1"], "target_id": ["HGNC:1"], "action_type": ["AGONIST"]}
    ).to_parquet(directory / "drug_target_edges.parquet", index=False)
    pd.DataFrame(
        {
            "release_id": ["r1"], "target_id": ["HGNC:1"],
            "trait_id": ["pd"], "context_type": ["context_coverage"],
            "value": ["not_available"], "direction": ["unknown"],
        }
    ).to_parquet(directory / "drug_target_trait_contexts.parquet", index=False)
    _refresh_manifest(directory)

    panel = _evidence_matrix(
        AtlasRelease(directory),
        trait="pd", species="human", population="Sox6:A", target="HGNC:1",
    )
    table = _nested_objects(panel, pn.widgets.Tabulator)[0].value
    row = table[
        table["target_id"].eq("HGNC:1")
        & table["evidence_axis"].eq("DA genetic-liability-program coexpression")
    ].iloc[0]
    assert row["status"] == "unavailable"
    assert "study support Kamath: 8" in row["value"]
    assert row["warning"] == (
        "integrated Kamath and Siletti support threshold not met"
    )


def test_evidence_matrix_rejects_rank_affecting_coupling(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=True)
    pd.DataFrame(
        {"release_id": ["r1"], "target_id": ["HGNC:1"], "action_type": ["AGONIST"]}
    ).to_parquet(directory / "drug_target_edges.parquet", index=False)
    pd.DataFrame(
        {
            "release_id": ["r1"], "target_id": ["HGNC:1"], "trait_id": ["pd"],
            "context_type": ["context_coverage"], "value": ["not_available"],
            "direction": ["unknown"],
        }
    ).to_parquet(directory / "drug_target_trait_contexts.parquet", index=False)
    coupling = pd.read_parquet(directory / "target_trait_coupling.parquet")
    coupling["affects_dual_selectivity_rank"] = True
    coupling.to_parquet(directory / "target_trait_coupling.parquet", index=False)
    _refresh_manifest(directory)
    with pytest.raises(ValueError, match="cannot alter"):
        _evidence_matrix(
            AtlasRelease(directory),
            trait="pd", species="human", population="Sox6:A", target="HGNC:1",
        )


def test_global_search_routes_target_and_drug_entities(tmp_path):
    directory = tmp_path / "release"
    _write_release(directory, complete=False)
    pd.DataFrame(
        {
            "release_id": ["r1", "r1"],
            "entity_type": ["target", "regulatory_product"],
            "entity_id": ["HGNC:1", "product:1"],
            "display_name": ["DRD2", "REQUIP"],
            "search_term": ["DRD2", "NDA020658"],
            "source": ["gene", "application"],
        }
    ).to_parquet(directory / "entity_search.parquet", index=False)
    _refresh_manifest(directory)
    release = AtlasRelease(directory)
    result = release.search_entities("drd2")
    assert result.loc[0, "entity_id"] == "HGNC:1"

    state = AtlasState(target="HGNC:old")
    panel = _search_panel(release, state, "NDA020658")
    table = next(item for item in panel if isinstance(item, pn.widgets.Tabulator))
    table.selection = [0]
    assert state.drug == "product:1"
    assert state.target == ""
    assert state.view == "drug"


def test_shareable_url_state_has_only_one_active_dossier_identity():
    drug_state = AtlasState(
        view="drug", target="HGNC:1", drug="drugsfda:NDA1"
    )
    _normalize_entity_url_state(drug_state)
    assert drug_state.target == ""
    assert drug_state.drug == "drugsfda:NDA1"

    target_state = AtlasState(
        view="target", target="HGNC:1", drug="drugsfda:NDA1"
    )
    _normalize_entity_url_state(target_state)
    assert target_state.target == "HGNC:1"
    assert target_state.drug == ""


def test_linked_drug_transition_preserves_identity_from_target_dossier():
    state = AtlasState(view="target", target="HGNC:1")
    state.param.watch(
        lambda event: _normalize_entity_url_state(state),
        ["view", "target", "drug"],
    )

    _open_drug_dossier(state, "moiety:example")

    assert state.view == "drug"
    assert state.target == ""
    assert state.drug == "moiety:example"


def test_drug_dossier_traverses_product_substance_moiety_and_all_targets(tmp_path):
    directory = tmp_path / "release"
    directory.mkdir()
    (directory / "release_manifest.json").write_text(
        json.dumps({"release_id": "r1", "release_status": "development"})
    )
    pd.DataFrame(
        {
            "product_id": ["drugsfda:p1"], "regulatory_source": ["Drugs@FDA"],
            "application_number": ["NDA1"], "product_number": ["001"],
            "proprietary_name": ["BRAND"], "nonproprietary_name": ["GENERIC"],
            "ingredient_text": ["INGREDIENT"], "strength": ["1MG"],
            "dosage_form": ["TABLET"], "route": ["ORAL"],
            "marketing_status": ["Prescription"], "licensure_status": ["approved"],
            "revoked": [False],
        }
    ).to_parquet(directory / "regulatory_products.parquet", index=False)
    pd.DataFrame(
        {"product_id": ["drugsfda:p1"], "substance_id": ["regsub:s1"]}
    ).to_parquet(directory / "product_ingredients.parquet", index=False)
    pd.DataFrame(
        {
            "substance_id": ["regsub:s1"], "preferred_name": ["INGREDIENT"],
            "identity_status": ["resolved"], "matched_gsrs_identity_id": ["gsrs:g1"],
        }
    ).to_parquet(directory / "regulatory_substances.parquet", index=False)
    pd.DataFrame(
        {"substance_id": ["regsub:s1"], "moiety_id": ["gsrs:m1"]}
    ).to_parquet(directory / "substance_active_moiety_edges.parquet", index=False)
    pd.DataFrame(
        {
            "moiety_id": ["gsrs:m1"], "preferred_name": ["MOIETY"],
            "resolution_class": ["explicit"], "unii": ["UNII1"],
        }
    ).to_parquet(directory / "active_moieties.parquet", index=False)
    shared = {
        "target_id": ["HGNC:1"], "human_gene": ["DRD2"], "action_type": ["AGONIST"],
        "evidence_tier": ["T1"], "evidence_kind": ["direct_mechanism"],
        "target_scope": ["single_protein"], "source_target_name": ["D2 receptor"],
        "evidence_source": ["DB:v1"], "confidence": ["high"],
        "source_record_id": ["edge1"],
    }
    pd.DataFrame({**shared, "moiety_id": ["gsrs:m1"], "substance_id": ["regsub:s1"]}).to_parquet(
        directory / "drug_target_edges.parquet", index=False
    )
    pd.DataFrame({**shared, "substance_id": ["regsub:s1"]}).to_parquet(
        directory / "regulatory_substance_target_evidence.parquet", index=False
    )
    pd.DataFrame(
        {
            "entity_type": ["active_moiety", "regulatory_substance"],
            "entity_id": ["gsrs:m1", "regsub:s1"],
            "target_id": ["HGNC:1", "HGNC:1"],
            "action_consensus": [
                "conflicting_activation_and_inhibition",
                "conflicting_activation_and_inhibition",
            ],
            "conflict_evidence_status": [
                "independent_source_family_conflict",
                "independent_source_family_conflict",
            ],
            "exact_action_coverage": [
                "complete_directional_exact", "complete_directional_exact",
            ],
            "clinical_action_status": [
                "source_conflict_unadjudicated", "source_conflict_unadjudicated",
            ],
            "activation_actions_json": ['["AGONIST"]', '["AGONIST"]'],
            "inhibition_actions_json": ['["ANTAGONIST"]', '["ANTAGONIST"]'],
            "ambiguous_actions_json": ["[]", "[]"],
            "activation_source_families_json": ['["Source A"]', '["Source A"]'],
            "inhibition_source_families_json": ['["Source B"]', '["Source B"]'],
            "affects_dual_selectivity_rank": [False, False],
        }
    ).to_parquet(directory / "drug_target_action_summary.parquet", index=False)
    pd.DataFrame(
        {
            "entity_type": ["active_moiety", "regulatory_substance"],
            "entity_id": ["gsrs:m1", "regsub:s1"],
            "preferred_name": ["MOIETY", "INGREDIENT"],
            "target_coverage_status": ["resolved", "resolved"],
            "n_targets": [1, 1],
            "n_targets_activation_only": [0, 0],
            "n_targets_inhibition_only": [0, 0],
            "n_targets_conflicting": [1, 1],
            "n_targets_broad_scope_only": [0, 0],
            "n_targets_direction_unavailable": [0, 0],
            "polypharmacology_status": [
                "target_action_conflict_present", "target_action_conflict_present",
            ],
            "benefit_liability_status": [
                "not_interpretable_without_trait_direction_and_complete_portfolio",
                "not_interpretable_without_trait_direction_and_complete_portfolio",
            ],
            "affects_dual_selectivity_rank": [False, False],
        }
    ).to_parquet(directory / "drug_polypharmacology_summary.parquet", index=False)
    pd.DataFrame(
        {
            "entity_type": ["active_moiety", "regulatory_substance"],
            "entity_id": ["gsrs:m1", "regsub:s1"],
            "human_gene": ["DRD2", "DRD2"],
            "target_id": ["HGNC:1", "HGNC:1"],
            "activity_endpoint_type": ["Ki", "Ki"],
            "activity_relation": ["=", "="],
            "reported_activity_value": ["8.1", "8.1"],
            "reported_unit": ["", ""],
            "activity_availability_status": ["source_reported", "source_reported"],
            "activity_scale": [
                "source_reported_unitless", "source_reported_unitless",
            ],
            "comparability_status": [
                "not_harmonized_across_assays", "not_harmonized_across_assays",
            ],
            "activity_source": ["DrugCentral", "DrugCentral"],
            "activity_source_url": ["", ""],
            "target_organism": ["Homo sapiens", "Homo sapiens"],
            "activity_comment": ["binding assay", "binding assay"],
            "source_record_id": ["edge1", "edge1"],
            "affects_dual_selectivity_rank": [False, False],
        }
    ).to_parquet(directory / "drug_target_activity_evidence.parquet", index=False)
    pd.DataFrame(
        {
            "target_id": ["HGNC:1"], "trait_id": ["pd"],
            "source": ["Open Targets Genetics"], "locus_id": ["locus1"],
            "evidence_type": ["colocalization"],
        }
    ).to_parquet(directory / "causal_genetics_evidence.parquet", index=False)
    pd.DataFrame(
        {
            "target_id": ["HGNC:1"], "trait_id": ["pd"],
            "source_species": ["human"], "target_species": ["mouse"],
            "contrast": ["within_da"], "effect": [1.0],
        }
    ).to_parquet(directory / "cross_species_effects.parquet", index=False)
    pd.DataFrame(
        {
            "target_id": ["HGNC:1"], "trait_id": ["pd"], "species": ["human"],
            "population_id": ["Sox6:A"], "method": ["leave_target_out"],
            "analysis_partition": ["human_integrated_control"],
            "analysis_role": ["primary"],
            "is_primary_method": [True], "estimate": [0.4], "q_value": [0.03],
            "n_donors": [11], "circularity_status": ["target_removed"],
            "stability_status": ["stable_sign"], "status": ["estimated"],
            "affects_dual_selectivity_rank": [False],
        }
    ).to_parquet(directory / "target_trait_coupling.parquet", index=False)
    pd.DataFrame(
        {
            "entity_type": ["active_moiety", "regulatory_substance"],
            "entity_id": ["gsrs:m1", "regsub:s1"],
            "target_id": ["HGNC:1", "HGNC:1"],
            "trait_id": ["pd", "pd"],
            "context_type": [
                "structured_indication_jurisdiction_unresolved",
                "structured_indication_jurisdiction_unresolved",
            ],
            "value": ["Parkinson disease", "Parkinson disease"],
            "status": [
                "available_supporting_jurisdiction_unresolved",
                "available_supporting_jurisdiction_unresolved",
            ],
            "direction": ["unknown", "unknown"],
            "direction_known": [False, False],
            "evidence_source": ["DrugCentral snapshot", "DrugCentral snapshot"],
            "adjudication_method": ["curated concept", "curated concept"],
            "identity_path_json": ['[{"id":1}]', '[{"id":1}]'],
            "polypharmacology_target_ids_json": ['["HGNC:1"]', '["HGNC:1"]'],
            "label_id": ["", ""],
            "label_section_name": ["", ""],
            "label_section_source_record_id": ["", ""],
            "source_record_id": ["context:m1", "context:s1"],
            "affects_dual_selectivity_rank": [False, False],
        }
    ).to_parquet(directory / "drug_target_trait_contexts.parquet", index=False)
    dossier = _drug_dossier(AtlasRelease(directory), "drugsfda:p1")
    dossier_html = "\n".join(
        item.object for item in dossier.select(pn.pane.HTML)
    )
    assert 'aria-label="Evidence chain"' in dossier_html
    assert "Regulatory products" in dossier_html
    assert "Complete target portfolio" in dossier_html
    assert "CNS, safety, and labels" in dossier_html
    tables = [item for item in dossier if isinstance(item, pn.widgets.Tabulator)]
    assert len(tables) == 6
    portfolio_table = tables[1].value
    assert set(portfolio_table["n_targets_conflicting"]) == {1}
    assert not portfolio_table["affects_dual_selectivity_rank"].any()
    target_table = tables[2].value
    assert set(target_table["evidence_route"]) == {
        "explicit active moiety", "exact regulatory substance"
    }
    assert set(target_table["human_gene"]) == {"DRD2"}
    assert set(target_table["clinical_action_status"]) == {
        "source_conflict_unadjudicated"
    }
    activity_table = tables[3].value
    assert set(activity_table["reported_activity_value"]) == {"8.1"}
    assert set(activity_table["comparability_status"]) == {
        "not_harmonized_across_assays"
    }
    assert not activity_table["affects_dual_selectivity_rank"].any()
    context_table = tables[4].value
    assert "target_id" not in context_table
    assert set(context_table["entity_type"]) == {
        "active_moiety", "regulatory_substance"
    }
    assert set(context_table["polypharmacology_target_ids_json"]) == {'["HGNC:1"]'}
    assert not context_table["selected_trait"].any()
    assert not context_table["affects_dual_selectivity_rank"].any()

    drug_state = AtlasState(drug="drugsfda:p1", view="drug")
    interactive_dossier = _drug_dossier(
        AtlasRelease(directory), "drugsfda:p1", drug_state
    )
    interactive_tables = [
        item for item in interactive_dossier if isinstance(item, pn.widgets.Tabulator)
    ]
    assert interactive_tables[4].value["selected_trait"].all()
    interactive_tables[2].selection = [0]
    assert drug_state.target == "HGNC:1"
    assert drug_state.view == "target"

    state = AtlasState(target="HGNC:1")
    target_dossier = _target_dossier(
        AtlasRelease(directory), state, target="HGNC:1", trait="pd", species="human"
    )
    target_html = "\n".join(
        item.object for item in target_dossier.select(pn.pane.HTML)
    )
    assert 'aria-label="Evidence chain"' in target_html
    assert "Target and actions" in target_html
    assert "Two selectivity axes" in target_html
    assert "Independent support" in target_html
    target_tables = _nested_objects(target_dossier, pn.widgets.Tabulator)
    assert len(target_tables) == 8
    assert set(target_tables[0].value["evidence_route"]) == {
        "explicit active moiety", "exact regulatory substance"
    }
    assert set(target_tables[0].value["clinical_action_status"]) == {
        "source_conflict_unadjudicated"
    }
    assert target_tables[1].value["reported_activity_value"].tolist() == ["8.1", "8.1"]
    assert target_tables[3].value["method"].tolist() == ["leave_target_out"]
    assert not target_tables[3].value["affects_dual_selectivity_rank"].any()
    assert target_tables[5].value["evidence_type"].tolist() == ["colocalization"]
    assert target_tables[6].value["target_species"].tolist() == ["mouse"]
    target_tables[0].selection = [0]
    assert state.drug in {"gsrs:m1", "regsub:s1"}
    assert state.view == "drug"
    state.view = "target"
    target_tables[7].selection = [0]
    assert state.drug == "drugsfda:p1"
    assert state.view == "drug"


def test_materialized_medical_air_product_opens_with_zero_targets():
    release_dir = (
        Path(__file__).resolve().parents[2]
        / "fda_atlas_v2/release/development"
    )
    dossier = _drug_dossier(
        AtlasRelease(release_dir), "drugsfda:NDA221337:001"
    )
    tables = _nested_objects(dossier, pn.widgets.Tabulator)
    assert len(tables) == 7
    product_table = next(
        table.value for table in tables if "product_id" in table.value.columns
    )
    assert product_table["product_id"].tolist() == ["drugsfda:NDA221337:001"]
    assert product_table["resolution_status"].tolist() == ["no_ingredient_in_source"]
    assert all(
        table.value.empty
        for table in tables
        if "product_id" not in table.value.columns
    )
    notices = [
        str(item.object) for item in dossier if isinstance(item, pn.pane.HTML)
    ]
    assert any("No resolved conventional target portfolio" in text for text in notices)
    assert any("no_ingredient_in_source" in text for text in notices)


def test_materialized_requip_dossier_exposes_pd_context_at_drug_grain():
    release_dir = (
        Path(__file__).resolve().parents[2]
        / "fda_atlas_v2/release/development"
    )
    product_id = "drugsfda:NDA020658:001"
    dossier = _drug_dossier(
        AtlasRelease(release_dir),
        product_id,
        AtlasState(trait="pd", view="drug", drug=product_id),
    )
    context_tables = [
        item.value for item in dossier
        if isinstance(item, pn.widgets.Tabulator) and "context_type" in item.value
    ]
    assert len(context_tables) == 1
    contexts = context_tables[0]
    assert len(contexts) == 6
    assert "target_id" not in contexts
    assert set(contexts["trait_id"]) == {"pd", "all_traits"}
    assert contexts["trait_id"].eq("pd").sum() == 2
    assert contexts["trait_id"].eq("all_traits").sum() == 4
    assert contexts["selected_trait"].all()
    assert set(contexts["status"]) == {
        "available_supporting_jurisdiction_unresolved",
        "available_curated_bbb_classification",
        "available_measured_logbb",
    }
    portfolios = {
        tuple(json.loads(value))
        for value in contexts["polypharmacology_target_ids_json"]
    }
    assert len(portfolios) == 1
    assert len(next(iter(portfolios))) == 13
    assert not contexts["affects_dual_selectivity_rank"].any()


def test_materialized_causal_genetics_is_visible_and_rank_inert():
    release_dir = (
        Path(__file__).resolve().parents[2]
        / "fda_atlas_v2/release/development"
    )
    dossier = _target_dossier(
        AtlasRelease(release_dir), AtlasState(target="HGNC:9408"),
        target="HGNC:9408", trait="scz", species="human",
    )
    tables = _nested_objects(dossier, pn.widgets.Tabulator)
    genetics = tables[5].value
    assert len(genetics) == 148
    assert set(genetics["effect_direction"]) == {"not_interpreted"}
    assert set(genetics["evidence_type"]).issubset(
        {"locus_to_gene", "colocalisation_eqtl", "colocalisation_sqtl",
         "colocalisation_tuqtl", "colocalisation_pqtl", "colocalisation_sceqtl"}
    )
    assert "source_release" in genetics


def test_materialized_human_scdrs_has_ten_integrated_trait_analyses():
    release_dir = (
        Path(__file__).resolve().parents[2]
        / "fda_atlas_v2/release/development"
    )
    expected_traits = {
        "adhd", "anxiety_any", "bipolar", "chronic_pain", "mdd",
        "nicotine_dep", "ocd", "oud", "pd", "scz",
    }

    effects = pd.read_parquet(release_dir / "scdrs_population_effects.parquet")
    human_effects = effects.loc[
        effects["species"].eq("human")
        & effects["is_primary_cohort"].fillna(False)
    ]
    assert set(human_effects["trait_id"]) == expected_traits
    assert set(human_effects["analysis_cohort"]) == {"control_all"}

    donors = pd.read_parquet(release_dir / "scdrs_donor_population_means.parquet")
    human_donors = donors.loc[
        donors["species"].eq("human")
        & donors["is_primary_cohort"].fillna(False)
    ]
    assert set(human_donors["trait_id"]) == expected_traits
    assert set(human_donors["analysis_cohort"]) == {"control_all"}
    donor_support = human_donors.groupby(["trait_id", "study"])["donor_id"].nunique()
    assert set(donor_support.index.get_level_values("study")) == {"Kamath", "Siletti"}
    for trait in expected_traits:
        assert donor_support.loc[(trait, "Kamath")] == 8
        assert donor_support.loc[(trait, "Siletti")] == 3


def test_methods_explain_integrated_human_scdrs_calibration():
    source = Path(
        Path(__file__).resolve().parents[1]
        / "app/exploreseq/pages/atlas.py"
    ).read_text()
    assert "For each of the ten human traits" in source
    assert "Kamath controls and Siletti controls receive separate score calibration" in source
    assert "one integrated primary estimate" in source
    assert "Integrated latent values do not supply quantitative " in source
    assert "expression; only an explicitly verified raw-count matrix" in source
    assert "never defined by TH, VGLUT2, or another" in source
    assert "source taxonomy, cell-identity provenance" in source


def test_drug_dossier_keeps_label_text_at_drug_grain(tmp_path):
    directory = tmp_path / "release"
    directory.mkdir()
    (directory / "release_manifest.json").write_text(
        json.dumps({"release_id": "r1", "release_status": "development"})
    )
    pd.DataFrame(
        {
            "product_id": ["drugsfda:p1"], "regulatory_source": ["Drugs@FDA"],
            "application_number": ["NDA1"], "product_number": ["001"],
            "proprietary_name": ["BRAND"], "nonproprietary_name": ["GENERIC"],
            "ingredient_text": ["INGREDIENT"], "strength": ["1 MG"],
            "dosage_form": ["TABLET"], "route": ["ORAL"],
            "marketing_status": ["Prescription"], "licensure_status": ["approved"],
            "revoked": [False],
        }
    ).to_parquet(directory / "regulatory_products.parquet", index=False)
    pd.DataFrame(
        {"product_id": ["drugsfda:p1"], "substance_id": ["regsub:s1"]}
    ).to_parquet(directory / "product_ingredients.parquet", index=False)
    pd.DataFrame(
        {
            "substance_id": ["regsub:s1"], "preferred_name": ["INGREDIENT"],
            "identity_status": ["resolved"], "matched_gsrs_identity_id": ["g1"],
        }
    ).to_parquet(directory / "regulatory_substances.parquet", index=False)
    pd.DataFrame(
        {"substance_id": ["regsub:s1"], "moiety_id": ["moiety:m1"]}
    ).to_parquet(directory / "substance_active_moiety_edges.parquet", index=False)
    pd.DataFrame(
        {
            "moiety_id": ["moiety:m1"], "preferred_name": ["INGREDIENT"],
            "resolution_class": ["explicit"], "unii": ["UNII1"],
        }
    ).to_parquet(directory / "active_moieties.parquet", index=False)
    pd.DataFrame(
        {"moiety_id": pd.Series(dtype="string"), "target_id": pd.Series(dtype="string")}
    ).to_parquet(
        directory / "drug_target_edges.parquet", index=False
    )
    pd.DataFrame(
        {"substance_id": pd.Series(dtype="string"), "target_id": pd.Series(dtype="string")}
    ).to_parquet(
        directory / "regulatory_substance_target_evidence.parquet", index=False
    )
    pd.DataFrame(
        {
            "label_id": ["label1"], "set_id": ["set1"], "label_version": ["1"],
            "effective_time": ["20260101"], "source_release": ["openFDA"],
            "source_partition": ["part1"], "application_number_json": ['["NDA1"]'],
            "brand_name_json": ['["BRAND"]'], "generic_name_json": ['["GENERIC"]'],
            "route_json": ['["ORAL"]'],
        }
    ).to_parquet(directory / "regulatory_labels.parquet", index=False)
    pd.DataFrame(
        {
            "label_id": ["label1"], "entity_type": ["regulatory_product"],
            "entity_id": ["drugsfda:p1"],
        }
    ).to_parquet(directory / "regulatory_label_entity_edges.parquet", index=False)
    pd.DataFrame(
        {
            "label_id": ["label1"], "section_category": ["safety_or_use_constraint"],
            "section_name": ["boxed_warning"], "section_index": [1],
            "section_text": ["Drug-level warning text"],
            "trait_adjudication_status": ["not_adjudicated"],
            "evidence_source": ["openFDA"],
        }
    ).to_parquet(directory / "regulatory_label_sections.parquet", index=False)
    dossier = _drug_dossier(AtlasRelease(directory), "drugsfda:p1")
    tables = [item for item in dossier if isinstance(item, pn.widgets.Tabulator)]
    assert len(tables) == 7
    assert tables[-1].value["section_text"].tolist() == ["Drug-level warning text"]
    assert "target_id" not in tables[-1].value
