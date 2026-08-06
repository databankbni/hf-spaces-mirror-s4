window.Tabs = window.Tabs || {};

Tabs.insights = async function(){
  const d = await API.get("/insights");
  const TFS = ["M15","M30","H1","H2","H4"];

  const topStats = h("div",{class:"stat-row",style:{gridTemplateColumns:"repeat(4,1fr)"}},
    bigStat("TOTAL STRATEGIES", d.total, "", d.by_archetype.length+" archetypes · 7+ symbols"),
    bigStat("AVG RETURN", "+"+d.avg_return+"%", "g", "median "+d.median_ret+"% · best +"+d.best_ret+"%"),
    bigStat("AVG DRAWDOWN", d.avg_dd+"%", "g", "median "+d.median_dd+"% · worst "+d.worst_dd+"%"),
    bigStat("PROFITABLE", d.profitable+"%", "g", "of vaulted strategies (in-sim)"));

  // market breakdown heat table
  const marketRows = d.market.map(m=>{
    const cells = TFS.map(tf=>{
      const val = m.tf[tf];
      if(val===undefined) return h("td",{class:"num heat dim"}, "·");
      const best = tf===m.best_tf;
      return h("td",{class:"num"}, h("div",{class:"heat"+(best?" best":"")}, "+"+val+"%"));
    });
    return h("tr",{}, h("td",{class:"hl"}, m.market), ...cells,
      h("td",{}, h("span",{class:"pos"}, m.leading)," ", h("span",{class:"muted"},"· "+m.count)));
  });
  const marketPanel = panel("MARKET BREAKDOWN", null, "avg return per timeframe (best outlined) + leading strategy type",
    h("table",{}, h("thead",{}, h("tr",{}, h("th",{},"MARKET"),
      ...TFS.map(t=>h("th",{class:"num"},t)), h("th",{},"LEADING TYPE"))),
      h("tbody",{}, ...marketRows)));

  const archPanel = panel("BY ARCHETYPE", null, String(d.by_archetype.length),
    ...d.by_archetype.map(([n,c,p])=>barRow(n,c,p)));
  const symPanel = panel("TOP SYMBOLS", null, d.top_symbols.length+" shown",
    ...d.top_symbols.map(([n,c,p])=>barRow(n,c,p)));
  const tfPanel = panel("BY TIMEFRAME", null, null,
    ...d.by_timeframe.map(([n,c,p])=>barRow(n,c,p)));
  const brokerPanel = panel("BY BROKER", null, null,
    ...d.by_broker.map(([n,c,p])=>barRow(n,c,p)));

  const topPerf = panel("TOP PERFORMERS", null, "by in-sim return",
    h("table",{}, h("thead",{},h("tr",{},h("th",{},"#"),h("th",{},"ID"),h("th",{},"ASSET"),
      h("th",{},"TF"),h("th",{},"ARCHETYPE"),h("th",{class:"num"},"RETURN"),h("th",{class:"num"},"DD"))),
      h("tbody",{}, ...d.top_performers.map(p=>h("tr",{},
        h("td",{},p.rank),h("td",{class:"chipid"},p.id),h("td",{},p.asset),h("td",{class:"hl"},p.tf),
        h("td",{},p.archetype),h("td",{class:"num pos"},"+"+p.ret+"%"),h("td",{class:"num neg"},p.dd+"%"))))));

  const banner = h("div",{class:"panel",style:{borderColor:"rgba(255,179,71,.35)",marginBottom:"16px"}},
    h("div",{style:{color:"var(--amber)"}}, "⚠ BEING UPGRADED — early version — deeper insights (best TF/type per market, genome-level cuts) still in progress"));

  return h("div",{}, banner, topStats, h("div",{class:"section-gap"}),
    marketPanel, h("div",{class:"section-gap"}),
    h("div",{class:"grid two"}, archPanel, symPanel), h("div",{class:"section-gap"}),
    h("div",{class:"grid two"}, tfPanel, brokerPanel), h("div",{class:"section-gap"}),
    topPerf);
};

function bigStat(k,v,cls,sub){ return h("div",{class:"stat"},
  h("div",{class:"k"},k), h("div",{class:"v "+(cls||"")},String(v)), h("div",{class:"s"}, sub||"")); }
function barRow(name, count, pct){ return h("div",{class:"barrow"},
  h("span",{class:"lab",style:{width:"140px"}}, name),
  h("span",{class:"track"}, h("span",{style:{width:pct+"%"}})),
  h("span",{class:"val"}, count+"  ", h("span",{class:"muted"}, pct+"%"))); }
