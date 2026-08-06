import inspect
import sys

import pytest
from pathlib import Path

import numpy as np
import pandas as pd


APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

from exploreseq.htabs import fda_atlas_analysis as analysis
from exploreseq.htabs import fda_atlas_redesign as redesign
from exploreseq.htabs.fda_atlas_redesign import (
    _candidate_card_html,
    _candidate_table_df,
    _has_brainwide,
    _ranked_candidates,
    _tiered_landscape,
    _within_da_landscape,
)


def test_labeled_subtype_options_use_leaf_populations_for_current_trait():
    selectivity = pd.DataFrame({
        "species": ["human", "human", "human"],
        "population_id": ["Sox6", "Sox6:Tafa1", "Sox6:Vcan"],
    })
    effects = pd.DataFrame({
        "species": ["human", "human", "human"],
        "trait_id": ["pd", "pd", "scz"],
        "hierarchy_level": ["leaf", "leaf", "leaf"],
        "population_id": ["Sox6:Tafa1", "Sox6:Vcan", "Gad2:Pvalb"],
        "analysis_role": ["primary", "primary", "primary"],
        "is_primary_cohort": [True, True, True],
        "effect": [0.2, 0.8, 2.0],
    })

    options = analysis.labeled_focus_populations(
        species="human", selectivity=selectivity, effects=effects,
        hierarchy="leaf", trait="pd")

    assert list(options) == ["Sox6:Vcan", "Sox6:Tafa1"]
    assert options["Sox6:Vcan"]["populations"] == ["Sox6:Vcan"]
    assert "Sox6" not in options


def test_anxa1_family_never_falls_back_to_constituent_leaf_selectivity():
    selectivity = pd.DataFrame({
        "species": ["human", "human"],
        "population_id": ["Sox6:Tafa1", "Sox6:Vcan"],
    })
    effects = pd.DataFrame({
        "species": ["human", "human", "human"],
        "trait_id": ["pd", "pd", "pd"],
        "hierarchy_level": ["family", "leaf", "leaf"],
        "population_id": ["Sox6", "Sox6:Tafa1", "Sox6:Vcan"],
        "analysis_role": ["primary", "primary", "primary"],
        "is_primary_cohort": [True, True, True],
        "effect": [0.1, 0.3, 0.4],
    })

    options = analysis.labeled_focus_populations(
        species="human", selectivity=selectivity, effects=effects,
        hierarchy="family", trait="pd")

    assert options["Anxa1"]["populations"] == ["Anxa1"]
    assert not options["Anxa1"]["selectivity_available"]


def test_brainwide_is_available_only_for_estimated_numeric_results():
    pending = pd.DataFrame({
        "brainwide_status": ["pending", "not_evaluated"],
        "brainwide_effect": [np.nan, np.nan],
    })
    estimated = pd.DataFrame({
        "brainwide_status": ["pending", "estimated"],
        "brainwide_effect": [np.nan, 0.4],
    })

    assert not _has_brainwide(pending)
    assert _has_brainwide(estimated)


def test_within_da_plot_keeps_single_donor_descriptive_estimates():
    block = pd.DataFrame({
        "human_gene": ["A", "B", "C"],
        "within_da_effect": [0.5, -0.2, np.nan],
        "estimable": [False, False, False],
    })

    figure = _within_da_landscape(block, "Sox6:Arhgap28")

    assert list(figure.data[0].customdata) == ["A", "B"]
    assert "brain" not in figure.layout.xaxis.title.text.lower()


def test_dual_axis_landscape_labels_exactly_five_ranked_targets_with_arrows():
    genes = [f"GENE{i}" for i in range(7)]
    block = pd.DataFrame({
        "human_gene": genes,
        "estimable": [True] * 7,
        "within_da_effect": [0.50, 0.53, 0.56, 0.59, 0.62, 0.65, 0.68],
        "brainwide_effect": [0.40, 0.43, 0.46, 0.49, 0.52, 0.55, 0.58],
        "tier": ["dual"] * 7,
        "is_dual": [True] * 7,
        "dual_selectivity_rank": [7, 6, 5, 4, 3, 2, 1],
    })

    figure = _tiered_landscape(block, "Sox6")

    assert len(figure.layout.annotations) == 5
    assert all(annotation.showarrow for annotation in figure.layout.annotations)
    assert {
        annotation.text.replace("<b>", "").replace("</b>", "")
        for annotation in figure.layout.annotations
    } == {"GENE2", "GENE3", "GENE4", "GENE5", "GENE6"}


