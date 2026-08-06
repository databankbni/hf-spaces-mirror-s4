"""DopaBase 2.0 CLI: pick a .h5ad, infer config, launch the local server.

Usage::

    exploreseq                          # native file picker + auto-launch
    exploreseq launch path/to/data.h5ad # skip picker
    exploreseq launch --config c.yaml   # use a hand-edited config
    exploreseq inspect path/to/data.h5ad  # print inferred schema as JSON

Per plan §G: no silent fallbacks; ambiguous AnnData triggers a clear
prompt instead of a guess.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path


def _pick_h5ad_native() -> Path | None:
    """Open a native OS file picker via tkinter. Accepts .h5ad and .rds."""
    try:
        import tkinter as tk
        from tkinter import filedialog
    except Exception as e:
        print(f"[exploreseq] Native file picker unavailable: {e}\n"
              f"  Pass the .h5ad / .rds path as an argument instead:\n"
              f"  exploreseq launch /path/to/data.h5ad",
              file=sys.stderr)
        return None
    root = tk.Tk()
    root.withdraw()
    chosen = filedialog.askopenfilename(
        title="Select your sc/snRNA-seq dataset (.h5ad or .rds)",
        filetypes=[
            ("AnnData / Seurat", "*.h5ad *.rds *.Rds *.RDS"),
            ("AnnData", "*.h5ad"),
            ("Seurat", "*.rds *.Rds *.RDS"),
            ("All files", "*"),
        ],
    )
    root.destroy()
    return Path(chosen) if chosen else None


def _convert_rds_to_h5ad(rds: Path, force: bool = False) -> Path:
    """Convert a Seurat .rds to .h5ad via Rscript + sceasy. Cached next to
    the source file as ``<stem>.exploreseq.h5ad`` so re-runs are instant.

    Requires R with sceasy + Seurat installed. Raises FileNotFoundError
    with install instructions otherwise."""
    out = rds.with_suffix("").with_suffix(".exploreseq.h5ad")
    if out.exists() and not force:
        print(f"[exploreseq] Reusing cached conversion: {out}")
        return out

    if not _which("Rscript"):
        raise FileNotFoundError(
            "exploreseq needs Rscript to convert a .rds → .h5ad.\n"
            "  Install R from https://cloud.r-project.org/, then in R:\n"
            "  install.packages('Seurat'); "
            "BiocManager::install('sceasy'); "
            "BiocManager::install('LoomExperiment')\n"
            "  Or convert manually first:\n"
            "    library(sceasy)\n"
            "    sceasy::convertFormat(readRDS('your.rds'), "
            "from='seurat', to='anndata', outFile='your.h5ad')")

    r_script = (
        "suppressMessages({\n"
        "  library(Seurat)\n"
        "  if (!requireNamespace('sceasy', quietly=TRUE)) "
        "    stop('Install sceasy first: BiocManager::install(\"sceasy\")')\n"
        "  library(sceasy)\n"
        "  obj <- readRDS(args[1])\n"
        "  DefaultAssay(obj) <- 'RNA'\n"
        "  if (!('data' %in% names(obj@assays$RNA@layers))) "
        "    obj <- NormalizeData(obj)\n"
        "  sceasy::convertFormat(obj, from='seurat', to='anndata',\n"
        "    outFile=args[2], assay='RNA',\n"
        "    main_layer='counts', transfer_layers=c('data'))\n"
        "})\n"
    )
    print(f"[exploreseq] Converting Seurat .rds → .h5ad (~10–60s)")
    print(f"  source: {rds}")
    print(f"  output: {out}")
    proc = subprocess.run(
        ["Rscript", "-e",
         f"args <- commandArgs(trailingOnly=TRUE)\n{r_script}",
         "--args", str(rds), str(out)],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        sys.stderr.write(proc.stdout)
        sys.stderr.write(proc.stderr)
        raise RuntimeError(
            f"Rscript conversion failed (exit code {proc.returncode}). "
            "Check that R has Seurat + sceasy installed.")
    print(f"[exploreseq] Converted to {out}")
    return out


def _which(cmd: str) -> str | None:
    """Lightweight shutil.which wrapper."""
    import shutil
    return shutil.which(cmd)


def _free_port(preferred: int = 7860) -> int:
    """Return ``preferred`` if free, else any open port."""
    for port in (preferred, 7861, 7862, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return s.getsockname()[1]
            except OSError:
                continue
    return preferred  # unreachable


def _config_path_for(h5ad: Path) -> Path:
    """Where the inferred config gets stashed."""
    base = Path.home() / ".exploreseq" / "configs"
    base.mkdir(parents=True, exist_ok=True)
    return base / f"{h5ad.stem}.yaml"


def _build_or_load_config(h5ad: Path, force: bool = False,
                          interactive: bool = True) -> Path | None:
    """Run infer_config(adata) → optionally prompt via Tk dialog → write
    YAML → return path. Returns None if the user cancelled the dialog."""
    from anndata import read_h5ad

    out_path = _config_path_for(h5ad)
    if out_path.exists() and not force:
        print(f"[exploreseq] Reusing config at {out_path}")
        return out_path

    print(f"[exploreseq] Reading {h5ad} ...")
    adata = read_h5ad(h5ad, backed="r")

    from .config.infer import infer_config
    from .config.loader import dump_config

    cfg = infer_config(adata, h5ad, name=h5ad.stem, for_precompute=True)

    # Tk startup dialog: only on the desktop launcher path. Skipped when
    # --no-dialog is passed, when no display is available, or when tkinter
    # is missing (launcher_dialog.prompt_dataset_config handles the latter
    # two and falls back to the auto-inferred cfg).
    if interactive:
        from .launcher_dialog import prompt_dataset_config
        edited = prompt_dataset_config(cfg, adata)
        if edited is None:
            # User cancelled the dialog. Don't write anything; caller exits.
            return None
        cfg = edited

    dump_config(cfg, out_path)
    print(f"[exploreseq] Wrote config to {out_path}")
    return out_path


def _serve_unified(h5ad: Path, draft_cfg: Path, port: int,
                   open_browser: bool, use_pywebview: bool) -> int:
    """Serve the single-process launch: one server that shows the config wizard
    and, after Run, swaps in the explorer in the same tab (unified_app.py)."""
    here = Path(__file__).resolve().parents[1]   # app/
    app_py = here / "unified_app.py"
    if not app_py.exists():
        raise FileNotFoundError(f"Launch entrypoint not found: {app_py}")

    # Fresh launch starts at the wizard: clear any stale ready marker.
    ready = Path.home() / ".exploreseq" / "launch" / f"{h5ad.stem}.ready.json"
    ready.parent.mkdir(parents=True, exist_ok=True)
    if ready.exists():
        ready.unlink()

    env = os.environ.copy()
    env["EXPLORESEQ_CFG_DRAFT"] = str(draft_cfg.resolve())
    env["EXPLORESEQ_H5AD"] = str(h5ad.resolve())
    env["EXPLORESEQ_READY_FILE"] = str(ready.resolve())

    cmd = [sys.executable, "-m", "panel", "serve", str(app_py),
           "--port", str(port), "--address", "127.0.0.1",
           "--allow-websocket-origin", "*", "--num-procs", "1"]
    print(f"[exploreseq] Launching: {' '.join(cmd)}")
    proc = subprocess.Popen(cmd, env=env)
    url = f"http://127.0.0.1:{port}/unified_app"
    for _ in range(40):
        time.sleep(0.25)
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                break
        except OSError:
            continue
    print(f"[exploreseq] Open {url} — configure, click Run, the explorer "
          "loads in the same tab.")
    if use_pywebview:
        try:
            import webview
            webview.create_window("exploreSeq", url, width=1400, height=900)
            webview.start()
        finally:
            proc.terminate()
            proc.wait()
        return 0
    if open_browser:
        webbrowser.open(url)
    try:
        proc.wait()
    except KeyboardInterrupt:
        print("\n[exploreseq] Stopping server.")
        proc.terminate()
        proc.wait()
    return 0


def _serve(cfg_path: Path, port: int, open_browser: bool,
           use_pywebview: bool) -> int:
    """Spawn `panel serve` with EXPLORESEQ_CONFIG set."""
    here = Path(__file__).resolve().parents[1]   # app/
    app_py = here / "app.py"
    if not app_py.exists():
        raise FileNotFoundError(f"Panel entrypoint not found: {app_py}")

    env = os.environ.copy()
    env["EXPLORESEQ_CONFIG"] = str(cfg_path.resolve())

    cmd = [
        sys.executable, "-m", "panel", "serve", str(app_py),
        "--port", str(port),
        "--address", "127.0.0.1",
        "--allow-websocket-origin", "*",
        "--num-procs", "1",
    ]
    print(f"[exploreseq] Launching: {' '.join(cmd)}")
    proc = subprocess.Popen(cmd, env=env)
    url = f"http://127.0.0.1:{port}/app"

    # Wait briefly for the server to bind; canonical sniff is a TCP connect.
    for _ in range(40):
        time.sleep(0.25)
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                break
        except OSError:
            continue

    print(f"[exploreseq] Server up at {url}")
    if use_pywebview:
        try:
            import webview
            webview.create_window("DopaBase 2.0", url, width=1400, height=900)
            webview.start()
        finally:
            proc.terminate()
            proc.wait()
    else:
        if open_browser:
            webbrowser.open(url)
        try:
            proc.wait()
        except KeyboardInterrupt:
            print("\n[exploreseq] Stopping server.")
            proc.terminate()
            proc.wait()
    return 0


def _inspect(h5ad: Path) -> int:
    from anndata import read_h5ad
    from .config.infer import infer_config

    adata = read_h5ad(h5ad, backed="r")
    cfg = infer_config(adata, h5ad)
    print(json.dumps(cfg.model_dump(mode="json", exclude_none=True),
                     indent=2, default=str))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="exploreseq",
        description="Interactive sc/snRNA-seq explorer (DopaBase 2.0).")
    sub = parser.add_subparsers(dest="cmd")

    p_launch = sub.add_parser("launch", help="Launch the server")
    p_launch.add_argument("h5ad", nargs="?", type=Path, default=None,
                          help="Path to AnnData .h5ad; omitted → native picker")
    p_launch.add_argument("--config", type=Path,
                          help="Skip inference; use this YAML")
    p_launch.add_argument("--port", type=int, default=7860)
    p_launch.add_argument("--no-browser", action="store_true")
    p_launch.add_argument("--pywebview", action="store_true",
                          help="Open a native desktop window via PyWebView")
    p_launch.add_argument("--force-reinfer", action="store_true",
                          help="Re-run config inference even if a cached YAML exists")
    p_launch.add_argument("--no-dialog", action="store_true",
                          help="Skip the Tk startup dialog; use auto-inferred cfg as-is")
    p_launch.add_argument("--with-programs", action="store_true",
                          help="Compute gene programs during precompute "
                          "(slow: 1-5 min per cluster). Default off — the "
                          "Gene Programs tab shows 'not precomputed' until "
                          "you opt in or run `exploreseq precompute` separately.")
    p_launch.add_argument("--force-precompute", action="store_true",
                          help="Re-run precompute even if cached "
                          "(--force-reinfer only redoes the cfg).")

    p_inspect = sub.add_parser("inspect",
                               help="Print the inferred DatasetConfig as JSON")
    p_inspect.add_argument("h5ad", type=Path)

    p_precompute = sub.add_parser(
        "precompute",
        help="Build cluster tree + markers + QC cache for a .h5ad")
    p_precompute.add_argument("h5ad", type=Path)
    p_precompute.add_argument("--out", type=Path, default=None)
    p_precompute.add_argument("--skip-programs", action="store_true")
    p_precompute.add_argument("--skip-tree", action="store_true")
    p_precompute.add_argument("--k-max", type=int, default=5)
    p_precompute.add_argument(
        "--config", type=Path, default=None,
        help="Optional DatasetConfig YAML; otherwise auto-inferred.")

    p_scdrs = sub.add_parser(
        "scdrs", help="scDRS reference-data setup (MAGMA + 1000G + gene loc)")
    p_scdrs.add_argument("action", nargs="?", choices=["setup"], default="setup")
    p_scdrs.add_argument("--refdata", type=Path, default=None,
                         help="Where to cache reference data "
                              "(default ~/.exploreseq/refdata)")

    args = parser.parse_args(argv)

    # No subcommand → behave like `launch` with a file picker.
    if args.cmd is None:
        cls = argparse.Namespace(
            cmd="launch", h5ad=None, config=None, port=7860,
            no_browser=False, pywebview=False, force_reinfer=False,
            no_dialog=False, with_programs=False, force_precompute=False,
        )
        args = cls

    if args.cmd == "inspect":
        return _inspect(args.h5ad)

    if args.cmd == "scdrs":
        from .scdrs.refdata import ensure_refdata, RefdataError
        try:
            rd = ensure_refdata(args.refdata)
        except RefdataError as e:
            print(f"[exploreseq] {e}", file=sys.stderr)
            return 5
        print("[exploreseq] scDRS reference data ready:")
        for k, v in rd.items():
            print(f"  {k:12s} {v}")
        return 0

    if args.cmd == "precompute":
        from .precompute import precompute_dataset
        cfg = None
        if args.config:
            from .config.loader import load_config
            cfg = load_config(args.config)
        precompute_dataset(args.h5ad, cfg=cfg, out_root=args.out,
                           skip_programs=args.skip_programs,
                           skip_tree=args.skip_tree, k_max=args.k_max)
        return 0

    # launch
    if args.config:
        cfg_path = args.config
    else:
        h5ad = args.h5ad
        if h5ad is None:
            h5ad = _pick_h5ad_native()
            if h5ad is None:
                print("[exploreseq] No file chosen; exiting.", file=sys.stderr)
                return 1
        if not h5ad.exists():
            print(f"[exploreseq] File not found: {h5ad}", file=sys.stderr)
            return 2
        # Seurat .rds → convert via sceasy (cached as <stem>.exploreseq.h5ad)
        if h5ad.suffix.lower() == ".rds":
            try:
                h5ad = _convert_rds_to_h5ad(h5ad, force=args.force_reinfer)
            except Exception as e:
                print(f"[exploreseq] {e}", file=sys.stderr)
                return 3
        if args.no_dialog:
            # Headless / legacy path: auto-infer (no UI), inline precompute,
            # then serve. Used for CI and scripted launches.
            cfg_path = _build_or_load_config(
                h5ad, force=args.force_reinfer, interactive=False)
            if cfg_path is None:
                print("[exploreseq] Cancelled by user.", file=sys.stderr)
                return 4
            cached_dir = Path.home() / ".exploreseq" / "precompute" / h5ad.stem
            if not (cached_dir / "manifest.json").exists() or args.force_precompute:
                print("[exploreseq] Running first-time precompute (one-time).")
                from .precompute import precompute_dataset
                from .config.loader import load_config
                precompute_dataset(h5ad, cfg=load_config(cfg_path),
                                   skip_programs=not args.with_programs)
            else:
                print(f"[exploreseq] Reusing cached precompute at {cached_dir}")
        else:
            # Default: single-process launch. Infer a draft cfg, then serve ONE
            # server that shows the wizard and, after Run, swaps the explorer
            # into the same tab. precompute happens in-page with a progress bar.
            from anndata import read_h5ad
            from .config.infer import infer_config
            from .config.loader import dump_config
            draft = _config_path_for(h5ad).with_name(f"{h5ad.stem}.draft.yaml")
            adata = read_h5ad(h5ad, backed="r")
            draft_cfg = infer_config(adata, h5ad, name=h5ad.stem,
                                     for_precompute=True)
            dump_config(draft_cfg, draft)
            return _serve_unified(h5ad, draft, _free_port(args.port),
                                  open_browser=not args.no_browser,
                                  use_pywebview=args.pywebview)

    port = _free_port(args.port)
    return _serve(cfg_path, port,
                  open_browser=not args.no_browser,
                  use_pywebview=args.pywebview)


if __name__ == "__main__":
    raise SystemExit(main())
