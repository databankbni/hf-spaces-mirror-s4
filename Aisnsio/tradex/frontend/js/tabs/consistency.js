window.Tabs = window.Tabs || {};

/* Prop-firm consistency & payout tracker.
   Ported from the standalone APEX tracker into the TradeX shell — same maths,
   the site's own panels, colours and mono type instead of a second design.

   The rule it models: your best single day must stay under a set share of total
   profit (50% by default). Logging a big day therefore RAISES the profit you
   need overall, which is the part traders get caught by, so the tracker is
   built around showing that number rather than a pass/fail badge. */
Tabs.consistency = async function(){
  if(!document.getElementById("tx-cons-css")){
    const st = document.createElement("style"); st.id = "tx-cons-css";
    st.textContent =
      ".cs-hero{display:grid;grid-template-columns:1.1fr 1fr;gap:26px}"+
      "@media(max-width:720px){.cs-hero{grid-template-columns:1fr}}"+
      ".cs-num{font-size:52px;font-weight:700;line-height:1;letter-spacing:-.02em;"+
        "margin:6px 0 8px;color:var(--white);text-shadow:0 0 18px rgba(61,225,196,.25)}"+
      ".cs-chip{display:inline-flex;align-items:center;gap:7px;font-size:10.5px;font-weight:600;"+
        "letter-spacing:.14em;padding:6px 13px;border-radius:999px;text-transform:uppercase}"+
      ".cs-dot{width:7px;height:7px;border-radius:50%;background:currentColor}"+
      ".cs-good{background:rgba(34,197,94,.14);color:var(--green)}"+
      ".cs-warn{background:rgba(245,181,74,.16);color:var(--amber)}"+
      ".cs-crit{background:rgba(244,63,94,.15);color:var(--red)}"+
      ".cs-track{position:relative;height:13px;background:rgba(61,225,196,.10);"+
        "border:1px solid var(--panel-line);border-radius:7px;margin-top:16px}"+
      ".cs-fill{position:absolute;left:0;top:0;bottom:0;border-radius:7px;transition:width .25s,background .25s}"+
      ".cs-limit{position:absolute;top:-5px;bottom:-5px;width:2px;background:var(--white);opacity:.7}"+
      ".cs-tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}"+
      ".cs-tile{border:1px solid var(--panel-line);border-radius:10px;padding:12px 14px;background:rgba(8,16,32,.45)}"+
      ".cs-tl{font-size:8.5px;letter-spacing:.2em;color:var(--txt-faint);text-transform:uppercase}"+
      ".cs-tv{font-size:21px;color:var(--white);margin-top:6px}"+
      ".cs-tv.pos{color:var(--green)}.cs-tv.neg{color:var(--red)}"+
      ".cs-td{font-size:9.5px;color:var(--txt-dim);margin-top:4px}"+
      ".cs-check{display:grid;grid-template-columns:22px 1fr auto;gap:10px;align-items:center;"+
        "padding:9px 0;border-bottom:1px solid rgba(61,225,196,.07);font-size:11.5px}"+
      ".cs-ci{width:18px;height:18px;border-radius:50%;display:grid;place-items:center;font-size:11px}"+
      ".cs-ok{background:rgba(34,197,94,.16);color:var(--green)}"+
      ".cs-no{background:rgba(244,63,94,.15);color:var(--red)}"+
      ".cs-man{background:rgba(61,225,196,.10);color:var(--txt-dim)}"+
      ".cs-cv{color:var(--txt-dim);font-size:11px}"+
      ".cs-in{background:rgba(4,10,20,.7);border:1px solid var(--panel-line);color:var(--txt);"+
        "padding:6px 9px;border-radius:6px;font-family:var(--font);font-size:11.5px;width:100%}"+
      ".cs-in:focus{outline:none;border-color:var(--panel-line-hot)}"+
      ".cs-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}"+
      ".cs-pill{font-size:8px;letter-spacing:.12em;padding:2px 7px;border-radius:10px;margin-left:6px;"+
        "text-transform:uppercase}"+
      ".cs-pill-best{background:rgba(61,225,196,.14);color:var(--cyan)}"+
      ".cs-pill-break{background:rgba(244,63,94,.16);color:var(--red)}"+
      ".cs-rm{background:transparent;border:1px solid var(--panel-line);color:var(--txt-faint);"+
        "border-radius:6px;width:24px;height:24px;cursor:pointer;font-size:13px;line-height:1}"+
      ".cs-rm:hover{color:var(--red);border-color:rgba(244,63,94,.5)}"+
      ".cs-next{border-left:2px solid var(--cyan);padding-left:12px;line-height:1.85;"+
        "font-size:11.5px;color:var(--txt-dim)}"+
      ".cs-next b{color:var(--white)}"+
      ".cs-cal{display:grid;grid-template-columns:repeat(7,1fr);gap:5px}"+
      ".cs-cal-h{font-size:8.5px;letter-spacing:.16em;color:var(--txt-faint);text-align:center;"+
        "padding-bottom:4px;text-transform:uppercase}"+
      ".cs-cell{aspect-ratio:1;border:1px solid var(--panel-line);border-radius:8px;padding:5px 6px;"+
        "display:flex;flex-direction:column;justify-content:space-between;font-size:10px;"+
        "background:rgba(8,16,32,.35);cursor:pointer;transition:.12s}"+
      ".cs-cell:hover{border-color:var(--panel-line-hot)}"+
      ".cs-cell.empty{border-color:transparent;background:transparent;cursor:default}"+
      ".cs-cell.win{background:rgba(34,197,94,.14);border-color:rgba(34,197,94,.4)}"+
      ".cs-cell.loss{background:rgba(244,63,94,.13);border-color:rgba(244,63,94,.38)}"+
      ".cs-cell.flat{background:rgba(138,160,184,.10)}"+
      ".cs-cell.best{box-shadow:0 0 0 1px var(--cyan) inset}"+
      ".cs-cell .d{color:var(--txt-faint)}"+
      ".cs-cell .v{font-size:10.5px;font-weight:600}"+
      ".cs-cell.win .v{color:var(--green)}.cs-cell.loss .v{color:var(--red)}"+
      ".cs-cal-bar{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px}"+
      ".cs-nav{background:transparent;border:1px solid var(--panel-line);color:var(--txt-dim);"+
        "border-radius:6px;padding:4px 10px;cursor:pointer;font-family:var(--font);font-size:11px}"+
      ".cs-nav:hover{color:var(--cyan);border-color:var(--panel-line-hot)}"+
      ".cs-src{font-size:10px;color:var(--txt-dim);line-height:1.7;word-break:break-all}";
    document.head.appendChild(st);
  }

  const KEY = "tx_consistency";
  const iso = d => d.toISOString().slice(0, 10);

  /* A datalist rather than a <select>: traders type "eu" and want EURUSD, and a
     select with 60 entries is unusable on a phone. Free text is still accepted
     because nobody's broker list matches ours exactly. */
  const PAIRS = [
    "EURUSD","GBPUSD","USDJPY","USDCHF","USDCAD","AUDUSD","NZDUSD",
    "EURJPY","EURGBP","EURCHF","EURAUD","EURCAD","EURNZD",
    "GBPJPY","GBPCHF","GBPCAD","GBPAUD","GBPNZD",
    "AUDJPY","AUDNZD","AUDCAD","AUDCHF","CADJPY","CADCHF","CHFJPY",
    "NZDJPY","NZDCAD","NZDCHF",
    "XAUUSD","XAGUSD","WTI","BRENT","NGAS",
    "NAS100","US30","US500","GER40","UK100","JP225","HK50","AUS200",
    "BTCUSD","ETHUSD","SOLUSD","XRPUSD","DOGEUSD","ADAUSD","AVAXUSD","LINKUSD",
  ];
  const pairList = h("datalist",{id:"txPairs"});
  PAIRS.forEach(p => pairList.appendChild(h("option",{value:p})));
  const DEFAULTS = {
    start: 50000, thr: 50, minbal: 52600, daymin: 250, tdays: 5, pdays: 5,
    days: [{note:"", profit:"", date: iso(new Date()), pair:"", dir:"", trades:""}],
  };

  /* Kept in the browser: this is the trader's own account data and there is no
     reason for the server to hold it. */
  let state;
  try {
    state = Object.assign({}, DEFAULTS, JSON.parse(localStorage.getItem(KEY) || "{}"));
    if(!Array.isArray(state.days) || !state.days.length){
      state.days = [{note:"", profit:"", date: iso(new Date()), pair:"", dir:"", trades:""}];
    }
    // Entries saved before dates existed get one, oldest first, so the journal
    // has something to place them on instead of dropping them.
    let missing = state.days.filter(d => !d.date).length;
    state.days.forEach(d =>{
      if(!d.date){
        const back = new Date(); back.setDate(back.getDate() - (--missing));
        d.date = iso(back);
      }
    });
  } catch(e){ state = JSON.parse(JSON.stringify(DEFAULTS)); }
  const save = ()=>{ try{ localStorage.setItem(KEY, JSON.stringify(state)); }catch(e){} };

  const money = v => (v < 0 ? "-" : "") + "$" +
    Math.abs(v).toLocaleString("en-US", {minimumFractionDigits:2, maximumFractionDigits:2});
  const money0 = v => (v < 0 ? "-" : "") + "$" +
    Math.abs(v).toLocaleString("en-US", {maximumFractionDigits:0});
  const numOr = (v, d) => { const n = parseFloat(v); return isFinite(n) ? n : d; };

  function compute(){
    const S = {
      start: numOr(state.start, 50000), thr: numOr(state.thr, 50) / 100,
      minbal: numOr(state.minbal, 52600), daymin: numOr(state.daymin, 250),
      tdays: numOr(state.tdays, 5), pdays: numOr(state.pdays, 5),
    };
    const profits = state.days.map(d => isFinite(parseFloat(d.profit)) ? parseFloat(d.profit) : 0);
    const entered = state.days.filter(d => d.profit !== "" && d.profit !== null
                                        && isFinite(parseFloat(d.profit)));
    const total = profits.reduce((a,b)=>a+b, 0);
    const positives = profits.filter(p => p > 0);
    const best = positives.length ? Math.max(...positives) : 0;
    const balance = S.start + total;
    // Infinity when there is a winning day but no net profit — the rule is
    // mathematically broken, not merely failing.
    const pct = (total > 0 && best > 0) ? (best / total * 100) : (best > 0 ? Infinity : 0);
    const reqTotalCons = best > 0 ? best / S.thr : 0;
    const passCons = total > 0 && best > 0 && (best / total) < S.thr;
    const gapCons = best > 0 ? Math.max(0, reqTotalCons - total) : 0;
    const gapBal = Math.max(0, (S.minbal - S.start) - total);
    const gap = Math.max(gapCons, gapBal);
    const tDays = entered.length;
    const pDays = profits.filter(p => p >= S.daymin).length;
    const passBal = balance >= S.minbal, passT = tDays >= S.tdays, passP = pDays >= S.pdays;
    // Breakdown of how those days were traded — only over days that were
    // actually logged, so an empty row does not dilute the split.
    const logged = state.days.filter(d => String(d.profit) !== "" && isFinite(parseFloat(d.profit)));
    let trades = 0, longs = 0, shorts = 0, both = 0;
    const byPair = {};
    logged.forEach(d =>{
      const t = parseInt(d.trades, 10);
      if(isFinite(t)) trades += t;
      if(d.dir === "long") longs++;
      else if(d.dir === "short") shorts++;
      else if(d.dir === "both") both++;
      const p = (d.pair || "").trim().toUpperCase();
      if(p){
        byPair[p] = byPair[p] || {days:0, pnl:0};
        byPair[p].days++;
        byPair[p].pnl += parseFloat(d.profit) || 0;
      }
    });
    const pairs = Object.entries(byPair)
      .map(([k,v]) => ({pair:k, ...v}))
      .sort((a,b) => b.pnl - a.pnl);

    return {S, profits, total, best, balance, pct, passCons, gap, tDays, pDays,
            passBal, passT, passP, trades, longs, shorts, both, pairs,
            eligible: passCons && passBal && passT && passP};
  }

  function nextStep(c){
    if(c.eligible){
      return "<b>Every automated check passes.</b> You can request a payout — confirm your "
           + "payout details in the firm's dashboard first, and remember a first payout is "
           + "usually capped.";
    }
    const parts = [];
    if(c.gap > 0.005){
      let daysNeeded = Math.max(c.S.pdays - c.pDays, c.S.tdays - c.tDays, 0);
      // Adding the gap in too few days would create a NEW best day, which raises
      // the consistency bar again — so spread it until no day has to beat the
      // current best.
      if(c.best > 0){
        let guard = 0;
        while(daysNeeded > 0 && c.gap / daysNeeded > c.best * 0.98
              && daysNeeded < 120 && guard < 200){ daysNeeded++; guard++; }
      }
      if(daysNeeded < 1) daysNeeded = 1;
      let perDay = c.gap / daysNeeded;
      if(perDay < c.S.daymin) perDay = c.S.daymin;
      parts.push("You need about <b>" + money(c.gap) + " more profit</b>. Over <b>" + daysNeeded
        + " more trading day" + (daysNeeded > 1 ? "s" : "") + "</b> that is roughly <b>"
        + money(perDay) + "/day</b> — keep each day at least " + money0(c.S.daymin)
        + (c.best > 0 ? " and below your best day of " + money(c.best) : "") + ".");
    } else {
      const needD = Math.max(Math.max(0, c.S.pdays - c.pDays), Math.max(0, c.S.tdays - c.tDays));
      if(needD > 0){
        parts.push("Profit targets are met — you need <b>" + needD + " more qualifying day"
          + (needD > 1 ? "s" : "") + "</b> of " + money0(c.S.daymin) + "+.");
      }
    }
    if(c.total > 0 && c.best > 0 && !c.passCons){
      parts.push("That brings your best day (" + money(c.best) + ") under "
        + (c.S.thr * 100).toFixed(0) + "% of the total.");
    }
    if(!parts.length) parts.push("Keep logging your days — the targets update as you go.");
    return parts.join(" ");
  }

  /* ---------- layout ---------- */
  const heroNum = h("div",{class:"cs-num"}, "—");
  const heroChip = h("div",{});
  const fill = h("div",{class:"cs-fill"});
  const limitLine = h("div",{class:"cs-limit"});
  const meter = h("div",{class:"cs-track"}, fill, limitLine);
  const heroRule = h("div",{class:"tiny muted", style:{lineHeight:"1.8"}});
  const checklist = h("div",{});
  const eligBadge = h("span",{class:"cs-chip"}, "NOT YET");
  const tiles = h("div",{class:"cs-tiles"});
  const nextBox = h("div",{class:"cs-next"});
  const tbody = h("tbody",{});

  function settingInput(key, label, step){
    const el = h("input",{class:"cs-in", type:"number", step: step || "1"});
    el.value = String(state[key]);
    el.addEventListener("input", ()=>{ state[key] = el.value; save(); update(); });
    return h("div",{}, h("label",{class:"fl"}, label), el);
  }

  function renderRows(){
    tbody.innerHTML = "";
    state.days.forEach((d, i)=>{
      const dateIn = h("input",{class:"cs-in", type:"date", value: d.date || ""});
      dateIn.addEventListener("input", ()=>{ state.days[i].date = dateIn.value; save(); update(); });
      const pair = h("input",{class:"cs-in", list:"txPairs", value: d.pair || "",
        placeholder:"pair", style:{minWidth:"90px"}});
      pair.addEventListener("input", ()=>{ state.days[i].pair = pair.value.toUpperCase(); save(); });

      const dir = h("select",{class:"cs-in", style:{minWidth:"78px"}});
      [["","—"],["long","Long"],["short","Short"],["both","Both"]].forEach(([v,l])=>{
        const o = h("option",{value:v}, l);
        if((d.dir || "") === v) o.setAttribute("selected","selected");
        dir.appendChild(o);
      });
      dir.addEventListener("change", ()=>{ state.days[i].dir = dir.value; save(); update(); });

      const trades = h("input",{class:"cs-in", type:"number", min:"0", step:"1",
        value: d.trades === undefined || d.trades === null ? "" : String(d.trades),
        placeholder:"0", style:{width:"60px"}});
      trades.addEventListener("input", ()=>{
        state.days[i].trades = trades.value === "" ? "" : Math.max(0, parseInt(trades.value,10) || 0);
        save(); update();
      });

      const note = h("input",{class:"cs-in", value: d.note || "", placeholder:"note"});
      note.addEventListener("input", ()=>{ state.days[i].note = note.value; save(); });
      const prof = h("input",{class:"cs-in", type:"number", step:"0.01",
        value: d.profit === "" ? "" : String(d.profit), placeholder:"0.00"});
      prof.addEventListener("input", ()=>{
        state.days[i].profit = prof.value === "" ? "" : parseFloat(prof.value);
        save(); update();
      });
      const rm = h("button",{class:"cs-rm", title:"Remove day"}, "×");
      rm.addEventListener("click", ()=>{
        state.days.splice(i, 1);
        if(!state.days.length) state.days.push({note:"Day 1", profit:""});
        save(); renderRows(); update();
      });
      tbody.appendChild(h("tr",{"data-i":String(i)},
        h("td",{class:"muted"}, String(i + 1)),
        h("td",{}, dateIn),
        h("td",{}, pair),
        h("td",{}, dir),
        h("td",{class:"num"}, trades),
        h("td",{class:"num"}, prof),
        h("td",{}, note),
        h("td",{class:"num", "data-pct":"1"}, "—"),
        h("td",{class:"num", "data-q":"1"}, "—"),
        h("td",{}, rm)));
    });
  }

  function update(){
    const c = compute();
    const lim = c.S.thr * 100, danger = lim - 2;

    if(c.total <= 0 || c.best <= 0){
      heroNum.textContent = "—";
      fill.style.width = "0%";
      heroChip.innerHTML = "";
      heroChip.appendChild(h("span",{class:"cs-chip cs-warn"},
        h("span",{class:"cs-dot"}), "No net profit yet"));
    } else if(!isFinite(c.pct)){
      heroNum.textContent = ">100%";
      fill.style.width = "100%"; fill.style.background = "var(--red)";
      heroChip.innerHTML = "";
      heroChip.appendChild(h("span",{class:"cs-chip cs-crit"},
        h("span",{class:"cs-dot"}), "Rule broken"));
    } else {
      heroNum.textContent = c.pct.toFixed(1) + "%";
      fill.style.width = Math.min(100, c.pct) + "%";
      fill.style.background = c.pct >= lim ? "var(--red)"
                            : c.pct >= danger ? "var(--amber)" : "var(--green)";
      heroChip.innerHTML = "";
      heroChip.appendChild(
        c.passCons && c.pct < danger
          ? h("span",{class:"cs-chip cs-good"}, h("span",{class:"cs-dot"}),
              "Safe — under " + lim.toFixed(0) + "%")
          : c.passCons
            ? h("span",{class:"cs-chip cs-warn"}, h("span",{class:"cs-dot"}),
                "Passing, but close to " + lim.toFixed(0) + "%")
            : h("span",{class:"cs-chip cs-crit"}, h("span",{class:"cs-dot"}),
                "Over the " + lim.toFixed(0) + "% limit"));
    }
    limitLine.style.left = Math.min(100, lim) + "%";
    heroRule.textContent = "Your largest single day must stay under " + lim.toFixed(0)
      + "% of total profit. Logging a big day raises the total you need, not just the ratio.";

    eligBadge.textContent = c.eligible ? "✓ ELIGIBLE" : "NOT YET";
    eligBadge.className = "cs-chip " + (c.eligible ? "cs-good" : "cs-crit");

    const rows = [
      {ok:c.passCons, t:"Best day under " + lim.toFixed(0) + "% of total",
       v:(c.total > 0 && isFinite(c.pct)) ? c.pct.toFixed(1) + "%" : "—"},
      {ok:c.passBal, t:"Balance ≥ " + money0(c.S.minbal), v:money0(c.balance)},
      {ok:c.passT, t:c.S.tdays + " trading days", v:c.tDays + "/" + c.S.tdays},
      {ok:c.passP, t:c.S.pdays + " days with " + money0(c.S.daymin) + "+",
       v:c.pDays + "/" + c.S.pdays},
    ];
    checklist.innerHTML = "";
    rows.forEach(r => checklist.appendChild(h("div",{class:"cs-check"},
      h("span",{class:"cs-ci " + (r.ok ? "cs-ok" : "cs-no")}, r.ok ? "✓" : "✗"),
      h("span",{}, r.t), h("span",{class:"cs-cv"}, r.v))));
    // Not computable from the numbers — shown so the list is not mistaken for
    // the firm's full set of conditions.
    [["Valid payout details","check in the firm's dashboard"],
     ["No prohibited activity","check in the firm's dashboard"]].forEach(([t,v])=>
      checklist.appendChild(h("div",{class:"cs-check"},
        h("span",{class:"cs-ci cs-man"}, "•"), h("span",{}, t),
        h("span",{class:"cs-cv"}, v))));

    const t = [
      {l:"Total profit", v:money(c.total), d:"since last payout", c:c.total >= 0 ? "pos" : "neg"},
      {l:"Account balance", v:money(c.balance),
       d:c.passBal ? "meets " + money0(c.S.minbal) : money(c.S.minbal - c.balance) + " to go",
       c:c.passBal ? "pos" : ""},
      {l:"Best single day", v:money(c.best), d:"drives the limit", c:""},
      {l:"Profit still needed", v:c.gap <= 0 ? (c.passCons ? "$0.00" : "a little more") : money(c.gap),
       d:(c.gap <= 0 && c.passCons) ? "all targets met" : "to pass",
       c:(c.gap <= 0 && c.passCons) ? "pos" : ""},
      {l:"Trading days", v:c.tDays + " / " + c.S.tdays,
       d:c.passT ? "complete" : (c.S.tdays - c.tDays) + " more", c:c.passT ? "pos" : ""},
      {l:money0(c.S.daymin) + "+ days", v:c.pDays + " / " + c.S.pdays,
       d:c.passP ? "complete" : (c.S.pdays - c.pDays) + " more", c:c.passP ? "pos" : ""},
    ];
    if(c.trades > 0 || c.pairs.length){
      const dirDays = c.longs + c.shorts + c.both;
      t.push({l:"Trades taken", v:String(c.trades),
              d:c.tDays ? (c.trades / c.tDays).toFixed(1) + " per day" : "", c:""});
      if(dirDays){
        t.push({l:"Long / short days", v:c.longs + " / " + c.shorts,
                d:c.both ? c.both + " both ways" : "", c:""});
      }
      if(c.pairs.length){
        const top = c.pairs[0];
        t.push({l:"Best pair", v:top.pair,
                d:money(top.pnl) + " over " + top.days + " day" + (top.days>1?"s":""),
                c:top.pnl >= 0 ? "pos" : "neg"});
        const worst = c.pairs[c.pairs.length - 1];
        if(c.pairs.length > 1 && worst.pnl < 0){
          t.push({l:"Worst pair", v:worst.pair,
                  d:money(worst.pnl) + " over " + worst.days + " day" + (worst.days>1?"s":""),
                  c:"neg"});
        }
      }
    }
    tiles.innerHTML = "";
    t.forEach(x => tiles.appendChild(h("div",{class:"cs-tile"},
      h("div",{class:"cs-tl"}, x.l), h("div",{class:"cs-tv " + x.c}, x.v),
      x.d ? h("div",{class:"cs-td"}, x.d) : "")));

    $$("tr", tbody).forEach(tr=>{
      const i = +tr.getAttribute("data-i");
      const p = c.profits[i];
      const pctCell = tr.querySelector("[data-pct]");
      const qCell = tr.querySelector("[data-q]");
      pctCell.innerHTML = "";
      if(c.total > 0 && p > 0){
        const rp = p / c.total * 100;
        pctCell.appendChild(document.createTextNode(rp.toFixed(1) + "%"));
        if(p === c.best) pctCell.appendChild(h("span",{class:"cs-pill cs-pill-best"}, "best"));
        if(rp >= c.S.thr * 100) pctCell.appendChild(h("span",{class:"cs-pill cs-pill-break"},
          "≥" + (c.S.thr * 100).toFixed(0) + "%"));
      } else if(p < 0){ pctCell.appendChild(h("span",{class:"neg"}, "loss")); }
      else { pctCell.appendChild(document.createTextNode(p === 0 ? "0%" : "—")); }
      qCell.innerHTML = "";
      qCell.appendChild(p >= c.S.daymin ? h("span",{class:"pos"}, "✓")
                                        : h("span",{class:"muted"}, "—"));
    });

    renderCalendar(c);
    nextBox.innerHTML = nextStep(c);
  }

  /* Month view of logged days. A table of numbers hides streaks; a grid makes a
     run of red or one outsized green day obvious at a glance, which is the whole
     point of a consistency rule. */
  const calGrid = h("div",{class:"cs-cal"});
  const calLabel = h("div",{class:"cs-tl"}, "");
  const calSum = h("div",{class:"tiny muted", style:{marginTop:"10px", lineHeight:"1.8"}});
  let calMonth = new Date();

  function renderCalendar(c){
    const y = calMonth.getFullYear(), m = calMonth.getMonth();
    calLabel.textContent = calMonth.toLocaleDateString(undefined, {month:"long", year:"numeric"});

    // Every entry for a date is kept, not just the net: a day that made $400 on
    // two winners and lost $150 on three losers is a different day from one that
    // made $250 in a single trade, and only the breakdown shows that.
    const byDate = {};
    state.days.forEach((d, i)=>{
      if(!d.date) return;
      const v = parseFloat(d.profit);
      if(!isFinite(v)) return;                 // a day with no figure is not logged
      const e = byDate[d.date] = byDate[d.date] || {sum:0, idx:i, entries:[], trades:0};
      e.sum += v;                              // two entries on one date add up
      e.entries.push({i, pnl:v, pair:(d.pair||"").trim().toUpperCase(),
                      dir:d.dir||"", trades:parseInt(d.trades,10)||0, note:d.note||""});
      e.trades += parseInt(d.trades,10) || 0;
    });

    calGrid.innerHTML = "";
    ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"].forEach(w =>
      calGrid.appendChild(h("div",{class:"cs-cal-h"}, w)));

    const first = new Date(y, m, 1);
    const lead = (first.getDay() + 6) % 7;     // weeks start Monday
    for(let i = 0; i < lead; i++) calGrid.appendChild(h("div",{class:"cs-cell empty"}));

    const inMonth = new Date(y, m + 1, 0).getDate();
    let wins = 0, losses = 0, monthTotal = 0;
    for(let day = 1; day <= inMonth; day++){
      const key = y + "-" + String(m + 1).padStart(2,"0") + "-" + String(day).padStart(2,"0");
      const hit = byDate[key];
      let cls = "cs-cell";
      let val = "";
      if(hit){
        const v = hit.sum;
        monthTotal += v;
        if(v > 0){ cls += " win"; wins++; }
        else if(v < 0){ cls += " loss"; losses++; }
        else cls += " flat";
        if(c && c.best > 0 && v === c.best) cls += " best";
        val = (v < 0 ? "-" : "") + "$" + Math.abs(v).toLocaleString("en-US",
          {maximumFractionDigits: Math.abs(v) >= 1000 ? 0 : 2});
      }
      const cell = h("div",{class:cls,
        title: hit ? (key + "  ·  " + val + "  ·  " + hit.trades + " trade(s)")
                   : "Click to log " + key},
        h("div",{class:"d"}, String(day)), h("div",{class:"v"}, val),
        // The trade count belongs on the cell itself: two green days are not
        // equal if one took eleven trades to get there.
        hit && hit.trades ? h("div",{class:"cs-cell-t"}, hit.trades + "T") : "");
      cell.addEventListener("click", ()=>{
        if(hit){
          showDay(key, hit, c);
          return;
        }
        state.days.push({note:"", profit:"", date: key, pair:"", dir:"", trades:""});
        save(); renderRows(); update();
        const row = tbody.querySelector('tr[data-i="' + (state.days.length - 1) + '"]');
        if(row){ row.scrollIntoView({behavior:"smooth", block:"center"});
                 const inp = row.querySelector('input[type="number"]'); if(inp) inp.focus(); }
      });
      calGrid.appendChild(cell);
    }

    const logged = wins + losses;
    calSum.innerHTML = logged
      ? "<b>" + wins + "</b> green · <b>" + losses + "</b> red · win rate <b>"
        + (logged ? Math.round(wins / logged * 100) : 0) + "%</b> · month total <b>"
        + money(monthTotal) + "</b>"
      : "No days logged this month — click a date to add one.";
  }

  /* ---------- one day, in full ----------
     Clicking a date used to jump to a table row, which answered "what did I
     make" and nothing else. What decides a payout is the shape of the day: how
     many trades it took, which pairs, and — the one that actually fails people
     — what it did to the consistency ratio. */
  const dayBox = h("div",{class:"hidden", style:{marginTop:"14px"}});

  function showDay(key, hit, c){
    const entries = hit.entries || [];
    const total = hit.sum;
    const dt = new Date(key + "T00:00:00");
    const nice = dt.toLocaleDateString(undefined,
      {weekday:"long", year:"numeric", month:"long", day:"numeric"});

    /* Consistency: a firm caps the share of total profit any single day may be.
       Showing the day's own share, and what the cap allows it to be, turns an
       abstract rule into "this day is $180 over the line". */
    const rows = [];
    const thr = (c && c.S && c.S.thr) || 0;
    const grand = (c && c.total) || 0;
    const share = grand > 0 ? (total / grand * 100) : 0;
    const allowed = thr > 0 ? grand * thr / 100 : 0;
    const over = total - allowed;

    rows.push(h("div",{class:"cs-dayrow"},
      h("span",{class:"tl"}, "NET"),
      h("b",{class: total > 0 ? "pos" : total < 0 ? "neg" : ""}, money(total))));
    rows.push(h("div",{class:"cs-dayrow"},
      h("span",{class:"tl"}, "TRADES"),
      h("b",{}, String(hit.trades || 0) + (hit.trades === 1 ? " trade" : " trades"))));
    if(hit.trades > 0){
      rows.push(h("div",{class:"cs-dayrow"},
        h("span",{class:"tl"}, "PER TRADE"),
        h("b",{}, money(total / hit.trades))));
    }
    if(grand > 0 && total > 0){
      rows.push(h("div",{class:"cs-dayrow"},
        h("span",{class:"tl"}, "SHARE OF TOTAL"),
        h("b",{class: (thr && share > thr) ? "neg" : "pos"},
          share.toFixed(1) + "%" + (thr ? "  of  " + thr + "% allowed" : ""))));
      if(thr > 0){
        rows.push(h("div",{class:"cs-dayrow"},
          h("span",{class:"tl"}, "CONSISTENCY"),
          over > 0
            ? h("b",{class:"neg"}, money(over) + " over the cap — this day blocks the payout")
            : h("b",{class:"pos"}, money(Math.abs(over)) + " of headroom left")));
      }
    }

    const list = h("div",{style:{marginTop:"12px"}});
    if(entries.length){
      const t = h("table",{});
      t.appendChild(h("tr",{}, h("th",{},"PAIR"), h("th",{},"SIDE"),
        h("th",{class:"num"},"TRADES"), h("th",{class:"num"},"P&L"), h("th",{},"NOTE"), h("th",{},"")));
      entries.forEach(e=>{
        const edit = h("button",{class:"chip", style:{cursor:"pointer"}}, "EDIT");
        edit.addEventListener("click", ()=>{
          const row = tbody.querySelector('tr[data-i="' + e.i + '"]');
          if(row){ row.scrollIntoView({behavior:"smooth", block:"center"});
                   const inp = row.querySelector('input[type="number"]');
                   if(inp) inp.focus(); }
        });
        t.appendChild(h("tr",{},
          h("td",{}, e.pair || "—"),
          h("td",{class: e.dir === "long" ? "pos" : e.dir === "short" ? "neg" : "muted"},
            e.dir ? e.dir.toUpperCase() : "—"),
          h("td",{class:"num"}, String(e.trades || 0)),
          h("td",{class:"num " + (e.pnl > 0 ? "pos" : e.pnl < 0 ? "neg" : "")}, money(e.pnl)),
          h("td",{class:"muted tiny"}, (e.note || "").slice(0,60)),
          h("td",{}, edit)));
      });
      list.appendChild(t);
    }

    const add = h("button",{class:"chip on", style:{cursor:"pointer", marginTop:"12px"}},
      "+ ADD ANOTHER ENTRY FOR THIS DAY");
    add.addEventListener("click", ()=>{
      state.days.push({note:"", profit:"", date:key, pair:"", dir:"", trades:""});
      save(); renderRows(); update();
      const row = tbody.querySelector('tr[data-i="' + (state.days.length - 1) + '"]');
      if(row){ row.scrollIntoView({behavior:"smooth", block:"center"});
               const inp = row.querySelector('input[type="number"]'); if(inp) inp.focus(); }
    });
    const close = h("button",{class:"chip", style:{cursor:"pointer", marginLeft:"8px"}}, "CLOSE");
    close.addEventListener("click", ()=> dayBox.classList.add("hidden"));

    dayBox.innerHTML = "";
    dayBox.appendChild(h("div",{class:"cs-daycard"},
      h("div",{class:"flex between center", style:{marginBottom:"10px"}},
        h("h4",{}, nice),
        h("span",{class:"badge " + (total > 0 ? "ok" : total < 0 ? "bad" : "mute")},
          total > 0 ? "GREEN DAY" : total < 0 ? "RED DAY" : "FLAT")),
      ...rows, list,
      h("div",{}, add, close)));
    dayBox.classList.remove("hidden");
    dayBox.scrollIntoView({behavior:"smooth", block:"nearest"});
  }

  const prevM = h("button",{class:"cs-nav"}, "‹ PREV");
  const nextM = h("button",{class:"cs-nav"}, "NEXT ›");
  prevM.addEventListener("click", ()=>{ calMonth.setMonth(calMonth.getMonth() - 1); update(); });
  nextM.addEventListener("click", ()=>{ calMonth.setMonth(calMonth.getMonth() + 1); update(); });

  /* Ask the AI to read a firm's published rules and fill these in. Deliberately
     NOT applied automatically: prop firms change these often and a wrong
     consistency limit costs someone their payout, so the result is shown with
     its sources and confidence and the customer presses APPLY. */
  const firmIn = h("input",{class:"cs-in", style:{maxWidth:"340px"},
    placeholder:"e.g. Apex Trader Funding 50K — or paste a link to their rules"});
  const firmBtn = h("button",{class:"chip on", style:{cursor:"pointer"}}, "PULL RULES WITH AI");
  const firmMsg = h("div",{class:"tiny", style:{minHeight:"14px", marginTop:"8px", lineHeight:"1.8"}});
  const firmOut = h("div",{class:"hidden", style:{marginTop:"10px"}});

  firmBtn.addEventListener("click", async ()=>{
    const q = firmIn.value.trim();
    if(!q){ firmMsg.style.color="var(--red)"; firmMsg.textContent="Enter a firm name or a link."; return; }
    firmBtn.disabled = true; firmBtn.textContent = "READING THEIR RULES…";
    firmMsg.style.color = "var(--txt-dim)";
    firmMsg.textContent = "Searching the firm's own documentation — this takes a moment.";
    firmOut.classList.add("hidden");
    const { status, data } = await API.upost("/propfirm/rules", {query:q});
    firmBtn.disabled = false; firmBtn.textContent = "PULL RULES WITH AI";
    if(status === 401){ App.go("AUTH"); return; }
    if(!data || !data.ok){
      firmMsg.style.color = "var(--red)";
      firmMsg.textContent = (data && data.error) || "Could not find published rules.";
      return;
    }
    firmMsg.style.color = "var(--txt-dim)";
    firmMsg.textContent = "Charged " + (data.charged || 0) + " credits.";

    const conf = Math.round((data.confidence || 0) * 100);
    const confCls = conf >= 75 ? "cs-good" : conf >= 45 ? "cs-warn" : "cs-crit";
    const S = data.settings || {};
    const LABELS = {start:"Starting balance", thr:"Consistency limit (%)",
                    minbal:"Min balance for payout", daymin:"Qualifying day min",
                    tdays:"Trading days required", pdays:"Qualifying days required"};
    const rows = Object.keys(LABELS).map(k => h("div",{class:"cs-check"},
      h("span",{class:"cs-ci cs-man"}, "•"), h("span",{}, LABELS[k]),
      h("span",{class:"cs-cv", style:{color:"var(--white)"}}, String(S[k]))));

    const applyBtn = h("button",{class:"chip on", style:{cursor:"pointer"}}, "APPLY THESE RULES");
    applyBtn.addEventListener("click", ()=>{
      Object.keys(LABELS).forEach(k =>{ if(S[k] != null) state[k] = S[k]; });
      save();
      firmMsg.style.color = "var(--green)";
      firmMsg.textContent = "Applied. Check each value against your own account before relying on it.";
      App.go("CONSISTENCY");                    // re-render with the new settings
    });

    firmOut.innerHTML = "";
    firmOut.appendChild(h("div",{class:"flex between center", style:{marginBottom:"8px"}},
      h("b",{class:"hl"}, (data.firm || "") + (data.plan ? " · " + data.plan : "")),
      h("span",{class:"cs-chip " + confCls}, conf + "% confidence")));
    rows.forEach(r => firmOut.appendChild(r));
    if((data.unverified || []).length){
      firmOut.appendChild(h("div",{class:"tiny", style:{color:"var(--amber)", marginTop:"10px",
        lineHeight:"1.8"}}, "Not stated in the sources, so these are conventional defaults: "
        + data.unverified.join(", ") + ". Confirm them with the firm."));
    }
    (data.notes || []).forEach(n => firmOut.appendChild(
      h("div",{class:"tiny muted", style:{marginTop:"6px", lineHeight:"1.8"}}, "· " + n)));
    if((data.sources || []).length){
      firmOut.appendChild(h("div",{class:"cs-tl", style:{marginTop:"12px"}}, "SOURCES READ"));
      data.sources.forEach(u => firmOut.appendChild(h("div",{class:"cs-src"}, u)));
    }
    firmOut.appendChild(h("div",{style:{marginTop:"12px"}}, applyBtn));
    firmOut.appendChild(h("div",{class:"tiny", style:{color:"var(--amber)", marginTop:"10px",
      lineHeight:"1.8"}},
      "These were read from the web and can be out of date. Check them against your own "
      + "account dashboard before trusting a payout decision to them."));
    firmOut.classList.remove("hidden");
  });

  /* Turns the logged days into a per-day number. The value is in the maths the
     trader will not do: how big a day can get before it raises the bar again. */
  const coachBtn = h("button",{class:"chip on", style:{cursor:"pointer"}},
    "⚡ AI ANALYSIS  ·  2 CREDITS");
  const coachMsg = h("div",{class:"tiny", style:{minHeight:"14px", marginTop:"8px"}});
  const coachOut = h("div",{class:"hidden", style:{marginTop:"12px"}});

  coachBtn.addEventListener("click", async ()=>{
    const logged = state.days.filter(d => String(d.profit) !== "");
    if(!logged.length){
      coachMsg.style.color = "var(--red)";
      coachMsg.textContent = "Log at least one day first — there is nothing to analyse yet.";
      return;
    }
    coachBtn.disabled = true; coachBtn.textContent = "THINKING…";
    coachMsg.style.color = "var(--txt-dim)";
    coachMsg.textContent = "Working out what you need per day…";
    const r = await API.upost("/analysis/payout-plan", {
      settings: {start:state.start, thr:state.thr, minbal:state.minbal,
                 daymin:state.daymin, tdays:state.tdays, pdays:state.pdays},
      days: state.days,
    });
    coachBtn.disabled = false; coachBtn.textContent = "⚡ AI ANALYSIS  ·  2 CREDITS";
    if(r.status === 401){ App.go("AUTH"); return; }
    if(r.status === 402){
      coachMsg.style.color = "var(--red)";
      coachMsg.textContent = "Not enough credits — you need " + (r.data.needed || 2) + ".";
      return;
    }
    if(!r.ok || !r.data || !r.data.ok){
      coachMsg.style.color = "var(--red)";
      coachMsg.textContent = (r.data && r.data.error) || "Analysis failed.";
      return;
    }
    const d = r.data;
    coachMsg.style.color = "var(--txt-dim)";
    coachMsg.textContent = "Charged " + (d.charged || 0) + " credits.";
    coachOut.innerHTML = "";
    coachOut.appendChild(h("div",{class:"cs-tiles", style:{marginBottom:"14px"}},
      h("div",{class:"cs-tile"}, h("div",{class:"cs-tl"}, "AIM PER DAY"),
        h("div",{class:"cs-tv pos"}, money(d.daily_target))),
      h("div",{class:"cs-tile"}, h("div",{class:"cs-tl"}, "DAYS AT THAT RATE"),
        h("div",{class:"cs-tv"}, String(d.days_needed))),
      h("div",{class:"cs-tile"}, h("div",{class:"cs-tl"}, "DO NOT EXCEED IN A DAY"),
        h("div",{class:"cs-tv"}, money(d.max_single_day)),
        h("div",{class:"cs-td"}, "or the limit moves again")),
      h("div",{class:"cs-tile"}, h("div",{class:"cs-tl"}, "RISK PER TRADE"),
        h("div",{class:"cs-tv"}, money(d.risk_per_trade)))));
    if(d.assessment) coachOut.appendChild(h("div",{class:"cs-next"}, d.assessment));
    if((d.steps||[]).length){
      coachOut.appendChild(h("div",{class:"cs-tl", style:{marginTop:"14px"}}, "WHAT TO DO"));
      d.steps.forEach(x => coachOut.appendChild(
        h("div",{class:"tiny muted", style:{margin:"6px 0 0 12px", lineHeight:"1.85"}}, "· " + x)));
    }
    (d.warnings||[]).forEach(w => coachOut.appendChild(
      h("div",{style:{borderLeft:"2px solid var(--amber)", paddingLeft:"11px",
        color:"var(--amber)", fontSize:"11px", lineHeight:"1.8", marginTop:"10px"}}, w)));
    coachOut.appendChild(h("div",{style:{borderLeft:"2px solid var(--red)", paddingLeft:"11px",
      color:"var(--txt-dim)", fontSize:"10.5px", lineHeight:"1.8", marginTop:"14px"}},
      "Guidance from your own logged numbers, not financial advice. It cannot see your "
      + "strategy, your market or your firm's dashboard."));
    coachOut.classList.remove("hidden");
  });

  const addBtn = h("button",{class:"chip", style:{cursor:"pointer"}}, "+ ADD DAY");
  addBtn.addEventListener("click", ()=>{
    state.days.push({note:"", profit:"", date: iso(new Date()), pair:"", dir:"", trades:""});
    save(); renderRows(); update();
  });
  const resetBtn = h("button",{class:"chip warn", style:{cursor:"pointer"}}, "RESET");
  resetBtn.addEventListener("click", ()=>{
    if(!confirm("Clear every logged day and reset the settings?")) return;
    state = JSON.parse(JSON.stringify(DEFAULTS));
    save(); renderRows(); update();
    App.go("CONSISTENCY");
  });

  const table = h("table",{},
    h("tr",{}, h("th",{}, "#"), h("th",{}, "DATE"), h("th",{}, "PAIR"),
      h("th",{}, "SIDE"), h("th",{class:"num"}, "TRADES"), h("th",{class:"num"}, "PROFIT"),
      h("th",{}, "NOTE"), h("th",{class:"num"}, "% OF TOTAL"),
      h("th",{class:"num"}, "QUALIFIES"), h("th",{}, "")),
    tbody);

  renderRows();
  update();

  return h("div",{style:{maxWidth:"1000px", margin:"0 auto"}},
    panel("ACCOUNT RULES", null, "match these to your firm's plan — everything below is derived from them",
      h("div",{class:"flex gap center", style:{flexWrap:"wrap", marginBottom:"6px"}}, firmIn, firmBtn),
      firmMsg, firmOut,
      h("div",{style:{height:"14px"}}),
      h("div",{class:"cs-grid"},
        settingInput("start", "STARTING BALANCE ($)", "100"),
        settingInput("thr", "CONSISTENCY LIMIT (%)", "1"),
        settingInput("minbal", "MIN BALANCE FOR PAYOUT ($)", "100"),
        settingInput("daymin", "QUALIFYING DAY MIN ($)", "10"),
        settingInput("tdays", "TRADING DAYS REQUIRED", "1"),
        settingInput("pdays", "QUALIFYING DAYS REQUIRED", "1"))),
    h("div",{class:"section-gap"}),
    panel("CONSISTENCY & PAYOUT", null, "how close you are to a payout",
      h("div",{class:"cs-hero"},
        h("div",{},
          h("div",{class:"cs-tl"}, "BEST DAY AS % OF TOTAL PROFIT"),
          heroNum, heroChip, meter, h("div",{style:{marginTop:"10px"}}, heroRule)),
        h("div",{},
          h("div",{class:"flex between center", style:{marginBottom:"8px"}},
            h("div",{class:"cs-tl"}, "PAYOUT ELIGIBILITY"), eligBadge),
          checklist))),
    h("div",{class:"section-gap"}),
    panel("WHERE YOU STAND", null, null, tiles),
    h("div",{class:"section-gap"}),
    panel("WHAT TO DO NEXT", null, null, nextBox,
      h("div",{style:{marginTop:"14px"}}, coachBtn), coachMsg, coachOut),
    h("div",{class:"section-gap"}),
    panel("YOUR TRADING DAYS", null, "log each day's profit — stored in this browser only",
      pairList,
      h("div",{style:{overflowX:"auto"}}, table),
      h("div",{class:"flex gap", style:{marginTop:"12px"}}, addBtn, resetBtn)),
    h("div",{class:"section-gap"}),
    panel("TRADING JOURNAL", null,
      "green and red days at a glance — click a date for every trade taken, "
      + "the count, and what it did to your consistency",
      h("div",{class:"cs-cal-bar"}, prevM, calLabel, nextM),
      calGrid, calSum));
};
