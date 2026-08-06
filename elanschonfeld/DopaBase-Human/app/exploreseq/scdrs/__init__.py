"""scDRS for any GWAS trait, generalised from the DopaBase pipeline.

Two input modes converge on one scDRS `.gs` contract:

  - ``gwas_file`` / ``gwas_catalog``: a GWAS summary-statistics file (local or
    fetched from the EBI GWAS Catalog) → MAGMA gene analysis → top-1000 z-score
    ``.gs`` → :func:`scdrs.score_cell`.
  - ``catalog_gs``: pick a trait from a prebuilt multi-trait ``.gs`` (no MAGMA).

Reference data (MAGMA binary, 1000G EUR reference, gene loc, symbol map,
annotation, catalog ``.gs``) is resolved by :mod:`.refdata` from a local cache,
the lab external drive, or a public download — so it runs on any machine.

This subpackage is import-light: heavy deps (``scdrs``, MAGMA subprocess) are
imported lazily inside the functions that need them, so importing the package
never fails on a machine without scdrs installed.
"""

from .refdata import ensure_refdata, RefdataError  # noqa: F401
