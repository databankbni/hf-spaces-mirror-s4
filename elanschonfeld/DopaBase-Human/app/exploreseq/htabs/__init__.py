"""Heavier / atlas-specific analysis tabs (htabs).

Each module exposes a single ``build_*`` function returning a ``pn.Column``,
matching the (data, widgets, callbacks) contract used by v3_tabs.py. Kept
separate from v3_tabs.py so atlas-specific tabs (e.g. the Kamath<->Siletti
concordance tab) don't bloat the shared module.
"""
