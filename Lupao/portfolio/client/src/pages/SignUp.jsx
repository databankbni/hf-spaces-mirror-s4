import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import toast from 'react-hot-toast';
import { useAuth } from '../context/AuthContext';
import usePageTheme from '../hooks/usePageTheme';

export default function SignUp() {
  usePageTheme('signup');
  const { signup } = useAuth();
  const navigate = useNavigate();

  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (password !== confirmPassword) {
      toast.error('Passwords do not match');
      return;
    }
    setSubmitting(true);
    try {
      await signup({ name, email, password });
      toast.success('Account created');
      navigate('/dashboard', { replace: true });
    } catch (err) {
      toast.error(err.response?.data?.message || err.message || 'Sign up failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center px-8 pt-[58px]" style={{ background: 'radial-gradient(ellipse at 50% 0%, var(--glow) 0%, transparent 55%)' }}>
      <div className="relative w-full max-w-[420px] overflow-hidden rounded-3xl p-10" style={{ background: 'var(--bg1)', border: '1px solid var(--border2)' }}>
        <div className="pointer-events-none absolute -right-16 -top-16 h-52 w-52 rounded-full" style={{ background: 'radial-gradient(circle, var(--glow), transparent 70%)' }} />

        <div className="mb-7 text-center">
          <div className="mb-2.5 inline-flex h-12 w-12 items-center justify-center rounded-xl font-serif text-[1.15rem] italic text-black" style={{ background: 'var(--accent)' }}>BL</div>
          <h2 className="heading-display text-[1.4rem]">Create account</h2>
          <p className="text-[12.5px]" style={{ color: 'var(--text2)' }}>Join the portfolio community to comment, react, and follow Brian's work.</p>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="mb-4">
            <label className="field-label">Name</label>
            <input type="text" required value={name} onChange={(e) => setName(e.target.value)} placeholder="Your name" className="input-field" />
          </div>
          <div className="mb-4">
            <label className="field-label">Email</label>
            <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" className="input-field" />
          </div>
          <div className="mb-4">
            <label className="field-label">Password</label>
            <input type="password" required minLength={6} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" className="input-field" />
          </div>
          <div className="mb-4">
            <label className="field-label">Confirm password</label>
            <input type="password" required minLength={6} value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} placeholder="••••••••" className="input-field" />
          </div>

          <button type="submit" disabled={submitting} className="w-full rounded-md py-2.5 text-[13.5px] font-bold transition-all disabled:opacity-60" style={{ background: 'var(--accent2)', color: '#fff' }}>
            {submitting ? 'Creating account...' : 'Create account ->'}
          </button>
        </form>

        <div className="mt-4 text-center text-[12.5px]" style={{ color: 'var(--text2)' }}>
          Already have an account? <Link to="/signin" className="font-medium no-underline" style={{ color: 'var(--accent)' }}>Sign in</Link>
        </div>
      </div>
    </div>
  );
}
