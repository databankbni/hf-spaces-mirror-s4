import sys
from pathlib import Path

import panel as pn
import pandas as pd


APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

import exploreseq.htabs.fda_atlas as fda_atlas
from exploreseq.htabs.fda_atlas import (
    TRAITS,
    _disease_landscape_figure,
    build_fda_atlas_tab,
)
from exploreseq.pages.shared_nav import build_nav


def test_fda_atlas_is_an_explorer_tab_not_a_separate_navigation_page():
    nav = build_nav("Explorer").object
    source = (APP / "exploreseq/layout.py").read_text()
    app_source = (APP / "app.py").read_text()
    assert 'href="/atlas"' not in nav
    assert '("FDA Drug Target Atlas"' in source
    assert "Legacy FDA atlas" not in source
    assert "build_nav" not in app_source


def test_missing_v2_release_has_a_bounded_tab_empty_state(tmp_path, monkeypatch):
    monkeypatch.setattr(fda_atlas, "_release_dir", lambda cfg=None: None)
    panel = build_fda_atlas_tab(None)
    assert isinstance(panel, pn.Column)
    markdown = "\n".join(item.object for item in panel.select(pn.pane.Markdown))
    assert "FDA-scDRS atlas data are unavailable" in markdown
    assert "FDA_ATLAS_V2_DIR" in markdown


def test_integrated_tab_declares_shared_umap_and_drug_portfolio_controls():
    source = (APP / "exploreseq/htabs/fda_atlas.py").read_text()
    assert 'w["color_mode"].value = "scDRS"' in source
    assert 'w["color_mode"].value = "Gene"' in source
    assert "FDA active moiety" in source
    assert "complete resolved target portfolio" in source
    assert "synthetic drug-expression score" in source


def test_integrated_tab_fails_closed_when_manifest_validated_tables_are_missing(
    tmp_path, monkeypatch
):
    pd.DataFrame({
        "release_id": ["development"], "species": ["human"]
    }).to_parquet(tmp_path / "target_population_selectivity.parquet", index=False)
    monkeypatch.setattr(fda_atlas, "_release_dir", lambda cfg=None: tmp_path)
    panel = build_fda_atlas_tab(None)
    html = "\n".join(item.object for item in panel.select(pn.pane.HTML))
    assert "failed closed" in html
    assert "scdrs_population_effects" in html


def test_disease_landscape_is_a_complete_ten_trait_clickable_heatmap():
    rows = []
    for population_index, population in enumerate(("Sox6", "Calb1", "Gad2")):
        for trait_index, trait in enumerate(TRAITS):
            effect = (population_index - 1) * 0.2 + trait_index * 0.01
            rows.append({
                "species": "human",
                "hierarchy_level": "family",
                "analysis_role": "primary",
                "is_primary_cohort": True,
                "population_id": population,
                "trait_id": trait,
                "effect": effect,
                "ci_low": effect - 0.1,
                "ci_high": effect + 0.1,
                "n_donors": 10,
                "n_cells": 1000,
            })
    figure = _disease_landscape_figure(
        pd.DataFrame(rows), "human", "family", "pd", "Sox6"
    )
    assert figure.data[0].type == "heatmap"
    assert len(figure.data[0].x) == 10
    assert len(figure.data[0].y) == 3
    assert list(figure.data[1].customdata[0]) == ["pd", "Sox6"]


def test_fda_tab_has_focused_internal_views_not_separate_pages():
    source = (APP / "exploreseq/htabs/fda_atlas.py").read_text()
    for label in ("Discover", "Evidence", "Compare", "Drugs"):
        assert f'"{label}"' in source
    assert '"Methods"' not in source
    assert "Vulnerable DA population" in source
    assert "Supporting T3–T5 pharmacology and exact source rows" in source
    assert "Target evidence matrix" not in source
