/* OPTIMIZER — optimize your strategy on TradingView via the browser extension,
 * then close the loop with AI (results → improved strategy → re-optimize). */
window.Tabs = window.Tabs || {};
Tabs.optimizer = async function(){
  const TARGETS = { pine:{label:"Pine v6"}, mt5:{label:"MT5"}, ninjatrader:{label:"NinjaTrader"} };
  const GOALS = [
    { v:"winrate",  label:"Higher win rate" },
    { v:"profit",   label:"More net profit / return" },
    { v:"drawdown", label:"Lower max drawdown" },
    { v:"risk",     label:"Better risk-adjusted (Sharpe / PF)" },
    { v:"balance",  label:"Grow the balance steadily" },
  ];
  const local = App.isLocal && App.isLocal();
  const root = h("div",{class:"grid",style:{gap:"16px"}});
  const state = { target:"pine", versions:[], vidx:0, extInstalled:false };

  // ============ ① extension detection ============
  const extCard = h("div",{});
  let extResolved = false;
  window.addEventListener("message",(e)=>{
    if(e.source===window && e.data && e.data.__tradex==="present"){
      state.extInstalled = true; extResolved = true; renderExt();
    }
  });
  function renderExt(){
    extCard.innerHTML="";
    if(state.extInstalled){
      extCard.appendChild(panel("① BROWSER EXTENSION", "installed ✓",
        "the TradeX Optimizer runs the parameter sweep inside your own TradingView session",
        h("div",{class:"tiny",style:{color:"var(--good,#3ddc84)",fontWeight:"600"}},
          "✅ Detected and active — you're ready to optimize.")));
    } else {
      const dl=h("a",{class:"chip on",href:"/downloads/tradex-tv-optimizer.zip",download:"tradex-tv-optimizer.zip",
        style:{textDecoration:"none"}},"⬇ DOWNLOAD EXTENSION");
      extCard.appendChild(panel("① BROWSER EXTENSION", "install once",
        "it drives TradingView's Strategy Tester for you — in your own logged-in session, and it never sees your password",
        h("div",{style:{marginBottom:"10px"}}, dl),
        h("ol",{class:"tiny",style:{lineHeight:"2",margin:"0",paddingLeft:"18px"}},
          h("li",{}, "Unzip the download"),
          h("li",{}, "Open ", h("b",{},"chrome://extensions"), " and turn on ", h("b",{},"Developer mode"), " (top-right)"),
          h("li",{}, "Click ", h("b",{},"Load unpacked"), " and select the unzipped folder"),
          h("li",{}, "Reload this page — this card turns green")),
        h("div",{class:"tiny muted",style:{marginTop:"8px"}},"Chrome, Edge or Brave.")));
    }
  }
  renderExt();
  try{ window.postMessage({__tradex:"ping"},"*"); }catch(e){}
  setTimeout(()=>{ if(!extResolved) renderExt(); }, 900);

  // ============ ② strategy source ============
  const seg = h("div",{class:"seg"});
  Object.keys(TARGETS).forEach(t=>{
    const b=h("button",{"data-t":t, class:(t===state.target?"on":"")}, TARGETS[t].label);
    b.addEventListener("click", ()=>{ state.target=t; $$("button",seg).forEach(x=>x.classList.toggle("on",x.dataset.t===t)); loadFromBuild(true); });
    seg.appendChild(b);
  });
  const codeArea = h("textarea",{class:"f", rows:"12", spellcheck:"false",
    style:{fontFamily:"ui-monospace,monospace", fontSize:"12px", whiteSpace:"pre"},
    placeholder:"Paste your strategy code here — or build one in the AI STRATEGY BUILDER and hit “Load last built strategy”."});
  const verSel = h("select",{class:"chip",style:{cursor:"pointer",display:"none"}});
  verSel.addEventListener("change", ()=>{ state.vidx=parseInt(verSel.value,10)||0; codeArea.value=state.versions[state.vidx]||""; });
  function fillVersions(){
    verSel.innerHTML="";
    if(state.versions.length>1){
      state.versions.forEach((_,i)=> verSel.appendChild(h("option",{value:String(i)}, "V1."+i)));
      verSel.value=String(state.vidx); verSel.style.display="";
    } else verSel.style.display="none";
  }
  function pushVersion(code){
    state.versions.push(code); state.vidx=state.versions.length-1;
    codeArea.value=code; fillVersions();
  }
  function loadFromBuild(silent){
    const lb = window.App && App.lastBuild;
    const code = lb && lb.code && lb.code[state.target];
    if(code){ state.versions=[code]; state.vidx=0; codeArea.value=code; fillVersions(); if(!silent) App.toast("Loaded from last build"); }
    else if(!silent) App.toast("No "+TARGETS[state.target].label+" build found — build one in the BUILDER tab");
  }

  const loadBtn = h("button",{class:"chip",style:{cursor:"pointer"}},"↺ LOAD LAST BUILT STRATEGY");
  loadBtn.addEventListener("click", ()=> loadFromBuild(false));
  const toBuilder = h("button",{class:"chip",style:{cursor:"pointer"}},"→ OPEN BUILDER");
  toBuilder.addEventListener("click", ()=> App.go("BUILDER"));

  // ============ send to TradingView ============
  const sendMsg = h("div",{class:"tiny muted",style:{marginTop:"8px",minHeight:"14px"}});
  let extAcked=false;
  window.addEventListener("message",(e)=>{
    if(e.source===window && e.data && e.data.__tradex==="ack"){ extAcked=true;
      // The old wording implied the sweep could start straight away. It cannot:
      // the extension optimises a strategy that is ALREADY on the chart, and
      // TradingView's Pine editor cannot be scripted reliably, so the paste is
      // manual. Skipping that step is what makes the extension look broken.
      sendMsg.innerHTML =
        "✅ Sent to the extension — code is on your clipboard too.<br>" +
        "<b>On the TradingView tab, before the sweep will find anything:</b><br>" +
        "1. Open <b>Pine Editor</b> (bottom panel) → paste → <b>Add to chart</b><br>" +
        "2. Open the <b>Strategy Tester</b> tab and pick your symbol and timeframe<br>" +
        "3. <i>Then</i> click the TradeX Optimizer icon — it should say “strategy detected”<br>" +
        "<span style=\"opacity:.75\">If it says no strategy is detected, the script is not on " +
        "the chart yet — step 1 is the one people miss.</span>"; }
  });
  const stepsNote = h("div",{class:"tiny muted", style:{marginTop:"8px", lineHeight:"1.8"}},
    "The extension optimises a strategy that is already on your chart — TradingView's "
    + "Pine editor cannot be driven reliably by a script, so pasting and adding it is "
    + "a manual step. Sending hands the code to the extension and puts it on your "
    + "clipboard; you paste it into Pine Editor and Add to chart, then run the sweep.");

  const sendBtn = h("button",{class:"chip",style:{cursor:"pointer",fontWeight:"700",
    background:"linear-gradient(90deg,#2962ff,#00b8d9)",color:"#fff",border:"none",padding:"10px 16px"}},
    "⚡ SEND TO TRADINGVIEW");
  // mounted next to the button so the constraint is read before clicking
  sendBtn.addEventListener("click", async ()=>{
    const code = codeArea.value.trim();
    if(!code){ sendMsg.textContent="Paste or load a strategy first."; return; }
    try{ await navigator.clipboard.writeText(code); }catch(e){}
    try{ window.postMessage({__tradex:"optimize", code, target:state.target, name:"TradeX strategy"}, "*"); }catch(e){}
    window.open("https://www.tradingview.com/chart/","_blank","noopener");
    if(!extAcked){
      sendMsg.innerHTML = state.target==="pine"
        ? "Code copied. In TradingView: <b>Pine Editor</b> → paste → <b>Add to chart</b> → open the extension to sweep. (Install it above if you haven't.)"
        : "Opened TradingView. Note: the sweep runs on <b>Pine</b> strategies — switch the tab above to Pine v6 for the extension flow.";
    }
  });

  const stratPanel = panel("② YOUR STRATEGY", null,
    "load what you built, or paste any strategy, then send it to TradingView",
    h("div",{class:"flex between center wrap",style:{gap:"8px",marginBottom:"10px"}},
      seg, h("div",{class:"flex gap center"}, h("span",{class:"tiny muted"},"VERSION"), verSel, loadBtn, toBuilder)),
    h("div",{class:"field"}, codeArea),
    h("div",{class:"flex between center wrap",style:{gap:"8px"}}, sendBtn, sendMsg),
    stepsNote);

  // ============ ③ how it works ============
  const stepsPanel = panel("③ RUN THE SWEEP ON TRADINGVIEW", null,
    "the extension does this inside your own session",
    h("ol",{class:"tiny",style:{lineHeight:"2",margin:"0",paddingLeft:"18px"}},
      h("li",{}, "Paste the Pine into TradingView's ", h("b",{},"Pine Editor"), " → ", h("b",{},"Add to chart")),
      h("li",{}, "Open the ", h("b",{},"Strategy Tester"), " panel and pick your symbol + timeframe"),
      h("li",{}, "Click the ", h("b",{},"TradeX Optimizer"), " icon → ", h("b",{},"Auto-detect inputs")),
      h("li",{}, "Pick what to optimize for (net profit / win rate / drawdown / profit factor) → ", h("b",{},"Start")),
      h("li",{}, "It sweeps every combination, shows the best live, and leaves your chart on the winner")));

  // ============ ④ AI improve loop ============
  const goalSel = h("select",{class:"chip",style:{cursor:"pointer"}});
  GOALS.forEach(g=> goalSel.appendChild(h("option",{value:g.v}, g.label)));
  const fileIn = h("input",{type:"file", accept:"image/*,.csv,.html,.htm,.txt", class:"f"});
  const fileHint = h("div",{class:"tiny muted",style:{margin:"2px 0 8px"}},
    "📸 Can't copy the numbers? Screenshot the Strategy Tester and drop it here — the AI reads the stats from the image. CSV/HTML report files work too.");
  const resArea = h("textarea",{class:"f", rows:"3",
    placeholder:"…or paste the results as text (optional if you uploaded a screenshot/file):\nNet profit: +12.4%  ·  Win rate: 41%  ·  Max drawdown: 28%  ·  Profit factor: 1.15  ·  Trades: 214"});
  const impBtn = h("button",{class:"chip good",style:{cursor:"pointer"}},"🧠 IMPROVE WITH AI"+(local?"":"  ·  5 CR"));
  const impMsg = h("div",{class:"tiny",style:{marginTop:"8px",minHeight:"14px"}});

  function readFile(f){
    return new Promise((resolve)=>{
      const r=new FileReader();
      if((f.type||"").startsWith("image/")){ r.onload=()=>resolve({image:String(r.result||"")}); r.readAsDataURL(f); }
      else { r.onload=()=>resolve({text:String(r.result||"")}); r.readAsText(f); }
    });
  }

  impBtn.addEventListener("click", async ()=>{
    const code = codeArea.value.trim();
    if(!code){ impMsg.textContent="Load or paste a strategy first."; return; }
    if(!local && !App.user){ App.go("AUTH"); return; }
    let results = resArea.value.trim(), results_image = null;
    const f = fileIn.files && fileIn.files[0];
    if(f){
      impMsg.textContent="Reading "+f.name+"…";
      const got = await readFile(f);
      if(got.image) results_image = got.image;
      else if(got.text) results = (results ? results+"\n" : "") + got.text.slice(0,8000);
    }
    if(!results && !results_image){ impMsg.textContent="Upload a screenshot/report or paste the results first."; return; }
    impBtn.disabled=true; const lbl=impBtn.textContent; impBtn.textContent="IMPROVING…";
    impMsg.textContent = results_image ? "Reading the stats from your screenshot and rewriting…" : "Reading your results and rewriting for your goal…";
    const { status, data } = await API.upost("/builder/improve",
      { target:state.target, code, results, goal:goalSel.value, results_image });
    impBtn.disabled=false; impBtn.textContent=lbl;
    if(status===401){ App.go("AUTH"); return; }
    if(status===402){ impMsg.textContent="Out of credits — top up in ACCOUNT."; return; }
    const newCode = typeof data.code==="string" ? data.code
                  : (data.code && typeof data.code[state.target]==="string" ? data.code[state.target] : null);
    if(newCode==null){ impMsg.textContent=(data&&data.error)||"Improve failed."; return; }
    pushVersion(newCode);
    const changed=(data.notes&&data.notes[0])||"Updated for your goal.";
    impMsg.innerHTML="✅ New version <b>V1."+state.vidx+"</b> · 🧠 "+changed+" — now Send to TradingView and re-run the sweep.";
    if(App.refreshBalance) await App.refreshBalance();
  });
  const loopPanel = panel("④ CLOSE THE LOOP WITH AI", null,
    "extension tunes the settings; this rewrites the logic — feed it your best backtest, improve, then re-optimize",
    h("div",{class:"flex gap center wrap",style:{marginBottom:"8px"}}, h("span",{class:"tiny muted"},"GOAL"), goalSel),
    fileHint,
    h("div",{class:"field"}, fileIn),
    h("div",{class:"field"}, resArea),
    h("div",{class:"flex between center"}, impBtn, impMsg));

  // ============ assemble ============
  root.appendChild(panel("OPTIMIZE ON TRADINGVIEW", "extension + AI",
    "Send your strategy to TradingView, sweep its parameters in your own session, then let AI improve the logic — repeat."));
  root.appendChild(extCard);
  root.appendChild(stratPanel);
  root.appendChild(stepsPanel);
  root.appendChild(loopPanel);

  loadFromBuild(true);   // prefill if a build exists
  return root;
};
