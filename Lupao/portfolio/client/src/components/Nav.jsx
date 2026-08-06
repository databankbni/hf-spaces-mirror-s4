import { useState, useEffect, useCallback } from 'react';
import { NavLink, useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { useTheme } from './ThemeProvider';
import { FaMoon, FaSearch, FaSun } from 'react-icons/fa';
import { HiX } from 'react-icons/hi';
import {
  FaHouse, FaFolderOpen, FaNewspaper, FaInfo,
  FaBriefcase, FaClock, FaAddressBook, FaBars,
} from 'react-icons/fa6';

const SIDEBAR_LINKS = [
  { to: '/',           label: 'Home',       icon: FaHouse,      end: true },
  { to: '/projects',   label: 'Projects',   icon: FaFolderOpen },
  { to: '/blog',       label: 'Blog',       icon: FaNewspaper },
  { to: '/about',      label: 'About',      icon: FaInfo },
  { to: '/experience', label: 'Experience', icon: FaBriefcase },
  { to: '/now',        label: 'Now',        icon: FaClock },
  { to: '/contact',    label: 'Contact',    icon: FaAddressBook },
];

const HIDDEN_ON = ['/signin', '/signup', '/dashboard'];

export default function Nav() {
  const { user, isAdmin, signout } = useAuth();
  const { theme, toggle } = useTheme();
  const navigate = useNavigate();
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const hidden = HIDDEN_ON.some((p) => location.pathname.startsWith(p));
  if (hidden) return null;

  const openSidebar = () => setSidebarOpen(true);
  const closeSidebar = () => setSidebarOpen(false);

  const handleAuthClick = async () => {
    if (user) { await signout(); navigate('/'); }
    else { navigate('/signin'); }
  };

  const handleSearch = (event) => {
    event.preventDefault();
    const query = new FormData(event.currentTarget).get('portfolioSearch')?.toString().toLowerCase() || '';
    if (query.includes('blog') || query.includes('writing') || query.includes('article')) navigate('/blog');
    else if (query.includes('cv') || query.includes('experience') || query.includes('timeline')) navigate('/experience');
    else if (query.includes('contact') || query.includes('hire')) navigate('/contact');
    else navigate('/projects');
  };

  return (
    <>
      <header className="portfolio-header">
        <div className="portfolio-topbar">
          <div className="portfolio-topbar-left">
            <button type="button" className="portfolio-hamburger" onClick={openSidebar} aria-label="Open navigation">
              <FaBars />
            </button>
            <NavLink to="/" className="portfolio-brand" aria-label="Brian Lupao home">
              <span className="portfolio-brand-mark">BL</span>
              <span>
                <strong>Brian Lupao</strong>
                <small>Portfolio systems hub</small>
              </span>
            </NavLink>
          </div>

          <form className="portfolio-search" onSubmit={handleSearch}>
            <span className="portfolio-search-kind">Explore</span>
            <input name="portfolioSearch" aria-label="Explore Brian Lupao portfolio" placeholder="Search projects, CV, AI research, writing..." />
            <button type="submit" aria-label="Search portfolio"><FaSearch /></button>
          </form>

          <div className="portfolio-actions">
            <button type="button" onClick={toggle} className="portfolio-icon-btn" aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}>
              {theme === 'dark' ? <FaSun /> : <FaMoon />}
            </button>
            <button type="button" onClick={handleAuthClick} className="portfolio-account-btn">
              <span>{user ? 'Signed in' : 'Hello, visitor'}</span>
              <strong>{user ? 'Sign out' : 'Sign in'}</strong>
            </button>
            {isAdmin && (
              <button type="button" onClick={() => navigate('/dashboard')} className="portfolio-dashboard-btn">Dashboard</button>
            )}
          </div>
        </div>
      </header>

      {/* Sidebar Drawer Overlay */}
      <div className={`sidebar-drawer-overlay ${sidebarOpen ? 'is-open' : ''}`} onClick={closeSidebar} />

      {/* Sidebar Drawer */}
      <nav className={`sidebar-drawer ${sidebarOpen ? 'is-open' : ''}`} aria-label="Main navigation">
        <div className="sidebar-drawer-head">
          <NavLink to="/" className="portfolio-brand" onClick={closeSidebar}>
            <span className="portfolio-brand-mark">BL</span>
            <span>
              <strong>Brian Lupao</strong>
              <small>Portfolio systems hub</small>
            </span>
          </NavLink>
          <button type="button" className="sidebar-drawer-close" onClick={closeSidebar} aria-label="Close navigation">
            <HiX />
          </button>
        </div>

        <div className="sidebar-drawer-links">
          {SIDEBAR_LINKS.map((link) => {
            const Icon = link.icon;
            return (
              <NavLink
                key={link.to}
                to={link.to}
                end={link.end}
                className={({ isActive }) => `sidebar-drawer-link ${isActive ? 'is-active' : ''}`}
                onClick={closeSidebar}
              >
                <Icon className="sidebar-drawer-icon" />
                <span>{link.label}</span>
              </NavLink>
            );
          })}
        </div>

        <div className="sidebar-drawer-footer">
          <div className="sidebar-drawer-status">
            <div className="sidebar-drawer-avatar">BL</div>
            <div>
              <strong>System Active</strong>
              <small style={{ color: 'var(--jade, #6ee7b7)' }}>● All systems operational</small>
            </div>
          </div>
        </div>
      </nav>
    </>
  );
}
