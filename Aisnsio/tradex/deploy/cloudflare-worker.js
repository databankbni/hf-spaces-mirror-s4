/**
 * Serve TradeX from your own domain instead of *.hf.space.
 *
 * A Cloudflare Worker that reverse-proxies your domain to the Space. Visitors
 * only ever see your hostname; the Space URL never appears in the address bar,
 * in links, or in what they can copy and share.
 *
 * Why a Worker and not a CNAME: pointing DNS at hf.space gives you a
 * certificate mismatch and HF still terminates the request, so the browser is
 * told the real host. A Worker terminates on your domain and fetches the origin
 * server-side, so the substitution is invisible.
 *
 * Deploy
 *   1. Cloudflare dashboard → Workers & Pages → Create → Worker → paste this.
 *   2. Settings → Variables → add ORIGIN = aisnsio-tradex.hf.space
 *   3. Settings → Triggers → Custom Domains → add app.trade-x.co (or the apex).
 *      Cloudflare issues the certificate; nothing to configure on the Space.
 *
 * After it is live, two things must be told about the new hostname or they
 * break quietly:
 *   - GOOGLE_CLIENT_ID's authorised JavaScript origins (add https://app.trade-x.co)
 *   - the browser extension's manifest (see deploy/README-domain.md)
 */

const DEFAULT_ORIGIN = "aisnsio-tradex.hf.space";

export default {
  async fetch(request, env) {
    const origin = (env && env.ORIGIN) || DEFAULT_ORIGIN;
    const url = new URL(request.url);
    const upstream = new URL(request.url);
    upstream.hostname = origin;
    upstream.protocol = "https:";
    upstream.port = "";

    // Forward the request as-is. Streaming bodies (the build progress stream)
    // must not be buffered, so the body is passed through untouched.
    const headers = new Headers(request.headers);
    headers.set("Host", origin);
    // The app reads these to build absolute links and to decide cookie flags.
    headers.set("X-Forwarded-Host", url.hostname);
    headers.set("X-Forwarded-Proto", "https");

    const init = {
      method: request.method,
      headers,
      redirect: "manual",
      body: ["GET", "HEAD"].includes(request.method) ? undefined : request.body,
    };
    // Required by the runtime when a request carries a streaming body.
    if (init.body) init.duplex = "half";

    let res;
    try {
      res = await fetch(upstream.toString(), init);
    } catch (err) {
      return new Response("Upstream unreachable: " + err.message, { status: 502 });
    }

    const out = new Headers(res.headers);

    // A redirect to the Space would expose the hostname in the address bar, so
    // rewrite Location back onto this domain.
    const loc = out.get("Location");
    if (loc) {
      try {
        const l = new URL(loc, upstream);
        if (l.hostname === origin) {
          l.hostname = url.hostname;
          l.protocol = url.protocol;
          out.set("Location", l.toString());
        }
      } catch (_) { /* a relative Location needs no rewriting */ }
    }

    // Cookies are set host-only by the app, so they attach to this domain
    // automatically. Strip any explicit Domain= naming the Space, which the
    // browser would otherwise reject outright.
    const cookies = out.getAll ? out.getAll("Set-Cookie") : [];
    if (cookies.length) {
      out.delete("Set-Cookie");
      for (const c of cookies) {
        out.append("Set-Cookie", c.replace(new RegExp(";\\s*Domain=[^;]*", "ig"), ""));
      }
    }

    // Don't let an intermediate cache hold the streaming build endpoint.
    if (url.pathname.startsWith("/api/")) out.set("Cache-Control", "no-store");

    return new Response(res.body, {
      status: res.status,
      statusText: res.statusText,
      headers: out,
    });
  },
};
