window.Tabs = window.Tabs || {};

Tabs.diag = async function(){
  const d = await API.get("/diag");
  const kl = (k,v,cls)=>h("div",{class:"flex between",style:{padding:"5px 0",fontSize:"11px",gap:"14px"}},
    h("span",{class:"tiny",style:{flex:"none"}},k),
    h("span",{class:cls||"",style:{textAlign:"right",wordBreak:"break-all"}}, v));

  const sys = d.system;
  const sysPanel = panel("◈ SYSTEM", null, null,
    kl("PYTHON", sys.python), kl("PLATFORM", sys.platform), kl("MACHINE", sys.machine),
    kl("HOSTNAME", sys.hostname), kl("CPU CORES", sys.cpu_cores),
    kl("RAM", sys.ram), h("div",{class:"meter"}, h("span",{style:{width:sys.ram_pct+"%"}})),
    kl("DISK (C:)", sys.disk), h("div",{class:"meter"}, h("span",{style:{width:sys.disk_pct+"%"}})),
    kl("HUD UPTIME", sys.uptime));

  const lic = d.license;
  const licPanel = panel("◈ PLAN / LICENSE", null, null,
    kl("PLAN", lic.plan), kl("TIER", h("span",{class:"hl"},lic.tier)),
    kl("LICENSE TOKEN", lic.token), kl("TOKEN AGE", lic.token_age),
    kl("MAX ASSETS", lic.max_assets), kl("MAX TIMEFRAMES", lic.max_timeframes),
    kl("SMART MODE", h("span",{class:"pos"},lic.smart_mode)),
    kl("DEPLOY", h("span",{class:"pos"},lic.deploy)),
    kl("RETRAIN / OPTIMIZE", h("span",{class:"pos"},lic.retrain)));

  const p = d.paths;
  const pathsPanel = panel("◈ PATHS", null, null,
    kl("MT5 EXPERTS DIR", p.experts), kl("STATUS", h("span",{class:"pos"},p.experts_status)),
    kl("METAEDITOR", p.metaeditor), kl("STATUS", h("span",{class:"pos"},p.metaeditor_status)),
    kl("SETTINGS FILE", h("span",{class:"hl"},p.settings)), kl("VAULT DIR", p.vault));

  const r = d.run_state;
  const runPanel = panel("◈ RUN STATE", null, null,
    kl("CURRENT", h("span",{class:"neg"},r.current)), kl("STATE", h("span",{class:"pos"},r.state)),
    kl("PHASE", r.phase), kl("TRIBE", h("span",{class:"hl"},r.tribe)),
    kl("GENERATION", r.generation), kl("VAULTED", h("span",{class:"hl"},r.vaulted)),
    kl("TASKS", r.tasks), kl("REPEAT", r.repeat), kl("QUEUE", r.queue));

  const vs = d.vault_summary;
  const vaultPanel = panel("◈ VAULT SUMMARY", null, null,
    kl("TOTAL STRATEGIES", h("span",{class:"hl"},vs.total)),
    h("div",{class:"tiny",style:{margin:"8px 0 4px"}},"BY BROKER"),
    ...vs.by_broker.map(([n,c])=>kl(n, c)));

  const rc = panel("◈ RECENT CAMPAIGNS", null, null,
    ...d.recent_campaigns.map(c=>h("div",{style:{marginBottom:"14px"}},
      h("div",{class:"flex between"}, h("span",{class:"hl"},c.name),
        h("span",{class:c.status==="RUNNING"?"pos":"muted"},c.status)),
      h("div",{class:"tiny",style:{marginTop:"3px"}}, c.detail),
      c.ts?h("div",{class:"tiny",style:{marginTop:"2px"}}, c.ts):null)));

  const b = d.broker;
  const brokerPanel = panel("◈ BROKER / ACCOUNT", null, null,
    kl("BROKER", h("span",{class:"pos"},b.name)), kl("ACCOUNT", b.account),
    kl("COST SYMBOLS", b.cost_symbols.length),
    h("div",{class:"chips",style:{marginTop:"8px"}}, ...b.cost_symbols.map(s=>h("div",{class:"chip blue"},s))));

  const errPanel = panel("◈ RECENT ERRORS", null, null,
    d.errors.length? h("div",{}, ...d.errors.map(e=>h("div",{class:"neg"},e)))
      : h("div",{class:"muted"},"No recent errors in "+d.run_state.current+".log."));

  const header = h("div",{class:"flex between center",style:{marginBottom:"16px"}},
    h("div",{class:"tiny"},"SNAPSHOT "+d.snapshot+" · BUILT "+d.built_ms+" ms"),
    h("button",{class:"chip on"},"COPY ALL"));

  return h("div",{}, header,
    h("div",{class:"grid",style:{gridTemplateColumns:"repeat(4,1fr)",gap:"16px",alignItems:"start"}},
      sysPanel, licPanel, pathsPanel, runPanel),
    h("div",{class:"section-gap"}),
    h("div",{class:"grid",style:{gridTemplateColumns:"repeat(4,1fr)",gap:"16px",alignItems:"start"}},
      vaultPanel, rc, brokerPanel, errPanel));
};
