//+------------------------------------------------------------------+
//|                                              TradeXBridge.mq5     |
//|  Places trades that TradeX publishes, on YOUR account, locally.   |
//+------------------------------------------------------------------+
//
//  What this is
//  ------------
//  TradeX never connects to your broker. This EA runs on your own terminal,
//  polls TradeX over HTTPS for trades you queued, and places them here. Your
//  broker credentials never leave this machine, and if you close the terminal,
//  nothing trades.
//
//  Setup
//  -----
//  1. In TradeX, open MT5 BRIDGE and create a bridge token. Copy it.
//  2. MT5 -> Tools -> Options -> Expert Advisors:
//       tick "Allow WebRequest for listed URL"
//       add:  https://aisnsio-tradex.hf.space
//     (If you serve TradeX from your own domain, add that instead.)
//  3. Copy this file to  MQL5/Experts/  and compile it (F7).
//  4. Drag it onto any chart. Paste the token into BridgeToken.
//     Leave AllowTrading = false until the Experts log shows it connected.
//
//  How a trade is sized
//  --------------------
//  RiskPercent of account equity is risked between entry and stop. That is the
//  only sizing input: lots are derived from the stop distance, so a wider stop
//  gives a smaller position, not a bigger loss. If the computed size falls below
//  the symbol's minimum lot, the trade is REFUSED rather than rounded up — being
//  rounded up past your intended risk is how accounts die.
//
//  Targets
//  -------
//  A signal may carry up to three targets. The position is split evenly across
//  the targets present, each with the same stop. If the split would put any leg
//  under the minimum lot, one position is opened at TP1 instead.
//
#property copyright "TradeX"
#property version   "1.00"
#property strict

#include <Trade/Trade.mqh>

input string BridgeUrl      = "https://aisnsio-tradex.hf.space"; // TradeX URL
input string BridgeToken    = "";        // paste your bridge token
input bool   AllowTrading   = false;     // master switch — leave off until connected
input double RiskPercent    = 0.5;       // % of equity risked per signal
input double MaxLots        = 5.0;       // hard ceiling, whatever the maths says
input int    PollSeconds    = 10;        // how often to check for new trades
input int    SlippagePoints = 20;        // max price deviation
input long   MagicNumber    = 20260805;  // identifies this EA's positions
input string SymbolSuffix   = "";        // e.g. ".r" or "m" if your broker uses one

CTrade   trade;
datetime lastPoll = 0;

//+------------------------------------------------------------------+
int OnInit()
{
   trade.SetExpertMagicNumber(MagicNumber);
   trade.SetDeviationInPoints(SlippagePoints);
   trade.SetTypeFillingBySymbol(_Symbol);

   if(StringLen(BridgeToken) < 20)
   {
      Print("TradeXBridge: no bridge token set. Create one in TradeX -> MT5 BRIDGE.");
      return(INIT_FAILED);
   }
   if(!MQLInfoInteger(MQL_TRADE_ALLOWED))
      Print("TradeXBridge: algo trading is disabled in the terminal — press the "
            "'Algo Trading' button, or nothing will be placed.");

   PrintFormat("TradeXBridge ready. trading=%s risk=%.2f%% poll=%ds",
               AllowTrading ? "ON" : "OFF (signals will be reported, not placed)",
               RiskPercent, PollSeconds);
   EventSetTimer(1);
   return(INIT_SUCCEEDED);
}

void OnDeinit(const int reason) { EventKillTimer(); }

void OnTimer()
{
   if(TimeCurrent() - lastPoll < PollSeconds) return;
   lastPoll = TimeCurrent();
   PollBridge();
}

//+------------------------------------------------------------------+
//| HTTP                                                             |
//+------------------------------------------------------------------+
bool Http(const string method, const string path, const string body, string &out)
{
   string  headers = "Content-Type: application/json\r\nX-Bridge-Token: " + BridgeToken + "\r\n";
   char    post[], result[];
   string  resultHeaders;

   if(StringLen(body) > 0)
      StringToCharArray(body, post, 0, StringLen(body), CP_UTF8);

   ResetLastError();
   int code = WebRequest(method, BridgeUrl + path, headers, 15000, post, result, resultHeaders);
   if(code == -1)
   {
      int err = GetLastError();
      if(err == 4014)
         Print("TradeXBridge: ", BridgeUrl, " is not in the allowed WebRequest list. "
               "Tools -> Options -> Expert Advisors -> add it.");
      else
         PrintFormat("TradeXBridge: request failed (error %d)", err);
      return(false);
   }
   out = CharArrayToString(result, 0, WHOLE_ARRAY, CP_UTF8);
   if(code != 200)
   {
      PrintFormat("TradeXBridge: HTTP %d — %s", code, StringSubstr(out, 0, 200));
      return(false);
   }
   return(true);
}

