# Architecture

How data flows through this system, why it's shaped this way, and what each layer is responsible for.

---

## 1. High-level shape

```
┌─────────────────────┐         ┌──────────────────────┐         ┌─────────────┐
│   React (Vite)       │ ──────► │  Express API           │ ──────► │  MongoDB     │
│   localhost:5176      │ ◄────── │  localhost:5000         │ ◄────── │  Atlas       │
│                       │  /api/* │                         │ Mongoose│              │
└─────────────────────┘         └──────────────────────┘         └─────────────┘
        │
        │ httpOnly cookie "Authorization" (JWT)
        ▼
   credentials: 'include' on every axios request
```

Two independently deployable apps. The frontend never talks to MongoDB directly — every read and write goes through the Express API. This means the dashboard, the public pages, and any future client (mobile app, CLI) all share one source of truth and one set of validation rules.

---

## 2. Why a `SiteSettings` singleton instead of separate collections

Most of this system's content (hero slides, stats, About bio, Now page, Experience timeline, Publications, Awards, Contact details) is **not a list of independent records a user creates and deletes one-by-one** — it's closer to a single configuration document for "how the site currently looks."

Two designs were considered:

**Option A — separate collections** (`HeroSlide`, `ExperienceEntry`, `Publication`, ...)
Each becomes its own CRUD resource with its own router/controller, like Posts or Projects.

**Option B — one singleton document** (`SiteSettings`) with these as embedded arrays/objects.
One `GET /api/site-settings` returns everything every public page needs in one request. One `PUT /api/site-settings` does a partial merge.

**Chosen: Option B**, because:

- Public pages (Home, About, Now, Experience, Contact) each need only a *slice* of one document — not a join across five collections. One fetch, no waterfalls.
- This content doesn't have its own lifecycle independent of the site (no "draft Now page" concept) — it's edited in place.
- The dashboard's Site Settings tab maps naturally to sub-tabs of one editor, matching how a non-technical user thinks about it ("edit my About section") rather than "manage a list of bio paragraphs."

**Posts and Projects are deliberately NOT in `SiteSettings`** — they're true collections (created, listed, paginated, individually deleted, have their own URLs via `slug`), so they get their own models, controllers, and routers, matching the shape of Comments, Bookings, Feedback, and Faqs.

This is the dividing line used throughout the backend:

| Has its own URL / is paginated / has independent lifecycle | Lives in `SiteSettings` (singleton, partial-merge PUT) |
|---|---|
| Posts | Hero slides |
| Projects | Stats |
| Comments | About (bio, education) |
| Bookings | Now (building/reading/learning) |
| Feedback | Experience timeline |
| FAQs | Publications |
| Users | Awards |
| | Social links |
| | Contact details |

---

## 3. Authentication model

```
Sign up ──► first account? ──► role: 'admin'
                │
                └─► role: 'viewer'

Sign in ──► verify password (bcrypt) ──► sign JWT { id, email, role } ──► set httpOnly cookie "Authorization"

Every subsequent request ──► cookie sent automatically (credentials: 'include')
                          ──► identifier middleware verifies JWT, attaches req.user
                          ──► requireAdmin middleware checks req.user.role === 'admin'
```

**Why httpOnly cookies, not localStorage + Bearer tokens:**
A JWT in localStorage is readable by any script on the page — one XSS vulnerability anywhere in the dependency tree (and this app has ~30 npm packages) leaks every session. An httpOnly cookie is invisible to JavaScript entirely; the browser attaches it automatically and the server is the only thing that can read it.

**Why "first signup = admin" instead of a seeded admin account:**
Removes a manual setup step (no need to pre-create credentials and share them out-of-band) while still guaranteeing exactly one path to becoming admin — the second person to sign up cannot escalate themselves, only an existing admin can promote them via the Users tab.

**Two-tier role model (`admin` / `viewer`), not granular permissions:**
This is a single-operator portfolio, not a multi-author CMS. The only meaningful boundary is "can edit the site" vs "can browse/comment/book." Building out a permissions matrix (can-edit-posts, can-edit-projects, can-moderate-comments...) would be speculative complexity for a system with one real admin.

**`optionalIdentifier` middleware** exists for routes that are public but behave differently if the requester happens to be signed in as admin — e.g. `GET /api/posts` returns only published posts to anonymous visitors, but returns drafts too if `?status=all` is requested by an authenticated admin. This lets the dashboard and the public blog share one endpoint instead of needing `/api/posts` and `/api/admin/posts` as parallel routes.

---

## 4. Request lifecycle (concrete example: editing the Now page)

```
1. Dashboard → Site Settings → Now tab
   loadSiteSettings() → GET /api/site-settings
   → siteSettingsController.getSiteSettings
   → SiteSettings.getSingleton() (creates default doc on first-ever call)
   → returns full settings object

2. Admin edits "Building" items, clicks Save
   ssSave('now', { updatedLabel, building, reading, learning })
   → PUT /api/site-settings  body: { now: {...} }
   → identifier middleware verifies JWT cookie
   → requireAdmin middleware checks role
   → siteSettingsController.updateSiteSettings
   → Joi validates the `now` shape against updateSchema
   → merges into existing singleton (other keys like `about`, `stats` untouched)
   → saves, returns updated document

3. Frontend updates local SS_DATA cache from the response
   → no full page reload needed; Now tab re-renders from fresh data

4. Public visitor opens /now
   → GET /api/site-settings (same endpoint, no auth needed)
   → renders now.building / now.reading / now.learning
```

The same endpoint serves both the dashboard editor and the public page — there is exactly one shape of truth for "what is on the Now page," never two representations that can drift out of sync.

