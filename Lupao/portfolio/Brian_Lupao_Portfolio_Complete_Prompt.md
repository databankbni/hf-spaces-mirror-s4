# ╔═══════════════════════════════════════════════════════════════════╗
# ║   BRIAN LUPAO PORTFOLIO — COMPLETE BUILD PROMPT v3.0            ║
# ║   Project: prof-awasthi-site/client/                            ║
# ║   Stack: React + Vite + TailwindCSS + Firebase + Redux          ║
# ║   Goal: Production-ready deploy. Every feature. No placeholders.║
# ╚═══════════════════════════════════════════════════════════════════╝
#
# AGENT RULES (non-negotiable):
# 1. Complete every step. Mark each ✅ before moving to next.
# 2. Never use placeholder content. Only Brian's real information.
# 3. No white backgrounds. Every surface uses design tokens.
# 4. Run verify.js after ALL steps. Target: 0 failures, ≤3 warnings.
# 5. After verify passes: npm run build must succeed with no errors.
# ═══════════════════════════════════════════════════════════════════

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
■ SECTION A — INSTALL ALL REQUIRED PACKAGES
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Run inside client/ directory:

  npm install \
    react-router-dom \
    react-helmet-async \
    firebase \
    redux \
    react-redux \
    @reduxjs/toolkit \
    redux-persist \
    framer-motion \
    emailjs-com \
    @vercel/analytics \
    lucide-react \
    react-hot-toast

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
■ SECTION B — DESIGN SYSTEM (DO FIRST, everything depends on this)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

B1. Replace ENTIRE src/index.css:

```css
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=Fira+Code:wght@400;500&display=swap');

*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

/* ── DARK THEME (default) ─────────────────────────────────────── */
:root, .dark {
  --bg:        #0D1B2A;
  --navy:      #0D1B2A;
  --navy2:     #132236;
  --navy3:     #1A2D44;
  --navy4:     #243660;
  --gold:      #C9A84C;
  --gold2:     #E8C56A;
  --jade:      #00EEB8;
  --text:      #E8EDF2;
  --muted:     #8A9BB0;
  --border:    #2A3F58;
  --card-bg:   #132236;
  --sidebar-bg:#132236;
  --radius:    10px;
  --shadow:    rgba(0,0,0,0.4);
}

/* ── LIGHT THEME ──────────────────────────────────────────────── */
.light {
  --bg:        #F8F9FC;
  --navy:      #F8F9FC;
  --navy2:     #FFFFFF;
  --navy3:     #EEF1F6;
  --navy4:     #E0E7F0;
  --gold:      #B8860B;
  --gold2:     #C9A84C;
  --jade:      #007A60;
  --text:      #1A1F2E;
  --muted:     #5A6478;
  --border:    #D1DCE8;
  --card-bg:   #FFFFFF;
  --sidebar-bg:#FFFFFF;
  --shadow:    rgba(0,0,0,0.08);
}

html, body, #root {
  height: 100%;
  background: var(--bg);
  color: var(--text);
  font-family: 'Inter', system-ui, sans-serif;
  font-size: 14px;
  line-height: 1.5;
  -webkit-font-smoothing: antialiased;
  transition: background 0.25s, color 0.25s;
}

a { text-decoration: none; color: inherit; }
button { font-family: inherit; cursor: pointer; }
input, textarea, select { font-family: inherit; color: var(--text); }

/* Scrollbar */
::-webkit-scrollbar { width: 4px; }
::-webkit-scrollbar-track { background: var(--bg); }
::-webkit-scrollbar-thumb { background: var(--border); border-radius: 2px; }

/* Animations */
@keyframes pulse   { 0%,100%{opacity:1} 50%{opacity:0.3} }
@keyframes fadeUp  { from{opacity:0;transform:translateY(12px)} to{opacity:1;transform:none} }
@keyframes slideIn { from{opacity:0;transform:translateX(-10px)} to{opacity:1;transform:none} }

.animate-fade-up  { animation: fadeUp  0.4s ease forwards; }
.animate-slide-in { animation: slideIn 0.3s ease forwards; }
.pulse-dot        { animation: pulse   2s infinite; }
```

