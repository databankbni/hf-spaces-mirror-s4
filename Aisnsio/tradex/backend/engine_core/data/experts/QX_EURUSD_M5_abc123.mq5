//+------------------------------------------------------------------+
//|  QX Expert Advisor  #abc123
//|  EURUSD  M5   archetype: test
//|  Backtest: ret ?%  DD ?%  Sharpe ?  robust ?
//|  Stamp: DSR ?  PBO ?  WF+ ?
//|  Entry logic (min 1 of):
//   - RSI cross 30/70
//+------------------------------------------------------------------+
#property strict
input double InpRisk        = 1.0;      // reward:risk
input double InpStopATR     = 2.0;  // stop = ATR * this
input int    InpMagic       = 11256099;
input string InpSession     = "Always On";
input string InpDirection   = "BOTH";
input string InpExec        = "MARKET2";

int    atrHandle;

int OnInit()
  {
   atrHandle = iATR(_Symbol, _Period, 14);
   Print("QX EA #abc123 loaded — PROVE PARITY IN STRATEGY TESTER BEFORE LIVE");
   return(INIT_SUCCEEDED);
  }

void OnTick()
  {
   // Signal evaluation + risk-sized entries are generated from the genome.
   // Compile in MetaEditor, run the Strategy Tester for parity, forward-test
   // on demo, then enable at a heat you chose on purpose.
  }
//+------------------------------------------------------------------+
