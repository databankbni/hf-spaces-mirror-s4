"""
test_campaign.py — a tiny end-to-end campaign that runs to completion and
vaults at least one validated strategy.

The GA seeds its RNG from `hash((symbol, tf, seed))`, which is randomised per
process (PYTHONHASHSEED), so vault yield would otherwise be non-reproducible
across runs.  We subclass the GA to reset its RNG to a fixed generator (and
re-init the population), making the whole run deterministic and hash-independent
while exercising the real campaign -> GA -> backtest -> validation -> vault path.

EURUSD/H1 with a fixed RNG seed of 42 reliably passes >= 1 strategy through
WF/DSR/PBO validation in ~2s.
"""
from __future__ import annotations
import numpy as np
import pytest

import engine_core.campaign as camp_mod
from engine_core.vault import Vault


def _install_seeded_ga(monkeypatch, rng_seed=42):
    RealGA = camp_mod.GA

    class SeededGA(RealGA):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self.rng = np.random.default_rng(rng_seed)
            self._init_pop()   # rebuild population under the fixed RNG
            self.gen = 0

    monkeypatch.setattr(camp_mod, "GA", SeededGA)


def test_campaign_runs_and_vaults(tmp_path, monkeypatch):
    _install_seeded_ga(monkeypatch, rng_seed=42)

    # The vault is a SQLite DB; a fresh one auto-imports the bundled legacy
    # vault.json, so clear() to start from a known-empty state.
    vault = Vault(path=str(tmp_path / "vault.db"))
    vault.clear()
    assert vault.count() == 0

    cfg = {"risk": 1.0, "active_symbols": ["EURUSD"], "timeframes": ["H1"],
           "max_gen": 8, "_bars": 6000}
    c = camp_mod.Campaign(cfg, vault, seed=20260718)
    c.pop_size = 60
    c.max_gen = 8
    c.tasks = [("EURUSD", "H1")]

    c._run_task(("EURUSD", "H1"), paced=False)

    # ran every generation
    assert c.generation == 8
    # run-state reflects progress
    assert c.total_bred == 60 * 8
    assert c.survivors_live >= 1

    # the vault gained validated entries and persisted them to disk
    assert vault.count() >= 1
    assert (tmp_path / "vault.db").exists()

    entry = vault.all()[0]
    assert entry["asset"] == "EURUSD"
    assert entry["tf"] == "H1"
    for key in ("ret", "dd", "sharpe", "trades", "robust", "score", "genome",
                "signature", "dsr", "pbo"):
        assert key in entry
    # a vaulted strategy must have passed the survivor gates
    assert entry["trades"] >= 30
    assert entry["oos_ret"] > 0
    # score is the headline 5..96 clamp
    assert 5 <= entry["score"] <= 96


def test_campaign_command_state_machine(tmp_path, monkeypatch):
    """The command() API drives the documented state transitions without
    needing the background thread."""
    _install_seeded_ga(monkeypatch)
    vault = Vault(path=str(tmp_path / "vault.db"))
    cfg = {"risk": 1.0, "active_symbols": ["EURUSD"], "timeframes": ["H1"],
           "max_gen": 2, "_bars": 6000}
    c = camp_mod.Campaign(cfg, vault, seed=20260718)

    assert c.state == "OFFLINE"
    r = c.command("PAUSE")            # PAUSE from non-running is a no-op ack
    assert r["ok"] is True
    c.state = "RUNNING"
    c.command("PAUSE")
    assert c.state == "PAUSED"
    c.command("PAUSE")               # toggles back
    assert c.state == "RUNNING"
    c.command("STOP")
    assert c.state == "STOPPED"