---

## 5. Why Posts use markdown + server-side slug generation

**Markdown over a rich-text editor (Quill/TipTap):**
Markdown is plain text, which means: it stores cleanly in MongoDB without HTML-sanitization concerns, it's trivially diffable/versionable if you ever add Git-backed posts, and `react-markdown` renders it safely (no `dangerouslySetInnerHTML` of user-authored HTML). The trade-off — no WYSIWYG — was accepted since the sole author is comfortable with markdown.

**Slugs generated server-side, not client-side:**
If the client computed the slug and sent it, two near-simultaneous "Create Post" submissions with the same title could both succeed with different casing/whitespace handling and silently produce duplicate-looking URLs. The controller slugifies consistently, checks for collisions, and appends a short suffix (`-<timestamp36>`) only if needed — this logic lives in one place (`postsController.js` / `projectsController.js`) rather than being duplicated and potentially drifting between frontend and backend.

**`publishedAt` is set automatically on the *first* transition to `published`, not on every save:**
This means editing a published post (fixing a typo) doesn't bump it back to the top of "recent posts" — the `pre('save')` hook only stamps `publishedAt` if it was previously null. Editorial intent (when did this actually go live) is preserved separately from "when was this document last touched" (`updatedAt`, handled by Mongoose timestamps).

---

## 6. Why comments/bookings/feedback go through `optionalIdentifier`, not full auth

Comments and bookings need to be submittable by **anonymous site visitors** (a reader commenting, a prospective collaborator requesting a meeting) — requiring sign-in here would kill the entire point of an open Contact/Blog. But the dashboard's Tracker tab reuses the *same* `POST /api/feedback` endpoint for the admin's own internal task list.

`optionalIdentifier` attaches `req.user` if a valid session cookie is present, but never blocks the request if it's absent. The controller then optionally records `submittedBy: req.user?.id || null` — giving the dashboard a way to distinguish "feedback I logged myself" from "an external visitor's submission" without needing two separate endpoints or forcing visitors through a login wall.

---

## 7. CORS and cookies in production

```js
cors({
  origin: (origin, callback) => {
    if (!origin || allowedOrigins.includes(origin)) return callback(null, true);
    return callback(new Error(`CORS: origin ${origin} not allowed`));
  },
  credentials: true,
})
```

`origin: '*'` cannot be combined with `credentials: true` per the CORS spec — browsers silently drop the `Set-Cookie` header from such responses, which means sign-in would appear to succeed (200 response) but the session cookie would never actually be stored, and the next request would look unauthenticated. `CLIENT_URL` must be the exact deployed frontend origin(s), comma-separated if there are multiple (e.g. a staging and production frontend).

In production, the cookie is also set with `sameSite: 'none'` and `secure: true` (see `authController.js` `cookieOptions`) — required because frontend and backend are deployed on different domains (Vercel + Render/Railway), making this a cross-site cookie scenario by definition.

---

## 8. Frontend state shape

There is no global state library (Redux, Zustand). State is split into exactly two scopes:

- **`AuthContext`** — the only truly global state: `{ user, loading, isAdmin }` plus `signin/signup/signout/refresh`. Read by `Nav` (show Sign in vs Sign out + Dashboard button) and `ProtectedRoute` (gate `/dashboard`).
- **Per-page local state** — each page (`Home.jsx`, `Blog.jsx`, ...) fetches its own data in a `useEffect` and holds it in `useState`. There is no caching layer (no React Query/SWR) because each page is visited, fetches once, and that's sufficient at this traffic scale — adding a caching library would be premature optimization for a single-author portfolio.

The dashboard follows the same pattern per-tab: `Overview.jsx` fetches its own aggregates, `PostsManager.jsx` fetches and owns its own posts list, etc. Tabs don't share fetched data — switching tabs re-fetches. This was a deliberate simplicity-over-cleverness trade-off; introducing a shared cache only pays off once the dashboard has enough cross-tab data dependencies to make redundant fetches actually expensive, which it doesn't yet.

---

## 9. CSS theming mechanism

```css
body[data-page="home"]    { --bg: #0c0b09; --accent: #e8a838; ... }
body[data-page="projects"]{ --bg: #08080e; --accent: #8b8fe8; ... }
```

`usePageTheme(pageName)` (a 4-line hook) sets `document.body.dataset.page` on mount for every page component. All component styles reference `var(--bg)`, `var(--accent)`, etc. — never a hardcoded hex value — so navigating between pages re-themes the entire UI (background, accent, borders, glows) via CSS variable cascade, with no per-component theme prop drilling and no re-render of unrelated components.

This is why the Dashboard can have its own emerald identity distinct from the public site's amber/indigo/green/violet rotation: it's the same mechanism, just one more `data-page` value, completely decoupled from component logic.

---

## 10. What would change at 10x scale

Documented honestly, not implemented, since current scale doesn't warrant it:

- **Posts/Projects pagination** would need cursor-based pagination instead of skip/limit once collections exceed a few thousand documents (skip/limit degrades linearly).
- **`SiteSettings` singleton** would need to split if multiple admins ever edited different sections concurrently — right now a `PUT` is a full-document merge-and-save, which is fine for one admin but would have last-write-wins race conditions with concurrent editors.
- **Image storage** would need to move from URL-string fields to a real asset pipeline (Cloudinary/S3) — currently out of scope, see README "Known intentional simplifications."
- **Rate limiting** is currently only on `/api/auth` (brute-force protection); a public-facing comment/booking form at real traffic would need rate limiting too, to prevent spam submission floods.