def test_disease_and_shortlist_candidate_helper_has_one_membership_rule():
    block = pd.DataFrame({
        "population_id": ["Anxa1"] * 4,
        "human_gene": ["SELECTIVE", "BORDERLINE", "QUANTITATIVE", "BROAD"],
        "within_selective": [True, False, True, False],
        "tier": ["selective", "borderline", "selective", "broad"],
        "within_da_effect": [0.9, 0.7, 0.5, 0.2],
        "within_da_q_fda": [0.01, 0.08, 0.02, 0.8],
    })

    ranked = _ranked_candidates(block, "fda_fdr")

    assert ranked["human_gene"].tolist() == ["SELECTIVE", "BORDERLINE", "QUANTITATIVE"]
    assert ranked["population_id"].tolist() == ["Anxa1"] * 3


def test_candidate_table_exposes_raw_evidence_without_readiness_score():
    table = _candidate_table_df([{
        "gene": "RYR3",
        "moiety": "M1",
        "pop": "Anxa1",
        "within": 0.42,
        "score": 0.91,
        "wq": 0.03,
        "veff": 0.2,
        "brain": 0.7,
        "brain_score": 0.82,
        "joint_score": 0.82,
        "mech": ("inhibitor", "inh"),
        "drug": "example drug",
        "dev_label": "Phase 2 · active",
        "cns_label": "BBB+ penetrant",
        "genetics": True,
        "conserved": False,
        "is_dual": True,
    }])

    assert "Ready" not in table.columns
    assert table.loc[0, "Enrichment"] == 0.42
    assert table.loc[0, "DA pct"] == 91.0
    assert table.loc[0, "Brain pct"] == 82.0
    assert table.loc[0, "Joint pct"] == 82.0
    assert table.loc[0, "FDA q"] == 0.03
    assert table.loc[0, "Drug"] == "Example Drug"


def test_candidate_card_handles_missing_brainwide_and_q_evidence():
    html = _candidate_card_html(
        {
            "gene": "RYR3",
            "pop": "Anxa1",
            "within": 0.42,
            "score": 0.91,
            "brain": None,
            "brain_score": None,
            "joint_score": None,
            "wq": None,
            "drug": "example drug",
            "mech": ("inhibitor", "inh"),
        },
        1,
        "Within DA",
    )

    assert html.count('class="fda-rd-rdetail"') == 1
    assert "brain-wide</span> not estimated" in html
    assert "FDA-family q</span> not estimated" in html


def test_shortlist_uses_independent_filters_and_all_direct_primary_drugs():
    source = inspect.getsource(redesign.build_fda_atlas_tab)

    assert "No author-weighted readiness" in source
    assert '"BBB penetrant"' in source
    assert '"Known action"' in source
    assert '"Active clinical trial"' in source
    assert '"FDA approved for selected disease"' in source
    assert 'mids = sorted(g2mids.get(base["gene"], set())) or [None]' in source
    assert "reordered by readiness" not in source
    assert "short_heat" not in source
    assert "cards_pane" in source
    assert '"Both axes"' in source
    assert '"Within DA"' in source
    assert '"Brain-wide"' in source


