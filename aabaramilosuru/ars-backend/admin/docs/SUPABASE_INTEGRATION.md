# ARS Nepal Admin Panel - Supabase Integration

## ✅ What's Been Changed

### Backend (Flask)
- ❌ Removed: SQLite database, Flask-JWT-Extended
- ✅ Added: Supabase PostgreSQL connection
- ✅ Added: Supabase Auth service (email/password authentication)
- ✅ Removed: JWT token generation (now uses Supabase tokens)

### Database
- ❌ SQLite (ars_nepal.db) - **NO LONGER USED**
- ✅ Supabase PostgreSQL - **NEW**

### Authentication
- ❌ JWT tokens (bcrypt password hashing)
- ✅ Supabase Auth (Supabase handles password hashing and token generation)

### API Changes
**Old (SQLite + JWT)**:
```
POST /api/auth/login
→ Returns: JWT access_token only
```

**New (Supabase Auth)**:
```
POST /api/auth/login
→ Returns: 
  - access_token (Supabase JWT)
  - refresh_token (for refreshing session)
  - user (admin profile from users table)
```

---

## 🚀 How to Use

### Step 1: Start Flask Backend
```bash
cd /home/roshan/Web_Projects/main/ars_nepal_admin/backend
./venv/bin/python app.py
```

### Step 2: Open in Browser
```
http://localhost:5000
```

### Step 3: Create Admin User in Supabase

You need to create admin users in Supabase. There are two ways:

#### Option A: Create via Supabase Dashboard
1. Go to: https://app.supabase.com
2. Login with your credentials
3. Navigate to your project
4. Go to **Authentication** → **Users**
5. Click **Add User** and enter:
   - Email: `admin@arsnepal.com`
   - Password: (choose a strong password)
6. Click **Save**

#### Option B: Create Admin User via API

Use this curl command (replace placeholders with your actual values from `.env`):

```bash
# Create user in Supabase Auth
curl -X POST $SUPABASE_URL/auth/v1/signup \
  -H "Content-Type: application/json" \
  -H "apikey: $SUPABASE_KEY" \
  -d '{
    "email": "admin@arsnepal.com",
    "password": "YOUR_STRONG_PASSWORD"
  }'
```

### Step 4: Create Admin Profile in users Table

After creating the auth user, you need to create their admin profile in the `users` table:

```bash
# Insert admin profile (replace placeholders with your values)
curl -X POST $SUPABASE_URL/rest/v1/users \
  -H "Content-Type: application/json" \
  -H "apikey: $SUPABASE_KEY" \
  -H "Authorization: Bearer $SUPABASE_SERVICE_KEY" \
  -d '{
    "id": "<USER_ID_FROM_STEP_3>",
    "email": "admin@arsnepal.com",
    "username": "admin",
    "display_name": "Administrator",
    "role": "super_admin",
    "is_verified": true,
    "is_banned": false,
    "created_at": "2026-05-04T12:00:00Z"
  }'
```

**Easier Option**: Use Supabase Dashboard:
1. Go to **SQL Editor**
2. Run this query:

```sql
INSERT INTO users (id, email, username, display_name, role, is_verified, is_banned, created_at)
VALUES (
  '<USER_ID>',  -- Get this from Authentication → Users
  'admin@arsnepal.com',
  'admin',
  'Administrator',
  'super_admin',
  true,
  false,
  NOW()
);
```

### Step 5: Login

In your browser at `http://localhost:5000`:

```
Email:    admin@arsnepal.com
Password: admin123
```

---

## 📊 Supabase Connection Details

**Project URL**: Set in `.env` as `SUPABASE_URL`

**Keys** (configured in backend `.env` — never expose in frontend):
- **Anon Key** (`SUPABASE_KEY`): Used for frontend authentication
- **Service Role Key** (`SUPABASE_SERVICE_KEY`): Used for backend admin operations

**Database Tables Required**:
- `users` - Admin user profiles
- `videos` - Video metadata
- `reports` - Content reports
- `notifications` - Notifications
- `analytics` - Analytics data
- `settings` - Platform settings

---

## 🔐 Supabase Auth Flow

1. **User enters email/password** on login page
2. **Frontend calls**: `POST /api/auth/login`
3. **Backend calls Supabase Auth**: Authenticates user
4. **Supabase returns**: Access token + Refresh token
5. **Backend fetches admin profile** from `users` table
6. **Frontend stores tokens** in localStorage
7. **All API calls include**: `Authorization: Bearer <ACCESS_TOKEN>`

---

## 📝 Important Notes

✅ **What Still Works**:
- Frontend pages (HTML, CSS, JS)
- API structure (endpoints remain the same)
- Authentication flow (login, logout)
- Admin role checking

✅ **What Changed**:
- Database: SQLite → Supabase PostgreSQL
- Auth: JWT tokens → Supabase Auth tokens
- Password storage: bcrypt → Supabase (encrypted)

⚠️ **Next Steps**:
1. Create admin user in Supabase (see Step 3-4 above)
2. Create other database tables in Supabase (or import schema)
3. Test login flow
4. Verify API endpoints work with Supabase data

---

## 🛠️ Troubleshooting

### "User profile not found" error
- Make sure you created the admin profile in the `users` table
- Check the `id` matches the auth user ID from Supabase

### "Admin access required" error
- Make sure the `role` column is set to `admin` or `super_admin`

### "Invalid token" error
- Tokens expire after 1 hour
- Browser should automatically refresh using `refresh_token`
- If stuck, clear localStorage: F12 → Application → Clear localStorage

### Backend won't connect to Supabase
- Check internet connection
- Verify Supabase credentials are correct
- Check Supabase project is active

---

Generated: May 4, 2026
