"""Redesigned FDA Drug Target Atlas tab (disease-first).

Rebuilds the in-explorer tab around the discovery narrative:
  disease -> vulnerable dopamine subtypes (scDRS) -> FDA-drug targets ranked by
  selectivity in the vulnerable cells -> the drugs -> evidence.

Design (see plan / spec):
  - A self-contained workspace with a persistent breadcrumb and a real, mounted
    sub-view switcher (the old tab's switcher was defined but never rendered).
  - Focal enrichment is defined against pooled rest of DA with FDA-target FDR.
    Brain-wide specificity, confidence intervals, donor count, and detection
    prevalence remain separate evidence annotations.
  - The focal (vulnerable) population is user-defined in two modes: labeled
    families (Anxa1/Sox6/Calb1/Gad2) or the unsupervised scDRS leader set.
  - The shared 3D UMAP auto-follows the selection silently.

All heavy analytics live in fda_atlas_analysis (pure, tested). This module is
layout + widget wiring. Pure figure helpers and the rich dossiers are reused from
fda_atlas.py and pages/atlas.py; nothing is recomputed here.
"""
from __future__ import annotations

import json
from functools import lru_cache
from html import escape
from pathlib import Path

import numpy as np
import html

import pandas as pd
import panel as pn
import plotly.graph_objects as go
import pyarrow.parquet as pq

from . import fda_atlas_analysis as A
from .fda_atlas import (
    TRAITS, _COMPONENT_CSS, _CSS, _empty_plot, _read, _release_dir,
    PRIMARY_MECHANISM_TIERS,
)
from ..pages.atlas import (
    AtlasRelease, AtlasState, _drug_dossier, _resolve_target_id, _search_panel,
    _target_dossier,
)

FAMILY_COLOR = {"Anxa1": "#122a52", "Sox6": "#2f6f9f", "Calb1": "#e08a2b",
                "Gad2": "#6f7f74"}
TIER_COLOR = {"dual": "#27ae60", "dual_candidate": "#7fc99a",
              "brain_specific": "#2f83c4",
              "selective": "#e0912f", "borderline": "#efc164",
              "broad": "#b6c2bd",
              "coverage_limited": "#dbe1e4"}

_RD_CSS = """
<style>
.fda-rd{font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;color:#17212b;margin:0 auto;width:100%;max-width:100%;min-width:0;overflow-x:hidden;box-sizing:border-box}
.fda-rd-mapcap{display:inline-flex;align-items:center;gap:6px;font-size:10.5px;color:#94a3b8;white-space:nowrap;padding-top:5px}
.fda-rd-mapcap b{color:#64748b;font-weight:700}
.fda-rd-mapcap .d{width:7px;height:7px;border-radius:50%;flex:0 0 auto}
.fda-rd-mapcap .d.on{background:#27ae60;box-shadow:0 0 0 3px rgba(39,174,96,.18)}
.fda-rd-mapcap .d.off{background:#cbd5e1}
.fda-rd-crumb{display:flex;align-items:center;gap:8px;flex-wrap:wrap;padding:7px 2px;font-size:13px;min-height:32px}
.fda-rd-node{font-weight:700;color:#26343f;background:#fff;border:1px solid #e2e8f0;border-radius:8px;padding:4px 10px}
.fda-rd-node.lead{border-color:#7bc5aa;background:#eaf7f1;color:#27ae60}
.fda-rd-node.ghost{color:#9aa6b0;font-weight:600;background:#f6f8fa;border-style:dashed}
.fda-rd-arw{color:#9db0a8}
.fda-rd-kick{font-size:10px;font-weight:800;letter-spacing:.11em;text-transform:uppercase;color:#27ae60;margin-bottom:3px}
.fda-rd-h2{font-size:17px;font-weight:750;letter-spacing:-.01em;margin:0 0 3px}
.fda-rd-sub{font-size:12.5px;color:#66727d;line-height:1.45;margin:0 0 8px}
.fda-rd-take{background:#edf9f4;border:1px solid #bde8d7;border-radius:9px;padding:10px 13px;color:#126247;font-size:12.5px;line-height:1.45;margin-top:10px}
.fda-rd-take b{color:#0c5b41}
.fda-rd-chips{display:flex;flex-wrap:wrap;gap:8px;margin:6px 0 12px}
.fda-rd-chip{font-size:11.5px;font-weight:650;border-radius:999px;padding:5px 11px}
.fda-rd-chip b{font-weight:800}
.fda-rd-chip.sel{background:#fbf1e2;color:#a8620a;border:1px solid #f0d29a}
.fda-rd-chip.brain{background:#e9f2fb;color:#175f92;border:1px solid #bcd8f0}
.fda-rd-chip.gold{background:#27ae60;color:#fff}
.fda-rd-chip.grey{background:#eef1f4;color:#6b7682;border:1px solid #dde3e8}
.fda-rd-chip.border{background:#fceecb;color:#8a5a00;border:1px solid #f0d9a0}
.fda-rd-chip.graded{background:#efe7f8;color:#5a3f86;border:1px solid #d8c9ee}
.fda-rd-note{font-size:11px;color:#8b959d;line-height:1.5;margin-top:10px;padding:9px 12px;background:#fafbfc;border:1px solid #eef1f3;border-radius:8px}
.fda-rd-note b{color:#55636b}
.fda-rd-clinical-meta{font-size:10.5px;color:#87939f;line-height:1.4;padding:0 12px 4px}
.fda-rd-clinical-meta b{color:#65727d;font-weight:700}
.fda-rd-warn{font-size:11.5px;color:#9a6412;background:#fff8ee;border:1px solid #f0dcb4;border-radius:8px;padding:8px 12px;margin-top:8px}
.fda-rd-card{background:#fff;border:1px solid #dfe5e8;border-radius:12px;padding:16px 18px;box-shadow:0 1px 2px rgba(23,33,43,.05);margin-bottom:13px}
.fda-rd-step{font-size:11px;font-weight:800;color:#9aa6b0;letter-spacing:.08em;text-transform:uppercase}
.fda-rd-tbl{width:100%;border-collapse:collapse;font-size:13px;table-layout:fixed}
.fda-rd-tbl col.c-gene{width:19%}.fda-rd-tbl col.c-within{width:38%}
.fda-rd-tbl col.c-brain{width:17%}.fda-rd-tbl col.c-drug{width:26%}
.fda-rd-tbl th{text-align:left;font-size:9px;font-weight:800;letter-spacing:.04em;text-transform:uppercase;color:#4a5568;padding:6px 6px;border-bottom:1.5px solid #e6ebe8}
.fda-rd-tbl td{padding:6px 6px;border-bottom:1px solid #f0f3f5;vertical-align:middle}
.fda-rd-tbl tr.gold td{background:#f2fbf6}
.fda-rd-tbl .g{font-weight:750;font-size:13.5px;color:#17212b;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fda-rd-tbl .goldtag{font-size:8px;font-weight:800;color:#fff;background:#27ae60;border-radius:5px;padding:1px 5px;margin-left:6px;letter-spacing:.04em;vertical-align:middle}
.fda-rd-eff{display:flex;align-items:center;gap:7px}
.fda-rd-bar{position:relative;height:15px;width:72px;background:#f1f4f2;border-radius:4px;overflow:hidden;flex:0 0 auto}
.fda-rd-bar .fill{position:absolute;left:0;top:0;bottom:0;background:linear-gradient(90deg,#7fd3b0,#27ae60)}
.fda-rd-effv{font-weight:750;font-variant-numeric:tabular-nums;min-width:44px}
.fda-rd-ci{font-size:9px;font-weight:800;border-radius:5px;padding:1px 5px}
.fda-rd-ci.y{background:#e7f4ee;color:#27ae60}
.fda-rd-ci.n{background:#f2f4f6;color:#a4adb4}
.fda-rd-bw{font-variant-numeric:tabular-nums;color:#b06a5f;font-weight:650}
.fda-rd-bw.pos{color:#1c6b4e}
.fda-rd-da{font-size:8.5px;font-weight:800;color:#175f92;background:#e9f2fb;border:1px solid #bcd8f0;border-radius:5px;padding:1px 5px;margin-left:5px}
.fda-rd-dg{color:#3c4a52;font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fda-rd-bw{white-space:nowrap}
.fda-rd-flow{display:flex;gap:14px;flex-wrap:wrap}
.fda-rd-rail{flex:0 0 250px}
.fda-rd-main{flex:1 1 560px;min-width:0}
.fda-rd-ctrl{font-size:9.5px;font-weight:800;color:#8a97a0;text-transform:uppercase;letter-spacing:.07em;margin:0 0 4px}
.fda-rd-grp{font-size:10px;font-weight:800;color:#718096;text-transform:uppercase;letter-spacing:.1em;border-bottom:2px solid #27ae60;padding-bottom:5px;margin:0 0 12px;display:block}
.fda-rd-navlabel{font-size:9px;font-weight:800;color:#a0aec0;text-transform:uppercase;letter-spacing:.12em}
.fda-rd-prov{font-size:10.5px;color:#a3adb5;margin-top:16px;letter-spacing:.01em}
.fda-rd-legend{display:flex;flex-wrap:wrap;gap:6px 14px;margin-top:10px;font-size:10.5px;color:#7b8794}
.fda-rd-legend .lg{display:inline-flex;align-items:center;gap:5px}
.fda-rd-legend .b{font-size:9px;font-weight:800;border-radius:4px;padding:1px 5px}
.fda-rd-legend .b.ci{color:#27ae60;background:#e7f4ee}
.fda-rd-legend .b.br{color:#175f92;background:#e9f2fb}
.fda-rd-legend .b.du{color:#fff;background:#27ae60}
.fda-rd-legend .b.bd{color:#8a5a00;background:#fceecb}
.fda-rd-legend .b.gd{color:#5a3f86;background:#efe7f8}
.fda-rd-cutcap{font-size:10.5px;color:#7b8794;margin-top:5px;line-height:1.4}
.fda-rd-cutcap b{color:#27ae60;font-weight:700}
.fda-rd-hint{font-size:11px;color:#94a3b8;margin-top:6px;line-height:1.45}
.fda-rd-forest{margin-top:10px}
.fda-rd-frow{display:grid;grid-template-columns:150px 1fr 176px;align-items:center;gap:14px;padding:9px 0;border-top:1px solid #f0f3f5}
.fda-rd-frow:first-child{border-top:0}
.fda-rd-fname{font-weight:500;font-size:14px;color:#3a4a54}
.fda-rd-fname.on{font-weight:800;color:#12212e}
.fda-rd-fname .lead{display:inline-block;font-size:8.5px;font-weight:800;color:#fff;background:#27ae60;border-radius:5px;padding:1px 5px;margin-left:6px;vertical-align:middle;letter-spacing:.05em}
.fda-rd-track{position:relative;height:26px;background:linear-gradient(90deg,#fbeaea 0%,#fbeaea 49.9%,#e7f4ee 50.1%,#e7f4ee 100%);border-radius:6px}
.fda-rd-track .z{position:absolute;left:50%;top:-3px;bottom:-3px;width:1.5px;background:#b6c2bd}
.fda-rd-track .bar{position:absolute;top:6px;height:14px;border-radius:4px}
.fda-rd-track .bar.pos{background:linear-gradient(90deg,#2ecc71,#27ae60)}
.fda-rd-track .bar.neg{background:linear-gradient(90deg,#d98b8b,#c0605f)}
.fda-rd-track .cimk{position:absolute;top:12px;height:2px;background:rgba(40,50,60,.45)}
.fda-rd-fmeta{font-size:11.5px;color:#66727d;text-align:right;line-height:1.35}
.fda-rd-fmeta b{color:#2c3a42;font-size:13px}
.fda-rd-nci{display:inline-block;font-size:9.5px;font-weight:700;color:#8a6d3b;background:#fcf3e3;border:1px solid #efd9ad;border-radius:5px;padding:0 5px;vertical-align:middle;letter-spacing:.01em}
.fda-rd-scatter{background:#fbfdfc;border:1px solid #e6ebe8;border-radius:10px}
.fda-rd-scroll{max-height:430px;overflow-y:auto;border:1px solid #eef1f3;border-radius:8px}
.fda-rd-scroll::-webkit-scrollbar{width:9px}
.fda-rd-scroll::-webkit-scrollbar-thumb{background:#cdd6da;border-radius:6px}
.fda-rd-tbl thead th{position:sticky;top:0;background:#fff;z-index:3;box-shadow:0 1px 0 #e6ebe8}
.fda-rd-hero{background:linear-gradient(135deg,#102a24,#174a3d);color:#fff;border-radius:14px;padding:20px 24px;margin-bottom:14px}
.fda-rd-hero .eyebrow{font-size:10px;font-weight:800;letter-spacing:.11em;text-transform:uppercase;color:#7ee6bd}
.fda-rd-hero .title{font-size:30px;font-weight:800;letter-spacing:-.02em;margin:2px 0 5px;line-height:1}
.fda-rd-hero .desc{font-size:13px;color:#c3e0d4;max-width:660px;line-height:1.5;margin:0}
.fda-rd-hero .crumbx{font-size:11.5px;color:#9fd8c2;margin-top:3px}
.fda-rd-tiles{display:flex;flex-wrap:wrap;gap:10px;margin-top:15px}
.fda-rd-tile{background:rgba(255,255,255,.09);border:1px solid rgba(255,255,255,.16);border-radius:10px;padding:9px 14px;min-width:112px}
.fda-rd-tile .n{font-size:21px;font-weight:800;letter-spacing:-.02em}
.fda-rd-tile .n em{font-style:normal;color:#7ee6bd}
.fda-rd-tile .n.neg{color:#f2b8b0}
.fda-rd-tile .l{font-size:9.5px;color:#a8d3c4;text-transform:uppercase;letter-spacing:.05em;margin-top:2px}
.fda-rd-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(232px,1fr));gap:11px;margin-top:4px}
.fda-rd-mini{background:#fff;border:1px solid #dfe5e8;border-radius:11px;padding:13px 15px;box-shadow:0 1px 2px rgba(23,33,43,.05)}
.fda-rd-mini .k{font-size:9.5px;font-weight:800;letter-spacing:.05em;text-transform:uppercase;color:#8b97a0}
.fda-rd-mini .v{font-size:15px;font-weight:750;color:#17212b;margin-top:3px}
.fda-rd-mini .v.cap{text-transform:capitalize}
.fda-rd-mini .s{font-size:11.5px;color:#66727d;margin-top:3px;line-height:1.4}
.fda-rd-pill{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:650;background:#eef7f2;color:#1c6b4e;border:1px solid #bfe3d2;border-radius:999px;padding:4px 11px;margin:3px 5px 3px 0}
.fda-rd-pill.amber{background:#fbf1e2;color:#a8620a;border-color:#f0d29a}
.fda-rd-pill.blue{background:#e9f2fb;color:#175f92;border-color:#bcd8f0}
.fda-rd-pill.grey{background:#eef1f4;color:#66727d;border-color:#dde3e8}
.fda-rd-drugcard{display:flex;align-items:center;gap:10px;background:#fff;border:1px solid #dfe5e8;border-radius:10px;padding:11px 14px;margin-bottom:8px}
.fda-rd-drugcard .nm{font-weight:750;font-size:14px;text-transform:capitalize}
.fda-rd-drugcard .sub2{font-size:11px;color:#7a8790}
.fda-rd-drugcard .act{margin-left:auto;font-size:9.5px;font-weight:800;text-transform:uppercase;letter-spacing:.04em;border-radius:6px;padding:3px 9px;white-space:nowrap}
.fda-rd-drugcard .act.inh{background:#fdecec;color:#c0392b}
.fda-rd-drugcard .act.ag{background:#e7f4ee;color:#27ae60}
.fda-rd-drugcard .act.other{background:#eef1f4;color:#6b7682}
.fda-rd-sech{font-size:13px;font-weight:800;color:#26343f;letter-spacing:-.01em;margin:16px 0 8px}
.fda-rd-xspec{display:flex;gap:10px;flex-wrap:wrap}
.fda-rd-xchip{flex:1 1 150px;min-width:140px;background:#fff;border:1px solid #dfe5e8;border-radius:10px;padding:11px 13px}
.fda-rd-xchip .sp{font-size:10px;font-weight:800;text-transform:uppercase;letter-spacing:.05em;color:#8b97a0}
.fda-rd-xchip .ef{font-size:18px;font-weight:800;font-variant-numeric:tabular-nums;margin-top:2px}
.fda-rd-xchip .ef.pos{color:#27ae60}.fda-rd-xchip .ef.neg{color:#b06a5f}.fda-rd-xchip .ef.na{color:#aeb7bd}
.fda-rd-xchip .cx{font-size:10.5px;color:#7a8790;margin-top:2px}
.fda-rd-regbar{display:grid;grid-template-columns:138px 1fr 46px;align-items:center;gap:10px;padding:3px 0;font-size:12px}
.fda-rd-regbar .rn{color:#3c4a52;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fda-rd-regbar .rtrack{height:13px;background:#f1f4f2;border-radius:4px;position:relative;overflow:hidden}
.fda-rd-regbar .rfill{position:absolute;left:0;top:0;bottom:0;border-radius:4px}
.fda-rd-regbar .rv{font-variant-numeric:tabular-nums;font-weight:750;text-align:right;color:#2c3a42}
.fda-rd-regbar.bind .rn{color:#a8620a;font-weight:800}
.fda-rd-regbar.bind .rv{color:#a8620a}
.fda-rd-dz{display:grid;grid-template-columns:158px 1fr 60px;align-items:center;gap:10px;padding:3.5px 0;font-size:12px}
.fda-rd-dz .dn{font-weight:600;color:#4a5560}
.fda-rd-dz .dn.vuln{color:#27ae60;font-weight:750}
.fda-rd-dz .dtrack{height:13px;border-radius:4px;position:relative;background:linear-gradient(90deg,#fbeeee 0%,#fbeeee 49.9%,#e9f4ef 50.1%,#e9f4ef 100%)}
.fda-rd-dz .dz0{position:absolute;left:50%;top:-2px;bottom:-2px;width:1px;background:#c4ccc8}
.fda-rd-dz .dbar{position:absolute;top:1px;bottom:1px;border-radius:3px}
.fda-rd-dz .dm{font-variant-numeric:tabular-nums;font-weight:700;text-align:right;color:#2c3a42}
.fda-rd-cand{display:flex;align-items:center;gap:15px;background:#fff;border:1px solid #dfe5e8;border-radius:12px;padding:13px 17px;margin-bottom:9px;box-shadow:0 1px 2px rgba(23,33,43,.05)}
.fda-rd-cand.vuln{border-left:3px solid #27ae60}
.fda-rd-cand .rk{font-size:19px;font-weight:800;color:#c3ccd2;min-width:30px;text-align:center}
.fda-rd-cand .mn{flex:0 0 186px;min-width:186px}
.fda-rd-cand .gn{font-size:19px;font-weight:800;letter-spacing:-.01em;line-height:1}
.fda-rd-cand .gn .du{font-size:8px;font-weight:800;color:#fff;background:#27ae60;border-radius:4px;padding:1px 5px;margin-left:6px;vertical-align:middle;letter-spacing:.04em}
.fda-rd-cand .pp{font-size:11px;color:#8b97a0;margin-top:2px}
.fda-rd-cand .dg{font-size:12.5px;color:#26343f;margin-top:3px;font-weight:600;text-transform:capitalize}
.fda-rd-cand .ev{display:flex;flex-wrap:wrap;gap:6px;flex:1 1 auto;align-content:center}
.fda-rd-cand .sc{margin-left:auto;text-align:center;background:#27ae60;color:#fff;border-radius:9px;padding:7px 13px;min-width:66px}
.fda-rd-cand .sc b{font-size:17px;font-weight:800;font-variant-numeric:tabular-nums;display:block;line-height:1}
.fda-rd-cand .sc small{font-size:8px;color:#bfe9d8;font-weight:700;text-transform:uppercase;letter-spacing:.05em}
.fda-rd-ev{font-size:10.5px;font-weight:700;border-radius:6px;padding:3px 8px;white-space:nowrap}
.fda-rd-ev.w{background:#fbf1e2;color:#a8620a;border:1px solid #f0d29a}
.fda-rd-ev.b{background:#e9f2fb;color:#175f92;border:1px solid #bcd8f0}
.fda-rd-ev.v{background:#e7f4ee;color:#27ae60;border:1px solid #bfe3d2}
.fda-rd-ev.g{background:#f3ecfb;color:#6b3fa0;border:1px solid #d9c6ef}
.fda-rd-ev.c{background:#eef1f4;color:#5a6772;border:1px solid #dde3e8}
.fda-rd-ctx{display:flex;flex-wrap:wrap;gap:7px;margin-top:14px;padding-top:12px;border-top:1px solid #eef1f3}
.fda-rd-ctx span{font-size:11px;color:#66727d;background:#f6f8fa;border:1px solid #e6ebef;border-radius:7px;padding:4px 10px}
.fda-rd-ctx span b{color:#27ae60}
.fda-rd-tdetails{border:1px solid #e6ebe8;border-radius:10px;margin:8px 0;padding:2px 14px 10px;background:#fcfdfd}
.fda-rd-tdetails>summary{cursor:pointer;list-style:none;padding:10px 0;display:flex;align-items:center;gap:9px;font-weight:750;font-size:14px;color:#17212b}
.fda-rd-tdetails>summary::-webkit-details-marker{display:none}
.fda-rd-tdetails>summary::before{content:"▸";color:#9db0a8;font-size:11px;transition:transform .12s}
.fda-rd-tdetails[open]>summary::before{transform:rotate(90deg)}
.fda-rd-tdetails>summary .sgene{font-weight:800}
.fda-rd-tdetails>summary .seff{font-size:11px;font-weight:750;font-variant-numeric:tabular-nums;color:#66727d;margin-left:auto}
.fda-rd-tdetails>summary .du{font-size:8px;font-weight:800;color:#fff;background:#27ae60;border-radius:4px;padding:1px 5px;letter-spacing:.04em}
.fda-rd-rgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:12px;margin-top:6px}
.fda-rd-rcard{background:#fff;border:1px solid #dfe5e8;border-radius:12px;padding:11px 15px 13px;box-shadow:0 1px 3px rgba(23,33,43,.06);transition:box-shadow .12s,border-color .12s}
.fda-rd-rcard:hover{border-color:#bfe3d2;box-shadow:0 3px 10px rgba(39,174,96,.14)}
.fda-rd-rcard>summary{cursor:pointer;list-style:none;outline:none}
.fda-rd-rcard>summary::-webkit-details-marker{display:none}
.fda-rd-rcard>summary::after{content:"▸ details";float:right;font-size:9px;font-weight:800;color:#b6c2bd;letter-spacing:.03em;margin-top:2px}
.fda-rd-rcard[open]>summary::after{content:"▾ less"}
.fda-rd-rdetail{border-top:1px dashed #e6ebe8;margin-top:11px;padding-top:10px}
.fda-rd-rdetail .crhead{font-size:9px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:#9aa6b0;margin-bottom:5px}
.fda-rd-rdetail .crgrid{display:flex;flex-direction:column;gap:3px;margin-bottom:8px}
.fda-rd-rdetail .cr{display:grid;grid-template-columns:82px 1fr 42px;align-items:center;gap:8px}
.fda-rd-rdetail .cl{font-size:11px;color:#66727d}
.fda-rd-rdetail .cbar{height:7px;background:#eef1f3;border-radius:4px;overflow:hidden}
.fda-rd-rdetail .cbar>span{display:block;height:100%}
.fda-rd-rdetail .cv{font-size:11px;font-weight:750;text-align:right;font-variant-numeric:tabular-nums;color:#2c3a42}
.fda-rd-rdetail .cv .cm{color:#aeb7bd;font-weight:600}
.fda-rd-rdetail .rddline{font-size:11.5px;color:#3c4a52;line-height:1.5;margin-top:3px}
.fda-rd-rdetail .rdk{font-size:9px;font-weight:800;text-transform:uppercase;letter-spacing:.04em;color:#9aa6b0;margin-right:5px}
.fda-rd-rdetail .rddhint{font-size:10.5px;color:#aeb7bd;margin-top:7px}
.fda-rd-rcard .rt{display:flex;align-items:baseline;gap:8px}
.fda-rd-rcard .rk{font-size:12px;font-weight:800;color:#c3ccd2;min-width:20px}
.fda-rd-rcard .gn{font-size:18px;font-weight:800;letter-spacing:-.01em}
.fda-rd-rcard .gn .du{font-size:8px;font-weight:800;color:#fff;background:#27ae60;border-radius:4px;padding:1px 5px;margin-left:5px;vertical-align:middle}
.fda-rd-rcard .sc{margin-left:auto;text-align:right}
.fda-rd-rcard .sc b{font-size:22px;font-weight:800;font-variant-numeric:tabular-nums;line-height:1;color:#17212b}
.fda-rd-rcard .sc small{display:block;font-size:8px;font-weight:800;text-transform:uppercase;letter-spacing:.06em;color:#9aa6b0}
.fda-rd-rbar{display:flex;height:9px;border-radius:5px;overflow:hidden;margin:9px 0 8px;background:#eef1f3}
.fda-rd-rbar>div{height:100%}
.fda-rd-rthesis{font-size:12px;color:#3c4a52;line-height:1.42;margin-bottom:8px}
.fda-rd-rthesis b{color:#17212b}
.fda-rd-rchips{display:flex;flex-wrap:wrap;gap:5px}
.fda-rd-rchip{font-size:9.5px;font-weight:800;border-radius:5px;padding:2px 7px;white-space:nowrap}
.fda-rd-rchip.trial{color:#6b3fa0;background:#f3ecfb}.fda-rd-rchip.trial.hot{color:#fff;background:#8e44ad}
.fda-rd-rchip.mx{color:#1c8a4e;background:#e7f4ee}.fda-rd-rchip.mx.opp{color:#c0392b;background:#fdecec}.fda-rd-rchip.mx.na{color:#7a8790;background:#eef1f4}
.fda-rd-rchip.g{color:#175f92;background:#e9f2fb}
.fda-rd-rlegend{display:flex;flex-wrap:wrap;gap:5px 14px;margin:4px 0 2px;font-size:10.5px;color:#7b8794}
.fda-rd-rlegend .sw{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:4px;vertical-align:middle}
.fda-rd-asof{font-size:11px;color:#8b959d;margin:2px 0 0}
.fda-rd-about{margin:6px 0 0;font-size:11.5px}
.fda-rd-about>summary{display:inline-flex;align-items:center;gap:5px;cursor:pointer;list-style:none;color:#3f7ea8;font-weight:600;font-size:11px;padding:2px 0;user-select:none}
.fda-rd-about>summary::-webkit-details-marker{display:none}
.fda-rd-about>summary::before{content:"\\25b8";font-size:9px;transition:transform .12s ease}
.fda-rd-about[open]>summary::before{transform:rotate(90deg)}
.fda-rd-about>summary:hover{color:#28618a}
.fda-rd-aboutbody{margin:6px 0 0;padding:10px 13px;background:#fafbfc;border:1px solid #eef1f3;border-radius:8px}
.fda-rd-aboutbody p{margin:0 0 7px;font-size:12px;color:#66727d;line-height:1.5}
.fda-rd-aboutbody p:last-child{margin-bottom:0}
.fda-rd-bargrp{display:flex;flex-direction:column;gap:3px;min-width:0}
.fda-rd-rprov{font-size:10px;color:#8b959d;margin:-4px 0 7px}
.fda-rd-rchip.mx.soft{background:transparent;box-shadow:inset 0 0 0 1px currentColor}
</style>
"""


def _freeze_filters(filters):
    return tuple(
        (
            str(column),
            str(operator),
            tuple(value) if isinstance(value, (list, tuple, set)) else value,
        )
        for column, operator, value in (filters or ())
    )


@lru_cache(maxsize=128)
def _cached_auxiliary_parquet(path: str, size: int, mtime_ns: int, filters: tuple):
    """Read optional atlas products once per immutable file snapshot."""

    del size, mtime_ns
    return pd.read_parquet(path, filters=list(filters) if filters else None)


def _ranked_table_html(rs: pd.DataFrame, drugs_map: dict) -> str:
    """Mockup-style ranked selective-target table (effect bars, CI flags, gold
    dual row, primary FDA drug)."""
    if rs.empty:
        return '<div class="fda-rd-sub">No selective targets.</div>'
    max_eff = max(float(rs["within_da_effect"].max()), 0.01)
    rows = []
    for _, r in rs.iterrows():
        gold = "gold" if r.get("is_dual") else ""
        goldtag = '<span class="goldtag">DUAL</span>' if r.get("is_dual") else ""
        ci = ('<span class="fda-rd-ci y">CI&gt;0</span>' if r.get("within_ci_sig")
              else '<span class="fda-rd-ci n">CI~0</span>')
        fillw = max(6.0, float(r["within_da_effect"]) / max_eff * 100)
        bw = pd.to_numeric(r["brainwide_effect"], errors="coerce")
        if pd.isna(bw):
            bw_html = '<span class="fda-rd-bw" style="color:#aeb7bd">n/a</span>'
        elif bw > 0:
            bw_html = (f'<span class="fda-rd-bw pos">{bw:+.2f}</span>'
                       '<span class="fda-rd-da">brain +</span>')
        else:
            bw_html = f'<span class="fda-rd-bw">{bw:+.2f}</span>'
        drug = drugs_map.get(str(r["human_gene"]), "")
        drug_html = f'→ {drug}' if drug else '<span style="color:#aeb7bd">no primary FDA drug</span>'
        rows.append(
            f'<tr class="{gold}"><td class="g">{r["human_gene"]}{goldtag}</td>'
            f'<td><div class="fda-rd-eff"><div class="fda-rd-bar">'
            f'<div class="fill" style="width:{fillw:.0f}%"></div></div>'
            f'<span class="fda-rd-effv">{float(r["within_da_effect"]):+.2f}</span>{ci}</div></td>'
            f'<td>{bw_html}</td><td class="fda-rd-dg">{drug_html}</td></tr>')
    return ('<div class="fda-rd-scroll" style="overflow-x:hidden"><table class="fda-rd-tbl">'
            '<colgroup><col class="c-gene"><col class="c-within"><col class="c-brain">'
            '<col class="c-drug"></colgroup><thead><tr>'
            '<th>FDA target</th><th>within-focal selectivity</th><th>brain-wide</th>'
            '<th>FDA drug</th></tr></thead><tbody>'
            + "".join(rows) + '</tbody></table></div>')


