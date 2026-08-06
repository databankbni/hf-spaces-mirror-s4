"""
Shared pytest fixtures / path setup for the engine_core test suite.

Run from the backend dir:  `python -m pytest tests/ -q`

We insert the backend dir on sys.path so `from engine_core import ...`
resolves the same way the app imports it, regardless of pytest's rootdir /
import-mode heuristics.
"""
from __future__ import annotations
import os
import sys

import pytest

# backend/ is the parent of this tests/ dir.
_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)


def pytest_configure(config):
    config.addinivalue_line("markers", "slow: marks slow tests (deselect with -m 'not slow')")


@pytest.fixture(autouse=True)
def _clear_indicator_cache():
    """strategy.indicator_cache keys on id(bars). Transient Bars objects that
    tests build by hand can, after GC, be replaced by a *new* Bars object at
    the same id() -> a stale cache hit returning the wrong indicators. Clearing
    the module cache around every test removes that cross-test hazard. (This is
    test hygiene, not an engine change.)"""
    from engine_core import strategy as S
    S._IND_CACHE.clear()
    yield
    S._IND_CACHE.clear()
