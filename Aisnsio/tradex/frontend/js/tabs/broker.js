window.Tabs = window.Tabs || {};

/* BROKER (MT5) tab.
   On the web (available:false) we only explain that broker wiring lives in the
   desktop app — we never render fake broker data. On the desktop app
   (available:true) this is the real cockpit: connect, pick symbols/timeframes,
   pull your broker's history, and export winning EAs straight into MT5. */
Tabs.broker = async function(){
  const TIMEFRAMES = ["M5","M15","M30","H1","H2","H4"];
  const DOWNLOAD_URL = "/download";   // desktop app installer (served by backend)

  /* ---------- pull initial status ---------- */
  let status;
  try{
    status = await API.get("/mt5/status");
  }catch(e){
    status = { available:false, connected:false, error:e.message };
  }

  /* =====================================================================
     WEB / NO DESKTOP  →  clean explainer, no fake data
     ===================================================================== */
  if(!status || !status.available){
    const dlBtn = h("a",{class:"chip on", href:DOWNLOAD_URL,
      style:{cursor:"pointer", padding:"11px 22px", textDecoration:"none",
        display:"inline-block", marginTop:"6px"}},
      "⬇ DOWNLOAD THE DESKTOP APP");

    const card = panel("BROKER · MT5", "DESKTOP ONLY", null,
      h("p",{class:"muted", style:{lineHeight:1.9, marginBottom:"14px"}},
        "Connecting your MT5 broker runs in the ",
        h("b",{class:"hl"}, "TradeX desktop app"),
        " (Windows + MetaTrader 5)."),
      h("p",{class:"muted", style:{lineHeight:1.9, marginBottom:"18px"}},
        "The desktop app pulls ",
        h("b",{class:"hl"}, "your broker's real pairs and price history"),
        " and exports winning EAs directly into your MT5 terminal. For your"
        + " security we never touch a broker connection from the web."),
      dlBtn,
      h("div",{class:"tiny", style:{marginTop:"16px", lineHeight:1.7}},
        "Already on the desktop app? Make sure MetaTrader 5 is installed and"
        + " running, then reopen this tab."));

    return h("div",{style:{maxWidth:"620px", margin:"48px auto"}}, card);
  }

  /* =====================================================================
     DESKTOP  →  full MT5 cockpit
     ===================================================================== */
  const state = {
    connected: !!status.connected,
    symbols: [],                 // [{name, description}] from server
    q: "",
    picked: new Set(),           // selected symbol names
    timeframes: new Set(["M15"]),
    vaults: [],                  // strategies available to export
  };

  /* ---------- live status line ---------- */
  const statusLine = h("div",{class:"grid", style:{gridTemplateColumns:"repeat(2,1fr)",
    gap:"6px 20px", marginTop:"4px"}});
  function kv(k,v,cls){
    return h("div",{class:"flex between", style:{gap:"14px", padding:"3px 0", fontSize:"11px"}},
      h("span",{class:"tiny", style:{flex:"none"}}, k),
      h("span",{class:cls||"", style:{textAlign:"right", wordBreak:"break-all"}}, v));
  }
  function paintStatus(s){
    state.connected = !!(s && s.connected);
    statusLine.innerHTML = "";
    const dot = state.connected
      ? h("span",{class:"pos"}, "● CONNECTED")
      : h("span",{class:"muted"}, "○ NOT CONNECTED");
    statusLine.appendChild(h("div",{style:{gridColumn:"1 / -1", marginBottom:"4px"}}, dot));
    if(!state.connected) return;
    statusLine.appendChild(kv("TERMINAL", fmt.n(s.terminal || s.path), "hl"));
    statusLine.appendChild(kv("COMPANY", fmt.n(s.company)));
    statusLine.appendChild(kv("SERVER", fmt.n(s.server), "hl"));
    statusLine.appendChild(kv("ACCOUNT", fmt.n(s.account || s.login)));
    statusLine.appendChild(kv("BALANCE",
      s.balance != null ? (s.balance + " " + (s.currency || "")).trim() : "—", "pos"));
    statusLine.appendChild(kv("SYMBOLS", s.symbols_total != null ? s.symbols_total : "—"));
  }

  const connectBtn = h("button",{class:"chip on", style:{cursor:"pointer", padding:"9px 18px"}},
    state.connected ? "RECONNECT" : "CONNECT TO MT5");
  const connectMsg = h("div",{class:"tiny", style:{marginTop:"8px", minHeight:"14px"}});

  connectBtn.addEventListener("click", async ()=>{
    connectBtn.disabled = true;
    const restore = connectBtn.textContent;
    connectBtn.textContent = "CONNECTING…";
    connectMsg.textContent = "Talking to the MT5 terminal…";
    const { status:st, data } = await API.upost("/mt5/connect", {});
    connectBtn.disabled = false;
    connectBtn.textContent = "RECONNECT";
    if(st < 200 || st >= 300 || (data && data.connected === false)){
      connectMsg.textContent = (data && (data.error || data.detail)) ||
        "Could not reach MT5. Is the terminal open and logged in?";
      paintStatus({ connected:false });
      return;
    }
    connectMsg.textContent = "Connected.";
    paintStatus(data && data.connected != null ? data : Object.assign({connected:true}, data));
    await loadSymbols();
    await loadVaults();
  });

  const connectPanel = panel("MT5 CONNECTION", null, "your local terminal",
    statusLine,
    h("div",{class:"flex gap", style:{marginTop:"12px"}}, connectBtn),
    connectMsg);

  /* ---------- symbol picker (searchable) ---------- */
  const symSearch = h("input",{class:"f", placeholder:"search your broker's pairs…  e.g. EURUSD, XAU"});
  const symList = h("div",{class:"chips", style:{maxHeight:"220px", overflow:"auto",
    marginTop:"10px", alignContent:"flex-start"}});
  const symCount = h("div",{class:"tiny", style:{marginTop:"8px"}});

  function renderSymbols(){
    symList.innerHTML = "";
    if(!state.connected){
      symList.appendChild(h("div",{class:"muted"}, "Connect to load your broker's symbols."));
      symCount.textContent = "";
      return;
    }
    if(!state.symbols.length){
      symList.appendChild(h("div",{class:"muted"}, "No symbols matched."));
    }
    state.symbols.forEach(sym=>{
      const name = typeof sym === "string" ? sym : (sym.name || sym.symbol);
      const on = state.picked.has(name);
      const c = h("button",{class:"chip" + (on?" on":""), title: (sym && sym.description) || name}, name);
      c.addEventListener("click", ()=>{
        if(state.picked.has(name)) state.picked.delete(name); else state.picked.add(name);
        c.classList.toggle("on", state.picked.has(name));
        updateCounts();
      });
      symList.appendChild(c);
    });
    updateCounts();
  }
  function updateCounts(){
    symCount.textContent = state.picked.size
      ? (state.picked.size + " selected · " + [...state.picked].join(", "))
      : "No symbols selected yet.";
  }

  async function loadSymbols(){
    if(!state.connected){ renderSymbols(); return; }
    symList.innerHTML = "";
    symList.appendChild(h("div",{class:"tiny"}, "loading symbols…"));
    try{
      const d = await API.get("/mt5/symbols?q=" + encodeURIComponent(state.q));
      state.symbols = Array.isArray(d) ? d : (d.symbols || d.rows || []);
    }catch(e){
      state.symbols = [];
    }
    renderSymbols();
  }

  let symTimer = null;
  symSearch.addEventListener("input", e=>{
    state.q = e.target.value.trim();
    clearTimeout(symTimer);
    symTimer = setTimeout(loadSymbols, 220);
  });

  /* ---------- timeframe checkboxes ---------- */
  const tfChips = TIMEFRAMES.map(tf=>{
    const c = h("button",{class:"chip" + (state.timeframes.has(tf)?" on":"")}, tf);
    c.addEventListener("click", ()=>{
      if(state.timeframes.has(tf)) state.timeframes.delete(tf); else state.timeframes.add(tf);
      c.classList.toggle("on", state.timeframes.has(tf));
    });
    return c;
  });

  const barsInput = h("input",{class:"f", type:"number", min:"100", max:"200000", value:"5000",
    style:{width:"140px"}});

  /* ---------- pull ---------- */
  const pullBtn = h("button",{class:"chip on", style:{cursor:"pointer", padding:"9px 18px"}},
    "⤵ PULL MY BROKER DATA");
  const pullMsg = h("div",{class:"tiny", style:{marginTop:"8px", minHeight:"14px"}});
  const pullBar = h("div",{class:"meter hidden", style:{marginTop:"10px"}}, h("span",{style:{width:"0%"}}));
  const pullResult = h("div",{style:{marginTop:"10px"}});

  pullBtn.addEventListener("click", async ()=>{
    if(!state.connected){ pullMsg.textContent = "Connect to MT5 first."; return; }
    const symbols = [...state.picked];
    const timeframes = [...state.timeframes];
    if(!symbols.length){ pullMsg.textContent = "Pick at least one symbol."; return; }
    if(!timeframes.length){ pullMsg.textContent = "Pick at least one timeframe."; return; }
    const bars = Math.max(100, parseInt(barsInput.value, 10) || 5000);

    pullBtn.disabled = true;
    const restore = pullBtn.textContent;
    pullBtn.textContent = "PULLING…";
    pullMsg.textContent = "Pulling " + symbols.length + " symbol(s) × " + timeframes.length +
      " timeframe(s), " + bars + " bars each…";
    pullResult.innerHTML = "";
    pullBar.classList.remove("hidden");
    // indeterminate-ish progress: creep while we wait for the (blocking) call
    let pct = 6; $("span", pullBar).style.width = pct + "%";
    const creep = setInterval(()=>{ pct = Math.min(pct + 4, 90); $("span", pullBar).style.width = pct + "%"; }, 400);

    const { status:st, data } = await API.upost("/mt5/pull", { symbols, timeframes, bars });
    clearInterval(creep);
    $("span", pullBar).style.width = "100%";
    setTimeout(()=>pullBar.classList.add("hidden"), 600);
    pullBtn.disabled = false;
    pullBtn.textContent = restore;

    if(st < 200 || st >= 300){
      pullMsg.textContent = (data && (data.error || data.detail)) || ("Pull failed (" + st + ").");
      return;
    }
    pullMsg.textContent = "Done.";
    const rows = data.results || data.pulled || data.rows || [];
    if(Array.isArray(rows) && rows.length){
      pullResult.appendChild(h("table",{class:"mini", style:{width:"100%"}},
        h("thead",{}, h("tr",{},
          h("th",{}, "SYMBOL"), h("th",{}, "TF"), h("th",{class:"num"}, "BARS"), h("th",{}, "STATUS"))),
        h("tbody",{}, ...rows.map(r=>h("tr",{},
          h("td",{class:"hl"}, fmt.n(r.symbol)),
          h("td",{}, fmt.n(r.timeframe || r.tf)),
          h("td",{class:"num muted"}, fmt.n(r.bars != null ? r.bars : r.count)),
          h("td",{class: (r.ok===false || r.error) ? "neg":"pos"},
            (r.ok===false || r.error) ? (r.error || "failed") : "ok"))))));
    } else {
      const dest = data.path || data.dest || data.vault_dir;
      pullResult.appendChild(h("div",{class:"muted"},
        "Saved " + (data.total != null ? data.total + " series" : "your data") +
        (dest ? (" → " + dest) : ".")));
    }
    if(App.refreshState) App.refreshState();
  });

  const pullPanel = panel("PULL BROKER DATA", null, "your pairs, your history",
    h("div",{class:"field"},
      h("label",{class:"fl"}, "SYMBOLS"), symSearch, symList, symCount),
    h("div",{class:"field"},
      h("label",{class:"fl"}, "TIMEFRAMES"),
      h("div",{class:"chips"}, ...tfChips)),
    h("div",{class:"field flex gap center", style:{alignItems:"flex-end"}},
      h("div",{}, h("label",{class:"fl"}, "BARS PER SERIES"), barsInput)),
    h("div",{class:"flex gap center"}, pullBtn),
    pullMsg, pullBar, pullResult);

  /* ---------- export EAs to MT5 ---------- */
  const vaultSel = h("select",{class:"f", style:{minWidth:"260px"}});
  const exportBtn = h("button",{class:"chip on", style:{cursor:"pointer", padding:"9px 18px"}},
    "⚡ EXPORT WINNING EA TO MT5");
  const exportMsg = h("div",{class:"tiny", style:{marginTop:"8px", minHeight:"14px"}});
  const exportDest = h("div",{style:{marginTop:"10px"}});

  function renderVaultOptions(){
    vaultSel.innerHTML = "";
    if(!state.vaults.length){
      vaultSel.appendChild(h("option",{value:""}, "No vault strategies found"));
      exportBtn.disabled = true;
      return;
    }
    exportBtn.disabled = false;
    state.vaults.forEach(v=>{
      const id = v.id || v.vault_id;
      const label = id + (v.asset ? ("  ·  " + v.asset) : "") +
        (v.tf ? ("  " + v.tf) : "") + (v.ret != null ? ("  " + fmt.pct(v.ret)) : "");
      vaultSel.appendChild(h("option",{value:id}, label));
    });
  }

  async function loadVaults(){
    try{
      const d = await API.get("/vault?symbol=All&tf=All&q=");
      let rows = d.rows || [];
      // surface the strongest first so the default export is a real winner
      rows = rows.slice().sort((a,b)=> (b.ret||0) - (a.ret||0)).slice(0, 200);
      state.vaults = rows;
    }catch(e){
      state.vaults = [];
    }
    renderVaultOptions();
  }

  exportBtn.addEventListener("click", async ()=>{
    if(!state.connected){ exportMsg.textContent = "Connect to MT5 first."; return; }
    const vault_id = vaultSel.value;
    if(!vault_id){ exportMsg.textContent = "Pick a strategy to export."; return; }
    exportBtn.disabled = true;
    const restore = exportBtn.textContent;
    exportBtn.textContent = "EXPORTING…";
    exportMsg.textContent = "Compiling and copying the EA into your MT5 terminal…";
    exportDest.innerHTML = "";
    const { status:st, data } = await API.upost("/mt5/export", { vault_id });
    exportBtn.disabled = false;
    exportBtn.textContent = restore;
    if(st < 200 || st >= 300){
      exportMsg.textContent = (data && (data.error || data.detail)) || ("Export failed (" + st + ").");
      return;
    }
    exportMsg.textContent = "Exported.";
    const dest = data.path || data.dest || data.experts_dir;
    exportDest.appendChild(panel("DESTINATION", null, null,
      h("div",{class:"muted", style:{lineHeight:1.8}},
        "EA " , h("b",{class:"hl"}, fmt.n(data.name || vault_id)), " installed at:"),
      h("pre",{class:"echo", style:{whiteSpace:"pre-wrap", marginTop:"8px"}},
        fmt.n(dest || "MT5 \\ MQL5 \\ Experts")),
      h("div",{class:"tiny", style:{marginTop:"8px", lineHeight:1.7}},
        "Restart MetaTrader 5 (or refresh the Navigator) to see it under Expert Advisors.")));
  });

  const exportPanel = panel("EXPORT EAs TO MT5", null, "winning strategies → live terminal",
    h("div",{class:"field"},
      h("label",{class:"fl"}, "VAULT STRATEGY"), vaultSel),
    h("div",{class:"flex gap center"}, exportBtn),
    exportMsg, exportDest);

  /* ---------- initial paint ---------- */
  paintStatus(status);
  renderVaultOptions();
  renderSymbols();
  if(state.connected){
    await loadSymbols();
    await loadVaults();
  }

  return h("div",{class:"grid", style:{maxWidth:"1000px", margin:"0 auto", gap:"16px"}},
    connectPanel, pullPanel, exportPanel);
};
