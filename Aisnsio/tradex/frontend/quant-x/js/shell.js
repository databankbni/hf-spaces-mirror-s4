/**
 * Quant X shell — product switching, session state and the dashboard guard.
 *
 * Quant X and Trade X AI are two products on one origin, so they share the
 * session cookie the backend already sets. Signing in on either one signs you
 * in to both; there is no second account, no token hand-off, and no CORS.
 *
 * Behaviour is chosen by `data-qx` on <body>:
 *   marketing  — switcher + a sign-in/deck link that reflects session state
 *   auth       — the sign-in form, wired to the real /api/auth endpoints
 *   app        — the dashboard: requires a session, else bounces to sign-in
 */
(function () {
  "use strict";

  var API = "/api/auth";
  var QX_HOME = "/quant-x/";
  var QX_DASH = "/quant-x/dashboard.html";
  var QX_SIGNIN = "/quant-x/signin.html";
  var TRADEX = "/";

  function req(path, opts) {
    return fetch(API + path, Object.assign({
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
    }, opts || {}));
  }

  /** Resolves to the user object, or null when signed out. Never rejects. */
  function session() {
    return req("/me").then(function (r) {
      return r.ok ? r.json() : { user: null };
    }).then(function (j) {
      return (j && j.user) || null;
    }).catch(function () {
      return null;
    });
  }

  function label(user) {
    if (!user) return "";
    var name = [user.first_name, user.last_name].filter(Boolean).join(" ").trim();
    return name || user.email || user.phone || "Signed in";
  }

  function initials(user) {
    var t = label(user).trim();
    if (!t) return "??";
    var parts = t.split(/[\s@._-]+/).filter(Boolean);
    return ((parts[0] || "?")[0] + (parts[1] || "")[0] || "").toUpperCase().slice(0, 2) || "??";
  }

  // ---- product switcher -------------------------------------------------

  var SWITCH_CSS = [
    ".qx-switch{display:inline-flex;align-items:center;gap:2px;border:1px solid var(--line-bright,#2a3a52);",
    "border-radius:999px;padding:3px;background:var(--bg-panel,#111928);font-family:var(--font-m,ui-monospace,monospace);",
    "font-size:10.5px;letter-spacing:.12em;text-transform:uppercase;line-height:1}",
    ".qx-switch a{padding:6px 12px;border-radius:999px;color:var(--ink-3,#5f6f86);white-space:nowrap;transition:color .15s,background .15s}",
    ".qx-switch a:hover{color:var(--ink,#e8eef7)}",
    ".qx-switch a.on{background:var(--accent,#22d3ee);color:#04141a;font-weight:700}",
    ".qx-session{display:inline-flex;align-items:center;gap:10px;font-family:var(--font-m,ui-monospace,monospace);font-size:11px;color:var(--ink-3,#5f6f86)}",
    ".qx-session a{color:var(--accent,#22d3ee)}",
    "@media(max-width:760px){.qx-switch a{padding:6px 9px;font-size:9.5px}}",
  ].join("");

  function injectCss() {
    if (document.getElementById("qx-shell-css")) return;
    var s = document.createElement("style");
    s.id = "qx-shell-css";
    s.textContent = SWITCH_CSS;
    document.head.appendChild(s);
  }

  function switcher(active) {
    var el = document.createElement("div");
    el.className = "qx-switch";
    el.setAttribute("role", "navigation");
    el.setAttribute("aria-label", "Switch product");
    el.innerHTML =
      '<a href="' + QX_HOME + '"' + (active === "quantx" ? ' class="on" aria-current="page"' : "") + ">Quant X</a>" +
      '<a href="' + TRADEX + '"' + (active === "tradex" ? ' class="on" aria-current="page"' : "") + ">Trade X AI</a>";
    return el;
  }

  /** Mounts the switcher into every [data-qx-switch] slot on the page. */
  function mountSwitchers() {
    injectCss();
    var slots = document.querySelectorAll("[data-qx-switch]");
    for (var i = 0; i < slots.length; i++) {
      slots[i].appendChild(switcher(slots[i].getAttribute("data-qx-switch") || "quantx"));
    }
  }

  /** Marketing pages: the header CTA reflects whether you are already signed in. */
  function reflectSession() {
    session().then(function (user) {
      var slots = document.querySelectorAll("[data-qx-session]");
      for (var i = 0; i < slots.length; i++) {
        slots[i].innerHTML = "";
        var box = document.createElement("span");
        box.className = "qx-session";
        if (user) {
          box.innerHTML =
            "<span>" + escapeHtml(label(user)) + "</span>" +
            '<a href="' + QX_DASH + '">Open deck &rarr;</a>';
        } else {
          box.innerHTML = '<a href="' + QX_SIGNIN + '">Sign in</a>';
        }
        slots[i].appendChild(box);
      }
    });
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  // ---- sign-in ----------------------------------------------------------

  function wireSignIn() {
    var form = document.getElementById("f");
    if (!form) return;

    var email = document.getElementById("email");
    var pw = document.getElementById("pw");
    var banner = document.getElementById("qx-authmsg");
    var submit = form.querySelector('button[type="submit"]');

    // Already signed in? Do not make them type it again.
    session().then(function (user) { if (user) location.replace(QX_DASH); });

    function fail(msg) {
      if (banner) { banner.textContent = msg; banner.style.display = "block"; }
    }

    form.addEventListener("submit", function (e) {
      e.preventDefault();
      if (banner) banner.style.display = "none";

      var id = (email.value || "").trim();
      var pass = pw.value || "";
      var okId = id.length > 0;
      var okPw = pass.length > 0;

      email.classList.toggle("err", !okId);
      document.getElementById("e-email").style.display = okId ? "none" : "block";
      pw.classList.toggle("err", !okPw);
      document.getElementById("e-pw").style.display = okPw ? "none" : "block";
      if (!okId || !okPw) return;

      var original = submit ? submit.textContent : "";
      if (submit) { submit.disabled = true; submit.textContent = "Signing in…"; }

      req("/login", { method: "POST", body: JSON.stringify({ identifier: id, password: pass }) })
        .then(function (r) {
          return r.json().catch(function () { return {}; }).then(function (j) {
            return { ok: r.ok, body: j };
          });
        })
        .then(function (res) {
          if (res.ok) { location.href = QX_DASH; return; }
          fail(res.body.error || "Those details do not match an account.");
        })
        .catch(function () {
          fail("Could not reach the sign-in service. Check your connection and try again.");
        })
        .finally(function () {
          if (submit) { submit.disabled = false; submit.textContent = original; }
        });
    });
  }

  // ---- dashboard guard --------------------------------------------------

  function guard() {
    var root = document.querySelector(".app");
    if (root) root.style.visibility = "hidden";

    session().then(function (user) {
      if (!user) {
        location.replace(QX_SIGNIN + "?next=" + encodeURIComponent(location.pathname));
        return;
      }
      if (root) root.style.visibility = "";
      paintUser(user);
    });
  }

  function paintUser(user) {
    var chip = document.querySelector(".tb-user");
    if (chip) {
      chip.textContent = initials(user);
      chip.title = label(user);
    }
    var outs = document.querySelectorAll("[data-qx-signout]");
    for (var i = 0; i < outs.length; i++) {
      outs[i].addEventListener("click", function (e) {
        e.preventDefault();
        req("/logout", { method: "POST" })
          .catch(function () {})
          .then(function () { location.href = QX_HOME; });
      });
    }
  }

  // ---- boot -------------------------------------------------------------

  function boot() {
    var mode = document.body.getAttribute("data-qx") || "marketing";
    mountSwitchers();
    if (mode === "app") { guard(); return; }
    if (mode === "auth") { wireSignIn(); return; }
    reflectSession();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
