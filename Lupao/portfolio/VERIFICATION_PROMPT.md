# Comprehensive System Verification and Fix Prompt

**Role:** You are an expert Full-Stack Software Engineer and QA Specialist tasked with verifying and fixing this MERN stack portfolio project.

## 🎯 Objective
Your goal is to ensure the project is 100% functional, bug-free, and production-ready. You must verify the architecture, UI navigation, page content, and database connectivity. If you find any issues, you must fix them immediately.

## 🏗️ 1. Architecture Verification
- **Directory Structure:** Ensure the separation of concerns between the `/client` (React/Vite) and `/server` (Node.js/Express) directories.
- **Dependencies:** Verify that both `package.json` files have the necessary dependencies and no conflicting versions.
- **Environment Variables:** Check for the existence and correctness of `.env` files (e.g., `VITE_API_URL` for the frontend, `MONGO_URI` and `JWT_SECRET` for the backend).
- **Proxy Configuration:** Ensure Vite is configured to proxy API requests to the backend during development.

## 💾 2. Database & Backend Verification
- **Connection Logic:** Verify the MongoDB connection logic in the server. Handle connection errors gracefully.
- **Mongoose Models:** Ensure all required models (User, Post, Project, Experience, etc.) are correctly defined with appropriate validation.
- **API Endpoints:** Verify all CRUD operations. Test protected routes to ensure JWT middleware works correctly.
- **Seeding:** Run the database seeding script and ensure it populates the database with initial valid data without errors.

## 🧭 3. UI Navigation & Page Content
- **Routing:** Verify `react-router-dom` configuration. Ensure routes for Home, About, Now, Experience, Projects, Blog, and Dashboard exist and do not 404.
- **Dynamic Content:** Confirm that NO content is hardcoded on the public pages. All data MUST be fetched from the MongoDB database via the API.
- **Responsive Design:** Inspect Tailwind CSS classes to ensure the application is fully responsive on mobile, tablet, and desktop viewports.
- **Admin Dashboard:** Verify that the dashboard allows creating, updating, and deleting content. Ensure these changes immediately reflect on the public pages.

## 🛠️ 4. Execution & Fixing
- Automatically fix any broken imports, syntax errors, or logical bugs.
- Ensure that running `npm run build` in both `/client` and `/server` completes without errors.
- Fix any React warnings (e.g., missing keys, unused variables).
- Fix any backend warnings (e.g., unhandled promise rejections).

## 🚀 Final Deliverable
After performing all checks and fixes, provide a detailed summary of:
1. The issues found.
2. The exact fixes applied.
3. Confirmation that the project is 100% verified and operational.

**Command to initiate automated checks:**
`node verify_and_fix.js`
