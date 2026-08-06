# ARS Nepal Admin Panel - Setup & Running Guide

## ✅ What's Been Built

A complete production-ready Web Admin Panel for TikTok-clone platform "ARS Nepal" with:

### Backend (Flask)
- **Framework**: Flask 3.0.0 with Flask-JWT-Extended for authentication
- **Database**: SQLite (development) with SQLAlchemy ORM
- **Auth**: JWT token-based authentication with role-based access control
- **API Endpoints**: RESTful endpoints for users, videos, reports, notifications, analytics, and settings
- **Security**: bcrypt password hashing, JWT token validation, CORS enabled

### Frontend (HTML/CSS/JavaScript)
- **Pages**: 8 responsive admin pages
  - Login (index.html)
  - Dashboard with analytics
  - User management with search and filtering
  - Video grid with moderation controls
  - Report moderation with tabs
  - Push notifications
  - Advanced analytics with CSV export
  - Platform settings
- **Styling**: Modern CSS with sidebar navigation, responsive design
- **Integration**: Fetch API calls to Flask backend with JWT authentication

---

## 🚀 How to Run

### Prerequisites
- Python 3.8+ (Python virtual environment required)
- Modern web browser (Chrome, Firefox, Safari, Edge)

### Backend Setup

1. **Navigate to backend directory**:
   ```bash
   cd /home/roshan/Web_Projects/main/ars_nepal_admin/backend
   ```

2. **Activate virtual environment** (if not already active):
   ```bash
   source venv/bin/activate
   ```

3. **Start Flask server**:
   ```bash
   python app.py
   ```

   **Expected output**:
   ```
   * Running on http://127.0.0.1:5000
   * Running on http://192.168.1.8:5000
   ```

### Frontend Setup

1. **Open frontend in browser**:
   - Navigate to: `/home/roshan/Web_Projects/main/ars_nepal_admin/frontend/index.html`
   - OR open directly in browser with `file://` protocol

2. **Login with default admin credentials**:
   ```
   Email: admin@arsnepal.com
   Password: admin123
   ```

---

## 📋 API Endpoints

All endpoints require JWT token in Authorization header:
```
Authorization: Bearer <your_jwt_token>
```

### Authentication
- `POST /api/auth/login` - Login and get JWT token
- `GET /api/health` - Health check (no auth required)

### Admin Dashboard
- `GET /api/admin/dashboard` - Dashboard stats and charts

### User Management
- `GET /api/admin/users?page=1&per_page=20&search=query` - List users with pagination

### Videos
- `GET /api/admin/videos?page=1&per_page=12` - List videos with pagination

### Moderation
- `GET /api/admin/reports` - Get pending reports

### Settings
- `GET /api/admin/settings` - Get platform settings

---

## 🗄️ Database

**Location**: `/backend/ars_nepal.db` (SQLite)

**Tables**:
- `users` - User accounts with role-based access
- `videos` - Video content metadata
- `reports` - Content reports and moderation status
- `notifications` - Push notifications
- `analytics` - Analytics data
- `settings` - Platform settings and configuration

**Default Admin User**:
- Email: `admin@arsnepal.com`
- Password: `admin123`
- Role: `super_admin`

---

## 📁 Directory Structure

```
ars_nepal_admin/
├── backend/                          # Flask backend
│   ├── app.py                       # Main Flask application
│   ├── config/
│   │   ├── __init__.py
│   │   └── database.py              # SQLAlchemy models & setup
│   ├── requirements.txt             # Python dependencies
│   ├── venv/                        # Python virtual environment
│   └── ars_nepal.db                 # SQLite database
│
└── frontend/                         # Static HTML/CSS/JS admin panel
    ├── index.html                   # Login page
    ├── dashboard.html               # Dashboard with stats
    ├── users.html                   # User management
    ├── videos.html                  # Video grid
    ├── moderation.html              # Content moderation
    ├── notifications.html           # Push notifications
    ├── analytics.html               # Advanced analytics
    ├── settings.html                # Platform settings
    └── static/
        ├── css/                     # Stylesheets
        │   ├── main.css
        │   ├── sidebar.css
        │   ├── dashboard.css
        │   └── components.css
        └── js/                      # JavaScript modules
            ├── api.js               # API client
            ├── auth.js              # Authentication handler
            ├── dashboard.js         # Dashboard logic
            ├── users.js
            ├── videos.js
            ├── moderation.js
            ├── notifications.js
            ├── analytics.js
            └── settings.js
```

---

## 🔧 Testing the System

### Test Backend Health
```bash
curl http://localhost:5000/api/health
```

**Expected response**:
```json
{
  "status": "healthy",
  "service": "ARS Nepal Admin API"
}
```

### Test Login
```bash
curl -X POST http://localhost:5000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@arsnepal.com", "password": "admin123"}'
```

**Expected response**: JWT token and user details

### Test Dashboard (with token)
```bash
curl -H "Authorization: Bearer <TOKEN>" http://localhost:5000/api/admin/dashboard
```

---

## 🎨 Frontend Features

### Dashboard Page
- Real-time statistics (total users, videos, pending reports)
- Chart visualizations for user growth and video uploads
- Recent activity feed

### User Management
- Search users by email or username
- View user profiles (followers, videos, registration date)
- Sort by different criteria
- Pagination support

### Video Grid
- Thumbnail previews
- Video metadata (duration, views, likes)
- Status indicators (trending, featured)
- Paginated viewing

### Content Moderation
- Tabbed interface for different report types (videos, users, comments)
- Report filtering and search
- Resolution status tracking

### Notifications
- Send push notifications to all users
- Target specific user groups
- Track sent and opened counts

### Analytics
- Detailed metrics and charts
- CSV export functionality
- Time-series analysis

### Settings
- Manage platform configuration
- Update banned words list
- Save custom settings

---

## 🐛 Troubleshooting

### Backend won't start
1. Check Python is installed: `python --version`
2. Activate virtual environment: `source venv/bin/activate`
3. Check dependencies: `pip install -r requirements.txt`
4. Check port 5000 is not in use: `lsof -i :5000`

### Frontend pages show API errors
1. Ensure Flask backend is running on `localhost:5000`
2. Check browser console for CORS errors
3. Verify JWT token is being stored in localStorage
4. Check Authorization header format

### Database is corrupted
1. Delete `backend/ars_nepal.db`
2. Restart Flask server (will auto-create and initialize)

---

## 📝 Notes

- Frontend loads data dynamically from backend API
- All API calls include JWT authentication
- Database is auto-initialized with default admin user on first run
- Static files (HTML/CSS/JS) can be served by any web server or opened locally
- CORS is enabled to allow frontend from different origins

---

## ✅ Verification Checklist

- [x] Backend starts without errors
- [x] Health endpoint responds
- [x] Login endpoint generates valid JWT tokens
- [x] Dashboard endpoint returns stats
- [x] Users endpoint with pagination works
- [x] Database has default admin user
- [x] Frontend pages load (can be opened in browser)
- [x] All CSS and JS files present

---

## Next Steps (Optional)

1. **Production Deployment**: Use Gunicorn instead of Flask development server
2. **Database Migration**: Switch to PostgreSQL for production
3. **Security Hardening**: Add rate limiting, input validation, audit logging
4. **Advanced Features**: Add email notifications, webhook integrations
5. **Testing**: Add unit and integration tests
6. **Documentation**: API documentation with Swagger/OpenAPI

---

Generated: May 4, 2026
