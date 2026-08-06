---
title: Brian Lupao Portfolio
emoji: 🎓
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# Brian Lupao - Academic Portfolio & Blog

A full-stack web application featuring Brian Lupao's academic portfolio, research publications, and blog system.

## 🏗️ Architecture

- **Frontend**: React 18 + Vite + Tailwind CSS + Framer Motion
- **Backend**: Node.js + Express + MongoDB + JWT Authentication
- **Deployment**: Vercel (Frontend) + Render/Railway (Backend)

## 📁 Structure

```
brian-lupao-portfolio/
├── server/              # Node.js API (Express + MongoDB)
│   ├── controllers/     # Route handlers
│   ├── models/          # Database schemas
│   ├── routers/         # API routes
│   ├── middlewares/     # Auth, validation
│   └── utils/           # Helpers
├── client/              # React Frontend
│   ├── src/             # React components
│   ├── public/          # Static assets
│   └── dist/            # Production build
└── package.json         # Root scripts
```

## 🚀 Quick Start

### Prerequisites
- Node.js 18+
- MongoDB Atlas account (free tier)

### Installation

1. **Clone & Install**
   ```bash
   git clone <repo-url>
   cd brian-lupao-portfolio
   npm run install-all
   ```

2. **Setup MongoDB**
   - Create [MongoDB Atlas](https://mongodb.com/atlas) account
   - Get connection string
   - Update `server/.env`:
     ```
     MONGO_URI=mongodb+srv://username:password@cluster.mongodb.net/prof-portfolio
     ```

3. **Run Development**
   ```bash
   npm run dev
   ```
   - Backend: http://localhost:5000
   - Frontend: http://localhost:5173

## 📝 Features

### Portfolio
- ✅ Academic profile & bio
- ✅ 7 Research publications with filtering
- ✅ 6 Active/completed projects
- ✅ Professional memberships
- ✅ Contact form (EmailJS ready)

### Blog System
- ✅ Admin authentication
- ✅ Create/edit/delete posts
- ✅ Dynamic feed from MongoDB
- ✅ Responsive design

### Technical
- ✅ JWT authentication
- ✅ Password hashing
- ✅ Email verification
- ✅ Dark academic theme
- ✅ Smooth animations

## 🔧 Scripts

```bash
# Development
npm run dev          # Start both server & client
npm run server       # Start only backend
npm run client       # Start only frontend

# Production
npm run build        # Build frontend
npm run start        # Start production server
```

## 🚀 Deployment

### Backend (Render/Railway)
```bash
cd server
# Deploy to Render or Railway
# Set environment variables in dashboard
```

### Frontend (Vercel)
```bash
cd client
vercel --prod
```

## 📞 Contact

Brian Lupao
- Email: brian@example.com
- LinkedIn: [Profile](https://linkedin.com/)
- GitHub: [Profile](https://github.com/)

## 📄 License

MIT License - see LICENSE file for details.
