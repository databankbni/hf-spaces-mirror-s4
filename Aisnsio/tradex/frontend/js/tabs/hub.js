window.Tabs = window.Tabs || {};

/* Strategy Hub: licence a strategy the admin already built instead of paying to
   reconstruct one. A licence is a monthly credit charge; the code and the
   TradingView request unlock while it is active. */
Tabs.hub = async function(){
  if(!document.getElementById("tx-hub-css")){
    const st=document.createElement("style"); st.id="tx-hub-css";
    st.textContent =
      ".hub-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:14px}"+
      ".hub-card{border:1px solid var(--panel-line);border-radius:12px;padding:15px 16px;"+
        "background:linear-gradient(180deg,rgba(9,16,32,.72),rgba(5,9,19,.72));display:flex;"+
        "flex-direction:column;gap:9px}"+
      ".hub-card.on{border-color:var(--panel-line-hot);box-shadow:var(--neon-soft)}"+
      ".hub-card h4{margin:0;font-size:14px;color:var(--white);letter-spacing:.06em}"+
      ".hub-sum{font-size:11px;color:var(--txt-dim);line-height:1.7;flex:1}"+
      ".hub-meta{display:flex;gap:8px;flex-wrap:wrap;align-items:center}"+
      ".hub-tag{font-size:8.5px;letter-spacing:.16em;border:1px solid var(--panel-line);"+
        "border-radius:12px;padding:3px 9px;color:var(--txt-dim);text-transform:uppercase}"+
      ".hub-price{font-size:18px;color:var(--cyan);text-shadow:0 0 10px rgba(61,225,196,.35)}"+
      ".hub-code{background:rgba(3,8,16,.85);border:1px solid var(--panel-line);border-radius:8px;"+
        "padding:12px;font-size:11px;line-height:1.65;white-space:pre;overflow:auto;max-height:420px}"+
      ".hub-lic{font-size:10px;letter-spacing:.14em;text-transform:uppercase}"+
      ".hub-lic.ok{color:var(--green)}.hub-lic.no{color:var(--txt-faint)}";
    document.head.appendChild(st);
  }

  const root = h("div",{style:{maxWidth:"1100px", margin:"0 auto"}});
  const msg  = h("div",{class:"tiny", style:{minHeight:"16px", margin:"6px 0 12px"}});
  const view = h("div",{});

  const say = (t, good)=>{ msg.textContent = t || "";
    msg.style.color = good ? "var(--green)" : "var(--red)"; };

  const days = ts => {
    if(!ts) return "";
    const d = Math.ceil((ts*1000 - Date.now()) / 86400000);
    return d > 0 ? d + " day" + (d===1?"":"s") + " left" : "expired";
  };

  async function loadList(){
    view.innerHTML = "";
    view.appendChild(h("div",{class:"tiny", style:{padding:"32px", textAlign:"center"}}, "loading…"));
    const { ok, data } = await API.uget("/hub/strategies");
    view.innerHTML = "";
    if(!ok){ view.appendChild(h("div",{class:"panel"}, "Could not load the library.")); return; }

    const list = data.strategies || [];
    if(!list.length){
      view.appendChild(panel("STRATEGY LIBRARY", null, "nothing published yet",
        h("p",{class:"muted", style:{lineHeight:1.85}},
          "No strategies have been published yet. When one is, it appears here and you can "
          + "licence it for a monthly credit fee instead of building your own.")));
      return;
    }

    const grid = h("div",{class:"hub-grid"});
    list.forEach(s=>{
      const lic = s.license;
      const active = lic && lic.status === "active";
      const open = h("button",{class:"chip" + (active ? " on" : ""), style:{cursor:"pointer"}},
        active ? "OPEN →" : "VIEW & SUBSCRIBE →");
      open.addEventListener("click", ()=> loadOne(s.id));
      grid.appendChild(h("div",{class:"hub-card" + (active ? " on" : "")},
        h("div",{class:"hub-meta"},
          h("span",{class:"hub-tag"}, s.platform || "pine"),
          s.has_tradingview ? h("span",{class:"hub-tag"}, "tradingview") : "",
          !s.published ? h("span",{class:"hub-tag", style:{color:"var(--amber)"}}, "draft") : ""),
        h("h4",{}, s.name),
        h("div",{class:"hub-sum"}, s.summary || ""),
        h("div",{class:"flex between center"},
          h("div",{},
            h("span",{class:"hub-price"}, String(s.price_credits)),
            h("span",{class:"tiny muted"}, " credits / " + (data.period_days||30) + "d"),
            // Both prices on the card: the choice between renting and owning is
            // the first thing someone weighs, and it should not need a click.
            s.purchase_credits > 0
              ? h("span",{class:"tiny muted"}, "  ·  own it for " + s.purchase_credits + " credits")
              : ""),
          h("span",{class:"hub-lic " + (s.owned ? "ok" : active ? "ok" : "no")},
            s.owned ? "owned" : active ? days(lic.renews_at) : "")),
        open));
    });
    view.appendChild(panel("STRATEGY LIBRARY", null,
      "subscribe monthly to run a ready-made strategy, or buy its source outright", grid));
  }

  async function loadOne(sid){
    view.innerHTML = "";
    view.appendChild(h("div",{class:"tiny", style:{padding:"32px", textAlign:"center"}}, "loading…"));
    const { ok, data } = await API.uget("/hub/strategies/" + encodeURIComponent(sid));
    view.innerHTML = "";
    if(!ok){ view.appendChild(h("div",{class:"panel"}, data.error || "Not found.")); return; }

    const back = h("button",{class:"chip", style:{cursor:"pointer"}}, "← ALL STRATEGIES");
    back.addEventListener("click", loadList);

    const lic = data.license;
    const active = lic && lic.status === "active";
    const bodyEls = [];

    bodyEls.push(h("div",{class:"hub-meta"},
      h("span",{class:"hub-tag"}, data.platform || "pine"),
      ...(String(data.tags||"").split(",").filter(Boolean)
        .map(t=>h("span",{class:"hub-tag"}, t.trim())))));
    if(data.description) bodyEls.push(h("p",{class:"muted", style:{lineHeight:1.85}}, data.description));

    /* Source is shown to owners only. A subscription buys the right to run the
       strategy on TradingView, never the code — otherwise one month's credits
       would buy it outright and the licence would never renew. */
    if(data.owned && data.code){
      const copy = h("button",{class:"chip", style:{cursor:"pointer"}}, "COPY CODE");
      copy.addEventListener("click", ()=>{
        navigator.clipboard.writeText(data.code).then(
          ()=>say("Copied to your clipboard.", true), ()=>say("Copy failed."));
      });
      const dl = h("button",{class:"chip", style:{cursor:"pointer"}}, "DOWNLOAD");
      dl.addEventListener("click", ()=>{
        const ext = data.platform === "mt5" ? ".mq5"
                  : data.platform === "ninjatrader" ? ".cs" : ".pine";
        const a = document.createElement("a");
        a.href = URL.createObjectURL(new Blob([data.code], {type:"text/plain"}));
        a.download = (data.name || "strategy").replace(/\W+/g,"_") + ext;
        a.click(); URL.revokeObjectURL(a.href);
      });
      bodyEls.push(h("div",{class:"hub-lic ok", style:{margin:"4px 0 10px"}},
        "PURCHASED · the source is yours"));
      bodyEls.push(h("div",{class:"flex gap", style:{margin:"10px 0"}}, copy, dl));
      bodyEls.push(h("div",{class:"hub-code"}, data.code));
    }

    if(active){
      bodyEls.push(h("div",{class:"hub-lic ok", style:{margin:"4px 0 10px"}},
        "LICENSED · " + days(lic.renews_at)
        + (lic.auto_renew ? " · renews automatically" : " · will not renew")));

      // TradingView username — handed to whoever manages chart access.
      const tvIn = h("input",{class:"f", placeholder:"your TradingView username",
        value: lic.tv_username || "", style:{maxWidth:"280px"}});
      const tvBtn = h("button",{class:"chip", style:{cursor:"pointer"}}, "REQUEST ACCESS");
      tvBtn.addEventListener("click", async ()=>{
        const v = (tvIn.value||"").trim();
        if(!v){ say("Enter your TradingView username first."); return; }
        const r = await API.upost("/hub/strategies/"+sid+"/tradingview", {tv_username:v});
        if(r.ok){ say("Sent. Access is granted to “"+v+"” shortly.", true); loadOne(sid); }
        else say((r.data && r.data.error) || "Could not save that.");
      });
      if(data.has_tradingview){
        bodyEls.push(h("div",{class:"field"},
          h("label",{class:"fl"}, "TRADINGVIEW ACCESS"),
          h("div",{class:"flex gap center"}, tvIn, tvBtn,
            h("span",{class:"tiny muted"},
              lic.tv_access === "granted" ? "✓ granted"
              : lic.tv_access === "pending" ? "pending — being processed"
              : lic.tv_access === "revoked" ? "revoked" : ""))));
      }

      const cancel = h("button",{class:"chip warn", style:{cursor:"pointer"}},
        lic.auto_renew ? "CANCEL RENEWAL" : "RENEWAL OFF");
      if(lic.auto_renew) cancel.addEventListener("click", async ()=>{
        if(!confirm("Stop auto-renewal? You keep access until "
                    + new Date(lic.renews_at*1000).toLocaleDateString() + ".")) return;
        const r = await API.upost("/hub/strategies/"+sid+"/cancel", {});
        if(r.ok){ say("Renewal cancelled — access continues until the paid month ends.", true); loadOne(sid); }
      });
      bodyEls.push(h("div",{style:{marginTop:"12px"}}, cancel));
    } else {
      bodyEls.push(h("div",{class:"flex between center", style:{margin:"12px 0"}},
        h("div",{},
          h("span",{class:"hub-price"}, String(data.price_credits)),
          h("span",{class:"tiny muted"}, " credits / " + (data.period_days||30) + " days"))));
      const tvIn = h("input",{class:"f", placeholder:"TradingView username (optional)",
        style:{maxWidth:"280px"}});
      const sub = h("button",{class:"chip on", style:{cursor:"pointer", padding:"10px 20px"}},
        "SUBSCRIBE · " + data.price_credits + " CREDITS");
      sub.addEventListener("click", async ()=>{
        sub.disabled = true; sub.textContent = "SUBSCRIBING…";
        const r = await API.upost("/hub/strategies/"+sid+"/subscribe",
                                  {tv_username: (tvIn.value||"").trim()});
        sub.disabled = false;
        if(r.status === 401){ App.go("AUTH"); return; }
        if(r.status === 402){
          say("Not enough credits — you need " + r.data.needed + " and have " + r.data.balance + ".");
          sub.textContent = "SUBSCRIBE · " + data.price_credits + " CREDITS";
          return;
        }
        if(r.ok){ say("Subscribed — TradingView access is being set up.", true); App.refreshBalance(); loadOne(sid); }
        else { say((r.data && r.data.error) || "Could not subscribe.");
               sub.textContent = "SUBSCRIBE · " + data.price_credits + " CREDITS"; }
      });
      if(data.has_tradingview) bodyEls.push(h("div",{class:"field"},
        h("label",{class:"fl"}, "TRADINGVIEW USERNAME"), tvIn));
      bodyEls.push(sub);
      if(data.locked_reason) bodyEls.push(h("div",{class:"tiny muted",
        style:{marginTop:"10px"}}, data.locked_reason));
    }

    /* Buying the source is offered separately from subscribing, and stays on
       offer to existing subscribers — the two are different products. */
    if(!data.owned && data.purchase_credits > 0){
      const buy = h("button",{class:"chip", style:{cursor:"pointer", padding:"10px 20px"}},
        "PURCHASE THE CODE · " + data.purchase_credits + " CREDITS");
      const reset = ()=>{ buy.disabled = false;
        buy.textContent = "PURCHASE THE CODE · " + data.purchase_credits + " CREDITS"; };
      buy.addEventListener("click", async ()=>{
        if(!confirm("Buy the source of \u201c" + (data.name||"this strategy")
                    + "\u201d for " + data.purchase_credits + " credits? This is a "
                    + "one-off charge and the code stays yours.")) return;
        buy.disabled = true; buy.textContent = "PURCHASING\u2026";
        const r = await API.upost("/hub/strategies/"+sid+"/purchase", {});
        if(r.status === 401){ App.go("AUTH"); return; }
        if(r.status === 402){
          say("Not enough credits — you need " + r.data.needed + " and have " + r.data.balance + ".");
          reset(); return;
        }
        if(r.ok){ say("Purchased — the source is below and stays yours.", true);
                  App.refreshBalance(); loadOne(sid); }
        else { say((r.data && r.data.error) || "Could not complete the purchase."); reset(); }
      });
      bodyEls.push(h("div",{style:{marginTop:"14px", paddingTop:"14px",
                                   borderTop:"1px solid var(--panel-line)"}},
        h("div",{class:"tiny muted", style:{marginBottom:"8px", lineHeight:"1.75"}},
          data.code_locked_reason || ""),
        buy));
    } else if(!data.owned && data.code_locked_reason){
      bodyEls.push(h("div",{class:"tiny muted",
        style:{marginTop:"14px", lineHeight:"1.75"}}, data.code_locked_reason));
    }

    view.appendChild(h("div",{style:{marginBottom:"12px"}}, back));
    view.appendChild(panel(data.name, null, data.summary || "", ...bodyEls));
  }

  root.appendChild(msg);
  root.appendChild(view);
  await loadList();
  return root;
};