B2. Replace ENTIRE tailwind.config.js:

```js
/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        navy:  { DEFAULT:'#0D1B2A', 2:'#132236', 3:'#1A2D44', 4:'#243660' },
        gold:  { DEFAULT:'#C9A84C', light:'#E8C56A' },
        jade:  { DEFAULT:'#00EEB8' },
        border:{ DEFAULT:'#2A3F58' },
      },
      fontFamily: {
        sans: ['Inter','system-ui','sans-serif'],
        mono: ['Fira Code','monospace'],
      },
      borderRadius: { card:'10px' },
      animation: {
        pulse2: 'pulse 2s infinite',
        fadeUp: 'fadeUp 0.4s ease forwards',
      },
      keyframes: {
        fadeUp: { from:{opacity:'0',transform:'translateY(12px)'}, to:{opacity:'1',transform:'none'} },
      },
    },
  },
  plugins: [],
};
```

B3. Replace ENTIRE src/utils/designTokens.js:

```js
const T = {
  bg:        'var(--bg)',
  navy2:     'var(--navy2)',
  navy3:     'var(--navy3)',
  gold:      'var(--gold)',
  gold2:     'var(--gold2)',
  jade:      'var(--jade)',
  text:      'var(--text)',
  muted:     'var(--muted)',
  border:    'var(--border)',
  cardBg:    'var(--card-bg)',
  sidebarBg: 'var(--sidebar-bg)',

  card: {
    background:   'var(--card-bg)',
    border:       '1px solid var(--border)',
    borderRadius: 'var(--radius)',
    padding:      '16px',
    transition:   'all 0.15s',
  },

  btnGold: {
    background:'var(--gold)', color:'var(--navy)',
    border:'none', borderRadius:'8px',
    padding:'9px 18px', fontWeight:600, fontSize:'13px',
  },

  btnOutline: {
    background:'transparent', color:'var(--text)',
    border:'1px solid var(--border)', borderRadius:'8px',
    padding:'9px 18px', fontWeight:500, fontSize:'13px',
  },

  tag: {
    jade:  { background:'rgba(0,238,184,0.12)',  color:'var(--jade)' },
    gold:  { background:'rgba(201,168,76,0.12)', color:'var(--gold)' },
    blue:  { background:'rgba(56,150,255,0.12)', color:'#3896ff' },
    muted: { background:'var(--navy3)',          color:'var(--muted)' },
  },
};
export default T;
```

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
■ SECTION C — THEME CONTEXT (DARK/LIGHT TOGGLE)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Replace ENTIRE src/components/ThemeProvider.jsx:

```jsx
import { createContext, useContext, useEffect, useState } from 'react';

const ThemeCtx = createContext({ theme:'dark', toggle:()=>{} });
export const useTheme = () => useContext(ThemeCtx);

export default function ThemeProvider({ children }) {
  const [theme, setTheme] = useState(() => localStorage.getItem('bl-theme') || 'dark');

  useEffect(() => {
    document.documentElement.classList.remove('dark','light');
    document.documentElement.classList.add(theme);
    localStorage.setItem('bl-theme', theme);
  }, [theme]);

  const toggle = () => setTheme(t => t === 'dark' ? 'light' : 'dark');

  return (
    <ThemeCtx.Provider value={{ theme, toggle }}>
      {children}
    </ThemeCtx.Provider>
  );
}
```

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
■ SECTION D — FIREBASE (src/firebase.js)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Keep existing firebase.js. Ensure it exports these:
  - app (default Firebase app)
  - auth (getAuth)
  - db (getFirestore)

If any are missing, add them. The .env file must contain:
  VITE_FIREBASE_API_KEY=...
  VITE_FIREBASE_AUTH_DOMAIN=...
  VITE_FIREBASE_PROJECT_ID=...
  VITE_FIREBASE_STORAGE_BUCKET=...
  VITE_FIREBASE_MESSAGING_SENDER_ID=...
  VITE_FIREBASE_APP_ID=...
  VITE_EMAILJS_SERVICE_ID=...
  VITE_EMAILJS_TEMPLATE_ID=...
  VITE_EMAILJS_PUBLIC_KEY=...
  VITE_ADMIN_EMAIL=lupaob@africau.edu

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
■ SECTION E — LAYOUT (THE MAIN SHELL)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Replace ENTIRE src/components/Layout.jsx:

