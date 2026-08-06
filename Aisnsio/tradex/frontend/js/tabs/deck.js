window.Tabs = window.Tabs || {};

Tabs.deck = async function(){
  const d = await API.get("/deck");
  const v = d.vault, nc = d.neural_core, lc = d.latest_campaign, gm = d.genome, gen = d.generations;

  /* ---- LEFT: strategy vault ---- */
  const vaultRows = v.rows.map(r => h("tr", {},
    h("td", {}, h("div",{},r.symbol+" "+r.tf), h("div",{class:"tiny"}, r.sig)),
    h("td", {}, h("span",{class:"badge s"}, "S "+r.score)),
    h("td", {class:"num pos"}, fmt.pct(r.ret)),
    h("td", {class:"num neg"}, r.dd+"%"),
    h("td", {class:"num muted"}, r.win+"%"),
    h("td", {class:"num muted"}, r.trades),
  ));
  const vaultPanel = panel("STRATEGY VAULT", null, v.note,
    h("div",{class:"flex between center",style:{margin:"4px 0 12px"}},
      h("div",{}, h("div",{style:{fontSize:"40px",color:"var(--white)"}}, String(v.count)),
        h("div",{class:"tiny"},"STRATEGIES BRED")),
      h("div",{style:{textAlign:"right"}},
        h("div",{class:"tiny"},"VAULT AVG"), h("div",{class:"pos",style:{fontSize:"18px"}}, fmt.pct(v.vault_avg)),
        h("div",{class:"tiny",style:{marginTop:"6px"}},"TOP SYMBOL"), h("div",{class:"hl"}, v.top_symbol))),
    h("div",{class:"scrolly"}, h("table",{class:"mini"},
      h("thead",{}, h("tr",{}, h("th",{},"STRATEGY"),h("th",{},"SCORE"),h("th",{class:"num"},"RET"),
        h("th",{class:"num"},"DD"),h("th",{class:"num"},"WIN%"),h("th",{class:"num"},"TRADES"))),
      h("tbody",{}, ...vaultRows))));

  /* ---- LEFT: latest campaign ---- */
  const lcRows = lc.rows.map(r=>h("tr",{},
    h("td",{}, h("div",{},r.symbol+" "+r.tf), h("div",{class:"tiny"},r.type)),
    h("td",{class:"num pos"}, fmt.pct(r.ret)),
    h("td",{class:"num neg"}, r.dd+"%"),
    h("td",{class:"num muted"}, r.win+"%"),
    h("td",{class:"num hl"}, r.sharpe),
    h("td",{class:"num muted"}, r.trades)));
  const lcPanel = panel("LATEST CAMPAIGN", lc.campaign, null,
    h("div",{class:"flex gap",style:{marginBottom:"10px"}},
      stat("SURVIVORS", lc.survivors), stat("AVG RET", fmt.pct(lc.avg_ret),"pos"),
      stat("AVG DD", lc.avg_dd+"%","neg")),
    h("div",{class:"scrolly",style:{maxHeight:"220px"}}, h("table",{class:"mini"},
      h("thead",{},h("tr",{},h("th",{},"STRATEGY"),h("th",{class:"num"},"RET"),h("th",{class:"num"},"DD"),
        h("th",{class:"num"},"WIN%"),h("th",{class:"num"},"SHARPE"),h("th",{class:"num"},"TRADES"))),
      h("tbody",{}, ...lcRows))));

  /* ---- LEFT: genome synthesis ---- */
  const gmRows = gm.rows.map((r,i)=>h("div",{style:{marginBottom:"12px"}},
    h("div",{class:"flex between"}, h("span",{class:"chipid"}, String(i+1).padStart(2,"0")+"  "+r.id+"  "+r.symbol),
      h("span",{}, h("span",{class:"badge s"},"S "+r.score)," ", h("span",{class:"pos"}, fmt.pct(r.ret)))),
    h("div",{class:"tiny",style:{marginTop:"3px",whiteSpace:"nowrap",overflow:"hidden",textOverflow:"ellipsis"}},
      "SIG "+r.sig+(r.tag?"  ·  "+r.tag:""))));
  const gmPanel = panel("GENOME SYNTHESIS", null, "live · current best genome",
    h("div",{class:"flex gap"},
      h("div",{class:"helix",html:helixSVG()}),
      h("div",{style:{flex:1}}, ...gmRows,
        h("div",{class:"tiny",style:{marginTop:"6px"}},
          "BREEDING "+gm.best.id+"  "+gm.best.symbol+"  ", h("span",{class:"pos"}, fmt.pct(gm.best.ret))))));

  /* ---- CENTER: neural core ---- */
  const coreCanvas = h("canvas",{id:"coreCanvas"});
  const corePanel = panel("NEURAL", "CORE", "GENERATION",
    h("div",{class:"flex between",style:{margin:"-4px 0 4px"}},
      h("div",{class:"seg"}, h("button",{class:"on"},"NEURAL"),h("button",{},"REACTOR"),h("button",{},"MIN"))),
    h("div",{class:"core-wrap"}, coreCanvas,
      h("div",{class:"core-center"},
        h("div",{class:"big"}, String(nc.generation), h("small",{},"/"+nc.max_gen)),
        h("div",{class:"lab"},"GENERATION"),
        h("div",{class:"tribe"}, nc.tribe),
        h("div",{class:"task"}, nc.task))),
    h("div",{class:"core-stats"},
      coreStat("TASKS", nc.tasks_done+" / "+nc.tasks_total),
      coreStat("SURVIVORS", nc.survivors+" / "+nc.pop),
      coreStat("TOP FITNESS", nc.top_fitness,"c"),
      coreStat("LAST SCORE", nc.last_score,"g"),
      coreStat("VAULTED", nc.vaulted),
      coreStat("ELAPSED", nc.elapsed)),
    h("div",{class:"flex gap wrap",style:{marginTop:"12px",justifyContent:"center"}},
      h("span",{class:"tiny"},"POWER"),
      h("div",{class:"seg"},h("button",{},"ECO"),h("button",{},"MEDIUM"),h("button",{class:"on"},"HIGH"),h("button",{},"EXTREME")),
      h("span",{class:"tiny"},"SMART"),
      h("div",{class:"seg"},h("button",{class:nc.smart_mode?"on":""},"ON"),h("button",{class:nc.smart_mode?"":"on"},"OFF")),
      h("span",{class:"tiny"},"HISTORY"),
      h("div",{class:"seg"},h("button",{class:"on"},"FOCUSED ~3Y"),h("button",{},"DEEP ~6Y"))));

  /* ---- RIGHT: generations chart ---- */
  const genCanvas = h("canvas",{class:"chart",style:{height:"210px"}});
  const genPanel = panel("CAMPAIGN GENERATIONS", null, "live · all survivors",
    h("div",{class:"tiny",style:{marginBottom:"6px"}},"GEN "+gen.gen+" · "+gen.survivors+" survivors"),
    h("div",{style:{height:"210px"}}, genCanvas));

  /* ---- RIGHT: portfolios ---- */
  const pf = d.portfolios;
  const pfPanel = panel("PORTFOLIOS", null, pf.length+" saved",
    h("div",{class:"chips",style:{marginBottom:"10px"}},
      ...pf.map((p,i)=>h("div",{class:"chip"+(i===0?" on":"")}, p.id+" · "+p.bots))),
    h("div",{class:"formgrid",style:{gridTemplateColumns:"1fr 1fr",gap:"8px"}},
      kv("CORR", pf[0].corr), kv("STRATEGIES", pf[0].bots),
      kv("AVG RET", fmt.pct(pf[0].ret),"pos"), kv("MAX EXPOSURE","1%")));

  /* ---- RIGHT: live feed ---- */
  const feed = h("div",{class:"log"});
  const feedPanel = panel("LIVE ENGINE FEED", null, "live", feed);
  App.logBuffer.slice(-24).forEach(l=>appendLog(feed,l));
  App.onLog(l=>appendLog(feed,l));

  /* animate core + draw chart */
  requestAnimationFrame(function loop(t){
    if(!document.body.contains(coreCanvas)) return;
    Charts.core(coreCanvas, nc.particles, t);
    requestAnimationFrame(loop);
  });
  setTimeout(()=>Charts.lines(genCanvas, gen.series), 30);

  return h("div",{},
    h("div",{class:"grid deck-grid"},
      h("div",{class:"grid",style:{gap:"16px"}}, vaultPanel, lcPanel, gmPanel),
      h("div",{class:"grid",style:{gap:"16px"}}, corePanel),
      h("div",{class:"grid",style:{gap:"16px"}}, genPanel, pfPanel, feedPanel)));
};