def test_primary_enrichment_gates_on_detection_difference_but_not_ci_or_donors():
    selectivity = pd.DataFrame({
        "species": ["human"],
        "trait_id": ["pd"],
        "population_id": ["Anxa1"],
        "human_gene": ["AGTR1"],
        "target_id": ["ENSG1"],
        "within_da_status": ["estimated"],
        "within_da_effect": [1.2],
        "within_da_ci_low": [-0.1],
        "within_da_ci_high": [2.5],
        "within_da_p_value": [0.01],
        "within_da_q_value": [0.01],
        "within_da_n_common_donors": [3],
        "within_da_detection_difference": [0.01],
        "within_da_focal_detection": [0.2],
        "brainwide_status": ["not_evaluated"],
        "brainwide_effect": [np.nan],
        "brainwide_p_value": [np.nan],
        "brainwide_q_value": [np.nan],
    })

    block = analysis.context_slice(
        selectivity, species="human", trait="pd", population="Anxa1")

    # POLICY CHANGE (user directive): detection prevalence IS a membership gate.
    # A drug binds its target wherever the protein is, so a level difference in a
    # gene the comparator also expresses (here detdiff 0.01) is not a
    # pharmacological access window. This also makes the app reproduce the
    # manuscript, which has always counted selective targets with this rule.
    assert not bool(block.iloc[0]["within_selective"])
    assert bool(block.iloc[0]["within_graded"]), "excluded, but kept as its own tier"
    assert block.iloc[0]["tier"] == "graded"
    # CI width and donor count remain ANNOTATIONS, not gates -- unchanged.
    assert bool(block.iloc[0]["limited_donor_support"])
    assert not bool(block.iloc[0]["within_ci_sig"])


def test_branch_populations_are_excluded_from_active_analysis():
    frame = pd.DataFrame({
        "species": ["human", "human", "human", "human", "mouse"],
        "population_id": [
            "Sox6", "Sox6:Tafa1", "Sox6/Gad2", "Sox6_nonAnxa", "Anxa1",
        ],
        "hierarchy_level": ["family", "leaf", "branch", "family", "family"],
    })

    observed = analysis.exclude_branch_populations(frame)

    assert observed["population_id"].tolist() == ["Sox6", "Sox6:Tafa1", "Anxa1"]


def test_multi_subtype_target_finder_combines_exact_rows_without_pooling():
    rows = []
    for population, gene, effect, p_value in (
        ("Sox6:Tafa1", "SHARED", 1.0, 0.001),
        ("Sox6:Vcan", "SHARED", 0.4, 0.002),
        ("Sox6:Tafa1", "TAFA1_ONLY", 0.8, 0.003),
        ("Sox6:Vcan", "TAFA1_ONLY", -0.2, 0.8),
    ):
        rows.append({
            "species": "human",
            "trait_id": "pd",
            "population_id": population,
            "human_gene": gene,
            "target_id": f"ENSG_{gene}",
            "within_da_status": "estimated",
            "within_da_effect": effect,
            "within_da_ci_low": effect - 0.1,
            "within_da_ci_high": effect + 0.1,
            "within_da_p_value": p_value,
            "within_da_q_value": p_value,
            "within_da_n_common_donors": 3,
            "within_da_detection_difference": 0.25,  # clears the membership gate; this
            # test is about combining subtypes, not about detection prevalence
            "within_da_focal_detection": 0.2,
            "brainwide_status": "not_evaluated",
            "brainwide_effect": np.nan,
            "brainwide_p_value": np.nan,
            "brainwide_q_value": np.nan,
        })
    selectivity = pd.DataFrame(rows)

    any_match = analysis.combine_subtype_targets(
        selectivity,
        species="human",
        trait="pd",
        populations=["Sox6:Tafa1", "Sox6:Vcan"],
        match_mode="any",
    )
    all_match = analysis.combine_subtype_targets(
        selectivity,
        species="human",
        trait="pd",
        populations=["Sox6:Tafa1", "Sox6:Vcan"],
        match_mode="all",
    )

    assert any_match["human_gene"].tolist() == ["SHARED", "TAFA1_ONLY"]
    assert all_match["human_gene"].tolist() == ["SHARED"]
    assert all_match.iloc[0]["aggregate_effect"] == 0.4
    assert all_match.iloc[0]["n_enriched_subtypes"] == 2
    assert all_match.iloc[0]["matched_subtypes"] == "Sox6:Tafa1, Sox6:Vcan"


def test_exact_typed_entity_is_resolved_before_autocomplete_enter():
    source = inspect.getsource(redesign.build_fda_atlas_tab)

    assert 'omni.param.watch(_on_omni_input, "value_input")' in source
    assert "if folded in _omni_aliases and not longer_alias_exists:" in source
    assert 'state["selected_moiety"] = mid' in source
    assert 'pend = state.get("selected_moiety")' in source
    assert 'state.pop("pending_moiety", None)' not in source


