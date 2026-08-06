window.Tabs = window.Tabs || {};

Tabs.portfolios = async function(){
  const { portfolios } = await API.get("/portfolios");
  let current = portfolios[0].id;

  const listBox = h("div",{});
  const membersBox = h("div",{});
  const gradeBox = h("div",{});
  const equityBox = h("div",{});

  function renderList(){
    listBox.innerHTML="";
    portfolios.forEach(p=>{
      const item = h("div",{class:"pf-item"+(p.id===current?" on":""), onclick:()=>{ current=p.id; renderList(); loadDetail(); }},
        h("div",{class:"top"}, h("span",{class:"name"},p.id), h("span",{class:"g"},p.grade)),
        h("div",{class:"meta"}, p.bots+" BOTS  RET ", h("span",{class:"pos"},"+"+p.ret+"%"), "  DD ", h("span",{class:"neg"},p.dd+"%")));
      listBox.appendChild(item);
    });
    listBox.appendChild(h("button",{class:"chip",style:{width:"100%",padding:"12px",marginTop:"6px"}},"＋ NEW PORTFOLIO"));
  }

  async function loadDetail(){
    const d = await API.get("/portfolios/"+encodeURIComponent(current));
    // members
    membersBox.innerHTML="";
    const rows = d.members.map(m=>h("tr",{},
      h("td",{class:"chipid"}, m.id), h("td",{}, m.asset), h("td",{class:"hl"}, m.tf),
      h("td",{class:"num pos"}, fmt.pct(m.ret)), h("td",{class:"num neg"}, m.dd+"%"),
      h("td",{class:"num muted"}, m.trades), h("td",{class:"num"}, h("span",{class:"badge s"},m.score)),
      h("td",{}, m.archetype), h("td",{class:"muted"}, m.session), h("td",{class:"hl"}, m.exec),
      h("td",{class:"pos",style:{textAlign:"center"}}, "✓"),
      h("td",{}, h("button",{class:"chip",style:{padding:"2px 10px"}},"REMOVE"))));
    membersBox.appendChild(h("table",{},
      h("thead",{},h("tr",{},...["ID","ASSET","TF","RETURN","MAX DD","TRADES","SCORE","ARCHETYPE","SESSION","EXEC","DEP",""].map((c,i)=>
        h("th",{class:[3,4,5,6].includes(i)?"num":""},c)))),
      h("tbody",{}, ...rows)));
    membersBox.appendChild(h("div",{class:"deploy-btns"},
      h("button",{},"DEPLOY ALL"),h("button",{},"RETRAIN ALL"),h("button",{},"OPTIMIZE ALL")));
    membersBox.appendChild(h("div",{class:"deploy-btns"},
      h("button",{class:"ghost"},"RENAME"),h("button",{class:"ghost"},"DUPLICATE"),h("button",{class:"ghost"},"DELETE")));

    // grade
    const g = d.grade;
    gradeBox.innerHTML="";
    gradeBox.appendChild(h("div",{class:"flex gap center",style:{marginBottom:"10px"}},
      h("div",{class:"grade-badge"}, g.overall),
      h("div",{}, h("div",{class:"tiny"},"OVERALL GRADE"),
        h("div",{style:{fontSize:"16px",color:"var(--white)",margin:"4px 0"}}, g.count+" STRATEGIES"),
        h("div",{class:"tiny"},"WORST EXPOSURE "+g.worst_exposure+"% · LOCK ON"))));
    const gc = (k,v)=>h("div",{class:"cell"}, h("div",{class:"k"},k), h("div",{class:"v g"+v}, v));
    gradeBox.appendChild(h("div",{class:"grade-sub"},
      gc("CONCENTRATION", g.sub.concentration), gc("SIZE", g.sub.size),
      gc("EXPOSURE", g.sub.exposure), gc("CORRELATION", g.sub.correlation)));
    g.dims.forEach(dim=>{
      const w = Math.min(dim.buckets*11+10, 100);
      const col = dim.tone==="green"?"var(--green)":dim.tone==="red"?"var(--red)":"var(--amber)";
      gradeBox.appendChild(h("div",{class:"barrow"},
        h("span",{class:"lab"},dim.name),
        h("span",{class:"track"}, h("span",{style:{width:w+"%",background:col,boxShadow:"0 0 8px "+col}})),
        h("span",{class:"val tiny"}, dim.buckets+" · "+dim.top)));
    });

    // equity
    const e = d.equity;
    equityBox.innerHTML="";
    const cv = h("canvas",{class:"chart",style:{height:"200px"}});
    equityBox.appendChild(h("div",{class:"flex gap",style:{marginBottom:"10px"}},
      stat("AVG RETURN / BOT", "+"+e.avg_ret+"%","pos"),
      stat("BASKET MAX DD", e.basket_dd+"%","neg"),
      stat("TOTAL RETURN", "+"+e.total_ret.toFixed(1)+"%","pos")));
    equityBox.appendChild(h("div",{style:{height:"200px"}}, cv));
    setTimeout(()=>Charts.area(cv, e.curve), 30);
  }

  renderList(); await loadDetail();

  return h("div",{},
    h("div",{class:"grid",style:{gridTemplateColumns:"280px 1fr 340px",gap:"16px",alignItems:"start"}},
      panel("PORTFOLIOS", null, portfolios.length+" portfolios", listBox),
      panel("MEMBERS", null, null, h("div",{class:"scrolly",style:{maxHeight:"56vh"}}, membersBox)),
      panel("DIVERSITY GRADE", null, "portfolio health", gradeBox)),
    h("div",{class:"section-gap"}),
    panel("COMBINED EQUITY", null, "equal-weight basket", equityBox));
};
