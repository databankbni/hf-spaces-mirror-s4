# Backend Architecture — ARS Nepal

Flask API server powering the admin panel and mobile app. Uses Supabase (PostgreSQL) for data and Cloudflare R2 for file storage.

---

## Directory Structure

```
backend/
├── app.py                     → Entry point (Flask setup + blueprint registration)
├── config.py                  → App config (dev/prod/test environments)
├── requirements.txt           → Python dependencies
│
├── config/                    → Core configuration
│   ├── database.py            → Supabase client initialization
│   └── admin_auth.py          → Admin auth (bcrypt, token verify, decorators)
│
├── routes/                    → API routes (separated by role)
│   ├── admin/                 → Admin panel endpoints (19 files)
│   │   ├── auth.py            → Login, logout, verify, change password
│   │   ├── dashboard.py       → Dashboard stats & charts
│   │   ├── users.py           → User CRUD, ban/unban, verify
│   │   ├── videos.py          → Video CRUD, trending, featured
│   │   ├── reports.py         → Content reports + appeals
│   │   ├── notifications.py   → Push notifications + templates
│   │   ├── settings.py        → App settings, banned words
│   │   ├── analytics.py       → Analytics & demographics
│   │   ├── management.py      → Admin user management
│   │   ├── sounds.py          → Sound/music management
│   │   ├── coins.py           → Coin packages & transactions
│   │   ├── gifts.py           → Virtual gifts
│   │   ├── ads.py             → Advertisements
│   │   ├── livestreams.py     → Live stream management
│   │   ├── hashtags.py        → Hashtag management
│   │   ├── withdrawals.py     → Withdrawal requests
│   │   ├── logs.py            → Admin action logs
│   │   └── security.py        → Security settings, IP blocking
│   │
│   └── user/                  → Mobile app endpoints (9 files)
│       ├── app_routes.py      → Main mobile API (feed, social, search)
│       ├── uploads.py         → File uploads to R2 (video, avatar, cover)
│       ├── auth.py            → User registration & login
│       ├── profile.py         → User profile management
│       ├── videos.py          → Video interactions
│       ├── notifications.py   → User notifications
│       ├── reports.py         → Content reporting
│       ├── analytics.py       → User analytics
│       └── ai.py              → AI features
│
├── services/                  → Business logic (stateful services)
│   ├── r2_service.py          → Cloudflare R2 storage (upload/delete/CDN)
│   ├── video_processor_service.py → Video transcoding (720p, thumbnails)
│   ├── image_processor_service.py → Image resizing (avatars, covers)
│   ├── cache_service.py       → In-memory caching
│   ├── cleanup_service.py     → Temp file & orphan cleanup
│   └── storage_monitor.py     → R2 storage usage tracking
│
├── utils/                     → Pure utility functions (no state)
│   ├── file_validator.py      → File type/size validation
│   ├── r2_path_helper.py      → R2 path generation (UUID sharding)
│   ├── video_processor.py     → FFmpeg video processing
│   ├── image_processor.py     → Pillow image processing
│   ├── auth_helper.py         → Token generation helpers
│   ├── jwt_helper.py          → JWT encode/decode
│   ├── formatters.py          → Data formatting
│   ├── temp_cleaner.py        → Temp directory cleanup
│   └── huggingface.py         → HuggingFace ML integration
│
├── models/                    → Data models (Supabase table schemas)
│   ├── user.py                → User model
│   ├── video.py               → Video model
│   ├── notification.py        → Notification model
│   ├── report.py              → Report model
│   ├── analytics.py           → Analytics model
│   └── settings.py            → App settings model
│
├── middleware/                → Request middleware
│   ├── auth_middleware.py     → JWT verification for mobile API
│   └── role_check.py          → Role-based access control
│
├── jobs/                      → Background jobs
│   └── job_queue.py           → Video transcoding, thumbnails, cleanup
│
└── migrations/                → Database migrations
    └── add_optimization_columns.py
```

---