```jsx
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { Helmet } from 'react-helmet-async';
import { useTheme } from './ThemeProvider';
import BottomNav from './BottomNav';
import { Analytics } from '@vercel/analytics/react';
import { Toaster } from 'react-hot-toast';

const NAV = [
  { to:'/',           label:'Home',       badge:null  },
  { to:'/projects',   label:'Projects',   badge:'9'   },
  { to:'/about',      label:'About',      badge:null  },
  { to:'/experience', label:'Experience', badge:null  },
  { to:'/blog',       label:'Blog',       badge:'5'   },
  { to:'/now',        label:'Now',        badge:null  },
  { to:'/contact',    label:'Contact',    badge:null  },
];

const SOCIAL = [
  { icon:'⌥', label:'GitHub',   href:'https://github.com/brianlupao123' },
  { icon:'in', label:'LinkedIn', href:'https://linkedin.com/in/brian-lupao-415647211' },
  { icon:'✉',  label:'Email',   href:'mailto:lupaob@africau.edu' },
];

export default function Layout() {
  const { theme, toggle } = useTheme();
  const { pathname } = useLocation();
  const pageTitle = NAV.find(n => n.to === pathname)?.label ?? 'Brian Lupao';
  const isDark = theme === 'dark';

  const sb = {
    width:220, minWidth:220,
    background:'var(--sidebar-bg)',
    borderRight:'1px solid var(--border)',
    display:'flex', flexDirection:'column',
    height:'100vh', flexShrink:0,
  };

  return (
    <>
      <Helmet>
        <title>{pageTitle} — Brian Wabwile Lupao</title>
        <meta name="description" content="Software Developer · BSc Computer Science, Africa University · Creator of AcaNexus and systems for African institutions." />
        <meta property="og:title"       content={`${pageTitle} — Brian Lupao`} />
        <meta property="og:description" content="Building production software for African universities." />
        <meta property="og:type"        content="website" />
      </Helmet>

      <div style={{ display:'flex', height:'100vh', overflow:'hidden' }}>

        {/* ── SIDEBAR (desktop) ─────────────────────────────── */}
        <aside style={sb} className="hidden md:flex">

          {/* Logo block */}
          <div style={{ padding:'20px 18px 16px', borderBottom:'1px solid var(--border)' }}>
            <div style={{
              width:38, height:38, borderRadius:'50%',
              background:'var(--gold)', display:'flex',
              alignItems:'center', justifyContent:'center',
              fontWeight:700, fontSize:14, color:'var(--navy)',
              marginBottom:10,
            }}>BL</div>
            <div style={{ fontWeight:600, fontSize:14, color:'var(--text)' }}>Brian Lupao</div>
            <div style={{ fontSize:11, color:'var(--muted)', marginTop:3 }}>brianlupao.vercel.app</div>
          </div>

          {/* Nav links */}
          <nav style={{ padding:'12px 10px', flex:1, overflowY:'auto' }}>
            {NAV.map(({ to, label, badge }) => (
              <NavLink key={to} to={to} end={to === '/'}
                style={({ isActive }) => ({
                  display:'flex', alignItems:'center', gap:10,
                  padding:'8px 10px', borderRadius:8, marginBottom:2,
                  fontSize:13, fontWeight: isActive ? 600 : 400,
                  color: isActive ? 'var(--gold)' : 'var(--muted)',
                  background: isActive ? 'rgba(201,168,76,0.08)' : 'transparent',
                  borderLeft: isActive ? '2px solid var(--gold)' : '2px solid transparent',
                  transition:'all 0.15s', textDecoration:'none',
                })}
              >
                <span style={{ width:6, height:6, borderRadius:'50%', background:'currentColor', flexShrink:0 }} />
                {label}
                {badge && (
                  <span style={{
                    marginLeft:'auto', background:'rgba(0,238,184,0.12)',
                    color:'var(--jade)', fontSize:9, fontWeight:600,
                    padding:'1px 6px', borderRadius:4,
                  }}>{badge}</span>
                )}
              </NavLink>
            ))}
          </nav>

          {/* System status */}
          <div style={{ padding:'8px 14px', borderTop:'1px solid var(--border)', borderBottom:'1px solid var(--border)' }}>
            <div style={{ display:'flex', alignItems:'center', gap:6, fontSize:11 }}>
              <span className="pulse-dot" style={{ width:6, height:6, borderRadius:'50%', background:'var(--jade)' }} />
              <span style={{ color:'var(--jade)', fontWeight:600 }}>System Active</span>
            </div>
            <div style={{ fontSize:10, color:'var(--muted)', marginTop:2 }}>● All systems operational</div>
          </div>

          {/* Footer */}
          <div style={{ padding:'12px 16px' }}>
            {/* Dark/Light toggle */}
            <button onClick={toggle} style={{
              width:'100%', display:'flex', alignItems:'center', gap:8,
              padding:'7px 10px', borderRadius:8, marginBottom:10,
              background:'var(--navy3)', border:'1px solid var(--border)',
              color:'var(--muted)', fontSize:12, cursor:'pointer',
              transition:'all 0.15s',
            }}
              onMouseEnter={e=>{e.currentTarget.style.borderColor='var(--gold)';e.currentTarget.style.color='var(--gold)';}}
              onMouseLeave={e=>{e.currentTarget.style.borderColor='var(--border)';e.currentTarget.style.color='var(--muted)';}}
            >
              {isDark ? '☀️' : '🌙'}
              <span>{isDark ? 'Light Mode' : 'Dark Mode'}</span>
            </button>
            {/* Avatar row */}
            <div style={{ display:'flex', alignItems:'center', gap:8, marginBottom:10 }}>
              <div style={{
                width:32, height:32, borderRadius:'50%',
                background:'linear-gradient(135deg,var(--gold),var(--navy4))',
                display:'flex', alignItems:'center', justifyContent:'center',
                fontWeight:700, fontSize:12, color:'var(--navy)', flexShrink:0,
              }}>BL</div>
              <div>
                <div style={{ fontSize:12, fontWeight:600, color:'var(--text)' }}>Brian Lupao</div>
                <div style={{ fontSize:10, color:'var(--muted)' }}>SRC Sec · AUSP MP</div>
              </div>
            </div>
            {/* Social icons */}
            <div style={{ display:'flex', gap:6 }}>
              {SOCIAL.map(({ icon, label, href }) => (
                <a key={label} href={href} target="_blank" rel="noreferrer" title={label} style={{
                  width:28, height:28, borderRadius:6,
                  background:'var(--navy3)', border:'1px solid var(--border)',
                  display:'flex', alignItems:'center', justifyContent:'center',
                  fontSize:11, color:'var(--muted)', transition:'all 0.15s',
                }}
                  onMouseEnter={e=>{e.currentTarget.style.borderColor='var(--gold)';e.currentTarget.style.color='var(--gold)';}}
                  onMouseLeave={e=>{e.currentTarget.style.borderColor='var(--border)';e.currentTarget.style.color='var(--muted)';}}
                >{icon}</a>
              ))}
            </div>
          </div>
        </aside>

        {/* ── MAIN CONTENT ─────────────────────────────────── */}
        <main style={{ flex:1, overflowY:'auto', background:'var(--bg)', height:'100vh' }}>
          <Outlet />
        </main>
      </div>

      {/* Mobile bottom nav */}
      <BottomNav />

      <Toaster position="bottom-right" toastOptions={{
        style:{ background:'var(--card-bg)', color:'var(--text)', border:'1px solid var(--border)' }
      }} />
      <Analytics />
    </>
  );
}
```

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
■ SECTION F — BOTTOM NAV (MOBILE)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Replace ENTIRE src/components/BottomNav.jsx:

