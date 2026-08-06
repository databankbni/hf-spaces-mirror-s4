# Brian Lupao Portfolio - Full Codebase Document

Date: 2026-06-28
Workspace: C:\Users\BRIAN LUPAO\Desktop\brian-lupao-portfolio
Local app: http://127.0.0.1:5176/
Backend: http://127.0.0.1:5003

## 1. Executive Summary

This project is a full-stack academic portfolio and content management system for Brian Lupao. It combines a public portfolio website, a seeded blog, project showcase pages, experience/about/now/contact pages, and an admin dashboard for managing content.

The active application is built with a React/Vite frontend and an Express backend. MongoDB support exists through Mongoose models and seed scripts, but the current local setup runs with MongoDB intentionally disabled through CONNECT_MONGO=false. In this mode, the app uses seeded fallback data and an in-memory runtime store so the local dashboard can still create, edit, and delete posts during the current server session.

The app is currently running locally and passing the main health checks: frontend build, backend smoke test, project verifier, live API checks, and package audits.

## 2. What The App Does

The app provides:

- A designed personal academic portfolio homepage.
- A projects showcase, including AU LecturePulse and other research/technical projects.
- A blog/writing section with article pages.
- About, experience, now, and contact pages.
- A sign-in flow for admin access.
- A dashboard area for portfolio administration.
- A local CMS mode for blog post creation, editing, deletion, and listing.
- Light/dark theme support.
- A custom cursor with fixed button-hover visibility.
- API endpoints for public content and admin-protected mutations.

## 3. Technology Stack

### Frontend

- React 18
- Vite 5
- Tailwind CSS
- Custom CSS design system in client/src/index.css
- React Router DOM
- Axios
- React Hot Toast
- React Icons
- Redux Toolkit and Redux Persist, still present mostly for older/legacy state areas
- Flowbite React, still used by some legacy dashboard/admin components
- Firebase, still present for older legacy components

### Backend

- Node.js
- Express
- Mongoose
- JSON Web Tokens
- bcryptjs
- express-session
- Passport and Google OAuth support, optional and disabled unless configured
- dotenv

### Testing / Verification

- Playwright tests under tests/
- Root verifier script: verify_and_fix.js
- Server smoke test: server/scripts/smoke-test.js
- npm audit checks for root, client, and server

## 4. Active Runtime Layout

The active runtime app lives mainly in these folders:

- client/ - React frontend.
- server/ - Express backend.
- tests/ - Playwright public page tests.
- docs/ - project documentation.

The repo also contains many generated/reference files and archives that are not part of the active runtime. These are listed later in the cleanup section.

## 5. Frontend Architecture

### Entry Point

File: client/src/main.jsx

This mounts the React application and wraps it in:

- Redux Provider
- PersistGate
- AuthProvider
- BrowserRouter
- ThemeProvider
- HelmetProvider

### Route Map

File: client/src/App.jsx

Active frontend routes:

- / - Home page
- /projects - Projects page
- /blog - Blog listing
- /blog/:slug - Article page
- /about - About page
- /experience - Experience page
- /now - Now page
- /contact - Contact page
- /signin - Sign-in page
- /signup - Sign-up page
- /dashboard - Protected dashboard
- * - Not found page

### Navigation

File: client/src/components/Nav.jsx

The active public navigation includes:

- Logo/home link
- Main public route links
- Sign in/sign out button
- Dashboard button for admins
- Light/dark theme toggle

The navigation is hidden on sign-in, sign-up, and dashboard routes so those views can have focused layouts.

### Authentication Context

File: client/src/context/AuthContext.jsx

The app now uses AuthContext as the real active auth source. It:

- Loads user and token from localStorage.
- Sends login requests to /api/auth/login.
- Stores token and user on successful login.
- Sets the Axios Authorization header.
- Clears local auth state on sign-out.

### Protected Dashboard Route

File: client/src/components/ProtectedRoute.jsx

This now checks AuthContext instead of the older Redux user slice. That fixed the dashboard access problem where a successful sign-in could still fail to render the dashboard.

### Theme System

Files:

- client/src/components/ThemeProvider.jsx
- client/src/components/Nav.jsx
- client/src/components/DashSidebar.jsx
- client/src/index.css

ThemeProvider stores the current theme in localStorage under bl-theme and applies either light or dark to document.documentElement.

The public navigation and dashboard sidebar both expose the toggle. CSS variables in index.css define the dark and light color systems.

