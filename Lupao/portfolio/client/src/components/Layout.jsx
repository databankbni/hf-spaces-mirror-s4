import { useEffect, useRef } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { Helmet } from 'react-helmet-async';
import { Analytics } from '@vercel/analytics/react';
import { Toaster } from 'react-hot-toast';

export default function Layout() {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const curRef = useRef(null);
  const cur2Ref = useRef(null);

  // Custom Cursor Logic
  useEffect(() => {
    const cur = curRef.current;
    const cur2 = cur2Ref.current;
    if (!cur || !cur2) return;

    let mouseX = 0;
    let mouseY = 0;
    let cur2X = 0;
    let cur2Y = 0;

    const onMouseMove = (e) => {
      mouseX = e.clientX;
      mouseY = e.clientY;
      cur.style.left = mouseX + 'px';
      cur.style.top = mouseY + 'px';
    };

    const animate = () => {
      cur2X += (mouseX - cur2X) * 0.15;
      cur2Y += (mouseY - cur2Y) * 0.15;
      cur2.style.left = cur2X + 'px';
      cur2.style.top = cur2Y + 'px';
      requestAnimationFrame(animate);
    };

    window.addEventListener('mousemove', onMouseMove);
    const animId = requestAnimationFrame(animate);

    // Hover effect on links/buttons
    const interactables = document.querySelectorAll('a, button, input, textarea, select, .bwc, .ac, .pcard');
    const addHover = () => cur.classList.add('big');
    const removeHover = () => cur.classList.remove('big');
    
    interactables.forEach(el => {
      el.addEventListener('mouseenter', addHover);
      el.addEventListener('mouseleave', removeHover);
    });

    return () => {
      window.removeEventListener('mousemove', onMouseMove);
      cancelAnimationFrame(animId);
      interactables.forEach(el => {
        el.removeEventListener('mouseenter', addHover);
        el.removeEventListener('mouseleave', removeHover);
      });
    };
  }, [pathname]); // Re-attach hover listeners when route changes

  const setPageTheme = () => {
    let page = 'home';
    if(pathname.includes('blog')) page = 'blog';
    if(pathname.includes('projects')) page = 'projects';
    if(pathname.includes('about')) page = 'about';
    if(pathname.includes('experience')) page = 'experience';
    if(pathname.includes('now')) page = 'now';
    if(pathname.includes('contact')) page = 'contact';
    if(pathname.includes('dashboard')) page = 'dashboard';
    if(pathname.includes('sign-in')) page = 'signin';
    document.body.setAttribute('data-page', page);
  };

  useEffect(() => {
    setPageTheme();
  }, [pathname]);

  return (
    <>
      <Helmet>
        <title>Brian Lupao — Academic Portfolio</title>
      </Helmet>

      <div id="cur" ref={curRef}></div>
      <div id="cur2" ref={cur2Ref}></div>
      
      <div id="prog" style={{ width: '100%' }}></div>

      <nav>
        <NavLink to="/" className="logo">
          <div className="logo-dot"></div> Brian Lupao
        </NavLink>
        <div className="nav-links">
          <NavLink to="/" className={({isActive}) => isActive ? 'on' : ''} end>Home</NavLink>
          <NavLink to="/projects" className={({isActive}) => isActive ? 'on' : ''}>Projects</NavLink>
          <NavLink to="/about" className={({isActive}) => isActive ? 'on' : ''}>About</NavLink>
          <NavLink to="/blog" className={({isActive}) => isActive ? 'on' : ''}>Blog</NavLink>
          <NavLink to="/contact" className={({isActive}) => isActive ? 'on' : ''}>Contact</NavLink>
        </div>
        <div className="nav-r">
          <button className="nb nb-ghost" onClick={() => navigate('/sign-in')}>Sign In</button>
          <button className="nb nb-solid" onClick={() => navigate('/dashboard')}>Dashboard</button>
        </div>
      </nav>

      <div className="pg on" style={{ width: '100%' }}>
        <Outlet />
      </div>

      <Toaster position="bottom-right" toastOptions={{
        style: { background: 'var(--bg1)', color: 'var(--text)', border: '1px solid var(--border)' }
      }} />
      <Analytics />
    </>
  );
}