```jsx
import { NavLink } from 'react-router-dom';

const TABS = [
  { to:'/',         label:'Home',     icon:'⌂' },
  { to:'/projects', label:'Projects', icon:'⚡' },
  { to:'/blog',     label:'Blog',     icon:'✍' },
  { to:'/about',    label:'About',    icon:'◉' },
  { to:'/contact',  label:'Contact',  icon:'✉' },
];

export default function BottomNav() {
  return (
    <nav style={{
      position:'fixed', bottom:0, left:0, right:0,
      background:'var(--sidebar-bg)',
      borderTop:'1px solid var(--border)',
      display:'flex', justifyContent:'space-around',
      padding:'6px 0 10px', zIndex:100,
    }} className="flex md:hidden">
      {TABS.map(({ to, label, icon }) => (
        <NavLink key={to} to={to} end={to === '/'}
          style={({ isActive }) => ({
            display:'flex', flexDirection:'column', alignItems:'center',
            gap:2, fontSize:18, color: isActive ? 'var(--gold)' : 'var(--muted)',
            minWidth:48, textDecoration:'none',
          })}
        >
          {icon}
          <span style={{ fontSize:9, fontWeight:600 }}>{label}</span>
        </NavLink>
      ))}
    </nav>
  );
}
```

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
■ SECTION G — ALL PAGE COMPONENTS (exact content)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

