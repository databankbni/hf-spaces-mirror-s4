window.Tabs = window.Tabs || {};

/* MT5 BRIDGE — trades this platform publishes, placed on the trader's own terminal.

   The honesty of this page is the point. TradeX never touches a broker account:
   the Expert Advisor runs on the trader's machine, pulls signals, and places them
   there. Every screen here says so plainly, and the status of a queued trade is
   reported as it really is — including "your terminal never collected it". */
Tabs.mt5 = async function(){
  if(!document.getElementById("tx-mt5-css")){
    const st = document.createElement("style"); st.id = "tx-mt5-css";
    st.textContent =
      ".m5-tok{display:flex;gap:10px;align-items:center;padding:11px 0;"+
        "border-bottom:1px solid rgba(61,225,196,.07);flex-wrap:wrap}"+
      ".m5-dot{width:8px;height:8px;border-radius:50%;flex:0 0 auto}"+
      ".m5-on{background:var(--green);box-shadow:0 0 8px var(--green)}"+
      ".m5-off{background:var(--txt-dim)}"+
      ".m5-raw{font-family:var(--mono,monospace);font-size:12px;word-break:break-all;"+
        "background:rgba(3,8,16,.85);border:1px solid var(--cyan);border-radius:8px;"+
        "padding:12px;color:var(--cyan);line-height:1.7}"+
      ".m5-st{font-size:9px;letter-spacing:.14em;text-transform:uppercase;"+
        "padding:3px 9px;border-radius:10px;white-space:nowrap}"+
      ".m5-pending{background:rgba(245,158,11,.14);color:var(--amber)}"+
      ".m5-placed{background:rgba(34,197,94,.14);color:var(--green)}"+
      ".m5-bad{background:rgba(244,63,94,.15);color:var(--red)}"+
      ".m5-dim{background:rgba(148,163,184,.12);color:var(--txt-dim)}";
    document.head.appendChild(st);
  }

  const root = h("div",{style:{maxWidth:"1080px", margin:"0 auto"}});
  const msg  = h("div",{class:"tiny", style:{minHeight:"16px", margin:"6px 0 12px", lineHeight:"1.8"}});
  const say = (t, good)=>{
    msg.textContent = t || "";
    msg.style.color = good ? "var(--green)" : "var(--red)";
  };

  const tokWrap = h("div",{});
  const sigWrap = h("div",{});

  /* ---------- how it works ---------- */
  const explain = panel("MT5 BRIDGE", null,
    "trades placed on your own terminal, by you",
    h("p",{class:"muted", style:{lineHeight:1.9}},
      "TradeX does not connect to your broker and never holds your login. You run a "
      + "small Expert Advisor on your own MetaTrader 5; it collects the trades you "
      + "queue here and places them locally, using your own risk settings. Close the "
      + "terminal and nothing trades."),
    h("ol",{class:"muted", style:{lineHeight:2.0, paddingLeft:"20px", fontSize:"12px"}},
      h("li",{}, "Create a bridge token below and copy it."),
      h("li",{}, "In MT5: Tools → Options → Expert Advisors → tick ",
        h("b",{}, "Allow WebRequest for listed URL"), " and add ",
        h("code",{}, location.origin), "."),
      h("li",{}, "Put ", h("b",{}, "TradeXBridge.mq5"), " in MQL5/Experts, compile it (F7), "
        + "and drag it onto any chart."),
      h("li",{}, "Paste the token into ", h("b",{}, "BridgeToken"), ". Leave ",
        h("b",{}, "AllowTrading"), " off until this page shows the terminal connected."),
      h("li",{}, "Send a plan from AI MARKET ANALYSIS, or queue one below.")),
    h("div",{class:"flex gap", style:{marginTop:"6px", flexWrap:"wrap"}},
      h("a",{href:"/api/mt5bridge/client?platform=mt5", download:"TradeXBridge.mq5",
             class:"chip"}, "DOWNLOAD FOR METATRADER 5"),
      h("a",{href:"/api/mt5bridge/client?platform=ninjatrader", download:"TradeXBridgeNT.cs",
             class:"chip"}, "DOWNLOAD FOR NINJATRADER")),
    h("div",{class:"tiny muted", style:{marginTop:"8px", lineHeight:"1.75"}},
      "Trading a Tradovate or Rithmic account? Use the NinjaTrader client — "
      + "NinjaTrader connects to both as brokers, so the order is routed on your "
      + "own connection and TradeX never holds a credential for either."));

  /* ---------- tokens ---------- */
  async function loadTokens(){
    const { ok, data } = await API.uget("/mt5bridge/tokens");
    const list = (ok && data && data.tokens) || [];
    tokWrap.innerHTML = "";

    const platSel = h("select",{class:"f", style:{maxWidth:"320px"}},
      h("option",{value:"mt5"}, "MetaTrader 5"),
      h("option",{value:"ninjatrader"}, "NinjaTrader — incl. Tradovate & Rithmic"));
    const mk = h("button",{class:"chip on", style:{cursor:"pointer"}}, "+ NEW BRIDGE TOKEN");
    mk.addEventListener("click", async ()=>{
      mk.disabled = true;
      const r = await API.upost("/mt5bridge/tokens",
                                {label:"My terminal", platform: platSel.value});
      mk.disabled = false;
      if(r.status === 401){ App.go("AUTH"); return; }
      if(!r.ok || !r.data || !r.data.token){
        say((r.data && r.data.error) || "Could not create a token."); return;
      }
      // Shown once, deliberately: only the hash is stored, so we genuinely
      // cannot show it again — and saying that prevents a support ticket.
      tokWrap.insertBefore(h("div",{style:{margin:"12px 0"}},
        h("div",{class:"tiny", style:{marginBottom:"6px", color:"var(--amber)"}},
          "Copy this now — it is not shown again."),
        h("div",{class:"m5-raw"}, r.data.token)), tokWrap.firstChild);
      say("Token created. Paste it into the EA's BridgeToken input.", true);
      loadTokens();
    });

    if(!list.length){
      tokWrap.appendChild(h("p",{class:"muted", style:{lineHeight:1.85}},
        "No terminal is paired yet. Create a token to connect one."));
    }
    list.forEach(t=>{
      const del = h("button",{class:"chip warn", style:{cursor:"pointer"}}, "REVOKE");
      del.addEventListener("click", async ()=>{
        if(!confirm("Revoke this token? The terminal using it stops receiving trades.")) return;
        const r = await API.udel("/mt5bridge/tokens/" + t.id);
        if(r.ok){ say("Revoked.", true); loadTokens(); }
      });
      tokWrap.appendChild(h("div",{class:"m5-tok"},
        h("span",{class:"m5-dot " + (t.connected ? "m5-on" : "m5-off"),
                  title: t.connected ? "connected" : "not connected"}),
        h("b",{style:{minWidth:"120px"}}, t.label || "terminal"),
        h("span",{class:"badge mute"}, t.platform_label || "MetaTrader 5"),
        h("span",{class:"tiny muted"}, "…" + t.hint),
        h("span",{class:"tiny muted"},
          t.connected ? ("connected" + (t.account ? " · account " + t.account : ""))
          : t.last_seen ? ("last seen " + new Date(t.last_seen*1000).toLocaleString())
          : "never connected — start MT5 and check the WebRequest URL"),
        h("span",{style:{flex:"1"}}), del));
    });
    tokWrap.appendChild(h("div",{class:"field", style:{marginTop:"12px"}},
      h("label",{class:"fl"}, "PLATFORM"), platSel));
    tokWrap.appendChild(h("div",{}, mk));
  }

  /* ---------- queued trades ---------- */
  const STATUS = {
    pending:   ["m5-pending", "waiting for your terminal"],
    delivered: ["m5-pending", "collected by your terminal"],
    placed:    ["m5-placed",  "placed"],
    rejected:  ["m5-bad",     "refused"],
    expired:   ["m5-dim",     "expired"],
    cancelled: ["m5-dim",     "cancelled"],
  };

  async function loadSignals(){
    const { ok, data } = await API.uget("/mt5bridge/signals");
    const list = (ok && data && data.signals) || [];
    sigWrap.innerHTML = "";
    if(!list.length){
      sigWrap.appendChild(h("p",{class:"muted", style:{lineHeight:1.85}},
        "No trades sent yet. Run an analysis on AI MARKET ANALYSIS and use "
        + "SEND TO MT5, or queue one manually below."));
      return;
    }
    const t = h("table",{});
    t.appendChild(h("tr",{}, h("th",{},"WHEN"), h("th",{},"INSTRUMENT"), h("th",{},"SIDE"),
      h("th",{class:"num"},"ENTRY"), h("th",{class:"num"},"STOP"), h("th",{},"STATUS"), h("th",{},"")));
    list.forEach(s=>{
      const [cls, label] = STATUS[s.status] || ["m5-dim", s.status];
      const act = h("td",{});
      if(s.status === "pending"){
        const c = h("button",{class:"chip warn", style:{cursor:"pointer"}}, "CANCEL");
        c.addEventListener("click", async ()=>{
          const r = await API.udel("/mt5bridge/signals/" + s.id);
          if(r.ok){ say("Cancelled.", true); loadSignals(); }
          else say((r.data && r.data.error) || "Could not cancel.");
        });
        act.appendChild(c);
      }
      t.appendChild(h("tr",{},
        h("td",{class:"muted tiny"}, new Date(s.created*1000).toLocaleString()),
        h("td",{}, s.symbol),
        h("td",{class: s.side === "buy" ? "pos" : "neg"}, s.side.toUpperCase()),
        h("td",{class:"num"}, String(s.entry)),
        h("td",{class:"num"}, String(s.stop_loss)),
        h("td",{}, h("span",{class:"m5-st " + cls}, label),
          s.note ? h("div",{class:"tiny muted", style:{marginTop:"4px", lineHeight:"1.7"}}, s.note) : "",
          s.tickets ? h("div",{class:"tiny muted", style:{marginTop:"4px"}}, "ticket " + s.tickets) : ""),
        act));
    });
    sigWrap.appendChild(t);
  }

  /* ---------- queue one by hand ---------- */
  const f = {};
  const fld = (name, label, ph, opts)=>{
    const el = h("input", Object.assign({class:"f", placeholder:ph}, (opts||{})));
    f[name] = el;
    return h("div",{class:"field"}, h("label",{class:"fl"}, label), el);
  };
  const sideSel = h("select",{class:"f"},
    h("option",{value:"buy"}, "BUY"), h("option",{value:"sell"}, "SELL"));
  const sendBtn = h("button",{class:"chip on", style:{cursor:"pointer"}}, "SEND TO MT5");
  sendBtn.addEventListener("click", async ()=>{
    const body = {
      symbol: (f.symbol.value||"").trim().toUpperCase(),
      side: sideSel.value,
      order_type: "market",
      entry: parseFloat(f.entry.value),
      stop_loss: parseFloat(f.sl.value),
      tp1: parseFloat(f.tp1.value) || 0,
      tp2: parseFloat(f.tp2.value) || 0,
      tp3: parseFloat(f.tp3.value) || 0,
      risk_pct: parseFloat(f.risk.value) || 0.5,
      source: "manual",
    };
    sendBtn.disabled = true;
    const r = await API.upost("/mt5bridge/signals", body);
    sendBtn.disabled = false;
    if(r.status === 401){ App.go("AUTH"); return; }
    if(r.ok){ say("Queued — your terminal collects it within a few seconds.", true); loadSignals(); }
    else say((r.data && r.data.error) || "Could not queue that trade.");
  });

  root.appendChild(msg);
  root.appendChild(explain);
  root.appendChild(panel("YOUR TERMINALS", null, "which machines can receive trades", tokWrap));
  root.appendChild(panel("SEND A TRADE", null,
    "the stop is required — this platform will not send a trade without one",
    h("div",{class:"ad-row"},
      h("div",{style:{flex:"1"}}, fld("symbol","INSTRUMENT","EURUSD")),
      h("div",{style:{flex:"1"}}, h("div",{class:"field"},
        h("label",{class:"fl"}, "SIDE"), sideSel))),
    h("div",{class:"ad-row"},
      h("div",{style:{flex:"1"}}, fld("entry","ENTRY","1.1535",{type:"number", step:"any"})),
      h("div",{style:{flex:"1"}}, fld("sl","STOP LOSS","1.1519",{type:"number", step:"any"})),
      h("div",{style:{flex:"1"}}, fld("risk","RISK %","0.5",{type:"number", step:"any"}))),
    h("div",{class:"ad-row"},
      h("div",{style:{flex:"1"}}, fld("tp1","TP1","1.1550",{type:"number", step:"any"})),
      h("div",{style:{flex:"1"}}, fld("tp2","TP2","optional",{type:"number", step:"any"})),
      h("div",{style:{flex:"1"}}, fld("tp3","TP3","optional",{type:"number", step:"any"}))),
    sendBtn));
  root.appendChild(panel("SENT TRADES", null, "what your terminal did with them", sigWrap));

  await loadTokens();
  await loadSignals();
  return root;
};
