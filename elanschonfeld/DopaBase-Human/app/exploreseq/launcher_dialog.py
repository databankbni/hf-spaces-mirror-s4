"""Tk startup dialog: lets a local lab user review/edit the auto-inferred
DatasetConfig before precompute + serve.

Runs only on the desktop launcher path (cli.py). Never imported by app.py,
so headless deployments (HF Spaces Docker) are unaffected — Tk is never
loaded there.

API
---
prompt_dataset_config(cfg, adata) -> DatasetConfig | None
    Show a modal Tk window with checkboxes for each auto-detected field
    (groupings, color modes, continuous columns, donor columns), plus
    free-text fields for name/description/species. Returns the edited
    DatasetConfig, or None if the user cancelled / closed the window /
    no display is available.

The dialog is purely a GUI in front of `infer_config`: it edits the cfg
in-place and writes nothing. The caller (cli.py) is responsible for
dump_config(cfg, path).
"""
from __future__ import annotations

import sys
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

if TYPE_CHECKING:
    import anndata as ad
    from .config.schema import DatasetConfig


def _preview_categories(series: pd.Series, k: int = 4) -> str:
    """Return 'X, Y, Z, …' style preview of the top-k categories."""
    try:
        vc = series.dropna().value_counts()
        top = list(vc.head(k).index.astype(str))
        more = "" if len(vc) <= k else f", …(+{len(vc) - k})"
        return ", ".join(top) + more
    except Exception:
        return ""


def _preview_continuous(series: pd.Series) -> str:
    """Return 'mean=…, range=[…, …]' style preview of a float column."""
    try:
        s = series.dropna().astype(float)
        if s.empty:
            return "no data"
        return f"mean={s.mean():.3g}, range=[{s.min():.3g}, {s.max():.3g}]"
    except Exception:
        return ""