G1. src/pages/Home.jsx
────────────────────────
Use the code from the previous prompt (Step 4) with these additions:
- Animated stat counters (6 and 3 animate on load)
- Three video pitch cards: AcaNexus, AU LecturePulse, MediVital
- Two recent blog cards
- "Currently" strip showing attachment availability

G2. src/pages/Projects.jsx
───────────────────────────
Use the code from the previous prompt (Step 5).
All 9 projects: AcaNexus, AU LecturePulse, AcaJournal,
Student Feedback API, MediVital, Course Assessment System,
AquaIntel, FFIMS, AttachPro.
Each card has: name, category, status badge, problem, solution,
tech stack pills, live link button, GitHub button.

G3. src/pages/About.jsx
─────────────────────────
Use the code from the previous prompt (Step 6).
Must include: bio paragraph, 4 beliefs, Unsung Hero Award,
3 certifications/hackathons, 3 leadership roles.

G4. src/pages/Experience.jsx
──────────────────────────────
Use the code from the previous prompt (Step 7).
7 timeline entries: BSc CS, Innovation Hub, SRC Secretary,
AUSP MP, IT Support, Tuckshop, Kisii County.

G5. src/pages/Blog.jsx
────────────────────────
Use the code from the previous prompt (Step 8).
Must have: 5 real blog posts, tag filter buttons (All/EdTech/DevOps/
Architecture/Leadership), read-time labels, hover effects.

G6. src/pages/Now.jsx
───────────────────────
Use the code from the previous prompt (Step 9).
4 sections: Currently Building, Currently Learning,
Current Focus, Reading/Listening.

G7. src/pages/Contact.jsx
───────────────────────────
Use the code from the previous prompt (Step 10).
Must have: 4 contact links, EmailJS form with 5 fields,
success state after submit.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
■ SECTION H — ADMIN DASHBOARD (connected to Firebase)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

H1. DashboardComp.jsx — Stats + health widgets
Keep existing component. Update stats to show real data:
- Total blog posts from Firestore posts collection
- Live systems count (hardcoded: 9)
- GitHub stars (hardcoded: 34)
- Visitor count from analytics

H2. DashPosts.jsx — Connect to Firestore
```jsx
// At the top of the component, add these Firestore hooks:
import { db } from '../firebase';
import { collection, addDoc, getDocs, deleteDoc,
         doc, serverTimestamp, query, orderBy } from 'firebase/firestore';

// In component body:
const [posts, setPosts] = useState([]);
const [title, setTitle] = useState('');
const [excerpt, setExcerpt] = useState('');
const [content, setContent] = useState('');
const [tags, setTags] = useState('');

const loadPosts = async () => {
  const q = query(collection(db,'posts'), orderBy('createdAt','desc'));
  const snap = await getDocs(q);
  setPosts(snap.docs.map(d => ({ id:d.id, ...d.data() })));
};

useEffect(() => { loadPosts(); }, []);

const createPost = async () => {
  if (!title.trim()) return;
  await addDoc(collection(db,'posts'), {
    title, excerpt, content,
    tags: tags.split(',').map(t => t.trim()),
    createdAt: serverTimestamp(),
    readTime: Math.max(1, Math.round(content.split(' ').length / 200)),
    published: true,
  });
  setTitle(''); setExcerpt(''); setContent(''); setTags('');
  loadPosts();
};

const deletePost = async (id) => {
  await deleteDoc(doc(db,'posts',id));
  loadPosts();
};
```

