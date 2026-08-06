---
title: Exhibition Connector RAG2 Static
emoji: 🗺️
colorFrom: blue
colorTo: green
sdk: static
pinned: false
license: mit
---

# Exhibition Connector RAG2 Static

A fully client-side Persian exhibition search assistant with Tehran International Exhibition maps, approximate hall pins, WhatsApp/Telegram sharing, and chat-style results.

This static version was created because the provided Hugging Face token could not push to the original Docker Space, and Hugging Face did not allow creating a new Docker/Gradio Space on the free account. Static Spaces are free and run in the browser.

## Data loading fix

The app now waits for `data/companies.json` to finish loading before answering any query. It also uses cache-busting and fallback data URLs so early clicks no longer return false "no result" answers.

## Professional portal upgrade

Added a multi-role static portal:

- Visitor/search RAG chat.
- Transport panel with maps, gates, parking, and origin-to-exhibition directions.
- Full company directory with all Excel fields visible per company.
- Company panel to find a company profile and share links.
- Local browser login/register for visitor/company/transport/admin roles.
- Admin panel with Excel upload and local RAG index rebuild/retrain.

Note: because this is a Static Space, login/register and admin retraining are local-browser features using localStorage. They are not secure server-side authentication and do not persist for all users. For real multi-user admin/company accounts, deploy the Docker/Gradio backend version on a Hugging Face account with permission/PRO or another backend host.

## Dashboard demo upgrade

Added a clearer demo dashboard with three active roles:

- Visitor (`visitor` / `visitor123`)
- Company (`company` / `company123`)
- Admin (`admin` / demo quick-login; password is not shown in the UI)

Also added:

- Map card directly inside chatbot answers.
- Transport page company/hall search that places pins on the hall map.
- 15 useful company information fields in company cards.
- Full Excel fields still available under each company.

## WordPress-style redesign

Added a more professional website layout:

- WordPress-like top bar, brand header, sticky navigation menu, and footer.
- New homepage/landing page with hero section, feature cards, stats, quick login, and latest blog cards.
- New blog/guide page with posts and sidebar.
- Existing RAG chat, transport, company directory, company panel, and admin retrain pages remain available from the menu.

## RAG ranking fix v7

Improved the browser-side search/RAG ranking:

- Company-name matches now receive stronger weight.
- Generic Persian question words are ignored as stop words.
- Queries like "وب‌سایت شرکت پریسماتک چیست؟" now rank the exact company first.
- Website URL cleanup handles malformed `http://https://...` values better.

## SaaS / startup design update v8

Added a more startup-style product homepage:

- Modern SaaS hero section.
- Event-Tech benchmark cards: Swapcard, Grip, Brella, b2match, ExpoFP, Map Your Show.
- Product vision section from simple RAG to exhibition SaaS platform.
- Module cards for AI Search, Map Engine, Company Portal, and Admin RAG.
- More polished gradients, cards, navigation, and responsive design.
