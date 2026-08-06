window.Tabs = window.Tabs || {};

Tabs.fxfull = async function(){
  // FX FULL: full currency cross-matrix heat grid + strength meters.
  // Derived client-side; a real engine can back this via /api/fx later.
  const cur = ["USD","EUR","GBP","JPY","AUD","NZD","CAD","CHF"];
  function seeded(a,b){ // stable pseudo value per pair
    let s = 0; const str=a+b; for(let i=0;i<str.length;i++) s=(s*31+str.charCodeAt(i))%1000;
    return (s/1000)*2-1;
  }
  // strength = avg of pair moves
  const strength = {};
  cur.forEach(a=>{ let sum=0; cur.forEach(b=>{ if(a!==b) sum+=seeded(a,b); }); strength[a]=sum/(cur.length-1); });
  const sorted = [...cur].sort((a,b)=>strength[b]-strength[a]);

  // matrix
  const head = h("tr",{}, h("th",{},""), ...cur.map(c=>h("th",{class:"num"},c)));
  const rows = cur.map(a=>h("tr",{}, h("td",{class:"hl"},a),
    ...cur.map(b=>{
      if(a===b) return h("td",{class:"num muted"},"·");
      const v = seeded(a,b)*1.3;
      const g = v>0;
      const alpha = Math.min(Math.abs(v)/1.3,1);
      const bg = g ? `rgba(34,227,155,${0.08+0.28*alpha})` : `rgba(255,84,112,${0.08+0.28*alpha})`;
      return h("td",{class:"num",style:{background:bg,color:g?"var(--green)":"var(--red)"}},
        (g?"+":"")+(v*100).toFixed(2)+"%");
    })));
  const matrixPanel = panel("FX MATRIX", null, "24h cross performance heat grid",
    h("table",{}, h("thead",{}, head), h("tbody",{}, ...rows)));

  // strength meters
  const strengthPanel = panel("CURRENCY STRENGTH", null, "relative, session-to-date",
    ...sorted.map(c=>{
      const v = strength[c]; const pct = (v+1)/2*100;
      const col = v>0?"var(--green)":"var(--red)";
      return h("div",{class:"barrow"},
        h("span",{class:"lab",style:{width:"60px"}}, c),
        h("span",{class:"track"}, h("span",{style:{width:pct+"%",background:col,boxShadow:"0 0 8px "+col}})),
        h("span",{class:"val"}, (v>0?"+":"")+(v*100).toFixed(1)));
    }));

  // instrument watchlist
  const instruments = [
    [".USTECHCash",22384.5,0.88],[".US30Cash",41190.0,-0.32],[".US500Cash",5822.4,0.41],
    ["XAUUSD",2418.7,1.12],["EURUSD",1.0894,-0.18],["GBPUSD",1.2971,0.23],
    ["USDJPY",157.82,0.44],["NZDUSD",0.6012,-0.51],["USDCHF",0.8842,0.15],[".DE40Cash",18455.0,0.62]];
  const watchPanel = panel("INSTRUMENTS", null, "live watchlist",
    h("table",{}, h("thead",{}, h("tr",{}, h("th",{},"SYMBOL"),h("th",{class:"num"},"PRICE"),
      h("th",{class:"num"},"CHG"),h("th",{class:"num"},"SPARK"))),
      h("tbody",{}, ...instruments.map(([s,p,c])=>{
        const spark = h("canvas",{width:80,height:22,style:{width:"80px",height:"22px"}});
        setTimeout(()=>{ const pts=[]; let v=0; for(let i=0;i<24;i++){v+=(seeded(s,String(i)));pts.push(v);} Charts.area(spark,pts,c>0?"#22e39b":"#ff5470"); },30);
        return h("tr",{}, h("td",{class:"hl"},s), h("td",{class:"num"},p),
          h("td",{class:"num "+(c>0?"pos":"neg")}, (c>0?"+":"")+c+"%"),
          h("td",{class:"num"}, spark));
      }))));

  return h("div",{},
    h("div",{class:"flex between center",style:{marginBottom:"14px"}},
      h("div",{class:"panel-title"},"FX ", h("span",{class:"accent"},"FULL"), h("small",{},"full market grid")),
      h("div",{class:"seg"}, h("button",{class:"on"},"24H"),h("button",{},"1W"),h("button",{},"1M"))),
    h("div",{class:"grid",style:{gridTemplateColumns:"1fr 320px",gap:"16px",alignItems:"start"}},
      matrixPanel,
      h("div",{class:"grid",style:{gap:"16px"}}, strengthPanel, watchPanel)));
};
