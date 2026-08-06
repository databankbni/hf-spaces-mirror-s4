"""
engine.py  —  THE SEAM
======================================================================
This is the ONLY file you edit to connect your real "brain engine".

The dashboard never talks to your engine directly. It talks to an
`EngineAdapter`. Right now the app runs on `MockEngine`, which fabricates
realistic data so the whole UI is alive with nothing wired up.

To go live:
  1. Write a class `LiveEngine(EngineAdapter)` below (or in your own module).
  2. Implement each method to return the SAME shaped dict/list the
     MockEngine returns. The docstrings + mockdata.py show the exact shape.
  3. At the bottom, set `ENGINE = LiveEngine()`.

Every method returns plain JSON-serialisable Python (dict / list / str /
number / bool). Keep the keys identical and the frontend keeps working.
======================================================================
"""

from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Any
import mockdata


class EngineAdapter(ABC):
    """Contract between the dashboard and whatever produces the data."""

    # ---- run / campaign lifecycle -----------------------------------
    @abstractmethod
    def run_state(self) -> dict[str, Any]:
        """High-level status shown in headers & DIAG.
        keys: state, campaign, task, phase, tribe, generation, max_gen,
              survivors_vaulted, top_score, elapsed, eta, pid,
              campaign_pct, market_pct, generation_pct, tasks_done,
              tasks_total, repeat, queue, engine_online, hud_campaign
        """

    @abstractmethod
    def control_command(self, action: str, payload: dict | None = None) -> dict[str, Any]:
        """Handle LAUNCH / STOP / PAUSE / SKIP / REPEAT / QUEUE.
        Return {ok: bool, state: str, message: str}."""

    # ---- DECK -------------------------------------------------------
    @abstractmethod
    def strategy_vault_summary(self) -> dict[str, Any]:
        """Vault headline + top rows for the DECK left panel."""

    @abstractmethod
    def neural_core(self) -> dict[str, Any]:
        """Center neural core state: generation, tribe, particles, stats."""

    @abstractmethod
    def latest_campaign(self) -> dict[str, Any]:
        """Latest campaign survivors block."""

    @abstractmethod
    def genome_synthesis(self) -> dict[str, Any]:
        """Current best genomes (DNA panel)."""

    # ---- CAMPAIGN ---------------------------------------------------
    @abstractmethod
    def campaign_generations(self) -> dict[str, Any]:
        """Survivor equity curves for the big chart + legend."""

    @abstractmethod
    def trade_tape(self, limit: int = 30) -> list[dict[str, Any]]:
        """Live trade tape rows."""

    @abstractmethod
    def generated_strategies(self, limit: int = 12) -> list[dict[str, Any]]:
        """Right-rail generated strategies list."""

    @abstractmethod
    def campaign_insights(self) -> dict[str, Any]:
        """assets/survival/oos/vaulted/extinct/overfit strip."""

    # ---- CONTROL ----------------------------------------------------
    @abstractmethod
    def control_config(self) -> dict[str, Any]:
        """Everything the CONTROL form shows (targets, params, costs...)."""

    @abstractmethod
    def save_control_config(self, cfg: dict) -> dict[str, Any]:
        """Persist config. Return {ok, message}."""

    # ---- VAULT ------------------------------------------------------
    @abstractmethod
    def vault_strategies(self, **filters) -> dict[str, Any]:
        """Full vault table (rows + meta)."""

    # ---- PORTFOLIOS -------------------------------------------------
    @abstractmethod
    def portfolios(self) -> list[dict[str, Any]]:
        """List of portfolios."""

    @abstractmethod
    def portfolio_detail(self, pid: str) -> dict[str, Any]:
        """Members, diversity grade, combined equity for one portfolio."""

    # ---- MAP --------------------------------------------------------
    @abstractmethod
    def neural_map(self) -> dict[str, Any]:
        """Archetype clusters + points for the neural map."""

    # ---- INSIGHTS ---------------------------------------------------
    @abstractmethod
    def insights(self) -> dict[str, Any]:
        """Vault-wide analytics."""

    # ---- DIAG -------------------------------------------------------
    @abstractmethod
    def diagnostics(self) -> dict[str, Any]:
        """System / license / paths / run-state / broker snapshot."""

    # ---- live feed --------------------------------------------------
    @abstractmethod
    def engine_log_line(self) -> str:
        """One fresh line for the live engine feed (called on a timer)."""


# ======================================================================
#  Default implementation: fabricated but internally-consistent data.
#  Delete/replace when your real engine is ready.
# ======================================================================
class MockEngine(EngineAdapter):
    def __init__(self) -> None:
        self.state = mockdata.State()

    def run_state(self):            return self.state.run_state()
    def control_command(self, action, payload=None):
        return self.state.command(action, payload or {})
    def strategy_vault_summary(self): return mockdata.strategy_vault_summary(self.state)
    def neural_core(self):          return mockdata.neural_core(self.state)
    def latest_campaign(self):      return mockdata.latest_campaign(self.state)
    def genome_synthesis(self):     return mockdata.genome_synthesis(self.state)
    def campaign_generations(self): return mockdata.campaign_generations(self.state)
    def trade_tape(self, limit=30): return mockdata.trade_tape(self.state, limit)
    def generated_strategies(self, limit=12): return mockdata.generated_strategies(self.state, limit)
    def campaign_insights(self):    return mockdata.campaign_insights(self.state)
    def control_config(self):       return mockdata.control_config(self.state)
    def save_control_config(self, cfg): return self.state.save_config(cfg)
    def vault_strategies(self, **f): return mockdata.vault_strategies(self.state, **f)
    def portfolios(self):           return mockdata.portfolios(self.state)
    def portfolio_detail(self, pid): return mockdata.portfolio_detail(self.state, pid)
    def neural_map(self):           return mockdata.neural_map(self.state)
    def insights(self):             return mockdata.insights(self.state)
    def diagnostics(self):          return mockdata.diagnostics(self.state)
    def engine_log_line(self):      return mockdata.engine_log_line(self.state)


# ======================================================================
#  Real implementation: engine_core (SEED->FORGE->VALIDATE->VAULT->
#  PORTFOLIO->DEPLOY). Every value it returns is computed from a real
#  backtest + validation, not fabricated.  It matches the shapes above.
# ======================================================================
try:
    from engine_core.live_engine import LiveEngine  # noqa: E402
    import os as _eos  # noqa: E402
    # The GA campaign is a continuous background thread. On small hosts (HF
    # cpu-basic = 2 vCPU) it starves the web app and the whole Space 500/503s.
    # So it is OPT-IN: set AUTO_CAMPAIGN=1 to auto-run it; otherwise start it
    # on demand from the CONTROL tab. The web app (builder/optimizer/KB) stays up.
    _LIVE = LiveEngine(autostart=_eos.environ.get("AUTO_CAMPAIGN", "0") == "1")
except Exception as _e:  # fall back to mock so the UI still boots
    import traceback
    traceback.print_exc()
    print(f"[engine] LiveEngine unavailable ({_e}); using MockEngine")
    _LIVE = None


# ----------------------------------------------------------------------
#  >>> WIRE YOUR ENGINE HERE <<<
#  ENGINE = LiveEngine()  drives the dashboard from the real pipeline.
#  Set  ALGORY_ENGINE=mock  in the environment to force the demo data.
# ----------------------------------------------------------------------
import os as _os  # noqa: E402
if _LIVE is not None and _os.environ.get("ALGORY_ENGINE", "live").lower() != "mock":
    ENGINE = _LIVE           # type: ignore[assignment]
else:
    ENGINE: EngineAdapter = MockEngine()