#: Population ids that need a human-readable label in the forest. "Sox6_nonAnxa" is
#: an internal id; readers need to see that it is Sox6 with the Anxa1 leaves removed.
FOREST_LABEL = {"Sox6_nonAnxa": "Sox6 (non-Anxa1)"}


def _forest_html(vt: pd.DataFrame, focal_pops) -> str:
    """scDRS vulnerability forest: red/green split track per population, positioned
    bar + CI whisker, effect/CI/donor meta on the right. Top-effect population is
    flagged LEAD; the focal population's name is bold (no card)."""
    if vt.empty:
        return '<div class="fda-rd-sub">No scDRS effects for this selection.</div>'
    scale = float(max(
        pd.concat([vt["effect"].abs(), vt["ci_low"].abs(), vt["ci_high"].abs()]).max() * 1.06,
        0.1))

    def pos(v):
        return 50.0 + (float(v) / scale) * 50.0

    rows = []
    top_pop = str(vt.iloc[0]["population_id"])
    focal_set = {str(p) for p in (focal_pops or [])}
    for _, r in vt.iterrows():
        pop = str(r["population_id"])
        label = FOREST_LABEL.get(pop, pop)
        eff = float(r["effect"])
        lo = float(r["ci_low"]) if pd.notna(r.get("ci_low")) else float("nan")
        hi = float(r["ci_high"]) if pd.notna(r.get("ci_high")) else float("nan")
        has_ci = bool(np.isfinite(lo) and np.isfinite(hi))
        if eff >= 0:
            bl, bw, cls = 50.0, (eff / scale) * 50.0, "pos"
        else:
            bl, bw, cls = pos(eff), (-eff / scale) * 50.0, "neg"
        lead = '<span class="lead">LEAD</span>' if pop == top_pop else ""
        on = " on" if pop in focal_set else ""
        nd = int(r["n_donors"]) if pd.notna(r.get("n_donors")) else 0
        nc = int(r["n_cells"]) if pd.notna(r.get("n_cells")) else 0
        # Unsupported population estimates carry no CI. Draw the bar only and label
        # the actual donor support instead of printing "CI [nan, nan]".
        if has_ci:
            cimk = (f'<div class="cimk" style="left:{pos(lo):.1f}%;'
                    f'width:{max((hi - lo) / scale * 50.0, 0.4):.1f}%"></div>')
            meta_ci = f' &nbsp;CI [{lo:+.2f}, {hi:+.2f}]'
        else:
            cimk = ''
            support = "single donor" if nd == 1 else f"{nd} supported donors"
            meta_ci = (f' &nbsp;<span class="fda-rd-nci">{support} · '
                       'descriptive, no CI</span>')
        rows.append(
            f'<div class="fda-rd-frow"><div class="fda-rd-fname{on}">{label}{lead}</div>'
            f'<div class="fda-rd-track"><div class="z"></div>{cimk}'
            f'<div class="bar {cls}" style="left:{bl:.1f}%;width:{max(bw,0.6):.1f}%"></div></div>'
            f'<div class="fda-rd-fmeta"><b>{eff:+.2f}</b>{meta_ci}<br>'
            f'{nd} donors · {nc:,} cells</div></div>')
    return '<div class="fda-rd-forest">' + "".join(rows) + "</div>"


_ACTION_LABEL = {"inhibition_only": ("inhibitor", "inh"),
                 "activation_only": ("agonist", "ag"),
                 "conflicting_activation_and_inhibition": ("mixed", "other"),
                 "broad_scope_direction_only": ("modulator", "other"),
                 "directional_action_unavailable": ("binder", "other")}


def _tile(n, label, neg=False, em=False):
    cls = " neg" if neg else ""
    val = f'<em>{n}</em>' if em else n
    return f'<div class="fda-rd-tile"><div class="n{cls}">{val}</div><div class="l">{label}</div></div>'


def _table_df(rs, drugs_map, model_evidence=None):
    """Display frame for the interactive candidate Tabulator: numeric sortable
    Within-DA/Brain-wide columns + HTML badge columns; a hidden 'gene' for row-click.
    A 'Class' chip separates formal focal enrichment from FDR near-misses."""
    _CLS = {  # tier -> (label, text-color, bg-color)
        "dual_candidate": ("dual cand", "#1d7a46", "#e3f5eb"),
        "selective": ("selective", "#a8620a", "#fbf1e2"),
        "borderline": ("candidate", "#8a5a00", "#fceecb"),
        "brain_specific": ("brain-specific", "#175f92", "#e9f2fb"),
        "broad": ("broad", "#5a6772", "#eef1f4"),
    }

    def _clschip(tier, is_dual):
        if is_dual:
            return ('<span style="font-size:9px;font-weight:800;color:#fff;'
                    'background:#27ae60;border-radius:4px;padding:1px 6px">dual</span>')
        lab, fg, bg = _CLS.get(str(tier), ("measured", "#5a6772", "#eef1f4"))
        return (f'<span style="font-size:9px;font-weight:800;color:{fg};'
                f'background:{bg};border-radius:4px;padding:1px 6px">{lab}</span>')

    model_evidence = model_evidence or {}
    recs = []
    for _, r in rs.iterrows():
        g = str(r["human_gene"])
        is_dual = bool(r.get("is_dual"))
        bw = pd.to_numeric(r["brainwide_effect"], errors="coerce")
        flags = []
        if r.get("within_ci_sig"):
            flags.append('<span style="font-size:9px;font-weight:800;color:#27ae60;'
                         'background:#e7f4ee;border-radius:4px;padding:1px 5px">CI&gt;0</span>')
        if r.get("within_graded"):
            fd = pd.to_numeric(r.get("within_focal_detection"), errors="coerce")
            det = f' {fd:.0%}' if pd.notna(fd) else ''
            flags.append('<span style="font-size:9px;font-weight:800;color:#5a3f86;'
                         f'background:#efe7f8;border-radius:4px;padding:1px 5px">graded{det}</span>')
        if r.get("limited_donor_support"):
            flags.append('<span style="font-size:9px;font-weight:800;color:#8a5a00;'
                         'background:#fceecb;border-radius:4px;padding:1px 5px">3 donors</span>')
        if r.get("brain_pos"):
            flags.append('<span style="font-size:9px;font-weight:800;color:#175f92;'
                         'background:#e9f2fb;border-radius:4px;padding:1px 5px">brain</span>')
        recs.append({
            "gene": g,
            "Target": f'<b>{g}</b>',
            "Class": _clschip(r.get("tier"), is_dual),
            "vs rest": round(float(r["within_da_effect"]), 2),
            "vs brain": (round(float(bw), 2) if pd.notna(bw) else None),
            "Flags": " ".join(flags),
            "Model evidence": model_evidence.get(g, ""),
            "Drug": ("→ " + drugs_map[g]) if drugs_map.get(g) else "",
        })
    return pd.DataFrame(
        recs,
        columns=[
            "gene", "Target", "Class", "vs rest", "vs brain", "Flags",
            "Model evidence", "Drug",
        ],
    )


def _region_profile_html(gene, regions):
    """Per-region selectivity bars (the anatomical off-target map). regions = list of
    (region_name, contrast). Higher = more DA-selective vs that region; the lowest
    region is the binding constraint on the brain-wide axis."""
    regions = [(n, v) for n, v in regions if pd.notna(v)]
    if not regions:
        return ''
    vmax = max(max(abs(v) for _, v in regions), 0.5)
    bind = min(regions, key=lambda x: x[1])[0]
    rows = []
    for name, v in sorted(regions, key=lambda x: -x[1]):
        w = min(abs(v) / vmax * 100, 100)
        if v <= 0:
            col = "linear-gradient(90deg,#e0a39a,#c0605f)"      # co-expressed (off-target)
        elif v < vmax * 0.45:
            col = "linear-gradient(90deg,#f0cf95,#d9a441)"      # weakly selective
        else:
            col = "linear-gradient(90deg,#7fd3b0,#27ae60)"      # cleanly selective
        bc = " bind" if name == bind else ""
        rows.append(
            f'<div class="fda-rd-regbar{bc}"><div class="rn">{name}</div>'
            f'<div class="rtrack"><div class="rfill" style="width:{w:.0f}%;background:{col}"></div></div>'
            f'<div class="rv">{v:+.1f}</div></div>')
    return ('<div class="fda-rd-sech">Brain-region selectivity profile</div>'
            f'<div class="fda-rd-sub" style="margin-bottom:8px">How cleanly <b>{gene}</b> marks the '
            'focal dopamine population versus each brain region (higher = more selective; green = clean, '
            f'red = co-expressed). The lowest region (<b>{bind}</b>, amber) is the binding constraint on '
            'the brain-wide axis.</div>' + "".join(rows))


def _cross_disease_html(gene, pop, diseases, unavail=None, trait_label=""):
    """Target-centric cross-disease relevance: which diseases is THIS target's per-cell
    expression most associated with (target_trait_coupling), within the focal
    population. diseases = list of (label, estimate, ci_low, ci_high, p_value, sig);
    unavail = labels, optionally with explicit unavailable-status reasons. Ranked by
    |estimate|. Every atlas disease is represented either here or in `unavail`."""
    est = [d for d in diseases if pd.notna(d[1])]
    unavailable_text = ", ".join(
        f"{item[0]} ({str(item[1]).replace('_', ' ')})"
        if isinstance(item, (tuple, list)) else str(item)
        for item in (unavail or [])
    )
    um = (f'<div class="fda-rd-sub" style="margin-top:7px;font-size:10.5px;color:#9aa6b0">'
          f'Not estimable in {pop}: {unavailable_text}.</div>' if unavail else '')
    if not est:
        return ('<div class="fda-rd-sech">Cross-disease relevance</div>'
                f'<div class="fda-rd-sub">Per-cell coupling of <b>{gene}</b> expression to disease '
                f'risk is not estimable in {pop} (score / donor support unavailable).</div>' + um)
    vmax = max(max(abs(d[1]) for d in est), 0.3)

    def pos(x):
        return 50.0 + (x / vmax) * 50.0

    n_sig = sum(1 for d in est if d[5])
    rows = []
    for label, e, lo, hi, p, sig in sorted(est, key=lambda d: -abs(d[1])):
        if e >= 0:
            bl, bw, col = 50.0, (e / vmax) * 50.0, "#27ae60"
        else:
            bl, bw, col = pos(e), (-e / vmax) * 50.0, "#c0605f"
        dot = ' <span style="color:#27ae60">●</span>' if sig else ''
        rows.append(
            f'<div class="fda-rd-dz"><div class="dn{" vuln" if sig else ""}">{label}{dot}</div>'
            f'<div class="dtrack"><div class="dz0"></div>'
            f'<div class="dbar" style="left:{bl:.0f}%;width:{max(bw,1):.0f}%;background:{col}"></div></div>'
            f'<div class="dm">{e:+.2f}</div></div>')
    return ('<div class="fda-rd-sech">Cross-disease relevance</div>'
            f'<div class="fda-rd-sub" style="margin-bottom:8px">Association between single-cell '
            f'<b>{gene}</b> expression and each disease&rsquo;s scDRS genetic risk, within <b>{pop}</b> '
            '(donor-clustered, leave-target-out). Strongest coupling first; green = tracks higher risk, '
            f'red = lower; <b>{n_sig}</b> of {len(est)} have a CI excluding 0 (green dot). '
            'Scope is the exact focal population. An all-DA comparison is not inferred by pooling '
            'subtype estimates and requires its own donor-aware model.</div>'
            + "".join(rows) + um)


def _genetics_html(gene, trait_label, genetics, genetics_other, cov_state):
    """Disease-genetics panel, three honest states (item 2): (1) current-trait hits;
    (2) no current-trait but evidence in other diseases; (3) none anywhere -> a
    demoted, non-alarming cell-identity-candidate note keyed on coverage status."""
    head = f'<div class="fda-rd-sech">Disease genetics &ndash; {trait_label}</div>'
    if genetics:
        cards = "".join(
            '<div class="fda-rd-mini">'
            f'<div class="k">{g.get("evidence_type", "gwas")}</div>'
            f'<div class="v" style="font-size:13px">{g.get("study", "GWAS")}</div>'
            f'<div class="s">{g.get("method", "")}'
            f'{" · " + g.get("conf") if g.get("conf") else ""}'
            f'{" · coloc H4=" + g["coloc"] if g.get("coloc") else ""}'
            f'{"<br>" + g["biosample"] if g.get("biosample") else ""}</div></div>'
            for g in genetics[:4])
        return head + f'<div class="fda-rd-grid">{cards}</div>'
    if genetics_other:
        chips = "".join(
            '<div class="fda-rd-mini">'
            f'<div class="k">{o["label"]}</div>'
            f'<div class="v" style="font-size:13px">{"coloc H4=" + o["h4"] if o.get("h4") else "GWAS L2G"}</div>'
            f'<div class="s">{o.get("types", "")}</div></div>' for o in genetics_other[:6])
        return (head + f'<div class="fda-rd-sub" style="margin-bottom:8px">No fine-mapped or '
                f'colocalization signal links <b>{gene}</b> to {trait_label}. This target does carry '
                'genetic evidence in other brain diseases:</div>'
                f'<div class="fda-rd-grid">{chips}</div>')
    ev_status, n_fda = (cov_state or (None, 0))
    if ev_status == "available":
        msg = (f'No {trait_label} fine-mapped or colocalization evidence for <b>{gene}</b> '
               f'({n_fda} FDA targets have it).')
    elif ev_status and str(ev_status).startswith("unavailable"):
        msg = (f'Open Targets has no fine-mapped GWAS study pinned for {trait_label}, so no target-level '
               'genetics is available for any gene.')
    else:
        msg = (f'The pinned {trait_label} GWAS fine-maps to no FDA-drug target; <b>{gene}</b> is a '
               'cell-identity / selective-expression candidate.')
    return head + f'<div class="fda-rd-sub">{msg}</div>'


def _target_panels_html(gene, xspec, coupling, genetics, genetics_other, cov_state,
                        region_prof, diseases, unavail, pop, trait_label):
    """The five gene-scoped scientific panels shared by the Target dossier AND each
    mechanistic target inside the Drug dossier (item 3): cross-species selectivity,
    brain-region profile, target-disease coupling, cross-disease relevance, genetics."""
    # cross-species conservation
    cons = xspec.get("_cons") if isinstance(xspec, dict) else None
    rhesus_cons = (
        xspec.get("_rhesus_cons") if isinstance(xspec, dict) else None
    )
    pooled = xspec.get("_mouse_pooled") if isinstance(xspec, dict) else None
    display_species = xspec.get(
        "_display_species", ("human", "mouse", "macaque")
    )
    xs = []
    for sp in display_species:
        species_label = "rhesus" if sp == "macaque" else sp
        v = xspec.get(sp)
        if v is None or pd.isna(v):
            xs.append(f'<div class="fda-rd-xchip"><div class="sp">{species_label}</div>'
                      '<div class="ef na" style="font-size:13px">not classifiable</div>'
                      '<div class="cx">no exact gene by population estimate; orthology '
                      'or expression coverage was insufficient</div></div>')
        else:
            cls = "pos" if v > 0 else "neg"
            note = "selectivity vs rest of DA"
            if sp == "mouse" and pooled:
                try:
                    plist = ", ".join(json.loads(pooled)) if isinstance(pooled, str) else str(pooled)
                except Exception:  # noqa: BLE001
                    plist = str(pooled)
                note = f"paralog-pooled: {plist}"
            xs.append(f'<div class="fda-rd-xchip"><div class="sp">{species_label}</div>'
                      f'<div class="ef {cls}">{v:+.2f}</div>'
                      f'<div class="cx">{note}</div></div>')
    # VERDICT badge: the classifier's call, not the reader's arithmetic.
    # Same vocabulary as the shortlist chips; see
    # fda_atlas_analysis.cross_species_conservation for the single definition.
    _LAB = {A.CONSERVED: ("conserved", "#1d7a46", "#e3f5eb"),
            A.CONSERVED_CANDIDATE: ("cross-species candidate", "#2f7d32", "#eaf6ea"),
            A.DIVERGENT: ("opposite direction", "#a03027", "#fbeae8"),
            A.HUMAN_ONLY: ("no {sp} support", "#8a6d1f", "#fdf6e3"),
            A.COMPARATOR_ONLY: ("comparator only", "#8a6d1f", "#fdf6e3"),
            A.NOT_CANDIDATE: ("not a candidate", "#5a6772", "#eef1f4"),
            A.NOT_EVALUABLE: ("not evaluable", "#5a6772", "#eef1f4")}
    badges, sub_extra = [], ""

    def _verdict_badge(call, species_name):
        # `call` now carries {"status": <faa status>} from the single
        # cross_species_conservation definition, not the retired
        # significance-only `conservation_label` column.
        if not call or not call.get("status"):
            return (
                f'<span title="No exact gene by population classifier row; '
                f'orthology or expression coverage was not sufficient" '
                f'style="float:right;margin-left:5px;font-size:10px;'
                f'font-weight:700;color:#6b7682;background:#eef1f4;'
                f'border-radius:5px;padding:2px 8px">{species_name}: '
                'not classifiable</span>'
            )
        lab = str(call["status"])
        txt, fg, bg = _LAB.get(
            lab, (lab, "#5a6772", "#eef1f4")
        )
        extra = ""
        if bool(call.get("magnitude_heterogeneous")):
            extra = ' <span style="opacity:.75">(magnitude-heterogeneous)</span>'
        elif bool(call.get("opposite_direction")):
            extra = ' <span style="opacity:.75">(opposite direction)</span>'
        return (
            f'<span style="float:right;margin-left:5px;font-size:10px;'
            f'font-weight:800;color:{fg};background:{bg};border-radius:5px;'
            f'padding:2px 8px">{species_name}: {txt}{extra}</span>'
        )

    if "mouse" in display_species:
        badges.append(_verdict_badge(cons, "mouse"))
    if "macaque" in display_species:
        badges.append(_verdict_badge(rhesus_cons, "rhesus"))
    badge = "".join(filter(None, badges))
    xsec = (f'<div class="fda-rd-sech">Cross-species comparison of selectivity{badge}</div>'
            f'<div class="fda-rd-xspec">{"".join(xs)}</div>'
            '<div class="fda-rd-sub" style="font-size:10.5px;color:#9a6412;margin-top:6px">'
            'Within-DA selectivity vs rest of DA. Conservation badges use '
            # Name only the comparators actually on screen: mentioning rhesus while
            # the user has "compare human with = Mouse" selected is confusing.
            f'the same formal classifier independently for '
            f'{" and ".join([n for k, n in (("mouse", "mouse"), ("macaque", "rhesus")) if k in display_species]) or "each comparator"}.'
            f'{sub_extra}</div>')

    # target-disease coupling (current trait, detailed). Anatomy only has no
    # selected disease, so describe the omission directly instead of presenting
    # a false "gene vs Anatomy only" failed test.
    if trait_label == "Anatomy only":
        csec = (
            '<div class="fda-rd-sech">Target &ndash; disease coupling</div>'
            '<div class="fda-rd-sub">No disease is selected. Choose a disease '
            'in Step 1 to evaluate target-expression coupling to genetic risk.</div>'
        )
    elif coupling and pd.notna(coupling.get("estimate")):
        est = coupling["estimate"]; lo = coupling.get("ci_low"); hi = coupling.get("ci_high")
        q = coupling.get("q_value"); stab = str(coupling.get("stability", "") or "").replace("_", " ")
        sig = "q&lt;0.1" if pd.notna(q) and q < 0.1 else (f"q={q:.2f}" if pd.notna(q) else "")
        cchip = (f'<div class="fda-rd-xchip"><div class="sp">per-cell coupling</div>'
                 f'<div class="ef {"pos" if est > 0 else "neg"}">{est:+.2f}</div>'
                 f'<div class="cx">CI [{lo:+.2f}, {hi:+.2f}] · {sig} · {stab}</div></div>')
        csec = ('<div class="fda-rd-sech">Target &ndash; disease coupling</div>'
                f'<div class="fda-rd-sub" style="margin-bottom:8px">Association between single-cell '
                f'<b>{gene}</b> expression and {trait_label} scDRS risk within {pop} (donor-clustered).</div>'
                f'<div class="fda-rd-xspec">{cchip}</div>')
    else:
        csec = ('<div class="fda-rd-sech">Target &ndash; disease coupling</div>'
                f'<div class="fda-rd-sub">Per-cell {gene}-vs-{trait_label} coupling is not estimable '
                f'in {pop} (insufficient expression or donor support).</div>')

    rsec = _region_profile_html(gene, region_prof)
    xdz = _cross_disease_html(gene, pop, diseases, unavail, trait_label)
    if trait_label == "Anatomy only":
        gsec = (
            '<div class="fda-rd-sech">Disease genetics</div>'
            '<div class="fda-rd-sub">No disease is selected. Disease-specific '
            'fine-mapping and colocalization evidence is available after choosing '
            'a disease in Step 1.</div>'
        )
    else:
        gsec = _genetics_html(gene, trait_label, genetics, genetics_other, cov_state)
    return xsec + rsec + csec + xdz + gsec


def _target_view_html(gene, row, xspec, drugs, genetics, genetics_other, cov_state, coupling,
                      region_prof, diseases, unavail, pop, trait_label,
                      clinical_sec=""):
    """Visual target dossier: hero + shared scientific panels + FDA drugs list."""
    within = pd.to_numeric(row.get("within_da_effect"), errors="coerce") if row is not None else np.nan
    brain = pd.to_numeric(row.get("brainwide_effect"), errors="coerce") if row is not None else np.nan
    is_dual = bool(row.get("is_dual")) if row is not None else False
    tier = str(row.get("tier", "")) if row is not None else ""
    primary = drugs[0]["name"] if drugs else "no primary FDA drug"
    tier_txt = {"dual": "dual-selective",
                "dual_candidate": "dual candidate (brain-specific, within-DA near-miss)",
                "brain_specific": "brain-specific",
                "selective": "selective",
                "borderline": "candidate (near-miss on FDR)",
                "broad": "broadly expressed",
                "coverage_limited": "coverage-limited"}.get(tier, "measured")
    tiles = (
        _tile(f'{within:+.2f}' if pd.notna(within) else "n/a", f"selectivity in {pop}", em=True)
        + _tile(f'{brain:+.2f}' if pd.notna(brain) else "n/a", "brain-wide", neg=(pd.notna(brain) and brain < 0))
        + _tile("YES" if is_dual else "no", "dual-selective", em=is_dual)
        + _tile(str(len(drugs)), "FDA drugs"))
    hero = (
        '<div class="fda-rd-hero">'
        f'<div class="eyebrow">FDA drug target · {trait_label}</div>'
        f'<div class="title">{gene}</div>'
        f'<div class="desc">{tier_txt.capitalize()} in the <b>{pop}</b> dopamine population'
        f'{" and specific to dopamine neurons across the whole brain" if is_dual else ""}. '
        f'Primary FDA drug: <b style="text-transform:capitalize">{primary}</b>.</div>'
        f'<div class="fda-rd-tiles">{tiles}</div></div>')

    # FDA drugs with potency + action
    if drugs:
        cards = []
        for d in drugs:
            pot = f'<span class="fda-rd-pill grey" style="margin:0">{d["potency"]}</span>' if d.get("potency") else ""
            cards.append(
                f'<div class="fda-rd-drugcard"><div><div class="nm">{d["name"]}</div>'
                f'<div class="sub2">{d.get("moiety","")}</div></div>'
                f'<div style="margin-left:auto;display:flex;align-items:center;gap:8px">{pot}'
                f'<span class="act {d["act_cls"]}">{d["act"]}</span></div></div>')
        dsec = f'<div class="fda-rd-sech">FDA drugs targeting {gene} ({len(drugs)})</div>{"".join(cards)}'
    else:
        dsec = ('<div class="fda-rd-sech">FDA drugs</div>'
                '<div class="fda-rd-sub">No FDA-approved drug maps to this target under the '
                'curated primary-mechanism evidence.</div>')

    panels = _target_panels_html(gene, xspec, coupling, genetics, genetics_other, cov_state,
                                 region_prof, diseases, unavail, pop, trait_label)
    # CNS penetration (B3DB): one row per FDA drug that targets this gene. BBB class +
    # measured logBB, matched to each active moiety by exact stereochemical InChIKey.
    # Decisive for whether a target's drug can actually reach brain dopamine neurons.
    # `cns` is attached per drug in _target_body via _cns_for_moiety(mid).
    cns_rows = []
    for d in drugs:
        cns = d.get("cns") or {}
        if not (cns.get("bbb") or cns.get("logbb") is not None):
            continue
        chips = []
        for b in cns.get("bbb", []):
            grey = "" if b.upper().startswith("BBB+") else " grey"
            chips.append(f'<span class="fda-rd-pill{grey}">{b}</span>')
        if cns.get("logbb") is not None:
            n = cns.get("logbb_n", 1)
            suff = f' ({n} measurements)' if n and n > 1 else ''
            chips.append(f'<span class="fda-rd-pill grey">logBB {cns["logbb"]:+.2f}{suff}</span>')
        cns_rows.append(
            f'<div class="fda-rd-drugcard"><div><div class="nm">{d["name"]}</div></div>'
            '<div style="margin-left:auto;display:flex;align-items:center;flex-wrap:wrap;gap:4px">'
            f'{"".join(chips)}</div></div>')
    cns_sec = ""
    if cns_rows:
        cns_sec = ('<div class="fda-rd-sech">CNS penetration (B3DB)</div>'
                   + "".join(cns_rows) +
                   '<div class="fda-rd-sub" style="margin-top:4px">Blood-brain-barrier class and '
                   'measured logBB (log10 brain/blood ratio) for each FDA drug above, matched to the '
                   'active moiety by exact stereochemical InChIKey.</div>')
    return hero + panels + dsec + clinical_sec + cns_sec


_POLY_LABEL = {
    "not_interpretable_without_trait_direction_and_complete_portfolio":
        "polypharmacology not fully resolved",
    "interpretable": "polypharmacology resolved",
    "selective": "selective",
}


def _primary_results_html(value):
    try:
        outcomes = json.loads(str(value or "[]"))
    except (json.JSONDecodeError, TypeError):
        outcomes = []
    if not outcomes:
        return ""
    rows = []
    for outcome in outcomes:
        title = escape(str(outcome.get("title") or "Primary outcome"))
        units = escape(str(outcome.get("units") or ""))
        values = []
        for group, observed in (outcome.get("group_values") or {}).items():
            display = ", ".join(escape(str(item)) for item in observed)
            values.append(f'<b>{escape(str(group))}</b>: {display}')
        analyses = []
        for analysis in outcome.get("analyses") or []:
            groups = " vs ".join(escape(str(item)) for item in analysis.get("groups") or [])
            p_value = escape(str(analysis.get("p_value") or ""))
            method = escape(str(analysis.get("method") or ""))
            detail = " · ".join(
                item for item in (groups, f"p={p_value}" if p_value else "", method) if item
            )
            if detail:
                analyses.append(detail)
        rows.append(
            '<div class="rddline" style="margin:5px 0">'
            f'<span class="rdk">primary</span> <b>{title}</b>'
            f'{" · " + units if units else ""}'
            f'{"<br>" + " · ".join(values) if values else ""}'
            f'{"<br>" + " · ".join(analyses) if analyses else ""}</div>'
        )
    return (
        '<details class="fda-rd-tdetails" style="margin-top:5px">'
        f'<summary>Registered primary results ({len(rows)})</summary>'
        f'{"".join(rows)}</details>'
    )


def _trial_rows_html(trials):
    """Render frozen study-level ClinicalTrials.gov records without hiding misses."""
    rows = []
    for trial in trials or []:
        nct = str(trial.get("nct_id") or "").upper()
        title = escape(str(trial.get("study_title") or nct))
        phase = escape(str(trial.get("phase_label") or "Not applicable"))
        status = escape(str(trial.get("overall_status") or "unknown").replace("_", " ").title())
        outcome = escape(str(trial.get("outcome_status") or "unreported"))
        reason = escape(str(trial.get("outcome_reason") or ""))
        updated = escape(str(trial.get("last_update_post_date") or ""))
        result_label = f"posted result: {outcome}" if trial.get("has_results") else "no posted results"
        primary_results = _primary_results_html(trial.get("primary_outcomes_json"))
        link = (
            f'<a href="https://clinicaltrials.gov/study/{nct}" target="_blank" '
            f'style="color:#6b3fa0;font-weight:700">{nct} &#8599;</a>'
            if nct.startswith("NCT")
            else escape(nct)
        )
        rows.append(
            '<div class="fda-rd-mini" style="margin:6px 0">'
            f'<div class="k">{phase} · {status}</div>'
            f'<div class="v" style="font-size:12px">{title}</div>'
            f'<div class="s">{link} · {result_label}'
            f'{" · updated " + updated if updated else ""}'
            f'{"<br>" + reason if reason else ""}</div>'
            f'{primary_results}</div>'
        )
    return "".join(rows)


