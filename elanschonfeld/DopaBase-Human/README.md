---
title: DopaBase Human
emoji: 🧠
colorFrom: green
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
license: mit
---

# DopaBase Human

Interactive browser for an integrated human dopaminergic (DA) snRNA-seq atlas:
**Kamath et al.** (22,048 FACS-sorted midbrain DA neurons) integrated with
**Siletti et al.** (823 curated DA neurons) via Seurat v5
reference-based RPCA.

Switch in place between the **Integrated** atlas, **Kamath alone**, and
**Siletti alone** (each on its native UMAP). Colour by the Sox6/Calb1/Gad2
family, HMoE-predicted subtypes, ground-truth subtypes, integrated clusters,
disease status (Kamath Ctrl/PD/LBD), or any gene. Faithful to the canonical
fig1_hmoe Kamath/Siletti figure palettes.

The **FDA Drug Target Atlas** is one coordinated tab inside the DopaBase Human
explorer, sharing the same UMAP and single-cell controls. Selecting a trait
colors the UMAP by its precomputed per-cell scDRS score. Selecting a target
colors the UMAP by target expression. Selecting an FDA active moiety exposes
its complete resolved target portfolio and makes the UMAP target explicit.
Targets are ranked only by the conservative combination of within-DA
selectivity and true whole-brain non-DA selectivity. The tab reads release tables from
`fda_atlas_v2/` and never recomputes single-cell analyses in a browser session.
In released mode, a Parquet table is readable only after its manifest path,
row count, schema status, SHA-256, and internal release ID all validate. A stale
or unmanifested table is removed from the available set rather than displayed.
At deployment startup, the manifest and every table are downloaded from one
immutable dataset-repository commit into a staging directory. Development,
blocked, incomplete-core, unknown-table, path-mismatched, mixed-release-ID,
hash-stale, row-stale, or schema-invalid releases are rejected before the
directory is exposed to the application. If the final directory swap fails,
the previously validated release is restored.
Drug and target dossiers retain complete active-moiety and exact-substance
portfolios, source action disagreement, explicit zero-target resolution states,
and source-reported assay activity. Unitless heterogeneous activity values are
shown without conversion or cross-assay comparison and never affect ranking.
Methods and coverage also reads the required structured source registry. It
provides downloadable citations, DOI/PMID/accessions, exact releases, canonical
source links, and source-specific reuse terms, while clearly separating an
article's publication license from the underlying dataset's license. Citation
metadata is provenance only and never affects target ranking.
Every stable full-release archive includes a deterministic `REUSE_NOTICE.md`
generated from that registry. It preserves source-specific public-domain,
open-license, repository, controlled-access, and unstated-license terms instead
of presenting the heterogeneous upstream materials under one blanket license.

The FDA atlas supports association and anatomical prioritization. It does not
infer treatment direction, efficacy, safety, CNS exposure, or that a
non-significant non-DA association is absent.

Built on Panel/HoloViz + Plotly (exploreSeq). The browser h5ad is hosted at
[`elanschonfeld/dopabase-human-data`](https://huggingface.co/datasets/elanschonfeld/dopabase-human-data)
and downloaded on container start.

© 2026 Awatramani Lab, Northwestern University
