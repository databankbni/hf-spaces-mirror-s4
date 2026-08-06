"""
engine_core — the real Algory/QX strategy-factory engine.

Pipeline (mirrors the QX site):  SEED -> FORGE -> VALIDATE -> VAULT ->
PORTFOLIO -> DEPLOY.

  market      OHLC price-data provider (synthetic regime model + CSV hook)
  indicators  vectorised technical indicators
  strategy    strategy genome + signal library
  backtest    event/vector backtester -> real metrics + equity curve
  ga          genetic algorithm (breeding) with tribes
  validation  walk-forward, Deflated Sharpe Ratio, PBO, overfit gap
  vault       persistent JSON store of surviving strategies
  portfolio   correlation-based portfolio construction + diversity grade
  campaign    background campaign orchestrator (state machine + live log)
  mt5export   compile a genome to an MQL5 Expert Advisor (DEPLOY stage)

Nothing here fabricates numbers: every metric is computed from a backtest.
"""
__all__ = [
    "market", "indicators", "strategy", "backtest", "ga",
    "validation", "vault", "portfolio", "campaign", "mt5export",
]
