window.Tabs = window.Tabs || {};

/* AI strategy builder: describe an idea or drop a link, get platform code. */
Tabs.builder = async function(){
  const TARGETS = {
    pine:        { label:"PINE SCRIPT", ext:".pine" },
    ninjatrader: { label:"NINJATRADER", ext:".cs"   },
    mt5:         { label:"MT5",         ext:".mq5"  },
  };
  const COST = { text:5, link:10, fix:3, revise:4, improve:5 };

  if(!document.getElementById("tx-build-css")){
    const st=document.createElement("style"); st.id="tx-build-css";
    st.textContent =
      ".tx-prog{position:relative;height:9px;background:var(--panel-line,rgba(61,225,196,.2));border-radius:6px;overflow:hidden;margin:6px 0 10px}"+
      ".tx-prog>i{position:absolute;top:0;left:0;height:100%;width:0;border-radius:6px;background:linear-gradient(90deg,var(--blue,#14b8a6),var(--cyan,#3de1c4));transition:width .5s ease}"+
      ".tx-prog>.sh{position:absolute;top:0;height:100%;width:35%;border-radius:6px;background:linear-gradient(90deg,transparent,var(--cyan,#3de1c4),transparent);opacity:.65;animation:txslide 1.15s linear infinite}"+
      "@keyframes txslide{0%{left:-35%}100%{left:100%}}"+
      ".tx-building .brand-logo,.tx-pulse{animation:txpulse 1.1s ease-in-out infinite}"+
      "@keyframes txpulse{0%,100%{opacity:1}50%{opacity:.45}}"+
      ".tx-log{font-family:var(--font,monospace);font-size:11px;max-height:160px;overflow:auto;line-height:1.8;color:var(--txt-dim,#8aa0b8)}"+
      ".tx-log b{color:var(--cyan,#3de1c4);font-weight:600}"+
      "@keyframes txspin{to{transform:rotate(360deg)}}"+
      ".tx-spin{display:inline-block;width:12px;height:12px;border:2px solid var(--panel-line,#26304a);border-top-color:var(--cyan,#3de1c4);border-radius:50%;animation:txspin .8s linear infinite;vertical-align:-2px;margin-right:7px}"+
      ".tx-shots{display:flex;gap:8px;overflow-x:auto;padding:4px 0}"+
      ".tx-shot{flex:0 0 auto;width:150px}"+
      ".tx-shot img{width:150px;border-radius:6px;border:1px solid var(--panel-line,#26304a);display:block}"+
      ".tx-shot .cap{font-size:10px;color:var(--txt-dim,#8aa0b8);margin-top:3px;max-height:44px;overflow:hidden}";
    document.head.appendChild(st);
  }

  const state = {
    mode: "text",                 // "text" | "link"
    targets: new Set(["pine"]),   // selected platforms
    result: null,                 // { spec, code }
    activeTarget: null,           // which code tab is shown
  };

  /* ---------- balance widget ---------- */
  const balVal = h("span",{class:"hl"}, "—");
  const buyBtn = h("button",{class:"chip warn hidden", style:{cursor:"pointer"},
    onclick:()=>App.go("ACCOUNT")}, "OUT OF CREDITS · BUY →");
  async function refreshBalance(){
    if(App.isLocal && App.isLocal()){   // desktop: unlimited & free — no credits UI
      balVal.textContent = "∞";
      buyBtn.classList.add("hidden");
      return;
    }
    const { data } = await API.uget("/credits/balance");
    if(data && data.balance != null){
      balVal.textContent = String(data.balance);
      buyBtn.classList.toggle("hidden", data.balance > 0);
    }
  }
  const balBar = h("div",{class:"flex between center", style:{marginBottom:"12px"}},
    h("div",{class:"tiny"}, "BALANCE  ", balVal, h("span",{class:"tiny"}," CREDITS")),
    buyBtn);

  /* ---------- input: mode toggle ---------- */
  const describeBtn = h("button",{class:"on"}, "DESCRIBE");
  const linkBtn = h("button",{}, "FROM LINK");
  const modeSeg = h("div",{class:"seg"}, describeBtn, linkBtn);

  const textArea = h("textarea",{class:"f", rows:"5",
    placeholder:"e.g. Buy when the 50 EMA crosses above the 200 EMA and RSI is under 70; stop below the recent swing low, take profit at 2R…"});
  const urlInput = h("input",{class:"f",
    placeholder:"https://youtube.com/…  ·  instagram.com/reel/…  ·  any strategy article URL"});
  const urlWrap = h("div",{class:"field hidden"},
    h("label",{class:"fl"}, "STRATEGY LINK"), urlInput,
    h("div",{class:"tiny muted", style:{marginTop:"6px", lineHeight:"1.75"}},
      "YouTube and public Instagram reels both work — video, captions and chart "
      + "screenshots are read from them. Private, story and age-restricted posts "
      + "cannot be fetched. If a link will not load, describe the strategy in "
      + "DESCRIBE mode instead — you are not charged for a build that cannot fetch "
      + "its source."));
  const textWrap = h("div",{class:"field"},
    h("label",{class:"fl"}, "DESCRIBE YOUR STRATEGY"), textArea);

  function setMode(m){
    state.mode = m;
    describeBtn.classList.toggle("on", m==="text");
    linkBtn.classList.toggle("on", m==="link");
    textWrap.classList.toggle("hidden", m!=="text");
    urlWrap.classList.toggle("hidden", m!=="link");
    updateCost();
  }
  describeBtn.addEventListener("click", ()=>setMode("text"));
  linkBtn.addEventListener("click", ()=>setMode("link"));

  /* ---------- input: target checkboxes (chip toggles) ---------- */
  const targetChips = Object.entries(TARGETS).map(([k,v])=>{
    const c = h("button",{class:"chip" + (state.targets.has(k)?" on":""), "data-t":k}, v.label);
    c.addEventListener("click", ()=>{
      if(state.targets.has(k)) state.targets.delete(k); else state.targets.add(k);
      c.classList.toggle("on", state.targets.has(k));
      updateCost();
    });
    return c;
  });

  /* ---------- build options: model, depth, sampling ---------- */
  /* Defaults are pre-selected and cost the base price; every upgrade shows what
     it adds before the customer commits to it. */
  const modelSel = h("select",{class:"f", style:{maxWidth:"220px"}});
  const cxSel    = h("select",{class:"f", style:{maxWidth:"220px"}});
  const ivInput  = h("input",{class:"f", type:"number", min:"1", max:"60",
    style:{maxWidth:"110px"}});
  const cxNote   = h("div",{class:"tiny muted", style:{marginTop:"4px"}});
  /* How many take-profits the strategy scales out through. More than one means
     each level closes only its share of the position, not the whole thing. */
  const tpSel = h("select",{class:"f", style:{maxWidth:"200px"}});
  [1,2,3,4,5].forEach(n=>{
    const o = h("option",{value:String(n)},
      n === 1 ? "1 — single take-profit" : n + " levels — scale out");
    if(n === 1) o.setAttribute("selected","selected");
    tpSel.appendChild(o);
  });
  const tpNote = h("div",{class:"tiny muted", style:{marginTop:"4px"}});
  function tpDescribe(){
    const n = parseInt(tpSel.value,10) || 1;
    tpNote.textContent = n === 1
      ? "One target closes the whole position, with a stop loss."
      : n + " targets, each closing about " + Math.round(100/n) + "% of the position. "
        + "The stop moves to break-even after TP1, then trails the last filled target.";
  }
  tpSel.addEventListener("change", tpDescribe);
  tpDescribe();
  const ivWrap   = h("div",{class:"field hidden"},
    h("label",{class:"fl"}, "SECONDS BETWEEN SCREENSHOTS"),
    h("div",{class:"flex gap center"}, ivInput,
      h("span",{class:"tiny muted", id:"txFrameNote"})));

  let optionsReady = false;
  function optionRow(){
    return h("div",{class:"field"},
      h("label",{class:"fl"}, "MODEL & DEPTH"),
      h("div",{class:"flex gap center", style:{flexWrap:"wrap"}}, modelSel, cxSel),
      cxNote,
      h("label",{class:"fl", style:{marginTop:"12px", display:"block"}}, "TAKE-PROFIT LEVELS"),
      tpSel, tpNote);
  }

  /* ---------- build button ---------- */
  const buildBtn = h("button",{class:"chip on", style:{cursor:"pointer", padding:"9px 18px"}});
  const costNote = h("div",{class:"tiny muted", style:{marginTop:"6px"}});

  /* Quote the exact price before they spend anything. Code generation runs once
     per platform, so picking Pine + MT5 + NinjaTrader costs more than one — the
     estimate has to move with the checkboxes, not sit at a flat number. */
  async function updateCost(){
    const n = Math.max(1, state.targets.size);
    const action = state.mode === "link" ? "build_link" : "build_text";
    ivWrap.classList.toggle("hidden", state.mode !== "link");
    const q = new URLSearchParams({action, targets:String(n)});
    if(modelSel.value) q.set("model", modelSel.value);
    if(cxSel.value) q.set("complexity", cxSel.value);
    if(state.mode === "link" && ivInput.value) q.set("frame_interval", ivInput.value);

    try{
      const { ok, data } = await API.uget("/quote?" + q.toString());
      if(!ok || !data || data.credits == null) return;

      // First response also seeds the option lists.
      if(!optionsReady && data.models){
        data.models.forEach(m=>{
          const o = h("option",{value:m.id},
            (m.label || m.id.replace("claude-",""))
            + (m.credits != null ? "  ·  " + m.credits + " cr" : ""));
          if(m.default) o.setAttribute("selected","selected");
          modelSel.appendChild(o);
        });
        state.models = data.models || [];
        (data.complexities||[]).forEach(c=>{
          const o = h("option",{value:c.id}, c.label + (c.default ? "  (default)" : ""));
          if(c.default) o.setAttribute("selected","selected");
          cxSel.appendChild(o);
        });
        state.complexities = data.complexities || [];
        optionsReady = true;
      }
      const cx = (state.complexities||[]).find(c=>c.id === (cxSel.value || data.complexity));
      const md = (state.models||[]).find(m=>m.id === (modelSel.value || data.model));
      const depthOK = data.supports_depth !== false;
      cxSel.disabled = !depthOK;
      cxSel.style.opacity = depthOK ? "1" : ".45";
      cxNote.textContent = [
        md && md.note,
        depthOK ? (cx && cx.note)
                : "This model runs at a single depth — the depth setting does not apply, "
                  + "and you are not charged for it.",
      ].filter(Boolean).join("  ");

      buildBtn.textContent = "⚡ BUILD STRATEGY  ·  " + data.credits + " CREDITS";
      const names = [...state.targets].map(t=>TARGETS[t].label).join(" + ") || "no platform";
      let line = data.credits + " credits — " + names;
      if(n > 1) line += "  (+" + data.per_extra_target + " per extra platform)";
      if(data.estimate){
        line += "  ·  about " + data.frames + " screenshots";
        const fn = document.getElementById("txFrameNote");
        if(fn) fn.textContent = "≈ " + data.frames + " screenshots on a "
          + Math.round((data.assumed_video_sec||600)/60) + "-minute video (max "
          + data.max_frames + "). Sampling more often costs more.";
        if(!ivInput.value) ivInput.value = String(data.default_interval || 5);
      }
      costNote.textContent = line + (data.estimate ? "  — final charge follows the real video length" : "");
    }catch(e){ /* offline: leave the last known figure in place */ }
  }
  [modelSel, cxSel, ivInput].forEach(el=> el.addEventListener("change", updateCost));
  ivInput.addEventListener("input", ()=>{ clearTimeout(ivInput._t);
    ivInput._t = setTimeout(updateCost, 350); });
  updateCost();

  const buildMsg = h("div",{class:"tiny", style:{marginTop:"8px", minHeight:"14px"}});
  let abortCtl = null;
  const stopBtn = h("button",{class:"chip warn", style:{cursor:"pointer", display:"none"}}, "■ STOP");
  stopBtn.addEventListener("click", ()=>{ if(abortCtl) abortCtl.abort(); });

  /* ---------- result area ---------- */
  const resultBox = h("div",{});

  function normalize(data){
    const spec = data.spec || data.strategy || data;
    let code = {};
    // Backend returns codes as an ARRAY [{target, code, ...}] — map it by target.
    const arr = Array.isArray(data.codes) ? data.codes : (Array.isArray(data.code) ? data.code : null);
    if(arr){
      arr.forEach(c=>{ if(c && c.target) code[c.target] = (typeof c === "string" ? c : (c.code || "")); });
    } else if(data.code && typeof data.code === "object"){
      code = data.code;
    }
    // fallback: some responses put code under top-level target keys
    Object.keys(TARGETS).forEach(t=>{ if(code[t]==null && typeof data[t]==="string") code[t]=data[t]; });
    // seed version history: each target starts at V1.0
    const versions = {}, vidx = {};
    Object.keys(code).forEach(t=>{ if(typeof code[t]==="string" && code[t].length){ versions[t]=[code[t]]; vidx[t]=0; } });
    return { spec, code, versions, vidx };
  }
  function verLabel(i){ return "V1." + i; }
  function asList(v){
    if(v==null) return [];
    if(Array.isArray(v)) return v;
    return [v];
  }
  function confText(c){
    if(c==null) return "—";
    if(typeof c==="number") return (c<=1 ? Math.round(c*100) : Math.round(c)) + "%";
    return String(c);
  }

  function specNode(spec){
    const line = (k,v)=> h("div",{class:"field", style:{marginBottom:"10px"}},
      h("label",{class:"fl"}, k), h("div",{class:"muted", style:{lineHeight:1.6}}, v));
    const listLine = (k, arr)=> h("div",{class:"field", style:{marginBottom:"10px"}},
      h("label",{class:"fl"}, k),
      arr.length
        ? h("ul",{style:{margin:"0", paddingLeft:"18px", lineHeight:1.7, color:"var(--txt-dim)"}},
            ...arr.map(x=>h("li",{}, String(x))))
        : h("div",{class:"muted"}, "—"));

    const name = spec.name || spec.strategy_name || "Strategy";
    const conf = confText(spec.confidence);
    const sl = spec.sl ?? spec.stop_loss ?? spec.stop ?? "—";
    const tp = spec.tp ?? spec.take_profit ?? spec.target ?? "—";

    return panel("STRATEGY SPEC", null, null,
      h("div",{class:"flex between center", style:{marginBottom:"12px"}},
        h("div",{style:{fontSize:"18px", color:"var(--white)"}}, name),
        h("span",{class:"badge s"}, "CONFIDENCE " + conf)),
      spec.summary || spec.description ? line("SUMMARY", spec.summary || spec.description) : null,
      line("TIMEFRAME", spec.timeframe || spec.tf || "—"),
      listLine("INDICATORS", asList(spec.indicators)),
      listLine("ENTRIES", asList(spec.entries || spec.entry)),
      listLine("EXITS", asList(spec.exits || spec.exit)),
      h("div",{class:"flex gap"},
        h("div",{style:{flex:1}}, line("STOP LOSS", String(sl))),
        h("div",{style:{flex:1}}, line("TAKE PROFIT", String(tp)))));
  }

  function codeNode(code){
    const R = state.result; R.versions = R.versions || {}; R.vidx = R.vidx || {};
    const built = Object.keys(TARGETS).filter(t => typeof code[t]==="string" && code[t].length);
    if(!built.length) return h("div",{class:"muted"}, "No code returned.");
    if(!state.activeTarget || !built.includes(state.activeTarget)) state.activeTarget = built[0];
    built.forEach(t=>{ if(!R.versions[t]){ R.versions[t]=[code[t]]; R.vidx[t]=0; } });

    const pre = h("pre",{class:"echo", style:{maxHeight:"420px", whiteSpace:"pre", overflow:"auto"}});
    const seg = h("div",{class:"seg"});
    const verSel = h("select",{class:"chip", style:{cursor:"pointer"}, title:"version history"});

    function fillVersions(t){
      verSel.innerHTML = "";
      R.versions[t].forEach((_,i)=> verSel.appendChild(h("option",{value:String(i)}, verLabel(i))));
      verSel.value = String(R.vidx[t]);
    }
    function show(t){
      state.activeTarget = t;
      $$("button", seg).forEach(b=> b.classList.toggle("on", b.dataset.t===t));
      fillVersions(t);
      const cur = R.versions[t][R.vidx[t]];
      code[t] = cur;                 // active code for copy/download/fix/revise
      pre.textContent = cur || "";
    }
    verSel.addEventListener("change", ()=>{
      const t = state.activeTarget;
      R.vidx[t] = parseInt(verSel.value,10) || 0;
      const cur = R.versions[t][R.vidx[t]];
      code[t] = cur; pre.textContent = cur || "";
    });
    built.forEach(t=>{
      const b = h("button",{"data-t":t}, TARGETS[t].label);
      b.addEventListener("click", ()=>show(t));
      seg.appendChild(b);
    });

    const copyBtn = h("button",{class:"chip", style:{cursor:"pointer"}}, "COPY");
    copyBtn.addEventListener("click", async ()=>{
      try{ await navigator.clipboard.writeText(code[state.activeTarget]||""); App.toast("Copied"); }
      catch(e){ App.toast("Copy failed"); }
    });
    const dlBtn = h("button",{class:"chip", style:{cursor:"pointer"}}, "DOWNLOAD");
    dlBtn.addEventListener("click", ()=>{
      const t = state.activeTarget;
      const blob = new Blob([code[t]||""], {type:"text/plain"});
      const a = h("a",{href:URL.createObjectURL(blob), download:"strategy_"+verLabel(R.vidx[t])+TARGETS[t].ext});
      document.body.appendChild(a); a.click(); a.remove();
    });

    const wrap = panel("GENERATED CODE", null, null,
      h("div",{class:"flex between center wrap", style:{gap:"8px", marginBottom:"10px"}},
        seg, h("div",{class:"flex gap center"},
          h("span",{class:"tiny", style:{opacity:".7"}}, "VERSION"), verSel, copyBtn, dlBtn)),
      pre);
    show(state.activeTarget);
    return wrap;
  }

  // push a new version of a target's code and select it; returns its label
  function pushVersion(target, newCode){
    const R = state.result;
    R.versions = R.versions || {}; R.vidx = R.vidx || {};
    if(!R.versions[target]) R.versions[target] = [R.code[target] || ""];
    R.versions[target].push(newCode);
    R.vidx[target] = R.versions[target].length - 1;
    R.code[target] = newCode;
    return verLabel(R.vidx[target]);
  }

  /* ---------- fix panel ---------- */
  function fixNode(){
    const fixCode = updatedCodeNode("UPDATED CODE — AFTER FIX", "");
    restoreUpdate("fix", fixCode);
    const errArea = h("textarea",{class:"f", rows:"3",
      placeholder:"Paste the compiler error message here…"});
    const fixBtn = h("button",{class:"chip warn", style:{cursor:"pointer"}},
      "FIX IT  ·  " + COST.fix + " CREDITS");
    const fixMsg = h("div",{class:"tiny", style:{marginTop:"8px", minHeight:"14px"}});

    fixBtn.addEventListener("click", async ()=>{
      const target = state.activeTarget;
      if(!target || !state.result){ fixMsg.textContent = "Nothing to fix yet."; return; }
      const err = errArea.value.trim();
      if(!err){ fixMsg.textContent = "Paste the error first."; return; }
      fixBtn.disabled = true;
      const fixLabel = fixBtn.textContent;
      fixBtn.textContent = "FIXING…";
      const stopFix = liveStatus(fixMsg, ["Analyzing the error…","Rewriting the code…","Checking it compiles…"], 40);
      const { status, data } = await API.upost("/builder/fix", {
        target, code: state.result.code[target] || "", error: err
      });
      stopFix("Done");
      fixBtn.disabled = false;
      fixBtn.textContent = fixLabel;
      if(status === 401){ fixMsg.textContent = "Session expired — please log in."; App.go("AUTH"); return; }
      if(status === 402){ fixMsg.textContent = "Out of credits."; buyBtn.classList.remove("hidden"); return; }
      const newCode = data.code && typeof data.code[target]==="string" ? data.code[target]
                    : (typeof data.code==="string" ? data.code
                    : (typeof data.fixed==="string" ? data.fixed : null));
      if(newCode==null){ fixMsg.textContent = data.error || "Fix failed."; return; }
      const ver = pushVersion(target, newCode);
      state.lastUpdate = {kind:"fix", target, code:newCode,
                          note:"Fixed ✓  ·  version " + ver};
      App.toast("✅ Code fixed!  ·  new version " + ver);
      render();
      await refreshBalance();
      App.refreshBalance();
    });

    return panel("FIX A COMPILER ERROR", null, "replaces the current code tab",
      h("div",{class:"field"}, errArea),
      h("div",{class:"flex between center"}, fixBtn, fixMsg),
      fixCode.el);
  }

  function reviseNode(){
    const revCode = updatedCodeNode("UPDATED CODE — AFTER REVISION", "");
    restoreUpdate("revise", revCode);
    const reqArea = h("textarea",{class:"f", rows:"3",
      placeholder:"Describe a change — e.g. \"add a trailing stop\", \"make the RSI length an input\", \"only trade the London session\", \"add a 200 EMA trend filter\", \"take partial profit at 1R\"…"});
    const revBtn = h("button",{class:"chip", style:{cursor:"pointer"}},
      "ASK AI  ·  " + COST.revise + " CREDITS");
    const revMsg = h("div",{class:"tiny", style:{marginTop:"8px", minHeight:"14px"}});

    revBtn.addEventListener("click", async ()=>{
      const target = state.activeTarget;
      if(!target || !state.result){ revMsg.textContent = "Build a strategy first."; return; }
      const req = reqArea.value.trim();
      if(!req){ revMsg.textContent = "Describe the change first."; return; }
      revBtn.disabled = true;
      const label = revBtn.textContent;
      revBtn.textContent = "REVISING…";
      const stopRev = liveStatus(revMsg, ["Understanding your request…","Applying the change…","Rewriting the code…"], 40);
      const { status, data } = await API.upost("/builder/revise", {
        target, code: state.result.code[target] || "", request: req
      });
      stopRev("Done");
      revBtn.disabled = false;
      revBtn.textContent = label;
      if(status === 401){ revMsg.textContent = "Session expired — please log in."; App.go("AUTH"); return; }
      if(status === 402){ revMsg.textContent = "Out of credits."; buyBtn.classList.remove("hidden"); return; }
      const newCode = typeof data.code==="string" ? data.code
                    : (data.code && typeof data.code[target]==="string" ? data.code[target] : null);
      if(newCode==null){ revMsg.textContent = data.error || "Revision failed."; return; }
      const ver = pushVersion(target, newCode);
      state.lastUpdate = {kind:"revise", target, code:newCode,
                          note:"Revised ✓  ·  version " + ver};
      App.toast("✅ Code revised!  ·  new version " + ver);
      reqArea.value = "";
      render();
      await refreshBalance();
      App.refreshBalance();
    });

    return panel("REVISE WITH AI", null, "add or change anything — updates the current code tab",
      h("div",{class:"field"}, reqArea),
      h("div",{class:"flex between center"}, revBtn, revMsg),
      revCode.el);
  }

  /* ---------- AI IMPROVE (results-driven) ---------- */
  const IMPROVE_GOALS = [
    { v:"winrate",  label:"Higher win rate" },
    { v:"profit",   label:"More net profit / return" },
    { v:"drawdown", label:"Lower max drawdown" },
    { v:"risk",     label:"Better risk-adjusted (Sharpe / PF)" },
    { v:"balance",  label:"Grow the balance steadily" },
  ];
  function improveNode(){
    const impCode = updatedCodeNode("UPDATED CODE — AFTER IMPROVE", "");
    restoreUpdate("improve", impCode);
    const goalSel = h("select",{class:"chip", style:{cursor:"pointer"}});
    IMPROVE_GOALS.forEach(g=> goalSel.appendChild(h("option",{value:g.v}, g.label)));
    const resArea = h("textarea",{class:"f", rows:"4",
      placeholder:"Paste your backtest results here — from the engine, MT5, or TradingView's Strategy Tester. e.g.\nNet profit: +12.4%  ·  Win rate: 41%  ·  Max drawdown: 28%  ·  Profit factor: 1.15  ·  Trades: 214\n(The more numbers you give, the sharper the AI's diagnosis.)"});
    const impBtn = h("button",{class:"chip good", style:{cursor:"pointer"}},
      "IMPROVE WITH AI  ·  " + COST.improve + " CREDITS");
    const impMsg = h("div",{class:"tiny", style:{marginTop:"8px", minHeight:"14px"}});
    const noteBox = h("div",{class:"tiny", style:{marginTop:"8px", display:"none",
      padding:"8px 10px", borderLeft:"2px solid var(--good,#3ddc84)", background:"rgba(61,220,132,.06)"}});

    impBtn.addEventListener("click", async ()=>{
      const target = state.activeTarget;
      if(!target || !state.result){ impMsg.textContent = "Build a strategy first."; return; }
      impBtn.disabled = true;
      const label = impBtn.textContent;
      impBtn.textContent = "IMPROVING…";
      noteBox.style.display = "none";
      const stop = liveStatus(impMsg, ["Reading your results…","Diagnosing what's holding it back…","Rewriting for your goal…","Checking it still compiles…"], 60);
      const { status, data } = await API.upost("/builder/improve", {
        target, code: state.result.code[target] || "", results: resArea.value.trim(), goal: goalSel.value
      });
      stop("Done");
      impBtn.disabled = false;
      impBtn.textContent = label;
      if(status === 401){ impMsg.textContent = "Session expired — please log in."; App.go("AUTH"); return; }
      if(status === 402){ impMsg.textContent = "Out of credits."; buyBtn.classList.remove("hidden"); return; }
      const newCode = typeof data.code==="string" ? data.code
                    : (data.code && typeof data.code[target]==="string" ? data.code[target] : null);
      if(newCode==null){ impMsg.textContent = data.error || "Improve failed."; return; }
      const ver = pushVersion(target, newCode);
      const changed = (data.notes && data.notes[0]) ? data.notes[0] : "Updated for your goal.";
      state.lastUpdate = {kind:"improve", target, code:newCode,
                          note:"Improved ✓  ·  version " + ver, change:changed};
      App.toast("✅ Strategy improved!  ·  new version " + ver);
      render();
      await refreshBalance();
      App.refreshBalance();
    });

    return panel("IMPROVE WITH AI", null, "AI reads your backtest results and rewrites the strategy toward your goal",
      h("div",{class:"flex gap center wrap", style:{marginBottom:"8px"}},
        h("span",{class:"tiny", style:{opacity:".7"}}, "GOAL"), goalSel),
      h("div",{class:"field"}, resArea),
      h("div",{class:"flex between center"}, impBtn, impMsg),
      noteBox, impCode.el);
  }

  /* ---------- OPTIMIZE ON TRADINGVIEW ---------- */
  function optimizeTvNode(){
    const btn = h("button",{class:"chip", style:{cursor:"pointer", fontWeight:"700",
      background:"linear-gradient(90deg,#2962ff,#00b8d9)", color:"#fff", border:"none"}},
      "⚡ OPTIMIZE WITH TRADINGVIEW");
    const msg = h("div",{class:"tiny muted", style:{marginTop:"8px"}});

    // if the browser extension is installed, it acks our handoff message
    let extAcked = false;
    window.addEventListener("message", (e)=>{
      if(e.source===window && e.data && e.data.__tradex==="ack"){ extAcked=true;
        msg.innerHTML = "✅ Sent to the <b>TradeX Optimizer</b> extension — open it on your TradingView tab to run the sweep."; }
    });

    btn.addEventListener("click", async ()=>{
      const t = state.activeTarget;
      const code = (state.result && state.result.code[t]) || "";
      const isPine = t === "pine";
      const name = (state.result && state.result.spec && state.result.spec.name) || "TradeX strategy";
      try{ await navigator.clipboard.writeText(code); }catch(e){}
      // hand off to the extension (harmless no-op if it isn't installed)
      try{ window.postMessage({ __tradex:"optimize", code, target:t, name }, "*"); }catch(e){}
      window.open("https://www.tradingview.com/chart/", "_blank", "noopener");
      if(extAcked) return;   // ack handler already wrote the success message
      msg.innerHTML = isPine
        ? "Pine copied to clipboard. In TradingView: open <b>Pine Editor</b> → paste → <b>Add to chart</b>, then click the <b>TradeX Optimizer</b> extension to sweep parameters. "
          + "<a href='#' data-ext>Get the extension →</a>"
        : "This opens TradingView (best with the <b>Pine</b> tab — switch the code tab to Pine first). Your "
          + (TARGETS[t]?.label||"code") + " was copied anyway.";
      const link = msg.querySelector("[data-ext]");
      if(link) link.addEventListener("click", (e)=>{ e.preventDefault(); App.toast("Extension: unzip tradex-tv-optimizer → chrome://extensions → Load unpacked"); });
    });

    return panel("OPTIMIZE ON TRADINGVIEW", null,
      "opens TradingView with your strategy on the clipboard — the browser extension runs the parameter sweep in your own session",
      h("div",{class:"flex between center wrap", style:{gap:"8px"}}, btn, msg));
  }

  /* ---------- screenshots gallery ---------- */
  function screenshotsNode(frames){
    if(!frames || !frames.length) return null;
    const row = h("div",{class:"tx-shots"});
    frames.forEach(f=>{
      row.appendChild(h("div",{class:"tx-shot"},
        h("img",{src:"data:"+(f.mediaType||"image/jpeg")+";base64,"+f.dataBase64, alt:"chart"}),
        h("div",{class:"cap"}, (f.timestampSec||0)+"s · "+((f.note||"").slice(0,70)))));
    });
    return panel("CHART SCREENSHOTS ("+frames.length+")", null, "what the AI read from the video", row);
  }

  /* ---------- live-progress helpers ---------- */
  async function sseBuild(body, signal, onEvt){
    const res = await fetch(API.base + "/api/builder/generate_stream", {
      method:"POST", credentials:"include", headers:API._h(true), body:JSON.stringify(body), signal
    });
    if(res.status===401){ onEvt({type:"error", code:401}); return; }
    if(!res.body){ onEvt({type:"error", message:"No stream from server."}); return; }
    const reader=res.body.getReader(), dec=new TextDecoder(); let buf="";
    while(true){
      const {done,value}=await reader.read();
      if(done) break;
      buf += dec.decode(value,{stream:true});
      const parts=buf.split("\n\n"); buf=parts.pop();
      for(const p of parts){ const line=p.trim(); if(!line.startsWith("data:")) continue; try{ onEvt(JSON.parse(line.slice(5).trim())); }catch(e){} }
    }
  }

  function progressPanel(){
    const bar=h("i"); const shimmer=h("div",{class:"sh"});    // shimmer animates continuously
    const wrap=h("div",{class:"tx-prog"}, bar, shimmer);
    const spin=h("span",{class:"tx-spin"});
    const statusEl=h("span",{class:"tx-pulse"}, "Building…");
    const meta=h("span",{class:"tiny muted"}, "0% · 0s");
    const logEl=h("div",{class:"tx-log"});
    const shotsHost=h("div",{});
    let pct=0, real=0, sec=0;   // pct = displayed (creeps), real = last true milestone
    const mmss = t => Math.floor(t/60) + ":" + String(Math.max(0, Math.round(t%60))).padStart(2,"0");
    /* Remaining time is extrapolated from the pace so far — honest while it is a
       guess, and it stops guessing once the real progress is far enough along to
       trust. Shows "—" rather than a fabricated number before there is any pace. */
    const eta = ()=>{
      if(pct <= 2 || sec < 3) return "estimating…";
      const total = sec / (pct/100);
      const left = Math.max(0, total - sec);
      return left < 5 ? "almost done" : "about " + mmss(left) + " left";
    };
    const upd=()=>{ bar.style.width=pct+"%";
      meta.textContent = Math.round(pct)+"%  ·  " + mmss(sec) + " elapsed  ·  " + eta(); };
    const el=panel("⚡ BUILDING", null, null,
      h("div",{class:"flex between center"}, h("div",{}, spin, statusEl), meta),
      wrap, logEl, shotsHost);
    return {
      el,
      setPct(p){ p=p||0; real=Math.max(real,p); if(p>pct) pct=p; upd(); },
      // between real milestones, ease the bar upward toward the next one so it never stalls
      creep(){ const ceil=Math.min(real+15,95); if(pct<ceil){ pct=Math.min(ceil, pct+Math.max(0.25,(ceil-pct)*0.05)); upd(); } },
      setStatus(s){ statusEl.textContent=s; },
      setElapsed(s){ sec=s; upd(); },
      log(msg){ logEl.appendChild(h("div",{}, "▸ ", h("b",{}, msg))); logEl.scrollTop=logEl.scrollHeight; },
      showShots(frames){ shotsHost.innerHTML=""; const n=screenshotsNode(frames); if(n) shotsHost.appendChild(n); },
      done(){ pct=100; bar.style.width="100%";
        meta.textContent = "100%  ·  " + mmss(sec) + " total"; spin.style.display="none"; shimmer.style.display="none"; statusEl.classList.remove("tx-pulse"); },
    };
  }

  // cycling spinner + elapsed for short single-call ops (fix / revise)
  /* Fix / revise / improve are single model calls with no server-side progress
     events, so percent is projected from a typical duration rather than measured.
     It eases toward 95% and never claims to be done until the call returns —
     showing a bar that hits 100% and then keeps spinning would be a lie. */
  function liveStatus(el, messages, estSeconds){
    let i = 0; const t0 = Date.now();
    const est = estSeconds || 45;
    el.innerHTML = "";
    const bar = h("i"); const shimmer = h("div",{class:"sh"});
    const track = h("div",{class:"tx-prog", style:{margin:"6px 0 6px"}}, bar, shimmer);
    const spin = h("span",{class:"tx-spin"});
    const txt = h("span",{class:"tx-pulse"}, messages[0]);
    const meta = h("span",{class:"tiny muted"}, "0%");
    const mmss = t => Math.floor(t/60) + ":" + String(Math.max(0, Math.round(t%60))).padStart(2,"0");
    el.appendChild(h("div",{class:"flex between center"},
      h("div",{}, spin, txt), meta));
    el.appendChild(track);
    const iv = setInterval(()=>{
      const s = (Date.now()-t0)/1000;
      const pct = Math.min(95, (1 - Math.exp(-s/(est*0.55))) * 100);
      bar.style.width = pct.toFixed(1) + "%";
      const left = Math.max(0, est - s);
      meta.textContent = Math.round(pct) + "%  ·  " + mmss(s) + " elapsed  ·  "
        + (s > est ? "any moment now" : "about " + mmss(left) + " left");
      if(s > 0 && Math.floor(s) % 3 === 0 && i < messages.length-1){
        i++; txt.textContent = messages[i];
      }
    }, 400);
    return (finalNote)=>{
      clearInterval(iv);
      bar.style.width = "100%";
      shimmer.style.display = "none";
      spin.style.display = "none";
      txt.classList.remove("tx-pulse");
      txt.textContent = finalNote || "Done ✓";
      meta.textContent = "100%  ·  " + mmss((Date.now()-t0)/1000) + " total";
    };
  }

  /* render() rebuilds these panels from scratch, so the result of the last
     operation is kept on state and replayed into whichever panel produced it. */
  function restoreUpdate(kind, box){
    const u = state.lastUpdate;
    if(u && u.kind === kind && u.code) setTimeout(()=>box.show(u.code, u.note, u.change), 0);
  }

  /* After a fix / revise / improve, show the new code right there in the panel
     the user was working in, so they can see what changed without hunting for
     the code tab further up the page. */
  function updatedCodeNode(title, code){
    const box = h("div",{class:"hidden"});
    const pre = h("div",{class:"tx-log", style:{maxHeight:"320px", whiteSpace:"pre",
      fontSize:"11px", lineHeight:"1.6"}});
    const copy = h("button",{class:"chip", style:{cursor:"pointer"}}, "COPY");
    const toggle = h("button",{class:"chip", style:{cursor:"pointer"}}, "HIDE CODE");
    let open = true;
    toggle.addEventListener("click", ()=>{
      open = !open;
      pre.classList.toggle("hidden", !open);
      toggle.textContent = open ? "HIDE CODE" : "SHOW CODE";
    });
    const head = h("span",{class:"tiny hl"}, title);
    const chg = h("div",{class:"tiny muted hidden", style:{margin:"2px 0 6px", lineHeight:"1.7"}});
    box.appendChild(h("div",{class:"flex between center", style:{margin:"10px 0 4px"}},
      head, h("div",{class:"flex gap"}, copy, toggle)));
    box.appendChild(chg);
    box.appendChild(pre);
    return {
      el: box,
      show(newCode, note, change){
        pre.textContent = newCode || "";
        head.textContent = note ? (title + "  ·  " + note) : title;
        chg.textContent = change ? ("🧠 " + change) : "";
        chg.classList.toggle("hidden", !change);
        box.classList.remove("hidden");
        copy.onclick = ()=> navigator.clipboard.writeText(newCode || "")
          .then(()=>App.toast("Copied"), ()=>App.toast("Copy failed"));
      },
    };
  }

  /* ---------- render result section ---------- */
  function render(){
    resultBox.innerHTML = "";
    if(!state.result) return;
    if(window.App) App.lastBuild = state.result;   // share with the OPTIMIZER tab
    resultBox.appendChild(h("div",{class:"grid", style:{gap:"16px"}},
      screenshotsNode(state.result.frames),
      specNode(state.result.spec),
      codeNode(state.result.code),
      optimizeTvNode(),
      fixNode(),
      reviseNode(),
      improveNode()));
  }

  /* ---------- build action ---------- */
  buildBtn.addEventListener("click", async ()=>{
    if(!App.user){ App.toast("Please log in to build"); App.go("AUTH"); return; }
    const targets = [...state.targets];
    if(!targets.length){ buildMsg.textContent = "Pick at least one platform."; return; }
    // Identifies this attempt, so if the stream drops we can ask for the result
    // instead of paying to build it twice.
    const buildKey = (crypto.randomUUID ? crypto.randomUUID()
                      : String(Date.now()) + Math.random().toString(16).slice(2));
    const body = { mode: state.mode, targets, build_key: buildKey,
                   model: modelSel.value || undefined,
                   complexity: cxSel.value || undefined,
                   frame_interval: state.mode === "link" && ivInput.value
                     ? parseFloat(ivInput.value) : undefined,
                   tp_levels: parseInt(tpSel.value,10) || 1 };
    if(state.mode === "text"){
      body.description = textArea.value.trim();
      if(!body.description){ buildMsg.textContent = "Describe your strategy first."; return; }
    } else {
      body.url = urlInput.value.trim();
      if(!body.url){ buildMsg.textContent = "Paste a link first."; return; }
    }

    buildBtn.disabled = true;
    const buildLabel = buildBtn.textContent;
    buildBtn.textContent = "⚡ BUILDING…";
    buildMsg.textContent = "";
    abortCtl = new AbortController();
    stopBtn.style.display = "";
    const prog = progressPanel();
    resultBox.innerHTML = ""; resultBox.appendChild(prog.el);
    const acc = { spec:null, codes:[], frames:null };
    const t0 = Date.now();
    const timer = setInterval(()=>{ prog.setElapsed(((Date.now()-t0)/1000)|0); prog.creep(); }, 400);
    let errEvt = null;
    const finish = ()=>{ clearInterval(timer); stopBtn.style.display="none"; abortCtl=null; buildBtn.disabled=false; buildBtn.textContent=buildLabel; };
    try {
      await sseBuild(body, abortCtl.signal, (e)=>{
        if(e.type==="status"){ if(e.pct) prog.setPct(e.pct); if(e.message){ prog.setStatus(e.message); prog.log(e.message); } }
        else if(e.type==="ingest"){ prog.log("🎬 "+(e.title||"video")+" · "+(e.frameCount||0)+" screenshots"); }
        else if(e.type==="frame"){ (acc.frames=acc.frames||[]).push(e.frame); prog.showShots(acc.frames); if(acc.frames.length===1) prog.log("📸 reading chart screenshots…"); }
        else if(e.type==="frames"){ acc.frames=e.frames; prog.showShots(e.frames); prog.log("📸 read "+e.frames.length+" chart screenshots"); }
        else if(e.type==="spec"){ acc.spec=e.spec; prog.log("🧠 strategy reconstructed"+((e.spec&&e.spec.name)?": "+e.spec.name:"")); }
        else if(e.type==="code"){ acc.codes.push(e.code); prog.log("⌨️ "+((e.code&&e.code.target)||"")+" code generated"); }
        else if(e.type==="done"){ acc.spec=e.spec||acc.spec; acc.codes=(e.codes&&e.codes.length)?e.codes:acc.codes; prog.setPct(100); prog.setStatus("Done ✓"); prog.done(); }
        else if(e.type==="error"){ errEvt=e; }
      });
    } catch(err){
      finish();
      if(err && err.name==="AbortError"){ prog.setStatus("■ Build stopped."); prog.done(); return; }
      prog.setStatus("Build failed: "+((err&&err.message)||err)); prog.done(); return;
    }
    finish();
    if(errEvt){
      if(errEvt.code===401){ App.go("AUTH"); return; }
      if(errEvt.code===402){ prog.setStatus("Out of credits."); prog.done(); buyBtn.classList.remove("hidden"); return; }
      prog.setStatus("Build failed: "+(errEvt.message||"error")); prog.done(); return;
    }
    const codeMap={}; (acc.codes||[]).forEach(c=>{ if(c&&c.target) codeMap[c.target]=c.code||""; });
    if(!Object.keys(codeMap).length){ prog.setStatus("No code returned."); prog.done(); return; }
    state.result={ spec:acc.spec, code:codeMap, versions:{}, vidx:{}, frames:acc.frames };
    Object.keys(codeMap).forEach(t=>{ state.result.versions[t]=[codeMap[t]]; state.result.vidx[t]=0; });
    state.activeTarget=null;
    render();
    await refreshBalance();
    App.refreshBalance();
  });

  /* ---------- assemble ---------- */
  const inputPanel = panel("AI STRATEGY BUILDER", null, "describe an idea or drop a link",
    balBar,
    h("div",{class:"field"},
      h("label",{class:"fl"}, "INPUT MODE"), modeSeg),
    textWrap, urlWrap,
    h("div",{class:"field"},
      h("label",{class:"fl"}, "TARGET PLATFORMS"),
      h("div",{class:"chips"}, ...targetChips)),
    optionRow(),
    ivWrap,
    h("div",{class:"flex between center"}, h("div",{class:"flex gap"}, buildBtn, stopBtn)),
    costNote,
    buildMsg);

  // A strategy opened from HISTORY lands here so revise / improve work on it.
  if(window.App && App.pendingBuild){
    state.result = App.pendingBuild;
    state.activeTarget = Object.keys(state.result.code || {})[0] || null;
    App.pendingBuild = null;
  }

  await refreshBalance().catch(()=>{});

  return h("div",{style:{maxWidth:"1000px", margin:"0 auto"}},
    inputPanel,
    h("div",{class:"section-gap"}),
    resultBox);
};
