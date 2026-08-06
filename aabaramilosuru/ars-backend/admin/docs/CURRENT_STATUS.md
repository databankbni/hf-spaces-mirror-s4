# ARS Nepal Admin Panel - Current Status

## ✅ UPGRADE COMPLETE - May 2026

Your admin panel has been upgraded with the following improvements:
- All pages connected to live API at `https://api.ars.qzz.io/`
- Fixed Chart.js conflicts with custom utilities
- Added real-time data loading with demo fallbacks
- Fixed dashboard period selector (daily/weekly/monthly)
- Coins page now loads packages and transactions from API
- Analytics page connected to API with proper chart rendering

---

## 🎯 What's Ready Now

### ✅ Backend (Flask)
- Connected to Supabase PostgreSQL
- Using Supabase Auth (not JWT)
- All API endpoints updated
- Running on `http://localhost:5000`

### ✅ Frontend (HTML/CSS/JS)
- Login page ready
- All admin pages ready
- API client compatible with new auth flow
- No changes needed - works with new Supabase tokens

### ✅ Database
- Connected to Supabase project
- Ready to create tables
- Using PostgreSQL (not SQLite)

---

## 🚀 Next Steps (DO THIS)

### 1️⃣ Create Admin User in Supabase

**Go to Supabase Dashboard**:
1. Visit: https://app.supabase.com
2. Login to your account
3. Select your project
4. Go to **Authentication** → **Users**
5. Click **Add User** (green button)
6. Enter:
   - Email: `admin@arsnepal.com`
   - Password: (choose a strong password)
   - Auto confirm user: OFF (or ON, doesn't matter for admin)
7. Click **Save**

**Copy the User ID** (you'll need it next)

### 2️⃣ Create users Table in Supabase

**Go to SQL Editor** in Supabase Dashboard:
1. Click **SQL Editor** in left sidebar
2. Click **New Query**
3. Copy and paste this SQL:

```sql
-- Create users table
CREATE TABLE IF NOT EXISTS users (
  id UUID PRIMARY KEY,
  email VARCHAR(255) UNIQUE NOT NULL,
  username VARCHAR(100) UNIQUE NOT NULL,
  display_name VARCHAR(255),
  password_hash VARCHAR(255),
  role VARCHAR(50) DEFAULT 'user',
  is_verified BOOLEAN DEFAULT FALSE,
  is_banned BOOLEAN DEFAULT FALSE,
  ban_reason VARCHAR(500),
  followers_count INTEGER DEFAULT 0,
  videos_count INTEGER DEFAULT 0,
  country VARCHAR(100),
  avatar_url VARCHAR(500),
  bio VARCHAR(500),
  created_at TIMESTAMP DEFAULT NOW(),
  last_login TIMESTAMP,
  login_count INTEGER DEFAULT 0
);

-- Create videos table
CREATE TABLE IF NOT EXISTS videos (
  id BIGSERIAL PRIMARY KEY,
  user_id UUID REFERENCES users(id),
  title VARCHAR(255) NOT NULL,
  description VARCHAR(1000),
  video_url VARCHAR(500),
  thumbnail_url VARCHAR(500),
  duration INTEGER,
  status VARCHAR(50) DEFAULT 'pending',
  views_count INTEGER DEFAULT 0,
  likes_count INTEGER DEFAULT 0,
  is_trending BOOLEAN DEFAULT FALSE,
  is_featured BOOLEAN DEFAULT FALSE,
  created_at TIMESTAMP DEFAULT NOW()
);

-- Create reports table
CREATE TABLE IF NOT EXISTS reports (
  id BIGSERIAL PRIMARY KEY,
  report_type VARCHAR(50) NOT NULL,
  reporter_id UUID REFERENCES users(id),
  reported_video_id BIGINT REFERENCES videos(id),
  reported_user_id UUID REFERENCES users(id),
  reason VARCHAR(100) NOT NULL,
  description VARCHAR(1000),
  status VARCHAR(50) DEFAULT 'pending',
  resolution VARCHAR(50),
  created_at TIMESTAMP DEFAULT NOW()
);

-- Create notifications table
CREATE TABLE IF NOT EXISTS notifications (
  id BIGSERIAL PRIMARY KEY,
  sender_id UUID REFERENCES users(id),
  title VARCHAR(255) NOT NULL,
  message VARCHAR(1000) NOT NULL,
  target_type VARCHAR(50) DEFAULT 'all',
  target_user_id UUID REFERENCES users(id),
  status VARCHAR(50) DEFAULT 'sent',
  sent_count INTEGER DEFAULT 0,
  opened_count INTEGER DEFAULT 0,
  created_at TIMESTAMP DEFAULT NOW()
);

-- Create analytics table
CREATE TABLE IF NOT EXISTS analytics (
  id BIGSERIAL PRIMARY KEY,
  date TIMESTAMP DEFAULT NOW(),
  total_users INTEGER DEFAULT 0,
  new_users INTEGER DEFAULT 0,
  active_users INTEGER DEFAULT 0,
  total_videos INTEGER DEFAULT 0,
  new_videos INTEGER DEFAULT 0,
  total_views INTEGER DEFAULT 0
);

-- Create settings table
CREATE TABLE IF NOT EXISTS settings (
  id BIGSERIAL PRIMARY KEY,
  key VARCHAR(100) UNIQUE NOT NULL,
  value VARCHAR(500),
  category VARCHAR(50)
);
```

4. Click **Run** (blue button)

### 3️⃣ Insert Admin Profile

Still in SQL Editor, create a new query with this:

```sql
-- Insert admin user profile (replace <USER_ID> with the ID from step 1)
INSERT INTO users (
  id, 
  email, 
  username, 
  display_name, 
  role, 
  is_verified, 
  is_banned, 
  created_at
) VALUES (
  '<USER_ID>',  -- REPLACE THIS with the UUID from step 1
  'admin@arsnepal.com',
  'admin',
  'Administrator',
  'super_admin',
  true,
  false,
  NOW()
);
```

**Replace `<USER_ID>`** with the actual ID from Supabase Authentication page.

Click **Run**.

### 4️⃣ Start Your App

```bash
cd /home/roshan/Web_Projects/main/ars_nepal_admin/backend
./venv/bin/python app.py
```

### 5️⃣ Open and Login

1. Go to: `http://localhost:5000`
2. Login with:
   - Email: `admin@arsnepal.com`
   - Password: `admin123`
3. Done! 🎉

---

## 📋 File Changes Summary

### Modified Files
- `backend/app.py` - Now uses Supabase Auth, removed JWT
- `backend/config/database.py` - Supabase models instead of SQLAlchemy
- `backend/config/__init__.py` - Updated imports for Supabase
- `backend/requirements.txt` - Added supabase, removed Flask-JWT-Extended

### Files NOT Changed (Still Work As-Is)
- All frontend HTML files
- All frontend CSS files
- All frontend JavaScript files
- API client (api.js) - Compatible with new auth tokens

---

## 🔑 Your Supabase Credentials

All credentials are stored in the backend `.env` file. Never commit them to git.

- `SUPABASE_URL` — Your project URL
- `SUPABASE_KEY` — Anon key (for frontend auth)
- `SUPABASE_SERVICE_KEY` — Service role key (for backend admin operations)

See `.env.example` for the full list of required variables.

---

## ❓ Quick FAQ

**Q: Why is my login failing?**
- A: Make sure you created the admin user in Supabase AND created the user profile in the `users` table

**Q: Where's my SQLite database?**
- A: It's still there (`backend/ars_nepal.db`) but not being used. You can delete it.

**Q: Can I switch back to SQLite?**
- A: No, the code is now Supabase-only. But we kept SQLite file in case you need to extract old data.

**Q: How do I add more admin users?**
- A: 
  1. Create user in Supabase Authentication
  2. Create profile in `users` table with `role: 'super_admin'` or `role: 'admin'`

**Q: What about Storage (file uploads)?**
- A: We didn't touch it. You can add it later if needed.

---

## ✨ You're All Set!

Everything is ready. Just follow the 5 steps above and you'll have a fully working admin panel connected to Supabase!

**Questions?** Check the SUPABASE_INTEGRATION.md file for detailed guides.

---

Generated: May 4, 2026
