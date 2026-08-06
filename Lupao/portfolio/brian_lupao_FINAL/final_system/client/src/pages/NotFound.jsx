// ═════════════════════════════════════════════════════════════════

import { Link } from 'react-router-dom';
import usePageTheme from '../hooks/usePageTheme';

export default function NotFound() {
  usePageTheme('home');

  return (
    <div className="flex min-h-screen items-center justify-center pt-[58px]">
      <div className="text-center">
        <div className="font-serif text-[5rem] italic" style={{ color: 'var(--accent)' }}>
          404
        </div>
        <p className="mt-2 text-sm" style={{ color: 'var(--text2)' }}>
          That page doesn't exist.
        </p>
        <Link to="/" className="btn-primary mt-6 inline-block">
          Back home →
        </Link>
      </div>
    </div>
  );
}
