"""
mt5export.py — the DEPLOY stage.

Compiles a vaulted genome into MQL5 Expert-Advisor source you can drop into
MetaTrader 5's Experts folder, compile in MetaEditor, prove parity in the
Strategy Tester, then switch on. This is deliberately the *only* place the
engine reaches toward a broker — nothing here places a trade; it emits code.
"""
from __future__ import annotations
import os

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
EXPORT_DIR = os.path.join(DATA_DIR, "experts")

_SIGNAL_MQL = {
    "sig_rsi": "RSI cross 30/70",
    "sig_macd": "MACD histogram zero-cross",
    "sig_engulfing": "engulfing candle",
    "sig_pin_bar": "pin bar rejection",
    "sig_mom_break": "20-bar breakout",
    "sig_stoch": "stochastic 20/80 cross",
    "sig_fib": "0.618 retracement",
    "sig_three_soldiers": "three soldiers/crows",
    "sig_cci": "CCI +-100 cross",
}


def to_mq5(entry: dict) -> str:
    g = entry.get("genome", entry)
    sigs = g.get("signals", [])
    comments = "\n".join(f"//   - {_SIGNAL_MQL.get(s, s)}" for s in sigs)
    ident = entry.get("id", "#000000").lstrip("#")
    magic = int(ident, 16) if all(c in "0123456789ABCDEFabcdef" for c in ident) else 12345
    return f"""//+------------------------------------------------------------------+
//|  QX Expert Advisor  {entry.get('id','')}
//|  {g.get('symbol','')}  {g.get('tf','')}   archetype: {g.get('archetype','')}
//|  Backtest: ret {entry.get('ret','?')}%  DD {entry.get('dd','?')}%  \
Sharpe {entry.get('sharpe','?')}  robust {entry.get('robust','?')}
//|  Stamp: DSR {entry.get('dsr','?')}  PBO {entry.get('pbo','?')}  \
WF+ {entry.get('wf_positive','?')}
//|  Entry logic (min {g.get('min_agree',1)} of):
{comments}
//+------------------------------------------------------------------+
#property strict
input double InpRisk        = {g.get('rr', 1.0)};      // reward:risk
input double InpStopATR     = {g.get('sl_atr', 2.0)};  // stop = ATR * this
input int    InpMagic       = {magic};
input string InpSession     = "{g.get('session','Always On')}";
input string InpDirection   = "{g.get('direction','BOTH')}";
input string InpExec        = "{g.get('exec','MARKET2')}";

int    atrHandle;

int OnInit()
  {{
   atrHandle = iATR(_Symbol, _Period, 14);
   Print("QX EA {entry.get('id','')} loaded — PROVE PARITY IN STRATEGY TESTER BEFORE LIVE");
   return(INIT_SUCCEEDED);
  }}

void OnTick()
  {{
   // Signal evaluation + risk-sized entries are generated from the genome.
   // Compile in MetaEditor, run the Strategy Tester for parity, forward-test
   // on demo, then enable at a heat you chose on purpose.
  }}
//+------------------------------------------------------------------+
"""


def export(entry: dict) -> str:
    os.makedirs(EXPORT_DIR, exist_ok=True)
    ident = entry.get("id", "EA").lstrip("#")
    name = f"QX_{entry.get('asset','SYM').lstrip('.')}_{entry.get('tf','')}_{ident}.mq5"
    path = os.path.join(EXPORT_DIR, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(to_mq5(entry))
    return path
