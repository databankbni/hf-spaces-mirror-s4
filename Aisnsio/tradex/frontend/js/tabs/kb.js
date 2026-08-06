/* KNOWLEDGE — search arXiv q-fin research, then codify any paper into a strategy. */
window.Tabs = window.Tabs || {};
Tabs.kb = async function(){
  const TARGETS = { pine:{label:"Pine v6"}, mt5:{label:"MT5"}, ninjatrader:{label:"NinjaTrader"} };
  const local = App.isLocal && App.isLocal();
  const state = { targets:new Set(["pine"]), results:[], query:"", start:0, hasMore:false };
  const root = h("div",{class:"grid",style:{gap:"16px"}});

  const qInput = h("input",{class:"f", placeholder:"Search research — e.g. \"momentum\", \"mean reversion\", \"pairs trading\", \"volatility timing\"…"});
  const tgtChips = h("div",{class:"chips"});
  Object.keys(TARGETS).forEach(t=>{
    const c=h("button",{class:"chip"+(state.targets.has(t)?" on":"")}, TARGETS[t].label);
    c.addEventListener("click",()=>{ state.targets.has(t)?state.targets.delete(t):state.targets.add(t); c.classList.toggle("on"); });
    tgtChips.appendChild(c);
  });
  const searchBtn=h("button",{class:"chip on",style:{cursor:"pointer"}},"🔍 SEARCH ARXIV");
  const msg=h("div",{class:"tiny",style:{minHeight:"14px"}});
  const list=h("div",{class:"grid",style:{gap:"12px"}});
  qInput.addEventListener("keydown",e=>{ if(e.key==="Enter") searchBtn.click(); });

  const PAGE = 30;
  const moreBtn=h("button",{class:"chip",style:{cursor:"pointer",display:"none"}},"↓ LOAD MORE");
  const moreWrap=h("div",{class:"flex center",style:{marginTop:"4px"}}, moreBtn);

  async function doSearch(append){
    const btn = append ? moreBtn : searchBtn;
    btn.disabled=true; const lbl=btn.textContent; btn.textContent=append?"LOADING…":"SEARCHING…";
    if(!append) msg.textContent="Searching arXiv…";
    const { data } = await API.upost("/kb/search", {query:state.query, limit:PAGE, start:state.start});
    btn.disabled=false; btn.textContent=lbl;
    if(!data || !data.ok){ msg.textContent=(data&&data.error)||"Search failed."; if(!append) list.innerHTML=""; return; }
    const batch = data.results||[];
    state.results = append ? state.results.concat(batch) : batch;
    state.start += batch.length;
    state.hasMore = !!data.hasMore;
    msg.textContent = state.results.length+" papers loaded · "+(data.source||"arXiv")+(state.hasMore?" · more available":"");
    moreBtn.style.display = state.hasMore ? "" : "none";
    renderList();
  }
  searchBtn.addEventListener("click", ()=>{ state.query=qInput.value.trim(); state.start=0; state.results=[]; list.innerHTML=""; doSearch(false); });
  moreBtn.addEventListener("click", ()=> doSearch(true));

  function renderList(){
    list.innerHTML="";
    state.results.forEach(p=>{
      const codeBox=h("div",{});
      const bmsg=h("span",{class:"tiny muted"});
      const buildBtn=h("button",{class:"chip on",style:{cursor:"pointer"}},"⚡ BUILD STRATEGY"+(local?"":"  ·  5 CR"));
      buildBtn.addEventListener("click", async ()=>{
        if(!local && !App.user){ App.go("AUTH"); return; }
        const targets=[...state.targets]; if(!targets.length){ bmsg.textContent="Pick a platform."; return; }
        buildBtn.disabled=true; const lbl=buildBtn.textContent; buildBtn.textContent="BUILDING…"; bmsg.textContent="Codifying the paper…";
        const desc="Implement a concrete, backtestable trading strategy based on this research.\nTitle: "+p.title+"\nAbstract: "+(p.summary||"");
        const { status, data } = await API.upost("/builder/generate", {mode:"text", description:desc, targets});
        buildBtn.disabled=false; buildBtn.textContent=lbl;
        if(status===401){ App.go("AUTH"); return; }
        if(status===402){ bmsg.textContent="Out of credits."; return; }
        if(!data || !data.ok){ bmsg.textContent=(data&&data.error)||"Build failed."; return; }
        const code={}; (data.codes||[]).forEach(c=>{ if(c&&c.target) code[c.target]=c.code||""; });
        bmsg.textContent="✓ Built.";
        codeBox.innerHTML=""; codeBox.appendChild(codeCard(data.spec, code));
        if(App.refreshBalance) await App.refreshBalance();
      });
      list.appendChild(panel(p.title, (p.categories||[]).join(" "),
        (p.authors||[]).slice(0,4).join(", ")+(p.published?" · "+p.published:""),
        h("div",{class:"tiny muted",style:{marginBottom:"8px",lineHeight:"1.6"}}, (p.summary||"").slice(0,320)+"…"),
        h("div",{class:"flex between center wrap",style:{gap:"8px"}},
          h("div",{class:"flex gap center"}, buildBtn, bmsg),
          p.pdf ? h("a",{class:"chip",href:p.pdf,target:"_blank",rel:"noopener",style:{textDecoration:"none"}},"READ PDF ↗") : null),
        codeBox));
    });
  }

  function codeCard(spec, code){
    const pre=h("pre",{class:"echo",style:{maxHeight:"280px",whiteSpace:"pre",overflow:"auto",marginTop:"8px"}});
    const seg=h("div",{class:"seg"});
    const built=Object.keys(TARGETS).filter(t=>typeof code[t]==="string" && code[t].length);
    let active=built[0];
    function show(t){ active=t; $$("button",seg).forEach(b=>b.classList.toggle("on",b.dataset.t===t)); pre.textContent=code[t]||""; }
    built.forEach(t=>{ const b=h("button",{"data-t":t},TARGETS[t].label); b.addEventListener("click",()=>show(t)); seg.appendChild(b); });
    const copy=h("button",{class:"chip",style:{cursor:"pointer"}},"COPY");
    copy.addEventListener("click", async()=>{ try{await navigator.clipboard.writeText(code[active]||"");App.toast("Copied");}catch(e){} });
    if(built.length) show(active);
    return h("div",{style:{marginTop:"10px",paddingTop:"10px",borderTop:"1px solid var(--panel-line)"}},
      built.length ? h("div",{class:"flex between center"}, seg, copy) : null,
      built.length ? pre : h("div",{class:"muted"},"No code."));
  }

  // ---- Build from an uploaded strategy PDF (compliant SSRN path) ----
  function pdfNode(){
    const fileIn=h("input",{type:"file",accept:".pdf,application/pdf",class:"f"});
    const buildBtn=h("button",{class:"chip on",style:{cursor:"pointer"}},"📄 EXTRACT & BUILD"+(local?"":"  ·  5 CR"));
    const pmsg=h("div",{class:"tiny muted",style:{minHeight:"14px"}});
    const codeBox=h("div",{});
    buildBtn.addEventListener("click", async ()=>{
      const f=fileIn.files && fileIn.files[0];
      if(!f){ pmsg.textContent="Choose a PDF first."; return; }
      if(!local && !App.user){ App.go("AUTH"); return; }
      const targets=[...state.targets]; if(!targets.length){ pmsg.textContent="Pick a platform above."; return; }
      buildBtn.disabled=true; const lbl=buildBtn.textContent; buildBtn.textContent="READING PDF…"; pmsg.textContent="Extracting text from the PDF…";
      let ex;
      try{
        const fd=new FormData(); fd.append("file", f);
        const headers={}; const tok=localStorage.getItem("tx_token"); if(tok) headers["Authorization"]="Bearer "+tok;
        const res=await fetch(API.base+"/api/kb/extract_pdf",{method:"POST",credentials:"include",headers,body:fd});
        ex=await res.json();
      }catch(e){ ex={ok:false,error:String(e)}; }
      if(!ex || !ex.ok){ buildBtn.disabled=false; buildBtn.textContent=lbl; pmsg.textContent=(ex&&ex.error)||"Couldn't read the PDF."; return; }
      pmsg.textContent="Read "+ex.pages+" pages · "+ex.chars+" chars. Codifying the strategy…";
      buildBtn.textContent="BUILDING…";
      const desc="Implement a concrete, backtestable trading strategy described in this research paper. Extract the exact rules — indicators, entry conditions, exit conditions, filters, position sizing and risk management — and turn them into working code. If the paper is theoretical, choose the most faithful rule-based implementation.\nTitle: "+ex.title+"\n\nPAPER TEXT:\n"+ex.text;
      const { status, data } = await API.upost("/builder/generate", {mode:"text", description:desc, targets});
      buildBtn.disabled=false; buildBtn.textContent=lbl;
      if(status===401){ App.go("AUTH"); return; }
      if(status===402){ pmsg.textContent="Out of credits."; return; }
      if(!data || !data.ok){ pmsg.textContent=(data&&data.error)||"Build failed."; return; }
      const code={}; (data.codes||[]).forEach(c=>{ if(c&&c.target) code[c.target]=c.code||""; });
      pmsg.textContent="✓ Built from “"+ex.title+"”.";
      codeBox.innerHTML=""; codeBox.appendChild(codeCard(data.spec, code));
      if(App.refreshBalance) await App.refreshBalance();
    });
    const ssrn=h("a",{class:"chip",href:"https://papers.ssrn.com/searchresults.cfm?term=trading+strategies&sort_by=downloads-desc",
      target:"_blank",rel:"noopener",style:{textDecoration:"none"}},"BROWSE SSRN ↗");
    return panel("BUILD FROM A STRATEGY PDF", "SSRN, journals, anywhere",
      "download a paper you have access to, upload the PDF, and the AI codifies its strategy — uses the platforms picked above",
      h("div",{class:"tiny muted",style:{marginBottom:"10px",lineHeight:"1.6"}},
        "1. ", ssrn, " and open a paper.  2. Download its PDF.  3. Upload it here → Extract & build."),
      h("div",{class:"field"}, fileIn),
      h("div",{class:"flex between center"}, buildBtn, pmsg),
      codeBox);
  }

  root.appendChild(panel("KNOWLEDGE BASE", "arXiv q-fin", "search trading research → codify any paper into a strategy",
    h("div",{class:"field"}, qInput),
    h("div",{class:"field"}, h("label",{class:"fl"},"TARGET PLATFORMS"), tgtChips),
    h("div",{class:"flex between center"}, searchBtn, msg)));
  root.appendChild(pdfNode());
  root.appendChild(list);
  root.appendChild(moreWrap);
  return root;
};