### Styling System

File: client/src/index.css

This is the main active visual system. It includes:

- Tailwind base/components/utilities imports
- Global CSS variables
- Per-page color themes
- Light mode variables
- Public navigation styling
- Homepage hero and bento styling
- Blog styling
- Projects styling
- About/experience/now styling
- Contact/auth styling
- Dashboard styling
- Form field styling
- Custom cursor styling
- Touch-device cursor fallback

Important recent fix:

The custom cursor used to disappear or become hard to see on buttons. The hover state now keeps a visible accent dot with border/glow instead of becoming a transparent ring.

## 6. Public Pages

### Home

File: client/src/pages/Home.jsx

The homepage is a designed portfolio landing page with:

- Cinematic hero slides
- Stats
- Featured project cards
- Technology strip
- Now preview
- Latest writing preview

It consumes site settings, projects, and post data from API/fallback sources.

### Projects

File: client/src/pages/Projects.jsx

Shows project cards from the backend/fallback project data. Current live project count: 8.

### Blog

File: client/src/pages/Blog.jsx

Shows blog posts from /api/posts or /api/blog. Current live published post count: 13.

### Article

File: client/src/pages/Article.jsx

Renders a full article by slug.

### About

File: client/src/pages/About.jsx

Shows biography, research interests, education, links, and institutional profile data.

### Experience

File: client/src/pages/Experience.jsx

Shows timeline/experience entries. Current live count: 5.

### Now

File: client/src/pages/Now.jsx

Shows current building, reading, learning, listening, watching, and life sections.

### Contact

File: client/src/pages/Contact.jsx

Provides contact information and a contact form. The earlier broken import in this file was fixed.

## 7. Dashboard / Admin CMS

### Dashboard Shell

File: client/src/pages/Dashboard.jsx

The dashboard shell now uses the same visual language as the public portfolio. It contains:

- Sidebar
- Profile/status view
- Admin-only tabs
- Content area

### Sidebar

File: client/src/components/DashSidebar.jsx

Contains:

- Admin identity card
- Profile tab
- Posts tab
- Projects tab
- Awards tab
- Experience tab
- Light/dark toggle
- Sign out button

### Profile Panel

File: client/src/components/DashProfile.jsx

This was simplified and made robust. It now reads from AuthContext and shows:

- Account name
- Email
- Role
- Local CMS mode
- Admin login status
- Posting status
- Theme status

This replaced an older Firebase/Redux-heavy profile component that could crash or blank the dashboard after login.

### Blog Posts CMS

File: client/src/components/DashPosts.jsx

The posts dashboard now has a native editor with:

- Title
- Slug
- Category
- Status
- Tags
- Excerpt
- Content
- Create post
- Edit post
- Delete post
- List posts

The live API smoke check confirmed:

- Admin login works.
- Post create works.
- Post update works.
- Post delete works.

### Projects / Awards / Experience Managers

Files:

- client/src/components/DashProjects.jsx
- client/src/components/DashAwards.jsx
- client/src/components/DashExperiences.jsx

These still use older Flowbite-based table/modal patterns. They are present and wired into the dashboard, but the most robust recent work was focused on posts because posting was the explicit concern.

## 8. Backend Architecture

### Server Entry

File: server/index.js

The backend:

- Loads .env.local
- Sets Mongoose bufferCommands false
- Serves /static from server/public
- Parses JSON
- Configures CORS for the frontend
- Configures express-session
- Initializes Passport
- Registers API routers
- Starts on PORT, currently 5003
- Connects to MongoDB only if MONGO_URI exists and CONNECT_MONGO is not false

Current local mode:

CONNECT_MONGO=false, so MongoDB is skipped and fallback/runtime data is used.

### API Route Registration

Registered in server/index.js:

- /api/auth
- /api/blog
- /api/posts
- /api/site-settings
- /api/awards
- /api/experience
- /api/projects
- /api/contact

### Auth Routes

File: server/routes/auth.js

Endpoints:

- POST /api/auth/login
- POST /api/auth/register, currently disabled
- GET /api/auth/google, only works if Google OAuth is configured
- GET /api/auth/google/callback, only works if Google OAuth is configured

Local/demo mode:

When MongoDB is disconnected, login supports a demo admin account:

- brian@africau.edu / password123
- test@example.com / Test@123

This returns a signed JWT and an admin user object.

### Token Middleware

