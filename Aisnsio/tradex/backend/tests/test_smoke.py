"""
test_smoke.py — import every engine_core module and check the LiveEngine
adapter surface constructs and returns the right top-level shapes.

LiveEngine is built with autostart=False so no background campaign thread is
launched and no real vault writes happen; we only read the adapter methods the
dashboard/FastAPI routes call.
"""
from __future__ import annotations
import importlib
import os

import pytest

_ENGINE_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine_core")

_MODULES = sorted(
    f[:-3] for f in os.listdir(_ENGINE_DIR)
    if f.endswith(".py") and f != "__init__.py"
)


@pytest.mark.parametrize("modname", _MODULES)
def test_every_module_imports(modname):
    mod = importlib.import_module(f"engine_core.{modname}")
    assert mod is not None


def test_engine_core_package_exports():
    import engine_core
    for name in engine_core.__all__:
        importlib.import_module(f"engine_core.{name}")


@pytest.fixture(scope="module")
def engine():
    from engine_core.live_engine import LiveEngine
    return LiveEngine(autostart=False)


def test_live_engine_constructs(engine):
    assert engine.pid == os.getpid()
    assert engine.campaign is not None
    assert engine.vault is not None


def test_run_state_shape(engine):
    rs = engine.run_state()
    assert isinstance(rs, dict)
    for key in ("state", "campaign", "task", "generation", "max_gen",
                "survivors_vaulted", "tasks_total", "pop", "campaign_pct"):
        assert key in rs
    assert isinstance(rs["generation"], int)
    assert isinstance(rs["tasks_total"], int)


def test_control_config_shape(engine):
    cfg = engine.control_config()
    assert isinstance(cfg, dict)
    assert "symbols" in cfg and "timeframes" in cfg


def test_diagnostics_shape(engine):
    d = engine.diagnostics()
    assert isinstance(d, dict)
    assert "system" in d and "python" in d["system"]
    assert "run_state" in d and "vault_summary" in d


def test_vault_and_summary_shapes(engine):
    summ = engine.strategy_vault_summary()
    assert isinstance(summ, dict)
    assert "rows" in summ and isinstance(summ["rows"], list)
    assert "count" in summ

    vs = engine.vault_strategies()
    assert isinstance(vs, dict)
    assert "rows" in vs and isinstance(vs["rows"], list)
    assert "total" in vs


def test_list_returning_adapters(engine):
    assert isinstance(engine.trade_tape(), list)
    assert isinstance(engine.generated_strategies(), list)

    nc = engine.neural_core()
    assert isinstance(nc, dict) and isinstance(nc["particles"], list)

    cg = engine.campaign_generations()
    assert isinstance(cg, dict) and isinstance(cg["series"], list)

    nm = engine.neural_map()
    assert isinstance(nm, dict) and isinstance(nm["clusters"], list)


def test_control_command_ack(engine):
    r = engine.control_command("PAUSE")
    assert isinstance(r, dict)
    assert r.get("ok") is True
    assert "state" in r
