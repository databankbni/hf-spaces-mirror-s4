import { useState, useEffect } from 'react';
import { Routes, Route, Link, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import usePageTheme from '../hooks/usePageTheme';
import api from '../api/axios';
import toast from 'react-hot-toast';

// ── Sidebar nav items ──────────────────────────────────────
const NAV = [
  { label: 'Overview',     icon: '📊', path: '/dashboard' },
  { label: 'Posts',        icon: '📝', path: '/dashboard/posts' },
  { label: 'Projects',     icon: '🗂',  path: '/dashboard/projects' },
  { label: 'Comments',     icon: '💬', path: '/dashboard/comments' },
  { label: 'Users',        icon: '👥', path: '/dashboard/users' },
  { label: 'Bookings',     icon: '📅', path: '/dashboard/bookings' },
  { label: 'Site Settings',icon: '⚙️', path: '/dashboard/settings' },
];

function SidebarLink({ item }) {
  const location = useLocation();
  const exact = item.path === '/dashboard';
  const active = exact ? location.pathname === '/dashboard' : location.pathname.startsWith(item.path);
  return (
    <Link
      to={item.path}
      className={`dbl ${active ? 'active' : ''}`}
      style={{ textDecoration: 'none' }}
    >
      <span style={{ width: 18, textAlign: 'center' }}>{item.icon}</span>
      {item.label}
    </Link>
  );
}

// ── Overview ───────────────────────────────────────────────
function Overview() {
  const [stats, setStats] = useState(null);
  useEffect(() => {
    Promise.all([
      api.get('/posts', { params: { limit: 100 } }).catch(() => ({ data: { pagination: { total: 0 } } })),
      api.get('/projects').catch(() => ({ data: { projects: [] } })),
    ]).then(([postsRes, projRes]) => {
      setStats({
        posts: postsRes.data.pagination?.total || 0,
        projects: (projRes.data.projects || []).length,
      });
    });
  }, []);

  return (
    <div>
      <div className="dash-h1">Dashboard</div>
      <div className="dash-sub">Welcome back, Brian.</div>
      <div className="metric-grid grid grid-cols-4 gap-3 mb-6">
        {[
          { n: stats?.posts ?? '…', l: 'Blog posts', t: 'Published + drafts', c: 'var(--accent)' },
          { n: stats?.projects ?? '…', l: 'Projects', t: 'In portfolio', c: 'var(--accent)' },
          { n: '24', l: 'Articles', t: 'All time', c: 'var(--green)' },
          { n: '7', l: 'Publications', t: 'Research papers', c: 'var(--blue)' },
        ].map((m) => (
          <div key={m.l} className="metric-card">
            <div style={{ fontSize: '2rem', fontFamily: 'var(--serif)', fontStyle: 'italic', color: m.c, marginBottom: 2, letterSpacing: '-0.03em' }}>{m.n}</div>
            <div style={{ fontSize: '10.5px', color: 'var(--text3)', fontFamily: 'var(--mono)', letterSpacing: '0.04em' }}>{m.l}</div>
            <div style={{ fontSize: '9.5px', color: 'var(--green)', marginTop: 3, fontFamily: 'var(--mono)' }}>{m.t}</div>
          </div>
        ))}
      </div>
      <div className="surface-card p-5">
        <div style={{ fontWeight: 500, color: 'var(--text)', marginBottom: '1rem' }}>Quick links</div>
        {NAV.slice(1).map((n) => (
          <Link key={n.path} to={n.path} style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '8px 0', borderBottom: '1px solid var(--border)', color: 'var(--text2)', textDecoration: 'none', fontSize: 13 }}>
            <span>{n.icon}</span> {n.label}
          </Link>
        ))}
      </div>
    </div>
  );
}

