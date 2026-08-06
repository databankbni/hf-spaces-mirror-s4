window.Tabs = window.Tabs || {};

Tabs.account = async function(){
  // Desktop local mode: unlimited & free — no credits, no plans to sell.
  if(App.isLocal && App.isLocal()){
    return h("div",{style:{maxWidth:"520px", margin:"56px auto"}},
      panel("ACCOUNT", "LOCAL", "TradeX desktop app",
        h("div",{style:{fontSize:"40px", color:"var(--white)", lineHeight:.9}}, "∞"),
        h("div",{class:"tiny", style:{marginTop:"8px"}}, "LOCAL · UNLIMITED"),
        h("p",{class:"muted", style:{lineHeight:1.85, marginTop:"14px"}},
          "You're running the desktop app on your own machine. Building, pulling"
          + " broker data, and exporting EAs are all unlimited and free — no"
          + " credits or subscription required.")));
  }

  const state = { plan: null };   // current subscription plan id, if any

  const balBig = h("div",{style:{fontSize:"48px", color:"var(--white)", lineHeight:.9}}, "—");
  const planTag = h("div",{class:"tiny", style:{marginTop:"8px"}});
  const packsWrap = h("div",{class:"grid three", style:{marginTop:"4px"}});
  const plansWrap = h("div",{class:"grid three", style:{marginTop:"4px"}});
  const note = h("div",{class:"tiny", style:{marginTop:"10px"}});

  function setPlanTag(){
    planTag.textContent = state.plan ? ("CURRENT PLAN · " + String(state.plan).toUpperCase())
                                     : "NO ACTIVE SUBSCRIPTION";
  }

  async function loadBalance(){
    const { data } = await API.uget("/credits/balance");
    balBig.textContent = (data && data.balance != null) ? String(data.balance) : "—";
    if(data && data.plan != null) state.plan = data.plan;
    setPlanTag();
    App.balance = (data && data.balance != null) ? data.balance : App.balance;
    App.renderAcct();
  }

  /* --- one-time credit packs --- */
  async function buyPack(pack, btn){
    const old = btn.textContent;
    btn.disabled = true; btn.textContent = "…";
    const { status, data } = await API.upost("/credits/checkout", { pack });
    if(status === 401){ App.go("AUTH"); return; }
    if(data && data.url){ window.location = data.url; return; }   // Stripe/mock redirect
    btn.disabled = false; btn.textContent = old;
    if(status < 200 || status >= 300){ App.toast(data.error || "Checkout failed"); return; }
    await loadBalance();
    App.toast("Credits updated");
  }

  async function loadPacks(){
    const { data } = await API.uget("/credits/packs");
    const packs = Array.isArray(data) ? data : (data.packs || []);
    packsWrap.innerHTML = "";
    packs.forEach(p=>{
      const btn = h("button",{class:"chip on", style:{cursor:"pointer", padding:"9px 16px"}},
        "BUY  ·  $" + p.price_usd);
      btn.addEventListener("click", ()=>buyPack(p.id, btn));
      packsWrap.appendChild(h("div",{class:"panel", style:{padding:"20px"}},
        h("div",{class:"tiny"}, (p.id||"").toUpperCase()),
        h("div",{style:{fontSize:"30px", color:"var(--cyan)", margin:"8px 0 2px"}},
          String(p.credits), h("span",{class:"tiny"}," CREDITS")),
        h("div",{class:"muted", style:{marginBottom:"14px", minHeight:"18px"}}, p.label || ""),
        btn));
    });
    if(!packs.length) packsWrap.appendChild(h("div",{class:"muted"}, "No packs available."));
  }

  /* --- monthly subscription plans --- */
  async function subscribe(plan, btn){
    const old = btn.textContent;
    btn.disabled = true; btn.textContent = "…";
    const { status, data } = await API.upost("/credits/subscribe", { plan });
    if(status === 401){ App.go("AUTH"); return; }
    if(data && data.url){ window.location = data.url; return; }   // Stripe/mock redirect
    btn.disabled = false; btn.textContent = old;
    if(status < 200 || status >= 300){ App.toast(data.error || "Subscription failed"); return; }
    state.plan = plan; setPlanTag();
    await loadBalance();
    App.toast("Subscription updated");
  }

  async function loadPlans(){
    const { data } = await API.uget("/credits/plans");
    const plans = Array.isArray(data) ? data : (data.plans || []);
    if(data && data.current != null) state.plan = data.current;
    setPlanTag();
    plansWrap.innerHTML = "";
    plans.forEach(p=>{
      const isCurrent = state.plan && String(state.plan) === String(p.id);
      const btn = h("button",
        {class:"chip" + (isCurrent ? "" : " on"),
         style:{cursor: isCurrent ? "default" : "pointer", padding:"9px 16px"}},
        isCurrent ? "CURRENT PLAN" : ("SUBSCRIBE  ·  $" + p.price_usd + "/mo"));
      if(!isCurrent) btn.addEventListener("click", ()=>subscribe(p.id, btn));
      else btn.disabled = true;
      const priceLine = p.price_usd != null
        ? h("div",{style:{fontSize:"24px", color:"var(--amber)", margin:"8px 0 2px"}},
            "$" + p.price_usd, h("span",{class:"tiny"}, "/MO"))
        : null;
      plansWrap.appendChild(h("div",
        {class:"panel" + (isCurrent ? " on" : ""), style:{padding:"20px"}},
        h("div",{class:"tiny"}, (p.name || p.id || "").toUpperCase()),
        priceLine,
        h("div",{class:"muted", style:{marginBottom:"6px"}},
          (p.credits != null ? (p.credits + " credits / month") : (p.label || ""))),
        p.label && p.credits != null
          ? h("div",{class:"tiny", style:{marginBottom:"14px", minHeight:"14px"}}, p.label)
          : h("div",{style:{minHeight:"14px", marginBottom:"14px"}}),
        btn));
    });
    if(!plans.length) plansWrap.appendChild(h("div",{class:"muted"}, "No plans available."));
  }

  await Promise.all([
    loadBalance().catch(()=>{}),
    loadPacks().catch(()=>{}),
    loadPlans().catch(()=>{}),
  ]);
  note.textContent = "Text build 5 · link build 10 · fix 3 credits.";

  const email = (App.user && App.user.email) || "signed in";
  const balancePanel = panel("YOUR CREDITS", null, email,
    h("div",{class:"flex between center", style:{margin:"6px 0"}},
      h("div",{}, balBig,
        h("div",{class:"tiny", style:{marginTop:"6px"}}, "CREDIT BALANCE"), planTag),
      h("button",{class:"chip", style:{cursor:"pointer"}, onclick:()=>App.go("BUILDER")}, "GO TO BUILDER →")),
    note);

  const packsPanel = panel("BUY CREDITS", null, "one-time packs", packsWrap);
  const plansPanel = panel("MONTHLY PLANS", null, "subscriptions", plansWrap);

  return h("div",{class:"grid", style:{maxWidth:"1000px", margin:"0 auto", gap:"16px"}},
    balancePanel, plansPanel, packsPanel);
};
