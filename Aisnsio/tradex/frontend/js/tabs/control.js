window.Tabs = window.Tabs || {};

Tabs.control = async function(){
  const d = await API.get("/control");
  const c = d.config, s = d.run_state;

  const allSymbols = ["EURUSD","GBPUSD","AUDUSD","USDJPY","USDCAD","USDCHF","EURGBP","GBPJPY",
    "EURJPY","GBPAUD","XAUUSD","XAGUSD",".US30Cash",".USTECHCash",".US500Cash",".DE40Cash","WTI"];
  const warnSet = new Set(["EURGBP","GBPJPY","EURJPY","GBPAUD","XAGUSD",".DE40Cash","WTI"]);
  const activeSet = new Set(c.active_symbols);

  const targetsPanel = panel("TARGETS", null, "symbols and timeframes for this campaign",
    h("div",{class:"chips",style:{marginBottom:"12px"}},
      ...allSymbols.map(sym=>h("div",{class:"chip"+(activeSet.has(sym)?" on":"")+(warnSet.has(sym)?" warn":"")},
        sym+(warnSet.has(sym)?" ⚠":"")))),
    h("div",{class:"flex gap"},
      h("input",{class:"f",placeholder:"add symbol (e.g. NZDCAD, US2000.cash)"}),
      h("button",{class:"chip"},"＋ ADD"), h("button",{class:"chip blue"},"BROWSE")),
    h("label",{class:"fl",style:{margin:"14px 0 6px"}},"TIMEFRAMES"),
    h("div",{class:"chips"}, ...["M5","M15","M30","H1","H2","H4"].map(tf=>
      h("div",{class:"chip"+(c.timeframes.includes(tf)?" on":"")}, tf))));

  const campaignPanel = panel("CAMPAIGN", null, null,
    formRow("NAME", h("input",{class:"f",value:c.name})),
    formRow("POWER", sel(["Eco (25%)","Medium (50%)","High (75%)","Extreme (100%)"], c.power)),
    formRow("CORES", h("input",{class:"f",value:c.cores})),
    formRow("SEED", h("input",{class:"f",placeholder:"blank = random (default)",value:c.seed})),
    formRow("SMART MODE", toggle(c.smart_mode)),
    formRow("HISTORY DEPTH", h("div",{class:"flex gap center"}, toggle(true), h("span",{class:"tiny"},c.history_depth))));

  const sessionPanel = panel("SESSION", null, null,
    formRow("SESSION START", h("input",{class:"f",placeholder:"::",value:c.session_start})),
    formRow("SESSION END", h("input",{class:"f",placeholder:"blank = any hour",value:c.session_end})),
    formRow("TRAINING SPLIT", sel(["60/40","70/30 (recommended)","80/20"], c.training_split)));

  const paramsPanel = panel("PARAMETERS", null, 'training size + trade targets · "Auto" = engine decides',
    formRow("BARS", h("div",{class:"flex gap center"}, toggle(c.bars_auto), h("span",{class:"tiny"},"AUTO"))),
    formRow("FREQ TARGET", h("div",{class:"flex gap center"}, toggle(c.freq_auto), h("span",{class:"tiny"},"AUTO"))),
    formRow("OOS TRADES", h("div",{class:"flex gap center"}, toggle(c.oos_auto), h("span",{class:"tiny"},"AUTO"))),
    formRow("RISK %", h("input",{class:"f",value:c.risk})));

  const costsPanel = panel("COSTS", null, null,
    formRow("SPREAD MULT", h("input",{class:"f",value:c.spread_mult})),
    formRow("FEE MODE", sel(["A - Raw","B - Realistic","C - Conservative"], c.fee_mode)),
    formRow("SWAPS", toggle(c.swaps)), formRow("AUTO SPREAD", toggle(c.auto_spread)),
    formRow("SLIPPAGE", toggle(c.slippage)));

  const guardPanel = panel("GUARDRAILS", "NEWS + DRAWDOWN", "stamped at training time",
    formRow("NEWS MODE", sel(["Off","Pause","Close"], c.news_mode)),
    formRow("NEWS WINDOW MIN", h("input",{class:"f",value:c.news_window_min})),
    formRow("NO-OPEN NEWS DAY", toggle(c.no_open_news_day)),
    formRow("DAILY DD LIMIT", toggle(c.daily_dd_limit)),
    formRow("DD LIMIT %", h("input",{class:"f",value:c.dd_limit_pct})),
    formRow("FRIDAY CLOSE", toggle(c.friday_close)),
    formRow("FRIDAY HOUR", h("input",{class:"f",value:c.friday_hour})),
    formRow("SYMBOL LOCK", toggle(c.symbol_lock)));

  /* right column: run status */
  const runStatus = panel("RUN STATUS", null, "campaign",
    kvline("STATE", h("span",{class:"pos"}, s.state)),
    kvline("CAMPAIGN", h("span",{class:"neg"}, s.campaign)),
    kvline("TASK", s.task), kvline("PHASE", h("span",{class:"hl"}, s.phase)),
    kvline("GENERATION", s.generation+" / "+s.max_gen),
    kvline("SURVIVORS VAULTED", s.survivors_vaulted),
    kvline("TOP SCORE", s.top_score), kvline("ELAPSED / ETA", s.elapsed+" / "+s.eta),
    kvline("PID", s.pid),
    h("div",{style:{marginTop:"10px"}}, progressBar("CAMPAIGN", s.campaign_pct),
      progressBar("MARKET / TRIBE", s.market_pct), progressBar("GENERATION", s.generation_pct)));

  const queuePanel = panel("QUEUE", null, "deferred campaigns, auto-start when idle",
    h("div",{class:"tiny",style:{lineHeight:1.7}},
      "QUEUE EMPTY — ADD A CAMPAIGN FROM THE DECK OR CAMPAIGN TAB.",
      h("br"),h("br"),
      "Queue is server-side and durable. It auto-advances even if this window is closed, and survives a server restart."));

  const echoPanel = panel("CONFIG ECHO", null, "resolved engine settings",
    h("div",{class:"echo"},
      "[CONFIG] sym=.USTECHCash tf=H4 bars=5250 window=2023-02-16->2026-07-17 split=0.70/0.30 niche=ON archive=ON retry=5x3 br=adaptive randoms=100 broker=RoboForex-ECN",
      h("br"),h("br"),
      "[CONFIG] sym=.USTECHCash tf=H2 bars=10500 window=2022-10-21->2026-07-17 split=0.70/0.30 niche=ON archive=ON retry=5x3 br=adapt"));

  const logBox = h("div",{class:"log",style:{maxHeight:"180px"}});
  const enginePanel = panel("ENGINE LOG", null, "live", logBox);
  App.logBuffer.slice(-16).forEach(l=>appendLog(logBox,l));
  App.onLog(l=>appendLog(logBox,l));

  const saveBar = h("div",{class:"flex gap",style:{marginTop:"16px"}},
    h("button",{class:"chip on",style:{padding:"12px 26px"}, onclick:async()=>{
      const r = await API.post("/control", c); App.toast(r.message);
    }},"CONFIGURED — SAVE"),
    h("span",{class:"tiny"}, c.symbols.join(", ")));

  return h("div",{},
    targetsPanel, h("div",{class:"section-gap"}),
    h("div",{class:"grid",style:{gridTemplateColumns:"1fr 1fr 340px",gap:"16px",alignItems:"start"}},
      h("div",{class:"grid",style:{gap:"16px"}}, campaignPanel, sessionPanel, paramsPanel),
      h("div",{class:"grid",style:{gap:"16px"}}, costsPanel, guardPanel),
      h("div",{class:"grid",style:{gap:"16px"}}, runStatus, queuePanel, echoPanel, enginePanel)),
    saveBar);
};

function formRow(lab, control){ return h("div",{class:"formgrid",style:{marginBottom:"12px"}},
  h("label",{class:"fl"},lab), control); }
function sel(opts, val){ return h("select",{class:"f"}, ...opts.map(o=>h("option",{selected:o===val||undefined},o))); }
function toggle(on){ const el=h("div",{class:"sw"+(on?" on":"")});
  el.addEventListener("click",()=>el.classList.toggle("on")); return el; }
function kvline(k,v){ return h("div",{class:"flex between",style:{padding:"5px 0",fontSize:"11px"}},
  h("span",{class:"tiny"},k), h("span",{}, v)); }