Render: a form with Title/Excerpt/Content/Tags inputs + Create button,
and below it a list of all posts with a Delete button each.
Style all inputs using: background var(--card-bg), border var(--border),
color var(--text), borderRadius 8px, padding 8px 12px.

H3. Blog.jsx — Load from Firestore (live posts)
Update Blog.jsx to try loading from Firestore first,
fall back to the hardcoded POSTS array if Firestore is empty:
```jsx
import { db } from '../firebase';
import { collection, getDocs, query, orderBy } from 'firebase/firestore';

// In useEffect:
useEffect(() => {
  const load = async () => {
    try {
      const q = query(collection(db,'posts'), orderBy('createdAt','desc'));
      const snap = await getDocs(q);
      if (!snap.empty) {
        setPosts(snap.docs.map(d => ({ id:d.id, ...d.data() })));
      }
      // else keep the hardcoded POSTS as fallback
    } catch (e) {
      console.warn('Firestore unavailable, using local posts');
    }
  };
  load();
}, []);
```

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
■ SECTION I — APP.JSX (ROUTING)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Replace ENTIRE src/App.jsx:

```jsx
import { lazy, Suspense } from 'react';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import Layout from './components/Layout';
import ScrollToTop from './components/ScrollToTop';
import OnlyAdminPrivateRoute from './components/OnlyAdminPrivateRoute';

const Home       = lazy(() => import('./pages/Home'));
const Projects   = lazy(() => import('./pages/Projects'));
const About      = lazy(() => import('./pages/About'));
const Experience = lazy(() => import('./pages/Experience'));
const Blog       = lazy(() => import('./pages/Blog'));
const Now        = lazy(() => import('./pages/Now'));
const Contact    = lazy(() => import('./pages/Contact'));
const Dashboard  = lazy(() => import('./pages/Dashboard'));
const SignIn     = lazy(() => import('./pages/SignIn'));
const NotFound   = lazy(() => import('./components/NotFound'));

const Loading = () => (
  <div style={{ display:'flex', alignItems:'center', justifyContent:'center',
    height:'100%', color:'var(--muted)', fontSize:13 }}>
    Loading...
  </div>
);

export default function App() {
  return (
    <BrowserRouter>
      <ScrollToTop />
      <Suspense fallback={<Loading />}>
        <Routes>
          <Route element={<Layout />}>
            <Route index         element={<Home />} />
            <Route path="/projects"   element={<Projects />} />
            <Route path="/about"      element={<About />} />
            <Route path="/experience" element={<Experience />} />
            <Route path="/blog"       element={<Blog />} />
            <Route path="/now"        element={<Now />} />
            <Route path="/contact"    element={<Contact />} />
            <Route path="/sign-in"    element={<SignIn />} />
            <Route element={<OnlyAdminPrivateRoute />}>
              <Route path="/dashboard" element={<Dashboard />} />
            </Route>
            <Route path="*" element={<NotFound />} />
          </Route>
        </Routes>
      </Suspense>
    </BrowserRouter>
  );
}
```

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
■ SECTION J — MAIN.JSX (ROOT ENTRY)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Replace ENTIRE src/main.jsx:

```jsx
import React from 'react';
import ReactDOM from 'react-dom/client';
import { HelmetProvider } from 'react-helmet-async';
import { Provider } from 'react-redux';
import { PersistGate } from 'redux-persist/integration/react';
import { store, persistor } from './redux/store';
import ThemeProvider from './components/ThemeProvider';
import App from './App';
import './index.css';

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <HelmetProvider>
      <Provider store={store}>
        <PersistGate loading={null} persistor={persistor}>
          <ThemeProvider>
            <App />
          </ThemeProvider>
        </PersistGate>
      </Provider>
    </HelmetProvider>
  </React.StrictMode>
);
```

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
■ SECTION K — MISSING SMALL COMPONENTS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

