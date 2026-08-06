// ═════════════════════════════════════════════════════════════════

import { useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import toast from 'react-hot-toast';
import { useAuth } from '../context/AuthContext';
import usePageTheme from '../hooks/usePageTheme';

export default function SignIn() {
  usePageTheme('signin');
  const { signin } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await signin(email, password);
      toast.success('Signed in');
      const dest = location.state?.from?.pathname || '/dashboard';
      navigate(dest, { replace: true });
    } catch (err) {
      toast.error(err.message || 'Sign in failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="flex min-h-screen items-center justify-center px-8 pt-[58px]"
      style={{ background: 'radial-gradient(ellipse at 50% 0%, var(--glow) 0%, transparent 55%)' }}
    >
      <div className="relative w-full max-w-[400px] overflow-hidden rounded-3xl p-10" style={{ background: 'var(--bg1)', border: '1px solid var(--border2)' }}>
        <div
          className="pointer-events-none absolute -right-16 -top-16 h-52 w-52 rounded-full"
          style={{ background: `radial-gradient(circle, var(--glow), transparent 70%)` }}
        />

        <div className="mb-7 text-center">
          <div
            className="mb-2.5 inline-flex h-12 w-12 items-center justify-center rounded-xl font-serif text-[1.15rem] italic text-black"
            style={{ background: 'var(--accent)' }}
          >
            BL
          </div>
          <h2 className="heading-display text-[1.4rem]">Welcome back</h2>
          <p className="text-[12.5px]" style={{ color: 'var(--text2)' }}>
            Sign in to your account
          </p>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="mb-4">
            <label className="field-label">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="brian@africau.edu"
              className="input-field"
            />
          </div>
          <div className="mb-3">
            <label className="field-label">Password</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="input-field"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-md py-2.5 text-[13.5px] font-bold transition-all disabled:opacity-60"
            style={{ background: 'var(--accent2)', color: '#fff' }}
          >
            {submitting ? 'Signing in…' : 'Sign in →'}
          </button>
        </form>

        <div className="mt-4 text-center text-[12.5px]" style={{ color: 'var(--text2)' }}>
          No account?{' '}
          <Link to="/signup" className="font-medium no-underline" style={{ color: 'var(--accent)' }}>
            Sign up
          </Link>
        </div>
      </div>
    </div>
  );
}