def test_rhesus_brainwide_copy_describes_the_cross_cohort_chiou_axis():
    source = inspect.getsource(redesign.build_fda_atlas_tab)

    assert "DA-excluded Chiou whole-brain" in source
    assert "not donor-matched" in source
    assert "Whole-brain specificity and joint dual-axis rank were not computed" not in source


def test_subtype_finder_is_integrated_into_the_disease_view():
    source = inspect.getsource(redesign.build_fda_atlas_tab)

    assert 'options=["Disease", "Shortlist", "Target", "Drug"]' in source
    assert '"Anatomy only": "none"' in source
    assert "def anatomy_only_view" not in source
    assert "def _context_step2" in source


def test_human_mode_exposes_an_explicit_model_species_comparison():
    source = inspect.getsource(redesign.build_fda_atlas_tab)

    assert 'options={"Mouse": "mouse", "Rhesus": "macaque", "Both": "both"}' in source
    assert '_ctrl("compare human with", model_species)' in source
    assert 'xspec["_display_species"]' in source
    assert '"Model evidence"' in source
    assert "Cross-species evidence is in the table." in source
    # Rhesus is the SAME conservation call against a different comparator, not a
    # second classifier: both badges come from
    # fda_atlas_analysis.cross_species_conservation (candidate in both species,
    # same direction). The retired per-species `conservation_label` tables are
    # no longer consulted for the verdict.
    assert 'xspec["_cons"] = _verdict("mouse")' in source
    assert 'xspec["_rhesus_cons"] = _verdict("macaque")' in source
    assert "A.cross_species_conservation(" in source


def test_clinical_context_lives_in_target_and_drug_dossiers():
    source = inspect.getsource(redesign.build_fda_atlas_tab)

    assert 'rows = _tbl("drug_clinical_concordance"' in source
    assert 'evidence = _tbl("drug_trial_evidence"' in source
    assert "Clinical development for target drugs" in source
    assert "Disease development concordance" in inspect.getsource(
        redesign._drug_view_html
    )
    assert "Clinical benchmark" not in source
    assert "ClinicalTrials.gov through" in source
    assert "weekly refresh" in source
    assert "FDA label export" in source
    assert "manual versioned snapshot" not in source
    assert "Integration, scDRS" in source


def test_target_selection_stays_inside_auto_follow():
    source = inspect.getsource(redesign.build_fda_atlas_tab)
    target_handler = source[
        source.index("def _on_target"):
        source.index('target.param.watch(_on_target, "value")')
    ]

    assert "focus_gene" not in target_handler
    assert "send_gene(target.value)" in target_handler
    assert 'state["autofollow"] = False' not in target_handler


def test_anatomy_only_uses_the_standard_single_focal_population_control():
    source = inspect.getsource(redesign.build_fda_atlas_tab)

    assert "finder_subtypes" not in source
    assert "finder_match" not in source
    assert "def anatomy_only_view" not in source
    assert '_ctrl("focal population", focal)' in source


def test_disease_controls_do_not_remount_the_whole_view():
    source = inspect.getsource(redesign.build_fda_atlas_tab)

    assert 'state["_stable_disease_view"] = disease_view()' in source
    assert 'if refresh is not None and view.value != "Disease":' in source
    assert 'stable_disease = render("Disease")' in source
    assert 'stable_disease.visible = event.new == "Disease"' in source
    assert 'for name in ("Shortlist", "Target", "Drug")' in source
    assert 'slot.objects = [render(selected_view)]' in source
    assert "secondary_content = pn.bind" not in source
    assert "content_epoch" not in source


def test_disease_view_has_one_fixed_significance_definition_and_no_clinical_wall():
    source = inspect.getsource(redesign.build_fda_atlas_tab)
    disease_source = source[
        source.index("def disease_view"):
        source.index("def _action_map")
    ]

    assert "sig_mode" not in source
    assert "_disease_treatment_context()" not in disease_source
    assert "reported significance column" not in source


def test_landscape_summary_uses_compact_labels():
    source = inspect.getsource(redesign.build_fda_atlas_tab)

    assert "(detectable, positive, FDA q&lt;0.05)" not in source
    assert "(near-miss on FDR)" not in source
    assert "(small detection-prevalence gap)" not in source
    assert 'title="Detectable, positive, FDA-target FDR q&lt;0.05"' in source