def _cns_summary_from_values(vals):
    """Parse B3DB cns_exposure `value` strings into a compact summary:
    distinct BBB class(es) and the median measured logBB (log10 brain/blood).
    Single source of truth for the drug dossier and the CNS filter/label."""
    out = {"bbb": [], "logbb": None, "logbb_n": 0}
    vals = [str(v) for v in vals if v is not None]
    out["bbb"] = sorted({v.split(";")[0].strip() for v in vals
                         if v.strip().upper().startswith("BBB")})
    logs = []
    for v in vals:
        if "logBB=" in v:
            try:
                logs.append(float(v.split("logBB=")[1].split()[0].rstrip(";")))
            except Exception:  # noqa: BLE001
                pass
    if logs:
        logs = sorted(set(logs))
        out["logbb"] = logs[len(logs) // 2]
        out["logbb_n"] = len(logs)
    return out


def _cns_label(cns):
    """B3DB blood-brain-barrier verdict for one moiety, as a display/filter label.
    Reported, never scored: a BBB- drug is shown as non-penetrant and can be filtered
    out, but nothing here reorders the shortlist. Absent B3DB record reads "CNS
    unknown" rather than being treated as non-penetrant."""
    if not cns or not (cns.get("bbb") or cns.get("logbb") is not None):
        return "CNS unknown"
    plus = any(b.upper().startswith("BBB+") for b in cns.get("bbb", []))
    minus = any(b.upper().startswith("BBB-") for b in cns.get("bbb", []))
    lb = cns.get("logbb")
    if lb is not None:
        plus = plus or lb > 0
        minus = minus or lb <= -0.5
    if plus and minus:
        return "CNS mixed"
    if plus:
        return "BBB+ penetrant"
    if minus:
        return "BBB- non-penetrant"
    return "CNS unknown"


def _drug_view_html(name, moiety_id, klass, targets, poly, dual_hits, products,
                    per_target_html="", pop="", trait_label="", indication="",
                    cns=None, dc_ctx=None, trial_ctx=None):
    inh = poly.get("n_targets_inhibition_only", 0)
    act = poly.get("n_targets_activation_only", 0)
    ntg = poly.get("n_targets", len(targets))
    raw_status = str(poly.get("polypharmacology_status", "") or "")
    status = _POLY_LABEL.get(raw_status, raw_status.replace("_", " "))
    benefit = str(poly.get("benefit_liability_status", "") or "").replace("_", " ")
    # substance_class is often a non-descriptive token ("reference"); only show real classes.
    klass_clean = (klass if klass and klass.lower() not in {"reference", "nan", "none", ""}
                   and len(klass) > 4 else "")
    lead = klass_clean or "FDA-approved active moiety"
    tiles = (_tile(str(int(ntg)) if pd.notna(ntg) else str(len(targets)), "known targets", em=True)
             + _tile(str(int(inh)) if pd.notna(inh) else "0", "inhibited")
             + _tile(str(int(act)) if pd.notna(act) else "0", "activated")
             + _tile(str(len(dual_hits)), "dual-selective here", em=bool(dual_hits)))
    hero = ('<div class="fda-rd-hero">'
            '<div class="eyebrow">FDA drug</div>'
            f'<div class="title" style="text-transform:capitalize">{name}</div>'
            f'<div class="desc">{lead}. Mechanistic targets, potencies and their '
            'directions below; the atlas links this drug through its selectively-expressed target(s).</div>'
            f'<div class="fda-rd-tiles">{tiles}</div></div>')
    ind_sec = ""
    if indication:
        ind_sec = ('<div class="fda-rd-sech">Approved indication</div>'
                   f'<div class="fda-rd-sub">{indication[:640]}</div>')
    trial_sec = ""
    if trial_ctx:
        rows = []
        for item in trial_ctx:
            nct = str(item.get("nct") or "")
            detail = f' · {item["detail"]}' if item.get("detail") else ""
            link = (f' · <a href="https://clinicaltrials.gov/study/{nct.upper()}" '
                    f'target="_blank" style="color:#6b3fa0">{nct.upper()} &#8599;</a>'
                    if nct.lower().startswith("nct") else "")
            studies = item.get("trials") or []
            studies_html = _trial_rows_html(studies)
            if studies_html:
                rows.append(
                    '<details class="fda-rd-tdetails">'
                    '<summary><span class="sgene">'
                    f'{escape(str(item["trait"]))}</span> '
                    f'<b>{escape(str(item["stage"]))}</b>{detail}{link}</summary>'
                    f'{studies_html}</details>'
                )
            else:
                rows.append('<div class="rddline"><span class="rdk">'
                            f'{escape(str(item["trait"]))}</span> '
                            f'<b>{escape(str(item["stage"]))}</b>{detail}{link}</div>')
        trial_sec = ('<div class="fda-rd-sech">Disease development concordance</div>'
                     + "".join(rows)
                     + '<div class="fda-rd-sub" style="margin-top:4px">FDA approval requires a '
                     'matched current single-moiety Drugs@FDA label indication. Trial phase, '
                     'recruitment, and posted primary-outcome status come from ClinicalTrials.gov. '
                     'Expand a disease to inspect every matched study and its registered primary '
                     'results in the frozen evidence table. Studies were found by systematic '
                     'ClinicalTrials.gov condition queries and linked to FDA moieties only by a '
                     'unique exact intervention alias; Open Targets clinical precedence supplies '
                     'additional links. Ambiguous and unmatched intervention names are not guessed. '
                     'No matched record is not proof of absence.</div>')
    # CNS penetration (B3DB): BBB class + measured logBB, matched to this moiety by
    # exact stereochemical InChIKey. Decisive for a brain therapeutic.
    cns_sec = ""
    if cns and (cns.get("bbb") or cns.get("logbb") is not None):
        chips = []
        for b in cns.get("bbb", []):
            grey = "" if b.upper().startswith("BBB+") else " grey"
            chips.append(f'<span class="fda-rd-pill{grey}">{b}</span>')
        if cns.get("logbb") is not None:
            n = cns.get("logbb_n", 1)
            suff = f' ({n} measurements)' if n and n > 1 else ''
            chips.append(f'<span class="fda-rd-pill grey">logBB {cns["logbb"]:+.2f}{suff}</span>')
        cns_sec = ('<div class="fda-rd-sech">CNS penetration (B3DB)</div>'
                   f'<div>{"".join(chips)}</div>'
                   '<div class="fda-rd-sub" style="margin-top:4px">Blood-brain-barrier class and '
                   'measured logBB (log10 brain/blood ratio), matched to this moiety by exact '
                   'stereochemical InChIKey.</div>')
    if targets:
        cards = []
        for t in targets:
            pot = (f'<span class="fda-rd-pill grey" style="margin:0">{t["potency"]}</span>'
                   if t.get("potency") else "")
            sub = ("dual-selective in " + t["dual"]) if t.get("dual") else "mechanistic target"
            cards.append(
                f'<div class="fda-rd-drugcard"><div><div class="nm" style="text-transform:none">{t["gene"]}</div>'
                f'<div class="sub2">{sub}</div></div>'
                f'<div style="margin-left:auto;display:flex;align-items:center;gap:8px">{pot}'
                f'<span class="act {t["act_cls"]}">{t["act"]}</span></div></div>')
        tsec = f'<div class="fda-rd-sech">Mechanistic targets ({len(targets)})</div>{"".join(cards)}'
    else:
        tsec = '<div class="fda-rd-sech">Targets</div><div class="fda-rd-sub">No curated target edges.</div>'
    # benefit / liability signal
    bl = ""
    if benefit:
        bcls = "amber" if "liab" in benefit.lower() else ("" if "benefit" in benefit.lower() else "grey")
        bl = ('<div class="fda-rd-sech">Polypharmacology signal</div>'
              f'<span class="fda-rd-pill {bcls}">{benefit}</span>'
              f'<span class="fda-rd-pill grey">{status or "coverage assessed"}</span>')
    # approved products (indications proxy: proprietary name · form · route · status)
    ps = ""
    if products:
        pcards = "".join(
            '<div class="fda-rd-mini">'
            f'<div class="v" style="text-transform:capitalize">{p.get("name", "")}</div>'
            f'<div class="s">{p.get("form", "")}{" · " + p["route"] if p.get("route") else ""}'
            f'{"<br>" + p["status"] if p.get("status") else ""}</div></div>' for p in products[:6])
        ps = (f'<div class="fda-rd-sech">Approved products ({len(products)})</div>'
              f'<div class="fda-rd-grid">{pcards}</div>')
    # item 3: the same per-target scientific panels the Target dossier shows, one
    # collapsible block per mechanistic target (selective/dual first, first expanded).
    pts = ""
    if per_target_html:
        scope = f' in {pop} · {trait_label}' if pop else ''
        pts = (f'<div class="fda-rd-sech" style="margin-top:18px">Per-target biology{scope}</div>'
               '<div class="fda-rd-sub" style="margin-bottom:8px">The full target-level evidence '
               '(selectivity, brain-region profile, cross-species, disease coupling &amp; genetics) for '
               'each of this drug&rsquo;s mechanistic targets. Click a target to expand.</div>'
               + per_target_html)
    # DrugCentral drug-disease relationships (indication / off-label / contraindication).
    # Jurisdiction is unresolved, so these are supporting context, kept visually and
    # semantically separate from the openFDA on-label "Approved indication" above.
    dc_sec = ""
    if dc_ctx and any(dc_ctx.get(k) for k in ("indication", "off_label", "contraindication")):
        rows = []
        for lab, key in (("Indication", "indication"), ("Off-label use", "off_label"),
                         ("Contraindication", "contraindication")):
            items = dc_ctx.get(key) or []
            if items:
                rows.append(f'<div class="fda-rd-sub" style="margin:3px 0"><b>{lab}:</b> '
                            f'{", ".join(items)}</div>')
        dc_sec = ('<div class="fda-rd-sech" style="margin-top:16px">DrugCentral relationships</div>'
                  + "".join(rows) +
                  '<div class="fda-rd-sub" style="margin-top:4px;font-style:italic">Drug-disease '
                  'relationships from DrugCentral. Regulatory jurisdiction is unresolved, so these '
                  'are supporting context, not verified FDA on-label approvals.</div>')
    return hero + ind_sec + trial_sec + cns_sec + tsec + bl + ps + dc_sec + pts


def _candidate_table_df(cands):
    """All candidate target-drug pairs with raw, independently sortable evidence."""
    ev_css = ('font-size:9px;font-weight:800;border-radius:4px;padding:1px 5px;'
              'margin-right:3px;white-space:nowrap')

    def _mech(m):
        if not m:
            return '<span style="color:#aeb7bd">–</span>'
        lab, cls = m
        col = {"inh": "#c0392b;background:#fdecec", "ag": "#1c8a4e;background:#e7f4ee"}.get(
            cls, "#5a6772;background:#eef1f4")
        return (f'<span style="font-size:9.5px;font-weight:800;border-radius:5px;'
                f'padding:2px 8px;color:{col}">{lab}</span>')

    def _dev(c):
        dev = str(c.get("dev_label", "") or "")
        if not dev or dev == "no drug":
            return '<span style="color:#aeb7bd">–</span>'
        hot = ("Phase" in dev or dev.startswith("Approved ·") or dev == "in trial")
        col = "#6b3fa0;background:#f3ecfb" if hot else "#7a8790;background:#eef1f4"
        return (f'<span style="font-size:9px;font-weight:800;border-radius:4px;padding:1px 6px;'
                f'color:{col}">{dev}</span>')

    def _cnsc(c):
        cl = str(c.get("cns_label", "") or "")
        if not cl or cl == "no drug":
            return '<span style="color:#aeb7bd">–</span>'
        col = ("#1c8a4e;background:#e7f4ee" if cl.startswith("BBB+") else
               "#c0392b;background:#fdecec" if cl.startswith("BBB-") else
               "#5a6772;background:#eef1f4")
        short = ("BBB+" if cl.startswith("BBB+") else "BBB-" if cl.startswith("BBB-")
                 else "mixed" if cl == "CNS mixed" else "n/a")
        return (f'<span style="font-size:9px;font-weight:800;border-radius:4px;padding:1px 6px;'
                f'color:{col}">{short}</span>')

    recs = []
    for c in cands:
        dual = (
            ' <span style="font-size:8px;font-weight:800;color:#fff;background:#27ae60;'
            'border-radius:4px;padding:1px 4px;vertical-align:middle">DUAL</span>'
            if c.get("is_dual")
            else ""
        )
        chips = []
        if c.get("genetics"):
            chips.append(f'<span style="{ev_css};color:#6b3fa0;background:#f3ecfb">GWAS</span>')
        if c.get("conserved"):
            chips.append(f'<span style="{ev_css};color:#5a6772;background:#eef1f4">mouse</span>')
        recs.append({
            "gene": c["gene"], "moiety": c.get("moiety") or "",
            "Target": f'<b>{c["gene"]}</b>{dual}',
            "Population": c["pop"],
            "Enrichment": round(float(c.get("within") or 0), 3),
            "DA pct": round(100 * float(c.get("score") or 0), 1),
            "Brain pct": (
                round(100 * float(c["brain_score"]), 1)
                if c.get("brain_score") is not None
                else np.nan
            ),
            "Joint pct": (
                round(100 * float(c["joint_score"]), 1)
                if c.get("joint_score") is not None
                else np.nan
            ),
            "FDA q": (
                round(float(c["wq"]), 4)
                if c.get("wq") is not None
                else np.nan
            ),
            "Vulnerability": (
                round(float(c["veff"]), 3)
                if c.get("veff") is not None
                else np.nan
            ),
            "Brain-wide": (
                round(float(c["brain"]), 3)
                if c.get("brain") is not None
                else np.nan
            ),
            "Mechanism": _mech(c.get("mech")),
            "Drug": (str(c.get("drug") or "").title()) or c.get("brand") or "–",
            "Development": _dev(c),
            "CNS": _cnsc(c),
            "Evidence": " ".join(chips),
        })
    return pd.DataFrame(
        recs,
        columns=[
            "gene", "moiety", "Target", "Drug", "Population", "Enrichment",
            "DA pct", "Brain pct", "Joint pct", "FDA q", "Vulnerability",
            "Brain-wide", "Mechanism", "Development", "CNS", "Evidence",
        ],
    )


# Reuses the existing .fda-rd-rchip.mx (green) / .mx.opp (red) styles. A verdict
# whose coupling sign could not be confirmed renders HOLLOW (.soft) in the same
# colour: the call still reads at a glance, the fill says how firm it is.
_MECH_VERDICT_CHIP = {"match": ("direction match", ""),
                      "opp": ("direction opposes", "opp")}


def _direction_rank(row):
    """Preference order when one drug has to represent a target.

    match > unresolved > opposes. An opposing drug is worse than an unknown one
    for standing in for the target: 58 shortlist targets carry both a matching
    and an opposing drug, and the split runs heavily the wrong way (AGTR1 in
    Anxa1 is 1 matching vs 10 opposing, NR3C1 in Calb1 is 1 vs 40). Ranking on
    clinical stage alone put the opposing drug on the card, because approved
    beats everything and direction was not consulted at all.
    """
    verdict = str(row.get("mech_verdict") or "")
    confident = bool(row.get("mech_sign_confident"))
    if verdict.startswith("match"):
        return 4 if confident else 3
    if verdict.startswith("opp"):
        return 0 if confident else 1
    return 2


def _candidate_card_html(c, index, rank_mode, drug_counts=None):
    """Compact top-candidate card showing the selected rank and raw evidence."""
    rank_values = {
        "Both axes": (c.get("joint_score"), "joint percentile"),
        "Within DA": (c.get("score"), "DA percentile"),
        "Brain-wide": (c.get("brain_score"), "brain percentile"),
    }
    rank_value, rank_label = rank_values[rank_mode]
    if rank_value is not None and pd.notna(rank_value):
        rank_text = f"{100 * float(rank_value):.0f}"
    else:
        # A missing joint rank is a RESULT, not a gap. The pipeline withholds it
        # when either axis is non-positive (rank_status
        # "nonpositive_joint_selectivity"); measured on this release, all 464
        # card-visible cases have brainwide_effect <= 0. Say that instead of
        # printing a bare "n/a", which reads as "we do not know".
        rank_text = "–"
        brain_effect = c.get("brain")
        if (rank_mode == "Both axes" and brain_effect is not None
                and pd.notna(brain_effect) and float(brain_effect) <= 0):
            # Only claim "DA-selective" for targets that actually cleared the
            # within-DA gate. 162 of the 464 rows carrying this label are tier
            # `borderline` (q between 0.05 and 0.10), i.e. they did NOT.
            rank_label = ("DA-selective, not brain-specific"
                          if c.get("within_selective")
                          else "not brain-specific")
        else:
            rank_label = f"no {rank_label}"
    dual = '<span class="du">DUAL</span>' if c.get("is_dual") else ""
    drug = str(c.get("drug") or "").title() or "No linked FDA drug"
    mechanism = c.get("mech")[0] if c.get("mech") else "mechanism unresolved"
    chips = []
    # Direction FIRST: whether this drug pushes the target the way the
    # trait coupling says you want is the most decision-relevant thing on the
    # card, and it was computed but never rendered here.
    verdict_chip = _MECH_VERDICT_CHIP.get(str(c.get("mech_verdict") or ""))
    if verdict_chip:
        label, css = verdict_chip
        confident = bool(c.get("mech_sign_confident"))
        soft = "" if confident else " soft"
        why = ("coupling sign confirmed by leave-one-donor-out and a CI "
               "excluding zero" if confident else
               "coupling sign not confirmed: the leave-one-donor-out refit "
               "flips it or cannot be computed at this donor count")
        chips.append(f'<span class="fda-rd-rchip mx {css}{soft}" '
                     f'title="{escape(why)}">{label}</span>')
    dev = str(c.get("dev_label") or "")
    if dev and dev != "no linked drug":
        chips.append(f'<span class="fda-rd-rchip trial">{escape(dev)}</span>')
    cns = str(c.get("cns_label") or "")
    if cns and cns != "no linked drug":
        chips.append(f'<span class="fda-rd-rchip">{escape(cns)}</span>')
    if c.get("genetics"):
        chips.append('<span class="fda-rd-rchip g">human genetics</span>')
    if c.get("conserved"):
        chips.append('<span class="fda-rd-rchip g">mouse conserved</span>')
    within = c.get("within")
    brain = c.get("brain")
    q_value = c.get("wq")
    within_text = (
        f"{float(within):+.3f}"
        if within is not None and pd.notna(within)
        else "not estimated"
    )
    brain_text = (
        f"{float(brain):+.3f}"
        if brain is not None and pd.notna(brain)
        else "not estimated"
    )
    q_text = (
        f"{float(q_value):.4g}"
        if q_value is not None and pd.notna(q_value)
        else "not estimated"
    )
    detail = (
        '<div class="fda-rd-rdetail"><div class="crhead">Raw ranking evidence</div>'
        f'<div class="rddline"><span class="rdk">within DA</span> '
        f'{within_text} · percentile {100 * float(c.get("score") or 0):.1f}</div>'
        f'<div class="rddline"><span class="rdk">brain-wide</span> '
        f'{brain_text}</div>'
        f'<div class="rddline"><span class="rdk">FDA-family q</span> '
        f'{q_text}</div>'
        f'<div class="rddline"><span class="rdk">drug mechanism</span> '
        f'{escape(mechanism)}</div></div>'
    )
    # One drug stands in for the target, but 62% of shortlist targets have more
    # than one (median 2, max 45). State the denominator so a 1-of-45 case is
    # not read as "this is the drug for this target".
    total_drugs, matching_drugs = (drug_counts or (0, 0))
    if total_drugs > 1:
        matched = (f" · {matching_drugs} direction-matching"
                   if matching_drugs else " · none direction-matching")
        provenance = (
            f'<div class="fda-rd-rprov">showing 1 of {total_drugs} FDA drugs'
            f'{matched}</div>'
        )
    else:
        provenance = ""
    return (
        '<details class="fda-rd-rcard"><summary>'
        f'<div class="rt"><span class="rk">{index}</span>'
        f'<span class="gn">{escape(str(c["gene"]))}{dual}</span>'
        f'<span class="sc"><b>{rank_text}</b><small>{rank_label}</small></span></div>'
        f'<div class="fda-rd-rthesis"><b>{escape(drug)}</b> · '
        f'{escape(mechanism)} · {escape(str(c["pop"]))}</div>'
        f'{provenance}'
        f'<div class="fda-rd-rchips">{"".join(chips)}</div></summary>'
        f'{detail}</details>'
    )


def _fig_layout(fig, height):
    fig.update_layout(
        height=height, margin=dict(l=54, r=20, t=20, b=44),
        plot_bgcolor="white", paper_bgcolor="white",
        font=dict(family="Inter, -apple-system, sans-serif", size=12, color="#2c3a42"),
        showlegend=False,
    )
    fig.update_xaxes(showgrid=True, gridcolor="#eef2f4", zeroline=False)
    fig.update_yaxes(showgrid=True, gridcolor="#eef2f4", zeroline=False)
    return fig


def _vulnerability_forest(vt: pd.DataFrame, focal_pops, trait_label: str) -> go.Figure:
    """Ranked per-population scDRS effect with donor-aware CIs. Focal populations
    are emphasised; the rest are context."""
    if vt.empty:
        return _empty_plot("No scDRS effects for this selection", 360)
    vt = vt.iloc[::-1]  # so the top-effect population is at the top of a barh
    focal = set(focal_pops or [])
    colors, opac = [], []
    for pop in vt["population_id"].astype(str):
        fam = pop.split(":")[0].split("/")[0]
        base = FAMILY_COLOR.get(fam, "#8a97a0")
        colors.append(base)
        opac.append(1.0 if (not focal or pop in focal) else 0.4)
    fig = go.Figure()
    fig.add_shape(type="line", x0=0, x1=0, y0=-0.5, y1=len(vt) - 0.5,
                  line=dict(color="#9aa6ad", width=1))
    fig.add_trace(go.Bar(
        y=vt["population_id"].astype(str), x=vt["effect"], orientation="h",
        marker=dict(color=colors, opacity=opac),
        error_x=dict(type="data", symmetric=False,
                     array=vt["ci_high"] - vt["effect"],
                     arrayminus=vt["effect"] - vt["ci_low"],
                     color="#5b6870", thickness=1.1, width=3),
        customdata=vt["population_id"].astype(str),
        hovertemplate="%{y}: effect %{x:.2f}<extra></extra>",
    ))
    _fig_layout(fig, max(300, 42 + 26 * len(vt)))
    fig.update_xaxes(title_text=f"{trait_label} scDRS effect (donor-aware, +/- CI)")
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(margin=dict(l=140, r=20, t=16, b=44))
    return fig


def _tiered_landscape(block: pd.DataFrame, focal_label: str) -> go.Figure:
    """Dual-selectivity scatter: within-focal (x) vs brain-wide (y), coloured by
    tier. The top-right quadrant is the prize; the grey cloud is context."""
    if block.empty:
        return _empty_plot("No measurable targets for this population", 420)
    est = block[block["estimable"]].copy()
    if est.empty:
        return _empty_plot("No estimable targets for this population", 420)
    fig = go.Figure()
    fig.add_shape(type="rect", x0=0, x1=est["within_da_effect"].max() * 1.05 + 0.5,
                  y0=0, y1=max(est["brainwide_effect"].max() * 1.05, 0.5),
                  fillcolor="#eafaf3", opacity=0.5, line_width=0, layer="below")
    fig.add_shape(type="line", x0=0, x1=0, y0=est["brainwide_effect"].min() * 1.05,
                  y1=max(est["brainwide_effect"].max() * 1.05, 0.5),
                  line=dict(color="#c3ccc8", dash="dash", width=1))
    fig.add_shape(type="line", y0=0, y1=0, x0=est["within_da_effect"].min() * 1.05,
                  x1=est["within_da_effect"].max() * 1.05 + 0.5,
                  line=dict(color="#c3ccc8", dash="dash", width=1))
    for tier in ("broad", "borderline", "selective", "brain_specific",
                 "dual_candidate", "dual"):
        d = est[est["tier"].eq(tier)]
        if d.empty:
            continue
        big = tier in ("dual", "dual_candidate", "brain_specific")
        mid = tier == "borderline"
        fig.add_trace(go.Scatter(
            x=d["within_da_effect"], y=d["brainwide_effect"], mode="markers",
            marker=dict(size=13 if tier == "dual" else
                        (11 if tier == "dual_candidate" else (8 if (big or mid) else 6)),
                        color=TIER_COLOR[tier],
                        line=dict(width=1.4 if tier == "dual" else (1 if mid else 0),
                                  color="#fff"),
                        opacity=0.9 if (big or mid) else 0.55),
            customdata=d["human_gene"],
            hovertemplate="%{customdata}: within %{x:.2f}, brain %{y:.2f}<extra></extra>",
        ))
    # Persistent labels follow one reproducible rule. All other points remain
    # identifiable on hover.
    joint_rank = pd.to_numeric(
        est.get("dual_selectivity_rank", pd.Series(np.nan, index=est.index)),
        errors="coerce",
    )
    if joint_rank.notna().any():
        cand = (
            est.assign(_label_rank=joint_rank)
            .sort_values(
                ["_label_rank", "human_gene"],
                ascending=[True, True],
                kind="stable",
            )
            .head(5)
        )
    else:
        within_rank = pd.to_numeric(
            est.get("within_da_percentile", est["within_da_effect"]),
            errors="coerce",
        )
        cand = (
            est.assign(_label_rank=within_rank)
            .sort_values(
                ["_label_rank", "human_gene"],
                ascending=[False, True],
                kind="stable",
            )
            .head(5)
        )
    label_offsets = [
        (46, -34),
        (52, 30),
        (-50, -38),
        (-56, 30),
        (0, -58),
    ]
    for offset, (_, r) in zip(label_offsets, cand.iterrows()):
        x, y = float(r["within_da_effect"]), float(r["brainwide_effect"])
        is_dual = bool(r.get("is_dual"))
        name = f'<b>{r["human_gene"]}</b>' if is_dual else str(r["human_gene"])
        rt = str(r.get("tier", ""))
        lcol = ("#27ae60" if is_dual
                else (TIER_COLOR.get(rt, "#5a6672") if rt == "borderline"
                      else "#5a6672"))
        fig.add_annotation(x=x, y=y, text=name, showarrow=True,
                           ax=offset[0], ay=offset[1],
                           arrowcolor=lcol, arrowwidth=0.8, arrowhead=0,
                           bgcolor="rgba(255,255,255,.88)",
                           borderpad=2,
                           font=dict(size=10, color=lcol))
    _fig_layout(fig, 430)
    fig.update_xaxes(title_text=f"{focal_label} selectivity vs rest of DA  →")
    fig.update_yaxes(title_text="brain-specific effect  →")
    return fig


def _has_brainwide(block: pd.DataFrame) -> bool:
    """Whether this context contains an actually estimated brain-wide axis."""
    if block.empty or "brainwide_effect" not in block:
        return False
    measured = pd.to_numeric(block["brainwide_effect"], errors="coerce").notna()
    if "brainwide_status" in block:
        measured &= block["brainwide_status"].astype(str).eq("estimated")
    return bool(measured.any())


def _ranked_candidates(block: pd.DataFrame, sig_mode: str) -> pd.DataFrame:
    """Candidate membership shared by Disease, Shortlist, and clinical context."""
    return A.ranked_selective(
        block, sig_mode=sig_mode, top=None,
        include_tiers=("dual_candidate", "borderline"))


def _within_da_landscape(block: pd.DataFrame, focal_label: str) -> go.Figure:
    """One-axis landscape for species without a computed brain-wide contrast."""
    if block.empty:
        return _empty_plot("No measurable targets for this population", 420)
    measured = block[pd.to_numeric(block["within_da_effect"], errors="coerce").notna()].copy()
    if measured.empty:
        return _empty_plot("No within-DA estimates for this population", 420)
    measured = measured.sort_values("within_da_effect", ascending=False, kind="stable")
    colors = np.where(measured["within_da_effect"] > 0, "#4b9b78", "#9aa6ad")
    fig = go.Figure(go.Scatter(
        x=measured["within_da_effect"],
        y=np.zeros(len(measured)),
        mode="markers",
        marker=dict(size=9, color=colors, opacity=0.75,
                    line=dict(width=0.7, color="#fff")),
        customdata=measured["human_gene"],
        hovertemplate="%{customdata}: descriptive within-DA %{x:.2f}<extra></extra>",
    ))
    if "within_da_percentile" in measured:
        measured["_label_rank"] = pd.to_numeric(
            measured["within_da_percentile"], errors="coerce")
        labels = measured.sort_values(
            ["_label_rank", "human_gene"],
            ascending=[False, True],
            kind="stable",
        ).head(5)
    else:
        labels = measured.head(5)
    for i, (_, row) in enumerate(labels.iterrows()):
        fig.add_annotation(x=float(row["within_da_effect"]), y=0,
                           text=str(row["human_gene"]), showarrow=False,
                           yshift=12 if i % 2 == 0 else -12,
                           yanchor="bottom" if i % 2 == 0 else "top",
                           font=dict(size=10, color="#5a6672"))
    _fig_layout(fig, 310)
    fig.add_shape(type="line", x0=0, x1=0, y0=-0.16, y1=0.16,
                  line=dict(color="#c3ccc8", dash="dash", width=1))
    fig.update_xaxes(title_text=f"{focal_label} selectivity vs rest of DA  →")
    fig.update_yaxes(visible=False, range=[-0.2, 0.2])
    fig.add_annotation(
        x=1, y=1.02, xref="paper", yref="paper", showarrow=False,
        xanchor="right", text="labels = top 5 by within-DA rank",
        font=dict(size=10, color="#5a6672"),
    )
    return fig


def build_fda_atlas_tab(data, widgets=None, callbacks=None, cfg=None):
    """Disease-first FDA atlas workspace, mounted inside the explorer tab."""
    directory = _release_dir(cfg)
    if directory is None:
        return pn.Column(pn.pane.HTML(_CSS), pn.pane.Markdown(
            "### FDA-scDRS atlas data are unavailable\n"
            "Set `FDA_ATLAS_V2_DIR` to the versioned release directory."))
    w = widgets or {}
    release = AtlasRelease(directory)
    atlas_state = AtlasState(hierarchy="family")

    def _tbl(name, filters=None):
        """Read a manifest or release-identity-validated evidence table.

        Derived tables without a release_id retain the direct immutable-file
        path used by their dedicated builders.
        """
        path = Path(directory) / f"{name}.parquet"
        if not path.is_file():
            return pd.DataFrame()
        try:
            if name in release.inspection.available_tables:
                return release.read_table(name, filters=filters).to_pandas()
            if "release_id" in pq.ParquetFile(path).schema_arrow.names:
                return pd.DataFrame()
            stat = path.stat()
            frame = _cached_auxiliary_parquet(
                str(path.resolve()),
                stat.st_size,
                stat.st_mtime_ns,
                _freeze_filters(filters),
            )
            return frame.copy()
        except Exception:  # noqa: BLE001
            return pd.DataFrame()

    # Within-DA and brain-wide selectivity are TRAIT-INVARIANT: the release repeats
    # the identical rows for all ten traits. `selectivity` is therefore loaded as the
    # single pd slice (see the read_table filter below), so anything querying it must
    # use this key rather than the user's current disease. `_model_evidence_map` used
    # an unbound `trait_id` here; the resulting NameError was swallowed by a bare
    # `except Exception`, leaving an empty frame that rendered every target in every
    # population as "mouse/rhesus not evaluable".
    SELECTIVITY_TRAIT = "pd"

    selectivity_columns = [
        "species", "trait_id", "population_id", "target_id", "human_gene",
        "within_da_effect", "within_da_ci_low", "within_da_ci_high",
        "within_da_detection_difference", "within_da_n_common_donors",
        "within_da_focal_detection", "within_da_p_value", "within_da_q_value",
        "within_da_percentile", "brainwide_percentile", "within_da_status", "brainwide_effect",
        "brainwide_p_value", "brainwide_q_value", "brainwide_status",
        "dual_selectivity_score", "dual_selectivity_rank", "rank_status",
    ]
    # Expression selectivity is disease-independent and is repeated identically for
    # every trait in the release contract. Load one canonical slice instead of ten
    # duplicate copies; disease-specific vulnerability, coupling, genetics, and trials
    # remain selected below from their own trait-indexed tables.
    selectivity = A.exclude_branch_populations(
        release.read_table(
            "target_population_selectivity",
            columns=selectivity_columns,
            filters=[("trait_id", "==", "pd")],
        ).to_pandas()
    )
    selectivity = A.add_atlas_global_q(selectivity)   # atlas-wide global-family FDR (computed once)
    selectivity = A.add_hierarchical_q(selectivity)   # populations-then-genes FDR (Benjamini-Bogomolov)
    effects = A.exclude_branch_populations(_read(
        release, "scdrs_population_effects",
        columns=[
            "species", "trait_id", "hierarchy_level", "population_id",
            "analysis_role", "is_primary_cohort", "effect", "ci_low", "ci_high",
            "n_donors", "n_cells", "status",
        ],
    ))
    leads = A.exclude_branch_populations(_read(
        release, "trait_population_leads",
        columns=[
            "species", "trait_id", "hierarchy_level", "population_id",
            "analysis_role", "lead_status",
        ],
    ))
    percell = _tbl("scdrs_percell_browser")  # per-cell scDRS + subtype (unsupervised mode)
    # Cross-species conservation LABELS (conserved / conserved_candidate / unresolved_or
    # _divergent), 511 genes = 504 reciprocal 1:1 + 7 paralog-pooled. Same classifier the
    # manuscript uses, so the dossier verdict and the paper can never disagree. Derived
    # product fetched by entrypoint.sh alongside the manifest-validated release tables.
    conservation = _tbl("crossspecies_conservation")
    rhesus_conservation = _tbl("rhesus_conservation")
    edges = _read(release, "drug_target_edges")
    moieties = _read(release, "active_moieties")
    primary_edges = edges[
        edges["evidence_tier"].astype(str).isin(PRIMARY_MECHANISM_TIERS)
        & edges["primary_target_annotation"].astype(bool)
        & edges["evidence_kind"].astype(str).eq("direct_mechanism")
        & edges["target_scope"].astype(str).eq("single_protein")
    ].copy() if not edges.empty else pd.DataFrame()

    # Per-trait disease context (GWAS study, fine-mapped loci) for the Step-1 caption.
    disease_ctx = {}
    _cov = _tbl("open_targets_genetics_trait_coverage")
    _loci = _tbl("open_targets_genetics_loci")
    _loci_n = (_loci.groupby("trait_id").size().to_dict() if not _loci.empty else {})
    if not _cov.empty:
        for _, _r in _cov.iterrows():
            _t = str(_r.get("trait_id"))
            disease_ctx[_t] = {
                "disease_id": str(_r.get("disease_id") or ""),
                "pmid": str(_r.get("pinned_pubmed_id") or ""),
                "n_loci": int(_loci_n.get(_t, 0)),
            }
    # Genetics coverage per trait (item 2 empty-state): evidence_status + how many
    # FDA-drug targets carry any credible-set / coloc evidence for that trait.
    gcov_map = {}
    _gcov = _tbl("open_targets_genetics_evidence_coverage")
    if not _gcov.empty:
        for _, _r in _gcov.iterrows():
            gcov_map[str(_r.get("trait_id"))] = (
                str(_r.get("evidence_status") or ""),
                int(pd.to_numeric(_r.get("n_fda_targets_with_evidence"), errors="coerce") or 0))

    # gene -> primary FDA drug (lowercase generic), for the ranked table.
    drugs_map = {}
    # Every (FDA drug -> target) pair, so the Drug rail is searchable by drug name
    # and a click opens THAT drug (60% of targets carry >1 primary drug).
    drug_pairs = pd.DataFrame(columns=["Drug", "Target", "Moiety"])
    if not primary_edges.empty:
        _names = moieties[["moiety_id", "preferred_name"]].drop_duplicates("moiety_id")
        _m = primary_edges.merge(_names, on="moiety_id", how="left")
        _m["preferred_name"] = _m["preferred_name"].fillna(_m["source_drug_name"])
        for _gene, _grp in _m.groupby(_m["human_gene"].astype(str)):
            _nm = _grp["preferred_name"].dropna().astype(str)
            if len(_nm):
                drugs_map[_gene] = sorted(_nm.str.lower().unique())[0]
        _dp = _m[["preferred_name", "human_gene", "moiety_id"]].dropna(subset=["preferred_name"]).copy()
        _dp["Drug"] = _dp["preferred_name"].astype(str).str.title()
        _dp["Target"] = _dp["human_gene"].astype(str)
        _dp["Moiety"] = _dp["moiety_id"].astype(str)
        drug_pairs = (_dp[["Drug", "Target", "Moiety"]].drop_duplicates()
                      .sort_values(["Drug", "Target"]).reset_index(drop=True))

    # Unified "focus" search index (item 5): one flat option list of labelled genes
    # AND drugs, so typing a gene OR a drug both work. A drug label carries its target
    # ("DRUG · Eprosartan → AGTR1") so the resolved gene is visible before picking;
    # picking a drug opens THAT drug's dossier (via its moiety), not the target's
    # alphabetical-first drug. Every drug target is a measurable gene (restrict-safe).
    _omni_genes = sorted(selectivity["human_gene"].dropna().astype(str).unique())
    _omni_map = {}
    _omni_aliases = {}
    _omni_options = []
    for _g in _omni_genes:
        _lbl = f"GENE · {_g}"
        _payload = ("gene", _g, None)
        _omni_map[_lbl] = _payload
        _omni_aliases[_lbl.casefold()] = _payload
        _omni_aliases[_g.casefold()] = _payload
        _omni_options.append(_lbl)
    if not drug_pairs.empty:
        for _r in drug_pairs.itertuples(index=False):
            _lbl = f"DRUG · {_r.Drug} → {_r.Target}"
            if _lbl not in _omni_map:
                _payload = ("drug", str(_r.Target), str(_r.Moiety))
                _omni_map[_lbl] = _payload
                _omni_aliases[_lbl.casefold()] = _payload
                _omni_aliases.setdefault(str(_r.Drug).casefold(), _payload)
                _omni_options.append(_lbl)

    species_values = [v for v in ("human", "mouse", "macaque")
                      if v in set(selectivity["species"].astype(str))]
    # Only canonical family and terminal subtype units are exposed or tested in the app.
    # `Anxa1` remains available as its named Tafa1+Vcan aggregate.
    HIER = {"Family": "family", "Subtype": "leaf"}

    # House-aligned inputs: bare-Select look (1.5px #e2e8f0, green focus ring)
    # matching the canonical tabs (layout.py .bk-input spec), Inter throughout.
    _HFONT = "Inter,-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif"
    inp_css = [
        f":host{{--fdafont:{_HFONT}}}",
        ":host .bk-input{height:34px!important;border:1.5px solid #e2e8f0!important;border-radius:8px!important;"
        "background:#fff!important;font-family:var(--fdafont)!important;font-weight:600!important;"
        "font-size:13.5px!important;color:#1a1a2e!important;padding:0 12px!important;cursor:pointer!important}",
        ":host .bk-input:hover{border-color:#cbd5e1!important}",
        ":host .bk-input:focus{border-color:#27ae60!important;box-shadow:0 0 0 3px rgba(39,174,96,.12)!important;outline:none!important}"]
    # House segmented toggle: white/grey inactive, green-gradient active (matches
    # the main-view scrubbers), the canonical "colored toggle" recipe.
    seg_css = [
        f":host{{--fdafont:{_HFONT}}}",
        ":host .bk-btn-group{gap:5px!important;height:34px!important}",
        # nowrap + trimmed padding so the *active* (heavier) label never clips its
        # last glyph ("Huma|n" / "Famil|y"); active weight is 650, not 700, so the
        # active button's text width matches the space the group allotted it.
        ":host .bk-btn{border:1.5px solid #e2e8f0!important;border-radius:8px!important;background:#fff!important;"
        "color:#4a5568!important;font-family:var(--fdafont)!important;font-size:12.5px!important;"
        "font-weight:600!important;padding:0 14px!important;white-space:nowrap!important;overflow:visible!important;"
        "box-shadow:none!important;transition:all .12s!important}",
        ":host .bk-btn:hover{border-color:#cbd5e1!important;color:#27ae60!important}",
        # active keeps weight 600 (green fill + white text is the cue) so its label is
        # the SAME width as inactive and never eats the padding edge-to-edge.
        ":host .bk-btn.bk-active,:host .bk-btn.bk-active:hover{color:#fff!important;border-color:#27ae60!important;"
        "background:linear-gradient(135deg,#2ecc71,#27ae60)!important;font-weight:600!important;"
        "box-shadow:0 2px 6px rgba(39,174,96,.28)!important}"]

    # name="" on the selects: the uppercase _ctrl micro-label is the ONLY label
    # (Panel's own "Disease"/"Focal population" name would double it). Widths are
    # sized so all five controls fit on one row at laptop widths (>=1366px).
    # `trait` remains the internal disease cursor. The visible context selector
    # below also offers Anatomy only without forcing a fake disease into scDRS,
    # coupling, or genetics lookups.
    trait = pn.widgets.Select(name="",
                              options={label: key for key, label in TRAITS.items()},
                              value="pd", width=176, stylesheets=inp_css)
    # Widths tuned so all five Step-1 controls fit on one row at laptop widths
    # (>=1366px); the active-glyph clipping is handled by seg_css (padding/weight/
    # nowrap), NOT by widening these, so they stay compact and don't force a wrap.
    species = pn.widgets.RadioButtonGroup(
        name="", options={"Human": "human", "Mouse": "mouse",
                           "Rhesus": "macaque"},
        value="human", button_style="outline", stylesheets=seg_css, width=228)
    resolution = pn.widgets.RadioButtonGroup(
        name="", options=HIER, value="family", button_style="outline",
        stylesheets=seg_css, width=222)
    focal_mode = pn.widgets.RadioButtonGroup(
        name="", options=["Labeled", "Unsupervised"],
        value="Labeled", button_style="outline", stylesheets=seg_css, width=196)
    focal = pn.widgets.Select(name="", options=[], width=170,
                              stylesheets=inp_css)
    model_species = pn.widgets.RadioButtonGroup(
        name="",
        options={"Mouse": "mouse", "Rhesus": "macaque", "Both": "both"},
        value="both", button_style="outline", stylesheets=seg_css, width=238)
    # Unsupervised-mode controls (shown only when focal_mode == Unsupervised).
    # Subtype-level is the DEFAULT: the per-cell scDRS is graded (unimodal, no FDR
    # -significant cells in controls), so a per-cell cut is arbitrary; the robust
    # unit is the subtype (which subtypes carry CI-positive mean risk).
    granularity = pn.widgets.RadioButtonGroup(
        name="Granularity", options=["Subtype-level", "Cell-level"],
        value="Subtype-level", button_style="outline", stylesheets=seg_css, width=230)
    manual_subtypes = pn.widgets.MultiChoice(
        name="", options=[], value=[], width=330, stylesheets=inp_css,
        placeholder="or hand-pick subtypes")
    context = pn.widgets.Select(
        name="",
        options={"Anatomy only": "none", **{label: key for key, label in TRAITS.items()}},
        value="pd", width=210, stylesheets=inp_css)
    threshold = pn.widgets.FloatSlider(
        name="scDRS cutoff", start=0.0, end=3.0, step=0.01, value=1.0, width=230)
    # Step-2 (labeled, family): show the Anxa1 aggregate alongside the full Sox6
    # family. Anxa1 is Sox6:Tafa1 + Sox6:Vcan; it never replaces or subtracts Sox6.
    anxa1_toggle = pn.widgets.Toggle(
        name="Show Anxa1 aggregate", value=True, width=178, height=28, stylesheets=[
            f":host{{--fdafont:{_HFONT}}}",
            ":host .bk-btn{border:1.5px solid #e2e8f0!important;border-radius:999px!important;"
            "background:#fff!important;color:#64748b!important;font-family:var(--fdafont)!important;"
            "font-size:11px!important;font-weight:700!important;padding:0 12px!important;box-shadow:none!important}",
            ":host .bk-btn.bk-active{color:#fff!important;border-color:#122a52!important;"
            "background:#122a52!important}"])
    # Step-2 risk scale: the donor-paired "vs rest of DA" contrast (default, better
    # powered) vs the additive "raw scDRS" per-subtype level (Anxa1 > full Sox6 >
    # Sox6-non-Anxa1, but not donor-paired so wider CIs).
    scale_mode = pn.widgets.RadioButtonGroup(
        name="", options={"vs rest of DA": "effect", "raw scDRS": "raw"},
        value="effect", button_style="outline", stylesheets=seg_css, width=222)
    # One pre-specified inference family drives the public atlas. Alternative
    # p/q columns remain in the downloadable release, but exposing them as a UI
    # toggle implied that they changed discovery membership when they did not.
    SIG_MODE = "fda_fdr"
    # Item C: configurable off-target region filter. Multi-pick brain regions the target
    # must be "clean" in (focal DA higher than the region). Empty = no filter (default).
    region_filter = pn.widgets.MultiChoice(
        name="", options=[], value=[], width=520, stylesheets=inp_css,
        placeholder="off-target regions that must be clean (optional)")
    view = pn.widgets.RadioButtonGroup(
        name="View", options=["Disease", "Shortlist", "Target", "Drug"],
        value="Disease", button_style="outline", stylesheets=seg_css, width=430)
    # Auto-follow: ONE aesthetic toggle button; its label carries what the 3D map is
    # showing (set in update_crumb). Green when following, muted white when paused.
    autofollow = pn.widgets.Toggle(
        name="Auto-follow UMAP", value=True, width=286, height=34, stylesheets=[
            f":host{{--fdafont:{_HFONT}}}",
            ":host .bk-btn{border:1.5px solid #e2e8f0!important;border-radius:8px!important;"
            "background:#fff!important;color:#64748b!important;font-family:var(--fdafont)!important;"
            "font-size:12.5px!important;font-weight:600!important;padding:0 15px!important;"
            "box-shadow:none!important;white-space:nowrap!important;overflow:hidden!important;"
            "text-overflow:ellipsis!important}",
            ":host .bk-btn.bk-active{color:#fff!important;border-color:#27ae60!important;"
            "background:linear-gradient(135deg,#2ecc71,#27ae60)!important;"
            "box-shadow:0 2px 8px rgba(39,174,96,.28)!important}"])
    target = pn.widgets.AutocompleteInput(
        name="", options=[], case_sensitive=False, restrict=True,
        min_characters=1, placeholder="type a gene to focus…", width=230,
        stylesheets=inp_css)
    # Unified gene+drug search shown in the header; drives the internal `target`
    # cursor (+ opens the Drug view for a drug pick). `target` stays gene-only.
    omni = pn.widgets.AutocompleteInput(
        name="", options=_omni_options, case_sensitive=False, restrict=False,
        # Every option is prefixed ("GENE · AGTR1", "DRUG · Eprosartan → AGTR1"),
        # so bokeh's default search_strategy="starts_with" matched nothing unless
        # you literally typed "GENE"/"DRUG" first: typing AGTR1 or Eprosartan
        # returned zero suggestions. Substring matching is what makes a prefixed
        # option list searchable at all. min_characters=2 because with
        # "includes" a single letter matches most of the ~530 gene options.
        search_strategy="includes",
        min_characters=2, placeholder="gene or drug…", width=300, stylesheets=inp_css)

    state = {"block": pd.DataFrame(), "focal_pops": [], "umap_label": "follows selection",
             "autofollow": True, "manual_color": None}

    # The webapp's default (categorical) coloring – captured at build so turning
    # auto-follow OFF can snap the 3D map back to it (HMoE subtype on the human
    # browser), instead of leaving it frozen on the last gene/scDRS colour.
    _FOCUS_MODES = {"Gene", "Co-expression", "scDRS", "Gene Set", "QC"}
    def _default_color_mode():
        cm = w.get("color_mode")
        if cm is None:
            return None
        v = cm.value
        if v not in _FOCUS_MODES:
            return v
        opts = list(cm.options) if not isinstance(cm.options, dict) else list(cm.options)
        for o in opts:
            if o not in _FOCUS_MODES:
                return o
        return v
    state["default_color_mode"] = _default_color_mode()
    state["last_user_color"] = None   # last non-FDA colouring the user picked

    # Track the user's own colour choices so turning auto-follow off can restore the
    # LAST non-FDA colouring they set (else the startup default). Our own writes
    # (gene/scDRS/restore) are guarded by _own_color and ignored here.
    def _track_user_color(event):
        if state.get("_own_color"):
            return
        if event.new not in _FOCUS_MODES:
            state["last_user_color"] = event.new
    if "color_mode" in w:
        w["color_mode"].param.watch(_track_user_color, "value")

    # ---- shared-UMAP auto-follow (a real toggle, not the old silent banner) ----
    def send_scdrs():
        if state.get("_suppress_umap") or not state.get("autofollow"):
            return
        if species.value != "human":
            state["umap_label"] = "human cells only"
            return
        if "scdrs_trait" in w:
            w["scdrs_trait"].value = trait.value
        if "color_mode" in w:
            w["color_mode"].value = "scDRS"
        state["umap_label"] = f"{TRAITS[trait.value]} scDRS"

    def send_gene(gene, manual=False):
        # manual=True is a FOCUS-bar pin: it writes even while auto-follow is paused
        # (that IS the manual override). Auto callers keep the auto-follow gate.
        if state.get("_suppress_umap"):
            return
        if not manual and not state.get("autofollow"):
            return
        gene = str(gene or "").strip().upper()
        if not gene or species.value != "human":
            return
        if "gene_input" in w:
            w["gene_input"].value = gene
        if "color_mode" in w:
            w["color_mode"].value = "Gene"
        state["umap_label"] = f"{gene} expression"

    def follow_umap():
        """View-aware recolor of the shared 3D UMAP (auto-follow only). Disease view
        -> trait scDRS; Target/Drug/Shortlist -> the current/top target gene. Single
        dispatcher so a population/disease/view change never leaves the map on a stale
        signal (e.g. the previous gene) and send_scdrs()/send_gene() never race."""
        if state.get("_suppress_umap") or not state.get("autofollow"):
            return
        if (
            view.value == "Disease"
            and context.value != "none"
            and species.value == "human"
        ):
            send_scdrs()
        else:
            send_gene(target.value)

    # ---- derive focal populations ---------------------------------------
    def compute_focal():
        avail = A.populations_with_selectivity(selectivity, species.value)
        if focal_mode.value == "Unsupervised":
            ids = A.unsupervised_leader_set(leads, effects, species=species.value,
                                            trait=trait.value, hierarchy=resolution.value)
            usable = [p for p in ids if p in avail]
            focal.options = ids or []
            focal.value = (usable or ids or [None])[0]
            state["focal_pops"] = ids
            # options for the hand-pick multiselect = the DA subtypes (leaf level)
            vt_leaf = A.vulnerability_table(effects, species=species.value,
                                            trait=trait.value, hierarchy="leaf")
            manual_subtypes.options = (vt_leaf["population_id"].astype(str).tolist()
                                       if not vt_leaf.empty else [])
        else:
            labeled = A.labeled_focus_populations(species=species.value,
                                                  selectivity=selectivity, effects=effects,
                                                  hierarchy=resolution.value,
                                                  trait=(
                                                      None
                                                      if context.value == "none"
                                                      else trait.value
                                                  ))
            state["labeled"] = labeled
            opts = list(labeled.keys())
            focal.options = opts
            if focal.value not in opts:
                focal.value = "Sox6" if "Sox6" in opts else (opts[0] if opts else None)
            fam = labeled.get(focal.value, {})
            state["focal_pops"] = fam.get("populations", [focal.value] if focal.value else [])

    def selectivity_population():
        """The population id used for the Step-3 landscape (must have selectivity)."""
        avail = A.populations_with_selectivity(selectivity, species.value)
        for p in state["focal_pops"]:
            if p in avail:
                return p
        # labeled family maps directly
        return focal.value if focal.value in avail else None

    # ---- panes ----------------------------------------------------------
    crumb = pn.pane.HTML("", sizing_mode="stretch_width", stylesheets=[_RD_CSS])
    mapbar = pn.pane.HTML("", width=220, stylesheets=[_RD_CSS])
    vuln_plot = pn.pane.HTML("", sizing_mode="stretch_width", stylesheets=[_RD_CSS])
    vuln_take = pn.pane.HTML("", sizing_mode="stretch_width", stylesheets=[_RD_CSS])
    cutoff_cap = pn.pane.HTML("", sizing_mode="stretch_width", stylesheets=[_RD_CSS])
    detect_plot = pn.pane.Plotly(_empty_plot("scDRS distribution", 300),
                                 config={"displaylogo": False, "responsive": True},
                                 sizing_mode="stretch_width")
    compo_plot = pn.pane.Plotly(_empty_plot("subtype composition", 300),
                                config={"displaylogo": False, "responsive": True},
                                sizing_mode="stretch_width")
    land_chips = pn.pane.HTML("", sizing_mode="stretch_width", stylesheets=[_RD_CSS])
    land_plot = pn.pane.Plotly(_empty_plot("Choose a population", 430),
                               config={"displaylogo": False, "responsive": True},
                               sizing_mode="stretch_width")
    tab_css = [
        ":host .tabulator{border:none!important;font-family:Inter,-apple-system,BlinkMacSystemFont,sans-serif!important;background:transparent!important}",
        ":host .tabulator .tabulator-header,:host .tabulator .tabulator-col,:host .tabulator .tabulator-header-contents{background:#fff!important;border:none!important}",
        ":host .tabulator .tabulator-header{border-bottom:1.5px solid #e6ebe8!important}",
        ":host .tabulator .tabulator-col-title{font-size:9px!important;font-weight:800!important;letter-spacing:.04em!important;text-transform:uppercase!important;color:#4a5568!important;white-space:normal!important;line-height:1.15!important;text-overflow:clip!important}",
        ":host .tabulator .tabulator-header-filter input{border:1px solid #dde3e8!important;border-radius:6px!important;font-size:11px!important;height:24px!important}",
        ":host .tabulator-row{border-bottom:1px solid #f0f3f5!important;background:#fff!important}",
        ":host .tabulator-row.tabulator-selected{background:#eaf7f1!important}",
        ":host .tabulator-row:hover{background:#f6faf8!important;cursor:pointer}",
        ":host .tabulator-cell{font-size:12.5px!important;border:none!important;padding:6px 8px!important;color:#2c3a42!important}",
        ":host .tabulator-tableholder{max-width:100%!important;overflow-x:auto!important}",
    ]
    land_table = pn.widgets.Tabulator(
        pd.DataFrame({"gene": [], "Target": [], "Class": [], "vs rest": [], "vs brain": [],
                      "Flags": [], "Model evidence": [], "Drug": []}),
        show_index=False, selectable=1, disabled=True,
        # filters only where they help (gene / drug text); no empty boxes or header
        # artifacts under the numeric / HTML-badge columns.
        header_filters={"Target": {"type": "input", "func": "like", "placeholder": "gene"},
                        "Drug": {"type": "input", "func": "like", "placeholder": "drug"}},
        layout="fit_columns", sizing_mode="stretch_width", height=570,
        hidden_columns=["gene"], stylesheets=tab_css,
        # layout="fit_columns" treats these as ratios. Drug was 132 and clipped every
        # name past ~12 characters ("regorafenib anhydrous", "norethindrone"), which
        # is the column a reader most needs whole. Model evidence also grew: now that
        # it renders real calls instead of a blanket "not evaluable", its labels are
        # longer ("cross-species candidate (mouse)").
        widths={"Target": 84, "Class": 68, "vs rest": 54, "vs brain": 58,
                "Flags": 70, "Model evidence": 120, "Drug": 262},
        formatters={"Target": {"type": "html"}, "Class": {"type": "html"},
                    "Flags": {"type": "html"},
                    "Model evidence": {"type": "html"}},
        text_align={"vs rest": "right", "vs brain": "right"})
    land_note = pn.pane.HTML("", sizing_mode="stretch_width", stylesheets=[_RD_CSS])
    # Item C: status line for the configurable off-target region filter (Step 3).
    region_note = pn.pane.HTML("", sizing_mode="stretch_width")

    def context_label():
        return "Anatomy only" if context.value == "none" else TRAITS[trait.value]

    def _model_evidence_map(pop):
        """Compact, honest model-species evidence for the landscape table."""
        if species.value != "human" or not pop:
            return {}
        chosen = model_species.value
        genes = set(
            state.get("block", pd.DataFrame()).get(
                "human_gene", pd.Series(dtype=str)
            ).dropna().astype(str)
        )
        evidence = {gene: [] for gene in genes}
        # ONE conservation definition, shared with the manuscript: a target is
        # conserved when it is a viable CANDIDATE in both species and the effects
        # agree in direction (fda_atlas_analysis.cross_species_conservation).
        # The old per-species `conservation_label` columns were a
        # significance-only replication test that ignored the access-window rule
        # and used a different multiplicity family, so it promoted broadly
        # expressed genes; it is no longer read anywhere in this tab.
        _LABELS = {
            A.CONSERVED: ("{sp} conserved", "#1d7a46", "#e3f5eb"),
            A.CONSERVED_CANDIDATE: ("cross-species candidate ({sp})",
                                    "#2f7d32", "#eaf6ea"),
            A.DIVERGENT: ("{sp} opposite direction", "#a03027", "#fbeae8"),
            A.HUMAN_ONLY: ("no {sp} support", "#8a6d1f", "#fdf6e3"),
            A.COMPARATOR_ONLY: ("{sp} only", "#8a6d1f", "#fdf6e3"),
            A.NOT_CANDIDATE: ("not a {sp} candidate", "#5a6772", "#eef1f4"),
        }
        _WHY = {
            A.CONSERVED: "Selective in BOTH species (q<0.05), same direction",
            A.CONSERVED_CANDIDATE: ("Candidate-level in both species (q<0.10), "
                                    "same direction; not selective in both"),
            A.DIVERGENT: "Enriched in one species, depleted in the other",
            A.HUMAN_ONLY: ("Human candidate, but NOT a candidate in this comparator. "
                   "Says nothing about the other comparator species."),
            A.COMPARATOR_ONLY: "Comparator candidate; not a human candidate",
            A.NOT_CANDIDATE: "Not a candidate in either species",
        }
        for comparator, shown in (("mouse", "mouse"), ("macaque", "rhesus")):
            if chosen not in {comparator, "both"}:
                continue
            try:
                # Paralog pooling only applies to mouse (Agtr1a/Agtr1b and the other
                # 6 multiple_mouse_orthologs genes). The rhesus table carries no
                # pooling metadata, so passing it here used to raise and, because the
                # except below is silent, painted every row "rhesus not evaluable".
                calls = A.cross_species_conservation(
                    selectivity, trait=SELECTIVITY_TRAIT, population=str(pop),
                    comparator_species=comparator,
                    paralog_pooled=(conservation if comparator == "mouse" else None))
            except Exception as exc:                 # noqa: BLE001
                # Keep the dossier rendering, but never fail silently again: an empty
                # frame here is indistinguishable from "no cross-species data".
                print(f"[fda_atlas] cross_species_conservation({comparator}, {pop}) "
                      f"failed: {type(exc).__name__}: {exc}")
                calls = pd.DataFrame()
            for gene in genes:
                row = calls.loc[gene] if gene in calls.index else None
                status = None if row is None else str(row["status"])
                if status in _LABELS:
                    text, fg, bg = _LABELS[status]
                    tip = _WHY.get(status, "")
                    pooled = None if row is None else row.get("pooled_paralogs")
                    if pooled is not None and str(pooled) not in ("None", "nan", ""):
                        # Pooled evidence may refute conservation but never
                        # certify a candidate, so say when a call rests on it.
                        text = text + " (pooled)"
                        tip += (f" | POOLED across {pooled}: the human gene has "
                                f"no 1:1 ortholog, so this is a composite, not a "
                                f"single-gene measurement")
                    if row is not None and pd.notna(row["comparator_effect"]):
                        tip += (f" | human {row['human_effect']:+.2f}"
                                f" (q={row['human_q']:.3f},"
                                f" detection diff {row['human_detdiff']:+.2f});"
                                f" {shown} {row['comparator_effect']:+.2f}"
                                f" (q={row['comparator_q']:.3f},"
                                f" detection diff {row['comparator_detdiff']:+.2f})")
                    evidence[gene].append(
                        f'<span title="{html.escape(tip)}" '
                        f'style="font-size:9px;font-weight:800;color:{fg};'
                        f'background:{bg};border-radius:4px;padding:1px 5px;'
                        f'white-space:nowrap">'
                        f'{text.format(sp=shown)}</span>')
                else:
                    evidence[gene].append(
                        f'<span title="Not measurable in {shown}: the target is '
                        f'missing on one side (expression coverage or orthology)" '
                        f'style="font-size:9px;color:#8b959d;white-space:nowrap">'
                        f'{shown} not evaluable</span>')
        return {
            gene: "<br>".join(parts)
            for gene, parts in evidence.items()
        }

    def update_crumb():
        pop = focal.value or "-"
        gene = target.value or "select a target"
        on = bool(state.get("autofollow"))
        man = state.get("manual_color")
        dflt = state.get("last_user_color") or state.get("default_color_mode") or "default"
        if on:
            autofollow.name = f"● auto-follow: {state['umap_label']}"
        elif man:
            autofollow.name = f"◐ manual: {man}"
        else:
            autofollow.name = f"○ UMAP: {dflt}"
        crumb.object = (_RD_CSS + '<div class="fda-rd-crumb">'
                        f'<span class="fda-rd-node lead">{context_label()}</span>'
                        '<span class="fda-rd-arw">›</span>'
                        f'<span class="fda-rd-node lead">{pop}</span>'
                        '<span class="fda-rd-arw">›</span>'
                        f'<span class="fda-rd-node">{gene}</span></div>')

    def _raw_vuln_table(hierarchy, anxa1_split):
        """Raw per-subtype scDRS level (donor-aware mean) for the 'raw scDRS' forest
        scale. Not donor-paired, so between-donor variance widens the CIs; the point
        is the additive level ordering (Anxa1's raw risk sits above full Sox6)."""
        if percell is None or percell.empty:
            return pd.DataFrame()
        col = f"scdrs_{trait.value}_norm_score"
        if col not in percell.columns:
            return pd.DataFrame()
        df = percell[percell["species"].astype(str).eq(species.value)].copy()
        if species.value == "human" and "condition" in df.columns:
            df = df[df["condition"].astype(str).isin(["Ctrl", "Control"])]
        df["_norm"] = pd.to_numeric(df[col], errors="coerce")
        df = df.dropna(subset=["_norm"])
        if df.empty:
            return pd.DataFrame()
        if hierarchy == "family":
            pop = df["family"].astype(str).copy()
        else:
            pop = df["leaf_subtype"].astype(str)
        df["_pop"] = pop.to_numpy()
        groups = list(df.groupby("_pop", observed=True))
        if hierarchy == "family" and anxa1_split:
            anxa = df[df["is_anxa1"].astype(bool)].copy()
            if not anxa.empty:
                groups.append(("Anxa1", anxa))
        rows = []
        for p, sub in groups:
            dm = sub.groupby("donor_id", observed=True)["_norm"].agg(["mean", "size"])
            keep = dm[dm["size"] >= 10]
            keep = keep if not keep.empty else dm
            vals = keep["mean"].to_numpy()
            n = len(vals)
            eff = float(np.mean(vals))
            se = float(np.std(vals, ddof=1) / np.sqrt(n)) if n > 1 else 0.0
            rows.append({"population_id": str(p), "effect": eff,
                         "ci_low": eff - 1.96 * se, "ci_high": eff + 1.96 * se,
                         "n_donors": n, "n_cells": int(len(sub))})
        out = pd.DataFrame(rows)
        if out.empty:
            return out
        out = out.sort_values("effect", ascending=False, kind="stable").reset_index(drop=True)
        out["ci_excludes_zero"] = out["ci_low"] > 0
        return out

    def refresh_disease(*_):
        if context.value == "none":
            # Anatomy only deliberately omits disease vulnerability. Its Step-2
            # copy is reactive, while Step 3 still refreshes independently.
            follow_umap()
            update_crumb()
            return
        if focal_mode.value == "Unsupervised":
            refresh_unsup()
            follow_umap()
            update_crumb()
            return
        raw = scale_mode.value == "raw"
        split = resolution.value == "family" and anxa1_toggle.value
        if raw:
            # Additive raw-level view (donor-aware mean per subtype).
            vt = _raw_vuln_table(resolution.value, anxa1_split=split)
        else:
            vt = A.vulnerability_table(effects, species=species.value, trait=trait.value,
                                       hierarchy=resolution.value)
            # Each state must be a PARTITION, never a set beside its own subset.
            # Anxa1's 6,092 human cells sit INSIDE Sox6's 11,040, so showing both
            # rows compared overlapping groups on a scale whose comparator moves
            # with the focal population:
            #   Sox6 focal  -> comparator Calb1+Gad2 (both very negative) -> PD +0.50
            #   Anxa1 focal -> comparator ALSO holds Sox6-non-Anxa1, itself
            #                  PD-positive, so the contrast dilutes        -> PD +0.37
            # which reads as "Sox6 is more PD-vulnerable than Anxa1". It is not: on
            # the raw per-cell scale Anxa1 +0.142 > Sox6-all +0.107 >
            # Sox6-non-Anxa1 +0.064, and Sox6-all lands between the other two only
            # because it is their weighted average.
            #   split ON  -> Anxa1 + Sox6-non-Anxa1 (disjoint; drop the superset)
            #   split OFF -> folded Sox6 alone.
            pid = vt["population_id"].astype(str)
            if split:
                vt = vt[~pid.eq("Sox6")].copy()
            else:
                vt = vt[~pid.isin(["Anxa1", "Sox6_nonAnxa"])].copy()
        focal_hi = list(state["focal_pops"]) + (
            ["Anxa1"] if (split and focal.value == "Anxa1") else [])
        vuln_plot.object = _RD_CSS + _forest_html(vt, focal_hi)
        if not vt.empty:
            top = vt.iloc[0]
            if raw:
                vuln_take.object = (_RD_CSS + '<div class="fda-rd-take">'
                    f'<b>Raw scDRS level.</b> Averaged per subtype (donor-aware), '
                    f'<b>{top["population_id"]}</b> carries the highest {TRAITS[trait.value]} '
                    f'risk (mean {top["effect"]:+.2f}). This scale is <b>additive</b> – Anxa1’s '
                    'raw risk sits above both full Sox6 and Sox6 without Anxa1 – but it is not '
                    'donor-paired, so between-donor variance widens the CIs. Switch to '
                    '<b>vs rest of DA</b> for the donor-paired, better-powered contrast.</div>')
            else:
                has_ci_top = pd.notna(top.get("ci_low")) and pd.notna(top.get("ci_high"))
                n_don_top = int(top["n_donors"]) if pd.notna(top.get("n_donors")) else 0
                if not has_ci_top:
                    support = ("one supported donor" if n_don_top == 1 else
                               f"{n_don_top} supported donors")
                    vuln_take.object = (_RD_CSS + '<div class="fda-rd-take">'
                        f'<b>{top["population_id"]}</b> shows the highest {TRAITS[trait.value]} '
                        f'risk (effect {top["effect"]:+.2f}). This population has <b>{support}</b>, so '
                        'effects are <b>descriptive point estimates with no confidence interval</b> or '
                        'significance test. Read the ordering, not '
                        'the magnitude.</div>')
                else:
                    sig = "the CI excludes 0" if bool(top["ci_excludes_zero"]) else "though the CI includes 0"
                    n_sig = int(vt["ci_excludes_zero"].sum())
                    vuln_take.object = (_RD_CSS + '<div class="fda-rd-take">'
                        f'<b>{top["population_id"]}</b> {top["effect"]:+.2f} ({sig}; '
                        f'{n_don_top} donors) · {n_sig}/{len(vt)} populations CI&gt;0</div>')
        follow_umap()
        update_crumb()

    def refresh_landscape(*_):
        pop = selectivity_population()
        if pop is None:
            land_plot.object = _empty_plot("Selectivity not precomputed for this focal", 430)
            land_table.value = pd.DataFrame()
            land_chips.object = ""
            unavail = focal.value
            land_note.object = (_RD_CSS + '<div class="fda-rd-warn">A selectivity '
                f'landscape is not available for <b>{unavail}</b> (too few donors/cells to '
                'estimate a stable focal-vs-rest-of-DA contrast at this resolution). Pick '
                'another focal population or a coarser resolution; the scDRS vulnerability '
                'above is available at every resolution and species.</div>')
            state["block"] = pd.DataFrame()
            return
        block = A.context_slice(selectivity, species=species.value, trait="pd",
                                population=pop)
        # Item C -- configurable off-target region filter. Populate the region choices for
        # this species/population, then (if any picked) keep only targets that are "clean"
        # (focal DA higher than the region) in EVERY picked region. Default = no filter.
        _region_names = _region_matrix(species.value, pop)[1]
        if list(region_filter.options) != _region_names:
            region_filter.options = _region_names
            region_filter.value = [r for r in region_filter.value if r in _region_names]
        clean_regions = list(region_filter.value or [])
        if clean_regions:
            _n_before = len(block)
            block, _n_pass = _apply_region_filter(block, species.value, pop, clean_regions)
            region_note.object = ('<div style="font-size:12px;color:#4a5568;'
                'background:#f2f7f4;border:1px solid #dbe6df;border-radius:8px;'
                'padding:6px 11px;margin:8px 0 2px">Off-target filter: <b>'
                f'{_n_pass}</b> of {_n_before} targets are clean (higher in {pop} DA than '
                f'the region) in <b>{", ".join(clean_regions)}</b>; others hidden below.</div>')
        else:
            region_note.object = ""
        state["block"] = block
        counts = A.tier_counts(block)
        has_brainwide = _has_brainwide(block)
        has_inferential = bool(block["estimable"].any())
        if has_inferential:
            # Every chip below reads a TIER count, so the strip partitions the block
            # and the numbers sum. Mixing tier and flag counts here previously
            # double-counted: human Anxa1 showed "5 selective" (flag, including the
            # 2 dual genes) beside "2 dual" (tier), while the tiers were selective 3.
            base_chips = (_RD_CSS + '<div class="fda-rd-chips">'
                f'<span class="fda-rd-chip sel" title="Detectable, positive, FDA-target FDR q&lt;0.05 '
                f'(excludes the dual tiers, which are counted separately)">'
                f'<b>{counts["selective"]}</b> selective</span>'
                f'<span class="fda-rd-chip border" title="Positive near-miss at FDA-target FDR q 0.05–0.10">'
                f'<b>{counts["borderline"]}</b> candidates</span>'
                f'<span class="fda-rd-chip graded" title="CI excludes zero, detected in &gt;80% of focal '
                f'cells with a detection gap &lt;0.10: level-graded, not a subset marker">'
                f'<b>{counts["graded"]}</b> graded</span>')
        else:
            n_descriptive = int(pd.to_numeric(
                block["within_da_effect"], errors="coerce").notna().sum())
            base_chips = (_RD_CSS + '<div class="fda-rd-chips">'
                f'<span class="fda-rd-chip grey"><b>{n_descriptive}</b> descriptive '
                'within-DA estimates <span style="opacity:.7">(insufficient donor support; '
                'no CI or FDR)</span></span>')
        brain_chips = (
            f'<span class="fda-rd-chip gold" title="Enriched within DA and brain-specific">'
            f'◆ <b>{counts["dual"]}</b> dual</span>'
            f'<span class="fda-rd-chip gold" style="opacity:.8" '
            f'title="Brain-specific with a within-DA FDR near-miss">◇ '
            f'<b>{counts["dual_candidate"]}</b> dual candidates</span>'
            f'<span class="fda-rd-chip brain" title="Brain-specific without focal within-DA enrichment">'
            f'<b>{counts["brain_specific"]}</b> brain-specific</span>'
            if has_brainwide else '')
        coverage_chip = (f'<span class="fda-rd-chip grey" title="Broadly expressed or not inferentially estimable">'
                         f'<b>{counts["broad"]}</b> broad · '
                         f'<b>{counts["coverage_limited"]}</b> limited</span>'
                         if has_inferential else '')
        land_chips.object = (base_chips + brain_chips + coverage_chip + '</div>')
        land_plot.object = (_tiered_landscape(block, pop) if has_brainwide
                            else _within_da_landscape(block, pop))
        land_table.hidden_columns = ["gene"] if has_brainwide else ["gene", "vs brain"]
        rs = _ranked_candidates(block, SIG_MODE)
        # The target selector follows context even if no rows clear the candidate gates.
        target.options = sorted(block["human_gene"].dropna().astype(str).unique())
        if not rs.empty:
            land_table.value = _table_df(
                rs, drugs_map, _model_evidence_map(pop)
            )
            next_target = str(rs.iloc[0]["human_gene"])
            if target.value != next_target:
                # A focal-population change gets a fresh focal target. The breadcrumb
                # and UMAP therefore cannot remain on a valid-but-stale gene from the
                # previous population.
                state["_auto_target"] = True
                try:
                    target.value = next_target
                finally:
                    state["_auto_target"] = False
        else:
            land_table.value = pd.DataFrame(
                {"gene": [], "Target": [], "Class": [], "vs rest": [], "vs brain": [],
                 "Flags": [], "Model evidence": [], "Drug": []})
        sig_label = "FDA-target FDR"
        if not has_inferential:
            land_note.object = (_RD_CSS + '<div class="fda-rd-note"><b>Descriptive only.</b> '
                f'The {pop} population lacks sufficient donor support, so no confidence '
                'interval, FDR, or formal target rank is reported. Brain-wide specificity was '
                'not computed. The horizontal plot shows the available point estimates only.</div>')
            follow_umap()
            update_crumb()
            return
        brain_note = (f' The vertical axis is the independently estimated brain-wide contrast; '
                      'dual candidates must also be brain-specific.' if has_brainwide else
                      ' Brain-wide specificity has not been computed for this species, so this '
                      'view shows only the within-DA contrast and makes no brain-wide claim.')
        label_note = (
            ' Persistent point labels are the top five targets by the persisted joint '
            'selectivity rank, defined by the weaker of the within-DA and brain-wide '
            'percentiles. Hover identifies every point. The table remains ordered by '
            'within-DA effect.'
            if has_brainwide else
            ' Persistent point labels are the top five targets by within-DA rank. '
            'Hover identifies every point. The table remains ordered by within-DA effect.'
        )
        land_note.object = (_RD_CSS + '<div class="fda-rd-note"><b>How to read this.</b> '
            f'A target is <b>selective</b> in {pop} when it is detectably expressed, has a '
            'positive donor-paired effect versus pooled rest of DA, and is FDR-significant '
            'across the FDA-target panel (q&lt;0.05). Detection prevalence, confidence interval, '
            'and donor support are displayed as independent evidence and do not exclude a target. '
            '<b style="color:#8a5a00">Candidate</b> targets have FDA-target q between 0.05 and '
            '0.10. <b style="color:#5a3f86">Quantitative</b> marks formal enrichments with a '
            'small detection-prevalence gap; it is an annotation, not a lower tier. '
            'For a fixed focal population, expression-enrichment membership is disease-independent; '
            'changing disease updates vulnerability, target-risk coupling, genetics, trials, and '
            'clinical context rather than redefining cell-type expression. '
            f'The "sig" column is {sig_label}.{brain_note}{label_note} '
            'Click any row or plot point to open the Target dossier.</div>')
        follow_umap()
        update_crumb()

    # ---- view dispatch --------------------------------------------------
    def _card(*objs):
        # Match the canonical _CARD_CSS (layout.py:509): white, 1.5px #e2e8f0, r12.
        return pn.Column(*objs, sizing_mode="stretch_width",
                         styles={"background": "#fff", "border": "1.5px solid #e2e8f0",
                                 "border-radius": "12px", "padding": "16px 18px",
                                 "box-shadow": "0 1px 4px rgba(0,0,0,.06)",
                                 "margin-bottom": "14px"})

    def _ctrl(label, wdg):
        # Fixed-width control cell (= the widget width) so FlexBox packs them side by
        # side instead of stacking (a stretch label pane would force full-width wraps).
        w = getattr(wdg, "width", None)
        return pn.Column(
            pn.pane.HTML(_RD_CSS + f'<div class="fda-rd-ctrl">{label}</div>',
                         width=w, margin=0),
            wdg, width=w, margin=0, styles={"gap": "3px"})

    def _hr():
        # Light-grey full-width divider between the disease-first sections
        # (matches the canonical DE tab, which separates blocks by a rule, not cards).
        return pn.pane.HTML('<hr style="border:0;border-top:1px solid #e6ebe8;'
                            'margin:20px 0 22px">', sizing_mode="stretch_width")

    def _landscape_card():
        has_brainwide = _has_brainwide(state.get("block", pd.DataFrame()))
        head = pn.pane.HTML(_RD_CSS + '<div class="fda-rd-kick">Step 3 · what can we drug '
                            'there?</div><div class="fda-rd-h2">FDA-drug targets ranked by '
                            'selectivity in the vulnerable cells</div>')
        # Give the scatter the room (it was cramped at 400px and labels overlapped);
        # the table is fixed and slightly narrower so both breathe.
        legend = pn.pane.HTML(_RD_CSS + '<div class="fda-rd-legend">'
            '<span class="lg"><span class="b ci">CI&gt;0</span> enrichment CI excludes 0</span>'
            '<span class="lg"><span class="b bd">cand</span> near-miss on FDR (q 0.05&ndash;0.10)</span>'
            '<span class="lg"><span class="b gd">graded</span> CI&gt;0, detected in &gt;80% of focal cells, detection gap &lt;0.10 (level-graded, not a subset marker)</span>'
            + ('<span class="lg"><span class="b br">brain</span> also brain-specific</span>'
               '<span class="lg"><span class="b du">DUAL</span> selective + brain-specific</span>'
               if has_brainwide else '')
            + '</div>', sizing_mode="stretch_width")
        model_guide = pn.bind(
            lambda sp, model: pn.pane.HTML(
                _RD_CSS
                + (
                    '<div class="fda-rd-note" style="margin:7px 0 10px">'
                    '<b>Cross-species evidence is in the table.</b> Mouse and '
                    'rhesus badges use the same formal conservation classifier '
                    'on exact matched populations. Click a target for the full '
                    'cross-species panel.</div>'
                    if sp == "human"
                    else '<div class="fda-rd-note" style="margin:7px 0 10px">'
                    'Select Human to compare targets with mouse, rhesus, or both.'
                    '</div>'
                ),
                sizing_mode="stretch_width",
            ),
            species,
            model_species,
        )
        body = pn.FlexBox(
            pn.Column(
                land_plot, land_note, sizing_mode="stretch_width",
                styles={"flex": "1 1 520px", "min-width": "0"},
            ),
            pn.Column(
                land_table, legend, sizing_mode="stretch_width",
                styles={"flex": "1 1 520px", "min-width": "0"},
            ),
            flex_direction="row", flex_wrap="wrap",
            sizing_mode="stretch_width", styles={"gap": "20px"},
        )
        region_row = pn.Column(
            pn.Row(pn.pane.HTML(_RD_CSS + '<div class="fda-rd-ctrl" style="margin-top:9px">'
                                'off-target regions that must be clean</div>'),
                   region_filter, sizing_mode="stretch_width",
                   styles={"gap": "10px", "align-items": "center"}),
            region_note, sizing_mode="stretch_width")
        return pn.Column(head, region_row, model_guide, land_chips, body,
                         sizing_mode="stretch_width")

    # ---- unsupervised vulnerable-population characterization -------------
    def _percell_slice():
        """Per-cell scDRS for the current (species, trait); human restricted to
        control cells to match the donor-aware forest."""
        if percell is None or percell.empty:
            return pd.DataFrame()
        col, zcol = f"scdrs_{trait.value}_norm_score", f"scdrs_{trait.value}_zscore"
        if col not in percell.columns:
            return pd.DataFrame()
        df = percell[percell["species"].astype(str).eq(species.value)]
        if species.value == "human" and "condition" in df.columns:
            df = df[df["condition"].astype(str).isin(["Ctrl", "Control"])]
        out = pd.DataFrame({
            "norm": pd.to_numeric(df[col], errors="coerce").to_numpy(),
            "z": (pd.to_numeric(df[zcol], errors="coerce").to_numpy()
                  if zcol in df.columns else np.nan),
            "leaf": df["leaf_subtype"].astype(str).to_numpy(),
            "family": df["family"].astype(str).to_numpy(),
        })
        return out.dropna(subset=["norm"]).reset_index(drop=True)

    def _ci_positive_leaves():
        vt = A.vulnerability_table(effects, species=species.value, trait=trait.value,
                                   hierarchy="leaf")
        if vt.empty:
            return []
        return vt.loc[vt["ci_excludes_zero"].astype(bool), "population_id"].astype(str).tolist()

    def _vulnerable_mask(sl):
        if sl.empty:
            return pd.Series([], dtype=bool)
        if manual_subtypes.value:
            return sl["leaf"].isin([str(x) for x in manual_subtypes.value])
        if granularity.value == "Subtype-level":
            return sl["leaf"].isin(set(_ci_positive_leaves()))
        return sl["norm"] >= float(threshold.value)

    def _detection_fig(sl, mask, cutoff=None, auto=None):
        if sl.empty:
            return _empty_plot("no per-cell scores for this selection", 300)
        fig = go.Figure()
        fig.add_trace(go.Histogram(x=sl.loc[~mask, "norm"], nbinsx=64, opacity=0.75,
                                   marker_color="#d6dce2", marker_line_width=0,
                                   name="rest of DA"))
        fig.add_trace(go.Histogram(x=sl.loc[mask, "norm"], nbinsx=64, opacity=0.85,
                                   marker_color="#27ae60", marker_line_width=0,
                                   name="vulnerable"))
        if cutoff is not None:
            # add_vline() draws an "above" shape that Plotly lets bleed into the margin, which
            # rendered as a thin white band running past the axes and over the page. An explicit
            # shape clamped to the plot's paper y-domain, drawn BELOW the bars, stays inside.
            fig.add_shape(type="line", x0=float(cutoff), x1=float(cutoff),
                          yref="paper", y0=0, y1=1, layer="below",
                          line=dict(color="#122a52", dash="dash", width=1.6))
        # When graded (unimodal + no FDR-significant cell) there is no natural split;
        # say so on the plot so a percentile cut is never mistaken for structure.
        if auto and auto.get("graded"):
            dp = auto.get("dip_p")
            dtxt = f"unimodal (dip p={dp:.2f})" if dp is not None else "unimodal"
            fig.add_annotation(
                x=0.5, y=1.16, xref="paper", yref="paper", showarrow=False, xanchor="center",
                text=f"{dtxt} · {auto.get('n_fdr', 0)} cells at FDR&lt;10% – risk is graded",
                font=dict(size=10, color="#b06a5f"))
        fig.update_layout(barmode="overlay", legend=dict(
            orientation="h", yanchor="bottom", y=1.0, x=1, xanchor="right",
            font=dict(size=10)))
        _fig_layout(fig, 300)
        fig.update_layout(margin=dict(l=54, r=20, t=34, b=44))
        fig.update_xaxes(title_text="per-cell scDRS score  →")
        fig.update_yaxes(title_text="cells")
        return fig

    def _composition_fig(sl, mask):
        sel = sl[mask]
        if sel.empty:
            return _empty_plot("no cells selected", 300)
        vc = sel["leaf"].value_counts().head(12).iloc[::-1]
        fams = [str(x).split(":")[0] for x in vc.index]
        fig = go.Figure(go.Bar(
            y=list(vc.index), x=list(vc.values), orientation="h",
            marker_color=[FAMILY_COLOR.get(f, "#8a97a0") for f in fams],
            hovertemplate="%{y}: %{x} cells<extra></extra>"))
        _fig_layout(fig, 300)
        fig.update_xaxes(title_text="vulnerable cells  →")
        fig.update_yaxes(title_text="")
        return fig

    def refresh_unsup(*_):
        """Recompute the cell-level detection cutoff, composition, and update the
        unsupervised Step-2 panels. Cheap: operates on the compact per-cell table."""
        sl = _percell_slice()
        auto = A.autodetect_scdrs_cutoff(sl["norm"], sl.get("z")) if not sl.empty else None
        # A manual cutoff must STICK. Previously every drag fired this function, which
        # reassigned threshold.value back to the autodetected cutoff, so the slider snapped
        # back and the override was unusable. The autodetected value is applied only when the
        # user has not overridden it, and the override is cleared when the CONTEXT changes
        # (species/trait/focal population), where a fresh autodetect is the right default.
        # Key on exactly what _percell_slice() depends on -- (species, trait). It does NOT
        # depend on focal_mode or focal population, so toggling supervised/unsupervised must
        # not reset the cutoff or redraw a different distribution (that was the reported
        # "histogram changes when I switch modes": same data, only the highlighted subset
        # and a re-snapped cutoff line moved).
        ctx_key = (species.value, trait.value)
        if state.get("_thr_ctx") != ctx_key:
            state["_thr_ctx"] = ctx_key
            state["thr_manual"] = False
        if auto and not state.get("_thr_lock"):
            state["_thr_lock"] = True
            lo, hi = auto["override_range"]
            threshold.start = float(min(lo, auto["cutoff"]))
            threshold.end = float(max(hi, auto["cutoff"]))
            if not state.get("thr_manual"):
                threshold.value = float(auto["cutoff"])
            state["_thr_lock"] = False
        state["autodetect"] = auto
        mask = _vulnerable_mask(sl)
        cut = float(threshold.value) if granularity.value == "Cell-level" else None
        detect_plot.object = _detection_fig(sl, mask, cut, auto)
        compo_plot.object = _composition_fig(sl, mask)
        n_sel = int(mask.sum()) if len(mask) else 0
        n_tot = int(len(sl))
        fams = (sl.loc[mask, "family"].value_counts() if n_sel else pd.Series(dtype=int))
        fam_txt = ", ".join(f"{k} {v}" for k, v in fams.items()) if n_sel else "-"
        graded = bool((auto or {}).get("graded"))
        warn = ""
        if manual_subtypes.value:
            how = f'hand-picked {len(manual_subtypes.value)} subtype(s)'
        elif granularity.value == "Subtype-level":
            how = f'{len(set(_ci_positive_leaves()))} CI-positive subtype(s)'
        else:
            m = (auto or {}).get("method", "-")
            mlabel = {"gmm_antimode": "bimodal split (GMM antimode)",
                      "bh_fdr_0.1": "scDRS FDR<10%",
                      "percentile_fallback": "top decile"}.get(m, m)
            how = f'cutoff {threshold.value:.2f} · {mlabel}'
            if graded:
                warn = ('<div class="fda-rd-warn" style="margin-top:6px">Per-cell scDRS is '
                        '<b>graded</b> here (unimodal, '
                        f'{(auto or {}).get("n_fdr", 0)} cells pass FDR&lt;10%): this cutoff is a '
                        'quantile, not a natural split. <b>Subtype-level</b> is the robust unit.</div>')
        cutoff_cap.object = (_RD_CSS + '<div class="fda-rd-cutcap">Vulnerable set: '
                             f'<b>{n_sel:,}</b> of {n_tot:,} DA cells '
                             f'({100*n_sel/max(n_tot,1):.1f}%) · {how}<br>'
                             f'across subtypes: {fam_txt}</div>' + warn)
        # comparison forest at leaf level, the selected subtypes highlighted.
        # Cell-level: mark a subtype focal only when its vulnerable fraction exceeds
        # the global rate (enrichment), else the top-decile cutoff tags nearly every
        # subtype. Subtype/manual modes use exact membership.
        if not n_sel:
            sel_leaves = []
        elif granularity.value == "Cell-level" and not manual_subtypes.value:
            overall = n_sel / max(n_tot, 1)
            frac = mask.groupby(sl["leaf"]).mean()
            sel_leaves = sorted(frac[frac > overall].index.astype(str).tolist())
        else:
            sel_leaves = sorted(sl.loc[mask, "leaf"].unique().tolist())
        vt = A.vulnerability_table(effects, species=species.value, trait=trait.value,
                                   hierarchy="leaf")
        vuln_plot.object = _RD_CSS + _forest_html(vt, sel_leaves)
        if not vt.empty:
            n_ci = int(vt["ci_excludes_zero"].sum())
            top = vt.iloc[0]
            vuln_take.object = (_RD_CSS + '<div class="fda-rd-take">'
                f'{len(sel_leaves)} subtype(s) · <b>{top["population_id"]}</b> '
                f'{top["effect"]:+.2f} · {n_ci}/{len(vt)} CI&gt;0</div>')

    def _grp(txt):
        return pn.pane.HTML(_RD_CSS + f'<div class="fda-rd-grp">{txt}</div>')

    def _gran_body(g):
        # Always occupy the SAME footprint. Returning a width-0 pane at Subtype-level made the
        # 230px slider appear/disappear, so the FlexBox row reflowed and the whole panel jumped
        # every time granularity was toggled. Keep it mounted and just disable it.
        cell = g == "Cell-level"
        threshold.disabled = not cell
        return _ctrl("scDRS cutoff (auto)" if cell else "scDRS cutoff (cell-level only)",
                     threshold)

    def _flex(*items):
        # FlexBox packs items tight-left (no stretch-row spreading / L-shaped wraps).
        return pn.FlexBox(*items, flex_direction="row", flex_wrap="wrap",
                          justify_content="start", align_items="end", gap="12px 12px")

    def _vp_body(mode):
        # Compact wrapped controls. Model species is a separate, explicit choice
        # only when the selected atlas species is human.
        items = [
            _ctrl("disease", context),
            _ctrl("atlas species", species),
            _ctrl("resolution", resolution),
        ]
        if context.value != "none":
            items.append(_ctrl("mode", focal_mode))
        if species.value == "human":
            items.append(_ctrl("compare human with", model_species))
        if context.value == "none":
            items.append(_ctrl("focal population", focal))
            return _flex(*items)
        if mode == "Unsupervised":
            items += [_ctrl("granularity", granularity),
                      pn.bind(_gran_body, granularity.param.value),
                      # Usually ONE option: the leader set is the scDRS leader plus any
                      # lead-set member that is itself CI-positive, which for most traits is a
                      # single population (PD family -> Sox6; SCZ/MDD -> Gad2). It looked
                      # broken because there was nothing to switch to; the label now says so.
                      _ctrl("focal (auto-selected)", focal)]
            return pn.Column(
                _flex(*items),
                pn.Row(_ctrl("or hand-pick vulnerable subtypes", manual_subtypes),
                       styles={"margin-top": "12px"}),
                sizing_mode="stretch_width")
        items += [_ctrl("focal population", focal)]
        return _flex(*items)

    def _step2_body(mode):
        if mode == "Unsupervised":
            head = pn.pane.HTML(_RD_CSS + '<div class="fda-rd-kick">Step 2 · where does the '
                'risk live?</div><div class="fda-rd-h2">Unsupervised vulnerable population</div>'
                '<div class="fda-rd-sub">Per-cell scDRS is a graded signal (no bimodal responder '
                'split), so the default unit is the <b>subtype</b> – the vulnerable set is the '
                'subtypes with CI-positive mean risk. Switch to <b>Cell-level</b> for a per-cell '
                'quantile (arbitrary when graded), or hand-pick subtypes. The set is compared '
                'against the rest of DA below; its makeup is on the right.</div>')
            plots = pn.Row(
                pn.Column(pn.pane.HTML(_RD_CSS + '<div class="fda-rd-ctrl">how the set was '
                          'detected</div>'), detect_plot, cutoff_cap, sizing_mode="stretch_width"),
                pn.Column(pn.pane.HTML(_RD_CSS + '<div class="fda-rd-ctrl">what subtypes they '
                          'are</div>'), compo_plot, sizing_mode="stretch_width"),
                sizing_mode="stretch_width", styles={"gap": "18px"})
            forest_head = pn.pane.HTML(_RD_CSS + '<div class="fda-rd-ctrl" '
                'style="margin-top:12px">subtype liability vs rest of DA (selected = focal)</div>')
            return pn.Column(head, plots, forest_head, vuln_plot, vuln_take,
                             sizing_mode="stretch_width")
        head = pn.pane.HTML(_RD_CSS + '<div class="fda-rd-kick">Step 2 · where does the risk '
            'live?</div><div class="fda-rd-h2">Disease liability across dopamine subtypes</div>'
            '<div class="fda-rd-sub">Donor-aware genetic risk (scDRS) per dopamine subtype, with '
            'leave-one-donor-out CIs. Positive = the subtype carries genetic risk. Anxa1 = the '
            'PD-vulnerable Sox6 subset (Tafa1+Vcan).</div>')
        controls = pn.FlexBox(
            pn.Column(pn.pane.HTML(_RD_CSS + '<div class="fda-rd-ctrl">'
                      'risk scale</div>'), scale_mode,
                      width=222,
                      styles={"gap": "3px", "align-items": "flex-start"}),
            pn.Column(pn.pane.HTML(_RD_CSS + '<div class="fda-rd-ctrl">'
                      'family view</div>'), anxa1_toggle,
                      width=190,
                      styles={"gap": "3px", "align-items": "flex-start"}),
            flex_direction="row", flex_wrap="wrap", justify_content="start",
            align_items="end", gap="10px 16px",
            styles={"margin": "8px 0 2px"})
        return pn.Column(head, controls, vuln_plot, vuln_take,
                         sizing_mode="stretch_width")

    def _step1_title(selected_context):
        label = (
            "anatomy &amp; focal population"
            if selected_context == "none"
            else "disease &amp; vulnerable population"
        )
        return pn.pane.HTML(
            _RD_CSS + f'<div class="fda-rd-step">Step 1 · {label}</div>'
        )

    def _step1_provenance(selected_context, selected_species):
        if selected_context == "none":
            return pn.pane.HTML(
                _RD_CSS
                + '<div class="fda-rd-prov">Anatomy-only context · no disease score, '
                'genetics, or clinical evidence enters target ranking</div>',
                sizing_mode="stretch_width",
            )
        ctx = disease_ctx.get(trait.value, {})
        pmid = ctx.get("pmid", "")
        study = (f'GWAS PMID {pmid}' if pmid and pmid != "pending" else "GWAS pending")
        loci = ctx.get("n_loci", 0)
        loci_txt = f'{loci} fine-mapped loci' if loci else "loci pending"
        did = ctx.get("disease_id", "")
        n_pops = len(A.populations_with_selectivity(selectivity, selected_species))
        # Compact one-line provenance footer (was a stacked column of chips).
        mac_note = ('<div class="fda-rd-warn" style="margin-top:8px">Rhesus macaque: '
                    '<b>donor-aware within-DA results use four Allen HMBA donors.</b> '
                    'Rare subtypes remain unavailable when donor-cell support is insufficient. '
                    'Brain-wide specificity uses the separate DA-excluded Chiou whole-brain '
                    'reference from five rhesus donors. That axis is cross-cohort and '
                    '<b>not donor-matched</b>; the joint rank does not imply paired donors '
                    'between the two datasets.</div>' if selected_species == "macaque" else '')
        prov = (_RD_CSS + '<div class="fda-rd-prov">'
                f'{did} · {study} · {loci_txt} · weighted scDRS (donor-aware) · '
                f'{n_pops} populations with a drug-target landscape</div>' + mac_note)
        return pn.pane.HTML(prov, sizing_mode="stretch_width")

    def _context_step2(selected_context, mode, selected_focal):
        if selected_context != "none":
            return _step2_body(mode)
        pop = selected_focal or "selected population"
        return pn.Column(
            pn.pane.HTML(
                _RD_CSS
                + '<div class="fda-rd-kick">Step 2 · where are we targeting?</div>'
                + '<div class="fda-rd-h2">Anatomical dopamine population</div>'
                + f'<div class="fda-rd-sub"><b>{pop}</b> is the focal population. '
                'Targets below use the same precomputed focal-vs-rest-of-DA '
                'expression test as disease contexts; only the disease-specific '
                'vulnerability layer is omitted.</div>'
            ),
            sizing_mode="stretch_width",
        )

    def disease_view():
        # One stable three-step layout serves disease and Anatomy only. Only the
        # small context-dependent panels are replaced, preventing whole-view
        # remounts and stale Bokeh references during rapid control changes.
        step1 = pn.Column(
            pn.bind(_step1_title, context.param.value),
            pn.bind(
                lambda mode, *_: _vp_body(mode),
                focal_mode.param.value,
                context.param.value,
                species.param.value,
            ),
            pn.bind(
                _step1_provenance,
                context.param.value,
                species.param.value,
            ),
            sizing_mode="stretch_width", styles={"gap": "12px"},
            css_classes=["tour-fda-step1"])       # guided-tour hooks (exploreseq/tour.py)
        step2 = pn.Column(
            pn.bind(
                _context_step2,
                context.param.value,
                focal_mode.param.value,
                focal.param.value,
            ),
            sizing_mode="stretch_width",
            css_classes=["tour-fda-step2"],
        )
        return pn.Column(step1, _hr(), step2, _hr(),
                         pn.Column(_landscape_card(), sizing_mode="stretch_width",
                                   margin=(0, 0, 0, 0), css_classes=["tour-fda-step3"]),
                         sizing_mode="stretch_width")

    def _action_map(*, target_id=None, moiety_id=None):
        if "drug_target_action_summary" not in release.inspection.available_tables:
            return {}
        flt = [("entity_type", "==", "active_moiety")]
        if target_id:
            flt.append(("target_id", "==", target_id))
        if moiety_id:
            flt.append(("entity_id", "==", moiety_id))
        ad = _tbl("drug_target_action_summary", flt)
        if ad.empty:
            return {}
        key = "entity_id" if target_id else "human_gene"
        return dict(zip(ad[key].astype(str), ad["action_consensus"].astype(str)))

    def _potency_map(*, target_id=None, moiety_id=None):
        """Best measured potency per drug (target view) or per gene (drug view).
        Values are on the reported pX/-log10(M) scale (higher = more potent)."""
        if "drug_target_activity_evidence" not in release.inspection.available_tables:
            return {}
        flt = [("entity_type", "==", "active_moiety")]
        if target_id:
            flt.append(("target_id", "==", target_id))
        if moiety_id:
            flt.append(("entity_id", "==", moiety_id))
        av = _tbl("drug_target_activity_evidence", flt)
        if av.empty:
            return {}
        av = av.assign(_v=pd.to_numeric(av["activity_value_numeric"], errors="coerce"))
        av = av[av["_v"].notna()]
        if av.empty:
            return {}
        key = "entity_id" if target_id else "human_gene"
        out = {}
        for k, grp in av.groupby(av[key].astype(str)):
            best = grp.loc[grp["_v"].idxmax()]
            out[k] = f'{best["activity_endpoint_type"]} {float(best["_v"]):.1f}'
        return out

    _panel_memo = {}

    def _region_for(sp, pop, gene):
        """Brain-region contrasts for one gene, via a per-(species,population) cache:
        the 156 MB table is scanned once per pop (not once per gene), so a drug's
        many targets and repeat dossiers share a single read + O(1) gene lookups."""
        ck = (sp, pop)
        cache = state.setdefault("_regioncache", {})
        if ck not in cache:
            # the slim FDA-genes table (1.6 MB) reads instantly; the full 156 MB
            # table is the fallback (and neither is in the public release set).
            rc = _tbl("brainwide_region_contrasts_fda",
                      [("species", "==", sp), ("population_id", "==", pop)])
            if rc.empty:
                rc = _tbl("brainwide_region_contrasts",
                          [("species", "==", sp), ("population_id", "==", pop)])
            cache[ck] = (rc.set_index(rc["gene_id"].astype(str)) if not rc.empty else rc)
        rc = cache[ck]
        if rc is None or rc.empty or str(gene) not in rc.index:
            return []
        row = rc.loc[str(gene)]
        if isinstance(row, pd.DataFrame):        # dup gene_id guard
            row = row.iloc[0]
        out = []
        for c in rc.columns:
            if c.startswith("region::"):
                v = pd.to_numeric(row[c], errors="coerce")
                if pd.notna(v):
                    out.append((c.replace("region::", ""), float(v)))
        return out

    def _region_matrix(sp, pop):
        """(gene-indexed region-contrast frame, populated region-name list) for the
        current species/population, reusing the _region_for cache. Region effect =
        focal-DA-vs-region (log2); positive = DA higher than the region."""
        _region_for(sp, pop, "__warm__")   # populate the (sp,pop) cache (dummy gene)
        rc = state.get("_regioncache", {}).get((sp, pop))
        if rc is None or getattr(rc, "empty", True):
            return None, []
        names = sorted(c.replace("region::", "") for c in rc.columns
                       if c.startswith("region::") and rc[c].notna().any())
        return rc, names

    def _apply_region_filter(block, sp, pop, regions):
        """Keep only targets 'clean' vs EVERY picked region: focal-DA-vs-region effect
        > 0 (DA expresses the target more than that region, so a drug on it has little
        off-target hold there). Genes lacking region data for a picked region are dropped
        (cannot confirm clean). Returns (filtered_block, n_pass)."""
        rc = _region_matrix(sp, pop)[0]
        cols = [f"region::{r}" for r in regions] if rc is not None else []
        cols = [c for c in cols if rc is not None and c in rc.columns]
        if rc is None or not cols:
            return block, len(block)
        idx = set(rc.index.astype(str))

        def _clean(g):
            g = str(g)
            if g not in idx:
                return False
            row = rc.loc[g]
            if isinstance(row, pd.DataFrame):
                row = row.iloc[0]
            vals = pd.to_numeric(row[cols], errors="coerce")
            return bool(vals.notna().all() and (vals > 0).all())
        keep = block["human_gene"].astype(str).map(_clean)
        return block[keep.values].copy(), int(keep.sum())

    def _gather_target_panels(gene, pop):
        """Per-gene data for the five shared scientific panels (used by BOTH the
        Target dossier and each mechanistic target inside the Drug dossier). Memoised
        by (species, pop, gene, trait) so re-expanding a drug's targets is cheap."""
        gene = str(gene or "").upper()
        active_trait = None if context.value == "none" else trait.value
        key = (
            species.value,
            pop,
            gene,
            active_trait,
            model_species.value,
        )
        if key in _panel_memo:
            return _panel_memo[key]
        tid, _ = _resolve_target_id(release, gene)
        # Cross-species selectivity is population-exact. A missing matched
        # population is shown as unavailable, never replaced by its family.
        xspec = {}
        for sp in ("human", "mouse", "macaque"):
            sub = selectivity[selectivity["species"].eq(sp)
                              & selectivity["human_gene"].astype(str).eq(gene)
                              & selectivity["trait_id"].eq("pd")]
            pick = sub[sub["population_id"].astype(str).eq(pop)]
            v = pd.to_numeric(pick.get("within_da_effect"), errors="coerce").dropna()
            xspec[sp] = float(v.iloc[0]) if len(v) else np.nan
        # Conservation VERDICT for this (gene, population), from the SAME
        # definition the shortlist and the manuscript use: a candidate in both
        # species, agreeing in direction. Two effect sizes side by side are not
        # a conservation call -- each species must clear its own access-window
        # and significance bar first.
        def _verdict(comparator):
            """The single conservation call for this (gene, population)."""
            try:
                calls = A.cross_species_conservation(
                    selectivity, trait=trait_id, population=pop,
                    comparator_species=comparator,
                    paralog_pooled=(conservation if comparator == "mouse"
                                    else rhesus_conservation))
            except Exception:  # noqa: BLE001 - dossier must still render
                return None
            if gene not in calls.index:
                return None
            return calls.loc[gene].to_dict()

        xspec["_cons"] = _verdict("mouse")
        xspec["_rhesus_cons"] = _verdict("macaque")
        # Bind the mouse verdict locally. Without this the paralog fill-in below raises
        # NameError on every call, which both dossier views catch and render as
        # "Target/Drug dossier error: name 'cons' is not defined" -- i.e. the entire
        # dossier layer fails closed. The identically named `cons` in
        # _target_panels_html is a different scope and never reached this one.
        cons = xspec["_cons"]
        if species.value == "human":
            chosen = model_species.value
            xspec["_display_species"] = (
                ("human", "mouse", "macaque")
                if chosen == "both"
                else ("human", chosen)
            )
        elif species.value == "mouse":
            xspec["_display_species"] = ("mouse", "human")
        else:
            xspec["_display_species"] = ("macaque", "human")
        # The 7 paralog-pooled genes (e.g. AGTR1 -> Agtr1a/Agtr1b) have NO 1:1 mouse row in
        # `selectivity`, so the mouse chip used to read "n/a not measured" -- which was wrong:
        # it IS measurable once the paralogs are pooled. Fill it from the pooled estimate.
        if cons and pd.isna(xspec.get("mouse")) and pd.notna(cons.get("m_effect")):
            xspec["mouse"] = float(cons["m_effect"])
            xspec["_mouse_pooled"] = cons.get("mouse_paralogs")
        # Per-cell coupling across all traits. Population identity is exact: Anxa1,
        # families, and subtypes each require their own materialized rows.
        # target-centric cross-disease ranking (item 1).
        coupling, diseases, unavail = None, [], []
        if tid:
            tcx = _tbl("target_trait_coupling",
                       [("target_id", "==", tid), ("species", "==", species.value)])
            if not tcx.empty and "population_id" in tcx.columns:
                base = tcx[tcx["population_id"].astype(str).eq(pop)
                           & tcx["is_primary_method"].astype(bool)]
                for t, label in TRAITS.items():
                    sub = base[base["trait_id"].eq(t)]
                    if sub.empty:
                        diseases.append((label, np.nan, np.nan, np.nan, np.nan, False))
                        unavail.append((label, "missing exact population row"))
                        continue
                    estimated = sub[sub["status"].astype(str).eq("estimated")]
                    if estimated.empty:
                        status = str(sub.iloc[0].get("status") or "not estimable")
                        diseases.append((label, np.nan, np.nan, np.nan, np.nan, False))
                        unavail.append((label, status))
                        continue
                    r0 = estimated.iloc[0]
                    est = pd.to_numeric(r0["estimate"], errors="coerce")
                    lo = pd.to_numeric(r0["ci_low"], errors="coerce")
                    hi = pd.to_numeric(r0["ci_high"], errors="coerce")
                    p = pd.to_numeric(r0["p_value"], errors="coerce")
                    sig = bool((pd.notna(lo) and lo > 0) or (pd.notna(hi) and hi < 0))
                    diseases.append((label, est, lo, hi, p, sig))
                    if active_trait is not None and t == active_trait:
                        coupling = {"estimate": est, "ci_low": lo, "ci_high": hi,
                                    "q_value": pd.to_numeric(r0["q_value"], errors="coerce"),
                                    "stability": r0.get("stability_status")}
        # disease genetics: current trait, else other-trait evidence (item 2)
        genetics, genetics_other = [], []
        if tid and active_trait is not None:
            g = _tbl("causal_genetics_evidence",
                     [("target_id", "==", tid), ("trait_id", "==", active_trait)])
            for _, gr in g.head(4).iterrows():
                h4 = pd.to_numeric(gr.get("h4"), errors="coerce")
                genetics.append({"study": str(gr.get("study_trait") or "GWAS"),
                                 "evidence_type": str(gr.get("evidence_type") or "gwas"),
                                 "method": str(gr.get("finemapping_method") or ""),
                                 "conf": str(gr.get("credible_set_confidence") or ""),
                                 "coloc": (f'{h4:.2f}' if pd.notna(h4) else ""),
                                 "biosample": str(gr.get("biosample_name") or "")})
            if not genetics:
                gall = _tbl("causal_genetics_evidence", [("target_id", "==", tid)])
                if not gall.empty:
                    gall = gall[gall["trait_id"].astype(str) != active_trait]
                    for t, grp in gall.groupby(gall["trait_id"].astype(str)):
                        h4 = pd.to_numeric(grp.get("h4"), errors="coerce").max()
                        types = sorted({str(x).replace("colocalisation_", "").replace(
                            "locus_to_gene", "L2G") for x in grp.get("evidence_type", [])})
                        genetics_other.append({
                            "label": TRAITS.get(t, t), "h4": (f"{h4:.2f}" if pd.notna(h4) else ""),
                            "types": " · ".join(types[:3]),
                            "_s": (float(h4) if pd.notna(h4) else -1.0)})
                    genetics_other.sort(key=lambda o: -o["_s"])
        elif tid:
            gall = _tbl("causal_genetics_evidence", [("target_id", "==", tid)])
            if not gall.empty:
                for t, grp in gall.groupby(gall["trait_id"].astype(str)):
                    h4 = pd.to_numeric(grp.get("h4"), errors="coerce").max()
                    genetics_other.append({
                        "label": TRAITS.get(t, t),
                        "h4": (f"{h4:.2f}" if pd.notna(h4) else ""),
                        "types": " · ".join(sorted({
                            str(x).replace("colocalisation_", "").replace(
                                "locus_to_gene", "L2G"
                            )
                            for x in grp.get("evidence_type", [])
                        })[:3]),
                        "_s": (float(h4) if pd.notna(h4) else -1.0),
                    })
                genetics_other.sort(key=lambda item: -item["_s"])
        cov_state = gcov_map.get(active_trait, (None, 0))
        region_prof = _region_for(species.value, pop, gene)
        out = {"tid": tid, "xspec": xspec, "coupling": coupling, "genetics": genetics,
               "genetics_other": genetics_other, "cov_state": cov_state,
               "region_prof": region_prof, "diseases": diseases, "unavail": unavail}
        _panel_memo[key] = out
        return out

    def _target_clinical_section(drugs):
        """Study-level clinical evidence for every FDA drug mapped to a target."""
        as_of = _clinical_as_of()
        snapshot = (
            f' Snapshot current through {escape(as_of)}.'
            if as_of
            else " Frozen release snapshot."
        )
        blocks = []
        total = 0
        for drug in drugs:
            contexts = _trial_context_for_moiety(drug["moiety"])
            disease_blocks = []
            drug_total = 0
            for context in contexts:
                trials = context.get("trials") or []
                drug_total += len(trials)
                total += len(trials)
                detail = f' · {escape(str(context.get("detail") or ""))}' if context.get("detail") else ""
                disease_blocks.append(
                    '<details class="fda-rd-tdetails">'
                    '<summary><span class="sgene">'
                    f'{escape(str(context["trait"]))}</span> '
                    f'<b>{escape(str(context["stage"]))}</b>{detail}</summary>'
                    f'{_trial_rows_html(trials)}</details>'
                )
            if disease_blocks:
                blocks.append(
                    '<details class="fda-rd-tdetails">'
                    '<summary><span class="sgene" style="text-transform:capitalize">'
                    f'{escape(str(drug["name"]))}</span> '
                    f'<span class="seff">{drug_total} linked studies</span></summary>'
                    f'{"".join(disease_blocks)}</details>'
                )
        if not blocks:
            return (
                '<div class="fda-rd-sech">Clinical development for target drugs</div>'
                '<div class="fda-rd-sub">No matched study-level record is present '
                f'in the frozen linked-trial table.{snapshot} This is not proof of '
                'absence.</div>'
            )
        return (
            '<div class="fda-rd-sech">Clinical development for target drugs '
            f'({total} linked studies)</div>'
            '<div class="fda-rd-sub">Expand a drug and disease to inspect every '
            'matched ClinicalTrials.gov study and registered primary result in the frozen '
            'registry-wide evidence table. Drug links require a unique exact intervention '
            f'alias; ambiguous names are retained in the audit and not guessed.{snapshot}</div>'
            + "".join(blocks)
        )

    def _target_body(gene):
        gene = str(gene or "").upper()
        pop = selectivity_population()
        if not gene or pop is None:
            return pn.pane.HTML(_RD_CSS + '<div class="fda-rd-sub">Type or pick a target above '
                                'to open its dossier.</div>')
        try:
            d = _gather_target_panels(gene, pop)
            tid = d["tid"]
            block = state.get("block", pd.DataFrame())
            row = None
            if not block.empty:
                m = block[block["human_gene"].astype(str).eq(gene)]
                row = m.iloc[0] if not m.empty else None
            actions = _action_map(target_id=tid) if tid else {}
            potency = _potency_map(target_id=tid) if tid else {}
            drugs, seen = [], set()
            if not primary_edges.empty:
                for _, e in primary_edges[primary_edges["human_gene"].astype(str).eq(gene)].iterrows():
                    mid = str(e["moiety_id"])
                    if mid in seen:
                        continue
                    seen.add(mid)
                    nm = moieties.loc[moieties["moiety_id"].astype(str).eq(mid), "preferred_name"]
                    lab, cls = _ACTION_LABEL.get(actions.get(mid, ""), ("binder", "other"))
                    drugs.append({"name": (str(nm.iloc[0]).lower() if len(nm) else mid),
                                  "moiety": mid, "act": lab, "act_cls": cls,
                                  "potency": potency.get(mid), "cns": _cns_for_moiety(mid)})
            drugs = drugs[:12]
            html = _target_view_html(gene, row, d["xspec"], drugs, d["genetics"],
                                     d["genetics_other"], d["cov_state"], d["coupling"],
                                     d["region_prof"], d["diseases"], d["unavail"],
                                     pop, context_label(),
                                     _target_clinical_section(drugs))
            return pn.pane.HTML(_RD_CSS + html, sizing_mode="stretch_width")
        except Exception as exc:  # noqa: BLE001
            return pn.pane.HTML(_RD_CSS + f'<div class="fda-rd-warn">Target dossier error: {exc}</div>')

    def _entity_rail(body_fn, hint):
        """Target rail: searchable list of every measurable target + its primary FDA
        drug (filterable by gene OR drug). Clicking a row swaps only the dossier."""
        opts = list(target.options) or ([target.value] if target.value else [])
        rdf = pd.DataFrame({"Target": opts,
                            "FDA drug": [drugs_map[g].title() if drugs_map.get(g) else ""
                                         for g in opts]})
        rail = pn.widgets.Tabulator(
            rdf, show_index=False, selectable=1, disabled=True, header_filters=True,
            pagination=None, layout="fit_columns", height=560, width=286,
            stylesheets=tab_css, widths={"Target": 104, "FDA drug": 160})

        def _pick(event):
            sel = event.new
            if sel and 0 <= sel[0] < len(rail.value):
                g = str(rail.value.iloc[sel[0]]["Target"])
                if g and g != target.value:
                    target.value = g
        rail.param.watch(_pick, "selection")
        rail_col = pn.Column(
            pn.pane.HTML(_RD_CSS + '<div class="fda-rd-ctrl">all measurable targets</div>'
                         f'<div class="fda-rd-hint" style="margin:0 0 6px">{hint}</div>'),
            rail, width=300)
        return pn.Row(
            rail_col,
            pn.Column(pn.bind(body_fn, target), sizing_mode="stretch_width", min_width=520),
            sizing_mode="stretch_width", styles={"gap": "22px", "align-items": "flex-start"})

    def target_view():
        return _entity_rail(_target_body, "")

    def _drug_clinical_index():
        """moiety_id -> {brand, generic, marketed, status, year, route}. Built ONCE
        (~0.6s, vectorised) so the Shortlist board can show clinician columns without
        a per-row disk hit. Brand prefers a currently-marketed, non-generic-looking
        proprietary name (Otezla over APREMILAST, Teveten over EPROSARTAN MESYLATE)."""
        if "_drugclin" in state:
            return state["_drugclin"]
        idx = {}
        try:
            summary = _tbl("active_moiety_product_summary")
            if not summary.empty:
                for row in summary.itertuples(index=False):
                    idx[str(row.moiety_id)] = {
                        "brand": str(row.brand or ""),
                        "generic": str(row.generic_name or ""),
                        "marketed": bool(row.marketed),
                        "status": str(row.status or ""),
                        "year": (
                            int(row.approval_year)
                            if pd.notna(row.approval_year)
                            else None
                        ),
                        "route": str(row.route or ""),
                        "n_products": int(row.n_products),
                    }
                state["_drugclin"] = idx
                return idx
            sm = _tbl("substance_active_moiety_edges")[["substance_id", "moiety_id"]]
            pi = _tbl("product_ingredients")[["substance_id", "product_id", "route"]]
            pr = _tbl("regulatory_products")[["product_id", "proprietary_name", "nonproprietary_name",
                      "currently_marketed", "earliest_approved_orig_submission_date"]]
            # single-ingredient products (so a mono-drug brand – Diovan – beats a
            # combo – Exforge HCT – for the same moiety).
            ning = pi.groupby("product_id")["substance_id"].nunique()
            mp = sm.merge(pi, on="substance_id").merge(pr, on="product_id")
            if not mp.empty:
                mp["moiety_id"] = mp["moiety_id"].astype(str)
                gmap = {str(k): str(v) for k, v in zip(moieties["moiety_id"], moieties["preferred_name"])}
                mp["generic"] = mp["moiety_id"].map(gmap).fillna("")
                pnU = mp["proprietary_name"].fillna("").astype(str).str.upper().str.replace(r"[^A-Z]", "", regex=True)
                genU = mp["generic"].str.upper().str.replace(r"[^A-Z]", "", regex=True)
                generic_like = np.array([bool(g) and (g in p) for p, g in zip(pnU, genU)])
                mono = (mp["product_id"].map(ning).fillna(9) == 1)
                mp["cm"] = mp["currently_marketed"].fillna(False).astype(bool)
                mp["bs"] = (mono.astype(int) * 3 + mp["cm"].astype(int)
                            + (~generic_like).astype(int) * 2
                            + mp["proprietary_name"].notna().astype(int))
                mp["yr"] = pd.to_datetime(mp["earliest_approved_orig_submission_date"],
                                          errors="coerce").dt.year
                mk = mp.groupby("moiety_id")["cm"].any()
                yr = mp.groupby("moiety_id")["yr"].min()
                npq = mp.groupby("moiety_id")["product_id"].nunique()
                best = mp.sort_values("bs", ascending=False).drop_duplicates("moiety_id")
                for b in best.itertuples(index=False):
                    mid = str(b.moiety_id)
                    marketed = bool(mk.get(mid, False))
                    y = yr.get(mid)
                    brand_fields = (
                        b.proprietary_name,
                        b.nonproprietary_name,
                        b.generic,
                    )
                    brand = next(
                        (
                            str(value).title()
                            for value in brand_fields
                            if pd.notna(value) and str(value).strip()
                        ),
                        "",
                    )
                    idx[mid] = {"brand": brand, "generic": str(b.generic or ""),
                                "marketed": marketed, "status": ("Rx" if marketed else "Discontinued"),
                                "year": (int(y) if pd.notna(y) else None),
                                "route": str(b.route or "").lower(),
                                "n_products": int(npq.get(mid, 0))}
        except Exception:  # noqa: BLE001
            idx = {}
        state["_drugclin"] = idx
        return idx

    def _representative_moiety_map():
        """One stable active moiety per gene, shared by Disease and Shortlist."""
        if "_repmoiety" in state:
            return state["_repmoiety"]
        clin = _drug_clinical_index()
        n_targets = (primary_edges.groupby(primary_edges["moiety_id"].astype(str))["human_gene"]
                     .nunique().to_dict() if not primary_edges.empty else {})
        out = {}
        if not drug_pairs.empty:
            for gene, group in drug_pairs.groupby("Target"):
                mids = sorted(
                    set(group["Moiety"].astype(str)),
                    key=lambda mid: (
                        1 if clin.get(mid, {}).get("marketed") else 0,
                        -int(n_targets.get(mid, 99)),
                        clin.get(mid, {}).get("n_products", 0),
                        1 if clin.get(mid, {}).get("brand") else 0,
                    ),
                    reverse=True,
                )
                out[str(gene)] = mids[0] if mids else None
        state["_repmoiety"] = out
        return out

    def _action_index():
        """(moiety_id, gene) -> (action_label, css_class) from the curated action
        consensus. Built once (fixes the AGTR1 'angiotensin ii' agonist mislabel by
        letting the board show real direction per drug)."""
        if "_actidx" in state:
            return state["_actidx"]
        out = {}
        try:
            ad = _tbl("drug_target_action_summary", [("entity_type", "==", "active_moiety")])
            if not ad.empty:
                for eid, hg, ac in zip(ad["entity_id"].astype(str), ad["human_gene"].astype(str),
                                       ad["action_consensus"].astype(str)):
                    out[(eid, hg)] = _ACTION_LABEL.get(ac, ("binder", "other"))
        except Exception:  # noqa: BLE001
            out = {}
        state["_actidx"] = out
        return out

    # short chip labels ({D} -> the trait code, e.g. PD); the disease is the tab
    # context, so trial phases don't repeat it.
    _STAGE_PTS = {"APPROVAL": (25, "FDA approved · {D}"),
                  "PHASE4": (21, "Phase 4"), "PHASE_4": (21, "Phase 4"),
                  "PHASE3": (20, "Phase 3"), "PHASE_3": (20, "Phase 3"),
                  "PHASE2|PHASE3": (20, "Phase 2/3"), "PHASE_2_3": (20, "Phase 2/3"),
                  "PHASE2": (16, "Phase 2"), "PHASE_2": (16, "Phase 2"),
                  "PHASE1|PHASE2": (16, "Phase 1/2"), "PHASE_1_2": (16, "Phase 1/2"),
                  "PHASE1": (12, "Phase 1"), "PHASE_1": (12, "Phase 1"),
                  "EARLY_PHASE1": (12, "Early Ph 1"), "EARLY_PHASE_1": (12, "Early Ph 1")}

    def _trial_index():
        """(moiety_id, trait_id) -> (stage rank, stage, NCT) from the frozen
        FDA-label and ClinicalTrials.gov concordance build."""
        if "_trialidx" in state:
            return state["_trialidx"]
        out = {}
        try:
            tp = _tbl("drug_trial_phase")
            if not tp.empty:
                for mid, tr, stg, rk, nct in zip(tp["moiety_id"].astype(str),
                                                 tp["trait_id"].astype(str),
                                                 tp["max_stage"].astype(str),
                                                 pd.to_numeric(tp["stage_rank"], errors="coerce").fillna(0),
                                                 tp["nct_id"].astype(str)):
                    out[(mid, tr)] = (int(rk), stg, nct)
        except Exception:  # noqa: BLE001
            out = {}
        state["_trialidx"] = out
        return out

    def _concordance_index():
        """Disease-specific FDA indication, live-trial, and outcome annotations."""
        if "_concordance" in state:
            return state["_concordance"]
        out = {}
        try:
            frame = _tbl("drug_clinical_concordance")
            columns = list(frame.columns)
            for values in frame.itertuples(index=False, name=None):
                row = dict(zip(columns, values))
                out[(str(row["moiety_id"]), str(row["trait_id"]))] = row
        except Exception:  # noqa: BLE001
            out = {}
        state["_concordance"] = out
        return out

    def _clinical_as_of():
        """Release-wide date for the frozen ClinicalTrials.gov snapshot."""
        values = [
            str(row.get("evidence_as_of"))
            for row in _concordance_index().values()
            if row.get("evidence_as_of") is not None
            and str(row.get("evidence_as_of")).lower() not in {"", "nan", "none"}
        ]
        return max(values) if values else ""

    def _fda_label_as_of():
        """Recorded export date for the separately versioned FDA-label source."""
        try:
            manifest = release.manifest_metadata()
            readiness = (
                manifest.get("readiness", {})
                if isinstance(manifest, dict)
                else {}
            )
            label_state = readiness.get(
                "label_acquisition_invariants", {}
            ) or {}
            value = str(label_state.get("export_date", "")).strip()
            return "" if value.lower() in {"", "nan", "none"} else value
        except Exception:  # noqa: BLE001
            return ""

    def _trial_context_for_moiety(mid):
        """All atlas diseases and every study in the frozen linked-trial table."""
        rows = _tbl("drug_clinical_concordance", [("moiety_id", "==", str(mid))])
        if rows.empty:
            return []
        evidence = _tbl("drug_trial_evidence", [("moiety_id", "==", str(mid))])
        trials_by_trait = {}
        if not evidence.empty:
            evidence = evidence.sort_values(
                ["trait_id", "phase_rank", "nct_id"],
                ascending=[True, False, True],
                kind="stable",
            )
            for trait_id, group in evidence.groupby(
                evidence["trait_id"].astype(str), sort=False
            ):
                trials_by_trait[str(trait_id)] = group.to_dict("records")
        rows = rows[
            rows["is_fda_approved_for_trait"].astype(bool)
            | pd.to_numeric(rows["n_trials"], errors="coerce").fillna(0).gt(0)
        ]
        rows = rows.sort_values("stage_rank", ascending=False, kind="stable")
        out = []
        for _, row in rows.iterrows():
            trait_id = str(row.get("trait_id") or "")
            stage = str(row.get("stage_label") or "")
            outcome = str(row.get("outcome_status") or "")
            active = int(pd.to_numeric(row.get("n_active_trials"), errors="coerce") or 0)
            detail = []
            if active:
                detail.append(f"{active} active trial{'s' if active != 1 else ''}")
            if outcome not in {"", "unreported", "no_registered_trial"}:
                detail.append(f"outcome {outcome}")
            out.append({"trait": TRAITS.get(trait_id, trait_id),
                        "stage": stage,
                        "detail": " · ".join(detail),
                        "nct": str(row.get("representative_nct_id") or ""),
                        "trials": trials_by_trait.get(trait_id, [])})
        return out

    def _gene_targetid():
        """human_gene -> target_id (HGNC), for the coupling lookup. Built once."""
        if "_g2t" in state:
            return state["_g2t"]
        d = {}
        try:
            reg = _tbl("human_target_gene_registry")
            if not reg.empty:
                d = dict(zip(reg["human_gene"].astype(str), reg["target_id"].astype(str)))
        except Exception:  # noqa: BLE001
            d = {}
        state["_g2t"] = d
        return d

    def _drug_indication(mid):
        """FDA indications_and_usage excerpt from the compact moiety index."""
        cache = state.setdefault("_indcache", {})
        if mid in cache:
            return cache[mid]
        ind = ""
        try:
            rows = _tbl(
                "active_moiety_indication_excerpts",
                [("moiety_id", "==", mid)],
            )
            if not rows.empty:
                ind = str(rows.iloc[0].get("indication_excerpt") or "")
            else:
                # Correctness fallback for deployments that have not published
                # the compact derived index yet. This is slower but preserves the
                # same source-label evidence instead of silently dropping it.
                sm = _tbl(
                    "substance_active_moiety_edges",
                    [("moiety_id", "==", mid)],
                )
                substance_ids = (
                    sorted(set(sm["substance_id"].astype(str)))
                    if not sm.empty
                    else []
                )
                ingredients = _tbl(
                    "product_ingredients",
                    [("substance_id", "in", substance_ids)],
                )
                product_ids = (
                    sorted(set(ingredients["product_id"].astype(str)))[:120]
                    if not ingredients.empty
                    else []
                )
                label_edges = _tbl(
                    "regulatory_label_entity_edges",
                    [
                        ("entity_type", "==", "regulatory_product"),
                        ("entity_id", "in", product_ids),
                    ],
                )
                label_ids = (
                    sorted(set(label_edges["label_id"].astype(str)))[:60]
                    if not label_edges.empty
                    else []
                )
                sections = _tbl(
                    "regulatory_label_sections",
                    [
                        ("label_id", "in", label_ids),
                        ("section_name", "==", "indications_and_usage"),
                    ],
                )
                for text_value in (
                    sections["section_text"].dropna().astype(str)
                    if not sections.empty
                    else []
                ):
                    text_value = " ".join(text_value.split())
                    if len(text_value) > 12:
                        ind = text_value
                        break
        except Exception:  # noqa: BLE001
            ind = ""
        cache[mid] = ind
        return ind

    def _cns_for_moiety(mid):
        """B3DB CNS-penetration summary from the compact active-moiety index."""
        cache = state.setdefault("_cnscache", {})
        if mid in cache:
            return cache[mid]
        out = {"bbb": [], "logbb": None, "logbb_n": 0}
        try:
            if "_cnsidx" not in state:
                frame = _tbl("active_moiety_cns_summary")
                state["_cnsidx"] = (
                    frame.set_index(frame["moiety_id"].astype(str))
                    if not frame.empty
                    else frame
                )
            frame = state["_cnsidx"]
            if not frame.empty and mid in frame.index:
                row = frame.loc[mid]
                if isinstance(row, pd.DataFrame):
                    row = row.iloc[0]
                out = {
                    "bbb": json.loads(str(row.get("bbb_classes_json") or "[]")),
                    "logbb": (
                        float(row["median_logbb"])
                        if pd.notna(row.get("median_logbb"))
                        else None
                    ),
                    "logbb_n": int(row.get("logbb_n") or 0),
                }
            elif frame.empty:
                contexts = _tbl(
                    "drug_target_trait_contexts",
                    [
                        ("entity_id", "==", mid),
                        ("context_type", "==", "cns_exposure"),
                    ],
                )
                if not contexts.empty:
                    out = _cns_summary_from_values(
                        contexts["value"].dropna().tolist()
                    )
        except Exception:  # noqa: BLE001
            pass
        cache[mid] = out
        return out

    def _drug_context_for_moiety(mid):
        """DrugCentral drug-disease relationships (indication / off-label /
        contraindication) for a drug. Jurisdiction is unresolved, so these are
        supporting context, kept separate from openFDA on-label indications."""
        cache = state.setdefault("_dcctxcache", {})
        if mid in cache:
            return cache[mid]
        kinds = {"structured_indication_jurisdiction_unresolved": "indication",
                 "structured_off_label_use": "off_label",
                 "structured_contraindication_jurisdiction_unresolved": "contraindication"}
        out = {"indication": [], "off_label": [], "contraindication": []}
        try:
            c = _tbl("drug_target_trait_contexts",
                     [("entity_id", "==", mid), ("context_type", "in", list(kinds))])
            if not c.empty:
                for _, r in c.iterrows():
                    k = kinds.get(str(r["context_type"]))
                    if not k:
                        continue
                    dis = str(r["value"]).split(" [DrugCentral")[0].strip()
                    if dis and dis not in out[k]:
                        out[k].append(dis)
        except Exception:  # noqa: BLE001
            pass
        for k in out:
            out[k] = out[k][:8]
        cache[mid] = out
        return out

    def _drug_dossier_by_moiety(mid):
        """Render the dossier for a specific FDA drug (active moiety)."""
        try:
            mid = str(mid)
            mrow = moieties[moieties["moiety_id"].astype(str).eq(mid)]
            name = str(mrow.iloc[0]["preferred_name"]).lower() if not mrow.empty else mid
            klass = str(mrow.iloc[0].get("substance_class", "") or "") if not mrow.empty else ""
            act_map = _action_map(moiety_id=mid)
            potency = _potency_map(moiety_id=mid)
            block = state.get("block", pd.DataFrame())
            dual_genes = (set(block[block["is_dual"].astype(bool)]["human_gene"].astype(str))
                          if not block.empty else set())
            pop_label = selectivity_population()
            targets = []
            for g in sorted(set(primary_edges[primary_edges["moiety_id"].astype(str).eq(mid)]
                                ["human_gene"].astype(str))):
                lab, cls = _ACTION_LABEL.get(act_map.get(g, ""), ("binder", "other"))
                targets.append({"gene": g, "act": lab, "act_cls": cls, "potency": potency.get(g),
                                "dual": (pop_label if pop_label and g in dual_genes else "")})
            poly = {}
            p = _tbl("drug_polypharmacology_summary", [("entity_id", "==", mid)])
            if not p.empty:
                poly = p.iloc[0].to_dict()
            products = []
            try:
                sm = _tbl("substance_active_moiety_edges", [("moiety_id", "==", mid)])
                sids = sorted(set(sm["substance_id"].astype(str))) if not sm.empty else []
                if sids:
                    pi = _tbl("product_ingredients", [("substance_id", "in", sids)])
                    pids = sorted(set(pi["product_id"].astype(str)))[:200] if not pi.empty else []
                    if pids:
                        pr = _tbl("regulatory_products", [("product_id", "in", pids)])
                        if not pr.empty:
                            for _, p2 in pr.drop_duplicates("proprietary_name").head(6).iterrows():
                                products.append({
                                    "name": str(p2.get("proprietary_name") or p2.get("nonproprietary_name") or ""),
                                    "form": str(p2.get("dosage_form") or ""),
                                    "route": str(p2.get("route") or ""),
                                    "status": str(p2.get("marketing_status") or "")})
            except Exception:  # noqa: BLE001
                products = []
            dual_hits = [t for t in targets if t["dual"]]
            # OFF-TARGET / POPULATION PORTFOLIO. A drug can be pharmacologically clean yet
            # population-DILUTED: ethosuximide engages only CACNA1G/H/I (vs gabapentin's 34
            # registry targets), but of those only CACNA1G is Anxa1-enriched -- CACNA1H is
            # flat in human (q=1.00) and DEPLETED in mouse. Selectivity is a property of the
            # target, not the drug, so the drug inherits the mixture of its targets.
            # Pure evidence: every engaged target's own effect/tier in the focal population,
            # plus counts. No weights, no composite score, no thresholds of our invention.
            portfolio_html = ""
            if pop_label and not block.empty and targets:
                bi = block.copy()
                bi["_g"] = bi["human_gene"].astype(str)
                bi = bi.drop_duplicates("_g").set_index("_g")
                prow, n_sel, n_meas, n_counter = [], 0, 0, 0
                for t in targets:
                    g = t["gene"]
                    if g not in bi.index:
                        prow.append((g, None, "not in atlas")); continue
                    r = bi.loc[g]
                    eff = pd.to_numeric(r.get("within_da_effect"), errors="coerce")
                    tier = str(r.get("tier", ""))
                    if not bool(r.get("ci_callable", False)) or pd.isna(eff):
                        prow.append((g, None, "not estimable")); continue
                    n_meas += 1
                    if tier in ("dual", "dual_candidate", "selective", "borderline"):
                        n_sel += 1
                    if eff < 0:
                        n_counter += 1
                    prow.append((g, float(eff), A.TIER_LABEL.get(tier, tier)))
                items = "".join(
                    f'<div class="rddline"><span class="rdk">{g}</span> '
                    + (f'<b style="color:{"#1d7a46" if e > 0 else "#a03027"}">{e:+.2f}</b> '
                       f'<span style="opacity:.75">{lab}</span>' if e is not None
                       else f'<span style="opacity:.6">{lab}</span>') + '</div>'
                    for g, e, lab in prow)
                warn = ""
                if n_meas and n_sel < n_meas:
                    warn = (f' <b style="color:#a03027">{n_meas - n_sel} of {n_meas}</b> '
                            'engaged targets are NOT selective in this population, so the drug '
                            'is population-diluted relative to its best target.')
                if n_counter:
                    warn += (f' {n_counter} engaged target(s) are <b>depleted</b> here '
                             '(effect &lt; 0) &ndash; engagement acts against the population.')
                portfolio_html = (
                    f'<div class="fda-rd-sech">Target portfolio in {pop_label}</div>'
                    '<div class="fda-rd-sub" style="margin-bottom:6px">Within-DA selectivity of '
                    f'<b>every</b> target this drug engages ({len(targets)} in the curated '
                    'primary-mechanism registry). Selectivity belongs to the target; a drug '
                    f'inherits the mixture of its own.{warn}</div>' + items)
            # item 3: full per-target scientific panels, one collapsible block per
            # mechanistic target, dual/selective first (kinase inhibitors stay
            # scannable), first expanded. Reuses the exact Target-dossier helpers.
            per_target_html = ""
            if pop_label:
                brank = {}
                if not block.empty:
                    for _, br in block.iterrows():
                        brank[str(br["human_gene"])] = (
                            2 if bool(br.get("is_dual")) else
                            (1 if bool(br.get("within_selective")) else 0),
                            float(pd.to_numeric(br.get("within_da_effect"), errors="coerce") or 0.0))
                ordered = sorted(targets, key=lambda t: brank.get(t["gene"], (-1, -99.0)),
                                 reverse=True)
                # CAP the expensive part. _gather_target_panels() costs about as much as
                # opening a full Target dossier (several filtered parquet reads each), and this
                # loop used to run over EVERY engaged target -- 36 for pimozide, 100+ for the
                # HTR2A-class binders -- synchronously, which froze the app on Target -> Drug.
                # The portfolio block above already lists all targets cheaply, so only the
                # top-ranked few need full panels.
                PANEL_CAP = 8
                blocks = []
                if len(ordered) > PANEL_CAP:
                    rest = ", ".join(t["gene"] for t in ordered[PANEL_CAP:])
                    blocks.append(
                        '<div class="fda-rd-sub" style="margin:6px 0 10px">Full panels shown for '
                        f'the top <b>{PANEL_CAP}</b> of {len(ordered)} engaged targets; the rest '
                        f'are in the portfolio above ({rest}). Open any of them from the Target '
                        'view for full detail.</div>')
                for i, t in enumerate(ordered[:PANEL_CAP]):
                    g = t["gene"]
                    dp = _gather_target_panels(g, pop_label)
                    within = dp["xspec"].get("human")
                    eff_txt = (f'sel {within:+.2f}' if within is not None and pd.notna(within)
                               else 'not measured')
                    du = '<span class="du">DUAL</span>' if t["dual"] else ''
                    summ = (f'<span class="sgene">{g}</span>'
                            f'<span class="act {t["act_cls"]}">{t["act"]}</span>{du}'
                            f'<span class="seff">{eff_txt}</span>')
                    panels = _target_panels_html(
                        g, dp["xspec"], dp["coupling"], dp["genetics"], dp["genetics_other"],
                        dp["cov_state"], dp["region_prof"], dp["diseases"], dp["unavail"],
                        pop_label, context_label())
                    blocks.append(f'<details class="fda-rd-tdetails"{" open" if i == 0 else ""}>'
                                  f'<summary>{summ}</summary>{panels}</details>')
                # portfolio summary first: the reader sees the on/off-target mixture before
                # drilling into any single target's panels.
                per_target_html = portfolio_html + "".join(blocks)
            html = _drug_view_html(name, mid, klass, targets, poly, dual_hits, products,
                                   per_target_html, pop_label or "", context_label(),
                                   _drug_indication(mid), _cns_for_moiety(mid),
                                   _drug_context_for_moiety(mid),
                                   _trial_context_for_moiety(mid))
            return pn.pane.HTML(_RD_CSS + html, sizing_mode="stretch_width")
        except Exception as exc:  # noqa: BLE001
            return pn.pane.HTML(_RD_CSS + f'<div class="fda-rd-warn">Drug dossier error: {exc}</div>')

    def _drug_body(gene):
        """Gene -> its primary FDA drug dossier (used when a target is the cursor)."""
        gene = str(gene or "").upper()
        if primary_edges.empty or not gene:
            return pn.pane.HTML(_RD_CSS + '<div class="fda-rd-sub">Search or pick an FDA drug '
                                'on the left to open its dossier.</div>')
        de = primary_edges[primary_edges["human_gene"].astype(str).eq(gene)]
        if de.empty:
            return pn.pane.HTML(_RD_CSS + '<div class="fda-rd-sub">No FDA drug maps to '
                                f'<b>{gene}</b> under curated primary-mechanism evidence.</div>')
        return _drug_dossier_by_moiety(str(de.iloc[0]["moiety_id"]))

    def drug_view():
        """Drug-driven: rail = every (FDA drug -> target) pair, searchable by drug
        name; a click opens THAT drug's dossier and points the 3D map at its target."""
        dossier = pn.Column(sizing_mode="stretch_width", min_width=520)

        def _show(mid):
            dossier.objects = [_drug_dossier_by_moiety(mid)]
        # Honor a drug picked from the unified search / rail (exact moiety) across
        # reactive pane rebuilds. A one-shot value causes the next harmless rerender
        # to fall back to the target's alphabetically first drug.
        pend = state.get("selected_moiety")
        g0 = str(target.value or "").upper()
        if pend:
            _show(str(pend))
        elif not drug_pairs.empty and g0:
            hit = drug_pairs[drug_pairs["Target"].eq(g0)]
            if not hit.empty:
                _show(str(hit.iloc[0]["Moiety"]))
        if not len(dossier.objects):
            dossier.objects = [pn.pane.HTML(_RD_CSS + '<div class="fda-rd-sub">Search or pick an '
                               'FDA drug on the left to open its dossier.</div>')]
        rdf = (drug_pairs[["Drug", "Target", "Moiety"]].copy() if not drug_pairs.empty
               else pd.DataFrame({"Drug": [], "Target": [], "Moiety": []}))
        rail = pn.widgets.Tabulator(
            rdf, show_index=False, selectable=1, disabled=True, header_filters=True,
            pagination=None, layout="fit_columns", height=560, width=286,
            stylesheets=tab_css, hidden_columns=["Moiety"],
            widths={"Drug": 172, "Target": 92})

        def _pick(event):
            sel = event.new
            if sel and 0 <= sel[0] < len(rail.value):
                r = rail.value.iloc[sel[0]]
                state["selected_moiety"] = str(r["Moiety"])
                _show(state["selected_moiety"])
                g = str(r["Target"])
                if g != target.value:
                    target.value = g
        rail.param.watch(_pick, "selection")
        rail_col = pn.Column(
            pn.pane.HTML(_RD_CSS + '<div class="fda-rd-ctrl">all FDA drugs</div>'
                         '<div class="fda-rd-hint" style="margin:0 0 6px">search or click any FDA '
                         'drug – opens its dossier and colours the UMAP by its target</div>'),
            rail, width=300)
        return pn.Row(rail_col, dossier, sizing_mode="stretch_width",
                      styles={"gap": "22px", "align-items": "flex-start"})

    def shortlist_view():
        if context.value == "none":
            ranked = _ranked_candidates(state.get("block", pd.DataFrame()), SIG_MODE)
            anatomy_table = pn.widgets.Tabulator(
                _table_df(
                    ranked,
                    drugs_map,
                    _model_evidence_map(selectivity_population()),
                ),
                show_index=False,
                selectable=1,
                disabled=True,
                header_filters={
                    "Target": {
                        "type": "input",
                        "func": "like",
                        "placeholder": "gene",
                    },
                    "Drug": {
                        "type": "input",
                        "func": "like",
                        "placeholder": "drug",
                    },
                },
                layout="fit_columns",
                sizing_mode="stretch_width",
                height=520,
                hidden_columns=["gene", "vs brain"],
                stylesheets=tab_css,
                widths={
                    "Target": 110,
                    "Class": 96,
                    "vs rest": 88,
                    "Flags": 110,
                    "Model evidence": 150,
                    "Drug": 180,
                },
                formatters={
                    "Target": {"type": "html"},
                    "Class": {"type": "html"},
                    "Flags": {"type": "html"},
                    "Model evidence": {"type": "html"},
                },
                text_align={"vs rest": "right"},
            )

            def _pick_anatomy_target(event):
                if not event.new:
                    return
                index = event.new[0]
                if 0 <= index < len(anatomy_table.value):
                    gene = str(anatomy_table.value.iloc[index]["gene"])
                    if gene:
                        target.value = gene
                        view.value = "Target"

            anatomy_table.param.watch(_pick_anatomy_target, "selection")
            return pn.Column(
                pn.pane.HTML(
                    _RD_CSS
                    + '<div class="fda-rd-kick">Anatomy-only shortlist</div>'
                    + '<div class="fda-rd-h2">Targets ranked only by focal '
                    'anatomical selectivity</div>'
                    + '<div class="fda-rd-sub">No disease vulnerability, genetics, '
                    'clinical-development stage, or readiness heuristic enters this '
                    'view. Click a row to open its target dossier.</div>'
                ),
                anatomy_table,
                sizing_mode="stretch_width",
            )
        sp, tr, tl = species.value, trait.value, TRAITS[trait.value]
        pop = selectivity_population()
        if pop is None:
            return pn.pane.HTML(
                _RD_CSS + '<div class="fda-rd-warn">No selectivity landscape is available '
                'for the current focal population, so no shortlist can be calculated.</div>',
                sizing_mode="stretch_width")
        block = A.context_slice(selectivity, species=sp, trait="pd", population=pop)
        clean_regions = list(region_filter.value or [])
        if clean_regions:
            block, _ = _apply_region_filter(block, sp, pop, clean_regions)
        ranked = _ranked_candidates(block, SIG_MODE)
        ev = effects[effects["species"].eq(sp) & effects["trait_id"].eq(tr)
                     & effects["analysis_role"].eq("primary") & effects["is_primary_cohort"].eq(True)]
        vuln = {}
        for _, e in ev.iterrows():
            lo = pd.to_numeric(e.get("ci_low"), errors="coerce")
            eff = pd.to_numeric(e.get("effect"), errors="coerce")
            vuln[str(e["population_id"])] = (float(eff) if pd.notna(eff) else None,
                                             bool(pd.notna(lo) and lo > 0))
        gen = _tbl("causal_genetics_evidence", [("trait_id", "==", tr)])
        gen_genes = set(gen["human_gene"].astype(str)) if not gen.empty and "human_gene" in gen else set()
        # ONE conservation definition (see fda_atlas_analysis): candidate in
        # BOTH species, same direction. NOT the old significance-only
        # `conservation_label`, which ignored the access-window rule and so
        # marked broadly expressed genes conserved.
        try:
            _cs = A.cross_species_conservation(
                selectivity, trait=tr, population=str(pop),
                comparator_species="mouse", paralog_pooled=conservation)
            _conserved_genes = set(
                _cs.index[_cs["status"].eq(A.CONSERVED)].astype(str))
        except Exception:  # noqa: BLE001 - never block the shortlist
            _conserved_genes = set()
        cons = (
            _conserved_genes
            if _conserved_genes
            else set()
        )
        cands = []
        for _, r in ranked.iterrows():
            gene, candidate_pop = str(r["human_gene"]), str(r["population_id"])
            q = pd.to_numeric(r.get("within_da_q_fda"), errors="coerce")
            veff, vis = vuln.get(candidate_pop, (None, False))
            if veff is None:
                focal_vuln = [vuln[p] for p in state.get("focal_pops", []) if p in vuln]
                if focal_vuln:
                    veff, vis = max(focal_vuln, key=lambda item: item[0] or float("-inf"))
            bw = pd.to_numeric(r["brainwide_effect"], errors="coerce")
            bwq = pd.to_numeric(r.get("brainwide_q_value"), errors="coerce")
            score = pd.to_numeric(r.get("within_da_percentile"), errors="coerce")
            brain_score = pd.to_numeric(r.get("brainwide_percentile"), errors="coerce")
            joint_score = pd.to_numeric(r.get("dual_selectivity_score"), errors="coerce")
            joint_rank = pd.to_numeric(r.get("dual_selectivity_rank"), errors="coerce")
            cands.append({"gene": gene, "pop": candidate_pop, "drug": drugs_map.get(gene),
                          "within": float(pd.to_numeric(r["within_da_effect"], errors="coerce")),
                          "brain": (float(bw) if pd.notna(bw) else None),
                          "score": (float(score) if pd.notna(score) else 0.0),
                          "brain_score": (float(brain_score) if pd.notna(brain_score) else None),
                          "joint_score": (float(joint_score) if pd.notna(joint_score) else None),
                          "joint_rank": (int(joint_rank) if pd.notna(joint_rank) else None),
                          "wq": (float(q) if pd.notna(q) else None),
                          # Read the tier the analysis layer already computed;
                          # do NOT recompute it. `is_dual` is
                          # within_selective AND brain_pos AND brain_q_sig
                          # (fda_atlas_analysis.context_slice), and the local
                          # recomputation dropped the within_selective gate --
                          # so the card awarded the gold DUAL chip to targets
                          # the dossier it links to reports as merely
                          # `dual_candidate`. Measured on this release: 42 of
                          # 149 DUAL chips (28%) disagreed, all over-claiming,
                          # including AGTR1, TH, DRD2, RET and SLC6A3.
                          "dual_sel": bool(r.get("is_dual")),
                          "within_selective": bool(r.get("within_selective")),
                          "tier": str(r.get("tier") or ""),
                          # brain-wide specificity WITHOUT the within-DA gate:
                          # `dual_sel` is the tier, and the "brain-wide
                          # specific" filter must not silently inherit the
                          # within-DA requirement (it hid 42 real rows).
                          "brain_specific": bool(pd.notna(bw) and bw > 0
                                                 and pd.notna(bwq) and bwq < 0.05),
                          "vuln": vis, "veff": veff,
                          "genetics": gene in gen_genes, "conserved": gene in cons})
        # Candidate membership is biological: every target returned by the shared
        # focal-vs-pooled-rest-of-DA enrichment rule. Expand each target to every
        # curated direct-primary, single-protein FDA active moiety so filtering one
        # drug never hides a different eligible drug for the same target.
        clin = _drug_clinical_index()
        acts = _action_index()
        trial = _trial_index()
        concordance = _concordance_index()
        g2t = _gene_targetid()
        cpk = {}
        cpx = _tbl("target_trait_coupling", [("species", "==", sp), ("trait_id", "==", tr)])
        if not cpx.empty:
            cpx = cpx[cpx["is_primary_method"].astype(bool)
                      & cpx["status"].astype(str).eq("estimated")]
            _stab = (cpx["stability_status"].astype(str)
                     if "stability_status" in cpx else
                     pd.Series("stable_sign", index=cpx.index))
            for tid, popid, est, lo, hi, stab in zip(
                    cpx["target_id"].astype(str), cpx["population_id"].astype(str),
                    pd.to_numeric(cpx["estimate"], errors="coerce"),
                    pd.to_numeric(cpx["ci_low"], errors="coerce"),
                    pd.to_numeric(cpx["ci_high"], errors="coerce"),
                    _stab):
                cpk[(tid, popid)] = (est, bool((pd.notna(lo) and lo > 0)
                                               or (pd.notna(hi) and hi < 0)),
                                     str(stab))
        g2mids = (primary_edges.groupby(primary_edges["human_gene"].astype(str))["moiety_id"]
                  .apply(lambda s: set(s.astype(str))).to_dict() if not primary_edges.empty else {})
        moiety_names = (
            dict(zip(moieties["moiety_id"].astype(str),
                     moieties["preferred_name"].astype(str)))
            if not moieties.empty
            else {}
        )

        def _as_int(value):
            numeric = pd.to_numeric(value, errors="coerce")
            return int(numeric) if pd.notna(numeric) else 0

        def _dev(c):
            mid = str(c.get("moiety") or "")
            info = concordance.get((mid, tr), {}) if mid else {}
            approved_value = info.get("is_fda_approved_for_trait", False)
            approved = bool(approved_value) if pd.notna(approved_value) else False
            n_trials = _as_int(info.get("n_trials"))
            active = _as_int(info.get("n_active_trials"))
            best, stage, nct = trial.get((mid, tr), (0, "", "")) if mid else (0, "", "")
            if best > 0 and stage in _STAGE_PTS:
                _, lab = _STAGE_PTS[stage]
                suffix = ""
                if active:
                    suffix = " · active"
                outcome = str(info.get("outcome_status") or "")
                if outcome in {"positive", "negative", "mixed"}:
                    suffix += f" · {outcome}"
                return {
                    "rank": _as_int(info.get("stage_rank")) or int(best),
                    "label": lab.replace("{D}", tr.upper()) + suffix,
                    "nct": nct,
                    "approved": approved,
                    "n_trials": n_trials,
                    "active": active,
                    "outcome": outcome,
                }
            if best > 0:
                return {
                    "rank": _as_int(info.get("stage_rank")) or int(best),
                    "label": "in trial" + (" · active" if active else ""),
                    "nct": nct,
                    "approved": approved,
                    "n_trials": n_trials or 1,
                    "active": active,
                    "outcome": str(info.get("outcome_status") or ""),
                }
            ci = clin.get(str(c.get("moiety")), {}) if c.get("moiety") else {}
            if ci.get("marketed"):
                return {
                    "rank": 1, "label": "approved (other)", "nct": "",
                    "approved": False, "n_trials": n_trials, "active": active,
                    "outcome": str(info.get("outcome_status") or ""),
                }
            return {
                "rank": 0,
                "label": "discontinued" if c.get("moiety") else "no linked drug",
                "nct": "", "approved": False, "n_trials": n_trials,
                "active": active, "outcome": str(info.get("outcome_status") or ""),
            }

        def _mechr(c):
            """Direction verdict, gated on the coupling SIGN being trustworthy.

            Returns (verdict, sign_is_confident). The verdict is read off the
            SIGN of the target-trait coupling estimate, which is only firm when
            that sign survives a leave-one-donor-out refit AND the CI excludes
            zero. Mouse never clears that bar (n=4 donors, 1 residual df, so the
            LOO refit does not exist and the release marks every row
            `not_estimable`); 47% of human couplings are `loo_sign_unstable`.
            The verdict is still returned in both cases -- n=4 is the data we
            have -- but the caller renders an unconfident one as a hollow chip
            and keeps it out of the ranking.
            """
            tid = g2t.get(c["gene"])
            cc = cpk.get((tid, c["pop"])) if tid else None
            a = c["mech"][1] if c.get("mech") else None
            if not cc or a not in ("inh", "ag"):
                return "unresolved", False
            est, sig, stability = cc
            want = "inh" if est > 0 else "ag"
            verdict = "match" if a == want else "opp"
            return verdict, bool(stability == "stable_sign" and sig)

        allc = []
        for base in cands:
            mids = sorted(g2mids.get(base["gene"], set())) or [None]
            for mid in mids:
                c = dict(base)
                ci = clin.get(str(mid), {}) if mid else {}
                c["moiety"] = mid
                c["drug"] = (
                    moiety_names.get(str(mid), c.get("drug"))
                    if mid
                    else None
                )
                c["brand"] = ci.get("brand")
                c["status"] = ci.get("status")
                c["year"] = ci.get("year")
                c["mech"] = acts.get((str(mid), c["gene"])) if mid else None
                c["mech_verdict"], c["mech_sign_confident"] = _mechr(c)
                dev = _dev(c)
                c["dev_rank"] = dev["rank"]
                c["dev_label"] = dev["label"]
                c["dev_nct"] = dev["nct"]
                c["approved_for_trait"] = dev["approved"]
                c["n_trials"] = dev["n_trials"]
                c["has_active_trial"] = bool(dev["active"])
                c["trial_outcome"] = dev["outcome"]
                c["is_dual"] = bool(c.get("dual_sel"))
                allc.append(c)

        # CNS penetration (B3DB): preload every candidate drug in one read.
        _mids = sorted({str(c["moiety"]) for c in allc if c.get("moiety")})
        _cc = state.setdefault("_cnscache", {})
        _todo = [m for m in _mids if m not in _cc]
        if _todo:
            _cx = _tbl("drug_target_trait_contexts",
                       [("context_type", "==", "cns_exposure"), ("entity_id", "in", _todo)])
            _byid = ({m: g["value"].dropna().tolist()
                      for m, g in _cx.groupby(_cx["entity_id"].astype(str))}
                     if not _cx.empty else {})
            for m in _todo:
                _cc[m] = _cns_summary_from_values(_byid.get(m, []))

        for c in allc:
            c["cns_label"] = (
                _cns_label(_cc.get(str(c["moiety"])))
                if c.get("moiety")
                else "no linked drug"
            )
        allc.sort(
            key=lambda c: (
                -(float(c.get("score") or 0)),
                c["gene"],
                str(c.get("drug") or ""),
            )
        )

        head = pn.pane.HTML(_RD_CSS
            + '<div class="fda-rd-kick">Candidate explorer</div>'
            + f'<div class="fda-rd-h2">{tl} target and drug candidates in {pop}</div>'
            # No as-of caption here: `clinical_meta` already renders the same
            # ClinicalTrials.gov / FDA-label dates one line above, at tab level,
            # so data currency stays visible without being printed twice. The
            # methods prose moves into the disclosure below so the explorer
            # opens on its controls and results rather than on a paragraph.
            + '<details class="fda-rd-about"><summary>About this view</summary>'
            + '<div class="fda-rd-aboutbody">'
            + '<p>Target membership is determined only by '
            + 'focal-population enrichment versus pooled rest of DA under the shared '
            + 'FDA-family rule. Each eligible target is expanded to every curated '
            + 'direct-primary, single-protein FDA active moiety. Rank by within-DA '
            + 'selectivity, brain-wide selectivity, or both. The default joint rank is '
            + 'the persisted minimum of the two direction-aware percentiles, so a weak '
            + 'axis cannot be hidden by a strong one. No author-weighted readiness '
            + 'score is used.</p>'
            + (
                f'<p><b>Clinical snapshot:</b> '
                f'ClinicalTrials.gov through {escape(_clinical_as_of())}; '
                f'FDA label export {escape(_fda_label_as_of() or "date unavailable")}. '
                'Trial evidence refreshes weekly from the registry. FDA labels remain '
                'a separately versioned source snapshot.</p>'
                if _clinical_as_of()
                else '<p><b>Clinical snapshot:</b> The public app '
                'reads a versioned snapshot, not live registry queries.</p>'
            )
            + '</div></details>')
        min_score = pn.widgets.FloatSlider(
            # Unnamed: the toolbar group already carries the label, so a name
            # here would print "minimum enrichment percentile" twice. The
            # slider still shows its live value.
            name="", start=0, end=100, step=1,
            value=0, width=230, stylesheets=inp_css,
        )
        evidence_filter = pn.widgets.CheckBoxGroup(
            name="",
            options=[
                "vulnerable focal population",
                "human genetics",
                "conserved in mouse",
                "brain-wide specific",
            ],
            # One row of four rather than a four-row column, so the group is a
            # toolbar item and not the thing that sets the bar's height. The
            # host stylesheet centres the 15px checkbox row on the same line as
            # the 34px selects -- the wrapper alone cannot reach inside the
            # widget's shadow root, which is where the top-alignment happens.
            inline=True,
            # Centring only. Do NOT add gap/flex-wrap here: the four labels
            # already fill the 660px group, and any extra spacing wraps them
            # onto a second line, which is worse than the original offset.
            stylesheets=[":host{display:flex;align-items:center;min-height:34px}"],
        )
        mechanism_filter = pn.widgets.Select(
            name="", options=[
                "Any mechanism",
                "Known action",
                "Direction match",
                "Direction opposes",
                "Direction unresolved",
            ], value="Any mechanism", width=210, stylesheets=inp_css,
        )
        cns_filter = pn.widgets.Select(
            name="", options=[
                "Any CNS evidence",
                "BBB penetrant",
                "BBB non-penetrant",
                "Mixed CNS evidence",
                "Unknown CNS evidence",
            ], value="Any CNS evidence", width=210, stylesheets=inp_css,
        )
        development_filter = pn.widgets.Select(
            name="", options=[
                "Any development stage",
                "FDA approved for selected disease",
                "Active clinical trial",
                "Phase 3 or 4",
                "Any registered trial",
                "Approved for another indication",
                "No linked drug",
            ], value="Any development stage", width=230, stylesheets=inp_css,
        )
        has_brain_rank = any(
            c.get("brain_score") is not None and pd.notna(c.get("brain_score"))
            for c in allc
        )
        # "Within DA" leads because it is the only axis populated for every
        # candidate: the joint rank exists for 37.5% of them and the brain-wide
        # percentile is clamped to 0 for 69%, so either would leave most of the
        # list unordered. It is also the measurement the shortlist is built on.
        rank_options = (
            ["Within DA", "Both axes", "Brain-wide"]
            if has_brain_rank
            else ["Within DA"]
        )
        rank_mode = pn.widgets.RadioButtonGroup(
            name="candidate ranking",
            options=rank_options,
            value=rank_options[0],
            button_type="default",
            button_style="outline",
            width=300 if has_brain_rank else 120,
        )
        top_n = pn.widgets.Select(
            # Multiples of three: .fda-rd-rgrid is
            # repeat(auto-fill, minmax(330px, 1fr)), which is 3 columns at the
            # usual pane width, so 10 left a single orphan card on a fourth row.
            name="", options=[6, 9, 12, 15], value=9,
            width=105, stylesheets=inp_css,
        )
        stbl = pn.widgets.Tabulator(
            _candidate_table_df([]), show_index=False, selectable=1, disabled=True,
            header_filters={"Target": {"type": "input", "func": "like", "placeholder": "gene"},
                            "Population": {"type": "input", "func": "like", "placeholder": "pop"},
                            "Mechanism": {"type": "input", "func": "like", "placeholder": "mech"},
                            "Drug": {"type": "input", "func": "like", "placeholder": "drug"},
                            "Development": {"type": "input", "func": "like", "placeholder": "stage"}},
            pagination=None, layout="fit_data_stretch", height=610,
            sizing_mode="stretch_width", hidden_columns=["gene", "moiety"], stylesheets=tab_css,
            widths={"Target": 112, "Drug": 160, "Population": 120, "Enrichment": 92,
                    "DA pct": 72, "Brain pct": 78, "Joint pct": 76,
                    "FDA q": 76, "Vulnerability": 96,
                    "Brain-wide": 88, "Mechanism": 116, "Development": 166,
                    "CNS": 78, "Evidence": 128},
            formatters={"Target": {"type": "html"}, "Mechanism": {"type": "html"},
                        "Development": {"type": "html"}, "CNS": {"type": "html"},
                        "Evidence": {"type": "html"}},
            text_align={"Enrichment": "right", "DA pct": "right",
                        "Brain pct": "right", "Joint pct": "right",
                        "FDA q": "right", "Vulnerability": "right",
                        "Brain-wide": "right"})

        def _open_candidate(g):
            # open the TARGET dossier (one gene, one panel set) – much faster than
            # the Drug dossier, which eagerly renders panels for every mechanistic
            # target of the drug. The target dossier lists its FDA drugs anyway.
            target.value = g
            view.value = "Target"

        def _spick(event):
            se = event.new
            if se and 0 <= se[0] < len(stbl.value):
                r = stbl.value.iloc[se[0]]
                if str(r["gene"]):
                    _open_candidate(str(r["gene"]))
        stbl.param.watch(_spick, "selection")
        count_pane = pn.pane.HTML("", sizing_mode="stretch_width")
        cards_pane = pn.pane.HTML("", sizing_mode="stretch_width")

        # Tier BEFORE effect size. AGTR1 in Anxa1 is a near-miss (dual_candidate,
        # q=0.0547) with the largest effect in the population, so an effect-only
        # sort put it above HCRTR2, KCNK10 and CDK6, which actually cleared the
        # gate. A shortlist must not rank a candidate above a formal call.
        _TIER_RANK = {"dual": 0, "selective": 1, "dual_candidate": 2,
                      "borderline": 3}

        def _rank_key(candidate):
            gene = str(candidate["gene"])
            drug = str(candidate.get("drug") or "")
            tier = _TIER_RANK.get(str(candidate.get("tier") or ""), 4)
            if rank_mode.value == "Both axes":
                joint_rank = candidate.get("joint_rank")
                return (
                    tier,
                    joint_rank is None,
                    int(joint_rank) if joint_rank is not None else 10**9,
                    -float(candidate.get("joint_score") or 0),
                    -float(candidate.get("score") or 0),
                    gene,
                    drug,
                )
            if rank_mode.value == "Brain-wide":
                score = candidate.get("brain_score")
                return (
                    tier,
                    score is None or pd.isna(score),
                    -float(score) if score is not None and pd.notna(score) else 0,
                    -float(candidate.get("score") or 0),
                    gene,
                    drug,
                )
            return (
                tier,
                -float(candidate.get("score") or 0),
                gene,
                drug,
            )

        def _apply(*_):
            c = [
                x for x in allc
                if 100 * float(x.get("score") or 0) >= min_score.value
            ]
            rq = evidence_filter.value
            if "vulnerable focal population" in rq:
                c = [x for x in c if x.get("vuln")]
            if "human genetics" in rq:
                c = [x for x in c if x["genetics"]]
            if "conserved in mouse" in rq:
                c = [x for x in c if x["conserved"]]
            if "brain-wide specific" in rq:
                c = [x for x in c if x.get("brain_specific")]

            mf = mechanism_filter.value
            if mf == "Known action":
                c = [x for x in c if x.get("mech")]
            elif mf == "Direction match":
                c = [x for x in c if str(x.get("mech_verdict", "")).startswith("match")]
            elif mf == "Direction opposes":
                c = [x for x in c if str(x.get("mech_verdict", "")).startswith("opp")]
            elif mf == "Direction unresolved":
                c = [x for x in c if x.get("mech_verdict") == "unresolved"]

            cf = cns_filter.value
            if cf == "BBB penetrant":
                c = [x for x in c if str(x.get("cns_label", "")).startswith("BBB+")]
            elif cf == "BBB non-penetrant":
                c = [x for x in c if str(x.get("cns_label", "")).startswith("BBB-")]
            elif cf == "Mixed CNS evidence":
                c = [x for x in c if x.get("cns_label") == "CNS mixed"]
            elif cf == "Unknown CNS evidence":
                c = [x for x in c if x.get("cns_label") in {
                    "CNS unknown", "no linked drug",
                }]

            df = development_filter.value
            if df == "FDA approved for selected disease":
                c = [x for x in c if x.get("approved_for_trait")]
            elif df == "Active clinical trial":
                c = [x for x in c if x.get("has_active_trial")]
            elif df == "Phase 3 or 4":
                c = [x for x in c if "Phase 3" in str(x.get("dev_label", ""))
                     or "Phase 4" in str(x.get("dev_label", ""))]
            elif df == "Any registered trial":
                c = [x for x in c if int(x.get("n_trials") or 0) > 0]
            elif df == "Approved for another indication":
                c = [x for x in c if x.get("dev_label") == "approved (other)"]
            elif df == "No linked drug":
                c = [x for x in c if not x.get("moiety")]

            c = sorted(c, key=_rank_key)
            rows_by_gene = {}
            for candidate in c:
                rows_by_gene.setdefault(candidate["gene"], []).append(candidate)
            top = []
            top_genes = set()
            for candidate in c:
                gene = candidate["gene"]
                if gene in top_genes:
                    continue
                representative = max(
                    rows_by_gene[gene],
                    key=lambda row: (
                        # Direction OUTRANKS clinical stage. Previously the key
                        # started at approved_for_trait and never consulted
                        # direction at all, so an approved drug that pushes the
                        # target the wrong way represented the target even when
                        # a matching drug existed.
                        _direction_rank(row),
                        bool(row.get("approved_for_trait")),
                        int(row.get("dev_rank") or 0),
                        bool(row.get("has_active_trial")),
                        bool(row.get("mech")),
                        str(row.get("drug") or ""),
                    ),
                )
                top.append(representative)
                top_genes.add(gene)
                if len(top) >= int(top_n.value):
                    break
            remaining = [candidate for candidate in c
                         if candidate["gene"] not in top_genes]
            cards_pane.object = (
                _RD_CSS
                + '<div class="fda-rd-sech" style="margin:14px 0 7px">'
                f'Top {len(top)} targets by {escape(rank_mode.value.lower())}</div>'
                + '<div class="fda-rd-rgrid">'
                + "".join(
                    _candidate_card_html(
                        candidate, index, rank_mode.value,
                        # counted over the SURVIVING rows for this gene, so the
                        # denominator reflects the filters the user has applied
                        drug_counts=drug_totals.get(candidate["gene"], (0, 0)),
                    )
                    for index, candidate in enumerate(top, 1)
                )
                + "</div>"
            )
            stbl.value = _candidate_table_df(remaining)
            n_targets = len({x["gene"] for x in c})
            n_drugs = len({str(x["moiety"]) for x in c if x.get("moiety")})
            count_pane.object = (_RD_CSS + '<div class="fda-rd-sech" style="margin:10px 0 4px">'
                                 f'{n_targets} targets · {n_drugs} drugs · {len(c)} target-drug rows '
                                 '<span style="font-weight:500;color:#8b959d;font-size:11px">· '
                                 f'top {len(top)} targets are cards; the table contains '
                                 'all remaining target-drug rows and its headers remain '
                                 'independently sortable</span></div>')
        # Denominator for "showing 1 of N FDA drugs": counted over EVERY curated
        # moiety for the target, not the post-filter survivors. Counting the
        # filtered set made the card contradict itself -- Anxa1/PGR read
        # "1 of 2 · none direction-matching" when PGR has 20 drugs of which 18
        # match; the filters narrow what you are looking at, not what exists.
        all_rows_by_gene = {}
        for candidate in allc:
            all_rows_by_gene.setdefault(candidate["gene"], []).append(candidate)
        drug_totals = {
            gene: (len({str(row.get("moiety")) for row in rows if row.get("moiety")}),
                   len({str(row.get("moiety")) for row in rows
                        if row.get("moiety")
                        and str(row.get("mech_verdict") or "").startswith("match")}))
            for gene, rows in all_rows_by_gene.items()
        }

        for control in (
            min_score, evidence_filter, mechanism_filter, cns_filter,
            development_filter, rank_mode, top_n,
        ):
            control.param.watch(_apply, "value")
        _apply()
        # Compact control bar. Each group MUST be sizing_mode="fixed": app.py
        # sets a global pn.extension(sizing_mode="stretch_width"), so a plain
        # pn.Column here inherits width:100% and the FlexBox is forced to one
        # control per row -- which is why this read as an unorganised vertical
        # stack rather than the toolbar it was written as.
        def _grp(label, widget, width):
            # Every group gets the SAME 34px control band with its widget
            # vertically centred in it. Measured before this: the selects and
            # the ranking buttons are all 34px, but the checkbox group is 15px
            # and the slider carries its own value line, so top-aligning them
            # left the checkbox text and the slider track sitting off the
            # selects' centre line by up to 19px.
            return pn.Column(
                pn.pane.HTML(_RD_CSS + f'<div class="fda-rd-ctrl">{label}</div>',
                             margin=0, sizing_mode="stretch_width"),
                pn.Column(widget, margin=0, sizing_mode="stretch_width",
                          styles={"min-height": "34px",
                                  "justify-content": "center"}),
                width=width, sizing_mode="fixed", margin=0,
                styles={"gap": "4px"},
            )

        filt = pn.FlexBox(
            _grp("minimum enrichment percentile", min_score, 236),
            _grp("mechanism", mechanism_filter, 216),
            _grp("CNS / BBB", cns_filter, 216),
            _grp("clinical development", development_filter, 236),
            _grp("candidate ranking", rank_mode, 306 if has_brain_rank else 126),
            _grp("top cards", top_n, 110),
            _grp("require target evidence", evidence_filter, 660),
            sizing_mode="stretch_width",
            styles={"gap": "12px 22px", "align-items": "flex-start",
                    "margin": "12px 0 4px", "padding": "12px 14px",
                    "background": "#fbfcfd", "border": "1px solid #eceff2",
                    "border-radius": "10px"},
        )
        return pn.Column(
            head, filt, count_pane, cards_pane,
            pn.pane.HTML(
                _RD_CSS
                + '<div class="fda-rd-sech" style="margin:18px 0 6px">'
                'Remaining candidates</div>'
                + '<div class="fda-rd-sub">Click a row to open its target dossier. '
                'Click any column header to sort the remaining rows.</div>'
            ),
            stbl, sizing_mode="stretch_width")

    def render(v):
        try:
            if v == "Shortlist":
                return shortlist_view()
            if v == "Target":
                return target_view()
            if v == "Drug":
                return drug_view()
            if "_stable_disease_view" not in state:
                state["_stable_disease_view"] = disease_view()
            return state["_stable_disease_view"]
        except Exception as exc:  # noqa: BLE001
            return _card(pn.pane.HTML(_RD_CSS + f'<div class="fda-rd-warn">View error: {exc}</div>'))

    # ---- watchers -------------------------------------------------------
    def refresh_open_non_disease_view(*_):
        dirty = state.setdefault(
            "_secondary_dirty_views", {"Shortlist", "Target", "Drug"}
        )
        dirty.update({"Shortlist", "Target", "Drug"})
        refresh = state.get("_refresh_current_secondary")
        if refresh is not None and view.value != "Disease":
            refresh()

    def on_context(*_):
        if state.get("_context_refresh"):
            return
        state["_context_refresh"] = True
        try:
            compute_focal()
            refresh_disease()
            refresh_landscape()
        finally:
            state["_context_refresh"] = False
        refresh_open_non_disease_view()

    def on_focal(*_):
        # compute_focal may change focal.value while a broader disease/species/
        # resolution update is already rebuilding the same panes.
        if state.get("_context_refresh"):
            return
        if focal_mode.value == "Labeled":
            labeled = A.labeled_focus_populations(species=species.value,
                                                  selectivity=selectivity, effects=effects,
                                                  hierarchy=resolution.value,
                                                  trait=(
                                                      None
                                                      if context.value == "none"
                                                      else trait.value
                                                  ))
            fam = labeled.get(focal.value, {})
            state["focal_pops"] = fam.get("populations", [focal.value] if focal.value else [])
        refresh_disease()
        refresh_landscape()
        update_crumb()
        refresh_open_non_disease_view()

    def on_visible_context(event):
        if event.new == "none" and focal_mode.value != "Labeled":
            focal_mode.value = "Labeled"
            return
        if event.new != "none" and trait.value != event.new:
            trait.value = event.new
            return
        on_context()
        follow_umap()
        update_crumb()

    context.param.watch(on_visible_context, "value")
    trait.param.watch(on_context, "value")
    species.param.watch(on_context, "value")
    resolution.param.watch(on_context, "value")
    focal_mode.param.watch(on_context, "value")
    focal.param.watch(on_focal, "value")
    def _on_model_species(*_):
        refresh_landscape()
        update_crumb()
        refresh_open_non_disease_view()

    def _on_region_filter(*_):
        refresh_landscape()
        if view.value == "Shortlist":
            refresh_open_non_disease_view()

    model_species.param.watch(_on_model_species, "value")
    region_filter.param.watch(_on_region_filter, "value")
    anxa1_toggle.param.watch(lambda *_: refresh_disease(), "value")
    scale_mode.param.watch(lambda *_: refresh_disease(), "value")
    def _on_target(*_):
        # Target selection is part of auto-follow. It never pauses synchronization.
        # Context-driven target replacement follows the current view's normal color
        # rule; an explicit target click/search colors that gene immediately.
        if state.get("_auto_target"):
            follow_umap()
        else:
            state["manual_color"] = None
            if not autofollow.value:
                autofollow.value = True
            else:
                state["autofollow"] = True
            send_gene(target.value)
        update_crumb()
    target.param.watch(_on_target, "value")
    view.param.watch(lambda *_: (follow_umap(), update_crumb()), "value")

    def _resolve_omni(query):
        query = str(query or "").strip()
        kind, gene, mid = _omni_map.get(
            query, _omni_aliases.get(query.casefold(), (None, None, None))
        )
        if not gene:
            return False
        if kind == "drug":
            state["selected_moiety"] = mid
            state.setdefault("_secondary_dirty_views", set()).add("Drug")
        else:
            state.pop("selected_moiety", None)
        if target.value != gene:
            target.value = gene
        else:
            _on_target()
        view.value = "Drug" if kind == "drug" else "Target"
        return True

    def _on_omni(event):
        _resolve_omni(event.new)

    def _on_omni_input(event):
        # Bokeh may accept the first autocomplete option on Enter even when the
        # user typed a different exact gene or drug alias. Resolve exact live
        # input immediately so the typed entity always wins. Wait when the
        # exact alias is also a prefix of another alias, such as ACE versus
        # ACE2 or Acebutolol, so normal typing does not open an intermediate
        # dossier.
        query = str(event.new or "").strip()
        folded = query.casefold()
        longer_alias_exists = any(
            alias != folded and alias.startswith(folded)
            for alias in _omni_aliases
        )
        if folded in _omni_aliases and not longer_alias_exists:
            _resolve_omni(query)

    omni.param.watch(_on_omni, "value")
    omni.param.watch(_on_omni_input, "value_input")
    # unsupervised-mode controls: recompute the vulnerable set + its panels
    granularity.param.watch(lambda *_: refresh_unsup(), "value")
    manual_subtypes.param.watch(lambda *_: refresh_unsup(), "value")

    def _on_threshold(*_):
        if state.get("_thr_lock"):
            return
        state["thr_manual"] = True      # user moved it: keep their value until context changes
        refresh_unsup()
    threshold.param.watch(_on_threshold, "value")

    def choose_from_plot(event):
        click = event.new
        if click and click.get("points"):
            cd = click["points"][0].get("customdata")
            if cd:
                target.value = str(cd if isinstance(cd, str) else cd[0])
    land_plot.param.watch(choose_from_plot, "click_data")

    def choose_from_table(event):
        sel = event.new
        if not sel:
            return
        df = land_table.value
        i = sel[0]
        if 0 <= i < len(df):
            g = str(df.iloc[i]["gene"])
            if g and g != target.value:
                target.value = g
    land_table.param.watch(choose_from_table, "selection")


    # (focal population is chosen via the Step-1 selector; the forest is a static
    # HTML panel matching the mockup, so there is no plot-click handler here.)

    # initial build – suppress UMAP recolors during the compute (they fire scDRS then
    # gene, a wasted double recolor of 22k 3D points), then send one at the end.
    # Use the same representative active ingredient everywhere a one-drug summary is
    # shown, so Disease and Shortlist never label the same target with different drugs.
    _moiety_names = dict(zip(moieties["moiety_id"].astype(str),
                             moieties["preferred_name"].astype(str)))
    for _gene, _mid in _representative_moiety_map().items():
        if _mid in _moiety_names:
            drugs_map[_gene] = _moiety_names[_mid].lower()
    state["_suppress_umap"] = True
    compute_focal()
    refresh_disease()
    refresh_landscape()
    state["_suppress_umap"] = False
    # Boot on the webapp's default categorical map (HMoE subtype), NOT an auto-followed
    # scDRS/gene recolor. Auto-follow (if on) engages on the first FDA selection change.
    update_crumb()

    if pn.state.location is not None:
        try:
            pn.state.location.sync(atlas_state, {"trait": "fda_trait",
                                                 "species": "fda_species",
                                                 "view": "fda_view"})
        except Exception:  # noqa: BLE001
            pass

    # Auto-follow is a real corner control now (the old banner had no buttons).
    def _resync(*_):
        follow_umap()
        update_crumb()

    def _restore_default_color():
        """Snap the 3D map back to the user's LAST non-FDA colouring (or the startup
        default, HMoE subtype) when auto-follow is switched off."""
        if species.value != "human":
            return
        dc = state.get("last_user_color") or state.get("default_color_mode")
        if dc and "color_mode" in w:
            state["_own_color"] = True
            state["_suppress_umap"] = True
            try:
                w["color_mode"].value = dc
            finally:
                state["_suppress_umap"] = False
                state["_own_color"] = False

    def _toggle_follow(event):
        state["autofollow"] = bool(event.new)
        if event.new:
            state["manual_color"] = None   # re-enabling clears any manual override
            _resync()                      # follow the current selection again
        elif not state.get("manual_color"):
            _restore_default_color()       # plain OFF (no pin) -> default colouring
        # else: a FOCUS-bar pin is active -> leave its gene colouring in place
        update_crumb()

    autofollow.param.watch(_toggle_follow, "value")

    clinical_updated = _clinical_as_of() or "date unavailable"
    fda_label_updated = _fda_label_as_of() or "date unavailable"
    clinical_meta = pn.pane.HTML(
        _RD_CSS
        + '<div class="fda-rd-clinical-meta" title="The weekly automated job '
        'updates only the ClinicalTrials.gov evidence tables. Integration, scDRS, '
        'and cross-species conservation are excluded. FDA label acquisition is a '
        'separate versioned release process.">'
        'ClinicalTrials.gov through '
        f'<b>{escape(clinical_updated)}</b> · weekly refresh · FDA label export '
        f'<b>{escape(fda_label_updated)}</b></div>',
        sizing_mode="stretch_width",
        margin=0,
    )

    # Compact toolbar. All controls pack from the left and wrap as units, avoiding
    # the large empty center and clipped Step-1 labels on wide screens.
    header = pn.Column(
        pn.FlexBox(
            pn.Column(pn.pane.HTML(_RD_CSS + '<div class="fda-rd-navlabel">view</div>'),
                      view, width=430, styles={"gap": "3px"}),
            # unified gene+drug search (item 5): the visible answer to "how do I
            # pick a target/drug". A drug pick opens its dossier + colours the map.
            pn.Column(pn.pane.HTML(_RD_CSS + '<div class="fda-rd-navlabel">focus · gene or drug</div>'),
                      omni, width=300, styles={"gap": "3px"}),
            pn.Column(pn.pane.HTML(_RD_CSS + '<div class="fda-rd-navlabel">umap</div>'),
                      autofollow,
                      pn.pane.HTML(_RD_CSS + '<div class="fda-rd-mapcap" '
                      'style="justify-content:flex-start">type/click a target to colour it · '
                      'toggle off for the default map</div>'),
                      width=300,
                      styles={"gap": "3px", "align-items": "flex-start"}),
            flex_direction="row", flex_wrap="wrap",
            justify_content="start", align_items="start",
            gap="8px 22px",
            sizing_mode="stretch_width",
            styles={"margin-bottom": "8px", "max-width": "1280px"}),
        crumb,
        clinical_meta,
        pn.pane.HTML('<hr style="border:0;border-top:1px solid #e6ebe8;margin:8px 0 18px">',
                     sizing_mode="stretch_width"),
        sizing_mode="stretch_width")
    # Keep every opened view mounted for the lifetime of the session. Removing
    # and immediately re-adding Plotly/Tabulator models during fast view changes
    # could race Plotly's purge path (`_guiEditing`) and produced stale
    # Bokeh-reference patches after an idle reconnect. Secondary views build
    # lazily, remain mounted, and are rebuilt only when their context is dirty.
    stable_disease = render("Disease")
    stable_disease.visible = view.value == "Disease"
    secondary_slots = {
        name: pn.Column(
            sizing_mode="stretch_width",
            visible=False,
            margin=0,
        )
        for name in ("Shortlist", "Target", "Drug")
    }
    state["_secondary_dirty_views"] = set(secondary_slots)

    def _mount_secondary(selected_view):
        if selected_view not in secondary_slots:
            return
        slot = secondary_slots[selected_view]
        dirty = state["_secondary_dirty_views"]
        if selected_view in dirty or not slot.objects:
            slot.objects = [render(selected_view)]
            dirty.discard(selected_view)

    def _refresh_current_secondary():
        _mount_secondary(view.value)

    state["_refresh_current_secondary"] = _refresh_current_secondary
    content = pn.Column(
        stable_disease,
        *secondary_slots.values(),
        sizing_mode="stretch_width",
        margin=0,
    )

    def _show_selected_view(event):
        for slot in secondary_slots.values():
            slot.visible = False
        stable_disease.visible = event.new == "Disease"
        if event.new in secondary_slots:
            _mount_secondary(event.new)
            secondary_slots[event.new].visible = True

    view.param.watch(_show_selected_view, "value")
    # Fill the tab width; the template content wrapper is whitened globally (app.py),
    # so no grey shows through. Slight side padding keeps cards off the tab edges.
    return pn.Column(pn.pane.HTML(_CSS), header, content,
                     sizing_mode="stretch_width",
                     css_classes=["fda-rd"], stylesheets=[_RD_CSS],
                     styles={"width": "100%", "min-width": "0", "max-width": "100%",
                             "overflow-x": "hidden", "box-sizing": "border-box"})
