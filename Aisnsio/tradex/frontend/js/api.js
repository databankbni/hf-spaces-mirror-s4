/* Tiny API client + DOM helpers shared by every tab.
   Identity is the httpOnly session cookie set by /api/auth/* — every request
   sends credentials so that cookie flows. No client-side user id is stored. */
const API = {
  base: "",
  /* Session token — kept in localStorage AND sent as a Bearer header, so auth
     works even when HF's cross-site iframe blocks the SameSite cookie. */
  token(){ try { return localStorage.getItem("tx_token") || ""; } catch(e){ return ""; } },
  setToken(t){ try { t ? localStorage.setItem("tx_token", t) : localStorage.removeItem("tx_token"); } catch(e){} },
  _h(json){ const h = {}; if(json) h["Content-Type"] = "application/json";
    const t = this.token(); if(t) h["Authorization"] = "Bearer " + t; return h; },

  async get(p){ const r = await fetch(this.base + "/api" + p, { credentials:"include", headers:this._h(false) }); return r.json(); },
  async post(p, body){
    const r = await fetch(this.base + "/api" + p, {
      method:"POST", credentials:"include", headers:this._h(true), body: JSON.stringify(body||{})
    });
    return r.json();
  },
  async command(action, payload){ return this.post("/command/" + action, payload||{}); },

  /* status-aware GET/POST: expose HTTP status so tabs can detect 401 (auth) / 402 (credits) */
  async uget(p){
    const r = await fetch(this.base + "/api" + p, { credentials:"include", headers:this._h(false) });
    return { status:r.status, ok:r.ok, data: await r.json().catch(()=>({})) };
  },
  async upost(p, body, opts){
    const r = await fetch(this.base + "/api" + p, {
      method:"POST", credentials:"include", headers:this._h(true), body: JSON.stringify(body||{}),
      signal: opts && opts.signal   // allow the caller to abort (STOP)
    });
    return { status:r.status, ok:r.ok, data: await r.json().catch(()=>({})) };
  },

  /* status-aware DELETE, same contract as uget/upost */
  async udel(p){
    const r = await fetch(this.base + "/api" + p, {
      method:"DELETE", credentials:"include", headers:this._h(false)
    });
    return { status:r.status, ok:r.ok, data: await r.json().catch(()=>({})) };
  },

  /* auth — store/clear the bearer token on login/signup/logout */
  async me(){ const { data } = await this.uget("/auth/me"); return (data && data.user) || null; },
  async login(email, password){ const r = await this.upost("/auth/login", { email, password }); if(r.ok && r.data && r.data.token) this.setToken(r.data.token); return r; },
  async signup(email, password){ const r = await this.upost("/auth/signup", { email, password }); if(r.ok && r.data && r.data.token) this.setToken(r.data.token); return r; },
  async logout(){ const r = await this.upost("/auth/logout", {}); this.setToken(""); return r; },
};

/* hyperscript-ish element builder */
function h(tag, attrs, ...kids){
  const el = document.createElement(tag);
  if(attrs){
    for(const k in attrs){
      const v = attrs[k];
      if(k === "class") el.className = v;
      else if(k === "html") el.innerHTML = v;
      else if(k === "style" && typeof v === "object") Object.assign(el.style, v);
      else if(k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
      else if(v !== null && v !== undefined && v !== false) el.setAttribute(k, v);
    }
  }
  for(const kid of kids.flat()){
    if(kid === null || kid === undefined || kid === false) continue;
    el.appendChild(typeof kid === "object" ? kid : document.createTextNode(kid));
  }
  return el;
}
const $ = (sel, root=document) => root.querySelector(sel);
const $$ = (sel, root=document) => [...root.querySelectorAll(sel)];

/* formatting */
const fmt = {
  pct(v, plus=true){ if(v===null||v===undefined) return "—";
    const s = (plus && v>0 ? "+" : "") + v + "%"; return s; },
  cls(v){ return v>0 ? "pos" : (v<0 ? "neg" : "muted"); },
  n(v){ return v===null||v===undefined ? "—" : v; },
};

/* panel scaffold */
function panel(title, accent, small, ...body){
  const t = h("div", {class:"panel-title"},
    h("span", {}, title), accent ? h("span", {class:"accent"}, accent) : null,
    small ? h("small", {}, small) : null);
  return h("div", {class:"panel"}, t, ...body);
}
