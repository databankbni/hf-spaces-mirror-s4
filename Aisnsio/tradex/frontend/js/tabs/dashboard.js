window.Tabs = window.Tabs || {};

/* DASHBOARD — where a returning trader lands.

   Deliberately assembled from endpoints that already exist rather than a new
   aggregate one: every number here is the same number its own page shows, so the
   dashboard cannot drift out of agreement with the rest of the site.

   It answers, in this order, the three questions someone actually arrives with:
   what can I spend, what did I build, and is my terminal listening. Anything that
   is not one of those is a link, not a tile. */
Tabs.dashboard = async function(){
  const root = h("div",{style:{maxWidth:"1200px", margin:"0 auto"}});

  const tiles   = h("div",{class:"tiles"});
  const actWrap = h("div",{});
  const bridge  = h("div",{});

  /* Every panel loads independently. One dead endpoint must degrade to a note in
     its own panel, never take the page down — this is the first screen after
     login and a blank one reads as "the product is broken". */
  const settle = (p, fallback)=> p.then(r => (r && r.ok ? r.data : fallback))
                                 .catch(()=> fallback);

  const [me, bal, hist, lic, toks, sigs] = await Promise.all([
    settle(API.uget("/auth/me"), {}),
    settle(API.uget("/credits/balance"), {}),
    settle(API.uget("/history?limit=100"), {builds:[]}),
    settle(API.uget("/hub/my"), {licenses:[]}),
    settle(API.uget("/mt5bridge/tokens"), {tokens:[]}),
    settle(API.uget("/mt5bridge/signals?limit=50"), {signals:[]}),
  ]);

  const user     = me.user || {};
  const builds   = hist.builds || [];
  const licenses = (lic.licenses || []).filter(l => l.status === "active");
  const terms    = toks.tokens || [];
  const signals  = sigs.signals || [];
  const live     = terms.filter(t => t.connected).length;

  if(!user.email){
    root.appendChild(panel("DASHBOARD", null, "sign in to see your account",
      h("p",{class:"muted", style:{lineHeight:1.85}},
        "Log in and this becomes your home screen — credits, what you have built, "
        + "your licences, and whether your MT5 terminal is listening.")));
    return root;
  }

  const tile = (cls, label, value, detail, detailCls)=>
    h("div",{class:"tile " + cls},
      h("span",{class:"tl"}, label),
      h("span",{class:"tv"}, String(value)),
      h("div",{class:"td " + (detailCls||"")}, detail || ""));

  const credits = (bal.balance != null) ? bal.balance : "—";
  tiles.appendChild(tile("", "CREDITS", credits,
    credits === 0 ? "empty — top up to build" : "available to spend",
    credits === 0 ? "down" : ""));
  tiles.appendChild(tile("g", "STRATEGIES BUILT", builds.length,
    builds.length ? "newest " + new Date(builds[0].ts*1000).toLocaleDateString()
                  : "none yet"));
  tiles.appendChild(tile("v", "ACTIVE LICENCES", licenses.length,
    licenses.length ? "from the strategy library" : "none active"));
  tiles.appendChild(tile(live ? "go" : "c", "MT5 TERMINALS", live + " / " + terms.length,
    terms.length ? (live ? "listening for trades" : "none connected right now")
                 : "no terminal paired",
    live ? "up" : "down"));

  /* ---------- what to do next ----------
     One clear next step, chosen from the account's actual state. A dashboard
     that shows numbers but no path is furniture. */
  const nextStep = ()=>{
    if(credits === 0)
      return ["You have no credits", "Everything here runs on credits — builds, "
        + "analyses and licences. Top up to start.", "BUY CREDITS", "ACCOUNT"];
    if(!builds.length)
      return ["Build your first strategy", "Describe a strategy in plain English, or "
        + "paste a YouTube link, and get working Pine, MQL5 or NinjaScript.",
        "OPEN THE BUILDER", "BUILDER"];
    if(!terms.length)
      return ["Connect your MT5 terminal", "Pair MetaTrader 5 and you can send an AI "
        + "trade plan straight to your own account. Your broker login never leaves "
        + "your machine.", "SET UP THE BRIDGE", "MT5 BRIDGE"];
    if(!live)
      return ["Your terminal is not listening", "MT5 is not calling in. Start the "
        + "terminal and check the bridge EA is attached and running.",
        "CHECK THE BRIDGE", "MT5 BRIDGE"];
    return ["Read the market", "Run an AI analysis for entry, stop and three targets "
      + "on any instrument, then send it to your terminal.", "OPEN MARKET ANALYSIS",
      "AI MARKET ANALYSIS"];
  };
  const [nTitle, nBody, nCta, nTab] = nextStep();
  const ctaBtn = h("button",{class:"chip on", style:{cursor:"pointer", padding:"10px 18px"}}, nCta);
  ctaBtn.addEventListener("click", ()=> App.go(nTab));

  /* ---------- recent builds ---------- */
  if(builds.length){
    const t = h("table",{});
    t.appendChild(h("tr",{}, h("th",{},"STRATEGY"), h("th",{},"PLATFORM"),
      h("th",{},"WHEN"), h("th",{},"")));
    builds.slice(0,6).forEach(b=>{
      const open = h("button",{class:"chip", style:{cursor:"pointer"}}, "OPEN");
      open.addEventListener("click", ()=> App.go("HISTORY"));
      t.appendChild(h("tr",{},
        h("td",{}, b.name || "Untitled"),
        h("td",{class:"muted"}, (b.targets||[]).join(", ") || b.mode || ""),
        h("td",{class:"muted tiny"}, new Date(b.ts*1000).toLocaleDateString()),
        h("td",{}, open)));
    });
    actWrap.appendChild(t);
  } else {
    actWrap.appendChild(h("p",{class:"muted", style:{lineHeight:1.85}},
      "Nothing built yet. The builder turns a description or a video into working "
      + "strategy code."));
  }

  /* ---------- bridge activity ---------- */
  if(signals.length){
    const t = h("table",{});
    t.appendChild(h("tr",{}, h("th",{},"WHEN"), h("th",{},"INSTRUMENT"),
      h("th",{},"SIDE"), h("th",{},"OUTCOME")));
    const cls = {placed:"ok", pending:"warn", delivered:"warn",
                 rejected:"bad", expired:"mute", cancelled:"mute"};
    signals.slice(0,6).forEach(s=>{
      t.appendChild(h("tr",{},
        h("td",{class:"muted tiny"}, new Date(s.created*1000).toLocaleString()),
        h("td",{}, s.symbol),
        h("td",{class: s.side === "buy" ? "pos" : "neg"}, (s.side||"").toUpperCase()),
        h("td",{}, h("span",{class:"badge " + (cls[s.status]||"mute")}, s.status))));
    });
    bridge.appendChild(t);
  } else {
    bridge.appendChild(h("p",{class:"muted", style:{lineHeight:1.85}},
      "No trades sent to a terminal yet."));
  }

  root.appendChild(h("div",{style:{margin:"4px 0 18px"}},
    h("h1",{}, "Welcome back"),
    h("p",{class:"muted", style:{marginTop:"5px"}},
      user.first_name ? (user.first_name + " · " + user.email) : user.email)));
  root.appendChild(tiles);
  root.appendChild(panel(nTitle, null, "your next step",
    h("p",{class:"muted", style:{lineHeight:1.9, marginBottom:"12px"}}, nBody), ctaBtn));
  root.appendChild(panel("RECENT BUILDS", null, "your latest strategies", actWrap));
  root.appendChild(panel("TERMINAL ACTIVITY", null, "what your MT5 did with your trades", bridge));
  return root;
};
