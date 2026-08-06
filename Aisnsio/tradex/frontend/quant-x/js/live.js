/**
 * Quant X — live engine bridge.
 *
 * The Command Deck shipped as a design demo: every number was hardcoded, and
 * its symbols (NQ/ES/CL) were not even the ones the engine trades. This module
 * replaces the fabricated data with the real strategy-factory output that
 * /api/* has been serving all along, and re-runs the deck's own renderers.
 *
 * The honesty rule from the top of this product applies here: a panel is only
 * badged LIVE once it is actually reading engine output. Anything still on
 * demo data keeps saying DEMO. A wrong number is worse than no number, and a
 * demo number wearing a LIVE badge is worse than both.
 */
(function () {
  "use strict";

  var DECK_MS = 5000;   // engine advances a generation every few seconds
  var VAULT_MS = 20000; // the vault changes only when something is promoted

  // Which panels are reading real engine output, and which are not yet.
  var LIVE_PANELS = ["KPIs", "equity", "campaign", "vault", "engine log"];
  var DEMO_PANELS = ["regime", "briefings", "brain", "data engine", "portfolios"];

  var connected = false;
  var failures = 0;

  function get(path) {
    return fetch(path, { credentials: "same-origin", cache: "no-store" })
      .then(function (r) {
        if (!r.ok) throw new Error(path + " -> " + r.status);
        return r.json();
      });
  }

  function num(v, d) { return typeof v === "number" && isFinite(v) ? v : d; }
  function fmtInt(v) { return num(v, 0).toLocaleString(); }
  function txt(id, v) { var el = document.getElementById(id); if (el) el.textContent = v; }
  function html(id, v) { var el = document.getElementById(id); if (el) el.innerHTML = v; }

  // ---- status strip -----------------------------------------------------

  function strip() {
    var el = document.getElementById("qx-datastrip");
    if (!el) return;
    if (connected) {
      el.innerHTML =
        "<b>LIVE ENGINE</b> — " + LIVE_PANELS.join(", ") + " read the running strategy factory. " +
        "Still simulated: " + DEMO_PANELS.join(", ") + ". Paper research only — not financial advice.";
      el.style.borderColor = "var(--pos)";
    } else {
      el.innerHTML =
        "<b>DEMO MODE</b> — the engine feed is unreachable, so every number on this page is " +
        "simulated for illustration. Nothing here is live trading or financial advice.";
      el.style.borderColor = "";
    }
  }

  function tag(id, live, label) {
    var el = document.getElementById(id);
    if (!el) return;
    el.textContent = label || (live ? "LIVE" : "DEMO");
    el.style.color = live ? "var(--pos)" : "";
    el.style.borderColor = live ? "var(--pos)" : "";
  }

  // ---- mapping: engine shapes -> the shapes the deck renderers expect ---

  function toVaultRows(vaultPayload, deckVault) {
    var rich = (vaultPayload && vaultPayload.rows) || [];
    var lite = (deckVault && deckVault.rows) || [];
    return rich.map(function (r, i) {
      // /api/vault carries identity and robustness; /api/deck carries the
      // headline score and win rate. Same strategy, two views of it.
      var m = lite[i] || {};
      return {
        id: r.id || m.symbol || "—",
        sym: r.asset || m.symbol || "—",
        tf: r.tf || m.tf || "—",
        style: r.archetype || m.sig || "—",
        score: num(m.score, num(r.robust, 0)),
        ret: num(r.ret, num(m.ret, 0)),
        dd: Math.abs(num(r.dd, num(m.dd, 0))),
        win: Math.round(num(m.win, 0)),
        trades: num(r.trades, num(m.trades, 0)),
        oos: num(r.cagr, 0),
        // The engine has no decay flag yet; persistence is the closest real
        // signal, so it is labelled for what it is rather than invented.
        status: num(r.persistence, 100) < 20 ? "LOW PERSISTENCE" : "VALIDATED",
      };
    });
  }

  function toCampaigns(deck) {
    var rs = deck.run_state || {};
    var lc = deck.latest_campaign || {};
    var gen = deck.generations || {};
    var name = rs.campaign || lc.campaign;
    if (!name) return [];
    return [{
      n: name,
      u: rs.task || "—",
      gen: num(rs.generation, num(gen.gen, 0)),
      cand: num(gen.trades, 0),
      sv: num(lc.survivors, num(gen.survivors, 0)),
      best: num(rs.top_score, 0),
      prog: Math.round(num(rs.campaign_pct, 0)),
      st: rs.state === "RUNNING" ? "BREEDING" : (rs.state || "IDLE"),
    }];
  }

  /** The engine ships real per-strategy equity curves; use the best one. */
  function bestEquity(deck) {
    var series = (deck.generations && deck.generations.series) || [];
    if (!series.length) return null;
    var best = series.reduce(function (a, b) {
      return num(b.ret, -1e9) > num(a.ret, -1e9) ? b : a;
    });
    return Array.isArray(best.pts) && best.pts.length ? best.pts : null;
  }

  // ---- apply ------------------------------------------------------------

  function applyDeck(deck, vaultPayload) {
    var QX = window.QX;
    if (!QX) return;

    var rs = deck.run_state || {};
    var nc = deck.neural_core || {};
    var v = deck.vault || {};
    var lc = deck.latest_campaign || {};

    // KPI row.
    txt("kpi-bred", fmtInt(v.bred));
    txt("kpi-bred-sub", "gen " + num(rs.generation, 0) + "/" + num(rs.max_gen, 0) +
      " · " + (rs.tribe || "—"));

    txt("kpi-surv", fmtInt(num(nc.survivors, lc.survivors)));
    var pop = num(nc.pop, 0);
    txt("kpi-surv-sub", pop
      ? "of " + fmtInt(pop) + " in population · " +
        (num(nc.survivors, 0) / pop * 100).toFixed(1) + "% pass rate"
      : (rs.task || "—"));

    txt("kpi-vault", fmtInt(v.count));
    txt("kpi-vault-sub", "avg return " + num(v.vault_avg, 0).toFixed(1) +
      "% · top " + (v.top_symbol || "—"));

    txt("kpi-pending", fmtInt(num(rs.survivors_vaulted, 0)));

    // Campaign progress replaces the fictional nine-gate bar chart.
    tag("gauntag", true, rs.state || "—");
    html("gauntbars", [
      gateBar("Campaign", num(rs.campaign_pct, 0)),
      gateBar("Current market", num(rs.market_pct, 0)),
      gateBar("Generation", num(rs.max_gen, 0) ? num(rs.generation, 0) / num(rs.max_gen, 1) * 100 : 0),
    ].join(""));
    html("gauntsum",
      fmtInt(num((deck.generations || {}).trades, 0)) + " trades simulated · " +
      "top fitness <b style=\"color:var(--accent)\">" + num(rs.top_score, 0) + "</b> · " +
      "elapsed " + (rs.elapsed || "—") + " · ETA " + (rs.eta || "—"));

    // Campaigns view.
    var camps = toCampaigns(deck);
    if (camps.length) {
      QX.campaigns.length = 0;
      Array.prototype.push.apply(QX.campaigns, camps);
      QX.renderCampaigns();
      var sel = document.getElementById("campselname");
      if (sel) sel.textContent = camps[0].n;
      QX.redrawGen();
    }

    // Vault view.
    var rows = toVaultRows(vaultPayload, v);
    if (rows.length) {
      QX.vault.length = 0;
      Array.prototype.push.apply(QX.vault, rows);
      QX.renderVault();
    }

    // Equity chart, from a real strategy's curve.
    var pts = bestEquity(deck);
    if (pts) { QX.setEquity(pts); tag("eqtag", true, "LIVE · BEST SURVIVOR"); }
    else { tag("eqtag", false, "DEMO"); }

    connected = true;
    failures = 0;
    strip();
  }

  function gateBar(name, pct) {
    var p = Math.max(0, Math.min(100, Math.round(pct)));
    return '<div class="gate"><span class="nm">' + name +
      '</span><span class="bar"><i style="width:' + p + '%"></i></span>' +
      '<span class="pct">' + p + "%</span></div>";
  }

  // ---- engine log over the websocket ------------------------------------

  function connectFeed() {
    var proto = location.protocol === "https:" ? "wss:" : "ws:";
    var ws;
    try {
      ws = new WebSocket(proto + "//" + location.host + "/ws/feed");
    } catch (e) {
      return;
    }
    var lines = [];
    ws.onmessage = function (ev) {
      var msg;
      try { msg = JSON.parse(ev.data); } catch (e) { return; }
      if (msg.type !== "log" || !msg.line) return;
      var t = new Date();
      var hhmm = String(t.getHours()).padStart(2, "0") + ":" + String(t.getMinutes()).padStart(2, "0");
      lines.unshift([hhmm, kindOf(msg.line), String(msg.line)]);
      lines = lines.slice(0, 12);
      if (window.QX) window.QX.LOG(lines);
      tag("logtag", true, "LIVE");
    };
    ws.onclose = function () { setTimeout(connectFeed, 5000); };
    ws.onerror = function () { try { ws.close(); } catch (e) {} };
  }

  /** Colour-code the log line using the deck's existing PASS/KILL/WARN styles. */
  function kindOf(line) {
    var l = String(line).toLowerCase();
    if (/vault|promot|pass|surviv/.test(l)) return "PASS";
    if (/kill|die|reject|fail|extinct/.test(l)) return "KILL";
    if (/warn|decay|slip/.test(l)) return "WARN";
    if (/card|signal|gene/.test(l)) return "CARD";
    return "SYS";
  }

  // ---- poll loop --------------------------------------------------------

  var lastVault = null;
  var vaultAt = 0;

  function tick() {
    var needVault = Date.now() - vaultAt > VAULT_MS || !lastVault;
    var jobs = [get("/api/deck")];
    jobs.push(needVault ? get("/api/vault").catch(function () { return lastVault; })
                        : Promise.resolve(lastVault));

    Promise.all(jobs).then(function (res) {
      if (res[1]) { lastVault = res[1]; vaultAt = Date.now(); }
      applyDeck(res[0] || {}, lastVault);
    }).catch(function () {
      // The deck keeps its last good numbers; only the badge changes, so a
      // blip never blanks the screen or silently freezes a stale LIVE claim.
      if (++failures >= 2) { connected = false; strip(); }
    });
  }

  function boot() {
    strip();
    tick();
    setInterval(tick, DECK_MS);
    connectFeed();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
