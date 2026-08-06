window.Tabs = window.Tabs || {};

/* AI Market Analysis — a live TradingView chart beside a plan the model derives
   from the same instrument's real bars.

   Only instruments with genuine price data are offered: the engine can generate
   convincing OHLC for anything, and a trade plan drawn from invented prices
   would look identical to a real one. */
Tabs.market = async function(){
  if(!document.getElementById("tx-mkt-css")){
    const st = document.createElement("style"); st.id = "tx-mkt-css";
    st.textContent =
      ".mk-grid{display:grid;grid-template-columns:1fr 1fr;gap:16px;align-items:start}"+
      "@media(max-width:980px){.mk-grid{grid-template-columns:1fr}}"+
      ".mk-chart{height:520px;border:1px solid var(--panel-line);border-radius:10px;overflow:hidden;"+
        "background:rgba(3,8,16,.8)}"+
      ".mk-bias{font-size:26px;font-weight:700;letter-spacing:.06em;text-transform:uppercase}"+
      ".mk-bias.long{color:var(--green)}.mk-bias.short{color:var(--red)}"+
      ".mk-bias.neutral{color:var(--txt-dim)}"+
      ".mk-lv{display:grid;grid-template-columns:auto 1fr auto;gap:10px;align-items:center;"+
        "padding:9px 0;border-bottom:1px solid rgba(61,225,196,.07);font-size:12px}"+
      ".mk-tag{font-size:8.5px;letter-spacing:.16em;padding:3px 9px;border-radius:10px;"+
        "text-transform:uppercase;white-space:nowrap}"+
      ".mk-t-entry{background:rgba(61,225,196,.14);color:var(--cyan)}"+
      ".mk-t-sl{background:rgba(244,63,94,.15);color:var(--red)}"+
      ".mk-t-tp{background:rgba(34,197,94,.14);color:var(--green)}"+
      ".mk-px{font-size:14px;color:var(--white);font-variant-numeric:tabular-nums}"+
      ".mk-why{font-size:11.5px;color:var(--txt-dim);line-height:1.85;margin:4px 0 0 14px}"+
      ".mk-warn{border-left:2px solid var(--amber);padding-left:11px;color:var(--amber);"+
        "font-size:11px;line-height:1.8;margin-top:10px}"+
      ".mk-risk{border-left:2px solid var(--red);padding-left:11px;color:var(--txt-dim);"+
        "font-size:10.5px;line-height:1.8;margin-top:14px}"+
      ".mk-sel{background:rgba(4,10,20,.7);border:1px solid var(--panel-line);color:var(--txt);"+
        "padding:7px 10px;border-radius:7px;font-family:var(--font);font-size:11.5px}"+
      ".mk-lvchart{width:100%;height:460px;border:1px solid var(--panel-line);border-radius:10px;"+
        "background:rgba(3,8,16,.85);display:block}"+
      ".mk-legend{display:flex;gap:14px;flex-wrap:wrap;font-size:10px;color:var(--txt-dim);"+
        "margin-top:8px}"+
      ".mk-key{display:inline-block;width:14px;height:2px;vertical-align:middle;margin-right:5px}";
    document.head.appendChild(st);
  }

  const root = h("div",{style:{maxWidth:"1240px", margin:"0 auto"}});
  const msg = h("div",{class:"tiny", style:{minHeight:"16px", margin:"6px 0 12px", lineHeight:"1.8"}});
  const chartHost = h("div",{class:"mk-chart", id:"txTvChart"});
  const planHost = h("div",{});
  /* Search rather than a 60-entry select: people type "gbp" and want the list to
     narrow. Charting works for anything TradingView knows; analysis only for
     instruments we hold real bars for, so the two are marked apart. */
  const symSearch = h("input",{class:"mk-sel", list:"txInstruments",
    placeholder:"search a pair — EURUSD, BTC, NAS100, AAPL…", style:{minWidth:"230px"}});
  const instList = h("datalist",{id:"txInstruments"});
  const symSel = h("select",{class:"mk-sel", style:{minWidth:"150px"}});
  const tfSel = h("select",{class:"mk-sel"});

  const say = (t, kind)=>{
    msg.textContent = t || "";
    msg.style.color = kind === "bad" ? "var(--red)"
                    : kind === "good" ? "var(--green)" : "var(--txt-dim)";
  };

  /* ---------- TradingView chart ---------- */
  let tvLoaded = false;
  function drawChart(tvSymbol, interval){
    const mount = ()=>{
      chartHost.innerHTML = "";
      try{
        new TradingView.widget({
          container_id: "txTvChart", autosize: true,
          symbol: tvSymbol, interval: interval || "60",
          timezone: "Etc/UTC", theme: "dark", style: "1", locale: "en",
          toolbar_bg: "#0b0f17", enable_publishing: false,
          hide_side_toolbar: false, allow_symbol_change: true,
          studies: ["MASimple@tv-basicstudies"],
        });
      }catch(e){
        chartHost.innerHTML = "";
        chartHost.appendChild(h("div",{class:"tiny muted", style:{padding:"24px"}},
          "The TradingView chart could not load — the plan below still works."));
      }
    };
    if(tvLoaded && window.TradingView){ mount(); return; }
    const sc = document.createElement("script");
    sc.src = "https://s3.tradingview.com/tv.js";
    sc.async = true;
    sc.onload = ()=>{ tvLoaded = true; mount(); };
    sc.onerror = ()=>{
      chartHost.innerHTML = "";
      chartHost.appendChild(h("div",{class:"tiny muted", style:{padding:"24px"}},
        "TradingView's chart script did not load (blocked network or extension). "
        + "The AI plan below is unaffected."));
    };
    document.head.appendChild(sc);
  }

  /* ---------- instruments ---------- */
  let catalog = [];
  const { ok, data } = await API.uget("/analysis/symbols");
  catalog = (data && data.symbols) || [];
  if(!ok || !catalog.length){
    root.appendChild(panel("AI MARKET ANALYSIS", null, "no market data",
      h("p",{class:"muted", style:{lineHeight:1.85}},
        (data && data.note) || "No instruments with real price data are available yet. "
        + "Analysis is deliberately disabled rather than run on generated prices.")));
    return root;
  }
  catalog.forEach(s => symSel.appendChild(h("option",{value:s.symbol}, s.symbol)));

  // Wider browse list for the chart alone.
  let browse = [];
  try{
    const b = await API.uget("/analysis/browse");
    browse = (b.data && b.data.instruments) || [];
  }catch(e){}
  browse.forEach(i => instList.appendChild(
    h("option",{value:i.label}, i.analysable ? "chart + AI analysis" : "chart only")));

  symSearch.addEventListener("change", ()=>{
    const q = (symSearch.value || "").trim().toUpperCase();
    if(!q) return;
    const hit = browse.find(i => i.label.toUpperCase() === q)
             || browse.find(i => i.label.toUpperCase().indexOf(q) === 0);
    if(!hit){ say("No instrument matches \u201c" + symSearch.value + "\u201d.", "bad"); return; }
    drawChart(hit.tv, tvInterval());
    if(hit.analysable && hit.symbol){
      symSel.value = hit.symbol; fillTfs();
      say(hit.label + " \u2014 charting, and AI analysis is available.");
    } else {
      say(hit.label + " \u2014 charting only. AI analysis needs real bars on our side, and we "
        + "do not hold them for this instrument.", "bad");
    }
  });

  const tvInterval = ()=> ({M15:"15", M30:"30", H1:"60", H2:"120", H4:"240", D1:"D"})[tfSel.value] || "60";

  // Declared here because fillTfs() runs during setup and calls refreshShot(),
  // which reads it — a `let` further down would still be in its dead zone.
  var lastPlan = null;

  /* The TradingView image is the primary view, so it renders as soon as an
     instrument is chosen — with levels when a plan exists, without them
     otherwise. Waiting for a paid analysis to show a chart was wrong. */
  function currentShotTarget(extra){
    const s = catalog.find(x => x.symbol === symSel.value) || catalog[0];
    return Object.assign({tv_symbol: (s && s.tv) || "FX:EURUSD",
                          timeframe: tfSel.value || "H1"}, extra || {});
  }
  function refreshShot(){
    const p = (lastPlan && (lastPlan.entry || lastPlan.stop_loss))
      ? Object.assign({}, lastPlan, {timeframe: tfSel.value})
      : currentShotTarget();
    lvEmpty.classList.add("hidden");
    drawTvShot(p).then(done =>{
      if(!done && lastPlan && (lastPlan.entry || lastPlan.stop_loss)){
        return drawLevels(Object.assign({}, lastPlan, {timeframe: tfSel.value}));
      }
      if(!done){ lvEmpty.classList.remove("hidden"); }
    }).catch(()=>{ lvEmpty.classList.remove("hidden"); });
  }

  function fillTfs(){
    const s = catalog.find(x => x.symbol === symSel.value) || catalog[0];
    tfSel.innerHTML = "";
    (s.timeframes || ["H1"]).forEach(t => tfSel.appendChild(h("option",{value:t}, t)));
    const tv = (s && s.tv) || "FX:EURUSD";
    drawChart(tv, {M15:"15", M30:"30", H1:"60", H2:"120", H4:"240", D1:"D"}[tfSel.value] || "60");
    refreshShot();
  }
  symSel.addEventListener("change", ()=>{
    // A plan belongs to the instrument it was made for — carrying it across
    // would draw EURUSD's stop on a GBPJPY chart.
    lastPlan = null;
    fillTfs();
  });
  tfSel.addEventListener("change", ()=>{
    const s = catalog.find(x => x.symbol === symSel.value) || catalog[0];
    drawChart(s.tv, tvInterval());
    // Same levels, different bars: seeing where a stop sits on H4 versus M15 is
    // most of the value, so the plan is re-plotted rather than cleared.
    refreshShot();
  });

  /* ---------- levels chart ----------
     TradingView's embed exposes no drawing API — shapes need their licensed
     Charting Library, which a Pro subscription does not include — so entry, stop
     and targets are plotted here, on the same real bars the analysis read. */
  const lvCanvas = h("canvas",{class:"mk-lvchart"});
  const lvWrap = h("div",{class:"hidden"});
  lvWrap.appendChild(lvCanvas);
  lvWrap.appendChild(h("div",{class:"mk-legend"},
    h("span",{}, h("i",{class:"mk-key", style:{background:"var(--cyan)"}}), "entry"),
    h("span",{}, h("i",{class:"mk-key", style:{background:"var(--red)"}}), "stop"),
    h("span",{}, h("i",{class:"mk-key", style:{background:"var(--green)"}}), "targets"),
    h("span",{class:"muted"}, "drawn from the same bars the analysis used")));

  const tvShot = h("img",{class:"hidden", style:{width:"100%", borderRadius:"10px",
    border:"1px solid var(--panel-line)", display:"block"}});
  const shotNote = h("div",{class:"tiny muted", style:{marginTop:"8px", lineHeight:"1.75"}});

  /* A real TradingView chart image with the levels drawn on it. The browser
     cannot screenshot the widget — cross-origin iframe, tainted canvas — so the
     render happens server-side. Our own candle chart stays as the fallback for
     when the key is absent or the service is down. */
  async function drawTvShot(p){
    const body = {
      tv_symbol: p.tv_symbol,
      interval: ({M15:"15m", M30:"30m", H1:"1h", H2:"2h", H4:"4h", D1:"1D", W1:"1W"})[p.timeframe] || "1h",
    };
    // Levels only once a plan exists; without them this is still the chart.
    ["entry","stop_loss","tp1","tp2","tp3"].forEach(k =>{
      if(typeof p[k] === "number" && isFinite(p[k])) body[k] = p[k];
    });
    shotNote.textContent = "Rendering the TradingView chart…";
    const r = await API.upost("/analysis/chart-image", body);
    if(r.ok && r.data && r.data.image){
      tvShot.src = r.data.image;
      tvShot.classList.remove("hidden");
      lvWrap.classList.add("hidden");
      lvEmpty.classList.add("hidden");
      const at = r.data.rendered_at ? r.data.rendered_at.replace("T"," ").replace("+00:00"," UTC") : "";
      shotNote.textContent = (r.data.drawn ? "Live TradingView chart · " : "Live TradingView chart · no levels yet — run the analysis · ")
        + (r.data.drawn ? r.data.drawn : "0")
        + " levels drawn" + (at ? " · rendered " + at : "")
        + ((r.data.omitted || []).length
            ? " · " + r.data.omitted.join(", ") + " not shown (plan allows 3 drawings — "
              + "they are still in the plan below)"
            : "");
      return true;
    }
    // Say why, then fall through to the built-in chart rather than showing nothing.
    shotNote.textContent = (r.data && r.data.error) || "TradingView image unavailable.";
    tvShot.classList.add("hidden");
    return false;
  }

  async function drawLevels(p){
    lastPlan = p || lastPlan;
    if(!p) return;
    const r = await API.uget("/analysis/bars?symbol=" + encodeURIComponent(p.symbol)
      + "&timeframe=" + encodeURIComponent(p.timeframe) + "&limit=160");
    if(!r.ok || !r.data || !r.data.c){ lvWrap.classList.add("hidden"); return; }
    const d = r.data;
    const cv = lvCanvas;
    const dpr = window.devicePixelRatio || 1;
    const W = cv.clientWidth || 600, H = cv.clientHeight || 300;
    cv.width = W * dpr; cv.height = H * dpr;
    const g = cv.getContext("2d");
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, W, H);

    const levels = [
      {v:p.entry, c:"#3de1c4", t:"ENTRY"},
      {v:p.stop_loss, c:"#f43f5e", t:"SL"},
      {v:p.tp1, c:"#22c55e", t:"TP1"},
      {v:p.tp2, c:"#22c55e", t:"TP2"},
      {v:p.tp3, c:"#22c55e", t:"TP3"},
    ].filter(x => typeof x.v === "number" && isFinite(x.v));

    // Scale must contain the levels as well as the bars, or a distant target
    // silently falls off the chart and looks like it was never given.
    let lo = Math.min(...d.l), hi = Math.max(...d.h);
    levels.forEach(x => { lo = Math.min(lo, x.v); hi = Math.max(hi, x.v); });
    const padY = (hi - lo) * 0.06 || 1;
    lo -= padY; hi += padY;

    // Measure the labels before reserving space for them. A fixed gutter was
    // clipping prices like "TP1 1.14456" — five decimals plus a tag is wider
    // than any guess, and it varies by instrument.
    g.font = "10px ui-monospace, monospace";
    const digits = levels.length && Math.abs(levels[0].v) < 20 ? 5 : 2;
    const labelOf = x => x.t + " " + x.v.toFixed(digits);
    const widest = levels.reduce((w, x) => Math.max(w, g.measureText(labelOf(x)).width), 0);
    const padR = Math.min(Math.max(widest + 12, 54), Math.round(W * 0.42));
    const padL = 6, padT = 8, padB = 8;
    const y = v => padT + (hi - v) / (hi - lo) * (H - padT - padB);
    const n = d.c.length;
    const cw = Math.max(1.5, (W - padL - padR) / n);

    g.strokeStyle = "rgba(61,225,196,.06)";
    for(let i = 0; i <= 4; i++){
      const yy = padT + i * (H - padT - padB) / 4;
      g.beginPath(); g.moveTo(padL, yy); g.lineTo(W - padR, yy); g.stroke();
    }

    for(let i = 0; i < n; i++){
      const x = padL + i * cw + cw / 2;
      const up = d.c[i] >= d.o[i];
      g.strokeStyle = up ? "rgba(34,197,94,.85)" : "rgba(244,63,94,.85)";
      g.lineWidth = 1;
      g.beginPath(); g.moveTo(x, y(d.h[i])); g.lineTo(x, y(d.l[i])); g.stroke();
      g.lineWidth = Math.max(1, cw * 0.6);
      g.beginPath(); g.moveTo(x, y(d.o[i])); g.lineTo(x, y(d.c[i])); g.stroke();
    }

    g.textBaseline = "middle";
    // Nudge labels apart when two levels sit almost on top of each other,
    // otherwise TP2 and TP3 overprint into an unreadable smudge.
    const placed = [];
    levels.slice().sort((a, b) => y(a.v) - y(b.v)).forEach(x =>{
      const yy = y(x.v);
      g.strokeStyle = x.c; g.lineWidth = 1; g.setLineDash([5, 4]);
      g.beginPath(); g.moveTo(padL, yy); g.lineTo(W - padR, yy); g.stroke();
      g.setLineDash([]);

      let ty = yy;
      while(placed.some(p => Math.abs(p - ty) < 11)) ty += 11;
      ty = Math.max(8, Math.min(H - 8, ty));      // never render off the canvas
      placed.push(ty);

      if(Math.abs(ty - yy) > 2){                  // show which line a moved label belongs to
        g.strokeStyle = x.c; g.globalAlpha = 0.5;
        g.beginPath(); g.moveTo(W - padR, yy); g.lineTo(W - padR + 5, ty); g.stroke();
        g.globalAlpha = 1;
      }
      g.fillStyle = x.c;
      g.fillText(labelOf(x), W - padR + 6, ty);
    });
    lvWrap.classList.remove("hidden");
  }

  const lvEmpty = h("p",{class:"tiny muted", style:{lineHeight:1.85}},
    "Run an analysis and the levels appear here, plotted on real candles. "
    + "Changing the timeframe redraws the same levels over the new bars — seeing "
    + "where a stop sits on H4 versus M15 is most of the value.");
  const planEmpty = h("div",{},
    h("p",{class:"muted", style:{lineHeight:1.85}},
      "Pick an instrument and timeframe, then run the analysis. The model is given "
      + "this instrument's real ATR, swing points and moving averages and returns a "
      + "plan built on them — it is not asked to guess prices."),
    h("p",{class:"tiny muted", style:{lineHeight:1.85}},
      "Only instruments with genuine market data can be analysed. Anything without it "
      + "is excluded rather than analysed on generated prices."));

  /* ---------- analysis ---------- */
  const runBtn = h("button",{class:"chip on", style:{cursor:"pointer", padding:"10px 18px"}},
    "⚡ ANALYSE  ·  3 CREDITS");

  function priceRow(tag, cls, label, value, digits){
    return h("div",{class:"mk-lv"},
      h("span",{class:"mk-tag " + cls}, tag),
      h("span",{class:"muted"}, label),
      h("span",{class:"mk-px"}, value == null ? "—" : Number(value).toFixed(digits)));
  }

  function renderPlan(p){
    const digits = (p.entry != null && Math.abs(p.entry) < 20) ? 5 : 2;
    const box = h("div",{});

    box.appendChild(h("div",{class:"flex between center", style:{marginBottom:"4px"}},
      h("div",{class:"mk-bias " + p.bias}, p.bias),
      h("span",{class:"tiny muted"}, p.conviction + " conviction"
        + (p.rr_tp1 ? "  ·  " + p.rr_tp1 + "R to TP1" : ""))));
    box.appendChild(h("div",{class:"tiny muted", style:{marginBottom:"12px"}},
      p.symbol + " · " + p.timeframe + " · " + p.data_source + " data"));

    if(p.bias === "neutral"){
      box.appendChild(h("div",{class:"mk-warn"},
        "No setup worth taking right now — the model was told that returning "
        + "“neutral” is a valid answer rather than forcing a trade."));
    } else {
      box.appendChild(priceRow("ENTRY", "mk-t-entry", p.entry_type, p.entry, digits));
      box.appendChild(priceRow("STOP", "mk-t-sl", "invalidation", p.stop_loss, digits));
      box.appendChild(priceRow("TP1", "mk-t-tp", "first target", p.tp1, digits));
      box.appendChild(priceRow("TP2", "mk-t-tp", "second target", p.tp2, digits));
      box.appendChild(priceRow("TP3", "mk-t-tp", "third target", p.tp3, digits));

      /* Send straight to the trader's own MT5 terminal. Offered only when the
         plan has both an entry and a stop, and never for an inconsistent one —
         the levels flagged below are exactly the ones that must not be placed. */
      if(p.entry > 0 && p.stop_loss > 0 && !(p.problems || []).length){
        const send = h("button",{class:"chip", style:{cursor:"pointer", marginTop:"12px"}},
          "SEND TO MT5");
        const note = h("div",{class:"tiny muted",
          style:{marginTop:"6px", lineHeight:"1.75"}},
          "Queues it for your own terminal, which places it locally. Nothing is "
          + "placed unless MT5 is running with the bridge EA on.");
        send.addEventListener("click", async ()=>{
          send.disabled = true; send.textContent = "SENDING…";
          const r = await API.upost("/mt5bridge/signals", {
            symbol: p.symbol, side: p.bias === "long" ? "buy" : "sell",
            order_type: p.entry_type === "market" ? "market" : "limit",
            entry: p.entry, stop_loss: p.stop_loss,
            tp1: p.tp1 || 0, tp2: p.tp2 || 0, tp3: p.tp3 || 0,
            risk_pct: 0.5,
            source: "analysis " + p.symbol + " " + p.timeframe,
          });
          send.disabled = false; send.textContent = "SEND TO MT5";
          if(r.status === 401){ App.go("AUTH"); return; }
          if(r.ok){
            note.textContent = "Queued. Open MT5 BRIDGE to watch what your terminal does with it.";
            note.style.color = "var(--green)";
          } else {
            note.textContent = (r.data && r.data.error) || "Could not queue that trade.";
            note.style.color = "var(--red)";
          }
        });
        const paper = h("button",{class:"chip", style:{cursor:"pointer", marginTop:"12px",
                                                       marginLeft:"8px"}}, "PAPER TRADE IT");
        paper.addEventListener("click", async ()=>{
          paper.disabled = true; paper.textContent = "RECORDING…";
          const r = await API.upost("/paper/trades", {
            symbol: p.symbol, side: p.bias === "long" ? "buy" : "sell",
            entry: p.entry, stop_loss: p.stop_loss,
            tp1: p.tp1 || 0, tp2: p.tp2 || 0, tp3: p.tp3 || 0,
            source: "analysis " + p.symbol + " " + p.timeframe,
          });
          paper.disabled = false; paper.textContent = "PAPER TRADE IT";
          if(r.status === 401){ App.go("AUTH"); return; }
          if(r.ok){
            note.textContent = "Recorded. LIVE TRADES marks it against real prices "
              + "as they arrive — no money at risk.";
            note.style.color = "var(--green)";
          } else {
            note.textContent = (r.data && r.data.error) || "Could not record that.";
            note.style.color = "var(--red)";
          }
        });
        box.appendChild(send);
        box.appendChild(paper);
        box.appendChild(note);
      }
    }

    if((p.problems || []).length){
      box.appendChild(h("div",{class:"mk-warn"},
        "⚠ These levels are inconsistent — " + p.problems.join("; ")
        + ". Treat the plan as unreliable; do not trade it as given."));
    }

    if((p.rationale || []).length){
      box.appendChild(h("div",{class:"cs-tl", style:{marginTop:"16px"}}, "WHY"));
      p.rationale.forEach(r => box.appendChild(h("div",{class:"mk-why"}, "· " + r)));
    }
    if(p.invalidation){
      box.appendChild(h("div",{class:"cs-tl", style:{marginTop:"14px"}}, "INVALIDATED IF"));
      box.appendChild(h("div",{class:"mk-why"}, p.invalidation));
    }
    if(p.risk_note){
      box.appendChild(h("div",{class:"cs-tl", style:{marginTop:"14px"}}, "MAIN RISK"));
      box.appendChild(h("div",{class:"mk-why"}, p.risk_note));
    }
    if(p.data_note){
      box.appendChild(h("div",{style:{borderLeft:"2px solid var(--amber)",
        paddingLeft:"11px", color:"var(--amber)", fontSize:"10.5px",
        lineHeight:"1.8", marginTop:"14px"}}, p.data_note));
    }
    box.appendChild(h("div",{class:"mk-risk"},
      "This is a machine-generated reading of past price data, not advice and not a "
      + "signal. It has no knowledge of news, sessions or your account. Size to your "
      + "own risk and verify every level on the chart before acting."));
    return box;
  }

  runBtn.addEventListener("click", async ()=>{
    runBtn.disabled = true; runBtn.textContent = "READING THE CHART…";
    say("Loading real bars and analysing structure…");
    planHost.innerHTML = "";
    const r = await API.upost("/analysis/plan",
      {symbol: symSel.value, timeframe: tfSel.value});
    runBtn.disabled = false; runBtn.textContent = "⚡ ANALYSE  ·  3 CREDITS";
    if(r.status === 401){ App.go("AUTH"); return; }
    if(r.status === 402){
      say("Not enough credits — you need " + (r.data.needed || 3) + ".", "bad"); return;
    }
    if(!r.ok || !r.data || !r.data.ok){
      say((r.data && r.data.error) || "Analysis failed.", "bad"); return;
    }
    say("Charged " + (r.data.charged || 0) + " credits.", "good");
    planEmpty.classList.add("hidden");
    planHost.appendChild(renderPlan(r.data));
    if(r.data.bias !== "neutral"){
      lvEmpty.classList.add("hidden");
      lastPlan = r.data;
      refreshShot();
    } else {
      lvWrap.classList.add("hidden");
      tvShot.classList.add("hidden");
      shotNote.textContent = "";
      lvEmpty.classList.remove("hidden");
      lvEmpty.textContent = "No levels to plot — the model read this as neutral.";
    }
    App.refreshBalance();
  });

  fillTfs();          // also renders the first TradingView image

  root.appendChild(msg);
  root.appendChild(h("div",{class:"flex gap center",
    style:{marginBottom:"14px", flexWrap:"wrap"}},
    symSearch, instList,
    h("span",{class:"tiny muted"}, "ANALYSE"), symSel,
    h("span",{class:"tiny muted"}, "TIMEFRAME"), tfSel, runBtn));

  // Charts side by side — the TradingView chart to browse, ours to read the
  // levels off — with the reasoning full width underneath where it has room.
  root.appendChild(h("div",{class:"mk-grid"},
    panel("CHART", null, "live TradingView chart — symbol can also be changed on the chart",
      chartHost),
    panel("YOUR LEVELS ON THE PRICE", null,
      "TradingView chart with your entry, stop and targets drawn on it",
      tvShot,
      lvWrap,
      shotNote,
      lvEmpty)));
  root.appendChild(h("div",{class:"section-gap"}));
  root.appendChild(panel("AI TRADE PLAN", null,
    "entry, stop and three targets from real bars",
    planHost,
    planEmpty));
  return root;
};
