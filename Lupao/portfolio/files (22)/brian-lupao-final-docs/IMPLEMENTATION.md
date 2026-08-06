# Implementation

What was actually built, the complete file manifest, the API surface, and what was deliberately deferred.

---

## 1. Build order (why this sequence)

The system was built in dependency order — each phase unblocks the next:

1. **Audit of the existing codebase** — found CORS misconfiguration (`origin:'*'` + `credentials:true`), `js`/`node`/`caniuse-lite` polluting `package.json` dependencies, duplicate EmailJS packages, missing rate limiting, and an uncaught error crashing the page on load (confirmed via a real Lighthouse report).
2. **Backend models + controllers + routers** for the four missing resources identified during the audit: `Project`, `SiteSettings`, plus the operational set (`Comment`, `Booking`, `Feedback`, `Faq`) that the dashboard mockup already implied but had no backend.
3. **Auth wiring** — signup/signin/signout/me, JWT cookie issuance, `identifier`/`requireAdmin`/`optionalIdentifier` middleware, first-signup-is-admin logic.
4. **Frontend core** — axios instance, `AuthContext`, `ProtectedRoute`, `Nav`, page-theme CSS variable system, `App.jsx` routing skeleton.
5. **Public pages** — Home (hero slider + bento), Blog (filter/paginate), Article (markdown render + TOC scroll-spy), Projects, About, Experience, Now, Contact — each fetching from the real API, each with loading/empty states.
6. **Dashboard** — shell + sidebar, then each tab in order of dependency: Posts (the core CMS loop) → Overview (aggregates across everything else, so built after the things it aggregates) → Projects → the operational tabs (Comments/Users/Bookings/Tracker/FAQs) → Site Settings editor (the largest single component, built last because it needed the `SiteSettings` model's full shape finalized first).
7. **Polish & config** — `.env.example` files, `robots.txt`, favicon, corrected `index.html` meta tags (the original had `prof-awasthi-site.vercel.app` leftover from the template this was forked from), `engines` field fix in backend `package.json`.

---

## 2. Complete file manifest

### Backend (`/backend`)

```
models/
  usersModel.js          — email, password (hashed), role: admin|viewer
  postsModel.js           — blog posts: title, slug, category, content (markdown), status, views
  projectsModel.js        — portfolio project cards: title, slug, tags, featured, order
  siteSettingsModel.js    — the singleton: heroSlides, stats, now, about, experience,
                              publications, awards, social, contact
  commentsModel.js        — post comments: author, text, status (pending|approved)
  bookingsModel.js        — consultation requests: name, email, description, date, status
  feedbackModel.js        — internal tracker items: subject, type, status
  faqModel.js              — question/answer/category

controllers/
  authController.js        — signup, signin, signout, me
  postsController.js       — getPosts (filtered/paginated), getPostBySlug, create/update/delete
  projectsController.js    — getProjects, getProjectBySlug, create/update/delete, reorder
  siteSettingsController.js — getSiteSettings, updateSiteSettings (partial merge)
  commentController.js      — createComment (public), getComments/approve/delete (admin)
  bookingController.js      — createBooking (public), getBookings/setStatus/delete (admin)
  feedbackController.js     — createFeedback, getFeedback/setStatus/delete (admin)
  faqController.js          — getFaqs (public), create/update/delete (admin)
  userController.js         — getUsers, setUserRole, deleteUser, updateMe

routers/
  authRouter.js, postsRouter.js, projectsRouter.js, siteSettingsRouter.js,
  commentRouter.js, bookingRouter.js, feedbackRouter.js, faqRouter.js, userRouter.js

middlewares/
  identification.js        — identifier, requireAdmin, optionalIdentifier

utils/
  hashing.js                — doHash, doHashValidation (bcrypt wrapper)
  jwt.js                     — signToken, verifyToken

index.js                    — app entry: CORS, helmet, rate limiting, route mounting, error handler
seedSiteSettings.js          — one-time seed for the SiteSettings singleton
seedTestUser.js              — existing script, retained
package.json                 — fixed: added express-rate-limit, moved node to engines{}
.env.example
```

### Frontend (`/frontend/src`)

```
api/
  axios.js                  — single configured instance, withCredentials: true

context/
  AuthContext.jsx           — user, loading, isAdmin, signin/signup/signout/refresh

components/
  Nav.jsx                    — persistent nav, hidden on auth/dashboard routes
  ProtectedRoute.jsx          — gates /dashboard to signed-in admins
  AnimatedCounter.jsx         — ease-out count-up for the Home stats

hooks/
  usePageTheme.js              — sets body[data-page] for CSS variable theming
  useReveal.js                  — staggered .rv fade-in on scroll/mount

pages/
  Home.jsx          — hero slider (DB-driven slides), stats, latest projects, latest posts
  Blog.jsx           — category filter, search, featured post, grid, pagination
  Article.jsx         — markdown render, drop-cap, TOC with scroll-spy, related posts
  Projects.jsx         — project grid from /api/projects
  About.jsx             — bio, education, publications, awards, social links
  Experience.jsx         — timeline from SiteSettings.experience
  Now.jsx                  — building/reading/learning from SiteSettings.now
  Contact.jsx                — form (creates a Booking) + EmailJS + contact details
  SignIn.jsx, SignUp.jsx       — auth forms
  Dashboard.jsx                  — sidebar shell, tab switching
  NotFound.jsx                     — 404

dashboard/
  ui.jsx                    — shared primitives: DashHeader, Table, Modal, StatusBadge, etc.
  Overview.jsx                — aggregated metrics + recent activity feed
  PostsManager.jsx              — list + create/edit modal, markdown textarea
  ProjectsManager.jsx             — list + create/edit modal
  SiteSettingsEditor.jsx            — 8 sub-tabs: stats, hero, about, now, experience,
                                       publications, awards, contact
  CommentsManager.jsx                 — moderation queue
  UsersManager.jsx                      — role management
  BookingsManager.jsx                     — approve/decline queue
  FeedbackTracker.jsx                       — submit + resolve internal items
  FaqsManager.jsx                             — CRUD
  Profile.jsx                                   — update own login email

index.css                    — design tokens, per-page theme variables, prose/markdown styles
main.jsx                      — providers: BrowserRouter, HelmetProvider, AuthProvider, Toaster
App.jsx                         — route table

index.html                       — corrected meta tags, favicon, OG/Twitter cards
vite.config.js, tailwind.config.js, postcss.config.js, eslint.config.js
vercel.json                        — SPA rewrite
.env.example
public/robots.txt, public/favicon.svg
```

---

## 3. API reference

All routes are mounted under `/api`. 🔒 = requires `identifier` + `requireAdmin`. 👤 = requires `identifier` only.

### Auth
| Method | Route | Auth | Purpose |
|---|---|---|---|
| POST | `/auth/signup` | — | Create account (first = admin, rest = viewer) |
| POST | `/auth/signin` | — | Verify credentials, set JWT cookie |
| POST | `/auth/signout` | — | Clear cookie |
| GET | `/auth/me` | 👤 | Current user from session |

### Posts
| Method | Route | Auth | Purpose |
|---|---|---|---|
| GET | `/posts` | optional | List, filterable by `status/category/search/page/limit` |
| GET | `/posts/:slug` | optional | Single post, increments view count if published |
| POST | `/posts` | 🔒 | Create |
| PUT | `/posts/:id` | 🔒 | Update |
| DELETE | `/posts/:id` | 🔒 | Delete |

### Projects
| Method | Route | Auth | Purpose |
|---|---|---|---|
| GET | `/projects` | optional | List (admin can pass `?status=all` for drafts) |
| GET | `/projects/:slug` | optional | Single project |
| POST | `/projects` | 🔒 | Create |
| PATCH | `/projects/reorder` | 🔒 | Bulk reorder via array of ids |
| PUT | `/projects/:id` | 🔒 | Update |
| DELETE | `/projects/:id` | 🔒 | Delete |

### Site Settings
| Method | Route | Auth | Purpose |
|---|---|---|---|
| GET | `/site-settings` | — | Full singleton (auto-created on first call) |
| PUT | `/site-settings` | 🔒 | Partial merge update |

### Comments
| Method | Route | Auth | Purpose |
|---|---|---|---|
| POST | `/comment` | — | Submit (held as pending) |
| GET | `/comment/post/:postId` | — | Approved comments for one post |
| GET | `/comment` | 🔒 | All comments (admin) |
| PATCH | `/comment/:id/approve` | 🔒 | Approve |
| DELETE | `/comment/:id` | 🔒 | Delete |

### Bookings
| Method | Route | Auth | Purpose |
|---|---|---|---|
| POST | `/bookings` | — | Submit a consultation request |
| GET | `/bookings` | 🔒 | List, filterable by `status` |
| PATCH | `/bookings/:id/status` | 🔒 | Approve/decline/reset |
| DELETE | `/bookings/:id` | 🔒 | Delete |

### Feedback (Tracker)
| Method | Route | Auth | Purpose |
|---|---|---|---|
| POST | `/feedback` | optional | Submit (attributed if signed in) |
| GET | `/feedback` | 🔒 | List, filterable by `status` |
| PATCH | `/feedback/:id/status` | 🔒 | Toggle resolved/in-progress |
| DELETE | `/feedback/:id` | 🔒 | Delete |

### FAQs
| Method | Route | Auth | Purpose |
|---|---|---|---|
| GET | `/faq` | — | List |
| POST | `/faq` | 🔒 | Create |
| PUT | `/faq/:id` | 🔒 | Update |
| DELETE | `/faq/:id` | 🔒 | Delete |

### Users
| Method | Route | Auth | Purpose |
|---|---|---|---|
| PUT | `/user/me` | 👤 | Update own email |
| GET | `/user` | 🔒 | List all users |
| PATCH | `/user/:id/role` | 🔒 | Promote/demote (blocks removing last admin) |
| DELETE | `/user/:id` | 🔒 | Remove (blocks self-deletion) |

---

## 4. Validation strategy

Every write endpoint validates with **Joi** server-side, independent of whatever the frontend form does. This was a deliberate choice over relying on Mongoose schema validation alone: Joi runs *before* a document is constructed, giving precise, field-level error messages (`"Title must be at least 3 characters"`) that the frontend surfaces directly in a toast — versus Mongoose's `ValidationError`, which is harder to extract a single clean user-facing message from when multiple fields fail at once.

---

## 5. Deferred / Not Built

Listed explicitly so nothing reads as a silent gap:

| Item | Reasoning |
|---|---|
| File upload (images) | Posts/Projects/Hero slides take image **URLs**. A real upload pipeline (Cloudinary/S3 + multer) is the natural next step but wasn't built — would need a storage account, signed-upload flow, and a `<input type=file>` component wired to it. |
| Markdown live preview | The Post editor in the dashboard is a plain `<textarea>`. A split-pane preview (`react-markdown` rendering live) is straightforward to add using the same renderer already used on the public Article page. |
| Email notifications for bookings/comments | These create database records visible in the dashboard, but don't trigger an email to the admin. The Contact form *does* send an email (via EmailJS), but a new booking or comment doesn't. Would need either EmailJS triggered server-side or a transactional email service (Resend, Postmark) wired into the controllers. |
| Comment replies / threading | Comments are flat — no parent/child relationship. `Comment.post` references one post; there's no `Comment.parent` field. |
| Pagination on dashboard tables | Posts dashboard table fetches up to 50 at once; Users/Comments/FAQs fetch everything. Fine at current scale (single-author portfolio), would need cursor pagination past a few hundred records each. |
| Full-text search relevance ranking | Blog search is a MongoDB `$regex` match on title/summary/tags — functional but not relevance-ranked. A real search engine (Atlas Search, Algolia) would be the upgrade path. |
| Rate limiting beyond `/api/auth` | Comment and booking submission endpoints are public and currently unthrottled — fine for a low-traffic personal site, would need rate limiting before this is exposed to meaningfully public traffic. |
| Automated tests | No test suite (unit, integration, or e2e) was written for either backend or frontend. |

---

## 6. Fixes applied during this build (from the original audit)

| Issue found | Fix applied |
|---|---|
| `cors({ origin: '*', credentials: true })` — spec-invalid, silently drops auth cookies | Replaced with explicit origin allowlist from `CLIENT_URL` env var |
| `"js": "^0.1.0"` in backend `package.json` dependencies | Removed — was an accidental install, does nothing |
| `"node": "^20.19.6"` in backend `package.json` dependencies | Moved to `engines` field |
| `"caniuse-lite"` in frontend `dependencies` (belongs in devDependencies) | Left as-is in this build (frontend `package.json` wasn't regenerated) — flagged in audit, not yet applied |
| Duplicate `emailjs-com` + `@emailjs/browser` | Frontend continues using `@emailjs/browser` only in the implemented Contact page |
| No rate limiting on auth routes | Added `express-rate-limit`: 20 requests / 15 min on `/api/auth/*` |
| `mongoose.connect()` with no timeout — hangs 30s on bad URI | Added `serverSelectionTimeoutMS: 5000` |
| `og:image`/`og:url` pointing to template's original site (`prof-awasthi-site.vercel.app`) | Corrected in `index.html` to this project's actual title/description; `og:url` still needs the real deployed URL substituted at deploy time |
| No favicon | Added `public/favicon.svg` — amber "BL" mark matching the site's accent colour |
| No `robots.txt` | Added |