## Admin Routes (`/api/admin/...`)

All require `@require_admin_auth` decorator.

| Route File | URL Prefix | Endpoints |
|-----------|-----------|-----------|
| `auth.py` | `/api/admin/auth` | POST login, POST logout, GET verify, POST change-password |
| `dashboard.py` | `/api/admin/dashboard` | GET stats, charts, recent activity |
| `users.py` | `/api/admin/users` | GET list, GET detail, PUT update, POST ban/unban/verify, DELETE |
| `videos.py` | `/api/admin/videos` | GET list, GET detail, PUT status, POST trending/featured, DELETE |
| `reports.py` | `/api/admin/reports` | GET list, GET detail, POST resolve, GET stats |
| `notifications.py` | `/api/admin/notifications` | POST send, GET list, DELETE |
| `settings.py` | `/api/admin/settings` | GET/PUT settings, POST/DELETE banned-words |
| `analytics.py` | `/api/admin/analytics` | GET analytics, GET demographics |
| `management.py` | `/api/admin/admins` | Admin user CRUD |
| `sounds.py` | `/api/admin/sounds` | Sound CRUD |
| `coins.py` | `/api/admin` | Coin packages, transactions |
| `gifts.py` | `/api/admin` | Gift CRUD |
| `ads.py` | `/api/admin/ads` | Ad management |
| `livestreams.py` | `/api/admin/livestreams` | Live stream management |
| `hashtags.py` | `/api/admin/hashtags` | Hashtag CRUD |
| `withdrawals.py` | `/api/admin/withdrawals` | Withdrawal approve/reject |
| `logs.py` | `/api/admin/logs` | Admin action logs |
| `security.py` | `/api/admin/security` | Security settings |

---

## User/Mobile Routes (`/api/user/...`)

Used by the Flutter mobile app.

| Route File | Key Endpoints |
|-----------|--------------|
| `app_routes.py` | Register, login, Google auth, feed, search, follow/unfollow, comments, likes |
| `uploads.py` | Upload video, avatar (3 sizes), cover photo → R2 |
| `auth.py` | Registration, login, token refresh |
| `profile.py` | Get/update profile, followers, following |
| `videos.py` | Video CRUD, like, share |
| `notifications.py` | Get user notifications |
| `reports.py` | Report content |
| `ai.py` | AI content suggestions |

---

## Services

| Service | Purpose |
|---------|---------|
| `r2_service.py` | Cloudflare R2 storage — upload, delete, CDN URLs, presigned URLs |
| `video_processor_service.py` | Compress to 720p, generate thumbnails |
| `image_processor_service.py` | Resize avatars (100/300/600px), covers |
| `cache_service.py` | In-memory cache for hot data |
| `cleanup_service.py` | Remove temp files, orphaned uploads |
| `storage_monitor.py` | Track R2 storage usage per user |

---

## Utils vs Services

- **`utils/`** = Pure functions, no state, no external connections
- **`services/`** = Stateful classes with external connections (R2, cache)

---

## Environment Variables (`.env`)

```
SUPABASE_URL            → Supabase project URL
SUPABASE_KEY            → Supabase anon key
SUPABASE_SERVICE_KEY    → Supabase service role key
R2_ACCOUNT_ID           → Cloudflare account ID
R2_ACCESS_KEY           → R2 API access key
R2_SECRET_KEY           → R2 API secret key
R2_BUCKET_NAME          → R2 bucket (default: ars)
R2_CDN_URL              → Public CDN URL for files
JWT_SECRET_KEY          → JWT signing key
SECRET_KEY              → Flask session key
```

---

## How to Run

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
# → http://localhost:5000
```

---

## Data Flow

```
Flutter App ──→ /api/user/* ──→ Backend ──→ Supabase (data)
                                        ──→ R2 (files)

Admin Panel ──→ /api/admin/* ──→ Backend ──→ Supabase (data)
                                         ──→ R2 (files)
```

No frontend ever touches Supabase or R2 directly. All goes through the backend.