def test_card_dual_chip_reads_the_analysis_tier_and_never_recomputes_it():
    """The gold DUAL chip must be the analysis layer's `is_dual`, not a local rule.

    `is_dual` is within_selective AND brain_pos AND brain_q_sig
    (fda_atlas_analysis.context_slice). The shortlist card used to recompute it
    as brain_pos AND brain_q_sig only, dropping the within-DA gate, so it awarded
    DUAL to targets whose own dossier reports tier `dual_candidate`. Measured on
    the development release: 42 of 149 chips (28%) disagreed, all over-claiming,
    including AGTR1, TH, DRD2, RET and SLC6A3.
    """
    import ast as _ast
    from pathlib import Path as _Path
    source = (_Path(__file__).resolve().parents[1] / "app" / "exploreseq"
              / "htabs" / "fda_atlas_redesign.py").read_text()

    values = []
    for node in _ast.walk(_ast.parse(source)):
        if isinstance(node, _ast.Dict):
            for key, value in zip(node.keys, node.values):
                if isinstance(key, _ast.Constant) and key.value == "dual_sel":
                    values.append(value)
    assert values, "no dual_sel entry found on the candidate dict"
    for value in values:
        rendered = _ast.dump(value)
        assert "is_dual" in rendered, (
            "dual_sel must read the analysis tier `is_dual`")
        assert "brainwide_q_value" not in rendered and "brainwide_effect" not in rendered, (
            "dual_sel must not recompute the tier from brain-wide columns; "
            "that drops the within_selective gate")


@pytest.mark.skipif(
    not Path("/Users/elanschonfeld/Desktop/Awatramani Lab/m2h_final/"
             "fda_atlas_v2/release/development/target_population_selectivity.parquet").is_file(),
    reason="release not present")
def test_card_and_dossier_agree_on_every_candidate_in_the_release():
    import pyarrow.parquet as _pq
    import pandas as _pd
    import exploreseq.htabs.fda_atlas_analysis as _A

    rel = Path("/Users/elanschonfeld/Desktop/Awatramani Lab/m2h_final/"
               "fda_atlas_v2/release/development")
    sel = _pq.read_table(rel / "target_population_selectivity.parquet").to_pandas()
    sel = sel[sel["trait_id"].eq("pd") & sel["species"].eq("human")]

    disagreements = []
    for pop in sorted(sel["population_id"].unique()):
        block = _A.context_slice(sel, species="human", trait="pd", population=pop)
        if block.empty:
            continue
        ranked = _A.ranked_selective(block, sig_mode="fda_fdr", top=None,
                                     include_tiers=("dual_candidate", "borderline"))
        for _, row in ranked.iterrows():
            # the retired local rule, kept here purely as the thing we must NOT match
            brainwide = _pd.to_numeric(row.get("brainwide_effect"), errors="coerce")
            brain_q = _pd.to_numeric(row.get("brainwide_q_value"), errors="coerce")
            retired = bool(_pd.notna(brainwide) and brainwide > 0
                           and _pd.notna(brain_q) and brain_q < 0.05)
            if retired != bool(row.get("is_dual")):
                disagreements.append((pop, str(row["human_gene"])))

    # The retired rule really does differ on this release -- otherwise this test
    # would pass vacuously and prove nothing.
    assert disagreements, "expected the retired rule to disagree somewhere"
    # 12 on this release once the detection gate narrowed the candidate set
    # (was 42 when membership ignored detection prevalence).
    assert len(disagreements) >= 10