//+------------------------------------------------------------------+
//| Minimal JSON readers. The payload shape is ours and flat, so a    |
//| full parser would be more code to be wrong in.                    |
//+------------------------------------------------------------------+
string JsonStr(const string src, const string key)
{
   string pat = "\"" + key + "\":\"";
   int p = StringFind(src, pat);
   if(p < 0) return("");
   p += StringLen(pat);
   int e = StringFind(src, "\"", p);
   if(e < 0) return("");
   return(StringSubstr(src, p, e - p));
}

double JsonNum(const string src, const string key)
{
   string pat = "\"" + key + "\":";
   int p = StringFind(src, pat);
   if(p < 0) return(0.0);
   p += StringLen(pat);
   int e = p;
   while(e < StringLen(src))
   {
      ushort c = StringGetCharacter(src, e);
      if(c == ',' || c == '}') break;
      e++;
   }
   string v = StringSubstr(src, p, e - p);
   StringTrimLeft(v); StringTrimRight(v);
   if(v == "null" || v == "") return(0.0);
   return(StringToDouble(v));
}

//+------------------------------------------------------------------+
void PollBridge()
{
   string resp;
   if(!Http("GET", "/api/mt5bridge/pull", "", resp)) return;

   // Split the signals array on object boundaries. Each element is flat.
   int p = StringFind(resp, "\"signals\":[");
   if(p < 0) return;
   p += StringLen("\"signals\":[");

   while(true)
   {
      int start = StringFind(resp, "{", p);
      if(start < 0) break;
      int end = StringFind(resp, "}", start);
      if(end < 0) break;
      string obj = StringSubstr(resp, start, end - start + 1);
      HandleSignal(obj);
      p = end + 1;
      if(StringFind(resp, "{", p) < 0) break;
   }
}

//+------------------------------------------------------------------+
void HandleSignal(const string obj)
{
   string id     = JsonStr(obj, "id");
   string sym    = JsonStr(obj, "symbol") + SymbolSuffix;
   string side   = JsonStr(obj, "side");
   string otype  = JsonStr(obj, "order_type");
   double entry  = JsonNum(obj, "entry");
   double sl     = JsonNum(obj, "stop_loss");
   double tp1    = JsonNum(obj, "tp1");
   double tp2    = JsonNum(obj, "tp2");
   double tp3    = JsonNum(obj, "tp3");
   double riskIn = JsonNum(obj, "risk_pct");

   if(id == "" || sym == "" || entry <= 0 || sl <= 0) return;

   if(!AllowTrading)
   {
      Ack(id, false, "", "AllowTrading is off in the EA — nothing was placed.");
      Print("TradeXBridge: signal ", sym, " ", side, " received but trading is off.");
      return;
   }
   if(!SymbolSelect(sym, true))
   {
      Ack(id, false, "", "Symbol " + sym + " is not available on this account. "
                         "Check SymbolSuffix.");
      return;
   }

   // The EA's own risk setting is the ceiling. A server-side value can only ask
   // for less than the user configured here, never more.
   double riskPct = RiskPercent;
   if(riskIn > 0 && riskIn < riskPct) riskPct = riskIn;

   double targets[3];
   int nT = 0;
   if(tp1 > 0) { targets[nT] = tp1; nT++; }
   if(tp2 > 0) { targets[nT] = tp2; nT++; }
   if(tp3 > 0) { targets[nT] = tp3; nT++; }
   if(nT == 0) { targets[0] = 0.0; nT = 1; }   // no target: stop only

   double lots = LotsForRisk(sym, entry, sl, riskPct);
   if(lots <= 0)
   {
      Ack(id, false, "", "Refused: the risk-based size came out below the minimum lot. "
                         "Rounding up would risk more than " + DoubleToString(riskPct, 2) +
                         "% of the account.");
      return;
   }

   double minLot = SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN);
   double per    = NormalizeLots(sym, lots / nT);
   if(per < minLot) { nT = 1; per = lots; }    // cannot split — one position at TP1

   string tickets = "";
   int    placed  = 0;
   string lastErr = "";

   for(int i = 0; i < nT; i++)
   {
      if(OpenOne(sym, side, otype, per, entry, sl, targets[i], id))
      {
         if(tickets != "") tickets += ",";
         tickets += IntegerToString((long)trade.ResultOrder());
         placed++;
      }
      else
      {
         lastErr = trade.ResultRetcodeDescription();
      }
   }

   if(placed > 0)
   {
      Ack(id, true, tickets,
          StringFormat("%d position(s), %.2f lots each, risk %.2f%%", placed, per, riskPct));
      PrintFormat("TradeXBridge: placed %s %s x%d (%.2f lots)", side, sym, placed, per);
   }
   else
   {
      Ack(id, false, "", "MT5 refused the order: " + lastErr);
      Print("TradeXBridge: order refused — ", lastErr);
   }
}