def prompt_dataset_config(cfg: "DatasetConfig",
                          adata: "ad.AnnData") -> "DatasetConfig | None":
    """Open the Tk dialog. Returns the edited cfg, or None on cancel /
    when no display server is available."""
    try:
        import tkinter as tk
        from tkinter import ttk, messagebox
    except Exception as e:
        print(f"[exploreseq] Tk dialog unavailable ({e}); "
              "using auto-inferred config.", file=sys.stderr)
        return cfg

    try:
        root = tk.Tk()
    except Exception as e:
        print(f"[exploreseq] No display for Tk dialog ({e}); "
              "using auto-inferred config.", file=sys.stderr)
        return cfg

    root.title(f"exploreSeq · configure {cfg.name}")
    root.geometry("760x720")

    state = {"saved": False}

    # ------------------------------------------------------------------
    # Header (name / species / modality)
    # ------------------------------------------------------------------
    header = ttk.Frame(root, padding=(14, 12, 14, 6))
    header.pack(fill="x")

    ttk.Label(header, text=f"{cfg.h5ad_path.name}  ·  "
              f"{adata.shape[0]:,} cells × {adata.shape[1]:,} genes",
              font=("Helvetica", 11, "bold")).pack(anchor="w")
    ttk.Label(header,
              text="Review what exploreSeq auto-detected. "
                   "Untick anything you don't want surfaced in the UI.",
              foreground="#555").pack(anchor="w", pady=(2, 8))

    form = ttk.Frame(header)
    form.pack(fill="x")
    ttk.Label(form, text="Dataset name:").grid(row=0, column=0, sticky="w")
    name_var = tk.StringVar(value=cfg.name)
    ttk.Entry(form, textvariable=name_var, width=38).grid(
        row=0, column=1, sticky="w", padx=(8, 16))

    ttk.Label(form, text="Species:").grid(row=0, column=2, sticky="w")
    species_var = tk.StringVar(value=cfg.species)
    ttk.Combobox(form, textvariable=species_var, width=10,
                 values=("mouse", "human", "rat", "macaque", "other"),
                 state="readonly").grid(row=0, column=3, sticky="w", padx=(8, 0))

    # ------------------------------------------------------------------
    # Scrollable body for the three checklist sections
    # ------------------------------------------------------------------
    body_frame = ttk.Frame(root)
    body_frame.pack(fill="both", expand=True, padx=14, pady=(6, 6))

    canvas = tk.Canvas(body_frame, highlightthickness=0)
    scrollbar = ttk.Scrollbar(body_frame, orient="vertical",
                              command=canvas.yview)
    inner = ttk.Frame(canvas)
    inner.bind("<Configure>", lambda e: canvas.configure(
        scrollregion=canvas.bbox("all")))
    canvas.create_window((0, 0), window=inner, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)
    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    # macOS trackpad scroll support
    def _on_scroll(event):
        canvas.yview_scroll(int(-event.delta), "units")
    canvas.bind_all("<MouseWheel>", _on_scroll)

    def _section(title: str, subtitle: str) -> ttk.Frame:
        sep = ttk.Separator(inner, orient="horizontal")
        sep.pack(fill="x", pady=(10, 4))
        ttk.Label(inner, text=title.upper(),
                  font=("Helvetica", 9, "bold"),
                  foreground="#475569").pack(anchor="w")
        ttk.Label(inner, text=subtitle, foreground="#777",
                  font=("Helvetica", 10)).pack(anchor="w", pady=(0, 6))
        f = ttk.Frame(inner)
        f.pack(fill="x")
        return f

    # ------------------------------------------------------------------
    # Section 1: cluster groupings
    # ------------------------------------------------------------------
    grouping_frame = _section(
        "Cluster groupings",
        "Which obs columns should appear in the grouping picker?")
    grouping_vars: list[tuple[tk.BooleanVar, object]] = []
    for g in cfg.cluster_groupings:
        if g.obs_column not in adata.obs.columns:
            continue
        n_unique = int(adata.obs[g.obs_column].nunique(dropna=True))
        preview = _preview_categories(adata.obs[g.obs_column])
        var = tk.BooleanVar(value=True)
        grouping_vars.append((var, g))
        row = ttk.Frame(grouping_frame)
        row.pack(fill="x", pady=1)
        ttk.Checkbutton(row, variable=var,
                        text=f"{g.display_name}  ({n_unique} unique)"
                        ).pack(side="left", anchor="w")
        ttk.Label(row, text=f"  ▸ {preview}", foreground="#888"
                  ).pack(side="left", anchor="w")

    # ------------------------------------------------------------------
    # Section 2: continuous columns
    # ------------------------------------------------------------------
    cont_frame = _section(
        "Continuous columns",
        "Float-valued obs columns to expose under Color By → Continuous "
        "(scDRS scores, pseudotime, doublet score, …)")
    cont_vars: list[tuple[tk.BooleanVar, str]] = []
    if cfg.continuous_columns:
        for c in cfg.continuous_columns:
            if c not in adata.obs.columns:
                continue
            preview = _preview_continuous(adata.obs[c])
            var = tk.BooleanVar(value=True)
            cont_vars.append((var, c))
            row = ttk.Frame(cont_frame)
            row.pack(fill="x", pady=1)
            ttk.Checkbutton(row, variable=var, text=c).pack(
                side="left", anchor="w")
            ttk.Label(row, text=f"  ▸ {preview}", foreground="#888"
                      ).pack(side="left", anchor="w")
    else:
        ttk.Label(cont_frame, text="(no continuous columns detected)",
                  foreground="#aaa").pack(anchor="w")

    # ------------------------------------------------------------------
    # Section 3: donor / sample columns
    # ------------------------------------------------------------------
    sample_frame = _section(
        "Donor / sample columns",
        "Used by the Composition tab and the DE Group dropdowns "
        "to split cells by source.")
    sample_vars: list[tuple[tk.BooleanVar, str]] = []
    if cfg.sample_columns:
        for c in cfg.sample_columns:
            if c not in adata.obs.columns:
                continue
            n_unique = int(adata.obs[c].nunique(dropna=True))
            preview = _preview_categories(adata.obs[c])
            var = tk.BooleanVar(value=True)
            sample_vars.append((var, c))
            row = ttk.Frame(sample_frame)
            row.pack(fill="x", pady=1)
            ttk.Checkbutton(row, variable=var,
                            text=f"{c}  ({n_unique} unique)").pack(
                                side="left", anchor="w")
            ttk.Label(row, text=f"  ▸ {preview}", foreground="#888"
                      ).pack(side="left", anchor="w")
    else:
        ttk.Label(sample_frame, text="(no sample/donor columns detected)",
                  foreground="#aaa").pack(anchor="w")

    # ------------------------------------------------------------------
    # Footer (buttons)
    # ------------------------------------------------------------------
    footer = ttk.Frame(root, padding=(14, 8, 14, 12))
    footer.pack(fill="x")
    ttk.Label(footer,
              text=f"cfg will be saved at ~/.exploreseq/configs/{cfg.name}.yaml",
              foreground="#888").pack(side="left")

    def _on_cancel():
        state["saved"] = False
        root.destroy()

    def _on_save():
        # Validate at least one grouping is checked
        if not any(var.get() for var, _ in grouping_vars):
            messagebox.showwarning(
                "exploreSeq",
                "At least one cluster grouping must be selected.")
            return
        state["saved"] = True
        root.destroy()

    cancel_btn = ttk.Button(footer, text="Cancel", command=_on_cancel,
                            width=12)
    save_btn = ttk.Button(footer, text="Save & launch", command=_on_save,
                          width=18)
    save_btn.pack(side="right")
    cancel_btn.pack(side="right", padx=(0, 8))

    # ------------------------------------------------------------------
    # Modal, on top, focus
    # ------------------------------------------------------------------
    root.protocol("WM_DELETE_WINDOW", _on_cancel)
    root.attributes("-topmost", True)
    root.after(200, lambda: root.attributes("-topmost", False))
    root.lift()
    root.focus_force()
    save_btn.focus_set()
    root.mainloop()

    if not state["saved"]:
        return None

    # ------------------------------------------------------------------
    # Apply edits back onto cfg
    # ------------------------------------------------------------------
    cfg.name = name_var.get().strip() or cfg.name
    cfg.species = species_var.get()  # type: ignore[assignment]

    cfg.cluster_groupings = [g for var, g in grouping_vars if var.get()]
    cfg.continuous_columns = [c for var, c in cont_vars if var.get()]
    cfg.sample_columns = [c for var, c in sample_vars if var.get()]
    # Keep donor_columns in sync with sample_columns (alias upstream)
    cfg.donor_columns = list(cfg.sample_columns)
    return cfg
