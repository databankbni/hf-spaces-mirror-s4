import { useEffect } from 'react';

/**
 * Sets html[data-page] so CSS variables switch per-page theme.
 * Reverts to 'home' on unmount.
 */
export default function usePageTheme(page) {
  useEffect(() => {
    document.documentElement.setAttribute('data-page', page);
    return () => document.documentElement.setAttribute('data-page', 'home');
  }, [page]);
}
