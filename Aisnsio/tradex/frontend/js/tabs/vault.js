window.Tabs = window.Tabs || {};

Tabs.vault = async function(){
  const state = { symbol:"All", tf:"All", q:"" };
  const tbody = h("tbody",{});
  const meta = h("div",{class:"tiny"});

  async function load(){
    const d = await API.get(`/vault?symbol=${state.symbol}&tf=${state.tf}&q=${encodeURIComponent(state.q)}`);
    meta.textContent = `${d.total} passports · fetch ${d.fetch_ms}ms · server build ${d.server_build_ms}ms`;
    let rows = d.rows;
    if(state.symbol!=="All") rows = rows.filter(r=>r.asset===state.symbol);
    if(state.tf!=="All") rows = rows.filter(r=>r.tf===state.tf);
    if(state.q) rows = rows.filter(r=>(r.id+r.asset+r.archetype).toLowerCase().includes(state.q.toLowerCase()));
    tbody.innerHTML="";
    rows.forEach(r=>tbody.appendChild(h("tr",{},
      h("td",{class:"chipid"}, r.id),
      h("td",{class:"muted"}, r.broker),
      h("td",{}, r.asset),
      h("td",{class:"hl"}, r.tf),
      h("td",{class:"num muted"}, r.trades),
      h("td",{class:"num pos"}, fmt.pct(r.ret)),
      h("td",{class:"num muted"}, "—"),
      h("td",{class:"num neg"}, r.dd+"%"),
      h("td",{}, r.archetype),
      h("td",{class:"muted"}, r.mechanism),
      h("td",{class:"num"}, r.persistence+"%"),
      h("td",{class:"num hl"}, r.robust+"%"),
      h("td",{class:"num muted"}, r.first_trade),
      h("td",{class:"num muted"}, r.age),
      h("td",{class:"num"}, h("span",{class:"badge s"}, r.score)))));
    counter.textContent = `${rows.length} / ${d.total} STRATEGIES`;
  }

  const symSel = sel(["All",".USTECHCash","XAUUSD","NZDUSD","EURUSD","GBPUSD","USDCHF",".US30Cash"], "All");
  symSel.addEventListener("change", e=>{ state.symbol=e.target.value; load(); });
  const tfSel = sel(["All","M5","M15","M30","H1","H2","H4"], "All");
  tfSel.addEventListener("change", e=>{ state.tf=e.target.value; load(); });
  const search = h("input",{class:"f",placeholder:"id, symbol, campaign, archetype…"});
  search.addEventListener("input", e=>{ state.q=e.target.value; load(); });
  const counter = h("div",{class:"hl",style:{marginLeft:"auto",fontSize:"12px"}});

  const toolbar = h("div",{class:"toolbar"},
    h("div",{class:"seg"}, h("button",{class:"on"},"ALL STRATEGIES"),h("button",{},"LATEST CAMPAIGN"),
      h("button",{},"RETRAIN"),h("button",{},"BROKER")),
    search,
    h("span",{class:"tiny"},"SYMBOL"), symSel,
    h("span",{class:"tiny"},"TF"), tfSel,
    h("button",{class:"chip"},"FILTERS ▾"), h("button",{class:"chip"},"COLUMNS ▾"),
    h("button",{class:"chip warn"},"PURGE"), counter);

  const table = h("table",{},
    h("thead",{}, h("tr",{},
      ...["ID","BROKER","ASSET","TF","TRADES","RETURN","CAGR","MAX DD","ARCHETYPE","MECHANISM",
          "PERSISTENCE","ROBUST","FIRST TRADE","AGE","SCORE"].map((c,i)=>
          h("th",{class:[4,5,6,7,10,11,13,14].includes(i)?"num":""}, c)))),
    tbody);

  await load();
  return h("div",{}, panel("STRATEGY VAULT", null, null, meta,
    toolbar, h("div",{class:"scrolly",style:{maxHeight:"74vh"}}, table)));
};
