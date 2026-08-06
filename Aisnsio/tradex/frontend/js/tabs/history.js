window.Tabs = window.Tabs || {};

/* Every strategy the user has built, kept server-side so a reload never loses
   work they paid credits for. Open one to read the code, download it, edit it,
   or send it back to the Builder to revise or improve. */
Tabs.history = async function(){
  if(!document.getElementById("tx-hist-css")){
    const st=document.createElement("style"); st.id="tx-hist-css";
    st.textContent =
      ".hs-row{display:grid;grid-template-columns:1fr auto;gap:12px;align-items:center;"+
        "border:1px solid var(--panel-line);border-radius:10px;padding:12px 14px;margin-bottom:9px;"+
        "background:rgba(8,16,32,.4)}"+
      ".hs-row:hover{border-color:var(--panel-line-hot)}"+
      ".hs-name{color:var(--white);font-size:13px}"+
      ".hs-meta{font-size:10px;color:var(--txt-faint);letter-spacing:.1em;margin-top:4px}"+
      ".hs-tag{font-size:8.5px;letter-spacing:.16em;border:1px solid var(--panel-line);"+
        "border-radius:12px;padding:2px 8px;color:var(--txt-dim);text-transform:uppercase;margin-right:5px}"+
      ".hs-code{background:rgba(3,8,16,.85);border:1px solid var(--panel-line);border-radius:8px;"+
        "padding:12px;font-size:11px;line-height:1.65;white-space:pre;overflow:auto;max-height:440px}"+
      ".hs-edit{width:100%;min-height:320px;background:rgba(3,8,16,.85);color:var(--txt);"+
        "border:1px solid var(--panel-line);border-radius:8px;padding:12px;font-family:var(--font);"+
        "font-size:11px;line-height:1.6}";
    document.head.appendChild(st);
  }

  const EXT = {pine:".pine", mt5:".mq5", ninjatrader:".cs"};
  const root = h("div",{style:{maxWidth:"1050px", margin:"0 auto"}});
  const msg  = h("div",{class:"tiny", style:{minHeight:"16px", margin:"6px 0 12px"}});
  const view = h("div",{});
  const say = (t, good)=>{ msg.textContent = t || "";
    msg.style.color = good ? "var(--green)" : "var(--red)"; };
  const when = ts => ts ? new Date(ts*1000).toLocaleString() : "—";

  async function loadList(){
    view.innerHTML = "";
    view.appendChild(h("div",{class:"tiny", style:{padding:"30px", textAlign:"center"}}, "loading…"));
    const { ok, status, data } = await API.uget("/history");
    view.innerHTML = "";
    if(status === 401 || (!ok && status === 403)){ App.go("AUTH"); return; }
    const builds = (data && data.builds) || [];
    if(!builds.length){
      view.appendChild(panel("BUILD HISTORY", null, "nothing built yet",
        h("p",{class:"muted", style:{lineHeight:1.85}},
          "Strategies you build appear here automatically. Each one keeps its spec and "
          + "code for every platform, so you can come back and download, edit, revise or "
          + "improve it later."),
        h("button",{class:"chip on", style:{cursor:"pointer", marginTop:"10px"},
          onclick:()=>App.go("BUILDER")}, "GO TO BUILDER →")));
      return;
    }

    const list = h("div",{});
    builds.forEach(b=>{
      const open = h("button",{class:"chip", style:{cursor:"pointer"}}, "OPEN →");
      open.addEventListener("click", ()=> loadOne(b.id));
      const del = h("button",{class:"chip warn", style:{cursor:"pointer"}}, "DELETE");
      del.addEventListener("click", async ()=>{
        if(!confirm("Delete “" + b.name + "” from your history? This cannot be undone.")) return;
        await fetch(API.base + "/api/history/" + b.id,
          {method:"DELETE", credentials:"include", headers:API._h(false)});
        say("Deleted.", true); loadList();
      });
      list.appendChild(h("div",{class:"hs-row"},
        h("div",{},
          h("div",{class:"hs-name"}, b.name),
          h("div",{class:"hs-meta"},
            ...(b.targets||[]).map(t=>h("span",{class:"hs-tag"}, t)),
            h("span",{class:"hs-tag"}, b.mode === "link" ? "from link" : "described"),
            (b.version||1) > 1 ? h("span",{class:"hs-tag"}, "v" + b.version) : "",
            when(b.ts) + (b.credits ? "  ·  " + b.credits + " credits" : ""))),
        h("div",{class:"flex gap"}, open, del)));
    });
    view.appendChild(panel("BUILD HISTORY", null, builds.length + " strategies", list));
  }

  async function loadOne(id){
    view.innerHTML = "";
    view.appendChild(h("div",{class:"tiny", style:{padding:"30px", textAlign:"center"}}, "loading…"));
    const { ok, data } = await API.uget("/history/" + id);
    view.innerHTML = "";
    if(!ok){ view.appendChild(h("div",{class:"panel"}, (data && data.error) || "Not found.")); return; }

    const back = h("button",{class:"chip", style:{cursor:"pointer"}}, "← ALL STRATEGIES");
    back.addEventListener("click", loadList);

    const targets = Object.keys(data.code || {});
    let active = targets[0] || null;
    const codeHost = h("div",{});
    let editing = false;

    /* Version index per platform: -1 means "latest". Every revise, fix or
       improve is kept, because those can make a strategy worse and without the
       earlier copy there is no way back. */
    const vIdx = {};

    function versionsFor(t){
      const v = (data.versions || {})[t];
      return Array.isArray(v) && v.length ? v : [((data.code || {})[t] || "")];
    }
    function codeFor(t){
      const list = versionsFor(t);
      const i = vIdx[t];
      return (i == null || i < 0 || i >= list.length) ? list[list.length - 1] : list[i];
    }

    function drawCode(){
      codeHost.innerHTML = "";
      if(!active){ codeHost.appendChild(h("div",{class:"muted"}, "No code stored.")); return; }
      const current = codeFor(active);

      const tabs = h("div",{class:"flex gap", style:{marginBottom:"10px", flexWrap:"wrap"}},
        ...targets.map(t=>{
          const b = h("button",{class:"chip" + (t===active ? " on" : ""), style:{cursor:"pointer"}}, t);
          b.addEventListener("click", ()=>{ active = t; editing = false; drawCode(); });
          return b;
        }));

      // Version picker sits with the copy button so a specific version can be
      // taken straight from this page, without opening the builder.
      const list = versionsFor(active);
      const verSel = h("select",{class:"ad-in", style:{width:"auto", minWidth:"130px"}});
      list.forEach((_, i)=>{
        const isLast = i === list.length - 1;
        const o = h("option",{value:String(i)}, "v1." + i + (isLast ? "  (latest)" : ""));
        const sel = vIdx[active] == null ? isLast : vIdx[active] === i;
        if(sel) o.setAttribute("selected","selected");
        verSel.appendChild(o);
      });
      verSel.addEventListener("change", ()=>{ vIdx[active] = parseInt(verSel.value,10); drawCode(); });

      const copy = h("button",{class:"chip on", style:{cursor:"pointer"}}, "COPY THIS VERSION");
      copy.addEventListener("click", ()=> navigator.clipboard.writeText(current)
        .then(()=>say("Copied v1." + (vIdx[active] == null ? list.length-1 : vIdx[active])
                      + " to your clipboard.", true), ()=>say("Copy failed.")));

      const dl = h("button",{class:"chip", style:{cursor:"pointer"}}, "DOWNLOAD");
      dl.addEventListener("click", ()=>{
        const a = document.createElement("a");
        a.href = URL.createObjectURL(new Blob([current], {type:"text/plain"}));
        const vi = vIdx[active] == null ? versionsFor(active).length - 1 : vIdx[active];
        a.download = (data.name || "strategy").replace(/\W+/g,"_")
                     + "_v1-" + vi + (EXT[active] || ".txt");
        a.click(); URL.revokeObjectURL(a.href);
      });

      const editBtn = h("button",{class:"chip" + (editing ? " on" : ""), style:{cursor:"pointer"}},
        editing ? "CANCEL EDIT" : "EDIT");
      editBtn.addEventListener("click", ()=>{ editing = !editing; drawCode(); });

      /* Sending it back to the Builder is what makes revise / improve work on an
         old strategy: the Builder owns those flows, so history hands it the code
         rather than duplicating them here. */
      const toBuilder = h("button",{class:"chip on", style:{cursor:"pointer"}},
        "OPEN IN BUILDER · REVISE / IMPROVE →");
      toBuilder.addEventListener("click", ()=>{
        App.pendingBuild = {
          spec: data.spec || {},
          code: Object.fromEntries(targets.map(t=>[t, codeFor(t)])),
          versions: Object.fromEntries(targets.map(t=>[t, versionsFor(t)])),
          vidx: Object.fromEntries(targets.map(t=>[t,
            vIdx[t] == null ? versionsFor(t).length - 1 : vIdx[t]])),
          buildId: data.id, name: data.name,
        };
        App.go("BUILDER");
      });

      const actions = h("div",{class:"flex gap center", style:{flexWrap:"wrap", marginBottom:"10px"}},
        (list.length > 1
          ? h("span",{class:"tiny muted"}, list.length + " versions")
          : h("span",{class:"tiny muted"}, "1 version")),
        verSel, copy, dl, editBtn, toBuilder);

      if(editing){
        const ta = h("textarea",{class:"hs-edit"});
        ta.value = current;
        const save = h("button",{class:"chip on", style:{cursor:"pointer"}}, "SAVE CHANGES");
        save.addEventListener("click", async ()=>{
          const r = await API.upost("/history/" + id, {target: active, code: ta.value});
          if(r.ok){
            data.code = (r.data && r.data.code) || data.code;
            data.version = (r.data && r.data.version) || data.version;
            editing = false; say("Saved as version " + data.version + ".", true); drawCode();
          } else say((r.data && r.data.error) || "Could not save.");
        });
        codeHost.appendChild(tabs);
        codeHost.appendChild(actions);
        codeHost.appendChild(ta);
        codeHost.appendChild(h("div",{style:{marginTop:"10px"}}, save));
      } else {
        codeHost.appendChild(tabs);
        codeHost.appendChild(actions);
        codeHost.appendChild(h("div",{class:"hs-code"}, current));
      }
    }
    drawCode();

    const nameIn = h("input",{class:"f", style:{maxWidth:"340px"}});
    nameIn.value = data.name || "";
    const rename = h("button",{class:"chip", style:{cursor:"pointer"}}, "RENAME");
    rename.addEventListener("click", async ()=>{
      const r = await API.upost("/history/" + id, {name: nameIn.value.trim()});
      if(r.ok) say("Renamed.", true); else say((r.data && r.data.error) || "Could not rename.");
    });

    const spec = data.spec || {};
    const specBits = [];
    ["entryLong","entryShort","exit"].forEach(k=>{
      const v = spec[k];
      if(Array.isArray(v) && v.length) specBits.push(h("div",{class:"field"},
        h("label",{class:"fl"}, k.replace(/([A-Z])/g," $1").toUpperCase()),
        h("ul",{style:{margin:0, paddingLeft:"18px", lineHeight:1.75, color:"var(--txt-dim)"}},
          ...v.map(x=>h("li",{}, String(x))))));
    });

    view.appendChild(h("div",{style:{marginBottom:"12px"}}, back));
    view.appendChild(panel(data.name || "Strategy", null,
      "built " + when(data.ts) + (data.model ? "  ·  " + data.model : "")
      + (data.complexity ? "  ·  " + data.complexity : ""),
      h("div",{class:"flex gap center", style:{marginBottom:"12px", flexWrap:"wrap"}},
        nameIn, rename),
      ...specBits,
      codeHost));
  }

  root.appendChild(msg);
  root.appendChild(view);
  await loadList();
  return root;
};
