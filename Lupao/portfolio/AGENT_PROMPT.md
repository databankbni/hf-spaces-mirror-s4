# BRIAN LUPAO PORTFOLIO — AGENT PROMPT
# Paste this into your agent (Claude Code / Cursor / Copilot / Windsurf)
# ═══════════════════════════════════════════════════════════════════════

## CONTEXT

This is a running full-stack MERN portfolio for Brian Wabwile Lupao —
Computer Science student, Software Developer, Africa University, Mutare, Zimbabwe.
The project is already deployed and running. You are NOT rebuilding anything.
You are reading the existing codebase and filling in what is missing or broken.

---

## YOUR JOB

Read every file path listed below. For each one:
- If it EXISTS — read it, understand it, do not touch it unless specifically told
- If it is MISSING — create it using the exact spec below
- If it EXISTS but is BROKEN — fix only the broken part, leave everything else

---

## FILE PATHS TO READ FIRST

### Server
- server/index.js
- server/package.json
- server/models/usersModel.js
- server/models/postsModel.js
- server/models/projectsModel.js
- server/models/siteSettingsModel.js
- server/models/commentsModel.js
- server/models/bookingsModel.js
- server/models/feedbackModel.js
- server/models/faqModel.js
- server/utils/jwt.js
- server/utils/hashing.js
- server/middlewares/identification.js
- server/controllers/authController.js
- server/controllers/postsController.js
- server/controllers/projectsController.js
- server/controllers/siteSettingsController.js
- server/routers/authRouter.js
- server/routers/postsRouter.js
- server/routers/projectsRouter.js
- server/routers/siteSettingsRouter.js

### Client
- client/src/main.jsx
- client/src/App.jsx
- client/src/index.css
- client/src/api/axios.js
- client/src/api/localData.js
- client/src/context/AuthContext.jsx
- client/src/hooks/usePageTheme.js
- client/src/hooks/useReveal.js
- client/src/components/Cursor.jsx
- client/src/components/Navbar.jsx
- client/src/pages/Home.jsx
- client/src/pages/Blog.jsx
- client/src/pages/Article.jsx
- client/src/pages/Projects.jsx
- client/src/pages/About.jsx
- client/src/pages/Experience.jsx
- client/src/pages/Now.jsx
- client/src/pages/Contact.jsx
- client/src/pages/SignIn.jsx
- client/src/pages/SignUp.jsx
- client/src/pages/Dashboard.jsx
- client/src/pages/NotFound.jsx

### Dashboard managers (may be in client/src/dashboard/ or client/src/components/dashboard/)
- CommentsManager.jsx
- BookingsManager.jsx
- FeedbackTracker.jsx
- FaqsManager.jsx
- UsersManager.jsx
- PostsManager.jsx
- ProjectsManager.jsx
- SiteSettingsEditor.jsx

---

## AFTER READING — CHECK THESE THINGS

### 1. Are all 10 routers registered in server/index.js?
It must have ALL of these lines:
```
app.use('/api/auth',          authRouter)
app.use('/api/posts',         postsRouter)
app.use('/api/projects',      projectsRouter)
app.use('/api/site-settings', siteSettingsRouter)
app.use('/api/comment',       commentRouter)      // singular
app.use('/api/bookings',      bookingRouter)      // plural
app.use('/api/feedback',      feedbackRouter)     // plural
app.use('/api/faq',           faqRouter)          // singular
app.use('/api/user',          userRouter)         // singular
app.use('/api/chat',          chatRouter)
```
If any are missing, add them.

### 2. Are all 5 missing controllers written?
Check if these exist. If not, create them:
- server/controllers/commentController.js
- server/controllers/bookingController.js
- server/controllers/feedbackController.js
- server/controllers/faqController.js
- server/controllers/userController.js

### 3. Are all 5 missing routers written?
Check if these exist. If not, create them:
- server/routers/commentRouter.js
- server/routers/bookingRouter.js
- server/routers/feedbackRouter.js
- server/routers/faqRouter.js
- server/routers/userRouter.js
- server/routers/chatRouter.js (stub)

---

## EXACT ROUTES TO IMPLEMENT (if missing)

### /api/comment
```
GET    /api/comment                  identifier + requireAdmin
                                     ?status=pending|approved|all  ?page ?limit=20
                                     response: { comments, pagination }

POST   /api/comment                  identifier (any logged-in user)
                                     body: { post: ObjectId, content: String }
                                     status defaults to 'pending'
                                     response: { comment }

GET    /api/comment/post/:postId     PUBLIC — no auth
                                     approved only, sorted createdAt asc
                                     response: { comments }

PATCH  /api/comment/:id/approve      identifier + requireAdmin
                                     response: { comment }

DELETE /api/comment/:id              identifier + requireAdmin
                                     response: { message: 'Comment deleted' }
```

### /api/bookings
```
GET    /api/bookings                 identifier + requireAdmin
                                     ?status=pending|approved|declined|all
                                     sorted createdAt desc
                                     response: { bookings }

POST   /api/bookings                 PUBLIC — no auth (Contact page form)
                                     body: { name, email, description, date? }
                                     status defaults to 'pending'
                                     response: { booking }

PATCH  /api/bookings/:id/status      identifier + requireAdmin
                                     body: { status }
                                     response: { booking }

DELETE /api/bookings/:id             identifier + requireAdmin
                                     response: { message: 'Booking deleted' }
```