//+------------------------------------------------------------------+
//| Lots such that entry->stop costs exactly RiskPercent of equity.   |
//| Returns 0 when that is below the broker minimum: refusing beats   |
//| silently rounding the user into more risk than they chose.        |
//+------------------------------------------------------------------+
double LotsForRisk(const string sym, double entry, double sl, double riskPct)
{
   double equity   = AccountInfoDouble(ACCOUNT_EQUITY);
   double riskCash = equity * riskPct / 100.0;
   double dist     = MathAbs(entry - sl);
   if(dist <= 0 || riskCash <= 0) return(0.0);

   double tickSize  = SymbolInfoDouble(sym, SYMBOL_TRADE_TICK_SIZE);
   double tickValue = SymbolInfoDouble(sym, SYMBOL_TRADE_TICK_VALUE);
   if(tickSize <= 0 || tickValue <= 0) return(0.0);

   double lossPerLot = (dist / tickSize) * tickValue;
   if(lossPerLot <= 0) return(0.0);

   double lots = riskCash / lossPerLot;
   if(lots > MaxLots) lots = MaxLots;

   double minLot = SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN);
   lots = NormalizeLots(sym, lots);
   if(lots < minLot) return(0.0);
   return(lots);
}

double NormalizeLots(const string sym, double lots)
{
   double step   = SymbolInfoDouble(sym, SYMBOL_VOLUME_STEP);
   double maxLot = SymbolInfoDouble(sym, SYMBOL_VOLUME_MAX);
   if(step <= 0) step = 0.01;
   lots = MathFloor(lots / step) * step;        // floor, never ceil — see above
   if(lots > maxLot) lots = maxLot;
   return(NormalizeDouble(lots, 2));
}

//+------------------------------------------------------------------+
bool OpenOne(const string sym, const string side, const string otype,
             double lots, double entry, double sl, double tp, const string id)
{
   int    digits = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
   double price  = NormalizeDouble(entry, digits);
   double stop   = NormalizeDouble(sl, digits);
   double take   = (tp > 0) ? NormalizeDouble(tp, digits) : 0.0;
   string tag    = "TradeX " + StringSubstr(id, 0, 8);
   bool   isBuy  = (side == "buy");

   if(otype == "market")
   {
      double mkt = isBuy ? SymbolInfoDouble(sym, SYMBOL_ASK)
                         : SymbolInfoDouble(sym, SYMBOL_BID);
      if(isBuy) return(trade.Buy(lots, sym, mkt, stop, take, tag));
      return(trade.Sell(lots, sym, mkt, stop, take, tag));
   }

   // A pending order's type depends on which side of the market the entry sits,
   // not on what the plan called it — a "limit" above the ask is a stop order.
   double ask = SymbolInfoDouble(sym, SYMBOL_ASK);
   double bid = SymbolInfoDouble(sym, SYMBOL_BID);
   if(isBuy)
   {
      if(price < ask) return(trade.BuyLimit(lots, price, sym, stop, take, ORDER_TIME_GTC, 0, tag));
      return(trade.BuyStop(lots, price, sym, stop, take, ORDER_TIME_GTC, 0, tag));
   }
   if(price > bid) return(trade.SellLimit(lots, price, sym, stop, take, ORDER_TIME_GTC, 0, tag));
   return(trade.SellStop(lots, price, sym, stop, take, ORDER_TIME_GTC, 0, tag));
}

//+------------------------------------------------------------------+
void Ack(const string id, bool placed, const string tickets, const string note)
{
   string arr = "[]";
   if(StringLen(tickets) > 0)
   {
      string parts[];
      int n = StringSplit(tickets, ',', parts);
      arr = "[";
      for(int i = 0; i < n; i++)
      {
         if(i > 0) arr += ",";
         arr += "\"" + parts[i] + "\"";
      }
      arr += "]";
   }
   string body = StringFormat(
      "{\"id\":\"%s\",\"placed\":%s,\"tickets\":%s,\"note\":\"%s\",\"account\":\"%I64d\"}",
      id, placed ? "true" : "false", arr, note,
      AccountInfoInteger(ACCOUNT_LOGIN));
   string resp;
   Http("POST", "/api/mt5bridge/ack", body, resp);
}
//+------------------------------------------------------------------+
