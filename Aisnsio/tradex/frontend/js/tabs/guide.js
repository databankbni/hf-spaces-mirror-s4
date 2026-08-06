window.Tabs = window.Tabs || {};

Tabs.guide = async function(){
  const steps = [
    ["1","WHAT TRADEX DOES","OVERVIEW",
     "TradeX breeds trading strategies, called <b>bots</b>, by evolving thousands of candidates and keeping only the ones that stay profitable on data they were never trained on. Every survivor lands in your <b>Vault</b>. You then deploy the ones you like to <b>MetaTrader 5</b> to trade your account."],
    ["2","CONNECT METATRADER 5","MT5",
     "TradeX reads live price data straight from MetaTrader 5. Open MT5 and log into your broker account. A <b>live account</b> or a <b>funded prop account</b> both work.<br><br>Avoid the <b>MetaQuotes demo</b> server, its prices are synthetic and will not match real fills."],
    ["3","YOUR STARTER MARKETS ARE READY","CONTROL TAB",
     "On first open TradeX pre-selects three liquid markets on the <b>H1</b> (one hour) timeframe, so you can launch straight away. Change them any time on the <b>CONTROL</b> tab. If your broker names symbols differently (EURUSD.a and the like) TradeX maps them for you at run time."],
    ["4","LAUNCH YOUR FIRST CAMPAIGN","LAUNCH",
     "Press <b>LAUNCH</b> in the header. It is on every tab. A first campaign takes roughly <b>15 to 60 minutes</b> depending on Power Mode.<br><br>Keep working while it runs. Watch progress on the <b>CAMPAIGN</b> tab and on the live neural <b>MAP</b>."],
    ["5","BROWSE YOUR VAULT","VAULT TAB",
     "Every strategy that survives lands in the <b>Vault</b>. Sort by <b>Score</b>, then click a row to inspect its equity curve, its trades and the indicators it evolved. The <b>Robust</b> column shows how convincingly it beat random chance on held-out data."],
    ["6","BUILD A PORTFOLIO","PORTFOLIOS TAB",
     "On the <b>PORTFOLIOS</b> tab, group <b>five to ten</b> complementary strategies across different markets, timeframes and styles. The <b>diversity meter</b> grades how well spread the group is, so it does not all lose at once when one market turns."],
    ["7","DEPLOY TO MT5","VAULT · DEPLOY",
     "Deploy compiles a strategy into an <b>MT5 Expert Advisor</b>. A <b>Full deploy</b> also attaches it to the chart for you, after a short <b>risk and guardrail screen</b> so nothing goes live without a check."],
    ["8","KEEP IT FRESH","CONTROL TAB",
     "A strategy's edge fades as the market changes. That is normal. <b>Retrain</b> any bot on the latest data, or run new campaigns to <b>search</b> for fresh strategies, whenever you want.<br><br><b>Automated Purge</b> on the CONTROL tab can clear out weak or stale strategies for you."],
  ];

  const hero = h("div",{class:"panel guide-hero",style:{marginBottom:"16px"}},
    h("h2",{}, "GETTING ", h("span",{},"STARTED")),
    h("p",{class:"muted",style:{lineHeight:1.8}},
      "TradeX breeds trading strategies for you, then hands you the best of them to run on MetaTrader 5. This is the whole loop in eight steps: connect MetaTrader, launch a campaign, review the survivors, build a portfolio, deploy, and keep it fresh. Run controls live in the header on every tab."),
    h("div",{class:"chip on",style:{display:"inline-block",marginTop:"8px"}}, "● NEW HERE · WORK THROUGH THE STEPS IN ORDER · A FEW MINUTES"));

  const stepNodes = steps.map(([n,title,tag,body])=>h("div",{class:"guide-step"},
    h("div",{class:"n"}, n),
    h("div",{}, h("h3",{}, title), h("p",{html:body}), h("div",{class:"tag"}, tag))));

  const loop = h("div",{class:"panel",style:{marginTop:"6px"}},
    h("div",{class:"panel-title"},"THE LOOP", h("small",{},"this is the whole cycle, on repeat")),
    h("div",{class:"chips"}, ...["01 BREED","02 REVIEW VAULT","03 PORTFOLIO","04 DEPLOY","05 RETRAIN / RE-SEARCH"].map(x=>h("div",{class:"chip on"},x))),
    h("p",{class:"muted",style:{marginTop:"12px",lineHeight:1.8}},
      "Breed strategies, review the survivors, group the best into a portfolio, deploy to MT5, then retrain or re-search as edges fade. Run controls, LAUNCH / STOP / PAUSE, live in the header on every tab."));

  return h("div",{style:{maxWidth:"1200px",margin:"0 auto"}}, hero, ...stepNodes, loop);
};
