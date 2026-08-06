window.Tabs = window.Tabs || {};

Tabs.map = async function(){
  const d = await API.get("/map");
  const canvas = h("canvas",{id:"mapCanvas"});
  const legend = h("div",{class:"map-legend"},
    h("div",{class:"tiny",style:{marginBottom:"6px"}},"ARCHETYPES · "+d.clusters.length),
    ...d.clusters.map(c=>h("div",{class:"row"},
      h("i",{style:{background:c.color,boxShadow:"0 0 8px "+c.color}}),
      h("span",{}, c.name), h("b",{}, c.count))));

  const wrap = h("div",{style:{position:"relative"}}, canvas, legend,
    h("div",{class:"tiny",style:{position:"absolute",right:"20px",bottom:"20px"}},
      "SCROLL = ZOOM · DRAG = PAN · CLICK CLUSTER = INSPECT"));

  function draw(){
    const ctx = canvas.getContext("2d");
    const dpr = window.devicePixelRatio||1;
    const W = canvas.clientWidth, H = canvas.clientHeight;
    canvas.width=W*dpr; canvas.height=H*dpr; ctx.setTransform(dpr,0,0,dpr,0,0);
    ctx.clearRect(0,0,W,H);
    // faint grid
    ctx.strokeStyle="rgba(43,127,255,.05)"; ctx.lineWidth=1;
    for(let x=0;x<W;x+=44){ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,H);ctx.stroke();}
    for(let y=0;y<H;y+=44){ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(W,y);ctx.stroke();}
    d.clusters.forEach(c=>{
      // connective lines to centre
      c.points.forEach(p=>{
        ctx.beginPath(); ctx.moveTo(c.cx*W, c.cy*H); ctx.lineTo(p.x*W, p.y*H);
        ctx.strokeStyle=c.color; ctx.globalAlpha=.06; ctx.stroke();
      });
      ctx.globalAlpha=1;
      c.points.forEach(p=>{
        ctx.beginPath(); ctx.arc(p.x*W, p.y*H, 2+p.s*3, 0, 6.283);
        ctx.fillStyle=c.color; ctx.globalAlpha=.35+.6*p.s;
        ctx.shadowColor=c.color; ctx.shadowBlur=8; ctx.fill();
      });
      ctx.globalAlpha=1; ctx.shadowBlur=0;
      // label
      ctx.fillStyle="#cfe6ff"; ctx.font="11px monospace"; ctx.textAlign="center";
      ctx.fillText(c.name, c.cx*W, c.cy*H-c.count*0 -60);
      ctx.fillStyle="#5f7ea6"; ctx.fillText(String(c.count), c.cx*W, c.cy*H-48);
    });
  }
  setTimeout(draw, 30);
  window.addEventListener("resize", draw);

  const controls = h("div",{class:"flex gap center",style:{justifyContent:"center",marginBottom:"14px"}},
    h("span",{class:"tiny"},"VIEW"),
    sel(["ALL SYMBOLS",".USTECHCash","XAUUSD","NZDUSD"],"ALL SYMBOLS"),
    sel(["ALL TIMEFRAMES","H1","H4","M15"],"ALL TIMEFRAMES"),
    h("span",{class:"hl"}, d.total+" STRATEGIES"));

  return h("div",{}, controls, wrap);
};