File: server/utils/verifyToken.js

Provides:

- verifyToken
- verifyAdmin

Admin routes require a Bearer token with isAdmin true.

### Blog Routes

File: server/routes/blog.js

Endpoints:

- GET /api/blog
- GET /api/blog/all, admin only
- GET /api/blog/:slug
- POST /api/blog, admin only
- PUT /api/blog/:id, admin only
- DELETE /api/blog/:id, admin only

Fallback/runtime mode:

When MongoDB is disconnected, reads come from runtimePosts and mutations update the runtimePosts array. This makes dashboard posting possible locally.

### Posts Alias Route

File: server/routes/posts.js

Provides a public posts alias used by the frontend. This fixed earlier /api/posts 404 errors.

### Projects Routes

File: server/routes/project.js

Endpoints:

- GET /api/projects
- GET /api/projects/:slug
- POST /api/projects, admin only
- PUT /api/projects/:id, admin only
- DELETE /api/projects/:id, admin only

Like blog posts, projects now support runtime create/edit/delete in local fallback mode.

### Site Settings Route

File: server/routes/siteSettings.js

Provides the main seeded site settings including:

- Hero slides
- Stats
- Now data
- About data
- Experience
- Publications
- Awards
- Social/contact/profile information
- Tech stack
- Skills/interests

This fixed earlier /api/site-settings 404 errors.

### Awards / Experience Routes

Files:

- server/routes/award.js
- server/routes/experience.js

Provide read and admin mutation endpoints for awards and experience.

### Contact Route

File: server/routes/contact.js

Provides:

- Public contact submission endpoint
- Admin-protected contact listing endpoint

## 9. Data Model Layer

Active model files:

- server/models/User.js
- server/models/Post.js
- server/models/projectModel.js
- server/models/experienceModel.js
- server/models/awardModel.js
- server/models/siteSettingsModel.js
- server/models/ContactMessage.js

Legacy/less-active model files still present:

- server/models/bookingsModel.js
- server/models/commentsModel.js
- server/models/faqModel.js
- server/models/feedbackModel.js

Some legacy files may still be useful for a future booking/comment/FAQ dashboard, but they are not central to the current active public portfolio flow.

## 10. Seed And Fallback Data

### Main fallback data

Files:

- client/src/data/fallbackPortfolioData.js
- server/data/fallbackPortfolioData.js

Current live data counts:

- Hero slides: 4
- Projects: 8
- Blog posts: 13
- Experience entries: 5
- Awards: 3
- Publications: 3

### Runtime store

File: server/data/runtimeStore.js

Provides in-memory local CMS behavior:

- runtimePosts
- runtimeProjects
- makePost
- makeProject

This is not permanent persistence. It lasts for the current backend process. When the backend restarts, runtime changes reset to fallback seed data unless MongoDB is enabled.

### Mongo seeding

File: server/seedData.js

A non-destructive MongoDB seeder exists. It upserts:

- Admin user
- Site settings
- Posts
- Projects
- Experience
- Awards

Earlier Mongo seeding was blocked by the remote Atlas DNS/network connection. The app still works in local fallback mode.

## 11. Environment Configuration

File: server/.env.local

Current local values include:

- MONGO_URI
- FRONTEND_URL=http://localhost:5176
- PORT=5003
- JWT_SECRET
- SERVER_URL=http://localhost:5003
- CONNECT_MONGO=false

Important risk:

This file contains secret-looking values and should not be committed publicly. It should be moved to a secure local-only environment file, and .gitignore should protect it.

## 12. Verification And Test Files

### Root verifier

File: verify_and_fix.js

Checks:

- Required folders
- Core files
- Tailwind wiring
- Vite proxy
- Backend route registration
- Mongo skip mode
- Seed script wiring
- E2E target URL

Status: passed.

### Server smoke test

File: server/scripts/smoke-test.js

Status: passed.

### Playwright tests

Files:

- tests/playwright.test.js
- tests/comprehensive.test.js

These verify the public pages load and contain expected text.

## 13. Current Health Check Results

Latest scan results:

- Project verifier: passed
- Server smoke test: passed
- Frontend production build: passed
- Client audit: 0 vulnerabilities
- Server audit: 0 vulnerabilities
- Root audit: 0 vulnerabilities
- Live site-settings API: passed
- Live projects API: passed
- Live posts API: passed
- Frontend dev server: running on 5176
- Backend server: running on 5003