K1. src/components/ScrollToTop.jsx (if not exists):
```jsx
import { useEffect } from 'react';
import { useLocation } from 'react-router-dom';
export default function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => { window.scrollTo(0,0); }, [pathname]);
  return null;
}
```

K2. src/components/NotFound.jsx:
```jsx
import { Link } from 'react-router-dom';
export default function NotFound() {
  return (
    <div style={{ display:'flex', flexDirection:'column', alignItems:'center',
      justifyContent:'center', height:'100%', gap:16, padding:40 }}>
      <div style={{ fontSize:64 }}>🔭</div>
      <div style={{ fontSize:22, fontWeight:700, color:'var(--text)' }}>404 — Page Not Found</div>
      <div style={{ fontSize:13, color:'var(--muted)' }}>This route doesn't exist in the universe.</div>
      <Link to="/">
        <button style={{ background:'var(--gold)', color:'var(--navy)', border:'none',
          borderRadius:8, padding:'9px 18px', fontWeight:600, fontSize:13, cursor:'pointer' }}>
          ← Back to Home
        </button>
      </Link>
    </div>
  );
}
```

K3. src/pages/Dashboard.jsx (if not pointing to DashboardComp):
```jsx
import DashboardComp from '../components/DashboardComp';
export default function Dashboard() { return <DashboardComp />; }
```

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
■ SECTION L — INDEX.HTML (SEO HEAD TAGS)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Replace the <head> section of index.html with:

```html
<head>
  <meta charset="UTF-8" />
  <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Brian Wabwile Lupao — Software Developer</title>
  <meta name="description" content="Software Developer · BSc Computer Science, Africa University · Building AcaNexus and systems for African institutions." />
  <meta name="author" content="Brian Wabwile Lupao" />
  <meta property="og:title"       content="Brian Wabwile Lupao — Software Developer" />
  <meta property="og:description" content="Building production systems for African universities. AcaNexus, LecturePulse, MediVital and more." />
  <meta property="og:type"        content="website" />
  <meta property="og:url"         content="https://brianlupao.vercel.app" />
  <meta name="twitter:card"       content="summary" />
  <meta name="twitter:title"      content="Brian Wabwile Lupao" />
  <meta name="twitter:description" content="Software Developer at Africa University Innovation Hub" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
</head>
```

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
■ SECTION M — VERCEL DEPLOYMENT CONFIG
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Create vercel.json in client/ directory:
```json
{
  "buildCommand": "npm run build",
  "outputDirectory": "dist",
  "framework": "vite",
  "rewrites": [{ "source": "/(.*)", "destination": "/index.html" }]
}
```

Update vite.config.js to include:
```js
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
export default defineConfig({
  plugins: [react()],
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          vendor:   ['react','react-dom','react-router-dom'],
          firebase: ['firebase/app','firebase/auth','firebase/firestore'],
          ui:       ['framer-motion','lucide-react'],
        },
      },
    },
  },
});
```

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
■ SECTION N — CRITICAL CONTENT FIXES (common agent mistakes)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

WRONG — DO NOT USE ANY OF THESE:
  ❌ "Software Engineer & Designer"          → "Software Developer"
  ❌ "5+ Years Experience"                   → "6 Production Systems"
  ❌ "12 Projects"                           → (does not appear anywhere)
  ❌ "3 Awards"                              → (does not appear anywhere)
  ❌ "100% Delivery"                         → (does not appear anywhere)
  ❌ "I build scalable web applications..."  → Use Brian's actual bio
  ❌ "Currently focused on React, Node.js"   → This is a template placeholder
  ❌ Professor Awasthi any mention           → This is not his site
  ❌ Any lorem ipsum text                    → Remove immediately
  ❌ Placeholder email like "user@example"   → Use lupaob@africau.edu

CORRECT content to use:
  ✅ Name:     "Brian Wabwile Lupao"
  ✅ Title:    "Software Developer · BSc Computer Science, Africa University"
  ✅ Bio:      "Year 3 CS student at Africa University, Mutare, Zimbabwe —
               originally from Kenya. I build production systems for African
               universities and communities. Six systems deployed."
  ✅ Email:    lupaob@africau.edu
  ✅ Phone:    +263 784 529 134
  ✅ GitHub:   github.com/brianlupao123
  ✅ LinkedIn: linkedin.com/in/brian-lupao-415647211
  ✅ Live URL: https://attachprobackend.vercel.app
  ✅ Reg:      230423

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
■ SECTION O — VISUAL CHECKLIST (what must be visible in browser)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Open http://localhost:5189 and confirm ALL are true:

