window.Tabs = window.Tabs || {};

/* Admin control plane: every lever for running TradeX in one page.
   Sections: overview · pricing · users · ledger · pages · payments · system.
   Server-gated — every endpoint re-checks admin, this UI is only the surface. */
Tabs.admin = async function(){
  if(!document.getElementById("tx-admin-css")){
    const st=document.createElement("style"); st.id="tx-admin-css";
    st.textContent =
      ".ad-shell{display:grid;grid-template-columns:190px 1fr;gap:20px;align-items:start}"+
      "@media(max-width:820px){.ad-shell{grid-template-columns:1fr}}"+
      ".ad-tabs{display:flex;flex-direction:column;gap:4px;position:sticky;top:14px}"+
      "@media(max-width:820px){.ad-tabs{flex-direction:row;flex-wrap:wrap;position:static}}"+
      ".ad-tabs button{background:transparent;border:1px solid transparent;color:var(--txt-dim);"+
        "padding:9px 14px;border-radius:8px;font-family:var(--font);font-size:10.5px;"+
        "letter-spacing:.18em;cursor:pointer;transition:.15s;text-align:left;width:100%}"+
      "@media(max-width:820px){.ad-tabs button{width:auto;border-color:var(--panel-line);border-radius:16px}}"+
      ".ad-tabs button:hover{color:var(--ice)}"+
      ".ad-tabs button.on{color:var(--cyan);border-color:var(--panel-line-hot);"+
        "background:rgba(61,225,196,.07);box-shadow:var(--neon-soft)}"+
      ".ad-kpi{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:16px}"+
      ".ad-kpi .k{border:1px solid var(--panel-line);border-radius:10px;padding:12px 14px;"+
        "background:rgba(8,16,32,.45)}"+
      ".ad-kpi .lbl{font-size:8.5px;letter-spacing:.2em;color:var(--txt-faint);text-transform:uppercase}"+
      ".ad-kpi .val{font-size:22px;color:var(--white);margin-top:6px}"+
      ".ad-kpi .val.g{color:var(--green)}.ad-kpi .val.r{color:var(--red)}.ad-kpi .val.c{color:var(--cyan)}"+
      ".ad-kpi .sub{font-size:9.5px;color:var(--txt-dim);margin-top:4px}"+
      ".ad-in{background:rgba(4,10,20,.7);border:1px solid var(--panel-line);color:var(--txt);"+
        "padding:5px 8px;border-radius:6px;font-family:var(--font);font-size:11px;width:88px}"+
      ".ad-in.wide{width:100%}"+
      ".ad-in:focus{outline:none;border-color:var(--panel-line-hot)}"+
      ".ad-note{font-size:10.5px;color:var(--txt-dim);line-height:1.75;margin:6px 0 12px}"+
      ".ad-warn{border-left:2px solid var(--red);padding-left:10px;color:var(--red)}"+
      ".ad-ok{border-left:2px solid var(--green);padding-left:10px;color:var(--green)}"+
      ".ad-row{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:10px}"+
      ".ad-sec{margin-bottom:18px}"+
      ".ad-scroll{overflow-x:auto}";
    document.head.appendChild(st);
  }

  const root = h("div",{});
  const body = h("div",{});
  const msg  = h("div",{class:"ad-note", style:{minHeight:"16px"}});

  const SECTIONS = [
    ["OVERVIEW",  renderOverview],
    ["PRICING",   renderPricing],
    ["USERS",     renderUsers],
    ["LEDGER",    renderLedger],
    ["STRATEGY HUB", renderHub],
    ["PAGES",     renderPages],
    ["SITE",      renderSite],
    ["AI ENGINE", renderAI],
    ["PAYMENTS",  renderPayments],
    ["SYSTEM",    renderSystem],
  ];
  let current = "OVERVIEW";

  const tabBar = h("div",{class:"ad-tabs"});
  SECTIONS.forEach(([name, fn])=>{
    const b = h("button",{class: name===current?"on":""}, name);
    b.addEventListener("click", ()=>{
      current = name;
      $$(".ad-tabs button").forEach(x=>x.classList.toggle("on", x.textContent===name));
      show(fn);
    });
    tabBar.appendChild(b);
  });

  function say(text, kind){
    msg.className = "ad-note" + (kind ? " ad-"+kind : "");
    msg.textContent = text || "";
  }

  async function show(fn){
    body.innerHTML = "";
    body.appendChild(h("div",{class:"tiny", style:{padding:"28px", textAlign:"center"}}, "loading…"));
    say("");
    try{
      const node = await fn();
      body.innerHTML = ""; body.appendChild(node);
    }catch(e){
      body.innerHTML = "";
      body.appendChild(h("div",{class:"panel"}, "Failed to load: " + (e && e.message || e)));
    }
  }

  /* Every admin call funnels through here so a 403 explains itself once. */
  async function req(path, body, method){
    const r = body || method === "DELETE"
      ? await (method === "DELETE"
          ? fetch(API.base + "/api" + path, {method:"DELETE", credentials:"include", headers:API._h(false)})
              .then(async x=>({status:x.status, ok:x.ok, data: await x.json().catch(()=>({}))}))
          : API.upost(path, body))
      : await API.uget(path);
    if(r.status === 403) throw new Error("Admin only. Set ADMIN_EMAILS on the Space to your account email.");
    if(!r.ok) throw new Error((r.data && (r.data.error || r.data.detail)) || ("HTTP " + r.status));
    return r.data;
  }

  const usd = n => (n == null ? "—" : "$" + Number(n).toLocaleString(undefined,
                    {minimumFractionDigits: Math.abs(n) < 1 ? 4 : 2, maximumFractionDigits: 4}));
  const num = n => (n == null ? "—" : Number(n).toLocaleString());
  const kpi = (label, value, cls, sub) => h("div",{class:"k"},
    h("div",{class:"lbl"}, label), h("div",{class:"val "+(cls||"")}, value),
    sub ? h("div",{class:"sub"}, sub) : "");

  /* ---------------- OVERVIEW ---------------- */
  async function renderOverview(){
    const [o, sys] = await Promise.all([req("/admin/overview?days=30"), req("/admin/system")]);
    const wrap = h("div",{});
    wrap.appendChild(h("div",{class:"ad-kpi"},
      kpi("USERS", num(o.users), "c", "+" + num(o.new_users) + " in 30d"),
      kpi("TOKEN COST 30D", usd(o.token_cost_usd), "r", num(o.calls) + " API calls"),
      kpi("CREDIT REVENUE 30D", usd(o.revenue_usd), "g", num(o.credits_burned) + " credits used"),
      kpi("MARGIN 30D", usd(o.margin_usd), o.margin_usd >= 0 ? "g" : "r",
          o.margin_pct == null ? "no revenue yet" : o.margin_pct + "% margin"),
      kpi("CREDITS OUTSTANDING", num(o.credits_outstanding), "",
          usd(o.liability_usd) + " of unearned service"),
      kpi("MODEL", o.model, "c", usd(o.credit_price_usd) + " per credit")));

    if(o.margin_usd < 0){
      wrap.appendChild(h("div",{class:"ad-note ad-warn"},
        "You are losing money on usage: tokens cost " + usd(o.token_cost_usd) +
        " against " + usd(o.revenue_usd) + " of credits consumed. Open PRICING and apply the markup."));
    }
    if(!sys.has_anthropic_key){
      wrap.appendChild(h("div",{class:"ad-note ad-warn"},
        "ANTHROPIC_API_KEY is not set — the builder is running in mock mode."));
    }
    if(!sys.db_persistent){
      wrap.appendChild(h("div",{class:"ad-note ad-warn"},
        "The database is on ephemeral storage (" + sys.db_path + "). Accounts and credits " +
        "will be wiped on the next rebuild — attach persistent storage before taking real money."));
    }
    return wrap;
  }

  /* ---------------- PRICING ---------------- */
  async function renderPricing(){
    const p = await req("/admin/pricing");
    const wrap = h("div",{});

    // --- what one creation costs, itemised -------------------------------
    const draftCost = JSON.parse(JSON.stringify(p.cost_model));
    const draftPrices = {};
    p.model_prices.forEach(m => draftPrices[m.model] = {in:m.in, out:m.out});
    const draftCredits = {...p.action_costs};
    let draftMarkup = p.markup, draftTargets = p.targets_assumed;

    const derived = h("div",{});

    function recalc(){
      // Mirrors the server's derivation so edits preview instantly; the server
      // recomputes authoritatively on save.
      const pr = draftPrices[p.model] || {in:5, out:25};
      const rows = [];
      let need = 0, binding = null;
      Object.keys(draftCost).forEach(action=>{
        let total = 0;
        (draftCost[action]||[]).forEach(s=>{
          const calls = (s.calls||0) * (s.per_target ? draftTargets : 1);
          total += calls * ((s.in_tokens||0)*pr.in + (s.out_tokens||0)*pr.out) / 1e6;
        });
        Object.values(draftSvc).forEach(c=>{
          if(c.applies_to !== action) return;
          const jobs = Math.max(1, parseInt(c.expected_jobs_per_month,10) || 1);
          total += (parseFloat(c.per_job_usd)||0) + (parseFloat(c.monthly_usd)||0)/jobs;
        });
        const cr = draftCredits[action] || 0;
        const required = cr ? total * draftMarkup / cr : null;
        if(required && required > need){ need = required; binding = action; }
        rows.push({action, cost: total, credits: cr, required});
      });
      const creditUsd = need || p.credit_price_usd;

      derived.innerHTML = "";
      derived.appendChild(h("div",{class:"ad-kpi"},
        kpi("COST OF ONE BUILD", usd(rows.find(r=>r.action==="build_text")?.cost),
            "r", draftTargets + " platform(s), from a description"),
        kpi("COST FROM A LINK", usd(rows.find(r=>r.action==="build_link")?.cost),
            "r", "video ingest + vision"),
        kpi("MARKUP", draftMarkup + "×", "c", "price ÷ our cost"),
        kpi("CREDIT PRICE", usd(creditUsd), "g",
            binding ? "set by " + binding : "derived")));

      const t = h("table",{});
      t.appendChild(h("tr",{},
        h("th",{},"CREATION"), h("th",{class:"num"},"OUR COST"),
        h("th",{class:"num"},"CREDITS"), h("th",{class:"num"},"SELLS FOR"),
        h("th",{class:"num"},"MARGIN"), h("th",{class:"num"},"MEASURED")));
      rows.forEach(r=>{
        const sells = r.credits * creditUsd;
        const marg = sells - r.cost;
        const meas = (p.actions.find(a=>a.action===r.action)||{}).measured_cost_usd;
        t.appendChild(h("tr",{},
          h("td",{}, r.action),
          h("td",{class:"num"}, usd(r.cost)),
          h("td",{class:"num"}, String(r.credits)),
          h("td",{class:"num"}, usd(sells)),
          h("td",{class:"num " + (marg>=0?"pos":"neg")}, usd(marg)),
          h("td",{class:"num muted"}, meas == null ? "—" : usd(meas))));
      });
      derived.appendChild(h("div",{class:"ad-scroll"}, t));

      // Derived platform pricing
      const pk = h("table",{});
      pk.appendChild(h("tr",{}, h("th",{},"PACK"), h("th",{class:"num"},"CREDITS"),
        h("th",{class:"num"},"PRICE"), h("th",{class:"num"},"PER CREDIT")));
      p.packs.forEach(x=>{
        const price = x.credits * creditUsd * (1 - (x.discount||0));
        const rounded = price < 10 ? Math.max(1, Math.round(price)) - 0.01
                      : price < 100 ? Math.round(price/5)*5 - 1 : Math.round(price/10)*10 - 1;
        pk.appendChild(h("tr",{}, h("td",{}, x.id),
          h("td",{class:"num"}, num(x.credits)),
          h("td",{class:"num hl"}, usd(rounded)),
          h("td",{class:"num muted"}, usd(rounded / x.credits))));
      });
      p.plans.forEach(x=>{
        const price = x.credits_per_month * creditUsd * (1 - (x.discount||0));
        const rounded = price < 10 ? Math.max(1, Math.round(price)) - 0.01
                      : price < 100 ? Math.round(price/5)*5 - 1 : Math.round(price/10)*10 - 1;
        pk.appendChild(h("tr",{}, h("td",{}, x.id + " /mo"),
          h("td",{class:"num"}, num(x.credits_per_month)),
          h("td",{class:"num hl"}, usd(rounded)),
          h("td",{class:"num muted"}, usd(rounded / x.credits_per_month))));
      });
      derived.appendChild(h("div",{style:{marginTop:"14px"}},
        h("div",{class:"lbl", style:{fontSize:"8.5px", letterSpacing:".2em", color:"var(--txt-faint)", marginBottom:"6px"}},
          "DERIVED PLATFORM PRICING"),
        h("div",{class:"ad-scroll"}, pk)));
    }

    // --- token prices ----------------------------------------------------
    const priceTable = h("table",{});
    priceTable.appendChild(h("tr",{}, h("th",{},"MODEL"),
      h("th",{class:"num"},"$/M INPUT"), h("th",{class:"num"},"$/M OUTPUT"), h("th",{},"")));
    p.model_prices.forEach(m=>{
      const i = h("input",{class:"ad-in", type:"number", step:"0.01", value:String(m.in)});
      const o = h("input",{class:"ad-in", type:"number", step:"0.01", value:String(m.out)});
      i.addEventListener("input", ()=>{ draftPrices[m.model].in = parseFloat(i.value)||0; recalc(); });
      o.addEventListener("input", ()=>{ draftPrices[m.model].out = parseFloat(o.value)||0; recalc(); });
      priceTable.appendChild(h("tr",{},
        h("td",{class: m.model===p.model ? "hl" : ""}, m.model),
        h("td",{class:"num"}, i), h("td",{class:"num"}, o),
        h("td",{class:"muted tiny"}, m.model===p.model ? "← in use" : "")));
    });

    // --- per-creation cost factors --------------------------------------
    const factors = h("div",{});
    Object.keys(draftCost).forEach(action=>{
      const t = h("table",{});
      t.appendChild(h("tr",{}, h("th",{},"STAGE"), h("th",{class:"num"},"CALLS"),
        h("th",{class:"num"},"IN TOKENS"), h("th",{class:"num"},"OUT TOKENS"), h("th",{},"PER PLATFORM")));
      (draftCost[action]||[]).forEach((s,idx)=>{
        const mk = (key, step)=>{
          const el = h("input",{class:"ad-in", type:"number", step:step||"1", value:String(s[key]||0)});
          el.addEventListener("input", ()=>{ draftCost[action][idx][key] = parseInt(el.value,10)||0; recalc(); });
          return el;
        };
        const pt = h("input",{type:"checkbox"});
        if(s.per_target) pt.setAttribute("checked","checked");
        pt.addEventListener("change", ()=>{ draftCost[action][idx].per_target = pt.checked; recalc(); });
        t.appendChild(h("tr",{}, h("td",{}, s.stage), h("td",{class:"num"}, mk("calls")),
          h("td",{class:"num"}, mk("in_tokens")), h("td",{class:"num"}, mk("out_tokens")),
          h("td",{}, pt)));
      });
      const credIn = h("input",{class:"ad-in", type:"number", value:String(draftCredits[action]||0)});
      credIn.addEventListener("input", ()=>{ draftCredits[action] = parseInt(credIn.value,10)||0; recalc(); });
      factors.appendChild(h("div",{class:"ad-sec"},
        h("div",{class:"ad-row"},
          h("b",{class:"hl"}, action),
          h("span",{class:"tiny muted"}, "charges"), credIn, h("span",{class:"tiny muted"}, "credits")),
        h("div",{class:"ad-scroll"}, t)));
    });

    // --- third-party service costs ---------------------------------------
    const draftSvc = JSON.parse(JSON.stringify(p.service_costs || {}));
    const svcBox = h("div",{});
    Object.keys(draftSvc).forEach(key=>{
      const c = draftSvc[key];
      const f = (field, step)=>{
        const el = h("input",{class:"ad-in", type:"number", step: step||"0.01",
          value: String(c[field] != null ? c[field] : 0)});
        el.addEventListener("input", ()=>{
          draftSvc[key][field] = parseFloat(el.value) || 0; recalc();
        });
        return el;
      };
      svcBox.appendChild(h("div",{class:"ad-sec"},
        h("div",{class:"ad-row"}, h("b",{class:"hl"}, c.label || key),
          h("span",{class:"tiny muted"}, "applies to " + (c.applies_to || "—"))),
        h("div",{class:"ad-row"},
          h("span",{class:"tiny muted"}, "PER DOWNLOAD $"), f("per_job_usd"),
          h("span",{class:"tiny muted"}, "MONTHLY $"), f("monthly_usd"),
          h("span",{class:"tiny muted"}, "BUILDS / MONTH"), f("expected_jobs_per_month", "1"))));
    });

    // --- controls --------------------------------------------------------
    const markupIn = h("input",{class:"ad-in", type:"number", step:"0.5", value:String(draftMarkup)});
    markupIn.addEventListener("input", ()=>{ draftMarkup = parseFloat(markupIn.value)||1; recalc(); });
    const targetsIn = h("input",{class:"ad-in", type:"number", min:"1", max:"3", value:String(draftTargets)});
    targetsIn.addEventListener("input", ()=>{ draftTargets = Math.max(1, parseInt(targetsIn.value,10)||1); recalc(); });

    const saveBtn = h("button",{class:"chip", style:{cursor:"pointer"}}, "SAVE INPUTS");
    saveBtn.addEventListener("click", async ()=>{
      try{
        await req("/admin/pricing", {
          model_prices: draftPrices, cost_model: draftCost, service_costs: draftSvc,
          action_costs: draftCredits, markup: draftMarkup, targets_assumed: draftTargets,
        });
        say("Saved. Nothing customer-facing changed yet — press PUBLISH to move live prices.", "ok");
      }catch(e){ say(e.message, "warn"); }
    });

    const applyBtn = h("button",{class:"chip on", style:{cursor:"pointer"}}, "PUBLISH PRICES →");
    applyBtn.addEventListener("click", async ()=>{
      if(!confirm("This changes what customers pay: credit price, packs, and monthly plans " +
                  "all move to the derived numbers. Continue?")) return;
      try{
        const r = await req("/admin/pricing/apply", {});
        say("Published. Credit is now " + usd(r.credit_price_usd) + " and the pack/plan " +
            "prices on the ACCOUNT page have been updated.", "ok");
      }catch(e){ say(e.message, "warn"); }
    });

    const calBtn = h("button",{class:"chip", style:{cursor:"pointer"}}, "CALIBRATE FROM REAL USAGE");
    calBtn.addEventListener("click", async ()=>{
      try{
        const r = await req("/admin/pricing/calibrate", {});
        const done = (r.updated||[]).map(x=>x.action).join(", ") || "nothing";
        say("Replaced estimates with measured averages for: " + done +
            ". Actions with fewer than 3 real jobs were left alone.", "ok");
        show(renderPricing);
      }catch(e){ say(e.message, "warn"); }
    });

    wrap.appendChild(panel("WHAT A CREATION COSTS", null,
      "token prices → cost per build → credit price → platform pricing", derived));
    wrap.appendChild(h("div",{class:"ad-row", style:{marginTop:"4px"}},
      h("span",{class:"tiny muted"}, "MARKUP ×"), markupIn,
      h("span",{class:"tiny muted"}, "PLATFORMS ASSUMED"), targetsIn,
      saveBtn, applyBtn, calBtn));
    wrap.appendChild(h("div",{class:"section-gap"}));
    wrap.appendChild(panel("TOKEN PRICES", null, "USD per million tokens — edit when Anthropic changes them",
      h("div",{class:"ad-scroll"}, priceTable)));
    wrap.appendChild(h("div",{class:"section-gap"}));
    wrap.appendChild(panel("COST FACTORS PER CREATION", null,
      "every API call a job makes, and what it charges", factors));
    wrap.appendChild(h("div",{class:"section-gap"}));
    wrap.appendChild(panel("THIRD-PARTY SERVICES", null,
      "costs that are not Anthropic tokens",
      h("div",{class:"ad-note"},
        "Enter whichever way you are billed. A per-download fee goes in the first "
        + "box; a monthly subscription goes in the second and is divided by your "
        + "expected build volume, because a flat fee only becomes a per-build cost "
        + "once you know how many builds it covers. Both feed the credit price."),
      svcBox));

    recalc();
    return wrap;
  }

  /* ---------------- USERS ---------------- */
  async function renderUsers(){
    const wrap = h("div",{});
    const search = h("input",{class:"ad-in wide", placeholder:"search by email…",
      style:{maxWidth:"320px"}});
    const listBox = h("div",{});

    async function load(){
      const d = await req("/admin/users?limit=200&q=" + encodeURIComponent(search.value||""));
      const t = h("table",{});
      t.appendChild(h("tr",{}, h("th",{},"EMAIL"), h("th",{class:"num"},"CREDITS"),
        h("th",{},"PLAN"), h("th",{class:"num"},"TOKEN COST"), h("th",{},"ROLE"), h("th",{},"ACTIONS")));
      (d.users||[]).forEach(u=>{
        const amt = h("input",{class:"ad-in", type:"number", placeholder:"±", style:{width:"70px"}});
        const give = h("button",{class:"chip", style:{cursor:"pointer"}}, "APPLY");
        give.addEventListener("click", async ()=>{
          const delta = parseInt(amt.value,10);
          if(!delta){ say("Enter a non-zero amount (negative to claw back).", "warn"); return; }
          try{
            const r = await req("/admin/users/"+u.id+"/credits", {delta, reason:"manual adjustment"});
            say(u.email + " → " + r.balance + " credits.", "ok"); load();
          }catch(e){ say(e.message, "warn"); }
        });
        const roleBtn = h("button",{class:"chip"+(u.is_admin?" on":""), style:{cursor:"pointer"}},
          u.is_admin ? "ADMIN" : "MAKE ADMIN");
        roleBtn.addEventListener("click", async ()=>{
          try{
            await req("/admin/users/"+u.id+"/admin", {admin: !u.is_admin});
            load();
          }catch(e){ say(e.message, "warn"); }
        });
        const del = h("button",{class:"chip warn", style:{cursor:"pointer"}}, "DELETE");
        del.addEventListener("click", async ()=>{
          if(!confirm("Delete " + u.email + " and all their credits, ledger and sessions? " +
                      "This cannot be undone.")) return;
          try{ await req("/admin/users/"+u.id, null, "DELETE"); say("Deleted.", "ok"); load(); }
          catch(e){ say(e.message, "warn"); }
        });
        t.appendChild(h("tr",{},
          h("td",{}, u.email || u.id),
          h("td",{class:"num hl"}, num(u.balance)),
          h("td",{class:"muted"}, u.plan ? (u.plan + " · " + (u.status||"")) : "—"),
          h("td",{class:"num muted"}, usd(u.token_cost_usd)),
          h("td",{}, roleBtn),
          h("td",{}, h("div",{class:"ad-row", style:{marginBottom:0}}, amt, give, del))));
      });
      listBox.innerHTML = "";
      listBox.appendChild(h("div",{class:"ad-scroll"}, t));
      if(!(d.users||[]).length) listBox.appendChild(h("div",{class:"ad-note"}, "No users yet."));
    }
    let deb; search.addEventListener("input", ()=>{ clearTimeout(deb); deb = setTimeout(load, 250); });
    await load();
    wrap.appendChild(panel("USERS", null, "credits, roles, removal",
      h("div",{class:"ad-row"}, search), listBox));
    return wrap;
  }

  /* ---------------- LEDGER ---------------- */
  async function renderLedger(){
    const d = await req("/admin/ledger?limit=200");
    const t = h("table",{});
    t.appendChild(h("tr",{}, h("th",{},"WHEN"), h("th",{},"USER"),
      h("th",{class:"num"},"DELTA"), h("th",{class:"num"},"BALANCE"), h("th",{},"REASON")));
    (d.entries||[]).forEach(e=>{
      t.appendChild(h("tr",{},
        h("td",{class:"muted"}, e.ts ? new Date(e.ts*1000).toLocaleString() : "—"),
        h("td",{}, e.email || e.user_id),
        h("td",{class:"num " + (e.delta>=0?"pos":"neg")}, (e.delta>0?"+":"") + e.delta),
        h("td",{class:"num muted"}, num(e.balance)),
        h("td",{class:"muted"}, e.reason || "")));
    });
    return panel("CREDIT LEDGER", null, "every grant and charge",
      h("div",{class:"ad-scroll"}, t));
  }

  /* ---------------- STRATEGY HUB ---------------- */
  async function renderHub(){
    const wrap = h("div",{});
    const [d, fee] = await Promise.all([
      req("/hub/strategies"), req("/hub/admin/platform-fee"),
    ]);

    /* ---- editor ---- */
    const form = {};
    const field = (key, label, ph, opts)=>{
      const el = (opts && opts.area)
        ? h("textarea",{class:"ad-in wide", rows: String(opts.rows||4), placeholder:ph||""})
        : h("input",{class:"ad-in wide", placeholder:ph||"", type:(opts&&opts.type)||"text"});
      form[key] = el;
      return h("div",{class:"field"}, h("label",{class:"fl"}, label), el);
    };
    const pubCb = h("input",{type:"checkbox"});
    let editingId = "";

    function fill(s){
      editingId = s ? s.id : "";
      form.name.value = s ? (s.name||"") : "";
      form.summary.value = s ? (s.summary||"") : "";
      form.description.value = s ? (s.description||"") : "";
      form.platform.value = s ? (s.platform||"pine") : "pine";
      form.price_credits.value = s ? String(s.price_credits||0) : "50";
      form.purchase_credits.value = s ? String(s.purchase_credits||0) : "0";
      form.tv_script_url.value = s ? (s.tv_script_url||"") : "";
      form.tags.value = s ? (s.tags||"") : "";
      form.code.value = s ? (s.code||"") : "";
      pubCb.checked = s ? !!s.published : false;
      say(s ? ("Editing “" + s.name + "”.") : "New strategy.", "ok");
    }

    const saveBtn = h("button",{class:"chip on", style:{cursor:"pointer"}}, "SAVE STRATEGY");
    saveBtn.addEventListener("click", async ()=>{
      try{
        await req("/hub/admin/strategies", {
          id: editingId,
          name: form.name.value, summary: form.summary.value,
          description: form.description.value, platform: form.platform.value,
          code: form.code.value, price_credits: parseInt(form.price_credits.value,10)||0,
          purchase_credits: parseInt(form.purchase_credits.value,10)||0,
          tv_script_url: form.tv_script_url.value, tags: form.tags.value,
          published: pubCb.checked,
        });
        say("Saved" + (pubCb.checked ? " and published — it is live in the library." :
            " as a draft — customers cannot see it yet."), "ok");
        show(renderHub);
      }catch(e){ say(e.message, "warn"); }
    });
    const newBtn = h("button",{class:"chip", style:{cursor:"pointer"}}, "+ NEW");
    newBtn.addEventListener("click", ()=>fill(null));

    const editor = panel("PUBLISH A STRATEGY", null,
      "what customers licence — the source is only ever released by a purchase",
      field("name","NAME","e.g. Liquidity Sweep Reversal"),
      field("summary","ONE-LINE SUMMARY","shown on the library card"),
      field("description","DESCRIPTION","how it works, which markets, expected behaviour",{area:true,rows:4}),
      h("div",{class:"ad-row"},
        h("div",{style:{flex:"1"}}, field("platform","PLATFORM","pine | mt5 | ninjatrader")),
        h("div",{style:{flex:"1"}}, field("price_credits","CREDITS / MONTH","50",{type:"number"})),
        h("div",{style:{flex:"1"}}, field("purchase_credits","CREDITS TO BUY THE CODE","0",{type:"number"}))),
      h("div",{class:"tiny muted", style:{margin:"-4px 0 10px", lineHeight:"1.75"}},
        "Two separate products. The monthly price buys TradingView access to run the "
        + "strategy and never reveals the source. The buy price is a one-off charge that "
        + "hands over the code permanently — set it to 0 to keep the source off the market."),
      field("tags","TAGS","comma separated, e.g. scalping, forex"),
      field("tv_script_url","TRADINGVIEW SCRIPT URL","leave blank if there is no TradingView script"),
      field("code","STRATEGY CODE","paste the Pine / MQL5 / NinjaScript here",{area:true,rows:10}),
      h("div",{class:"ad-row"}, pubCb, h("b",{}, "PUBLISHED"),
        h("span",{class:"tiny muted"}, "unchecked = draft, hidden from customers")),
      h("div",{class:"ad-row"}, saveBtn, newBtn));

    /* ---- existing strategies ---- */
    const t = h("table",{});
    t.appendChild(h("tr",{}, h("th",{},"NAME"), h("th",{},"PLATFORM"),
      h("th",{class:"num"},"CREDITS/MO"), h("th",{class:"num"},"BUY CODE"),
      h("th",{},"STATE"), h("th",{},"")));
    (d.strategies||[]).forEach(s=>{
      const ed = h("button",{class:"chip", style:{cursor:"pointer"}}, "EDIT");
      ed.addEventListener("click", async ()=>{
        try{ fill(await req("/hub/strategies/" + s.id)); window.scrollTo({top:0, behavior:"smooth"}); }
        catch(e){ say(e.message, "warn"); }
      });
      const del = h("button",{class:"chip warn", style:{cursor:"pointer"}}, "DELETE");
      del.addEventListener("click", async ()=>{
        if(!confirm("Delete “" + s.name + "”? Every licence for it is removed too.")) return;
        try{ await req("/hub/admin/strategies/" + s.id, null, "DELETE");
             say("Deleted.", "ok"); show(renderHub); }
        catch(e){ say(e.message, "warn"); }
      });
      t.appendChild(h("tr",{},
        h("td",{}, s.name), h("td",{class:"muted"}, s.platform),
        h("td",{class:"num hl"}, String(s.price_credits)),
        h("td",{class:"num"}, s.purchase_credits > 0 ? String(s.purchase_credits) : "—"),
        h("td",{class: s.published ? "pos" : "muted"}, s.published ? "PUBLISHED" : "draft"),
        h("td",{}, h("div",{class:"ad-row", style:{marginBottom:0}}, ed, del))));
    });

    /* ---- licences + TradingView queue ---- */
    const lic = await req("/hub/admin/licenses");
    const lt = h("table",{});
    lt.appendChild(h("tr",{}, h("th",{},"CUSTOMER"), h("th",{},"STRATEGY"),
      h("th",{},"TRADINGVIEW"), h("th",{},"ACCESS"), h("th",{},"RENEWS"), h("th",{},"")));
    (lic.licenses||[]).forEach(l=>{
      const mark = (state, label, cls)=>{
        const b = h("button",{class:"chip"+(cls||""), style:{cursor:"pointer"}}, label);
        b.addEventListener("click", async ()=>{
          try{ await req("/hub/admin/licenses/"+l.id+"/tradingview", {state});
               say("Marked " + state + ".", "ok"); show(renderHub); }
          catch(e){ say(e.message, "warn"); }
        });
        return b;
      };
      lt.appendChild(h("tr",{},
        h("td",{}, l.email || l.user_id),
        h("td",{}, l.strategy || "—"),
        h("td",{class:"hl"}, l.tv_username || "—"),
        h("td",{class: l.tv_access==="granted" ? "pos" : l.tv_access==="pending" ? "" : "muted"},
          (l.tv_access||"none").toUpperCase()),
        h("td",{class:"muted"}, l.renews_at ? new Date(l.renews_at*1000).toLocaleDateString() : "—"),
        h("td",{}, h("div",{class:"ad-row", style:{marginBottom:0}},
          l.tv_access === "granted" ? mark("revoked","REVOKE"," warn") : mark("granted","MARK GRANTED")))));
    });

    const exportBtn = h("button",{class:"chip", style:{cursor:"pointer"}}, "EXPORT USERNAMES (CSV)");
    exportBtn.addEventListener("click", ()=>{
      const rows = [["email","tradingview_username","strategy","access","renews_at"]].concat(
        (lic.licenses||[]).filter(l=>l.tv_username).map(l=>[
          l.email||l.user_id, l.tv_username, l.strategy||"",
          l.tv_access||"none", l.renews_at ? new Date(l.renews_at*1000).toISOString() : ""]));
      const csv = rows.map(r=>r.map(x=>'"'+String(x).replace(/"/g,'""')+'"').join(",")).join("\n");
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([csv], {type:"text/csv"}));
      a.download = "tradingview-access.csv"; a.click(); URL.revokeObjectURL(a.href);
    });

    /* ---- platform access fee ---- */
    const feeOn = h("input",{type:"checkbox"});
    if(fee.enabled) feeOn.setAttribute("checked","checked");
    const feeCr = h("input",{class:"ad-in", type:"number", value:String(fee.credits||0)});
    const feeGr = h("input",{class:"ad-in", type:"number", value:String(fee.grace_days||7)});
    const feeSave = h("button",{class:"chip on", style:{cursor:"pointer"}}, "SAVE PLATFORM FEE");
    feeSave.addEventListener("click", async ()=>{
      try{
        await req("/hub/admin/platform-fee", {
          enabled: feeOn.checked,
          credits: parseInt(feeCr.value,10)||0,
          grace_days: parseInt(feeGr.value,10)||0,
        });
        say("Saved.", "ok");
      }catch(e){ say(e.message, "warn"); }
    });

    wrap.appendChild(editor);
    wrap.appendChild(h("div",{class:"section-gap"}));
    wrap.appendChild(panel("PUBLISHED STRATEGIES", null,
      (d.strategies||[]).length + " total", h("div",{class:"ad-scroll"}, t)));
    wrap.appendChild(h("div",{class:"section-gap"}));
    wrap.appendChild(panel("LICENCES & TRADINGVIEW ACCESS", null,
      "usernames to grant in TradingView or hand to Whop",
      h("div",{class:"ad-note"},
        "TradingView has no API for adding a user to an invite-only script, so the grant "
        + "itself happens in TradingView or Whop. Export the usernames, grant them there, "
        + "then mark them granted here so the customer sees it."),
      h("div",{class:"ad-row"}, exportBtn),
      h("div",{class:"ad-scroll"}, lt)));
    wrap.appendChild(h("div",{class:"section-gap"}));
    wrap.appendChild(panel("PLATFORM ACCESS FEE", null, "a monthly credit charge just to use TradeX",
      h("div",{class:"ad-note"},
        "Off by default. When on, each customer is charged this many credits every 30 days, "
        + "taken the next time they use the app. Inside the grace period a late payer is not "
        + "locked out."),
      h("div",{class:"ad-row"}, feeOn, h("b",{}, "ENABLED"),
        h("span",{class:"tiny muted"}, "CREDITS / MONTH"), feeCr,
        h("span",{class:"tiny muted"}, "GRACE DAYS"), feeGr, feeSave)));

    fill(null);
    return wrap;
  }

  /* ---------------- PAGES ---------------- */
  async function renderPages(){
    const c = await req("/admin/config");
    const wrap = h("div",{});
    const rows = h("div",{});
    const draft = {...c.pages};
    (c.page_catalog||[]).forEach(name=>{
      const cb = h("input",{type:"checkbox"});
      if(draft[name]) cb.setAttribute("checked","checked");
      cb.addEventListener("change", ()=>{ draft[name] = cb.checked; });
      rows.appendChild(h("div",{class:"ad-row"}, cb, h("b",{}, name)));
    });
    const save = h("button",{class:"chip on", style:{cursor:"pointer"}}, "SAVE VISIBILITY");
    save.addEventListener("click", async ()=>{
      try{ await req("/admin/config", {pages: draft});
        say("Saved. Reload to see the nav update.", "ok"); }
      catch(e){ say(e.message, "warn"); }
    });
    wrap.appendChild(panel("PAGE VISIBILITY", null, "which tabs customers can reach",
      h("div",{class:"ad-note"}, "HOME is always visible. Unchecking a page hides it from the nav " +
        "and blocks its route; admins always see everything."),
      rows, h("div",{class:"ad-row"}, save)));
    return wrap;
  }

  /* ---------------- SITE ---------------- */
  async function renderSite(){
    const c = await req("/admin/site");
    const draft = JSON.parse(JSON.stringify(c));
    const wrap = h("div",{});

    const txt = (key, label, ph, area)=>{
      const el = area
        ? h("textarea",{class:"ad-in wide", rows:"3", placeholder:ph||""})
        : h("input",{class:"ad-in wide", placeholder:ph||""});
      el.value = draft[key] || "";
      el.addEventListener("input", ()=>{ draft[key] = el.value; });
      return h("div",{class:"field"}, h("label",{class:"fl"}, label), el);
    };

    const annOn = h("input",{type:"checkbox"});
    if(draft.announcement.enabled) annOn.setAttribute("checked","checked");
    annOn.addEventListener("change", ()=>{ draft.announcement.enabled = annOn.checked; });
    const annTxt = h("input",{class:"ad-in wide", placeholder:"shown as a banner on every page"});
    annTxt.value = draft.announcement.text || "";
    annTxt.addEventListener("input", ()=>{ draft.announcement.text = annTxt.value; });
    const annLvl = h("select",{class:"ad-in", style:{width:"110px"}});
    ["info","good","warn"].forEach(v=>{
      const o = h("option",{value:v}, v.toUpperCase());
      if(draft.announcement.level === v) o.setAttribute("selected","selected");
      annLvl.appendChild(o);
    });
    annLvl.addEventListener("change", ()=>{ draft.announcement.level = annLvl.value; });

    const mtOn = h("input",{type:"checkbox"});
    if(draft.maintenance.enabled) mtOn.setAttribute("checked","checked");
    mtOn.addEventListener("change", ()=>{ draft.maintenance.enabled = mtOn.checked; });
    const mtTxt = h("input",{class:"ad-in wide", placeholder:"what visitors see while it is down"});
    mtTxt.value = draft.maintenance.message || "";
    mtTxt.addEventListener("input", ()=>{ draft.maintenance.message = mtTxt.value; });

    const suOn = h("input",{type:"checkbox"});
    if(draft.signup_enabled) suOn.setAttribute("checked","checked");
    suOn.addEventListener("change", ()=>{ draft.signup_enabled = suOn.checked; });
    const suCr = h("input",{class:"ad-in", type:"number", value:String(draft.signup_credits||0)});
    suCr.addEventListener("input", ()=>{ draft.signup_credits = parseInt(suCr.value,10)||0; });

    const save = h("button",{class:"chip on", style:{cursor:"pointer"}}, "SAVE SITE");
    save.addEventListener("click", async ()=>{
      try{ await req("/admin/site", draft);
        say("Saved. Reload the page to see branding and banners update.", "ok"); }
      catch(e){ say(e.message, "warn"); }
    });

    wrap.appendChild(panel("BRANDING & COPY", null, "what visitors read",
      txt("brand_name","PRODUCT NAME","TRADEX"),
      txt("tagline","TAGLINE","AI STRATEGY BUILDER"),
      txt("hero_title","HOME HEADLINE"),
      txt("hero_body","HOME PARAGRAPH", "", true),
      txt("support_email","SUPPORT EMAIL"),
      txt("footer_note","FOOTER NOTE")));
    wrap.appendChild(h("div",{class:"section-gap"}));
    wrap.appendChild(panel("ANNOUNCEMENT BAR", null, "a message across every page",
      h("div",{class:"ad-row"}, annOn, h("b",{}, "SHOW"), annLvl),
      annTxt));
    wrap.appendChild(h("div",{class:"section-gap"}));
    wrap.appendChild(panel("ACCESS", null, "registration and downtime",
      h("div",{class:"ad-row"}, suOn, h("b",{}, "SIGNUPS OPEN"),
        h("span",{class:"tiny muted"}, "STARTING CREDITS"), suCr),
      h("div",{class:"ad-row"}, mtOn, h("b",{}, "MAINTENANCE MODE")),
      mtTxt,
      h("div",{class:"ad-note"},
        "Maintenance hides the app from customers but never from admins — you keep "
        + "access to this dashboard while it is on.")));
    wrap.appendChild(h("div",{class:"ad-row", style:{marginTop:"12px"}}, save));
    return wrap;
  }

  /* ---------------- AI ENGINE ---------------- */
  async function renderAI(){
    const a = await req("/admin/ai");
    const draft = {...a};
    const wrap = h("div",{});

    const modelSel = h("select",{class:"ad-in", style:{width:"200px"}});
    (a.model_choices||[]).forEach(m=>{
      const o = h("option",{value:m}, m);
      if(m === a.model) o.setAttribute("selected","selected");
      modelSel.appendChild(o);
    });
    modelSel.addEventListener("change", ()=>{ draft.model = modelSel.value; });

    const effSel = h("select",{class:"ad-in", style:{width:"120px"}});
    ["low","medium","high","xhigh","max"].forEach(v=>{
      const o = h("option",{value:v}, v.toUpperCase());
      if(a.effort === v) o.setAttribute("selected","selected");
      effSel.appendChild(o);
    });
    effSel.addEventListener("change", ()=>{ draft.effort = effSel.value; });

    const iv = h("input",{class:"ad-in", type:"number", value:String(a.frame_interval_sec)});
    iv.addEventListener("input", ()=>{ draft.frame_interval_sec = parseInt(iv.value,10)||5; });
    const mf = h("input",{class:"ad-in", type:"number", value:String(a.max_frames)});
    mf.addEventListener("input", ()=>{ draft.max_frames = parseInt(mf.value,10)||24; });
    const vh = h("input",{class:"ad-in", type:"number", value:String(a.video_height||720)});
    vh.addEventListener("input", ()=>{ draft.video_height = parseInt(vh.value,10)||720; });

    const save = h("button",{class:"chip on", style:{cursor:"pointer"}}, "SAVE AI SETTINGS");
    save.addEventListener("click", async ()=>{
      try{ await req("/admin/ai", draft); say("Saved — applies to the next build.", "ok"); }
      catch(e){ say(e.message, "warn"); }
    });

    wrap.appendChild(panel("AI ENGINE", null, "quality and cost live on the same dial",
      h("div",{class:"ad-row"}, h("span",{class:"tiny muted"}, "MODEL"), modelSel,
        h("span",{class:"tiny muted"}, "EFFORT"), effSel),
      h("div",{class:"ad-note"},
        "Model choice is the biggest cost lever: Sonnet 5 costs $3/$15 per million tokens "
        + "against Opus 5 at $5/$25, so moving here roughly halves the bill. Effort controls "
        + "how much the model thinks before answering."),
      h("div",{class:"ad-row"},
        h("span",{class:"tiny muted"}, "VIDEO: SECONDS BETWEEN SCREENSHOTS"), iv,
        h("span",{class:"tiny muted"}, "MAX SCREENSHOTS"), mf),
      h("div",{class:"ad-note"},
        "Screenshot count is what makes a link build expensive — every frame is a vision "
        + "call. Halving the cap roughly halves the cost of building from a video."),
      h("div",{class:"ad-row"},
        h("span",{class:"tiny muted"}, "VIDEO DOWNLOAD RESOLUTION (px height)"), vh),
      h("div",{class:"ad-note"},
        "Chart text stays readable at 720p. This only matters once downloads run "
        + "through a metered residential proxy, where every step above the cap is "
        + "bandwidth you pay for and the vision model never uses. 480 roughly halves it "
        + "again if your proxy is billed per gigabyte."),
      h("div",{class:"ad-row"}, save)));
    return wrap;
  }

  /* ---------------- PAYMENTS ---------------- */
  async function renderPayments(){
    const p = await req("/admin/payments");
    const wrap = h("div",{});
    const draft = JSON.parse(JSON.stringify(p));

    const toggle = (key, label, note)=>{
      const cb = h("input",{type:"checkbox"});
      if(draft[key]) cb.setAttribute("checked","checked");
      cb.addEventListener("change", ()=>{ draft[key] = cb.checked; });
      return h("div",{class:"ad-row"}, cb, h("b",{}, label),
        note ? h("span",{class:"tiny muted"}, note) : "");
    };

    const ppEmail = h("input",{class:"ad-in wide", placeholder:"paypal.me handle or business email",
      value: draft.paypal_email || "", style:{maxWidth:"340px"}});
    ppEmail.addEventListener("input", ()=>{ draft.paypal_email = ppEmail.value; });

    const walletBox = h("div",{});
    function drawWallets(){
      walletBox.innerHTML = "";
      (draft.crypto_wallets||[]).forEach((w,i)=>{
        const f = (key, ph, width)=>{
          const el = h("input",{class:"ad-in", placeholder:ph, value:w[key]||"",
            style:{width: width||"120px"}});
          el.addEventListener("input", ()=>{ draft.crypto_wallets[i][key] = el.value; });
          return el;
        };
        const rm = h("button",{class:"chip warn", style:{cursor:"pointer"}}, "REMOVE");
        rm.addEventListener("click", ()=>{ draft.crypto_wallets.splice(i,1); drawWallets(); });
        walletBox.appendChild(h("div",{class:"ad-row"},
          f("symbol","BTC","70px"), f("chain","chain (e.g. ERC-20)","150px"),
          f("address","wallet address","320px"), f("note","note","120px"), rm));
      });
      const add = h("button",{class:"chip", style:{cursor:"pointer"}}, "+ ADD WALLET");
      add.addEventListener("click", ()=>{
        draft.crypto_wallets = draft.crypto_wallets || [];
        draft.crypto_wallets.push({symbol:"", chain:"", address:"", note:""});
        drawWallets();
      });
      walletBox.appendChild(h("div",{class:"ad-row"}, add));
    }
    drawWallets();

    const save = h("button",{class:"chip on", style:{cursor:"pointer"}}, "SAVE PAYMENT METHODS");
    save.addEventListener("click", async ()=>{
      try{
        await req("/admin/payments", {
          stripe_enabled: draft.stripe_enabled, paypal_enabled: draft.paypal_enabled,
          crypto_enabled: draft.crypto_enabled, paypal_email: draft.paypal_email,
          crypto_wallets: draft.crypto_wallets, crypto_note: draft.crypto_note,
        });
        say("Saved. Checkout will offer exactly these methods.", "ok");
      }catch(e){ say(e.message, "warn"); }
    });

    wrap.appendChild(panel("PAYMENT METHODS", null, "how customers can pay",
      toggle("stripe_enabled", "CARD (Stripe)",
        p.stripe_live ? "live — STRIPE_SECRET_KEY is set" : "mock — set STRIPE_SECRET_KEY to charge for real"),
      toggle("paypal_enabled", "PAYPAL", p.paypal_live ? "live" : "manual — pays to the address below"),
      h("div",{class:"ad-row"}, h("span",{class:"tiny muted"}, "PAYPAL"), ppEmail),
      toggle("crypto_enabled", "CRYPTO", "direct to your wallet — you confirm the transaction"),
      h("div",{class:"ad-note"},
        "Crypto is non-custodial: the customer sends to an address you own and pastes the " +
        "transaction hash. Credits are granted once you confirm it. Add at least one wallet " +
        "or the option stays hidden."),
      walletBox,
      h("div",{class:"ad-row"}, save)));
    return wrap;
  }

  /* ---------------- SYSTEM ---------------- */
  async function renderSystem(){
    const s = await req("/admin/system");
    const flag = (label, ok, note)=> h("tr",{},
      h("td",{}, label),
      h("td",{class: ok ? "pos" : "neg"}, ok ? "YES" : "NO"),
      h("td",{class:"muted"}, note||""));
    const t = h("table",{});
    t.appendChild(h("tr",{}, h("th",{},"CHECK"), h("th",{},"STATE"), h("th",{},"NOTE")));
    t.appendChild(flag("Anthropic API key", s.has_anthropic_key, "builder runs live"));
    t.appendChild(flag("Stripe live", s.stripe_live, s.stripe_live ? "" : "payments are mock grants"));
    t.appendChild(flag("Admin emails configured", s.admin_emails_set, "ADMIN_EMAILS space variable"));
    t.appendChild(flag("YouTube search key", s.youtube_search_key,
      s.youtube_search_key ? "Discover search works"
        : "set YOUTUBE_API_KEY — without it Discover search cannot work from this server"));
    t.appendChild(flag("TradingView chart images", s.chartimg_key,
      s.chartimg_key ? "levels drawn on real TradingView charts"
        : "set CHARTIMG_API_KEY — without it the built-in candle chart is used"));
    t.appendChild(flag("ytdlp.online API key", s.ytdlp_online_key,
      s.ytdlp_online_key ? "video ingest works via their servers"
        : "set YTDLP_ONLINE_API_KEY to ingest videos this server cannot reach"));
    t.appendChild(flag("Instagram cookies", s.ytdlp_cookies_instagram,
      s.ytdlp_cookies_instagram ? "" : "set YTDLP_COOKIES_INSTAGRAM — Instagram needs its own "
        + "session; a YouTube cookie export does not carry one"));
    t.appendChild(flag("YouTube cookies", s.ytdlp_cookies,
      s.ytdlp_cookies ? "" : "optional — an alternative to the API for direct ingest"));
    t.appendChild(flag("yt-dlp proxy", s.ytdlp_proxy,
      s.ytdlp_proxy ? "" : "optional — a residential proxy also unblocks video ingest"));
    t.appendChild(flag("Database persistent", s.db_persistent, s.db_path));
    t.appendChild(flag("Local mode", s.local_mode, s.local_mode ? "no auth or credit gate" : "web SaaS"));
    t.appendChild(flag("Genetic campaign autostart", s.auto_campaign, "AUTO_CAMPAIGN"));
    const c = s.counts || {};

    /* The bundled price CSVs carry no timestamps, so nothing can tell how stale
       they are — they simply stop matching the market, and the AI keeps placing
       levels around prices that have moved. This pulls current bars. */
    const refBtn = h("button",{class:"chip on", style:{cursor:"pointer"}},
      "↻ REFRESH MARKET DATA");
    const refOut = h("div",{class:"ad-note"});
    refBtn.addEventListener("click", async ()=>{
      if(!confirm("Re-download current price bars for the tracked instruments? "
                  + "Takes a minute or two and runs through the residential proxy.")) return;
      refBtn.disabled = true; refBtn.textContent = "DOWNLOADING…";
      refOut.textContent = "Fetching fresh bars — this is a network job, please wait.";
      try{
        const d = await req("/analysis/refresh", {timeframes:["H1","M15"]});
        const ok = (d.refreshed || []).length, bad = (d.failed || []).length;
        refOut.innerHTML = "";
        refOut.appendChild(h("div",{style:{color: ok ? "var(--green)" : "var(--red)"}},
          ok + " refreshed, " + bad + " failed"
          + (d.used_proxy ? " (via proxy)" : " (NO proxy — a datacenter IP is usually refused)")));
        if(bad){
          refOut.appendChild(h("div",{class:"tiny muted", style:{marginTop:"6px"}},
            "Failed: " + (d.failed || []).slice(0, 12).join(", ")
            + ". Those keep their previous bars rather than being emptied."));
        }
        Object.entries(d.errors || {}).slice(0, 3).forEach(([k, v]) =>
          refOut.appendChild(h("div",{class:"tiny muted", style:{marginTop:"4px"}}, k + ": " + v)));
      }catch(e){
        refOut.innerHTML = "";
        refOut.appendChild(h("div",{style:{color:"var(--red)"}}, e.message));
      }
      refBtn.disabled = false; refBtn.textContent = "↻ REFRESH MARKET DATA";
    });

    const dl = h("button",{class:"chip on", style:{cursor:"pointer"}}, "⬇ DOWNLOAD BACKUP");
    dl.addEventListener("click", ()=>{
      // Goes through a normal navigation so the browser saves the file; the
      // session cookie rides along.
      window.location.href = API.base + "/api/admin/backup";
    });
    const file = h("input",{type:"file", accept:".db", class:"ad-in", style:{width:"auto"}});
    const up = h("button",{class:"chip warn", style:{cursor:"pointer"}}, "RESTORE FROM BACKUP");
    up.addEventListener("click", async ()=>{
      if(!file.files || !file.files[0]){ say("Choose a backup file first.", "warn"); return; }
      if(!confirm("Replace the live database with this backup? Every account, credit "
                  + "balance and build created since it was taken will be lost.")) return;
      const fd = new FormData(); fd.append("file", file.files[0]);
      try{
        const r = await fetch(API.base + "/api/admin/restore",
          {method:"POST", credentials:"include", headers:API._h(false), body:fd});
        const d = await r.json().catch(()=>({}));
        if(!r.ok) throw new Error(d.error || ("HTTP " + r.status));
        say("Restored — " + JSON.stringify(d.restored) + ". " + (d.note || ""), "ok");
      }catch(e){ say(e.message, "warn"); }
    });

    return h("div",{},
      panel("SYSTEM", null, "model: " + s.model, h("div",{class:"ad-scroll"}, t)),
      h("div",{class:"section-gap"}),
      panel("MARKET DATA", null, "prices the AI analysis works from",
        h("div",{class:"ad-note"},
          "The bundled price files hold no timestamps, so their age cannot be measured "
          + "— they are a snapshot frozen when the image was built. Analysis run against "
          + "them places entries and stops around prices that may have moved a long way. "
          + "Refresh before trusting a plan's numbers."),
        h("div",{class:"ad-row"}, refBtn),
        refOut),
      h("div",{class:"section-gap"}),
      panel("BACKUP & RESTORE", null, "accounts, credits, ledger, licences, history",
        h("div",{class:"ad-note" + (s.db_persistent ? "" : " ad-warn")},
          s.db_persistent
            ? "Storage is persistent, so a rebuild keeps your data. Take backups anyway — "
              + "persistence protects against restarts, not against mistakes."
            : "Storage is EPHEMERAL. Every rebuild wipes all accounts, credit balances and "
              + "build history. Attach persistent storage in the Space settings, and until "
              + "then download a backup before any deploy."),
        h("div",{class:"ad-row"}, dl),
        h("div",{class:"ad-row"}, file, up)),
      h("div",{class:"section-gap"}),
      h("div",{class:"ad-kpi"},
        kpi("USERS", num(c.users)), kpi("SESSIONS", num(c.sessions)),
        kpi("LEDGER ROWS", num(c.ledger)), kpi("API CALLS LOGGED", num(c.usage)),
        kpi("DB SIZE", (s.db_bytes/1024/1024).toFixed(2) + " MB")));
  }

  root.appendChild(h("div",{class:"ad-shell"},
    tabBar,
    h("div",{style:{minWidth:"0"}}, msg, body)));
  show(renderOverview);
  return root;
};