Production build output:

- CSS: about 86.55 kB, gzip about 16.25 kB
- JS: about 720.76 kB, gzip about 217.84 kB

Build warning:

Vite warns that the main JS chunk is larger than 500 kB. This does not break the app. It means the next performance cleanup should lazy-load dashboard/editor/legacy code.

## 14. Repository Structure Scan

### Active app folders

- client/
- server/
- tests/
- docs/

### Generated/reference/archive material

The workspace contains many non-runtime files:

- files (22)/
- files (22).zip
- brian_lupao_FINAL/
- brian_lupao_FINAL.zip
- docx_contents/
- docx_extracted/
- unzipped_final/
- several .docx prompt/build documents
- old HTML mockups
- generated logs
- test-results/

These are useful as historical/reference material but should not all be part of a clean deployment repository.

## 15. Git / Workspace Status

The worktree is very dirty. It contains many modified and untracked files.

Important modified/active files include:

- client/src/App.jsx
- client/src/main.jsx
- client/src/index.css
- client/src/pages/Dashboard.jsx
- client/src/components/DashPosts.jsx
- client/src/components/DashProfile.jsx
- client/src/components/DashSidebar.jsx
- client/src/components/Nav.jsx
- client/src/components/ProtectedRoute.jsx
- server/index.js
- server/routes/auth.js
- server/routes/blog.js
- server/routes/project.js
- server/data/runtimeStore.js
- server/data/fallbackPortfolioData.js
- server/routes/siteSettings.js
- server/routes/posts.js
- verify_and_fix.js
- tests/

There are also many unrelated/generated files that should be reviewed before committing.

## 16. Known Issues And Risks

### 1. MongoDB is disabled locally

The app currently runs in fallback mode. This is good for local development and demos, but admin edits are temporary unless MongoDB is enabled.

### 2. Secrets in environment file

server/.env.local contains sensitive-looking values. It should not be committed.

### 3. Legacy frontend files remain

There are older components/pages still present, including:

- CreatePost.jsx
- UpdatePost.jsx
- Search.jsx
- PostPage.jsx
- Header.jsx
- Footer.jsx
- older dashboard/comment/user/profile components
- Firebase and React Quill based editor pieces

Some are not active in App.jsx. They increase bundle risk and maintenance cost.

### 4. Dashboard components are mixed maturity

Posts/profile/sidebar have been robustly modernized. Projects/awards/experiences still use older Flowbite modal/table patterns. They work structurally, but they should eventually be redesigned to match the new dashboard quality.

### 5. Bundle size

The app builds, but the JS bundle is still large. This should be optimized later by lazy-loading routes and dashboard modules.

### 6. Repo clutter

The repo contains many generated documents, extracted DOCX folders, archived app versions, old mockups, logs, and build artifacts. These should be moved to an archive outside the app repo or ignored.

## 17. Recommended Next Steps

### Priority 1 - Deployment safety

- Protect .env.local in .gitignore.
- Move real secrets out of tracked files.
- Decide whether local fallback mode or MongoDB mode is the target for deployment.
- If deploying with MongoDB, set CONNECT_MONGO=true and fix the Atlas connection.

### Priority 2 - Commit hygiene

- Separate active app changes from generated/reference clutter.
- Remove or archive old zip/docx/extracted folders outside the runtime repo.
- Commit the clean working application.

### Priority 3 - Dashboard polish

- Redesign DashProjects, DashAwards, and DashExperiences to match DashPosts.
- Add persistent Mongo-backed create/edit/delete verification.
- Add admin tests for login and post creation.

### Priority 4 - Performance

- Lazy-load routes with React.lazy.
- Lazy-load dashboard modules.
- Remove unused legacy dependencies if old editor/search/comment files are retired.
- Split vendor chunks in Vite if needed.

### Priority 5 - Docs

- Update README with current ports: frontend 5176, backend 5003.
- Document demo admin login.
- Document fallback mode vs MongoDB mode.
- Document deployment steps.

## 18. Final Current Status

The current active app is functional and robust enough for local demo/use:

- Public portfolio pages work.
- API content endpoints work.
- Admin login works.
- Dashboard renders.
- Blog posting works locally.
- Light/dark theme works.
- Cursor hover behavior is fixed.
- Build and verification pass.
- Security audits are clean.

The main remaining work is not basic functionality. It is cleanup, persistence hardening, deployment preparation, and reducing old/unused code.