### /api/feedback
```
GET    /api/feedback                 identifier + requireAdmin
                                     ?status=open|in progress|resolved|all
                                     response: { feedback }

POST   /api/feedback                 identifier (logged-in user)
                                     body: { subject, type, message }
                                     status defaults to 'open'
                                     attaches user: req.user.id
                                     response: { feedback }

PATCH  /api/feedback/:id/status      identifier + requireAdmin
                                     body: { status }
                                     response: { feedback }

DELETE /api/feedback/:id             identifier + requireAdmin
                                     response: { message: 'Feedback deleted' }
```

### /api/faq
```
GET    /api/faq                      PUBLIC — no auth
                                     sorted by order asc
                                     response: { faqs }

POST   /api/faq                      identifier + requireAdmin
                                     body: { question, answer, category, order? }
                                     response: { faq }

PUT    /api/faq/:id                  identifier + requireAdmin
                                     body: any faq fields
                                     response: { faq }

DELETE /api/faq/:id                  identifier + requireAdmin
                                     response: { message: 'FAQ deleted' }
```

### /api/user
```
GET    /api/user                     identifier + requireAdmin
                                     NEVER return password field (.select('-password'))
                                     response: { users, pagination }

PUT    /api/user/me                  identifier (logged-in user)
                                     body: { email }
                                     response: { user }

PATCH  /api/user/:id/role            identifier + requireAdmin
                                     body: { role: 'admin'|'viewer' }
                                     response: { user }

DELETE /api/user/:id                 identifier + requireAdmin
                                     BLOCK if req.user.id === req.params.id
                                     response: { message: 'User deleted' }
```

### /api/chat (stub only)
```js
router.get('/messages', (req, res) => res.json({ success: true, messages: [] }));
```

---

## KNOWN BUGS TO FIX IF FOUND

1. **commentsModel field** — frontend uses `c.text` and `c.author`. If model uses `content` instead of `text`, rename it. Update the controller to match.

2. **Auth middleware dual token** — `identifier` must accept BOTH:
   - `req.cookies.Authorization` (httpOnly cookie)
   - `req.headers.authorization` Bearer token (split on space, take index 1)

3. **Auth response shape** — `authController.signin` must return exactly:
   ```json
   { "token": "eyJ...", "user": { "_id": "...", "email": "...", "role": "admin" } }
   ```
   Frontend stores `data.token` in `localStorage('bl_token')` and `data.user` in `localStorage('bl_user')`.

4. **Feedback status enum** — model must allow `'in progress'` with a space, not `'inprogress'`.

5. **CSS active class** — dashboard sidebar uses `.dbl.active` not `.dbl.on`.

6. **useReveal** — hook adds `.visible` class not `.vis`. CSS must be `.rv.visible { opacity:1 }`.

7. **usePageTheme** — sets `document.documentElement.setAttribute('data-page', page)`. CSS selectors must be `html[data-page="x"]` not `body[data-page="x"]`.

8. **Bookings first load** — `BookingsManager` initialises with `status = 'pending'` so the first API call is `GET /api/bookings?status=pending`. Make sure the controller handles this correctly and does not return all bookings when status is anything other than 'all'.

9. **SiteSettings PATCH vs PUT** — `SiteSettingsEditor` calls `api.put('/site-settings', { [section]: value })` where section is ONE key. The controller must merge that single key into the singleton, not replace the whole document.

---

## BRIAN'S REAL DATA (for seeding or populating defaults)

```
Name:       Brian Wabwile Lupao
Email:      lupaob@africau.edu
Phone:      +263 784 529 134
Location:   Mutare, Zimbabwe
GitHub:     github.com/brianlupao123
LinkedIn:   linkedin.com/in/brian-lupao-415647211
Reg No:     230423
Programme:  BSc Computer Science (Honours), Africa University, Year 3 of 4

Projects:
  - AcaNexus         → attachprobackend.vercel.app
                       FastAPI, SQLAlchemy, JavaScript, Docker, Railway, Groq AI
                       Academic attachment management platform
  - LecturePulse     → FastAPI, JavaScript, WebSocket
                       Real-time lecture engagement and attendance
  - AcaJournal       → FastAPI, SQLAlchemy, Python
                       Academic journal submission and publication
  - Student Feedback → studentsfeedback-api-production.up.railway.app
                       REST API with JWT auth, FastAPI, SQLite, Railway
  - MediVital + AI   → medivital-web.onrender.com
                       Healthcare web platform with medical AI assistant

Leadership:
  - Social Welfare Secretary, SRC, Africa University (Aug 2025 to present)
  - Member of Parliament, AUSP Student Governance (2025 to present)

Education:
  - BSc Computer Science (Honours), Africa University
    Aug 2023 to Jul 2027, Year 3 of 4, GPA 3.38
    Notable grades: Capstone Project A, Group Project A,
    Web App Dev A, Computer Architecture A, Discrete Math A
```

---

## RULES

- All server code is CommonJS (`require` / `module.exports`) — never ESM
- Use `next(err)` for all errors — never `res.status().json()` inside catch blocks
- Never return the password field from any user query
- Do not modify any existing working file unless fixing a specific named bug above
- Do not rename, restructure, or refactor — only add missing pieces
- After writing files, confirm what was created and what was skipped (already existed)