/* helpers reused across tabs */
function stat(k,v,cls){ return h("div",{class:"stat",style:{flex:1}},
  h("div",{class:"k"},k), h("div",{class:"v "+(cls==="pos"?"g":""),style:{fontSize:"22px"}},String(v))); }
function coreStat(k,v,cls){ return h("div",{}, h("div",{class:"k"},k),
  h("div",{class:"v "+(cls||"")}, String(v))); }
function kv(k,v,cls){ return h("div",{}, h("div",{class:"tiny"},k),
  h("div",{class:cls||"",style:{fontSize:"14px",color: cls?"":"var(--white)",marginTop:"2px"}}, String(v))); }

function appendLog(box, line){
  const cls = /Gen \d+:/.test(line) ? "h" : (/GEN_STATS/.test(line) ? "g" : "");
  const el = h("div",{class:cls}, line);
  box.appendChild(el);
  if(box.children.length>60) box.removeChild(box.firstChild);
  box.scrollTop = box.scrollHeight;
}

function helixSVG(){
  let dots="";
  for(let i=0;i<26;i++){
    const y=i*11+4;
    const x1=45+38*Math.sin(i*0.55);
    const x2=45-38*Math.sin(i*0.55);
    const o=(Math.cos(i*0.55)+1)/2;
    dots+=`<circle cx="${x1}" cy="${y}" r="3" fill="#00e5ff" opacity="${0.35+0.6*o}"/>`;
    dots+=`<circle cx="${x2}" cy="${y}" r="3" fill="#2b7fff" opacity="${0.35+0.6*(1-o)}"/>`;
    if(i%2===0) dots+=`<line x1="${x1}" y1="${y}" x2="${x2}" y2="${y}" stroke="rgba(125,211,252,.25)" stroke-width="1"/>`;
  }
  return `<svg viewBox="0 0 90 290" width="90" height="290">${dots}</svg>`;
}
