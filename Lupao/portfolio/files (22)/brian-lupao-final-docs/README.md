# Brian Lupao — Academic Portfolio & CMS

A full-stack personal portfolio for an academic/developer, with every public page driven by a real admin dashboard. Built for **Brian Lupao**, Africa University, Mutare, Zimbabwe.

> No page content is hardcoded. Everything you see on Home, About, Now, Experience, Projects, and Blog is stored in MongoDB and edited from `/dashboard`.

---

## What this is

Two applications that work together:

| | Stack | Lives in |
|---|---|---|
| **Backend** | Node.js, Express, MongoDB (Mongoose), JWT auth | `/backend` |
| **Frontend** | React 18, Vite, Tailwind CSS, React Router | `/frontend` |

The frontend calls the backend over `/api/*`. In development, Vite proxies those calls to `localhost:5000`. In production, both are deployed separately and `VITE_API_URL` points the frontend at the live backend.

---

## Quick start

### 1. Backend

```bash
cd backend
npm install
cp .env.example .env
# edit .env — set MONGO_URI and TOKEN_SECRET at minimum
npm run dev
```

Backend runs on `http://localhost:5000`.

### 2. Seed the database

```bash
# inside /backend
npm run seed:settings   # populates SiteSettings (hero, stats, about, now, experience, publications, awards, contact)
node seed-full.js       # populates posts, projects, and a sample admin user — see seed-full.js below
```

### 3. Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Frontend runs on `http://localhost:5176`.

### 4. Create your admin account

Open `http://localhost:5176/signup` and create an account. **The first account created automatically becomes admin.** Every account after that is a `viewer` (can browse, comment, book — cannot access `/dashboard`).

### 5. Sign in and explore the dashboard

`http://localhost:5176/signin` → you'll land on `/dashboard`. From there:

- **Site Settings** controls Home hero slides, stats, About bio, Now page, Experience timeline, Publications, Awards, and Contact details
- **Posts** is the blog CMS — markdown editor, draft/published states
- **Projects** controls the Projects page cards
- **Comments / Bookings / Tracker / FAQs / Users** are the operational tabs

---

## Project structure

```
backend/
  controllers/     business logic for each resource
  models/          Mongoose schemas
  routers/         Express route definitions
  middlewares/      JWT verification, admin gating
  utils/           hashing, JWT signing
  index.js         app entry — CORS, rate limiting, route mounting
  seedSiteSettings.js
  seedTestUser.js

frontend/
  src/
    api/axios.js          single configured axios instance (cookie auth)
    context/AuthContext.jsx
    components/           Nav, ProtectedRoute, AnimatedCounter
    hooks/                usePageTheme, useReveal
    pages/                one component per public route + Dashboard.jsx
    dashboard/             one component per dashboard tab
    index.css              design tokens, per-page theme variables
  index.html
  vite.config.js
  tailwind.config.js
```

See `ARCHITECTURE.md` for how data flows through this structure, and `IMPLEMENTATION.md` for what was built, in what order, and why.

---

## Design system

The whole site is themed by `<body data-page="...">`. Each page sets a different CSS-variable palette:

| Page(s) | Accent | Mood |
|---|---|---|
| Home | Amber `#e8a838` | Editorial, warm |
| Blog / Article | Amber | Same family — continuity for reading |
| Projects | Indigo `#8b8fe8` | Cooler, technical |
| About / Experience / Now | Green `#5ec95e` | Personal, grounded |
| Contact / Sign in / Sign up | Violet `#a78bfa` | Distinct, conversational |
| Dashboard | Emerald `#34d399` | Operational, separate from public site |

Typography: **Instrument Serif** (italic, headlines) + **Inter** (body) + **JetBrains Mono** (labels, metadata, code).

---

## Environment variables

### Backend (`backend/.env`)

| Variable | Required | Purpose |
|---|---|---|
| `MONGO_URI` | Yes | MongoDB connection string |
| `TOKEN_SECRET` | Yes | JWT signing secret — generate with `node -e "console.log(require('crypto').randomBytes(64).toString('hex'))"` |
| `PORT` | Yes | Server port (5000 by default) |
| `CLIENT_URL` | Yes | Frontend origin(s) for CORS — comma-separate for multiple |
| `NODE_ENV` | No | `development` or `production` — affects cookie `secure`/`sameSite` flags |

### Frontend (`frontend/.env`)

| Variable | Required | Purpose |
|---|---|---|
| `VITE_API_URL` | No (dev) / Yes (prod) | Backend API base URL. Dev uses Vite proxy if unset. |
| `VITE_EMAILJS_SERVICE_ID` | No | Enables Contact form → real email |
| `VITE_EMAILJS_TEMPLATE_ID` | No | — |
| `VITE_EMAILJS_PUBLIC_KEY` | No | — |

---

## Deployment

- **Backend**: any Node host (Render, Railway, Fly.io). Set env vars in the host's dashboard. `npm start` runs `index.js`.
- **Frontend**: Vercel. `vercel.json` already includes the SPA rewrite (`/* → /index.html`) needed for React Router. Set `VITE_API_URL` to your deployed backend URL in Vercel's environment variable settings.
- **Database**: MongoDB Atlas free tier is sufficient for this scale.

After deploying, update `CLIENT_URL` in the backend's environment to the live Vercel URL — CORS will reject the frontend's requests otherwise.

---

## Known intentional simplifications

These were scoped out as out-of-scope for this build, listed here so nothing is assumed silently missing:

- **Image uploads** — Posts/Projects/Hero slides accept image *URLs*, not file uploads. Wiring Cloudinary or S3 is a follow-up.
- **Email delivery for bookings/comments** — these are stored and visible in the dashboard but don't trigger notification emails (Contact form does, via EmailJS).
- **Pagination on dashboard tables** — Users/Comments/FAQs tables load everything at once; fine at this scale, would need pagination past a few hundred records.
- **Markdown preview while editing** — the Post editor is a plain textarea; live preview was not built.

See `IMPLEMENTATION.md` → "Deferred / Not Built" for the full list with reasoning.
