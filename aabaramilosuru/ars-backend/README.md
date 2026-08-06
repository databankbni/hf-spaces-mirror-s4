---
title: ARS Nepal Backend
emoji: 🎬
colorFrom: blue
colorTo: purple
sdk: docker
app_port: 7860
---

# ARS Nepal — Aaba Ramilo Suru

> **Complete TikTok-clone short-video platform** — Full-stack mobile app (Flutter), REST API (Flask), admin panel (vanilla JS), production website (React), and cloud infrastructure (Supabase + Cloudflare R2).

## 📋 Table of Contents

- [Overview](#overview)
- [Project Map (A–Z)](#project-map-a-z)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Repo Structure](#repo-structure)
- [Backend (Flask)](#backend-flask)
- [Admin Panel](#admin-panel)
- [Mobile App (Flutter)](#mobile-app-flutter)
- [Production Website (React)](#production-website-react)
- [Cloud Backup (HF Spaces)](#cloud-backup-hf-spaces)
- [Infrastructure](#infrastructure)
- [Opencode / ECC Plugin](#opencode--ecc-plugin)
- [Skills & Documentation](#skills--documentation)
- [Video Upload Pipeline](#video-upload-pipeline)
- [Sound System](#sound-system)
- [API Endpoints](#api-endpoints)
- [Database Schema](#database-schema-supabase)
- [R2 Storage Structure](#r2-storage-structure)
- [Setup Instructions](#setup-instructions)
- [Deployment](#deployment)
- [Environment Variables](#environment-variables)
- [Visualization](#visualization)

---

## Overview

| Attribute | Value |
|-----------|-------|
| **Project** | ARS Nepal — Short-video social platform for Nepal |
| **Mobile** | Flutter (Dart) — iOS + Android |
| **Backend** | Python 3.11+ / Flask REST API |
| **Admin Panel** | Vanilla HTML/CSS/JS — SPA-style (18 pages) |
| **Production Site** | React 19 + Vite + Tailwind |
| **Database** | Supabase PostgreSQL |
| **Storage** | Cloudflare R2 (S3-compatible) |
| **Auth** | JWT (access + refresh tokens), Supabase Auth, OTP via SMTP |
| **Video** | FFmpeg HLS segmentation, 720p encode, parallel upload |
| **Audio** | Chromaprint fingerprinting, deduplication, sound library |
| **AI** | HuggingFace / OpenAI-compatible endpoint (DeepSeek) |
| **Deployment** | Hugging Face Spaces (Docker), Cloudflare Pages, Netlify, Vercel |
| **Dev Tools** | Everything Claude Code (ECC) plugin — 30 agents, 128 skills, 62 commands |

---

## Project Map (A–Z)

Every component of the project categorized:

### 🔧 Backend Core (6)
| Component | Description |
|-----------|-------------|
| **Flask App** (`backend/app.py`) | Entry point, blueprints, CORS, error handlers |
| **Config & Env** (`backend/config.py`) | Dev/prod/test configs, env validation, secrets management |
| **Data Models** (`backend/models/`) | User, Video, Sound, Settings, Analytics, Notification, Report |
| **Middleware** (`backend/middleware/`) | Auth middleware (JWT verify), role checker (super_admin/admin/moderator/user) |
| **Utils** (`backend/utils/`) | JWT helper, file validator, response formatters, R2 path helper, HuggingFace client, auth helper, temp cleaner |
| **Job Queue** (`backend/jobs/job_queue.py`) | Thread-based background job processor (video encoding, audio extraction, thumbnails, cleanup) |

### 📡 API Routes (18 modules)
| Module | Prefix | Endpoints | Status |
|--------|--------|-----------|--------|
| **Auth** | `/api/auth` | register, login, logout, forgot-password, reset-password, verify-email, verify-phone, refresh-token, social/google, social/apple, delete-account, check-username, check-email, me | ✅ 14 |
| **Users** | `/api/users` | get/update profile, avatar, cover, followers, following, videos, liked, saved, search, suggested, block/unblock, report | ✅ 18 |
| **Videos** | `/api/videos` | upload, get, update, delete, feed, following, trending, hashtag, sound, nearby, recommended, search, report, download | ✅ 14 |
| **Comments** | `/api/videos/:id/comments` | list, create, delete, edit, like, unlike, reply, report, pin, unpin | ✅ 11 |
| **Feed** | `/api/feed` | for-you, following, trending | ✅ 3 |
| **Hashtags** | `/api/hashtags` | trending, details, videos, search, follow, unfollow, following | ✅ 7 |
| **Sounds** | `/api/sounds` | trending, details, videos, search, favorite, unfavorite, favorites | ✅ 7 |
| **Live Stream** | `/api/live` | start, end, active, details, join, leave, gift, viewers, messages, ban | ✅ 11 |
| **Notifications** | `/api/notifications` | list, read, read-all, unread-count, delete, settings get/put | ✅ 7 |
| **Messaging** | `/api/messages` | conversations, messages, send, delete, read, media, unread-count | ✅ 8 |
| **Coins & Gifts** | `/api/coins`, `/api/gifts` | balance, packages, purchase, send, send-live, sent, received, available | ✅ 8 |
| **Withdrawals** | `/api/withdrawals` | request, history, status, cancel, min-amount, rate | ✅ 6 |
| **Search** | `/api/search` | all, users, videos, hashtags, sounds, recent, clear, trending | ✅ 8 |
| **Discover** | `/api/discover` | discover, trending, featured, creators, category, nearby | ✅ 6 |
| **Settings** | `/api/settings` | get, privacy, notifications, content, password, email, phone, 2FA, login-history, sessions, download-data | ✅ 13 |
| **AI** | `/api/ai` | chat, inference, content suggestions | ✅ 3 |
| **Uploads** | `/api/uploads` | chunked upload, session management, status | ✅ 5 |
| **Admin** | `/api/admin/*` | auth, dashboard, users, videos, reports, analytics, settings, notifications, sounds, coins, gifts, ads, livestreams, hashtags, withdrawals, logs, security, admins | ✅ 30+ |

**Total: ~170+ API endpoints**

### 🛠️ Services (10)
| Service | Files | Description |
|---------|-------|-------------|
| **R2 Storage** | `r2_service.py` | Cloudflare R2 upload, download, delete, CDN URLs, presigned URLs |
| **Video Processor** | `video_processor_service.py`, `video_processor.py` | FFmpeg thumbnail gen, duration, resolution, validation |
| **Image Processor** | `image_processor_service.py`, `image_processor.py` | Pillow resize, compress, crop for avatars/covers/thumbnails |
| **HLS Encoder** | `hls_encoder_service.py` | Adaptive bitrate HLS streaming, m3u8 playlists |
| **Chunked Upload** | `chunk_reassembly_service.py`, `upload_session_manager.py` | Resumable chunked upload with integrity checks |
| **Cache** | `cache_service.py` | Redis/in-memory caching for frequent queries |
| **Sound Extraction** | `sound_extraction_service.py` | Audio extraction from video, deduplication |
| **Cleanup** | `cleanup_service.py`, `storage_monitor.py` | Temp file cleanup, orphaned upload cleanup |
| **OTP** | `otp_service.py` | Email OTP generation, verification, rate limiting |
| **Fingerprint** | `fingerprint_service.py` | Device fingerprinting for fraud detection |

### 🖥️ Admin Panel (18 pages)
| Page | Features |
|------|----------|
| **Dashboard** | Stats cards, Chart.js charts, recent activity, growth metrics, revenue |
| **Users** | CRUD, search/filter, role assignment, ban/unban, export CSV |
| **Videos** | Grid view, moderation, approve/reject, featured/trending, bulk actions |
| **Reports** | Tabbed (pending/resolved/dismissed), resolution actions |
| **Notifications** | Push composer, send to all/selected, history, templates |
| **Analytics** | User growth, video metrics, revenue, retention, CSV export |
| **Settings** | Platform config, maintenance mode, app version, feature flags |
| **Moderation** | Queue, banned words, auto-moderation rules |
| **Admins** | Admin CRUD, roles (super_admin/admin/moderator), audit log |
| **Ads** | Ad CRUD, placements, targeting, impression/click analytics |
| **Coins** | Coin packages, transactions, revenue, balances |
| **Gifts** | Gift catalog CRUD, pricing, categories, stats |
| **Hashtags** | Trending control, moderation, usage analytics |
| **Livestreams** | Active streams, history, moderation controls |
| **Security** | Login attempts, IP blocking, 2FA, audit trail |
| **Logs** | System logs, error logs, API logs, filtering |
| **Sounds** | Sound library, upload, approve/feature/remove, usage stats |
| **Withdrawals** | Creator payouts, approve/reject, history, settings |

**Shared UI:** Sidebar, topbar, modal system, toast notifications, API client, auth module, config.

### 📱 Mobile App (Flutter) — 13 screens
| Screen | Features |
|--------|----------|
| **Splash / Onboarding** | Logo animation, onboarding carousel, auth CTA |
| **Auth** | Login, register, OTP verify, forgot password, Google/Apple sign-in |
| **Feed** | TikTok-style vertical swipe, For You / Following tabs, infinite scroll |
| **Video Detail** | Full-screen HLS player, like/save/share/comment, user & sound info |
| **Profile** | Video grid, liked/saved videos, edit profile, followers/following |
| **Camera / Upload** | Record, import, trim, sound select, caption, hashtags, post |
| **Discover** | Trending videos, hashtag grid, sound library, recommended users |
| **Comments** | Bottom sheet, threaded replies, like/unlike, pin, report |
| **Notifications** | Activity feed: likes, comments, follows, mentions, gifts |
| **Settings** | Privacy, notifications, content prefs, account, language |
| **Chat / Inbox** | Direct messaging, conversations, real-time, media |
| **Coins** | Shop, packages purchase, transaction history, gift store |
| **Admin Panel (Mobile)** | On-the-go moderation dashboard |

**Mobile Services:**
- `ApiService` — Dio singleton with JWT interceptor + auto-refresh
- `FeedCacheService`, `ProfileCacheService` — Offline-first caching
- `PreloaderService` — Background auth + feed preload
- `WakeLockService` — Keep screen on during video playback

**Mobile Models:** UserModel, VideoModel, CommentModel, SoundModel, NotificationModel.

**Key Packages:** Dio, cached_network_image, video_player, video_compress, camera, image_picker, get, flutter_svg, shimmer, google_sign_in, fl_chart, permission_handler.

### 🌐 Production Website (React)
| Component | Description |
|-----------|-------------|
| **Home Page** | Landing page with hero, features, testimonials, CTA |
| **Products Page** | Product showcase / pricing |
| **Shared Components** | Navbar, Footer, DaysCounter |
| **Deployment Config** | Cloudflare Workers (wrangler.toml), Netlify, Vercel |

**Stack:** React 19.2, Vite 7, Tailwind 4, TypeScript, react-router-dom, lucide-react icons.

### ☁️ Cloud Backup (HF Spaces)

The backend is deployed directly to Hugging Face Spaces via Docker (see `backend/Dockerfile`).

### 🏗️ Infrastructure
| Service | Usage |
|---------|-------|
| **Supabase** | PostgreSQL database + Auth (email/password, social login, JWT) |
| **Cloudflare R2** | S3-compatible object storage for videos, images, sounds |
| **CDN** | Cloudflare CDN for media delivery and caching |
| **Hugging Face Spaces** | AI model inference + Docker deployment |
| **Redis (Upstash)** | In-memory caching + rate limiting (optional) |
| **SMTP / Email** | Gmail SMTP for OTP and password reset emails |

### 🤖 Opencode / ECC Plugin
| Component | Description |
|-----------|-------------|
| **ECC Plugin** | Everything Claude Code — 30 specialized AI agents, 128 skills, 62 commands |
| **Agents** | planner, architect, code-reviewer, tdd-guide, security-reviewer, build-error-resolver, e2e-runner, and 23 more |
| **Skills** | coding-standards, frontend-patterns, backend-patterns, security-review, tdd-workflow, api-design, e2e-testing, frontend-slides, verification-loop, eval-harness, strategic-compact |
| **Commands** | plan, tdd, code-review, security, build-fix, e2e, orchestrate, learn, checkpoint, evolve, promote, quality-gate, and more |
| **Tools** | format-code, lint-check, security-audit, check-coverage, run-tests, git-summary |

### 📚 Skills & Documentation
| Resource | Contents |
|----------|----------|
| `README.md` | This file — full project overview |
| `docs/backend.md` | Backend architecture and directory structure |
| `docs/architecture_review_improvements.md` | Security audit and scalability recommendations |
| `admin/docs/` | Admin docs: API_ENDPOINTS, CURRENT_STATUS, README, SETUP, SUPABASE_INTEGRATION, USER_APP_API |
| `CONTRIBUTING.md` | Contribution guide (for ECC plugin) |
| `AGENTS.md` | ECC agent reference card |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         MOBILE APP (Flutter / Dart)                          │
│                                                                              │
│  ┌──────────┐  ┌─────────┐  ┌────────────┐  ┌──────────┐  ┌─────────────┐  │
│  │ Splash   │  │  Auth   │  │  Feed      │  │  Upload  │  │  Profile    │  │
│  │ Onboard  │  │ Login   │  │  For You   │  │  Camera  │  │  Videos     │  │
│  └──────────┘  │ OTP     │  │  Following │  │  Sounds  │  │  Followers  │  │
│                └─────────┘  │  Trending  │  │  Hashtag │  │  Saved      │  │
│                              └────────────┘  └──────────┘  └─────────────┘  │
│                                                                              │
│  ┌──────────┐  ┌─────────┐  ┌────────────┐  ┌──────────┐  ┌─────────────┐  │
│  │  Video   │  │Comments │  │  Discover  │  │  Coins   │  │  Settings   │  │
│  │  Player  │  │ Replies │  │  Explore   │  │  Gifts   │  │  Privacy    │  │
│  └──────────┘  └─────────┘  └────────────┘  └──────────┘  └─────────────┘  │
│                                                                              │
│  ┌──────────┐  ┌──────────────┐  ┌────────────────────────────────────────┐ │
│  │  Chat /  │  │ Notifications│  │  Shared Services: API (Dio), Cache,    │ │
│  │  Inbox   │  │  Activity    │  │  Preloader, WakeLock, Audio Player    │ │
│  └──────────┘  └──────────────┘  └────────────────────────────────────────┘ │
└─────────────────────────────────────┬────────────────────────────────────────┘
                                       │ HTTPS (Dio) — JWT Auth
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         BACKEND (Python / Flask 3.0)                         │
│                                                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │                        MIDDLEWARE LAYER                               │   │
│  │   Auth Middleware (JWT verify)  ·  Role Checker (RBAC)               │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │                         ROUTES LAYER (18 modules)                     │   │
│  │                                                                        │   │
│  │ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐      │   │
│  │ │ Auth │ │Users │ │Videos│ │Comments│ │Feed  │ │Hashtag│ │Sounds│      │   │
│  │ └──────┘ └──────┘ └──────┘ └──────┘ └──────┘ └──────┘ └──────┘      │   │
│  │ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐      │   │
│  │ │ Live │ │ Notif│ │ Msgs │ │ Coins│ │ W/D  │ │Search│ │Discover│    │   │
│  │ └──────┘ └──────┘ └──────┘ └──────┘ └──────┘ └──────┘ └──────┘      │   │
│  │ ┌──────┐ ┌──────┐ ┌──────┐                                           │   │
│  │ │Settngs│ │  AI  │ │Upload│                                           │   │
│  │ └──────┘ └──────┘ └──────┘                                           │   │
│  │ ┌─────────────────────────────────────────────────────────────────┐  │   │
│  │ │                    ADMIN ROUTES (19 sub-modules)                │  │   │
│  │ │ Dashboard · Users · Videos · Reports · Notifications · Sounds  │  │   │
│  │ │ Analytics · Coins · Gifts · Ads · Livestreams · Hashtags       │  │   │
│  │ │ Withdrawals · Admins · Settings · Security · Logs · Appeals    │  │   │
│  │ └─────────────────────────────────────────────────────────────────┘  │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │                        SERVICE LAYER (10 services)                   │   │
│  │                                                                        │   │
│  │  R2 Storage · Video Processor · Image Processor · HLS Encoder         │   │
│  │  Chunked Upload · Cache · Sound Extraction · Cleanup · OTP · Fingerpr.│   │
│  └──────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │                    BACKGROUND JOBS (Thread Queue)                     │   │
│  │  Job A: HLS remux/encode → parallel upload → PLAYABLE               │   │
│  │  Job B: audio extract → fingerprint → dedup → COMPLETED             │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
└──────────┬──────────────────────────────────┬──────────────────────┬─────────┘
           │                                  │                      │
           ▼                                  ▼                      ▼
┌─────────────────────┐  ┌──────────────────────────┐  ┌──────────────────────┐
│   Supabase (Postgres)│  │ Cloudflare R2 (S3 Storage)│  │   CDN (R2 Public)    │
│                      │  │                          │  │                      │
│  users · videos      │  │  original.mp4            │  │  HLS Segments        │
│  sounds · admins     │  │  HLS segments            │  │  Thumbnails          │
│  settings · reports  │  │  audio (MP3)             │  │  Avatars             │
│  notifications       │  │  images (avatars/covers)  │  │  Covers              │
│  analytics · coins   │  │  Lottie animations       │  │  Sound files         │
└─────────────────────┘  └──────────────────────────┘  └──────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                  ADMIN PANEL (Vanilla HTML/CSS/JS)                           │
│                                                                              │
│  SPA-style · 18 pages · Shared sidebar, topbar, modal, toast system         │
│  Served as static files by the same Flask server                             │
│                                                                              │
│  ┌─────────┐┌─────────┐┌─────────┐┌─────────┐┌─────────┐┌─────────┐       │
│  │Dashboard││  Users  ││ Videos  ││ Reports ││  Notif  ││Analytics│       │
│  └─────────┘└─────────┘└─────────┘└─────────┘└─────────┘└─────────┘       │
│  ┌─────────┐┌─────────┐┌─────────┐┌─────────┐┌─────────┐┌─────────┐       │
│  │Settings ││Moderate ││ Admins  ││  Ads    ││  Coins  ││  Gifts  │       │
│  └─────────┘└─────────┘└─────────┘└─────────┘└─────────┘└─────────┘       │
│  ┌─────────┐┌─────────┐┌─────────┐┌─────────┐┌─────────┐┌─────────┐       │
│  │Hashtags ││Livestrm││Security ││  Logs   ││  Sounds ││W/drawals│       │
│  └─────────┘└─────────┘└─────────┘└─────────┘└─────────┘└─────────┘       │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| **Mobile** | Flutter 3.x (Dart), Dio HTTP, SharedPreferences, HLS player, GetX state management |
| **Backend** | Python 3.11+, Flask 3.0, Flask-CORS, Flask-JWT-Extended, Gunicorn |
| **Database** | Supabase PostgreSQL (two clients: anon + service role) |
| **Storage** | Cloudflare R2 (S3-compatible) with public CDN |
| **Video** | FFmpeg (HLS segmentation, remux, encode), ffprobe |
| **Audio** | FFmpeg (extraction), Chromaprint/fpcalc (fingerprinting) |
| **Auth** | JWT (access + refresh tokens), bcrypt, OTP via SMTP, Google Sign-In |
| **Admin** | Vanilla HTML/CSS/JS, Chart.js, Fetch API, SPA-style routing |
| **Production Site** | React 19.2, Vite 7, Tailwind 4, TypeScript, react-router-dom |
| **Deployment** | Hugging Face Spaces (Docker), Cloudflare Pages, Netlify, Vercel |
| **AI (optional)** | OpenAI-compatible endpoint (DeepSeek through agentrouter.org) |

---

## Repo Structure

```
/
├── README.md                    ← You are here
├── .env.example                 ← Environment variable template
├── AGENTS.md                    ← ECC agent reference
├── CONTRIBUTING.md              ← Contribution guide
├── setup.sh                     ← Quick setup verification script
├── run.sh                       ← Backend runner
│
├── backend/                     ← Flask REST API server
│   ├── app.py                   ← Entry point, blueprint registration
│   ├── config.py                ← App configuration (dev/prod/test)
│   ├── Dockerfile               ← Container for HF Spaces
│   ├── requirements.txt         ← Python dependencies
│   ├── config/                  ← Supabase DB init, admin auth, env validation
│   ├── routes/                  ← API endpoints
│   │   ├── admin/ (19 files)    ← Admin panel API
│   │   └── user/  (9 files)     ← Mobile app API
│   ├── services/   (10)         ← Business logic services
│   ├── utils/      (10)         ← Pure utility functions
│   ├── models/     (6)          ← Data models
│   ├── middleware/  (2)         ← Auth & role check
│   ├── jobs/       (1)          ← Background job queue
│   └── migrations/  (3)         ← DB schema migrations
│
├── admin/                       ← Admin panel (vanilla HTML/CSS/JS)
│   ├── index.html               ← Login page
│   ├── index.js                 ← App entry script
│   ├── index.css                ← Global styles
│   ├── video_detail.html        ← Video detail page
│   ├── user_detail.html         ← User detail page
│   ├── pages/ (18 directories)  ← Admin pages (each with .html, .js, .css)
│   ├── shared/                  ← Shared components (sidebar, modal, api client)
│   ├── assets/                  ← Images, icons
│   └── docs/                    ← Documentation
│
├── mobile/                      ← Flutter mobile app
│   ├── pubspec.yaml             ← Dart dependencies
│   ├── analysis_options.yaml    ← Dart analysis config
│   ├── env.example.json         ← Environment template
│   ├── lib/
│   │   ├── main.dart            ← App entry point
│   │   ├── config/              ← App config, constants
│   │   ├── models/ (5)          ← Data models
│   │   ├── services/            ← API layer, cache, media
│   │   │   └── api/ (6)         ← Typed API clients
│   │   ├── presentation/ (13)   ← Screens & widgets
│   │   ├── routes/              ← Navigation/routing
│   │   ├── theme/               ← Light/dark theme
│   │   └── widgets/             ← Reusable components
│   ├── android/                 ← Android platform config
│   └── ios/                     ← iOS platform config
│
├── production/                  ← React production website
│   ├── package.json             ← Node dependencies
│   ├── vite.config.ts           ← Vite bundler config
│   ├── tsconfig.json            ← TypeScript config
│   ├── wrangler.toml            ← Cloudflare Workers config
│   ├── netlify.toml             ← Netlify deployment config
│   ├── vercel.json              ← Vercel deployment config
│   ├── src/
│   │   ├── main.tsx             ← Entry point
│   │   ├── App.tsx              ← Root component
│   │   ├── index.css            ← Tailwind styles
│   │   ├── pages/               ← Home, Products
│   │   └── components/          ← Navbar, Footer, DaysCounter
│   └── public/                  ← Static assets, sitemap, robots.txt
│
│
├── .opencode/                   ← OpenCode / ECC plugin config
│   ├── opencode.json            ← Plugin config (commands, agents)
│   ├── index.ts                 ← Plugin entry point
│   ├── tsconfig.json
│   ├── package.json
│   ├── plugins/                 ← ECC hooks
│   └── tools/ (6)              ← TypeScript tools
│
├── skills/ (11)                 ← Development skill modules
│   ├── api-design/
│   ├── backend-patterns/
│   ├── coding-standards/
│   ├── e2e-testing/
│   ├── eval-harness/
│   ├── frontend-patterns/
│   ├── frontend-slides/
│   ├── security-review/
│   ├── strategic-compact/
│   ├── tdd-workflow/
│   └── verification-loop/
│
├── docs/                        ← Architecture documentation
│   ├── backend.md               ← Backend deep-dive
│   └── architecture_review_improvements.md  ← Security audit
│
├── graphify-out/                ← Architecture visualization
│   ├── ars-nepal-full.json      ← 91 nodes, 120 edges (JSON)
│   └── ars-nepal-full-graph.html ← Interactive circular graph (D3.js)
│
└── .kiro/                       ← Kiro project specs
```

---

## Backend (Flask)

The backend is a **Flask 3.0 REST API** organized in layers:

### Routes — User/Mobile API (`/api/...`)

| File | Key Endpoints |
|------|--------------|
| `auth.py` | register, login, logout, OTP, social auth, password reset |
| `profile.py` | get/update profile, followers, following, blocked users |
| `videos.py` | CRUD, like, save, share, view, report, download |
| `comments.py` | CRUD, replies, like, report, pin |
| `feed.py` | for-you, following, trending, recommended |
| `search.py` | all, users, videos, hashtags, sounds, trending |
| `discover.py` | trending, featured, creators, category, nearby |
| `notifications.py` | list, read, settings, unread count |
| `uploads.py` | chunked upload to R2, session management |

### Routes — Admin API (`/api/admin/...`)

| File | Endpoints |
|------|-----------|
| `auth.py` | POST login/logout, GET verify, PUT change-password |
| `dashboard.py` | GET stats, charts, recent activity |
| `users.py` | CRUD, ban/unban, verify, bulk operations |
| `videos.py` | CRUD, approve/reject, featured, trending |
| `reports.py` | list, resolve, stats, appeals management |
| `notifications.py` | send, templates, history |
| `analytics.py` | platform analytics, demographics |
| `settings.py` | app config, banned words, maintenance |
| `sounds.py` | sound library management |
| `coins.py` | coin packages, transactions |
| `gifts.py` | gift catalog management |
| `ads.py` | ad campaigns, placements |
| `livestreams.py` | stream monitoring, moderation |
| `hashtags.py` | trending, moderation |
| `withdrawals.py` | approve/reject payouts |
| `logs.py` | admin action logs |
| `security.py` | IP blocking, login attempts |

### Services vs Utils

```
SERVICES (stateful, external connections)    UTILS (pure functions, no state)
─────────────────────────────                ─────────────────────────────
R2StorageService                              R2PathHelper (path generation)
VideoProcessorService                         VideoProcessor (FFmpeg wrapper)
ImageProcessorService                         ImageProcessor (Pillow wrapper)
HLSEncoderService                             JwtHelper (encode/decode)
ChunkReassemblyService                        FileValidator (size/type)
UploadSessionManager                          ResponseFormatter
CacheService (Redis/in-memory)                HuggingFace API client
SoundExtractionService                        AuthHelper (token helper)
CleanupService                                TempCleaner
OTPService                                    Formatters
FingerprintService                            StorageMonitor
```

### Background Jobs

| Job | Type Key | Purpose |
|-----|----------|---------|
| **Job A** | `video_fast_process` | HLS conversion → parallel upload → status="ready" |
| **Job B** | `video_audio_process` | Audio extraction → fingerprint → dedup → status="completed" |
| Legacy | `video_process_full` | Combined A+B (deprecated) |
| Thumbnail | `thumbnail_generate` | Generate thumbnails |
| Notification | `notification` | Send push notifications |
| Cleanup | `cleanup` | Remove temp files |
| Analytics | `analytics` | Update counters |

### Data Flow

```
Mobile App ──→ /api/user/* ──→ Middleware ──→ Service Layer ──→ Supabase (data)
                                                           ──→ R2 (files)

Admin Panel ──→ /api/admin/* ──→ Admin Auth ──→ Service Layer ──→ Supabase
                                                              ──→ R2
```

No frontend ever touches Supabase or R2 directly — all routing through the backend.

---

## Admin Panel

**Architecture:** Static SPA served by Flask at `/`. Vanilla HTML/CSS/JS with shared component system.

### Pages (18)

| Page | Description |
|------|-------------|
| **Dashboard** | Stats cards, Chart.js charts, growth metrics, revenue overview |
| **Users** | User management CRUD, search/filter, role assignment, ban/unban |
| **Videos** | Video moderation grid, approve/reject, featured/trending |
| **Reports** | Moderation reports, tabbed interface, resolution actions |
| **Notifications** | Push notification composer, send to all/selected, templates |
| **Analytics** | Platform analytics, demographics, CSV export |
| **Settings** | App configuration, maintenance mode, version control |
| **Moderation** | Content queue, banned words, auto-moderation rules |
| **Admins** | Admin user CRUD, role management (super_admin/admin/moderator) |
| **Ads** | Ad management, placements, targeting, analytics |
| **Coins** | Coin package management, transactions, revenue |
| **Gifts** | Gift catalog CRUD, pricing, categories, stats |
| **Hashtags** | Hashtag management, trending control, usage analytics |
| **Livestreams** | Live stream monitoring, history, moderation |
| **Security** | Login attempts, IP blocking, audit trail |
| **Logs** | System/error/API logs with filtering |
| **Sounds** | Sound library management, upload, feature/remove |
| **Withdrawals** | Creator payout requests, approve/reject, history |

### Shared Components

| Component | Description |
|-----------|-------------|
| **Sidebar** | Navigation with active state, collapsible sections, mini mode |
| **Topbar** | User info, notifications bell, theme toggle, search |
| **Modal System** | Reusable modal with configurable size, actions, animation |
| **Toast Notifications** | Success/error/info/warning toasts with auto-dismiss |
| **API Client** | Axios/Fetch wrapper with auth headers, error handling |
| **Auth Module** | Login/logout, token refresh, session management |

---

## Mobile App (Flutter)

### Architecture Pattern

```
Screen (StatefulWidget)
  ├── Widgets (presentation components)
  ├── Services (API calls via Dio)
  │   ├── ApiService (singleton, JWT interceptor)
  │   └── Domain-specific APIs (AuthApi, VideoApi, UserApi...)
  └── Models (data classes with fromJson/toJson)
```

### Screen Details

| Screen | Widgets | API Calls |
|--------|---------|-----------|
| **Splash** | AppLogo, AnimatedBackground | `GET /auth/me`, `GET /feed` |
| **Auth** | AuthTabButton, AuthInputField, OTPInput | `POST /auth/send-otp`, `POST /auth/verify-otp`, `POST /auth/login` |
| **Feed** | VideoListItem, SwipeGestureDetector | `GET /feed/for-you`, `GET /feed/following`, `GET /feed/trending` |
| **Video Detail** | FullScreenPlayer, ActionOverlay, SoundInfo | `GET /videos/:id`, `POST /videos/:id/like`, `POST /videos/:id/share` |
| **Profile** | ProfileHeader, VideoGrid, StatsCounter | `GET /users/:id`, `GET /users/:id/videos` |
| **Upload** | CameraPreview, TrimSlider, SoundSelector | `POST /uploads/video`, `POST /videos` |
| **Discover** | TrendingCard, HashtagChip, CreatorRow | `GET /discover` |
| **Comments** | CommentTile, ReplyThread, BottomSheet | `GET /videos/:id/comments`, `POST /comments` |
| **Notifications** | NotificationTile, ActivityGroup | `GET /notifications`, `PUT /notifications/:id/read` |
| **Settings** | SettingsTile, ThemeToggle, LanguagePicker | `GET /settings`, `PUT /settings/*` |
| **Chat** | ConversationList, ChatBubble, TypingIndicator | `GET /messages/conversations`, `POST /messages/:id` |
| **Coins** | CoinBalance, PackageCard, GiftGrid | `GET /coins/balance`, `POST /coins/purchase` |

---

## Production Website (React)

**Stack:** React 19.2 + Vite 7 + Tailwind 4 + TypeScript + react-router-dom.

| Page | Route | Description |
|------|-------|-------------|
| Home | `/` | Hero section, features grid, testimonials, stats counter, CTA |
| Products | `/products` | Product cards, pricing tiers, feature comparisons |
| Shared | — | Navbar (responsive), Footer, DaysCounter (animated) |

**Deployment:** Cloudflare Pages (primary), Netlify, Vercel — all configured.

---

## Cloud Backup (HF Spaces)

The backend is deployed directly to Hugging Face Spaces via Docker using `backend/Dockerfile`.

Deployed at: `https://aabaramilosuru-ars-nepal.hf.space`

---

## Opencode / ECC Plugin

The project uses **Everything Claude Code (ECC) v1.9.0** — a production AI coding plugin with:

### Agents (30)
planner, architect, code-reviewer, tdd-guide, security-reviewer, build-error-resolver, e2e-runner, refactor-cleaner, doc-updater, docs-lookup, cpp-reviewer, cpp-build-resolver, go-reviewer, go-build-resolver, kotlin-reviewer, kotlin-build-resolver, database-reviewer, python-reviewer, java-reviewer, java-build-resolver, chief-of-staff, loop-operator, harness-optimizer, rust-reviewer, rust-build-resolver, pytorch-build-resolver, typescript-reviewer, and more.

### Skills (11 loaded)
`api-design`, `backend-patterns`, `coding-standards`, `e2e-testing`, `eval-harness`, `frontend-patterns`, `frontend-slides`, `security-review`, `strategic-compact`, `tdd-workflow`, `verification-loop`

### Commands (20+)
`/plan`, `/tdd`, `/code-review`, `/security`, `/build-fix`, `/e2e`, `/orchestrate`, `/learn`, `/checkpoint`, `/verify`, `/eval`, `/update-docs`, `/update-codemaps`, `/test-coverage`, `/skill-create`, `/evolve`, `/promote`, `/projects`, and more.

### Tools (6)
`format-code`, `lint-check`, `security-audit`, `check-coverage`, `run-tests`, `git-summary`

---

## Video Upload Pipeline

```
MOBILE                          BACKEND                              STORAGE
──────                          ───────                              ───────
1. Record video
2. Compress to 720p
3. Generate thumbnail
4. POST /api/videos/upload
   (multipart: video + thumb)
                                5. Save original.mp4 to R2  ──────► R2: users/.../original.mp4
                                6. Save thumbnail to R2     ──────► R2: users/.../thumbnail.jpg
                                7. Insert video row (status="uploaded")
                                8. Enqueue Job A (fast process)
                                9. Return video_id to mobile

                                ═══ JOB A (fast path, <5s) ═══
                                10. Download original from R2
                                11. Probe video (codec check)
                                12. Try remux (-c copy) → HLS
                                    └─ Fallback: encode 720p veryfast
                                13. Upload HLS segments (8 threads) ─► R2: .../hls/playlist.m3u8
                                14. Update DB: status="ready"
                                15. Enqueue Job B

                                ═══ JOB B (background) ═══
                                16. Download original from R2
                                17. Extract audio → MP3 128kbps
                                18. Generate Chromaprint fingerprint
                                19. Query DB for existing match
                                    ├─ Match found → reuse sound_id, increment used_count
                                    └─ No match → upload audio to R2, create new sound record
                                20. Update DB: sound_id, status="completed"

PLAYBACK (mobile):
  • Show thumbnail immediately
  • Stream HLS via playlist.m3u8
  • Display sound info once Job B completes
```

---

## Sound System

The sound pipeline enables TikTok-style sound reuse and discovery:

1. **Extraction** — `SoundExtractionService` uses FFmpeg to pull audio as MP3 at 128kbps. Handles videos with no audio stream gracefully.

2. **Fingerprinting** — `FingerprintService` runs `fpcalc` (Chromaprint) to generate an acoustic fingerprint. Falls back to SHA-256 file hash if fpcalc is unavailable.

3. **Deduplication** — The fingerprint is queried against the `sounds` table. If a match exists, the existing `sound_id` is reused and `used_count` is incremented. Otherwise a new sound record is created.

4. **Sound Picker** — Mobile users can browse trending/search sounds and create videos using an existing sound.

---

## API Endpoints

Full documentation: `admin/docs/API_ENDPOINTS.md` (170+ endpoints documented with method, auth, body/params).

### Key Endpoints Summary

| Module | # Endpoints | Notable |
|--------|-------------|---------|
| Auth | 14 | register, login, OTP, social, password reset |
| Users | 18 | profile, followers, videos, block/report |
| Videos | 14 | upload, feed, trending, hashtag, nearby |
| Comments | 11 | CRUD, replies, like, pin |
| Feed | 3 | for-you, following, trending |
| Hashtags | 7 | trending, follow, search |
| Sounds | 7 | trending, favorite, search |
| Live | 11 | start/end, join/leave, gift, ban |
| Notifications | 7 | list, read, settings |
| Messages | 8 | conversations, send, media |
| Coins/Gifts | 8 | balance, purchase, send |
| Withdrawals | 6 | request, history, cancel |
| Search | 8 | all, users, videos, hashtags, sounds |
| Discover | 6 | trending, featured, creators |
| Settings | 13 | privacy, 2FA, sessions, download |
| AI | 3 | chat, inference |
| Uploads | 5 | chunked upload, status |
| Admin | 30+ | Users, videos, reports, analytics, ads, etc. |

**Response Format:**
```json
{
  "success": true,
  "data": {},
  "message": "Success",
  "pagination": {
    "page": 1,
    "limit": 20,
    "total": 100,
    "has_more": true
  }
}
```

**Auth Headers:**
```json
{
  "Authorization": "Bearer {access_token}",
  "Content-Type": "application/json",
  "X-Device-ID": "device_uuid",
  "X-App-Version": "1.0.0",
  "X-Platform": "ios/android"
}
```

---

## Database Schema (Supabase)

### `users`
| Column | Type | Description |
|--------|------|-------------|
| `id` | UUID (PK) | User identifier |
| `email` | text UNIQUE | User email |
| `username` | text UNIQUE | Unique handle |
| `display_name` | text | Display name |
| `password_hash` | text | bcrypt hash |
| `role` | text | `user` / `creator` / `admin` / `super_admin` |
| `is_verified` | bool | Email verified |
| `is_private` | bool | Private account |
| `is_banned` | bool | Ban status |
| `ban_reason` | text | Reason for ban |
| `followers_count` | int | Counter (denormalized) |
| `videos_count` | int | Counter (denormalized) |
| `coins_balance` | int | Current coin balance |
| `total_earnings` | float | Lifetime earnings |
| `country` | text | User country |
| `avatar_url` | text | Profile picture URL |
| `bio` | text | User bio |
| `language` | text | Preferred language (default: `ne`) |
| `last_login` | timestamp | Last login time |
| `login_count` | int | Total logins |
| `created_at` | timestamp | Registration date |

### `videos`
| Column | Type | Description |
|--------|------|-------------|
| `id` | UUID (PK) | Video identifier |
| `user_id` | UUID (FK→users) | Creator reference |
| `title` / `description` | text | Video metadata |
| `video_url` | text | HLS manifest URL (playback) |
| `hls_manifest_url` | text | HLS playlist CDN URL |
| `thumbnail_url` | text | Thumbnail CDN URL |
| `sound_id` | UUID (FK→sounds) | Associated sound |
| `processing_status` | text | `uploaded` → `processing` → `ready` → `completed` / `failed` |
| `privacy` | text | `public` / `private` / `friends` |
| `allow_comments` | bool | Comments toggle |
| `duration` | int | Video duration in seconds |
| `views_count` | int | View counter |
| `likes_count` | int | Like counter |
| `shares_count` | int | Share counter |
| `is_trending` | bool | Trending flag |
| `is_featured` | bool | Featured flag |
| `status` | text | `pending` / `active` / `flagged` / `removed` |
| `created_at` | timestamp | Upload date |

### `sounds`
| Column | Type | Description |
|--------|------|-------------|
| `id` | UUID (PK) | Sound identifier |
| `title` | text | Sound name |
| `artist` | text | Artist/creator name |
| `audio_url` | text | MP3 CDN URL |
| `cover_url` | text | Sound cover image URL |
| `fingerprint` | text | Chromaprint fingerprint (or `hash:...` fallback) |
| `duration` | float | Duration in seconds |
| `used_count` | int | Number of videos using this sound |
| `creator_id` | UUID (FK→users) | Original uploader |
| `is_trending` | bool | Trending flag |
| `is_blocked` | bool | Admin block flag |
| `is_licensed` | bool | Licensed music flag |
| `is_original` | bool | Original audio (not from library) |
| `created_at` | timestamp | Created date |

### `notifications`
| Column | Type | Description |
|--------|------|-------------|
| `id` | BIGSERIAL (PK) | Notification ID |
| `sender_id` | UUID (FK→users) | Who triggered it |
| `title` | text | Notification title |
| `message` | text | Notification body |
| `target_type` | text | `all` / `user` / `group` |
| `target_user_id` | UUID (FK→users) | Specific recipient |
| `status` | text | `sent` / `read` / `delivered` |
| `sent_count` | int | How many received |
| `opened_count` | int | How many opened |
| `created_at` | timestamp | Sent date |

### `reports`
| Column | Type | Description |
|--------|------|-------------|
| `id` | BIGSERIAL (PK) | Report ID |
| `report_type` | text | `video` / `user` / `comment` |
| `reporter_id` | UUID (FK→users) | Who reported |
| `reported_video_id` | BIGINT (FK→videos) | Reported video |
| `reported_user_id` | UUID (FK→users) | Reported user |
| `reason` | text | Report reason |
| `description` | text | Additional details |
| `status` | text | `pending` / `resolved` / `dismissed` |
| `resolution` | text | Action taken |
| `created_at` | timestamp | Report date |

### `analytics`
| Column | Type | Description |
|--------|------|-------------|
| `id` | BIGSERIAL (PK) | Entry ID |
| `date` | timestamp | Record date |
| `total_users` | int | Total registered users |
| `new_users` | int | New users that day |
| `active_users` | int | Daily active users |
| `total_videos` | int | Total videos uploaded |
| `new_videos` | int | New videos that day |
| `total_views` | int | Total video views |

---

## R2 Storage Structure

```
ars/                                    ← Bucket name
├── users/
│   └── {shard1}/{shard2}/{user_uuid}/ ← Sharded by first 4 chars of UUID
│       ├── profile/
│       │   ├── avatar_small.jpg
│       │   ├── avatar_medium.jpg
│       │   ├── avatar_large.jpg
│       │   └── cover.jpg
│       └── videos/
│           └── {video_uuid}/
│               ├── original.mp4        ← Source upload
│               ├── thumbnail.jpg
│               ├── thumbnail_small.jpg
│               └── hls/
│                   ├── playlist.m3u8   ← HLS manifest (playback URL)
│                   ├── segment_0.ts
│                   ├── segment_1.ts
│                   └── ...
├── shared/
│   ├── sounds/
│   │   └── {sound_uuid}/
│   │       ├── audio.mp3              ← Extracted/deduplicated audio
│   │       └── cover.jpg
│   ├── gifts/
│   │   └── {gift_uuid}/
│   │       ├── animation.json         ← Lottie animation
│   │       └── thumbnail.png
│   └── avatars/
│       └── default-avatar.png
```

**Path sharding:** User UUID `235f8a9b-...` maps to `users/23/5f/235f8a9b-.../` to avoid hot prefixes.

---

## Setup Instructions

### Prerequisites

- Python 3.11+
- FFmpeg & ffprobe (for video/audio processing)
- fpcalc / Chromaprint (for audio fingerprinting, optional)
- Flutter SDK 3.x (for mobile development)
- Supabase project (free tier works)
- Cloudflare R2 bucket with public access
- Node.js 18+ (for production website)

### Backend

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp ../.env.example ../.env
# Edit ../.env with your credentials

# Run development server
python app.py
# → http://localhost:5000
```

### Admin Panel

Served automatically by the Flask backend at the root URL (`/`). No separate build step.

```bash
# Just start the backend — visit http://localhost:5000
```

### Mobile App

```bash
cd mobile

# Create env.json
cat > env.json << 'EOF'
{
  "API_BASE_URL": "http://YOUR_SERVER_IP:5000/api",
  "SUPABASE_URL": "https://your-project.supabase.co",
  "SUPABASE_ANON_KEY": "your-anon-key",
  "GOOGLE_WEB_CLIENT_ID": "your-google-client-id"
}
EOF

# Get dependencies
flutter pub get

# Run on device/emulator
flutter run --dart-define-from-file=env.json
```

### Production Website

```bash
cd production
npm install
npm run dev      # Development
npm run build    # Production build
```

### Quick Setup Verification

```bash
# Run the setup verification script
./setup.sh
# Checks: .env file, venv, mobile config, Flutter deps, backend imports
```

---

## Deployment

### Hugging Face Spaces (Production Backend)

```dockerfile
FROM python:3.12-slim

RUN apt-get update && apt-get install -y \
    libpq-dev gcc libmagic1 ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY config/ models/ routes/ services/ utils/ middleware/ jobs/ recommendation/ migrations/ tests/ ./
COPY app.py config.py __init__.py wsgi.py pyproject.toml startup.sh ./
RUN chmod +x startup.sh

ENV PORT=7860 FLASK_ENV=production SKIP_ENV_VALIDATION=1

EXPOSE 7860

CMD ["./startup.sh"]
```

**Security features included:**
- Rate limiting on all API endpoints (auth, upload, admin, general)
- Security headers (CSP, HSTS, XSS-Protection, X-Frame-Options)
- Token blacklisting for logout/revocation
- Suspicious request blocking

**Steps:**
1. Create a Hugging Face Space (Docker SDK)
2. Set all environment variables as Space Secrets (see below)
3. Push code — auto-builds and deploys
4. Deployed at `https://aabaramilosuru-ars-nepal.hf.space`

### Production Website

```bash
# Cloudflare Pages
cd production && npm run build
# Deploy via wrangler or dashboard

# Netlify
# Auto-detects netlify.toml — just connect repo

# Vercel
# Auto-detects vercel.json — just connect repo
```

### Mobile Release

```bash
# Android APK
flutter build apk --release

# Android App Bundle (Play Store)
flutter build appbundle --release

# iOS
flutter build ios --release
```

---

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `SECRET_KEY` | ✅ | — | Flask session signing key |
| `JWT_SECRET_KEY` | ✅ | — | JWT token signing key |
| `FLASK_ENV` | ✅ | `development` | Environment (dev/prod/test) |
| `SUPABASE_URL` | ✅ | — | Supabase project URL |
| `SUPABASE_KEY` | ✅ | — | Supabase anon/public key |
| `SUPABASE_SERVICE_KEY` | ✅ | — | Supabase service role key (bypasses RLS) |
| `R2_ACCOUNT_ID` | ✅ | — | Cloudflare account ID |
| `R2_ACCESS_KEY` | ✅ | — | R2 API access key |
| `R2_SECRET_KEY` | ✅ | — | R2 API secret key |
| `R2_BUCKET_NAME` | ✅ | `ars` | R2 bucket name |
| `R2_ENDPOINT` | ✅ | — | R2 S3-compatible endpoint |
| `R2_PUBLIC_URL` | ✅ | — | R2 public access URL |
| `R2_CDN_URL` | — | `R2_PUBLIC_URL` | CDN URL for media |
| `SMTP_EMAIL` | ✅ | — | Gmail address for OTP emails |
| `SMTP_APP_PASSWORD` | ✅ | — | Gmail App Password |
| `PORT` | — | `5000` | Server port |
| `HOST` | — | `0.0.0.0` | Server host |
| `LOG_LEVEL` | — | `INFO` | Logging level |
| `JWT_ACCESS_TOKEN_EXPIRES_HOURS` | — | `24` (dev) / `1` (prod) | Access token TTL |
| `JWT_REFRESH_TOKEN_EXPIRES_DAYS` | — | `30` (dev) / `7` (prod) | Refresh token TTL |
| `CORS_ORIGINS` | — | `*` | Allowed CORS origins |
| `MAX_VIDEO_SIZE_MB` | — | `500` | Max upload size |
| `MAX_IMAGE_SIZE_MB` | — | `10` | Max image size |
| `UPLOAD_RATE_LIMIT` | — | `10` | Uploads/min per user |
| `AI_BASE_URL` | — | `https://agentrouter.org/v1` | OpenAI-compatible API URL |
| `AI_API_KEY` | — | — | AI service API key |
| `AI_MODEL` | — | `deepseek-v3.2` | AI model name |
| `HUGGINGFACE_API_KEY` | — | — | HuggingFace API key |
| `REDIS_URL` | — | — | Redis for rate limiting/caching |
| `DATABASE_URL` | — | `sqlite:///ars_nepal.db` | SQLAlchemy DB URL (legacy) |

---

## Visualization

An interactive architecture graph is available at:

| File | Description |
|------|-------------|
| `graphify-out/ars-nepal-full.json` | 91 nodes + 120 edges — complete project map |
| `graphify-out/ars-nepal-full-graph.html` | Interactive D3.js circular graph — open in browser |

Open `graphify-out/ars-nepal-full-graph.html` in your browser to explore the entire project:
- **Concentric rings** by category (Backend Core → Services → API Routes → Mobile → Admin)
- **Colored arcs** — each category has a distinct color
- **Search** — filter nodes by name/category
- **Spin** — auto-rotate button (`S` key)
- **Hover tooltips** — details on every node

---

## License

Private / Proprietary — ARS Nepal (Aaba Ramilo Suru)
