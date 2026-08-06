/* DISCOVER — search strategy videos, multi-select, build them all, combine into one. */
window.Tabs = window.Tabs || {};
Tabs.discover = async function(){
  const TARGETS = { pine:{label:"Pine v6", ext:".pine"}, mt5:{label:"MT5", ext:".mq5"}, ninjatrader:{label:"NinjaTrader", ext:".cs"} };
  const local = App.isLocal && App.isLocal();
  const state = { platform:"youtube", results:[], selected:new Set(), targets:new Set(["pine"]), built:[] };

  const root = h("div",{class:"grid", style:{gap:"16px"}});
  const qInput = h("input",{class:"f", placeholder:"Search a strategy — e.g. \"RSI divergence scalping\", \"opening range breakout\"…"});
  const platSeg = h("div",{class:"seg"});
  ["youtube","instagram"].forEach(p=>{
    const b=h("button",{"data-p":p}, p==="youtube"?"YouTube":"Instagram");
    if(p===state.platform) b.classList.add("on");
    b.addEventListener("click",()=>{ state.platform=p; $$("button",platSeg).forEach(x=>x.classList.toggle("on",x.dataset.p===p)); });
    platSeg.appendChild(b);
  });
  const tgtChips = h("div",{class:"chips"});
  Object.keys(TARGETS).forEach(t=>{
    const c=h("button",{class:"chip"+(state.targets.has(t)?" on":"")}, TARGETS[t].label);
    c.addEventListener("click",()=>{ state.targets.has(t)?state.targets.delete(t):state.targets.add(t); c.classList.toggle("on"); });
    tgtChips.appendChild(c);
  });
  const searchBtn = h("button",{class:"chip on", style:{cursor:"pointer"}}, "🔍 SEARCH");
  const searchMsg = h("div",{class:"tiny", style:{minHeight:"14px"}});
  const resultsBox = h("div",{});
  const outBox = h("div",{class:"grid", style:{gap:"16px"}});
  qInput.addEventListener("keydown", e=>{ if(e.key==="Enter") searchBtn.click(); });

  searchBtn.addEventListener("click", async ()=>{
    const q=qInput.value.trim();
    if(!q){ searchMsg.textContent="Enter a search first."; return; }
    if(!local && !App.user){ App.go("AUTH"); return; }
    searchBtn.disabled=true; const lbl=searchBtn.textContent; searchBtn.textContent="SEARCHING…"; searchMsg.textContent="Searching…";
    const { data } = await API.upost("/builder/search", {query:q, platform:state.platform, limit:10});
    searchBtn.disabled=false; searchBtn.textContent=lbl;
    if(!data.ok){ searchMsg.textContent=(data.error||"Search failed.")+(data.hint?"  "+data.hint:""); resultsBox.innerHTML=""; return; }
    searchMsg.textContent = data.note ? data.note : ((data.results||[]).length+" results.");
    state.results=data.results||[]; state.selected.clear();
    renderResults();
  });

  function fmtDur(d){ if(!d) return ""; if(typeof d==="string") return d; const m=Math.floor(d/60), s=Math.round(d%60); return m+":"+String(s).padStart(2,"0"); }

  function renderResults(){
    resultsBox.innerHTML="";
    if(!state.results.length) return;
    const selCount=h("span",{class:"tiny muted"}, "0 selected");
    const rows = state.results.map(v=>{
      const cb=h("input",{type:"checkbox"});
      cb.addEventListener("change",()=>{ cb.checked?state.selected.add(v.url):state.selected.delete(v.url); selCount.textContent=state.selected.size+" selected"; });
      return h("label",{class:"field", style:{display:"flex",gap:"10px",alignItems:"center",cursor:"pointer"}},
        cb, h("div",{style:{flex:"1"}},
          h("div",{}, v.title),
          h("div",{class:"tiny muted"}, [v.channel, fmtDur(v.duration)].filter(Boolean).join(" · "))));
    });
    const buildBtn=h("button",{class:"chip on", style:{cursor:"pointer"}}, "⚡ BUILD SELECTED"+(local?"":"  ·  10 CR ea"));
    const combineBtn=h("button",{class:"chip warn", style:{cursor:"pointer"}}, "🧬 COMBINE INTO ONE"+(local?"":"  ·  8 CR"));
    buildBtn.addEventListener("click", ()=>buildSelected());
    combineBtn.addEventListener("click", ()=>combineBuilt());
    resultsBox.appendChild(panel("RESULTS", null, "pick the strategies to build",
      ...rows,
      h("div",{class:"flex between center wrap", style:{gap:"8px",marginTop:"10px"}}, selCount, h("div",{class:"flex gap"}, buildBtn, combineBtn))));
  }

  async function buildSelected(){
    const urls=[...state.selected];
    if(!urls.length){ App.toast("Select at least one video."); return; }
    const targets=[...state.targets]; if(!targets.length){ App.toast("Pick a platform."); return; }
    state.built=[]; state.paused=false; state.stopping=false; outBox.innerHTML="";
    // swarm controls: pause between videos / stop the batch
    const pauseBtn=h("button",{class:"chip",style:{cursor:"pointer"}}, "‖ PAUSE");
    const stopBtn=h("button",{class:"chip warn",style:{cursor:"pointer"}}, "■ STOP");
    pauseBtn.addEventListener("click",()=>{ state.paused=!state.paused; pauseBtn.textContent=state.paused?"▸ RESUME":"‖ PAUSE"; });
    stopBtn.addEventListener("click",()=>{ state.stopping=true; });
    const ctl=h("div",{class:"flex gap center",style:{marginBottom:"10px"}}, h("span",{class:"tiny muted"},"SWARM"), pauseBtn, stopBtn);
    outBox.appendChild(ctl);
    const sleep=ms=>new Promise(r=>setTimeout(r,ms));
    for(let i=0;i<urls.length;i++){
      if(state.stopping) break;
      while(state.paused && !state.stopping){ await sleep(300); }   // hold here while paused
      if(state.stopping) break;
      const v = state.results.find(r=>r.url===urls[i]) || {url:urls[i], title:urls[i]};
      const status=h("div",{class:"tiny"}, "Building "+(i+1)+"/"+urls.length+" — "+v.title+"…");
      outBox.appendChild(status);
      const { status:st, data } = await API.upost("/builder/generate", {mode:"link", url:urls[i], targets});
      if(st===401){ App.go("AUTH"); return; }
      if(st===402){ status.textContent = v.title+": out of credits."; continue; }
      if(!data.ok){ status.textContent = v.title+": "+(data.error||"failed"); continue; }
      const code={}; (data.codes||[]).forEach(c=>{ if(c&&c.target) code[c.target]=c.code||""; });
      state.built.push({title:v.title, spec:data.spec, code});
      status.remove();
      outBox.appendChild(builtCard(v.title, data.spec, code));
    }
    ctl.remove();
    if(App.refreshBalance) await App.refreshBalance();
    App.toast(state.stopping ? ("■ Stopped — built "+state.built.length) : ("Built "+state.built.length+" strategies. Hit COMBINE to merge them."));
  }

  async function combineBuilt(){
    if(state.built.length<2){ App.toast("Build at least 2 first, then combine."); return; }
    const targets=[...state.targets];
    App.toast("Combining "+state.built.length+" strategies…");
    const { status:st, data } = await API.upost("/builder/combine", {specs:state.built.map(b=>b.spec), targets});
    if(st===401){ App.go("AUTH"); return; }
    if(st===402){ App.toast("Out of credits."); return; }
    if(!data.ok){ App.toast(data.error||"Combine failed."); return; }
    const code={}; (data.codes||[]).forEach(c=>{ if(c&&c.target) code[c.target]=c.code||""; });
    outBox.insertBefore(builtCard("★ SUPER STRATEGY (combined)", data.spec, code), outBox.firstChild);
    if(App.refreshBalance) await App.refreshBalance();
    App.toast("Combined strategy created.");
  }

  function builtCard(title, spec, code){
    const pre=h("pre",{class:"echo", style:{maxHeight:"300px",whiteSpace:"pre",overflow:"auto"}});
    const seg=h("div",{class:"seg"});
    const built=Object.keys(TARGETS).filter(t=>typeof code[t]==="string" && code[t].length);
    let active=built[0];
    function show(t){ active=t; $$("button",seg).forEach(b=>b.classList.toggle("on",b.dataset.t===t)); pre.textContent=code[t]||""; }
    built.forEach(t=>{ const b=h("button",{"data-t":t},TARGETS[t].label); b.addEventListener("click",()=>show(t)); seg.appendChild(b); });
    const copy=h("button",{class:"chip",style:{cursor:"pointer"}},"COPY");
    copy.addEventListener("click", async()=>{ try{await navigator.clipboard.writeText(code[active]||"");App.toast("Copied");}catch(e){} });
    if(built.length) show(active);
    return panel(title, null, (spec&&spec.name)||"",
      spec&&spec.summary ? h("div",{class:"tiny muted",style:{marginBottom:"8px"}}, spec.summary.slice(0,180)) : null,
      built.length ? h("div",{class:"flex between center",style:{marginBottom:"8px"}}, seg, copy) : null,
      built.length ? pre : h("div",{class:"muted"},"No code."));
  }

  root.appendChild(panel("DISCOVER · SWARM", null, "search videos → build many → combine into one",
    h("div",{class:"field"}, h("label",{class:"fl"},"PLATFORM"), platSeg),
    h("div",{class:"field"}, qInput),
    h("div",{class:"field"}, h("label",{class:"fl"},"TARGET PLATFORMS"), tgtChips),
    h("div",{class:"flex between center"}, searchBtn, searchMsg)));
  root.appendChild(resultsBox);
  root.appendChild(outBox);
  return root;
};
