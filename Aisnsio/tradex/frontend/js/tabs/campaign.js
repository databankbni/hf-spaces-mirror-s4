window.Tabs = window.Tabs || {};

Tabs.campaign = async function(){
  const d = await API.get("/campaign");
  const s = d.run_state, gen = d.generations, ins = d.insights;

  /* left: active campaign */
  const ring = h("div",{class:"ring",style:{"--p":s.campaign_pct}}, h("b",{}, Math.round(s.campaign_pct)+"%"));
  const activePanel = panel("ACTIVE CAMPAIGN", null, "campaign",
    h("div",{class:"flex gap center",style:{marginBottom:"14px"}}, ring,
      h("div",{}, h("div",{style:{fontSize:"34px",color:"var(--white)"}}, s.generation+" ",
          h("span",{class:"muted",style:{fontSize:"16px"}},"/ "+s.max_gen)),
        h("div",{class:"tiny"},"GENERATION"),
        h("div",{class:"hl",style:{marginTop:"8px",fontSize:"13px"}}, s.tribe))),
    progressBar("CAMPAIGN", s.campaign_pct),
    progressBar("MARKET / TRIBE", s.market_pct),
    progressBar("GENERATION", s.generation_pct),
    h("div",{class:"flex between",style:{marginTop:"14px"}},
      kv("TOP FITNESS", s.top_score,"neg"), kv("TASKS DONE", s.tasks_done+" / "+s.tasks_total)));

  /* left: live feed */
  const feed = h("div",{class:"log"});
  const feedPanel = panel("LIVE ENGINE FEED", null, "live", feed);
  App.logBuffer.slice(-30).forEach(l=>appendLog(feed,l));
  App.onLog(l=>appendLog(feed,l));

  /* center: big chart */
  const chart = h("canvas",{class:"chart",style:{height:"62vh"}});
  const legend = h("div",{class:"legend"},
    ...gen.series.slice(0,12).map(x=>h("span",{}, h("i",{style:{background:x.color}}), x.symbol+" "+x.id+" +"+x.ret+"%")),
    h("span",{class:"muted"}, "+"+gen.more+" more"));
  const chartPanel = panel("CAMPAIGN GENERATIONS", "GEN "+gen.gen+" · "+gen.survivors+" survivors", "PG · RADAR",
    h("div",{style:{height:"62vh"}}, chart), legend);
  setTimeout(()=>Charts.lines(chart, gen.series, {lw:1.1,alpha:.75}), 30);

  /* center bottom: insights strip */
  const insPanel = panel("CAMPAIGN INSIGHTS", null, "click to expand",
    h("div",{style:{display:"grid",gridTemplateColumns:"repeat(6,1fr)",gap:"12px"}},
      insCell("ASSETS", ins.assets), insCell("SURVIVAL", ins.survival+"%"),
      insCell("OOS PASS", ins.oos_pass), insCell("VAULTED", ins.vaulted,"hl"),
      insCell("EXTINCT", ins.extinct), insCell("OVERFIT GAP","+"+ins.overfit_gap+"%","pos")));

  /* right: trade tape */
  const tape = h("div",{class:"scrolly",style:{maxHeight:"46vh"}});
  const renderTape = rows => { tape.innerHTML="";
    rows.forEach(r=>tape.appendChild(h("div",{class:"flex between",style:{padding:"5px 4px",borderBottom:"1px solid rgba(43,127,255,.07)",fontSize:"11px"}},
      h("span",{}, h("span",{style:{color:r.up?"var(--green)":"var(--red)"}}, r.up?"▲":"▼")," ",
        h("b",{class:"chipid"},r.id)," ", h("span",{class:"muted"}, r.symbol+" "+r.tf)),
      h("span",{class:r.up?"pos":"neg"}, fmt.pct(r.pct)+"  "+r.tag)))); };
  renderTape(d.trade_tape);
  const tapePanel = panel("LIVE TRADE TAPE", "GEN "+gen.gen+" · "+gen.trades+" trades", null, tape);
  const tapeTimer = setInterval(async ()=>{
    if(!document.body.contains(tape)){ clearInterval(tapeTimer); return; }
    const t = await API.get("/trade-tape?limit=26"); renderTape(t.rows);
  }, 2500);

  /* right: generated strategies */
  const genRows = d.generated.map(g=>h("div",{style:{padding:"7px 4px",borderBottom:"1px solid rgba(43,127,255,.07)"}},
    h("div",{class:"flex between"}, h("span",{class:"chipid"}, g.id+" "), h("span",{class:"muted",style:{fontSize:"9px"}},"COPY ID")),
    h("div",{class:"tiny",style:{marginTop:"3px"}},
      "SCORE "+g.score+"  RET ", h("span",{class:"pos"},"+"+g.ret+"%")," DD "+g.dd+"%  "+(g.type||""))));
  const genStratPanel = panel("GENERATED STRATEGIES", null, s.campaign,
    h("div",{class:"scrolly",style:{maxHeight:"32vh"}}, ...genRows));

  return h("div",{class:"grid",style:{gridTemplateColumns:"300px 1fr 320px"}},
    h("div",{class:"grid",style:{gap:"16px"}}, activePanel, feedPanel),
    h("div",{class:"grid",style:{gap:"16px"}}, chartPanel, insPanel),
    h("div",{class:"grid",style:{gap:"16px"}}, tapePanel, genStratPanel));
};

function progressBar(lab, pct){
  return h("div",{style:{margin:"8px 0"}},
    h("div",{class:"flex between tiny"}, h("span",{},lab), h("span",{}, Math.round(pct)+"%")),
    h("div",{class:"meter"}, h("span",{style:{width:pct+"%"}})));
}
function insCell(k,v,cls){ return h("div",{style:{textAlign:"center"}},
  h("div",{class:"tiny"},k), h("div",{class:cls||"",style:{fontSize:"22px",color:cls?"":"var(--white)",marginTop:"4px"}},String(v))); }