def test_direction_outranks_clinical_stage_when_choosing_the_card_drug():
    """A matching drug represents the target over an approved opposing one.

    58 shortlist targets carry both, often lopsidedly (AGTR1 in Anxa1 is 1
    matching vs 10 opposing; NR3C1 in Calb1 is 1 vs 40). The old key started at
    approved_for_trait and never consulted direction, so it put VALSARTAN (an
    AGTR1 blocker) on the flagship card where the coupling wants an agonist.
    Confidence breaks ties: a confirmed sign outranks an unconfirmed one, but an
    unconfirmed match still beats an opposing drug -- n=4 mouse data is used,
    not discarded.
    """
    from exploreseq.htabs.fda_atlas_redesign import _direction_rank

    approved_opposing = {"mech_verdict": "opp", "mech_sign_confident": True,
                         "approved_for_trait": True, "dev_rank": 25,
                         "has_active_trial": True, "mech": ("antagonist", "inh"),
                         "drug": "valsartan"}
    phase1_matching = {"mech_verdict": "match", "mech_sign_confident": True,
                       "approved_for_trait": False, "dev_rank": 12,
                       "has_active_trial": False, "mech": ("agonist", "ag"),
                       "drug": "angiotensin ii"}

    def key(row):
        return (_direction_rank(row), bool(row.get("approved_for_trait")),
                int(row.get("dev_rank") or 0), bool(row.get("has_active_trial")),
                bool(row.get("mech")), str(row.get("drug") or ""))

    assert max([approved_opposing, phase1_matching], key=key) is phase1_matching

    confident_match = {"mech_verdict": "match", "mech_sign_confident": True}
    unconfirmed_match = {"mech_verdict": "match", "mech_sign_confident": False}
    unresolved = {"mech_verdict": "unresolved"}
    unconfirmed_opp = {"mech_verdict": "opp", "mech_sign_confident": False}
    confident_opp = {"mech_verdict": "opp", "mech_sign_confident": True}

    order = [confident_match, unconfirmed_match, unresolved,
             unconfirmed_opp, confident_opp]
    ranks = [_direction_rank(r) for r in order]
    assert ranks == sorted(ranks, reverse=True), ranks
    assert len(set(ranks)) == len(ranks), "each confidence level must be distinct"
    # an unconfirmed match (mouse, n=4) is still used, not thrown away
    assert _direction_rank(unconfirmed_match) > _direction_rank(unresolved)
    assert _direction_rank({}) == _direction_rank(unresolved)


def test_card_states_the_direction_verdict_and_the_drug_denominator():
    from exploreseq.htabs.fda_atlas_redesign import _candidate_card_html

    candidate = {"gene": "AGTR1", "pop": "Anxa1", "drug": "angiotensin ii",
                 "mech": ("agonist", "ag"), "mech_verdict": "match",
                 "joint_score": 0.98, "score": 0.99, "brain": 5.0,
                 "brain_score": 0.9, "wq": 0.0001, "is_dual": True}
    html = _candidate_card_html(candidate, 1, "Both axes", drug_counts=(11, 1))
    assert "direction match" in html
    assert "showing 1 of 11 FDA drugs" in html
    assert "1 direction-matching" in html

    opposing = dict(candidate, mech_verdict="opp", drug="valsartan")
    html = _candidate_card_html(opposing, 1, "Both axes", drug_counts=(11, 1))
    assert "direction opposes" in html
    assert "fda-rd-rchip mx opp" in html

    # a single-drug target has no denominator to state
    assert "showing 1 of" not in _candidate_card_html(
        candidate, 1, "Both axes", drug_counts=(1, 1))


def test_missing_joint_rank_says_why_and_only_claims_selective_when_it_is():
    """All 464 card-visible cases have brainwide_effect <= 0 -- a result, not a gap.

    But 162 of them are tier `borderline` (q 0.05-0.10), so the card must not
    tell you they are DA-selective.
    """
    from exploreseq.htabs.fda_atlas_redesign import _candidate_card_html

    base = {"gene": "PGR", "pop": "Sox6", "drug": "segesterone",
            "mech": ("agonist", "ag"), "mech_verdict": "match",
            "joint_score": None, "score": 0.97, "brain": -0.4,
            "brain_score": 0.0, "wq": 0.0001, "is_dual": False}

    selective = _candidate_card_html(dict(base, within_selective=True), 2, "Both axes")
    assert "DA-selective, not brain-specific" in selective

    borderline = _candidate_card_html(dict(base, within_selective=False), 2, "Both axes")
    assert "not brain-specific" in borderline
    assert "DA-selective" not in borderline

    for html in (selective, borderline):
        assert "n/a" not in html
        assert "\u2014" not in html, "em dash is against the project style rule"
