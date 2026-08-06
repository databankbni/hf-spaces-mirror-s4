import { useEffect } from 'react';
import { useLocation } from 'react-router-dom';

const PAGE_MAP = {
  '/':           'home',
  '/projects':   'projects',
  '/blog':       'blog',
  '/about':      'about',
  '/experience': 'experience',
  '/now':        'now',
  '/contact':    'contact',
  '/sign-in':    'signin',
  '/sign-up':    'signup',
  '/dashboard':  'dashboard',
};

export default function usePageTheme() {
  const { pathname } = useLocation();
  useEffect(() => {
    const page = PAGE_MAP[pathname] || PAGE_MAP[Object.keys(PAGE_MAP).find(k => pathname.startsWith(k) && k !== '/') || '/'];
    document.body.setAttribute('data-page', page || 'home');
  }, [pathname]);
}
