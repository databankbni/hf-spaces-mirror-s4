# Serving TradeX from your own domain

The app is reachable at `aisnsio-tradex.hf.space`. To serve it from your own
hostname (say `app.trade-x.co`) so the Space URL never appears to customers:

## Why not just point DNS at the Space

A CNAME to `hf.space` fails: Hugging Face terminates TLS for its own hostname,
so the browser gets a certificate for `*.hf.space` and refuses the connection.
HF does offer custom domains, but only on their **Enterprise** plan.

The free route is to terminate on your own domain and fetch the Space
server-side, which is what `cloudflare-worker.js` does.

## Setup

1. **Cloudflare → Workers & Pages → Create → Worker** — paste `cloudflare-worker.js`.
2. **Settings → Variables** — add `ORIGIN` = `aisnsio-tradex.hf.space`.
3. **Settings → Triggers → Custom Domains** — add `app.trade-x.co`.
   Cloudflare issues the certificate. Nothing changes on the Space.

Total cost: nothing. The free Worker tier covers 100,000 requests a day.

## Three things that break if you skip them

- **Google sign-in.** Add `https://app.trade-x.co` to the authorised JavaScript
  origins of your `GOOGLE_CLIENT_ID`, or the button fails with a redirect_uri
  error on the new host.
- **The browser extension.** `manifest.json` lists the pages its bridge runs on.
  Add your domain to that `content_scripts` match list and reload the unpacked
  extension, or SEND TO TRADINGVIEW will silently stop reaching it.
- **The Space stays publicly reachable** at its own URL. The Worker hides it from
  customers, it does not restrict it. Making the Space private brings back the
  edge-auth failures that caused the crash-loop, so leave it public.

## Keeping the Space URL working

Both hostnames serve the same app, so existing links keep working. Nothing needs
migrating and there is no downtime — switch the DNS whenever you like.