// ── Posts tab ──────────────────────────────────────────────
function Posts() {
  const [posts, setPosts] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    api.get('/posts', { params: { limit: 100 } })
      .then(({ data }) => setPosts(data.posts || []))
      .catch(() => setPosts([]))
      .finally(() => setLoading(false));
  };
  useEffect(load, []);

  const del = async (id) => {
    if (!confirm('Delete this post?')) return;
    try { await api.delete(`/posts/${id}`); toast.success('Post deleted'); load(); }
    catch { toast.error('Delete failed — backend required'); }
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-5">
        <div><div className="dash-h1">Posts</div><div className="dash-sub">Manage your blog content.</div></div>
        <Link to="/dashboard/posts/new" className="btn-primary" style={{ fontSize: 13, padding: '8px 18px' }}>+ New post</Link>
      </div>
      {loading ? <div style={{ color: 'var(--text2)' }}>Loading…</div> : (
        <div className="tbl-wrap">
          <table>
            <thead><tr><th>Title</th><th>Category</th><th>Status</th><th>Views</th><th>Date</th><th>Actions</th></tr></thead>
            <tbody>
              {posts.map((p) => (
                <tr key={p._id}>
                  <td className="td-bold" style={{ maxWidth: 280 }}>{p.title}</td>
                  <td style={{ color: 'var(--text3)' }}>{p.category}</td>
                  <td><span className={`status-badge ${p.status === 'published' ? 'badge-pub' : 'badge-draft'}`}>{p.status}</span></td>
                  <td style={{ fontFamily: 'var(--mono)', fontSize: 11 }}>{p.views ?? '—'}</td>
                  <td style={{ fontFamily: 'var(--mono)', fontSize: 10 }}>{p.publishedAt ? new Date(p.publishedAt).toLocaleDateString('en-US', { month: 'short', day: 'numeric' }) : '—'}</td>
                  <td><div style={{ display: 'flex', gap: 5 }}>
                    <Link to={`/dashboard/posts/${p._id}`} className="t-btn">Edit</Link>
                    <button className="t-btn del" onClick={() => del(p._id)}>Delete</button>
                  </div></td>
                </tr>
              ))}
              {!posts.length && <tr><td colSpan={6} style={{ textAlign: 'center', color: 'var(--text2)', padding: '2rem' }}>No posts yet. <Link to="/dashboard/posts/new" style={{ color: 'var(--accent)' }}>Create one →</Link></td></tr>}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// ── Projects tab ───────────────────────────────────────────
function Projects() {
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    api.get('/projects').then(({ data }) => setProjects(data.projects || [])).catch(() => setProjects([])).finally(() => setLoading(false));
  };
  useEffect(load, []);

  const del = async (id) => {
    if (!confirm('Delete this project?')) return;
    try { await api.delete(`/projects/${id}`); toast.success('Project deleted'); load(); }
    catch { toast.error('Delete failed — backend required'); }
  };

  return (
    <div>
      <div className="dash-h1">Projects</div>
      <div className="dash-sub">Manage portfolio projects.</div>
      {loading ? <div style={{ color: 'var(--text2)' }}>Loading…</div> : (
        <div className="tbl-wrap">
          <table>
            <thead><tr><th></th><th>Title</th><th>Label</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
              {projects.map((p) => (
                <tr key={p._id}>
                  <td style={{ fontSize: 18 }}>{p.icon}</td>
                  <td className="td-bold">{p.title}</td>
                  <td style={{ color: 'var(--text3)', fontSize: 12 }}>{p.label}</td>
                  <td><span className={`status-badge ${p.status === 'active' ? 'badge-pub' : 'badge-draft'}`}>{p.status}</span></td>
                  <td><button className="t-btn del" onClick={() => del(p._id)}>Delete</button></td>
                </tr>
              ))}
              {!projects.length && <tr><td colSpan={5} style={{ textAlign: 'center', color: 'var(--text2)', padding: '2rem' }}>No projects.</td></tr>}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// ── Site Settings tab ──────────────────────────────────────
function SiteSettings() {
  const [saving, setSaving] = useState(false);
  const [stats, setStats] = useState({ papers: 7, projects: 12, articles: 24, years: 4 });

  useEffect(() => {
    api.get('/site-settings').then(({ data }) => {
      if (data.settings?.stats) setStats(data.settings.stats);
    }).catch(() => {});
  }, []);

  const save = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.patch('/site-settings', { stats });
      toast.success('Stats saved');
    } catch {
      toast.error('Save failed — backend required');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <div className="dash-h1">Site Settings</div>
      <div className="dash-sub">Update stats, profile, and content displayed across the site.</div>
      <div className="surface-card p-6" style={{ maxWidth: 560 }}>
        <h3 style={{ fontFamily: 'var(--serif)', fontStyle: 'italic', color: 'var(--text)', marginBottom: '1rem' }}>Stats counters</h3>
        <form onSubmit={save}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            {Object.keys(stats).map((k) => (
              <div key={k} className="cp-r">
                <label>{k.charAt(0).toUpperCase() + k.slice(1)}</label>
                <input type="number" value={stats[k]} onChange={(e) => setStats((s) => ({ ...s, [k]: parseInt(e.target.value) || 0 }))} />
              </div>
            ))}
          </div>
          <button className="btn-primary" type="submit" disabled={saving} style={{ marginTop: 8 }}>
            {saving ? 'Saving…' : 'Save stats'}
          </button>
        </form>
      </div>
    </div>
  );
}

// ── Placeholder tabs ───────────────────────────────────────
function PlaceholderTab({ title, sub }) {
  return (
    <div>
      <div className="dash-h1">{title}</div>
      <div className="dash-sub">{sub}</div>
      <div className="surface-card p-8" style={{ textAlign: 'center', color: 'var(--text2)' }}>
        <div style={{ fontSize: '2.5rem', marginBottom: '0.75rem' }}>🔧</div>
        <div style={{ fontFamily: 'var(--serif)', fontStyle: 'italic', fontSize: '1.1rem', color: 'var(--text)', marginBottom: '0.4rem' }}>Coming soon</div>
        <div style={{ fontSize: 13 }}>This tab requires the backend server to be running.</div>
      </div>
    </div>
  );
}

// ── Dashboard shell ────────────────────────────────────────
export default function Dashboard() {
  usePageTheme('dashboard');
  const { user, signout } = useAuth();
  const navigate = useNavigate();

  const handleSignout = () => { signout(); navigate('/'); };

  return (
    <div style={{ paddingTop: 58, minHeight: '100vh' }}>
      <div className="dash-layout">
        {/* Sidebar */}
        <div className="dash-sidebar">
          <div style={{ padding: '1rem 1.1rem', borderBottom: '1px solid var(--border)', display: 'flex', gap: 9, alignItems: 'center' }}>
            <div style={{ width: 36, height: 36, borderRadius: 8, background: 'var(--accent)', display: 'grid', placeItems: 'center', fontFamily: 'var(--serif)', fontSize: '0.95rem', fontStyle: 'italic', color: '#000', flexShrink: 0 }}>BL</div>
            <div>
              <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text)' }}>Brian Lupao</div>
              <div style={{ fontSize: 10.5, color: 'var(--text3)', fontFamily: 'var(--mono)' }}>Admin · Owner</div>
            </div>
          </div>
          <div style={{ padding: '0.65rem 0', flex: 1 }}>
            <div className="ds-lbl">Content</div>
            {NAV.map((n) => <SidebarLink key={n.path} item={n} />)}
          </div>
          <div style={{ padding: '0.9rem 1.1rem', borderTop: '1px solid var(--border)' }}>
            <Link to="/" style={{ fontSize: 11.5, color: 'var(--text3)', textDecoration: 'none', display: 'flex', alignItems: 'center', gap: 5, fontFamily: 'var(--mono)', marginBottom: 8 }}>← Back to site</Link>
            <button onClick={handleSignout} style={{ fontSize: 11.5, color: 'var(--red)', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'var(--mono)', display: 'flex', alignItems: 'center', gap: 5 }}>🚪 Sign out</button>
          </div>
        </div>

        {/* Main content */}
        <div className="dash-main">
          <Routes>
            <Route index element={<Overview />} />
            <Route path="posts" element={<Posts />} />
            <Route path="projects" element={<Projects />} />
            <Route path="comments" element={<PlaceholderTab title="Comments" sub="Moderate reader comments across all posts." />} />
            <Route path="users" element={<PlaceholderTab title="Users" sub="Manage registered user accounts." />} />
            <Route path="bookings" element={<PlaceholderTab title="Bookings" sub="Review consultation booking requests." />} />
            <Route path="settings" element={<SiteSettings />} />
          </Routes>
        </div>
      </div>
    </div>
  );
}