PAGE BACKGROUNDS:
  [ ] Page background is deep navy #0D1B2A (dark mode)
  [ ] Sidebar background is slightly lighter #132236
  [ ] NO white backgrounds anywhere on any page

SIDEBAR:
  [ ] "BL" gold circle logo top left
  [ ] "Brian Lupao" name + site URL below logo
  [ ] 7 nav links with gold dot · left border on active
  [ ] "● System Active" jade status indicator
  [ ] Dark/Light toggle button works and changes theme
  [ ] Social icons: GitHub, LinkedIn, Email

HOME PAGE:
  [ ] "Open to industrial attachment from May 2026" jade badge
  [ ] "Brian Wabwile Lupao" with "Wabwile" in gold
  [ ] Stat counters animate to: 6, 3, SRC, ISC2
  [ ] Three project pitch cards (AcaNexus, LecturePulse, MediVital)
  [ ] Two blog post cards

THEME TOGGLE:
  [ ] Clicking toggle switches to light theme
  [ ] Light theme: white/light grey backgrounds, dark text
  [ ] Toggle persists on page refresh (localStorage)
  [ ] Gold accent stays in both themes

PROJECTS (9 cards):
  [ ] AcaNexus featured (gold border), Live badge
  [ ] AU LecturePulse - "Building" badge
  [ ] AcaJournal - "Building" badge
  [ ] Student Feedback API - "Live" badge
  [ ] MediVital - "Live" badge
  [ ] Course Assessment System - "Deployed" badge
  [ ] AquaIntel - "Research" badge
  [ ] FFIMS - "Collaborative" badge
  [ ] AttachPro - "Superseded" (grey, slightly faded)

ABOUT:
  [ ] Unsung Hero Award (2026 SAMAS) visible
  [ ] SRC Secretary role visible
  [ ] AUSP MP role visible
  [ ] ISC2 Candidate visible

BLOG:
  [ ] Filter buttons: All/EdTech/DevOps/Architecture/Leadership
  [ ] Clicking filter hides non-matching posts
  [ ] Post cards have read-time badges

CONTACT:
  [ ] All 4 contact links clickable
  [ ] Form sends (shows success message)
  [ ] No placeholder emails

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
■ SECTION P — RUN VERIFICATION SCRIPT
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

After completing ALL sections above, run from client/ directory:

  node verify.js

Expected result:
  ✅ Passed:   45+
  ❌ Failed:   0
  ⚠️  Warnings: ≤ 4
  🚀 READY TO DEPLOY

If any ❌ failures appear:
  1. Read the failure label exactly
  2. Find the corresponding section in this prompt
  3. Fix that file
  4. Re-run verify.js
  5. Do not proceed to deploy until 0 failures

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
■ SECTION Q — BUILD AND DEPLOY
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

STEP 1: Test the production build locally:
  npm run build
  npm run preview
  → Open http://localhost:4173 — must look identical to dev server

STEP 2: If build succeeds, push to GitHub:
  git add .
  git commit -m "feat: complete portfolio redesign — Brian Lupao v1.0"
  git push origin main

STEP 3: Vercel deployment:
  Option A (recommended): Connect GitHub repo on vercel.com
    - New Project → Import Git Repository
    - Framework: Vite
    - Root Directory: client
    - Build Command: npm run build
    - Output Directory: dist
    - Add all VITE_ environment variables from .env

  Option B: Deploy from CLI:
    npm i -g vercel
    vercel --prod

STEP 4: After deploy, test the live URL:
  [ ] https://brianlupao.vercel.app loads the portfolio
  [ ] Dark theme shows on first load
  [ ] All navigation works
  [ ] Contact form works (EmailJS)
  [ ] No console errors in production

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
END — SECTIONS A–Q — COMPLETE IN ORDER — VERIFY BEFORE DEPLOY
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
