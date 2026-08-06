window.Tabs = window.Tabs || {};

/* Login / signup. Nothing in the app is reachable without an account, so this is
   the first screen every new visitor sees — it has to be quick and obvious.

   Sign in accepts an email OR a phone number in one field: asking someone to
   remember which one they registered with is a needless way to lose them. */
Tabs.auth = async function(){
  if(!document.getElementById("tx-auth-css")){
    const st=document.createElement("style"); st.id="tx-auth-css";
    st.textContent =
      ".au-wrap{max-width:430px;margin:7vh auto 40px}"+
      ".au-seg{display:flex;width:100%;border:1px solid var(--panel-line);border-radius:10px;"+
        "overflow:hidden;margin:14px 0 18px}"+
      ".au-seg button{flex:1;background:transparent;border:0;color:var(--txt-dim);padding:11px 0;"+
        "font-family:var(--font);font-size:11px;letter-spacing:.2em;cursor:pointer;transition:.15s}"+
      ".au-seg button.on{background:rgba(61,225,196,.1);color:var(--cyan);"+
        "box-shadow:inset 0 -2px 0 var(--cyan)}"+
      ".au-row{display:grid;grid-template-columns:1fr 1fr;gap:10px}"+
      "@media(max-width:460px){.au-row{grid-template-columns:1fr}}"+
      ".au-or{display:flex;align-items:center;gap:12px;margin:18px 0;color:var(--txt-faint);"+
        "font-size:9.5px;letter-spacing:.24em}"+
      ".au-or:before,.au-or:after{content:'';flex:1;height:1px;background:var(--panel-line)}"+
      ".au-google{display:flex;align-items:center;justify-content:center;gap:10px;width:100%;"+
        "background:#fff;color:#3c4043;border:0;border-radius:8px;padding:11px 16px;cursor:pointer;"+
        "font-family:var(--font);font-size:12px;letter-spacing:.06em;font-weight:600}"+
      ".au-google:hover{box-shadow:0 0 14px rgba(255,255,255,.25)}"+
      ".au-hint{font-size:10.5px;color:var(--txt-dim);line-height:1.75;margin-top:6px}"+
      ".au-switch{text-align:center;margin-top:16px;font-size:11px;color:var(--txt-dim)}"+
      ".au-switch b{color:var(--cyan);cursor:pointer}";
    document.head.appendChild(st);
  }

  const cfg = (window.App && App.config) || {};
  const state = { mode: "signup" };   // new visitors need an account first

  const identInput = h("input",{class:"f", autocomplete:"username",
    placeholder:"you@example.com  or  +81 90 1234 5678"});
  const emailInput = h("input",{class:"f", type:"email", autocomplete:"email",
    placeholder:"you@example.com"});
  const phoneInput = h("input",{class:"f", type:"tel", autocomplete:"tel",
    placeholder:"+81 90 1234 5678"});
  const firstInput = h("input",{class:"f", autocomplete:"given-name", placeholder:"First name"});
  const lastInput  = h("input",{class:"f", autocomplete:"family-name", placeholder:"Last name"});
  const passInput  = h("input",{class:"f", type:"password", placeholder:"••••••••"});

  const errBox = h("div",{class:"tiny", style:{color:"var(--red)", minHeight:"16px",
    letterSpacing:".06em", margin:"6px 0", lineHeight:"1.6"}});
  const submitBtn = h("button",{class:"chip on", style:{cursor:"pointer", padding:"12px 20px",
    width:"100%", textAlign:"center", justifyContent:"center"}});

  const loginTab  = h("button",{}, "SIGN IN");
  const signupTab = h("button",{class:"on"}, "CREATE ACCOUNT");
  const seg = h("div",{class:"au-seg"}, loginTab, signupTab);

  const signInFields = h("div",{class:"field"},
    h("label",{class:"fl"}, "EMAIL OR PHONE"), identInput);
  const signUpFields = h("div",{},
    h("div",{class:"au-row"},
      h("div",{class:"field"}, h("label",{class:"fl"}, "FIRST NAME"), firstInput),
      h("div",{class:"field"}, h("label",{class:"fl"}, "LAST NAME"), lastInput)),
    h("div",{class:"field"}, h("label",{class:"fl"}, "EMAIL"), emailInput),
    h("div",{class:"field"}, h("label",{class:"fl"}, "PHONE"), phoneInput,
      h("div",{class:"au-hint"},
        "Give an email or a phone number — either one can sign you in. "
        + "Include the country code with a phone number.")));

  const switchLine = h("div",{class:"au-switch"});

  function paint(){
    const isLogin = state.mode === "login";
    loginTab.classList.toggle("on", isLogin);
    signupTab.classList.toggle("on", !isLogin);
    signInFields.classList.toggle("hidden", !isLogin);
    signUpFields.classList.toggle("hidden", isLogin);
    passInput.setAttribute("autocomplete", isLogin ? "current-password" : "new-password");
    submitBtn.textContent = isLogin ? "SIGN IN →" : "CREATE ACCOUNT →";
    errBox.textContent = "";
    switchLine.innerHTML = "";
    switchLine.appendChild(document.createTextNode(
      isLogin ? "New here? " : "Already have an account? "));
    const b = h("b",{}, isLogin ? "Create an account" : "Sign in");
    b.addEventListener("click", ()=> setMode(isLogin ? "signup" : "login"));
    switchLine.appendChild(b);
  }
  function setMode(m){ state.mode = m; paint(); }
  loginTab.addEventListener("click", ()=> setMode("login"));
  signupTab.addEventListener("click", ()=> setMode("signup"));

  function busy(on, label){
    submitBtn.disabled = on;
    [identInput, emailInput, phoneInput, firstInput, lastInput, passInput]
      .forEach(el => el.disabled = on);
    if(on) submitBtn.textContent = label;
  }

  async function finish(){
    await App.refreshAuth();
    await App.loadConfig();          // page visibility and admin status can change on login
    App.renderNav();
    App.go(App.afterLogin || "HOME");
    App.afterLogin = null;
  }

  async function submit(){
    errBox.textContent = "";
    const password = passInput.value;

    if(state.mode === "login"){
      const ident = identInput.value.trim();
      if(!ident){ errBox.textContent = "Enter your email or phone number."; return; }
      if(!password){ errBox.textContent = "Enter your password."; return; }
      busy(true, "SIGNING IN…");
      const r = await API.upost("/auth/login", {identifier: ident, password});
      if(r.ok && r.data && r.data.token) API.setToken(r.data.token);
      busy(false); paint();
      if(!r.ok){ errBox.textContent = (r.data && (r.data.error || r.data.detail))
        || "Those details do not match an account."; return; }
      return finish();
    }

    const email = emailInput.value.trim();
    const phone = phoneInput.value.trim();
    if(!firstInput.value.trim()){ errBox.textContent = "Enter your first name."; return; }
    if(!email && !phone){ errBox.textContent = "Enter an email address or a phone number."; return; }
    if(password.length < 8){ errBox.textContent = "Password must be at least 8 characters."; return; }

    busy(true, "CREATING…");
    const r = await API.upost("/auth/signup", {
      email, phone, password,
      first_name: firstInput.value.trim(), last_name: lastInput.value.trim(),
    });
    if(r.ok && r.data && r.data.token) API.setToken(r.data.token);
    busy(false); paint();
    if(!r.ok){ errBox.textContent = (r.data && (r.data.error || r.data.detail))
      || "Could not create the account."; return; }
    return finish();
  }

  submitBtn.addEventListener("click", submit);
  [identInput, emailInput, phoneInput, passInput].forEach(el =>
    el.addEventListener("keydown", e => { if(e.key === "Enter") submit(); }));

  /* ---------- Google ---------- */
  const googleBox = h("div",{});
  if(cfg.google_client_id){
    const gBtn = h("button",{class:"au-google"},
      h("span",{style:{fontWeight:"700", color:"#4285F4", fontSize:"15px"}}, "G"),
      "Continue with Google");
    gBtn.addEventListener("click", ()=>{
      if(!window.google || !google.accounts || !google.accounts.id){
        errBox.textContent = "Google sign-in did not load. Check your connection and retry.";
        return;
      }
      google.accounts.id.prompt();
    });
    googleBox.appendChild(h("div",{class:"au-or"}, "OR"));
    googleBox.appendChild(gBtn);
    googleBox.appendChild(h("div",{id:"txGoogleBtn", style:{marginTop:"10px",
      display:"flex", justifyContent:"center"}}));

    // Load Google Identity Services once, then render its own button too — the
    // official button is what most people recognise and it handles One Tap.
    const boot = ()=>{
      try{
        google.accounts.id.initialize({
          client_id: cfg.google_client_id,
          callback: async (resp)=>{
            busy(true, "SIGNING IN…");
            const r = await API.upost("/auth/google", {credential: resp.credential});
            if(r.ok && r.data && r.data.token) API.setToken(r.data.token);
            busy(false); paint();
            if(!r.ok){ errBox.textContent = (r.data && (r.data.error || r.data.detail))
              || "Google sign-in failed."; return; }
            finish();
          },
        });
        google.accounts.id.renderButton(document.getElementById("txGoogleBtn"),
          {theme:"outline", size:"large", width:"330", text:"continue_with"});
      }catch(e){ /* the fallback button above still works */ }
    };
    if(window.google && google.accounts){ setTimeout(boot, 0); }
    else{
      const sc = document.createElement("script");
      sc.src = "https://accounts.google.com/gsi/client";
      sc.async = true; sc.defer = true; sc.onload = boot;
      document.head.appendChild(sc);
    }
  }

  paint();

  const site = cfg.site || {};
  return h("div",{class:"au-wrap"},
    panel(state.mode === "login" ? "WELCOME BACK" : "CREATE YOUR ACCOUNT", null,
      site.tagline || "AI strategy builder",
      seg,
      signInFields,
      signUpFields,
      h("div",{class:"field"}, h("label",{class:"fl"}, "PASSWORD"), passInput),
      errBox,
      submitBtn,
      googleBox,
      switchLine,
      cfg.site && cfg.site.signup_enabled === false
        ? h("div",{class:"au-hint", style:{color:"var(--amber)", marginTop:"12px"}},
            "New registrations are closed at the moment.")
        : ""));
};
