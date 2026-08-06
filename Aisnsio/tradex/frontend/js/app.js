/* App shell: nav, run controls, live feed socket, footer, tab routing. */

/* The engine-HUD tabs (DECK, CAMPAIGN, CONTROL, VAULT, PORTFOLIOS, MAP, INSIGHTS,
   DIAG, GUIDE, FX FULL, BROKER) are unfinished for customers and are not shipped.
   Their tab files still live in js/tabs/ — to bring one back, add its row here and
   re-add its <script> tag in index.html. */
/* [name, header subtitle, renderer, url path] — every tab is its own linkable
   page, so /builder can be shared, bookmarked, or opened in a new tab. */
const TABS = [
  ["HOME", "TRADEX", Tabs.home, "/"],
  ["DASHBOARD", "DASHBOARD", Tabs.dashboard, "/dashboard"],
  ["BUILDER", "AI STRATEGY BUILDER", Tabs.builder, "/builder"],
  ["OPTIMIZER", "OPTIMIZE · TRADINGVIEW", Tabs.optimizer, "/optimizer"],
  ["DISCOVER", "DISCOVER · SWARM", Tabs.discover, "/discover"],
  ["KNOWLEDGE", "RESEARCH · ARXIV", Tabs.kb, "/research"],
  ["STRATEGIES", "STRATEGY LIBRARY", Tabs.hub, "/strategies"],
  ["HISTORY", "MY STRATEGIES", Tabs.history, "/history"],
  ["CONSISTENCY", "CONSISTENCY · PAYOUT", Tabs.consistency, "/consistency"],
  ["AI MARKET ANALYSIS", "AI MARKET ANALYSIS", Tabs.market, "/market-analysis"],
  ["LIVE TRADES", "LIVE TRADES · RESULTS", Tabs.livetrades, "/live-trades"],
  ["MT5 BRIDGE", "MT5 BRIDGE · EXECUTION", Tabs.mt5, "/mt5"],
  ["ACCOUNT", "ACCOUNT · CREDITS", Tabs.account, "/account"],
  ["ADMIN", "ADMIN · CONTROL", Tabs.admin, "/admin"],
  ["AUTH", "SIGN IN", Tabs.auth, "/login"],
];

/* path <-> tab. Unknown paths fall back to HOME. */
function pathFor(name){
  const t = TABS.find(t=>t[0]===name);
  return t ? t[3] : "/";
}
function tabForPath(path){
  const p = "/" + String(path||"").replace(/^\/+|\/+$/g, "");
  const t = TABS.find(t=>t[3] === p);
  return t ? t[0] : "HOME";
}

/* tabs that never show as a normal nav pill (reached via LOG IN / gates) */
const NAV_HIDDEN = new Set(["AUTH"]);

/* Nothing is browsable without an account — a visitor lands on sign-up and the
   nav stays empty until they have one. AUTH is the only exception, or there
   would be no way in. */
function requiresAccount(name){ return name !== "AUTH"; }
function signedIn(){ return !!(App.user || (App.config && App.config.local_mode)); }
/* tabs that hit paid endpoints — require a logged-in session to open */
const AUTH_GATED = new Set(["BUILDER", "DISCOVER", "ACCOUNT", "ADMIN", "HISTORY"]);

/* A page is shipped unless an admin switched it off. ADMIN itself only appears
   for admins; HOME and AUTH are always reachable. */
function pageAllowed(name){
  if(name === "HOME" || name === "AUTH") return true;
  const cfg = App.config || {};
  if(name === "ADMIN") return !!cfg.is_admin;
  if(cfg.is_admin) return true;
  const pages = cfg.pages;
  return !pages || pages[name] !== false;
}

/* Flash a figure that actually changed. Motion here is information: on a desk
   the number that moved is the one you look at. Values are remembered per
   element id, so a re-render that changes nothing stays still. */
