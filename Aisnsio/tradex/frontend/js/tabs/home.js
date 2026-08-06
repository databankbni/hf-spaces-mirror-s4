window.Tabs = window.Tabs || {};

Tabs.home = async function(){
  const cta = h("button", {class:"chip on", style:{
    fontSize:"13px", letterSpacing:".2em", padding:"12px 26px", marginTop:"6px", cursor:"pointer"
  }, onclick:()=>App.go("BUILDER")}, "▶  OPEN THE BUILDER");

  const feature = (title, body)=> h("div",{class:"guide-step", style:{gridTemplateColumns:"1fr"}},
    h("div",{}, h("h3",{}, title), h("p",{}, body)));

  const hero = h("div",{class:"panel guide-hero", style:{
    marginBottom:"18px", textAlign:"center", padding:"48px 32px"
  }},
    h("div",{class:"chip on", style:{display:"inline-block", marginBottom:"18px"}},
      "● AI STRATEGY BUILDER"),
    h("h2",{style:{fontSize:"38px", lineHeight:1.15}},
      "TRADE", h("span",{},"X"),
      h("div",{style:{fontSize:"17px", letterSpacing:".08em", color:"var(--txt)", marginTop:"14px", fontWeight:400}},
        "Describe it, or drop a link — get tested strategies for ",
        h("span",{class:"hl"},"Pine"), ", ",
        h("span",{class:"hl"},"MT5"), " & ",
        h("span",{class:"hl"},"NinjaTrader"), ".")),
    h("p",{class:"muted", style:{maxWidth:"620px", margin:"18px auto 0", lineHeight:1.9}},
      "Write a plain-English idea or paste a YouTube, Instagram, or web link. The builder extracts the logic, writes the strategy, and hands you compile-ready code for every platform you pick — with a spec you can read before you trust it."),
    h("div",{}, cta));

  const grid = h("div",{class:"grid three", style:{marginBottom:"18px"}},
    feature("DESCRIBE OR LINK",
      "Type an idea in your own words, or paste a video / article URL. Either way you get the same structured build."),
    feature("EVERY PLATFORM",
      "One idea, three outputs. Generate Pine Script, MT5 (MQL5), and NinjaTrader code side by side, each with copy & download."),
    feature("READ BEFORE YOU RUN",
      "A clear spec — timeframe, indicators, entries, exits, stop & target, confidence — so nothing goes live as a black box."));

  const strip = h("div",{class:"panel", style:{textAlign:"center", padding:"22px"}},
    h("div",{class:"tiny", style:{marginBottom:"6px"}},"READY WHEN YOU ARE"),
    h("div",{class:"muted", style:{marginBottom:"14px", lineHeight:1.7}},
      "New accounts start with free credits. Text builds cost 5 · link builds cost 10 · fixes cost 3."),
    h("button",{class:"chip", style:{cursor:"pointer"}, onclick:()=>App.go("ACCOUNT")}, "VIEW CREDITS & PACKS →"));

  return h("div",{style:{maxWidth:"1100px", margin:"0 auto"}}, hero, grid, strip);
};
