import { useState, useEffect } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

const NAV_LINKS = [
  { to: '/', id: 'home', label: 'Home' },
  { to: '/projects', id: 'projects', label: 'Projects' },
  { to: '/blog', id: 'blog', label: 'Blog' },
  { to: '/about', id: 'about', label: 'About' },
  { to: '/experience', id: 'experience', label: 'Experience' },
  { to: '/now', id: 'now', label: 'Now' },
  { to: '/contact', id: 'contact', label: 'Contact' },
];

export default function Navbar() {
  const { user, signout, isAdmin } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [scrolled, setScrolled] = useState(false);
  const [prog, setProg] = useState(0);
  const [mobileOpen, setMobileOpen] = useState(false);

  const isDash = location.pathname.startsWith('/dashboard');

  useEffect(() => {
    const onScroll = () => {
      setScrolled(window.scrollY > 10);
      const total = document.body.scrollHeight - window.innerHeight;
      setProg(total > 0 ? (window.scrollY / total) * 100 : 0);
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  useEffect(() => setMobileOpen(false), [location.pathname]);

  const handleSignout = () => {
    signout();
    navigate('/');
  };

  return (
    <>
      {/* Progress bar */}
      <div
        id="read-progress"
        style={{ width: `${prog}%`, opacity: prog > 0 && prog < 100 ? 1 : 0 }}
      />

      <nav
        className="fixed left-0 right-0 top-0 z-[500] flex items-center gap-8 px-7"
        style={{
          height: 58,
          background: scrolled ? 'rgba(8,7,6,.82)' : 'rgba(8,7,6,.65)',
          backdropFilter: 'blur(22px)',
          WebkitBackdropFilter: 'blur(22px)',
          borderBottom: '1px solid rgba(255,255,255,.05)',
          transition: 'background 0.3s',
        }}
      >
        {/* Logo */}
        <Link
          to="/"
          className="flex flex-shrink-0 items-center gap-2.5 font-serif text-[1.1rem] italic text-white no-underline"
        >
          <div
            className="h-[7px] w-[7px] rounded-full transition-colors"
            style={{ background: 'var(--accent)' }}
          />
          Brian Lupao
        </Link>

        {/* Desktop links */}
        {!isDash && (
          <div className="hidden flex-1 items-center gap-0.5 md:flex" id="nav-links">
            {NAV_LINKS.map((l) => {
              const active =
                l.to === '/'
                  ? location.pathname === '/'
                  : location.pathname.startsWith(l.to);
              return (
                <Link
                  key={l.to}
                  to={l.to}
                  className="rounded-md px-3 py-1.5 text-[13px] no-underline transition-all"
                  style={{
                    color: active ? '#fff' : 'rgba(255,255,255,.42)',
                    background: active ? 'rgba(255,255,255,.06)' : 'transparent',
                    letterSpacing: '-0.01em',
                  }}
                >
                  {l.label}
                </Link>
              );
            })}
          </div>
        )}

        {/* Right actions */}
        <div className="ml-auto flex flex-shrink-0 items-center gap-2">
          {user ? (
            <>
              {isAdmin && (
                <Link
                  to="/dashboard"
                  className="rounded-md px-4 py-1.5 text-[13px] font-bold text-black transition-all"
                  style={{ background: 'var(--accent)' }}
                >
                  Dashboard
                </Link>
              )}
              <button
                onClick={handleSignout}
                className="rounded-md border px-4 py-1.5 text-[13px] transition-all"
                style={{
                  background: 'transparent',
                  borderColor: 'rgba(255,255,255,.14)',
                  color: 'rgba(255,255,255,.55)',
                  cursor: 'pointer',
                }}
              >
                Sign out
              </button>
            </>
          ) : (
            <>
              <Link
                to="/signin"
                className="rounded-md border px-4 py-1.5 text-[13px] no-underline transition-all"
                style={{
                  borderColor: 'rgba(255,255,255,.14)',
                  color: 'rgba(255,255,255,.55)',
                }}
              >
                Sign in
              </Link>
            </>
          )}

          {/* Mobile hamburger */}
          {!isDash && (
            <button
              className="flex h-8 w-8 flex-col items-center justify-center gap-[5px] rounded-md border md:hidden"
              style={{ borderColor: 'rgba(255,255,255,.14)', cursor: 'pointer', background: 'transparent' }}
              onClick={() => setMobileOpen((v) => !v)}
              aria-label="Toggle menu"
            >
              <span style={{ width: 16, height: 1.5, background: '#fff', display: 'block', borderRadius: 2, transition: 'all .25s', transform: mobileOpen ? 'rotate(45deg) translate(4px, 4px)' : '' }} />
              <span style={{ width: 16, height: 1.5, background: '#fff', display: 'block', borderRadius: 2, transition: 'all .25s', opacity: mobileOpen ? 0 : 1 }} />
              <span style={{ width: 16, height: 1.5, background: '#fff', display: 'block', borderRadius: 2, transition: 'all .25s', transform: mobileOpen ? 'rotate(-45deg) translate(4px, -4px)' : '' }} />
            </button>
          )}
        </div>
      </nav>

      {/* Mobile menu */}
      {mobileOpen && (
        <div
          className="fixed inset-x-0 top-[58px] z-[490] md:hidden"
          style={{ background: 'rgba(8,7,6,.97)', backdropFilter: 'blur(20px)', borderBottom: '1px solid rgba(255,255,255,.06)' }}
        >
          {NAV_LINKS.map((l) => (
            <Link
              key={l.to}
              to={l.to}
              className="block px-6 py-4 text-[15px] no-underline"
              style={{ color: 'rgba(255,255,255,.75)', borderBottom: '1px solid rgba(255,255,255,.05)' }}
            >
              {l.label}
            </Link>
          ))}
        </div>
      )}
    </>
  );
}