const _txLast = {};
function txFlash(el, id, value){
  if(!el || !id) return;
  const prev = _txLast[id];
  _txLast[id] = value;
  if(prev === undefined || prev === value) return;
  if(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  el.classList.remove("tx-changed");
  void el.offsetWidth;                 // restart the animation
  el.classList.add("tx-changed");
}
window.txFlash = txFlash;

const App = {
  current: "HOME",
  user: null,      // { id, email } | null   (local sentinel when local_mode)
  balance: null,   // number | null
  config: null,    // { local_mode, mt5, has_key } from /api/config

  /* Desktop app runs its own backend with local_mode=true. When true the whole
     machine IS the user's account — unlimited & free, no login gate, no credits. */
  isLocal(){ return !!(this.config && this.config.local_mode); },

  async init(){
    this.renderNav();
    await this.loadConfig();
    this.applySite();
    await this.refreshAuth();
    this.go(tabForPath(location.pathname), false);
    window.addEventListener("popstate", ()=> this.go(tabForPath(location.pathname), false));
  },

  /* ---------- runtime config (web SaaS vs desktop local mode) ---------- */
  async loadConfig(){
    try{ this.config = await API.get("/config"); }
    catch(e){ this.config = null; }   // no /config → treat as web SaaS
  },

  /* Branding, the announcement bar and maintenance mode all come from the admin
     dashboard, so the site can be re-skinned or taken down without a deploy. */
  applySite(){
    const s = (this.config && this.config.site) || {};
    if(s.brand_name){
      const b = $(".brand h1"); if(b) b.textContent = s.brand_name;
      document.title = s.brand_name + (s.tagline ? " · " + s.tagline : "");
    }

    const a = s.announcement || {};
    let bar = $("#txAnnounce");
    if(a.enabled && a.text){
      const tone = a.level === "warn" ? "var(--red)" : a.level === "good" ? "var(--green)" : "var(--cyan)";
      if(!bar){
        bar = h("div",{id:"txAnnounce"});
        document.getElementById("app").insertBefore(bar, document.getElementById("app").firstChild);
      }
      bar.textContent = a.text;
      Object.assign(bar.style, {padding:"9px 22px", fontSize:"11px", letterSpacing:".12em",
        textAlign:"center", color:tone, borderBottom:"1px solid var(--panel-line)",
        background:"rgba(8,16,32,.6)"});
    } else if(bar){ bar.remove(); }

    // Admins keep working through maintenance — locking yourself out of the
    // dashboard that turns it off would be a trap.
    const m = s.maintenance || {};
    if(m.enabled && !this.config.is_admin){
      document.getElementById("app").innerHTML = "";
      document.getElementById("app").appendChild(
        h("div",{style:{maxWidth:"560px", margin:"18vh auto", textAlign:"center", padding:"0 20px"}},
          h("h1",{style:{letterSpacing:".4em", color:"var(--cyan)", fontSize:"26px"}},
            s.brand_name || "TRADEX"),
          h("p",{class:"muted", style:{lineHeight:1.9, marginTop:"18px"}},
            m.message || "Down for maintenance."),
          s.support_email ? h("p",{class:"tiny muted"}, s.support_email) : ""));
      throw new Error("maintenance");
    }
  },

  /* ---------- auth state ---------- */
  async refreshAuth(){
    // Local desktop mode: the machine is the account. Set a local sentinel user
    // so App.go's auth gate passes; never call the web login endpoints.
    if(this.isLocal()){
      this.user = { id:"local", email:"LOCAL", local:true };
      this.balance = null;
      this.renderAcct();
      this.renderNav();
      return;
    }
    try{ this.user = await API.me(); }
    catch(e){ this.user = null; }
    if(this.user) await this.refreshBalance();
    else this.balance = null;
    this.renderAcct();
    this.renderNav();
  },

  async refreshBalance(){
    if(this.isLocal()){ this.balance = null; this.renderAcct(); return; }
    try{
      const { data } = await API.uget("/credits/balance");
      const next = (data && data.balance != null) ? data.balance : null;
      this.balance = next;
      // Credits are money: when the figure moves, it should catch the eye.
      setTimeout(()=>{
        const el = document.getElementById("txBalance") ||
                   document.querySelector("[data-tx-balance]");
        if(el) txFlash(el, "balance", next);
      }, 0);
    }catch(e){ this.balance = null; }
    this.renderAcct();
  },

  async logout(){
    try{ await API.logout(); }catch(e){}
    location.reload();
  },

  renderNav(){
    const nav = $("#tabs");
    if(!nav) return;
    nav.innerHTML = "";
    const link = (name, label, cls)=>{
      const a = h("a", {href: pathFor(name), class: cls || ""}, label || name);
      a.addEventListener("click", ev=>{
        // Let the browser handle new-tab / new-window / download modifiers.
        if(ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey || ev.button) return;
        ev.preventDefault();
        App.go(name);
      });
      return a;
    };
    if(signedIn()){
      TABS.forEach(([name])=>{
        if(NAV_HIDDEN.has(name) || !pageAllowed(name)) return;
        nav.appendChild(link(name));
      });
    } else {
      // Signed out there is nothing to navigate to, so the nav offers the two
      // things that are possible rather than a row of dead links.
      nav.appendChild(link("AUTH", "SIGN IN", "loginlink"));
      const up = link("AUTH", "CREATE ACCOUNT");
      up.addEventListener("click", ()=> setTimeout(()=>{
        const b = document.querySelector(".au-seg button:last-child");
        if(b) b.click();
      }, 30));
      nav.appendChild(up);
    }
    this.markActive();
  },

  markActive(){
    $$("#tabs a").forEach(a=> a.classList.toggle("active", a.textContent===this.current));
  },

  renderAcct(){
    const bar = $("#acctBar");
    if(!bar) return;
    bar.innerHTML = "";
    if(this.isLocal()){       // desktop: no email/credits — just a LOCAL badge
      bar.appendChild(h("div",{class:"acct-in", title:"Running the TradeX desktop app — unlimited & free"},
        h("span",{class:"acct-bal"}, h("b",{}, "LOCAL"), h("span",{class:"acct-cr"}, " · UNLIMITED"))));
      return;
    }
    if(!this.user) return;   // logged out: nav carries the LOG IN entry
    bar.appendChild(h("div",{class:"acct-in"},
      h("span",{class:"acct-bal", title:"credit balance"},
        h("b",{}, this.balance == null ? "—" : String(this.balance)),
        h("span",{class:"acct-cr"}, " CR")),
      h("span",{class:"acct-email", title:(this.user.email || this.user.phone || "")},
        [this.user.first_name, this.user.last_name].filter(Boolean).join(" ")
          || this.user.email || this.user.phone || "account"),
      h("button",{class:"acct-btn", onclick:()=>App.logout()}, "LOG OUT")));
  },

  authGate(msg){
    return h("div",{style:{maxWidth:"520px", margin:"56px auto"}},
      panel("SIGN IN REQUIRED", null, null,
        h("p",{class:"muted", style:{lineHeight:1.85, marginBottom:"18px"}},
          msg || "Please log in to build."),
        h("button",{class:"chip on", style:{cursor:"pointer", padding:"11px 20px"},
          onclick:()=>App.go("AUTH")}, "LOG IN / SIGN UP →")));
  },



  /* push:false when the navigation came FROM the URL (initial load / back button),
     so we don't re-push an entry the browser already has. */
  async go(name, push){
    // A retired, hidden, or mistyped route lands on HOME rather than a blank view.
    if(!TABS.find(t=>t[0]===name) || !pageAllowed(name)) name = "HOME";
    // Signed out: remember where they were headed and send them to sign up first.
    if(requiresAccount(name) && !signedIn()){
      this.afterLogin = name === "HOME" ? null : name;
      name = "AUTH";
    }
    this.current = name;
    const path = pathFor(name);
    if(push !== false && location.pathname !== path) history.pushState({tab:name}, "", path);
    this.markActive();
    const meta = TABS.find(t=>t[0]===name);
    $("#brandSub").textContent = meta[1];
    const view = $("#view");
    view.innerHTML = "";

    // gate paid tabs behind auth — never call paid endpoints while logged out
    if(AUTH_GATED.has(name) && !this.user){
      const label = name === "BUILDER" ? "Please log in to build." : "Please log in to manage credits.";
      view.appendChild(this.authGate(label));
      return;
    }

    view.appendChild(h("div",{class:"tiny",style:{padding:"40px",textAlign:"center"}},"loading…"));
    try{
      const node = await meta[2]();
      view.innerHTML = ""; view.appendChild(node);
    }catch(e){
      view.innerHTML = "";
      view.appendChild(h("div",{class:"panel"},"Failed to load "+name+": "+e.message));
      console.error(e);
    }
  },

  /* The unshipped engine tabs (deck/campaign/control) still call this. They are
     not loaded, but keep a no-op so re-enabling one cannot crash the shell. */
  onLog(){},

  toast(msg){
    const t = h("div",{style:{position:"fixed",bottom:"70px",left:"50%",transform:"translateX(-50%)",
      background:"rgba(0,229,255,.12)",border:"1px solid rgba(0,229,255,.5)",color:"#00e5ff",
      padding:"10px 20px",borderRadius:"8px",zIndex:9999,fontSize:"12px",letterSpacing:".1em",
      boxShadow:"0 0 16px rgba(0,229,255,.3)"}}, msg||"ok");
    document.body.appendChild(t);
    setTimeout(()=>t.remove(), 2200);
  },
};

window.addEventListener("DOMContentLoaded", ()=>App.init());
