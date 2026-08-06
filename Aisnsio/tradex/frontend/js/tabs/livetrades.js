window.Tabs = window.Tabs || {};

/* LIVE TRADES — did the signals actually make money.

   Two columns of truth, deliberately kept apart:

     PAPER  every signal, marked against real prices that arrived after it was
            published. It answers "is the strategy any good", independently of
            whether a terminal happened to be running.

     LIVE   what MetaTrader actually did with it — placed, refused, or never
            collected. It answers "did the plumbing work".

   Conflating them is the usual dishonesty here: a strategy looks profitable
   because the losing signals were the ones the terminal missed. So results are
   reported in R — profit divided by the risk taken — which is the only unit
   that compares a gold trade to a EURUSD one, and the two tables never merge. */
Tabs.livetrades = async function(){
  const root = h("div",{style:{maxWidth:"1200px", margin:"0 auto"}});
  const msg  = h("div",{class:"tiny", style:{minHeight:"16px", margin:"6px 0 12px", lineHeight:"1.8"}});
  const say = (t, good)=>{ msg.textContent = t||""; msg.style.color = good ? "var(--green)" : "var(--red)"; };

  const settle = (p, fb)=> p.then(r => (r && r.ok ? r.data : fb)).catch(()=> fb);
  const [pap, sig] = await Promise.all([
    settle(API.uget("/paper/trades"), {trades:[], summary:{}}),
    settle(API.uget("/mt5bridge/signals?limit=200"), {signals:[]}),
  ]);

  const trades  = pap.trades || [];
  const s       = pap.summary || {};
  const signals = sig.signals || [];
  const open    = trades.filter(t => t.status === "open");
  const closed  = trades.filter(t => t.status !== "open");

  const px = v => (v == null ? "—" : (Math.abs(v) < 20 ? Number(v).toFixed(5) : Number(v).toFixed(2)));
  const rr = v => (v == null ? "—" : (v > 0 ? "+" : "") + Number(v).toFixed(2) + "R");
  const cls = v => (v == null ? "" : v > 0 ? "up" : v < 0 ? "down" : "");

  /* ---------- headline ---------- */
  const tiles = h("div",{class:"tiles"});
  const tile = (c,label,value,detail,dcls)=> h("div",{class:"tile "+c},
    h("span",{class:"tl"}, label), h("span",{class:"tv"}, String(value)),
    h("div",{class:"td "+(dcls||"")}, detail||""));

  tiles.appendChild(tile(s.total_r > 0 ? "g" : s.total_r < 0 ? "c" : "",
    "NET RESULT", s.closed ? rr(s.total_r) : "—",
    s.closed ? s.closed + " closed trades" : "nothing has closed yet",
    cls(s.total_r)));
  tiles.appendChild(tile("", "WIN RATE",
    s.win_rate == null ? "—" : s.win_rate + "%",
    s.closed ? (s.wins||0) + " won · " + (s.losses||0) + " lost" : "no closed trades"));
  tiles.appendChild(tile("v", "AVERAGE", s.avg_r == null ? "—" : rr(s.avg_r),
    "per trade, in risk units", cls(s.avg_r)));
  tiles.appendChild(tile("go", "PROFIT FACTOR",
    // Undefined, not infinite: nothing has lost yet, and a made-up number here
    // would be the most flattering one on the page.
    s.profit_factor == null ? "—" : s.profit_factor,
    s.profit_factor == null ? "needs at least one loss to mean anything"
                            : "gross win ÷ gross loss"));

  /* ---------- open positions ---------- */
  const openWrap = h("div",{});
  if(open.length){
    const t = h("table",{});
    t.appendChild(h("tr",{}, h("th",{},"OPENED"), h("th",{},"INSTRUMENT"), h("th",{},"SIDE"),
      h("th",{class:"num"},"ENTRY"), h("th",{class:"num"},"STOP"), h("th",{class:"num"},"NOW"),
      h("th",{class:"num"},"UNREALISED"), h("th",{},"")));
    open.forEach(t2=>{
      const close = h("button",{class:"chip warn", style:{cursor:"pointer"}}, "CLOSE");
      close.addEventListener("click", async ()=>{
        const r = await API.upost("/paper/trades/"+t2.id+"/close", {});
        if(r.ok){ say("Closed at " + px(r.data.exit_price) + " (" + rr(r.data.pnl_r) + ").", true); App.go("LIVE TRADES"); }
        else say((r.data && r.data.error) || "Could not close that.");
      });
      t.appendChild(h("tr",{},
        h("td",{class:"muted tiny"}, new Date(t2.opened*1000).toLocaleString()),
        h("td",{}, t2.symbol),
        h("td",{class: t2.side === "buy" ? "pos" : "neg"}, (t2.side||"").toUpperCase()),
        h("td",{class:"num"}, px(t2.entry)),
        h("td",{class:"num"}, px(t2.stop_loss)),
        h("td",{class:"num"}, px(t2.last_price)),
        h("td",{class:"num " + cls(t2.unrealised_r)}, rr(t2.unrealised_r)),
        h("td",{}, close)));
    });
    openWrap.appendChild(t);
  } else {
    openWrap.appendChild(h("p",{class:"muted", style:{lineHeight:1.85}},
      "No open positions. Every trade you send to MT5 is recorded here "
      + "automatically, so you can see what it made whether or not your terminal "
      + "was running."));
  }

  /* ---------- closed ---------- */
  const closedWrap = h("div",{});
  if(closed.length){
    const t = h("table",{});
    t.appendChild(h("tr",{}, h("th",{},"CLOSED"), h("th",{},"INSTRUMENT"), h("th",{},"SIDE"),
      h("th",{class:"num"},"ENTRY"), h("th",{class:"num"},"EXIT"), h("th",{},"WHY"),
      h("th",{class:"num"},"RESULT")));
    closed.slice(0,40).forEach(t2=>{
      const why = {stop:"stopped out", tp1:"target 1", tp2:"target 2",
                   tp3:"target 3", manual:"closed by you"}[t2.exit_reason] || t2.exit_reason;
      t.appendChild(h("tr",{},
        h("td",{class:"muted tiny"}, t2.closed ? new Date(t2.closed*1000).toLocaleString() : "—"),
        h("td",{}, t2.symbol),
        h("td",{class: t2.side === "buy" ? "pos" : "neg"}, (t2.side||"").toUpperCase()),
        h("td",{class:"num"}, px(t2.entry)),
        h("td",{class:"num"}, px(t2.exit_price)),
        h("td",{class:"muted tiny"}, why),
        h("td",{class:"num " + cls(t2.pnl_r)}, rr(t2.pnl_r))));
    });
    closedWrap.appendChild(t);
  } else {
    closedWrap.appendChild(h("p",{class:"muted", style:{lineHeight:1.85}},
      "Nothing has closed yet. A trade closes when price reaches its stop or one "
      + "of its targets — measured on bars that arrived after it was opened, never "
      + "the bar it opened on."));
  }

  /* ---------- what MT5 actually did ---------- */
  const liveWrap = h("div",{});
  if(signals.length){
    const badge = {placed:"ok", pending:"warn", delivered:"warn",
                   rejected:"bad", expired:"mute", cancelled:"mute"};
    const t = h("table",{});
    t.appendChild(h("tr",{}, h("th",{},"SENT"), h("th",{},"INSTRUMENT"), h("th",{},"SIDE"),
      h("th",{},"TERMINAL"), h("th",{},"TICKET")));
    signals.slice(0,40).forEach(x=>{
      t.appendChild(h("tr",{},
        h("td",{class:"muted tiny"}, new Date(x.created*1000).toLocaleString()),
        h("td",{}, x.symbol),
        h("td",{class: x.side === "buy" ? "pos" : "neg"}, (x.side||"").toUpperCase()),
        h("td",{}, h("span",{class:"badge " + (badge[x.status]||"mute")}, x.status),
          x.note ? h("div",{class:"tiny muted", style:{marginTop:"4px", lineHeight:"1.7"}}, x.note) : ""),
        h("td",{class:"mono tiny muted"}, x.tickets || "—")));
    });
    liveWrap.appendChild(t);
  } else {
    liveWrap.appendChild(h("p",{class:"muted", style:{lineHeight:1.85}},
      "No trades have been sent to a terminal yet. Set one up on MT5 BRIDGE, then "
      + "send a plan from AI MARKET ANALYSIS."));
  }

  root.appendChild(h("div",{style:{margin:"4px 0 18px"}},
    h("h1",{}, "Live trades"),
    h("p",{class:"muted", style:{marginTop:"5px", maxWidth:"680px"}},
      "Every signal is marked against real prices that arrived after it was "
      + "published, so these are results, not a backtest. Measured in R — profit "
      + "divided by the risk taken — because that is the only unit that compares "
      + "one instrument to another.")));
  root.appendChild(msg);
  root.appendChild(tiles);
  root.appendChild(panel("OPEN POSITIONS", null,
    "marked against the latest bar", openWrap));
  root.appendChild(panel("CLOSED", null,
    "when one bar covers both the stop and a target, the stop is taken — without "
    + "tick data the order is unknowable, and assuming the good one would flatter these numbers",
    closedWrap));
  root.appendChild(panel("WHAT YOUR TERMINAL DID", null,
    "kept separate from the results above, so a strategy cannot look good because "
    + "the losing signals were the ones your terminal missed", liveWrap));
  return root;
};
