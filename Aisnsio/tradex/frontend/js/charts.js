/* Lightweight canvas charts — no external libs. Blue neon styling. */
const Charts = {
  /* multi-line survivor curves */
  lines(canvas, series, opts={}){
    const ctx = canvas.getContext("2d");
    const dpr = window.devicePixelRatio || 1;
    const W = canvas.clientWidth, H = canvas.clientHeight;
    canvas.width = W*dpr; canvas.height = H*dpr; ctx.scale(dpr,dpr);
    ctx.clearRect(0,0,W,H);
    if(!series || !series.length) return;
    let min=Infinity, max=-Infinity, len=0;
    series.forEach(s=>{ len=Math.max(len,s.pts.length);
      s.pts.forEach(v=>{ if(v<min)min=v; if(v>max)max=v; }); });
    const pad = 6, rng = (max-min)||1;
    const X = i => pad + (i/(len-1))*(W-2*pad);
    const Y = v => H-pad - ((v-min)/rng)*(H-2*pad);
    // glow lines
    series.forEach(s=>{
      ctx.beginPath();
      s.pts.forEach((v,i)=>{ const x=X(i),y=Y(v); i?ctx.lineTo(x,y):ctx.moveTo(x,y); });
      ctx.strokeStyle = s.color; ctx.globalAlpha = opts.alpha||.8;
      ctx.lineWidth = opts.lw||1.3; ctx.shadowColor = s.color; ctx.shadowBlur = 6;
      ctx.stroke();
    });
    ctx.globalAlpha=1; ctx.shadowBlur=0;
    // right edge highlight
    ctx.fillStyle="rgba(0,229,255,.9)";
    ctx.fillRect(W-pad-2, pad, 2, H-2*pad);
  },

  /* single equity curve, filled */
  area(canvas, pts, color="#00e5ff"){
    const ctx = canvas.getContext("2d");
    const dpr = window.devicePixelRatio||1;
    const W=canvas.clientWidth,H=canvas.clientHeight;
    canvas.width=W*dpr;canvas.height=H*dpr;ctx.scale(dpr,dpr);
    ctx.clearRect(0,0,W,H);
    if(!pts||!pts.length) return;
    const min=Math.min(...pts), max=Math.max(...pts), rng=(max-min)||1, pad=6;
    const X=i=>pad+(i/(pts.length-1))*(W-2*pad);
    const Y=v=>H-pad-((v-min)/rng)*(H-2*pad);
    const grad=ctx.createLinearGradient(0,0,0,H);
    grad.addColorStop(0,"rgba(0,229,255,.28)");grad.addColorStop(1,"rgba(0,229,255,0)");
    ctx.beginPath();ctx.moveTo(X(0),H-pad);
    pts.forEach((v,i)=>ctx.lineTo(X(i),Y(v)));
    ctx.lineTo(X(pts.length-1),H-pad);ctx.closePath();ctx.fillStyle=grad;ctx.fill();
    ctx.beginPath();pts.forEach((v,i)=>{const x=X(i),y=Y(v);i?ctx.lineTo(x,y):ctx.moveTo(x,y);});
    ctx.strokeStyle=color;ctx.lineWidth=1.6;ctx.shadowColor=color;ctx.shadowBlur=8;ctx.stroke();
  },

  /* neural core: rotating particle field + arcs */
  core(canvas, particles, t){
    const ctx=canvas.getContext("2d");
    const dpr=window.devicePixelRatio||1;
    const W=canvas.clientWidth,H=canvas.clientHeight;
    canvas.width=W*dpr;canvas.height=H*dpr;ctx.scale(dpr,dpr);
    ctx.clearRect(0,0,W,H);
    const cx=W/2, cy=H*0.44, R=Math.min(W,H)*0.42;
    // outer arcs
    for(let k=0;k<3;k++){
      ctx.beginPath();
      const a0=t*0.0004*(k+1), span=Math.PI*(1.2-0.2*k);
      ctx.arc(cx,cy,R*(1-0.06*k),a0,a0+span);
      ctx.strokeStyle=k===0?"#00e5ff":"#2b7fff";
      ctx.globalAlpha=0.5-0.12*k;ctx.lineWidth=k===0?2.4:1.2;
      ctx.shadowColor="#00e5ff";ctx.shadowBlur=10;ctx.stroke();
    }
    ctx.globalAlpha=1;ctx.shadowBlur=0;
    // particles
    (particles||[]).forEach((p,i)=>{
      const ang=t*0.00025 + i*0.13;
      const px=cx+(p.x-0.5)*W*0.9*Math.cos(ang*0.2+1)+(p.x-0.5)*10;
      const py=cy+(p.y-0.5)*H*0.8;
      const x=cx+(p.x-0.5)*W*0.86, y=cy+(p.y-0.5)*H*0.78;
      const r=(p.s||0.6)*2.6;
      if(p.ring){ ctx.beginPath();ctx.arc(x,y,r+4,0,6.283);
        ctx.strokeStyle="rgba(125,211,252,.5)";ctx.lineWidth=1;ctx.stroke(); }
      ctx.beginPath();ctx.arc(x,y,r,0,6.283);
      ctx.fillStyle="#00e5ff";ctx.globalAlpha=0.4+0.6*p.s;
      ctx.shadowColor="#00e5ff";ctx.shadowBlur=8;ctx.fill();
    });
    ctx.globalAlpha=1;ctx.shadowBlur=0;
  },
};
